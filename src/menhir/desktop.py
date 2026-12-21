import logging
import socket
import sys
import threading
import webbrowser
from collections.abc import Callable
from pathlib import Path
from typing import TYPE_CHECKING

import uvicorn

from menhir.api.app import LOCAL_HOST, WEB_DIRECTORY, create_app
from menhir.api.open_pages import OpenPages
from menhir.core.app_directories import AppDirectories

if TYPE_CHECKING:
    # Only installed on Windows.
    from webview import Window

WINDOW_ICON = WEB_DIRECTORY / "static" / "icons" / "menhir.ico"


def main() -> None:
    directories = AppDirectories()
    _start_log(directories)
    try:
        with socket.create_server((LOCAL_HOST, 0)) as listener:
            if sys.platform == "win32":
                run_in_window(directories, listener)
            else:
                run_in_browser(directories, listener)
    except Exception:
        logging.exception("Menhir stopped because of an unexpected error")
        raise


def run_in_window(directories: AppDirectories, listener: socket.socket) -> None:
    # Only installed on Windows.
    import webview

    server = _create_server(directories)
    server_thread = threading.Thread(target=server.run, kwargs={"sockets": [listener]})
    server_thread.start()
    try:
        window = webview.create_window(
            "Menhir",
            _address_of(listener),
            width=1280,
            height=800,
            min_size=(640, 480),
            js_api=WindowApi(lambda file_name: _choose_where_to_save(window, file_name)),
        )
        webview.start(
            private_mode=False,
            storage_path=str(directories.window_storage),
            icon=str(WINDOW_ICON),
        )
    finally:
        server.should_exit = True
        server_thread.join()


class WindowApi:
    """What the page can ask of the window, as window.pywebview.api in JavaScript."""

    def __init__(self, choose_where_to_save: Callable[[str], Path | None]) -> None:
        self._choose_where_to_save = choose_where_to_save

    def save_text_file(self, file_name: str, text: str) -> bool:
        """Ask where to save the file, then save it. False if the person cancels."""
        target = self._choose_where_to_save(file_name)
        if target is None:
            return False
        target.write_bytes(text.encode("utf-8"))
        return True


def _choose_where_to_save(window: "Window", file_name: str) -> Path | None:
    import webview

    extension = Path(file_name).suffix
    downloads = Path.home() / "Downloads"
    chosen = window.create_file_dialog(
        webview.FileDialog.SAVE,
        directory=str(downloads) if downloads.is_dir() else "",
        save_filename=file_name,
        file_types=(f"{extension[1:].upper()} (*{extension})",),
    )
    return Path(chosen[0]) if chosen else None


def run_in_browser(directories: AppDirectories, listener: socket.socket) -> None:
    def stop_server() -> None:
        server.should_exit = True

    def open_browser() -> None:
        if not webbrowser.open(_address_of(listener)):
            logging.error("No web browser was found to show the app")
            stop_server()

    server = _create_server(directories, OpenPages(stop_server))
    # In the background, because some browsers only return control after they are closed.
    threading.Thread(target=open_browser, daemon=True).start()
    server.run(sockets=[listener])


def _start_log(directories: AppDirectories) -> None:
    # The app has no console, so this file is the only place where errors show up.
    directories.data.mkdir(parents=True, exist_ok=True)
    logging.basicConfig(
        filename=directories.log_file,
        filemode="w",
        encoding="utf-8",
        level=logging.WARNING,
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    )


def _create_server(
    directories: AppDirectories, open_pages: OpenPages | None = None
) -> uvicorn.Server:
    return uvicorn.Server(
        uvicorn.Config(
            create_app(directories, open_pages),
            # The default one writes to the console, which does not exist here.
            log_config=None,
            timeout_graceful_shutdown=2,
        )
    )


def _address_of(listener: socket.socket) -> str:
    return f"http://{LOCAL_HOST}:{listener.getsockname()[1]}"


if __name__ == "__main__":
    main()
