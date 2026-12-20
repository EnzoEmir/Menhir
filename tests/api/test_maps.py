from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from menhir.api.app import create_app
from menhir.core import database
from menhir.core.app_directories import AppDirectories
from menhir.core.models import BoundingBox, MapProject

FICTIONAL_AREA = BoundingBox(south=1.0, west=10.0, north=1.5, east=10.5)


@pytest.fixture
def directories(tmp_path: Path) -> AppDirectories:
    return AppDirectories(root=tmp_path)


@pytest.fixture
def client(directories: AppDirectories) -> TestClient:
    return TestClient(create_app(directories), base_url="http://127.0.0.1")


@pytest.fixture
def map_project(directories: AppDirectories, client: TestClient) -> MapProject:
    with database.open_database(directories.database_file) as connection:
        return database.create_map_project(connection, "Stonefield", FICTIONAL_AREA)


def test_maps_are_listed_with_their_area(client: TestClient, map_project: MapProject) -> None:
    [listed_map] = client.get("/api/maps").json()

    assert listed_map["id"] == map_project.id
    assert listed_map["name"] == "Stonefield"
    assert listed_map["status"] == "pending"
    assert listed_map["bounding_box"] == {"south": 1.0, "west": 10.0, "north": 1.5, "east": 10.5}


def test_tiles_are_read_in_pieces(
    client: TestClient, directories: AppDirectories, map_project: MapProject
) -> None:
    tiles_file = directories.tiles_file(map_project.id)
    tiles_file.parent.mkdir(parents=True)
    tiles_file.write_bytes(b"0123456789")

    piece = client.get(f"/api/maps/{map_project.id}/map.pmtiles", headers={"Range": "bytes=2-4"})

    assert piece.status_code == 206
    assert piece.content == b"234"


def test_map_without_tiles_is_not_found(client: TestClient, map_project: MapProject) -> None:
    assert client.get(f"/api/maps/{map_project.id}/map.pmtiles").status_code == 404
    assert client.get("/api/maps/999/map.pmtiles").status_code == 404
