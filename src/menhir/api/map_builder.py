import errno
import logging
import threading
from dataclasses import dataclass, field
from enum import StrEnum

import httpx2

from menhir.core import database, map_build
from menhir.core.app_directories import AppDirectories
from menhir.core.file_download import DownloadError, NotEnoughSpaceError
from menhir.core.map_build import BuildProgress
from menhir.core.map_tools import UnsupportedPlatformError
from menhir.core.models import MapProject, MapStatus
from menhir.core.osm_download import AreaNotCoveredError
from menhir.core.tiles import MapGenerationError


class BuildFailure(StrEnum):
    DOWNLOAD_FAILED = "download_failed"
    AREA_NOT_COVERED = "area_not_covered"
    DISK_FULL = "disk_full"
    UNSUPPORTED_PLATFORM = "unsupported_platform"
    DRAWING_FAILED = "drawing_failed"
    INTERRUPTED = "interrupted"
    UNEXPECTED = "unexpected"


class BuilderBusyError(Exception):
    """Another map is being built."""


class BuildCancelledError(Exception):
    """The user cancelled the build, or the app is closing."""


@dataclass
class RunningBuild:
    map_project_id: int
    # An update keeps the finished map, which stays usable if the update fails.
    is_update: bool = False
    progress: BuildProgress | None = None
    is_cancelled: threading.Event = field(default_factory=threading.Event)
    thread: threading.Thread | None = None

    def stop_if_cancelled(self) -> None:
        if self.is_cancelled.is_set():
            raise BuildCancelledError


class MapBuilder:
    """Builds one map at a time in the background."""

    def __init__(self, directories: AppDirectories, http_client: httpx2.Client) -> None:
        self._directories = directories
        self._http_client = http_client
        self._lock = threading.Lock()
        self._running_build: RunningBuild | None = None
        self._failures: dict[int, BuildFailure] = {}
        self._update_failures: dict[int, BuildFailure] = {}

    def is_busy(self) -> bool:
        return self._running_build is not None

    def start(self, map_project: MapProject, *, is_update: bool = False) -> None:
        """Build the map. An update downloads newer data and keeps the old map if it fails."""
        with self._lock:
            if self._running_build:
                raise BuilderBusyError
            build = RunningBuild(map_project.id, is_update)
            build.thread = threading.Thread(target=self._run, args=(build, map_project))
            self._running_build = build
        self._failures.pop(map_project.id, None)
        self._update_failures.pop(map_project.id, None)
        self._save_status(map_project.id, MapStatus.PROCESSING)
        build.thread.start()

    def progress_of(self, map_project_id: int) -> BuildProgress | None:
        build = self._running_build
        return build.progress if build and build.map_project_id == map_project_id else None

    def is_updating(self, map_project_id: int) -> bool:
        build = self._running_build
        return bool(build and build.map_project_id == map_project_id and build.is_update)

    def failure_of(self, map_project_id: int) -> BuildFailure:
        return self._failures.get(map_project_id, BuildFailure.INTERRUPTED)

    def update_failure_of(self, map_project_id: int) -> BuildFailure | None:
        """Why the last update of this ready map did not finish, if it did not."""
        return self._update_failures.get(map_project_id)

    def cancel(self, map_project_id: int) -> None:
        """Stop the build of this map, if it is running, and wait until it ends."""
        build = self._running_build
        if build and build.map_project_id == map_project_id and build.thread:
            build.is_cancelled.set()
            build.thread.join()

    def close(self) -> None:
        build = self._running_build
        if build:
            self.cancel(build.map_project_id)

    def _run(self, build: RunningBuild, map_project: MapProject) -> None:
        def save_progress(progress: BuildProgress) -> None:
            build.progress = progress

        failure: BuildFailure | None = None
        try:
            map_build.build_map(
                self._directories,
                self._http_client,
                map_project,
                save_progress,
                build.stop_if_cancelled,
                refresh_data=build.is_update,
            )
        except BuildCancelledError:
            failure = BuildFailure.INTERRUPTED
        except Exception as error:
            logging.exception("The map could not be built")
            failure = _classify_failure(error)
        finally:
            self._finish(build, failure)

    def _finish(self, build: RunningBuild, failure: BuildFailure | None) -> None:
        map_project_id = build.map_project_id
        has_map = self._directories.tiles_file(map_project_id).exists()
        if failure and build.is_update and has_map:
            self._update_failures[map_project_id] = failure
        elif failure:
            self._failures[map_project_id] = failure
        is_usable = failure is None or (build.is_update and has_map)
        self._save_status(map_project_id, MapStatus.READY if is_usable else MapStatus.FAILED)
        self._running_build = None

    def _save_status(self, map_project_id: int, status: MapStatus) -> None:
        with database.open_database(self._directories.database_file) as connection:
            database.update_map_project_status(connection, map_project_id, status)


def _classify_failure(error: Exception) -> BuildFailure:
    match error:
        case DownloadError():
            return BuildFailure.DOWNLOAD_FAILED
        case AreaNotCoveredError():
            return BuildFailure.AREA_NOT_COVERED
        case NotEnoughSpaceError():
            return BuildFailure.DISK_FULL
        case OSError(errno=errno.ENOSPC):
            return BuildFailure.DISK_FULL
        case UnsupportedPlatformError():
            return BuildFailure.UNSUPPORTED_PLATFORM
        case MapGenerationError():
            return BuildFailure.DRAWING_FAILED
        case _:
            return BuildFailure.UNEXPECTED
