import shutil
import stat
from pathlib import Path

import pytest

from menhir.core import removal
from menhir.core.app_directories import AppDirectories
from menhir.core.removal import ATTEMPTS, RemovalError, remove_everything


def create_file(path: Path) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("fictional", encoding="utf-8")
    return path


@pytest.fixture
def directories(tmp_path: Path) -> AppDirectories:
    directories = AppDirectories(root=tmp_path / "project")
    create_file(directories.database_file)
    create_file(directories.tiles_file(1))
    create_file(directories.tools / "planetiler.jar")
    create_file(directories.tools / "playwright" / "chromium" / "chrome.exe")
    create_file(directories.tools / "python" / "python.exe")
    create_file(directories.tools / "uv-cache" / "package.whl")
    return directories


def test_maps_places_tools_and_shortcut_are_deleted(
    tmp_path: Path, directories: AppDirectories
) -> None:
    shortcut_file = create_file(tmp_path / "menu" / "Menhir.lnk")
    code_file = create_file(directories.root / "src" / "app.py")

    remove_everything(directories, [shortcut_file])

    assert not directories.data.exists()
    assert not shortcut_file.exists()
    assert sorted(tool.name for tool in directories.tools.iterdir()) == ["python", "uv-cache"]
    # Deleting the project folder is up to the person.
    assert code_file.exists()


def test_missing_shortcut_and_data_are_not_a_problem(tmp_path: Path) -> None:
    directories = AppDirectories(root=tmp_path / "project")

    remove_everything(directories, [tmp_path / "menu" / "Menhir.lnk"])

    assert not directories.data.exists()


def test_read_only_files_are_deleted(directories: AppDirectories) -> None:
    read_only_file = create_file(directories.data / "cache" / "read-only.txt")
    read_only_file.chmod(stat.S_IREAD)

    remove_everything(directories, [])

    assert not directories.data.exists()


def test_files_still_in_use_are_tried_again(
    directories: AppDirectories, monkeypatch: pytest.MonkeyPatch
) -> None:
    attempts_left_to_fail = 2
    real_rmtree = shutil.rmtree

    def rmtree_after_the_window_closes(path: Path, **options: object) -> None:
        nonlocal attempts_left_to_fail
        if path == directories.data and attempts_left_to_fail:
            attempts_left_to_fail -= 1
            raise PermissionError("in use")
        real_rmtree(path, **options)

    monkeypatch.setattr(removal.shutil, "rmtree", rmtree_after_the_window_closes)
    waits: list[float] = []

    remove_everything(directories, [], wait=waits.append)

    assert not directories.data.exists()
    assert len(waits) == 2


def test_files_that_stay_in_use_stop_the_removal(
    directories: AppDirectories, monkeypatch: pytest.MonkeyPatch
) -> None:
    def rmtree_never(path: Path, **options: object) -> None:
        raise PermissionError("in use")

    monkeypatch.setattr(removal.shutil, "rmtree", rmtree_never)
    waits: list[float] = []

    with pytest.raises(RemovalError):
        remove_everything(directories, [], wait=waits.append)

    assert len(waits) == ATTEMPTS - 1
