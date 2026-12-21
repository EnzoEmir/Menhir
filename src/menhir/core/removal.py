import shutil
import stat
import time
from collections.abc import Callable
from pathlib import Path

from menhir.core.app_directories import AppDirectories

# The app runs on these until its very end, so they go when the project folder is deleted.
TOOLS_IN_USE = ("python", "uv-cache")
# Files of a window that just closed may stay locked for a moment.
ATTEMPTS = 20
SECONDS_BETWEEN_ATTEMPTS = 0.5


class RemovalError(Exception):
    """Something could not be deleted."""


def remove_everything(
    directories: AppDirectories,
    shortcut_files: list[Path],
    wait: Callable[[float], None] = time.sleep,
) -> None:
    """Delete the maps, places, settings, downloaded tools and menu shortcuts of the app.

    Must run after the app has stopped, since it deletes the database and the log too.
    """
    for shortcut_file in shortcut_files:
        _remove_with_retries(shortcut_file, wait)
    if directories.tools.is_dir():
        for tool in directories.tools.iterdir():
            if tool.name not in TOOLS_IN_USE:
                _remove_with_retries(tool, wait)
    _remove_with_retries(directories.data, wait)


def _remove_with_retries(path: Path, wait: Callable[[float], None]) -> None:
    for attempt in range(1, ATTEMPTS + 1):
        try:
            _remove(path)
            return
        except OSError as error:
            if attempt == ATTEMPTS:
                raise RemovalError(f"Could not delete {path}") from error
            wait(SECONDS_BETWEEN_ATTEMPTS)


def _remove(path: Path) -> None:
    if not path.exists() and not path.is_symlink():
        return
    if path.is_dir() and not path.is_symlink() and not path.is_junction():
        shutil.rmtree(path, onexc=_remove_read_only)
    else:
        path.unlink()


def _remove_read_only(
    function: Callable[[str], object], failed_path: str, error: BaseException
) -> None:
    # Windows refuses to delete read-only files, which some downloaded tools contain.
    if not isinstance(error, PermissionError):
        raise error
    Path(failed_path).chmod(stat.S_IWRITE)
    function(failed_path)
