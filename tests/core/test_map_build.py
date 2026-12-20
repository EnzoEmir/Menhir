from pathlib import Path

import pytest

from menhir.core import database, map_build
from menhir.core.app_directories import AppDirectories
from menhir.core.http_client import create_http_client
from menhir.core.map_build import BuildProgress, BuildStage, build_map
from menhir.core.map_tools import MapTools
from menhir.core.models import BoundingBox, MapProject


@pytest.fixture
def directories(tmp_path: Path) -> AppDirectories:
    return AppDirectories(root=tmp_path)


@pytest.fixture
def map_project(directories: AppDirectories) -> MapProject:
    area = BoundingBox(south=1.0, west=10.0, north=1.5, east=10.5)
    with database.open_database(directories.database_file) as connection:
        return database.create_map_project(connection, "Stonefield", area)


@pytest.fixture
def performed_steps(monkeypatch: pytest.MonkeyPatch) -> list[str]:
    steps: list[str] = []

    def replace_step(name: str, result: object = None) -> None:
        def perform(*_: object) -> object:
            steps.append(name)
            return result

        monkeypatch.setattr(map_build, name, perform)

    replace_step("install_java")
    replace_step("install_planetiler")
    replace_step("find_smallest_extract")
    replace_step("download_extract", Path("region.osm.pbf"))
    replace_step("clip_extract")
    replace_step("generate_map_tiles")
    return steps


def test_stages_run_in_order(
    directories: AppDirectories, map_project: MapProject, performed_steps: list[str]
) -> None:
    reports: list[BuildProgress] = []

    build_map(directories, create_http_client(), map_project, reports.append, lambda: None)

    assert [report.stage for report in reports] == list(BuildStage)
    assert performed_steps == [
        "install_java",
        "install_planetiler",
        "find_smallest_extract",
        "download_extract",
        "clip_extract",
        "generate_map_tiles",
    ]


def test_installed_tools_are_reused(
    directories: AppDirectories,
    map_project: MapProject,
    performed_steps: list[str],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    installed_tools = MapTools(Path("java"), Path("planetiler.jar"))
    monkeypatch.setattr(map_build, "find_map_tools", lambda _: installed_tools)

    build_map(directories, create_http_client(), map_project, lambda _: None, lambda: None)

    assert performed_steps[0] == "find_smallest_extract"


def test_cancelling_prevents_the_next_stage(
    directories: AppDirectories, map_project: MapProject, performed_steps: list[str]
) -> None:
    def cancel_after_download() -> None:
        if "download_extract" in performed_steps:
            raise KeyboardInterrupt

    with pytest.raises(KeyboardInterrupt):
        build_map(
            directories, create_http_client(), map_project, lambda _: None, cancel_after_download
        )

    assert "clip_extract" not in performed_steps
