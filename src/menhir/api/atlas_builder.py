import logging
import os
import subprocess
import sys
import threading
from dataclasses import dataclass, field
from enum import StrEnum
from pathlib import Path

from menhir.core import database
from menhir.core.app_directories import AppDirectories
from menhir.core.models import PrintFormat
from menhir.core.print_atlas import renderer
from menhir.core.print_atlas.atlas_plan import plan_atlas
from menhir.core.print_atlas.places_index import printed_points
from menhir.core.print_atlas.renderer import PrintBrowserError
from menhir.core.print_atlas.sheets import sheets_of


class AtlasStage(StrEnum):
    INSTALLING_BROWSER = "installing_browser"
    DRAWING_SHEETS = "drawing_sheets"
    READY = "ready"
    FAILED = "failed"


class AtlasFailure(StrEnum):
    BROWSER_UNAVAILABLE = "browser_unavailable"
    NO_SHEETS = "no_sheets"
    UNEXPECTED = "unexpected"


class AtlasBusyError(Exception):
    """An atlas is already being made."""


class AtlasCancelledError(Exception):
    """The atlas was cancelled, or the app is closing."""


@dataclass
class AtlasJob:
    map_project_id: int
    print_format: PrintFormat = PrintFormat.ATLAS
    stage: AtlasStage = AtlasStage.INSTALLING_BROWSER
    drawn_sheets: int = 0
    total_sheets: int = 0
    failure: AtlasFailure | None = None
    is_cancelled: threading.Event = field(default_factory=threading.Event)
    thread: threading.Thread | None = None

    def stop_if_cancelled(self) -> None:
        if self.is_cancelled.is_set():
            raise AtlasCancelledError


class AtlasBuilder:
    """Makes one atlas PDF at a time in the background."""

    def __init__(self, directories: AppDirectories) -> None:
        self._directories = directories
        self._lock = threading.Lock()
        self._jobs: dict[int, AtlasJob] = {}

    def start(
        self,
        map_project_id: int,
        server_address: str,
        print_format: PrintFormat = PrintFormat.ATLAS,
    ) -> None:
        with self._lock:
            if any(job.thread and job.thread.is_alive() for job in self._jobs.values()):
                raise AtlasBusyError
            job = AtlasJob(map_project_id, print_format)
            job.thread = threading.Thread(target=self._run, args=(job, server_address))
            self._jobs[map_project_id] = job
        job.thread.start()

    def job_of(self, map_project_id: int) -> AtlasJob | None:
        return self._jobs.get(map_project_id)

    def cancel(self, map_project_id: int) -> None:
        job = self._jobs.pop(map_project_id, None)
        if job and job.thread:
            job.is_cancelled.set()
            job.thread.join()

    def close(self) -> None:
        for map_project_id in list(self._jobs):
            self.cancel(map_project_id)

    def _run(self, job: AtlasJob, server_address: str) -> None:
        try:
            with database.open_database(self._directories.database_file) as connection:
                map_project = database.get_map_project(connection, job.map_project_id)
                print_areas = database.list_print_areas(connection, job.map_project_id)
                points = database.list_points(connection, job.map_project_id)
                settings = database.read_settings(connection)
            planned_areas = plan_atlas(print_areas, job.print_format)
            sheets = sheets_of(planned_areas)
            if map_project is None or not sheets:
                job.failure = AtlasFailure.NO_SHEETS
                return
            job.total_sheets = len(sheets)
            renderer.install_print_browser(self._directories)
            job.stage = AtlasStage.DRAWING_SHEETS
            renderer.render_atlas(
                self._directories,
                server_address,
                map_project,
                planned_areas,
                printed_points(points, settings.hidden_layer_groups),
                self._directories.atlas_file(map_project.id, job.print_format),
                lambda drawn_sheets: setattr(job, "drawn_sheets", drawn_sheets),
                job.stop_if_cancelled,
                job.print_format,
            )
            job.stage = AtlasStage.READY
        except AtlasCancelledError:
            pass
        except PrintBrowserError:
            logging.exception("The print browser is not available")
            job.failure = AtlasFailure.BROWSER_UNAVAILABLE
        except Exception:
            logging.exception("The atlas could not be made")
            job.failure = AtlasFailure.UNEXPECTED
        finally:
            if job.failure:
                job.stage = AtlasStage.FAILED


def open_with_default_app(file: Path) -> None:
    """Show the file in the program the person uses for it, such as their PDF reader."""
    if sys.platform == "win32":
        os.startfile(file)
    else:
        subprocess.Popen(["xdg-open", str(file)])
