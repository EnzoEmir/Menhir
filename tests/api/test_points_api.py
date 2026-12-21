from typing import Any

import pytest
from fastapi.testclient import TestClient

from menhir.core import database
from menhir.core.app_directories import AppDirectories
from menhir.core.models import BoundingBox

DETAILS = {"name": "Lighthouse", "icon": "star", "color": "#c0392b", "notes": "Open at night"}
LIGHTHOUSE = {"details": DETAILS, "latitude": 1.2, "longitude": 10.3}


@pytest.fixture
def points_address(directories: AppDirectories, client: TestClient) -> str:
    area = BoundingBox(south=1.0, west=10.0, north=1.5, east=10.5)
    with database.open_database(directories.database_file) as connection:
        map_project = database.create_map_project(connection, "Stonefield", area)
    return f"/api/maps/{map_project.id}/points"


def test_created_point_is_listed(client: TestClient, points_address: str) -> None:
    created_point = client.post(points_address, json=LIGHTHOUSE).json()

    assert created_point["details"] == DETAILS
    assert client.get(points_address).json() == [created_point]


def test_point_can_be_edited_and_moved(client: TestClient, points_address: str) -> None:
    point_id = client.post(points_address, json=LIGHTHOUSE).json()["id"]
    new_details = {**DETAILS, "name": "Old lighthouse", "notes": ""}

    client.put(
        f"/api/points/{point_id}",
        json={"details": new_details, "latitude": 1.4, "longitude": 10.4},
    )

    [edited_point] = client.get(points_address).json()
    assert edited_point["id"] == point_id
    assert edited_point["details"] == new_details
    assert (edited_point["latitude"], edited_point["longitude"]) == (1.4, 10.4)


def test_deleted_point_is_gone(client: TestClient, points_address: str) -> None:
    point_id = client.post(points_address, json=LIGHTHOUSE).json()["id"]

    assert client.delete(f"/api/points/{point_id}").status_code == 204
    assert client.get(points_address).json() == []


@pytest.mark.parametrize(
    "invalid_change",
    [
        {"latitude": 1.6},
        {"latitude": 91},
        {"details": {**DETAILS, "name": " "}},
        {"details": {**DETAILS, "color": "red"}},
        {"details": {**DETAILS, "icon": "../../secret"}},
    ],
)
def test_invalid_point_is_refused(
    client: TestClient, points_address: str, invalid_change: dict[str, Any]
) -> None:
    point_id = client.post(points_address, json=LIGHTHOUSE).json()["id"]
    invalid_point = {**LIGHTHOUSE, **invalid_change}

    assert client.post(points_address, json=invalid_point).status_code == 422
    assert client.put(f"/api/points/{point_id}", json=invalid_point).status_code == 422

    [unchanged_point] = client.get(points_address).json()
    assert unchanged_point["details"] == DETAILS
    assert unchanged_point["latitude"] == 1.2


def test_unknown_map_or_point_is_not_found(client: TestClient) -> None:
    assert client.get("/api/maps/999/points").status_code == 404
    assert client.post("/api/maps/999/points", json=LIGHTHOUSE).status_code == 404
    assert client.put("/api/points/999", json=LIGHTHOUSE).status_code == 404


def test_places_are_exported_as_a_file_named_after_the_map(
    client: TestClient, points_address: str
) -> None:
    client.post(points_address, json=LIGHTHOUSE)

    response = client.get(f"{points_address}/export/kml")

    assert response.status_code == 200
    assert response.headers["content-type"] == "application/vnd.google-earth.kml+xml"
    assert response.headers["content-disposition"] == "attachment; filename*=UTF-8''Stonefield.kml"
    assert "<name>Lighthouse</name>" in response.text


def test_places_of_a_missing_map_are_not_exported(client: TestClient) -> None:
    response = client.get("/api/maps/99/points/export/gpx")

    assert response.status_code == 404
    assert response.json()["detail"] == "map_not_found"


def test_only_kml_and_gpx_files_are_exported(client: TestClient, points_address: str) -> None:
    assert client.get(f"{points_address}/export/exe").status_code == 422
