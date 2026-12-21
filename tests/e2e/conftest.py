import os
import shutil
import socket
import threading
import time
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path

import httpx2
import pytest
import uvicorn
from fastapi import FastAPI

from menhir.api.app import LOCAL_HOST, create_app
from menhir.core import database
from menhir.core.app_directories import AppDirectories
from menhir.core.http_client import create_http_client
from menhir.core.models import MapStatus
from tests.fakes import FakeMapBuild, answer_city_search
from tests.fixtures.build_fictional_map import TILES_FILE, TOWN_AREA
from tests.fixtures.fictional_places import write_fictional_places

# Must be set before Playwright starts: keeps its browser inside the project folder.
os.environ.setdefault("PLAYWRIGHT_BROWSERS_PATH", str(AppDirectories().tools / "playwright"))

from playwright.sync_api import Browser, FloatRect, Page, sync_playwright  # noqa: E402

SECONDS_TO_REDRAW = 15
# On a busy computer the map may pause between two steps of drawing, so two are not enough.
SAME_PICTURES_IN_A_ROW = 3


@dataclass(frozen=True)
class RunningApp:
    address: str
    directories: AppDirectories

    def add_ready_map(self, name: str) -> None:
        with database.open_database(self.directories.database_file) as connection:
            map_project = database.create_map_project(connection, name, TOWN_AREA)
            tiles_file = self.directories.tiles_file(map_project.id)
            tiles_file.parent.mkdir(parents=True)
            shutil.copy(TILES_FILE, tiles_file)
            write_fictional_places(self.directories.clipped_extract(map_project.id))
            database.update_map_project_status(connection, map_project.id, MapStatus.READY)


@contextmanager
def serve(app: FastAPI) -> Iterator[str]:
    """Run the app in the background and return its address."""
    config = uvicorn.Config(app, log_level="warning", timeout_graceful_shutdown=1)
    server = uvicorn.Server(config)
    with socket.create_server((LOCAL_HOST, 0)) as listener:
        server_thread = threading.Thread(target=server.run, kwargs={"sockets": [listener]})
        server_thread.start()
        yield f"http://{LOCAL_HOST}:{listener.getsockname()[1]}"
        server.should_exit = True
        server_thread.join()


@pytest.fixture
def map_build(monkeypatch: pytest.MonkeyPatch) -> Iterator[FakeMapBuild]:
    fake_build = FakeMapBuild()
    fake_build.replace_real_one(monkeypatch)
    yield fake_build
    fake_build.finish()


class TestDirectories(AppDirectories):
    """Empty data, but the tools of the project, so that the print browser is not downloaded."""

    @property
    def tools(self) -> Path:
        return AppDirectories().tools


@pytest.fixture
def running_app(tmp_path: Path, map_build: FakeMapBuild) -> Iterator[RunningApp]:
    directories = TestDirectories(root=tmp_path)
    http_client = create_http_client(httpx2.MockTransport(answer_city_search))
    with serve(create_app(directories, http_client=http_client)) as address:
        yield RunningApp(address, directories)


# Playwright keeps an event loop running, which breaks the tests of other folders if left open.
@pytest.fixture(scope="module")
def browser() -> Iterator[Browser]:
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch()
        yield browser
        browser.close()


@pytest.fixture
def page(browser: Browser) -> Iterator[Page]:
    page = browser.new_page(viewport={"width": 1200, "height": 800})
    page.set_default_timeout(15_000)
    yield page
    page.close()


def wait_for_still_picture(page: Page, clip: FloatRect) -> bytes:
    """Return a picture of this part of the page once the map stops changing."""
    deadline = time.monotonic() + SECONDS_TO_REDRAW
    recent_pictures: list[bytes] = []
    while time.monotonic() < deadline:
        recent_pictures = [
            *recent_pictures[-(SAME_PICTURES_IN_A_ROW - 1) :],
            page.screenshot(clip=clip),
        ]
        if len(recent_pictures) == SAME_PICTURES_IN_A_ROW and len(set(recent_pictures)) == 1:
            return recent_pictures[-1]
        page.wait_for_timeout(400)
    raise AssertionError("the map never stopped changing")
