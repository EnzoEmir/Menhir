"""Stand-ins for the online and slow parts of the app, shared by the API and interface tests."""

import shutil
import threading
from collections.abc import Callable

import httpx2
import pytest

from menhir.core import map_build
from menhir.core.app_directories import AppDirectories
from menhir.core.map_build import BuildProgress, BuildStage
from menhir.core.models import MapProject
from tests.fixtures.build_fictional_map import TILES_FILE, TOWN_AREA

SECONDS_BETWEEN_CANCEL_CHECKS = 0.02


def answer_city_search(request: httpx2.Request) -> httpx2.Response:
    if request.url.host == "overpass-api.de":
        raise httpx2.ConnectError("no internet")
    if request.url.params["q"] == "offline":
        raise httpx2.ConnectError("no internet")
    if request.url.params["q"] != "stonefield":
        return httpx2.Response(200, json=[])
    town = {
        "display_name": "Stonefield, Fictional State",
        "lat": "23.015",
        "lon": "5.015",
        "boundingbox": [
            str(limit)
            for limit in (TOWN_AREA.south, TOWN_AREA.north, TOWN_AREA.west, TOWN_AREA.east)
        ],
    }
    larger_place = {
        **town,
        "display_name": "Stonefield District, Fictional State",
        "boundingbox": ["22.0", "24.0", "4.0", "6.0"],
    }
    return httpx2.Response(200, json=[town, larger_place])


class FakeMapBuild:
    """A build that waits halfway through the download until the test tells it what to do."""

    def __init__(self) -> None:
        self._may_finish = threading.Event()
        self._error: Exception | None = None
        # One value per build: whether it asked for newer data, as an update does.
        self.refreshed_data: list[bool] = []

    def finish(self) -> None:
        self._may_finish.set()

    def fail(self, error: Exception) -> None:
        self._error = error
        self._may_finish.set()

    def wait_again(self) -> None:
        self._error = None
        self._may_finish.clear()

    def replace_real_one(self, monkeypatch: pytest.MonkeyPatch) -> None:
        monkeypatch.setattr(map_build, "build_map", self._build)

    def _build(
        self,
        directories: AppDirectories,
        http_client: httpx2.Client,
        map_project: MapProject,
        report_progress: Callable[[BuildProgress], None],
        stop_if_cancelled: Callable[[], None],
        *,
        refresh_data: bool = False,
    ) -> None:
        self.refreshed_data.append(refresh_data)
        report_progress(BuildProgress(BuildStage.DOWNLOADING_REGION, 50_000_000, 200_000_000))
        while not self._may_finish.wait(SECONDS_BETWEEN_CANCEL_CHECKS):
            stop_if_cancelled()
        if self._error:
            raise self._error
        tiles_file = directories.tiles_file(map_project.id)
        # An update finds the folder of the map already there.
        tiles_file.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy(TILES_FILE, tiles_file)
