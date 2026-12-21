from typing import Any

import pytest
from fastapi.testclient import TestClient

from menhir.core import database
from menhir.core.app_directories import AppDirectories
from tests.fixtures.build_fictional_map import TOWN_AREA
from tests.fixtures.fictional_places import write_fictional_places

PHARMACIES_NEARBY = {
    "category": "pharmacy",
    "latitude": TOWN_AREA.south + 0.015,
    "longitude": TOWN_AREA.west + 0.015,
    "radius_km": 10,
    "max_results": 50,
}


@pytest.fixture
def map_address(directories: AppDirectories, client: TestClient) -> str:
    with database.open_database(directories.database_file) as connection:
        map_project = database.create_map_project(connection, "Stonefield", TOWN_AREA)
    directories.map_directory(map_project.id).mkdir(parents=True)
    write_fictional_places(directories.clipped_extract(map_project.id))
    return f"/api/maps/{map_project.id}"


def parameters_with(**changes: object) -> dict[str, object]:
    """Return the search parameters with these changes. A change to None removes it."""
    parameters = {**PHARMACIES_NEARBY, **changes}
    return {name: value for name, value in parameters.items() if value is not None}


def search(client: TestClient, map_address: str, **changes: object) -> dict[str, Any]:
    response = client.get(f"{map_address}/found-places", params=parameters_with(**changes))
    assert response.status_code == 200
    return response.json()


def accept(client: TestClient, map_address: str, found_place: dict[str, Any]) -> list[Any]:
    accepted_place = {
        "osm_id": found_place["osm_id"],
        "category": found_place["category"],
        "details": {"name": "Moss Pharmacy", "icon": "pharmacy", "color": "#2e7d32"},
        "latitude": found_place["latitude"],
        "longitude": found_place["longitude"],
    }
    response = client.post(f"{map_address}/accepted-places", json=[accepted_place])
    assert response.status_code == 201
    return response.json()


def test_nearest_places_come_first_with_the_total(client: TestClient, map_address: str) -> None:
    results = search(client, map_address, max_results=2)

    assert [place["name"] for place in results["places"]] == ["Moss Pharmacy", "Granite Pharmacy"]
    assert results["total_count"] == 3


def test_searching_saves_nothing(client: TestClient, map_address: str) -> None:
    search(client, map_address)

    assert client.get(f"{map_address}/points").json() == []


def test_accepted_place_is_saved_and_not_offered_again(
    client: TestClient, map_address: str
) -> None:
    nearest_place = search(client, map_address)["places"][0]

    [saved_place] = accept(client, map_address, nearest_place)

    assert saved_place["category"] == "pharmacy"
    assert client.get(f"{map_address}/points").json() == [saved_place]
    assert search(client, map_address)["total_count"] == 2
    assert accept(client, map_address, nearest_place) == []


@pytest.mark.parametrize(
    "invalid_change",
    [
        {"category": "casino"},
        {"category": "other"},
        {"category": None, "text": "  "},
        {"category": "pharmacy", "text": "bakery"},
        {"radius_km": 0},
        {"max_results": 0},
    ],
)
def test_invalid_search_is_refused(
    client: TestClient, map_address: str, invalid_change: dict[str, Any]
) -> None:
    response = client.get(f"{map_address}/found-places", params=parameters_with(**invalid_change))

    assert response.status_code == 422


def test_search_in_an_unknown_map_is_not_found(client: TestClient) -> None:
    response = client.get("/api/maps/999/found-places", params=PHARMACIES_NEARBY)

    assert response.status_code == 404


def test_free_search_finds_by_name(client: TestClient, map_address: str) -> None:
    results = search(client, map_address, category=None, text="granite")

    assert [place["name"] for place in results["places"]] == ["Granite Pharmacy"]


def test_online_search_without_internet_is_explained(client: TestClient, map_address: str) -> None:
    response = client.get(f"{map_address}/found-places", params=parameters_with(online=True))

    assert response.status_code == 503
    assert response.json()["detail"] == "online_search_unavailable"
