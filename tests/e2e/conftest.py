import os
import shutil
import socket
import threading
from collections.abc import Iterator
from dataclasses import dataclass
from pathlib import Path

import pytest
import uvicorn

from menhir.api.app import LOCAL_HOST, create_app
from menhir.core import database
from menhir.core.app_directories import AppDirectories
from menhir.core.models import BoundingBox, MapStatus

# Must be set before Playwright starts: keeps its browser inside the project folder.
os.environ.setdefault("PLAYWRIGHT_BROWSERS_PATH", str(AppDirectories().tools / "playwright"))

from playwright.sync_api import Browser, Page, sync_playwright  # noqa: E402

FICTIONAL_TILES = Path(__file__).parent.parent / "fixtures" / "stonefield.pmtiles"
FICTIONAL_AREA = BoundingBox(south=20.0, west=-40.0, north=20.03, east=-39.97)


@dataclass(frozen=True)
class RunningApp:
    address: str
    directories: AppDirectories

    def add_ready_map(self, name: str) -> None:
        with database.open_database(self.directories.database_file) as connection:
            map_project = database.create_map_project(connection, name, FICTIONAL_AREA)
            tiles_file = self.directories.tiles_file(map_project.id)
            tiles_file.parent.mkdir(parents=True)
            shutil.copy(FICTIONAL_TILES, tiles_file)
            database.update_map_project_status(connection, map_project.id, MapStatus.READY)


@pytest.fixture
def running_app(tmp_path: Path) -> Iterator[RunningApp]:
    directories = AppDirectories(root=tmp_path)
    with socket.create_server((LOCAL_HOST, 0)) as listener:
        server = uvicorn.Server(uvicorn.Config(create_app(directories), log_level="warning"))
        server_thread = threading.Thread(target=server.run, kwargs={"sockets": [listener]})
        server_thread.start()
        yield RunningApp(f"http://{LOCAL_HOST}:{listener.getsockname()[1]}", directories)
        server.should_exit = True
        server_thread.join()


@pytest.fixture(scope="session")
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
