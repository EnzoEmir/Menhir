import pytest
from fastapi.testclient import TestClient


def test_found_cities_have_their_size(client: TestClient) -> None:
    response = client.get("/api/cities", params={"name": "Stonefield", "language": "en"})

    town, district = response.json()
    assert town["name"] == "Stonefield, Fictional State"
    assert town["width_km"] == pytest.approx(3.1, abs=0.1)
    assert district["height_km"] == pytest.approx(222.6, abs=0.1)


def test_search_without_internet_is_reported(client: TestClient) -> None:
    response = client.get("/api/cities", params={"name": "offline", "language": "en"})

    assert response.status_code == 503
    assert response.json()["detail"] == "city_search_unavailable"
