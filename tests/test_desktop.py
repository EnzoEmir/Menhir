import socket
import sys
from collections.abc import Iterator
from pathlib import Path
from types import ModuleType

import httpx2
import pytest

from menhir import desktop
from menhir.api import open_pages
from menhir.api.app import LOCAL_HOST
from menhir.core.app_directories import AppDirectories


class FakeWebview(ModuleType):
    """Visits the page once, like a window that opens and is closed right away."""

    def __init__(self) -> None:
        super().__init__("webview")
        self.address = ""
        self.page_status = 0
        self.options: dict[str, object] = {}

    def create_window(self, title: str, address: str, **options: object) -> None:
        self.address = address

    def start(self, **options: object) -> None:
        self.options = options
        self.page_status = httpx2.get(self.address).status_code


@pytest.fixture
def fake_webview(monkeypatch: pytest.MonkeyPatch) -> FakeWebview:
    webview = FakeWebview()
    monkeypatch.setitem(sys.modules, "webview", webview)
    return webview


@pytest.fixture
def listener() -> Iterator[socket.socket]:
    with socket.create_server((LOCAL_HOST, 0)) as listener:
        yield listener


def test_window_shows_the_app_and_stops_it_when_closed(
    tmp_path: Path, fake_webview: FakeWebview, listener: socket.socket
) -> None:
    desktop.run_in_window(AppDirectories(root=tmp_path), listener)

    assert fake_webview.page_status == 200
    with pytest.raises(httpx2.TransportError):
        httpx2.get(fake_webview.address, timeout=2)


def test_window_files_stay_inside_the_app_folder(
    tmp_path: Path, fake_webview: FakeWebview, listener: socket.socket
) -> None:
    desktop.run_in_window(AppDirectories(root=tmp_path), listener)

    assert Path(str(fake_webview.options["storage_path"])).is_relative_to(tmp_path)
    assert Path(str(fake_webview.options["icon"])).is_file()


def test_browser_that_blocks_until_closed_can_load_the_page(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, listener: socket.socket
) -> None:
    monkeypatch.setattr(open_pages, "SECONDS_WITHOUT_PAGES", 0.2)
    page_statuses: list[int] = []

    def visit_page_and_leave(address: str) -> bool:
        page_statuses.append(httpx2.get(address).status_code)
        with httpx2.stream("GET", f"{address}/api/open-page") as connection:
            next(connection.iter_lines())
        return True

    monkeypatch.setattr(desktop.webbrowser, "open", visit_page_and_leave)

    desktop.run_in_browser(AppDirectories(root=tmp_path), listener)

    assert page_statuses == [200]


def test_app_stops_when_there_is_no_browser(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, listener: socket.socket
) -> None:
    monkeypatch.setattr(desktop.webbrowser, "open", lambda address: False)

    desktop.run_in_browser(AppDirectories(root=tmp_path), listener)
