import socket
import sys
import threading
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
        self.destroyed = threading.Event()

    def destroy(self) -> None:
        self.destroyed.set()

    def create_file_dialog(self, dialog_type: int, **options: object) -> tuple[str, ...] | None:
        self.dialog_options = {"dialog_type": dialog_type, **options}
        return (str(self.chosen_file),) if self.chosen_file else None


class FakeWebview(ModuleType):
    """Visits the page once, like a window that opens and is closed right away.

    With asks_for_removal, presses "Remove everything" instead.
    """

    FileDialog = SimpleNamespace(SAVE=30)

    def __init__(self) -> None:
        super().__init__("webview")
        self.address = ""
        self.page_status = 0
        self.options: dict[str, object] = {}
        self.window = FakeWindow()
        self.window_api: desktop.WindowApi | None = None
        self.asks_for_removal = False

    def create_window(self, title: str, address: str, **options: object) -> FakeWindow:
        self.address = address
        self.window_api = options["js_api"]
        return self.window

    def start(self, **options: object) -> None:
        self.options = options
        if self.asks_for_removal:
            removal_address = f"{self.address}/api/remove-everything"
            self.page_status = httpx2.post(removal_address).status_code
            self.window.destroyed.wait(2)
        else:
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
    desktop.run_in_window(AppDirectories(root=tmp_path), listener, threading.Event())

    assert fake_webview.page_status == 200
    with pytest.raises(httpx2.TransportError):
        httpx2.get(fake_webview.address, timeout=2)


def test_window_files_stay_inside_the_app_folder(
    tmp_path: Path, fake_webview: FakeWebview, listener: socket.socket
) -> None:
    desktop.run_in_window(AppDirectories(root=tmp_path), listener, threading.Event())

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

    desktop.run_in_browser(AppDirectories(root=tmp_path), listener, threading.Event())

    assert page_statuses == [200]


def test_app_stops_when_there_is_no_browser(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, listener: socket.socket
) -> None:
    monkeypatch.setattr(desktop.webbrowser, "open", lambda address: False)

    desktop.run_in_browser(AppDirectories(root=tmp_path), listener, threading.Event())


def test_window_saves_a_file_where_the_person_chooses(
    tmp_path: Path, fake_webview: FakeWebview, listener: socket.socket
) -> None:
    desktop.run_in_window(AppDirectories(root=tmp_path), listener, threading.Event())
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
    desktop.run_in_window(AppDirectories(root=tmp_path), listener, threading.Event())
    assert fake_webview.window_api

    assert not fake_webview.window_api.save_text_file("Stonefield.gpx", "<gpx/>")


def test_window_closes_when_everything_must_be_removed(
    tmp_path: Path, fake_webview: FakeWebview, listener: socket.socket
) -> None:
    fake_webview.asks_for_removal = True
    removal = threading.Event()

    desktop.run_in_window(AppDirectories(root=tmp_path), listener, removal)

    assert fake_webview.page_status == 202
    assert fake_webview.window.destroyed.is_set()
    assert removal.is_set()


def test_browser_app_stops_when_everything_must_be_removed(
    tmp_path: Path, listener: socket.socket, monkeypatch: pytest.MonkeyPatch
) -> None:
    def ask_for_removal(address: str) -> bool:
        httpx2.post(f"{address}/api/remove-everything")
        return True

    monkeypatch.setattr(desktop.webbrowser, "open", ask_for_removal)
    removal = threading.Event()

    desktop.run_in_browser(AppDirectories(root=tmp_path), listener, removal)

    assert removal.is_set()


def test_menu_shortcuts_are_where_the_install_scripts_put_them(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("APPDATA", str(tmp_path))
    monkeypatch.setenv("XDG_DATA_HOME", str(tmp_path))

    [shortcut_file] = desktop.shortcut_files()

    if sys.platform == "win32":
        assert shortcut_file == tmp_path / "Microsoft/Windows/Start Menu/Programs/Menhir.lnk"
    else:
        assert shortcut_file == tmp_path / "applications" / "menhir.desktop"
