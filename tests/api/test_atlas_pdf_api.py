import threading
import time
from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient

from menhir.api import atlas, atlas_builder
from menhir.core import database
from menhir.core.app_directories import AppDirectories
from menhir.core.models import (
    AcceptedPlace,
    AppSettings,
    BoundingBox,
    MapProject,
    Point,
    PointDetails,
    PrintFormat,
)
from menhir.core.print_atlas.atlas_plan import PlannedArea
from menhir.core.print_atlas.renderer import PrintBrowserError
from menhir.core.print_atlas.sheets import sheets_of

TOWN = BoundingBox(south=-15.85, west=-47.95, north=-15.75, east=-47.85)


class FakeRenderer:
    """Draws the sheets one by one when the test allows it, and writes a tiny PDF."""

    def __init__(self) -> None:
        self.may_draw = threading.Event()
        self.server_addresses: list[str] = []
        self.point_names: list[str] = []
        self.pdf_files: list[str] = []

    def render_atlas(
        self,
        directories: AppDirectories,
        server_address: str,
        map_project: MapProject,
        planned_areas: list[PlannedArea],
        points: list[Point],
        pdf_file: Path,
        report_progress: Callable[[int], None],
        stop_if_cancelled: Callable[[], None],
        print_format: PrintFormat = PrintFormat.ATLAS,
    ) -> None:
        self.server_addresses.append(server_address)
        self.pdf_files.append(pdf_file.name)
        self.point_names += [point.details.name for point in points]
        for drawn_count in range(1, len(sheets_of(planned_areas)) + 1):
            while not self.may_draw.wait(0.02):
                stop_if_cancelled()
            report_progress(drawn_count)
        pdf_file.parent.mkdir(parents=True, exist_ok=True)
        pdf_file.write_bytes(b"%PDF-1.4 fictional")


@pytest.fixture
def renderer(monkeypatch: pytest.MonkeyPatch) -> FakeRenderer:
    fake = FakeRenderer()
    monkeypatch.setattr(atlas_builder.renderer, "render_atlas", fake.render_atlas)
    monkeypatch.setattr(atlas_builder.renderer, "install_print_browser", lambda _: None)
    return fake


@pytest.fixture
def map_address(directories: AppDirectories, client: TestClient, renderer: FakeRenderer) -> str:
    with database.open_database(directories.database_file) as connection:
        map_project = database.create_map_project(connection, "Stonefield", TOWN)
    address = f"/api/maps/{map_project.id}"
    client.get(f"{address}/atlas")
    return address


def progress_when(
    client: TestClient, map_address: str, condition: Callable[[dict[str, Any]], bool]
) -> dict[str, Any]:
    for _ in range(250):
        progress = client.get(f"{map_address}/atlas/pdf/progress").json()
        if condition(progress):
            return progress
        time.sleep(0.02)
    raise AssertionError(f"never reached the expected progress: {progress}")


def test_pdf_is_made_sheet_by_sheet(
    client: TestClient, map_address: str, renderer: FakeRenderer
) -> None:
    assert client.get(f"{map_address}/atlas/pdf/progress").json()["has_pdf"] is False

    assert client.post(f"{map_address}/atlas/pdf").status_code == 202
    drawing = progress_when(client, map_address, lambda p: p["stage"] == "drawing_sheets")
    assert drawing["drawn_sheets"] == 0
    assert drawing["total_sheets"] > 0

    renderer.may_draw.set()
    ready = progress_when(client, map_address, lambda p: p["stage"] == "ready")
    assert ready["has_pdf"] is True
    assert ready["drawn_sheets"] == ready["total_sheets"]
    assert renderer.server_addresses == ["http://127.0.0.1"]


def test_pdf_can_be_cancelled(client: TestClient, map_address: str) -> None:
    client.post(f"{map_address}/atlas/pdf")
    progress_when(client, map_address, lambda p: p["stage"] == "drawing_sheets")

    assert client.delete(f"{map_address}/atlas/pdf/progress").status_code == 204

    assert client.get(f"{map_address}/atlas/pdf/progress").json() == {
        "print_format": None,
        "stage": None,
        "drawn_sheets": 0,
        "total_sheets": 0,
        "failure": None,
        "has_pdf": False,
    }


def test_only_one_pdf_is_made_at_a_time(client: TestClient, map_address: str) -> None:
    client.post(f"{map_address}/atlas/pdf")

    response = client.post(f"{map_address}/atlas/pdf")

    assert response.status_code == 409
    assert response.json()["detail"] == "another_atlas_is_being_made"


def test_missing_browser_is_explained(
    client: TestClient, map_address: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    def fail_to_install(_: AppDirectories) -> None:
        raise PrintBrowserError("no internet")

    monkeypatch.setattr(atlas_builder.renderer, "install_print_browser", fail_to_install)
    client.post(f"{map_address}/atlas/pdf")

    failed = progress_when(client, map_address, lambda p: p["stage"] == "failed")

    assert failed["failure"] == "browser_unavailable"


def test_ready_pdf_opens_in_the_default_app(
    client: TestClient,
    map_address: str,
    renderer: FakeRenderer,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    opened_files: list[Path] = []
    monkeypatch.setattr(atlas, "open_with_default_app", opened_files.append)
    assert client.post(f"{map_address}/atlas/pdf/open").status_code == 404

    renderer.may_draw.set()
    client.post(f"{map_address}/atlas/pdf")
    progress_when(client, map_address, lambda p: p["stage"] == "ready")

    assert client.post(f"{map_address}/atlas/pdf/open").status_code == 204
    assert [file.name for file in opened_files] == ["atlas.pdf"]


def test_places_hidden_on_the_map_are_left_out_of_the_atlas(
    directories: AppDirectories, client: TestClient, map_address: str, renderer: FakeRenderer
) -> None:
    map_id = int(map_address.rsplit("/", 1)[1])
    pharmacy = AcceptedPlace(
        "node/1", "pharmacy", PointDetails("Corner Pharmacy", "pharmacy", "#2e7d32"), -15.8, -47.9
    )
    with database.open_database(directories.database_file) as connection:
        database.create_manual_point(
            connection, map_id, PointDetails("Home", "home", "#c62828"), -15.8, -47.9
        )
        database.create_osm_points(connection, map_id, [pharmacy])
        database.save_settings(connection, AppSettings(hidden_layer_groups=("pharmacy",)))

    renderer.may_draw.set()
    client.post(f"{map_address}/atlas/pdf")
    progress_when(client, map_address, lambda p: p["stage"] == "ready")

    assert renderer.point_names == ["Home"]


def test_wall_map_is_saved_apart_from_the_atlas(
    client: TestClient, map_address: str, renderer: FakeRenderer
) -> None:
    renderer.may_draw.set()

    client.post(f"{map_address}/atlas/pdf", params={"print_format": "wall_map"})
    ready = progress_when(
        client,
        map_address,
        lambda p: p["stage"] == "ready",
    )

    assert ready["print_format"] == "wall_map"
    assert renderer.pdf_files == ["wall-map.pdf"]
    wall_map = client.get(f"{map_address}/atlas/pdf/progress", params={"print_format": "wall_map"})
    assert wall_map.json()["has_pdf"] is True
    assert client.get(f"{map_address}/atlas/pdf/progress").json()["has_pdf"] is False
