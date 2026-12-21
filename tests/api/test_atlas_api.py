from typing import Any

import pytest
from fastapi.testclient import TestClient

from menhir.core import database
from menhir.core.app_directories import AppDirectories
from menhir.core.models import BoundingBox

TOWN = BoundingBox(south=-15.85, west=-47.95, north=-15.75, east=-47.85)
BLOCK = {"south": -15.81, "west": -47.91, "north": -15.79, "east": -47.89}


@pytest.fixture
def map_address(directories: AppDirectories, client: TestClient) -> str:
    with database.open_database(directories.database_file) as connection:
        map_project = database.create_map_project(connection, "Stonefield", TOWN)
    return f"/api/maps/{map_project.id}"


def preview(client: TestClient, map_address: str) -> list[dict[str, Any]]:
    return client.get(f"{map_address}/atlas").json()["areas"]


def test_every_map_starts_with_an_overview_of_its_area(
    client: TestClient, map_address: str
) -> None:
    [overview] = preview(client, map_address)

    assert overview["print_area"]["level"] == "regional"
    assert overview["print_area"]["scale"] == 25_000
    assert [page["number"] for page in overview["pages"]] == list(
        range(1, len(overview["pages"]) + 1)
    )
    assert len(preview(client, map_address)) == 1


def test_detail_pages_come_after_the_overview(client: TestClient, map_address: str) -> None:
    overview_pages = len(preview(client, map_address)[0]["pages"])

    response = client.post(f"{map_address}/print-areas", json={"bounding_box": BLOCK})

    assert response.status_code == 201
    assert response.json()["scale"] == 10_000
    _, detail = preview(client, map_address)
    assert detail["pages"][0]["number"] == overview_pages + 1


def test_detail_area_is_cut_to_the_map(client: TestClient, map_address: str) -> None:
    half_outside = {**BLOCK, "east": -47.0}

    created_area = client.post(f"{map_address}/print-areas", json={"bounding_box": half_outside})

    assert created_area.json()["bounding_box"]["east"] == TOWN.east


def test_scale_and_orientation_can_be_changed(client: TestClient, map_address: str) -> None:
    [overview] = preview(client, map_address)
    area_id = overview["print_area"]["id"]
    changes = {
        "bounding_box": overview["print_area"]["bounding_box"],
        "scale": 50_000,
        "orientation": "landscape",
    }

    assert client.put(f"/api/print-areas/{area_id}", json=changes).status_code == 200

    [changed_overview] = preview(client, map_address)
    assert changed_overview["print_area"]["scale"] == 50_000
    assert changed_overview["print_area"]["orientation"] == "landscape"


def test_area_with_too_many_pages_is_reported(
    client: TestClient, directories: AppDirectories
) -> None:
    # About 210 x 220 km, which at 1:5,000 would need about 10,000 pages.
    large_region = BoundingBox(south=-17, west=-49, north=-15, east=-47)
    with database.open_database(directories.database_file) as connection:
        map_project = database.create_map_project(connection, "Region", large_region)
    map_address = f"/api/maps/{map_project.id}"
    whole_region = {"south": -17, "west": -49, "north": -15, "east": -47}
    client.post(f"{map_address}/print-areas", json={"bounding_box": whole_region, "scale": 5_000})

    overview, too_detailed = preview(client, map_address)

    assert too_detailed["has_too_many_pages"] is True
    assert too_detailed["pages"] == []
    assert overview["has_too_many_pages"] is False


def test_detail_area_can_be_deleted_but_not_the_overview(
    client: TestClient, map_address: str
) -> None:
    [overview] = preview(client, map_address)
    detail_id = client.post(f"{map_address}/print-areas", json={"bounding_box": BLOCK}).json()["id"]

    assert client.delete(f"/api/print-areas/{detail_id}").status_code == 204
    overview_id = overview["print_area"]["id"]
    assert client.delete(f"/api/print-areas/{overview_id}").status_code == 422
    assert len(preview(client, map_address)) == 1


@pytest.mark.parametrize(
    "invalid_area",
    [
        {"bounding_box": BLOCK, "scale": 12_345},
        {"bounding_box": {"south": 10, "west": 10, "north": 11, "east": 11}},
        {"bounding_box": BLOCK, "orientation": "upside_down"},
    ],
)
def test_invalid_detail_area_is_refused(
    client: TestClient, map_address: str, invalid_area: dict[str, Any]
) -> None:
    assert client.post(f"{map_address}/print-areas", json=invalid_area).status_code == 422
