import socket
import sys
from collections.abc import Iterator
from pathlib import Path
from types import ModuleType, SimpleNamespace

import httpx2
import pytest

from menhir import desktop
from menhir.api import open_pages
from menhir.api.app import LOCAL_HOST
from menhir.core.app_directories import AppDirectories


class FakeWindow:
    """Answers the save dialog with the file that the test chose, or None for cancel."""

    def __init__(self) -> None:
        self.chosen_file: Path | None = None
        self.dialog_options: dict[str, object] = {}

    def create_file_dialog(self, dialog_type: int, **options: object) -> tuple[str, ...] | None:
        self.dialog_options = {"dialog_type": dialog_type, **options}
        return (str(self.chosen_file),) if self.chosen_file else None


class FakeWebview(ModuleType):
    """Visits the page once, like a window that opens and is closed right away."""

    FileDialog = SimpleNamespace(SAVE=30)

    def __init__(self) -> None:
        super().__init__("webview")
        self.address = ""
        self.page_status = 0
        self.options: dict[str, object] = {}
        self.window = FakeWindow()
        self.window_api: desktop.WindowApi | None = None

    def create_window(self, title: str, address: str, **options: object) -> FakeWindow:
        self.address = address
        self.window_api = options["js_api"]
        return self.window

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


def test_window_saves_a_file_where_the_person_chooses(
    tmp_path: Path, fake_webview: FakeWebview, listener: socket.socket
) -> None:
    desktop.run_in_window(AppDirectories(root=tmp_path), listener)
    assert fake_webview.window_api
    fake_webview.window.chosen_file = tmp_path / "phone" / "Stonefield.kml"
    fake_webview.window.chosen_file.parent.mkdir()

    assert fake_webview.window_api.save_text_file("Stonefield.kml", "<kml>Água</kml>\n")

    assert fake_webview.window.chosen_file.read_bytes() == "<kml>Água</kml>\n".encode()
    assert fake_webview.window.dialog_options["save_filename"] == "Stonefield.kml"
    assert fake_webview.window.dialog_options["file_types"] == ("KML (*.kml)",)


def test_window_saves_nothing_when_the_person_cancels(
    tmp_path: Path, fake_webview: FakeWebview, listener: socket.socket
) -> None:
    desktop.run_in_window(AppDirectories(root=tmp_path), listener)
    assert fake_webview.window_api

    assert not fake_webview.window_api.save_text_file("Stonefield.gpx", "<gpx/>")
