import time
from typing import Any

import pytest
from fastapi.testclient import TestClient

from menhir.api.app import create_app
from menhir.core import database
from menhir.core.app_directories import AppDirectories
from menhir.core.file_download import DownloadError, NotEnoughSpaceError
from menhir.core.models import BoundingBox, MapProject, MapStatus
from menhir.core.osm_download import AreaNotCoveredError
from menhir.core.tiles import MapGenerationError
from tests.fakes import FakeMapBuild

TOWN_AREA = {"south": 1.0, "west": 10.0, "north": 1.1, "east": 10.1}
NEW_MAP = {"name": "Stonefield", "city_area": TOWN_AREA, "margin_km": 5}


@pytest.fixture
def map_project(directories: AppDirectories, client: TestClient) -> MapProject:
    with database.open_database(directories.database_file) as connection:
        return database.create_map_project(connection, "Stonefield", BoundingBox(**TOWN_AREA))


def create_map(client: TestClient) -> int:
    response = client.post("/api/maps", json=NEW_MAP)
    assert response.status_code == 201
    return response.json()["id"]


def wait_until_build_ends(client: TestClient, map_project_id: int) -> dict[str, Any]:
    for _ in range(200):
        build = client.get(f"/api/maps/{map_project_id}/build").json()
        if build["status"] != "processing":
            return build
        time.sleep(0.02)
    raise AssertionError("the build never ended")


def test_maps_are_listed_with_their_area(client: TestClient, map_project: MapProject) -> None:
    [listed_map] = client.get("/api/maps").json()

    assert listed_map["id"] == map_project.id
    assert listed_map["name"] == "Stonefield"
    assert listed_map["bounding_box"] == TOWN_AREA


def test_new_map_covers_the_city_and_its_margin(client: TestClient) -> None:
    created_map = client.post("/api/maps", json=NEW_MAP).json()

    assert created_map["status"] == "processing"
    assert created_map["bounding_box"]["south"] == pytest.approx(1.0 - 5 / 111.32)
    assert created_map["bounding_box"]["east"] == pytest.approx(10.1 + 5 / 111.32, abs=1e-4)


def test_build_reports_progress_and_then_becomes_ready(
    client: TestClient, map_build: FakeMapBuild
) -> None:
    map_project_id = create_map(client)
    time.sleep(0.1)

    running_build = client.get(f"/api/maps/{map_project_id}/build").json()
    assert running_build["status"] == "processing"
    assert running_build["progress"] == {
        "stage": "downloading_region",
        "downloaded_bytes": 50_000_000,
        "total_bytes": 200_000_000,
    }

    map_build.finish()
    assert wait_until_build_ends(client, map_project_id)["status"] == "ready"
    assert client.get(f"/api/maps/{map_project_id}/map.pmtiles").status_code == 200


@pytest.mark.parametrize(
    ("error", "expected_failure"),
    [
        (DownloadError(), "download_failed"),
        (AreaNotCoveredError(), "area_not_covered"),
        (NotEnoughSpaceError(), "disk_full"),
        (OSError(28, "No space left on device"), "disk_full"),
        (MapGenerationError(), "drawing_failed"),
        (RuntimeError(), "unexpected"),
    ],
)
def test_failed_build_gives_the_reason(
    client: TestClient, map_build: FakeMapBuild, error: Exception, expected_failure: str
) -> None:
    map_project_id = create_map(client)
    map_build.fail(error)

    failed_build = wait_until_build_ends(client, map_project_id)

    assert failed_build["status"] == "failed"
    assert failed_build["failure"] == expected_failure


def test_failed_build_can_be_retried(client: TestClient, map_build: FakeMapBuild) -> None:
    map_project_id = create_map(client)
    map_build.fail(DownloadError())
    wait_until_build_ends(client, map_project_id)
    map_build.wait_again()

    assert client.post(f"/api/maps/{map_project_id}/build").status_code == 202

    map_build.finish()
    assert wait_until_build_ends(client, map_project_id)["status"] == "ready"


def test_only_one_map_is_built_at_a_time(client: TestClient) -> None:
    create_map(client)

    second_response = client.post("/api/maps", json=NEW_MAP)

    assert second_response.status_code == 409
    assert second_response.json()["detail"] == "another_map_is_being_built"
    assert len(client.get("/api/maps").json()) == 1


def test_deleting_a_map_cancels_its_build_and_removes_its_files(
    client: TestClient, directories: AppDirectories, map_build: FakeMapBuild
) -> None:
    cancelled_map_id = create_map(client)
    assert client.delete(f"/api/maps/{cancelled_map_id}").status_code == 204

    map_build.finish()
    finished_map_id = create_map(client)
    wait_until_build_ends(client, finished_map_id)
    assert client.delete(f"/api/maps/{finished_map_id}").status_code == 204

    assert client.get("/api/maps").json() == []
    assert not directories.map_directory(finished_map_id).exists()


def test_map_left_unfinished_by_a_closed_app_can_be_retried(
    client: TestClient, directories: AppDirectories, map_project: MapProject
) -> None:
    with database.open_database(directories.database_file) as connection:
        database.update_map_project_status(connection, map_project.id, MapStatus.PROCESSING)

    with TestClient(create_app(directories), base_url="http://127.0.0.1") as reopened_app:
        build = reopened_app.get(f"/api/maps/{map_project.id}/build").json()

    assert build == {
        "status": "failed",
        "progress": None,
        "failure": "interrupted",
        "is_update": False,
        "update_failure": None,
    }


@pytest.mark.parametrize(
    "invalid_change",
    [
        {"name": "   "},
        {"margin_km": -1},
        {"city_area": {"south": 2, "west": 10, "north": 1, "east": 11}},
        {"city_area": {"south": 1, "west": 10, "north": 5, "east": 14}},
    ],
)
def test_invalid_map_is_refused(client: TestClient, invalid_change: dict[str, Any]) -> None:
    assert client.post("/api/maps", json={**NEW_MAP, **invalid_change}).status_code == 422
    assert client.get("/api/maps").json() == []


def test_tiles_are_read_in_pieces(
    client: TestClient, directories: AppDirectories, map_project: MapProject
) -> None:
    tiles_file = directories.tiles_file(map_project.id)
    tiles_file.parent.mkdir(parents=True)
    tiles_file.write_bytes(b"0123456789")

    piece = client.get(f"/api/maps/{map_project.id}/map.pmtiles", headers={"Range": "bytes=2-4"})

    assert piece.status_code == 206
    assert piece.content == b"234"


def test_unknown_map_is_not_found(client: TestClient, map_project: MapProject) -> None:
    assert client.get(f"/api/maps/{map_project.id}/map.pmtiles").status_code == 404
    assert client.get("/api/maps/999/build").status_code == 404
    assert client.post("/api/maps/999/build").status_code == 404
    assert client.delete("/api/maps/999").status_code == 404


def ready_map_with_places(client: TestClient, map_build: FakeMapBuild) -> int:
    map_project_id = create_map(client)
    map_build.finish()
    wait_until_build_ends(client, map_project_id)
    place = {
        "details": {"name": "Lighthouse", "icon": "star", "color": "#c0392b", "notes": ""},
        "latitude": 1.05,
        "longitude": 10.05,
    }
    client.post(f"/api/maps/{map_project_id}/points", json=place)
    map_build.wait_again()
    return map_project_id


def test_update_draws_the_map_again_with_newer_data_and_keeps_the_places(
    client: TestClient, map_build: FakeMapBuild
) -> None:
    map_project_id = ready_map_with_places(client, map_build)

    assert client.post(f"/api/maps/{map_project_id}/update").status_code == 202
    updating = client.get(f"/api/maps/{map_project_id}/build").json()
    assert (updating["status"], updating["is_update"]) == ("processing", True)

    map_build.finish()
    updated = wait_until_build_ends(client, map_project_id)
    assert (updated["status"], updated["update_failure"]) == ("ready", None)
    assert map_build.refreshed_data == [False, True]
    places = client.get(f"/api/maps/{map_project_id}/points").json()
    assert [place["details"]["name"] for place in places] == ["Lighthouse"]


def test_failed_update_keeps_the_map_ready_and_says_why(
    client: TestClient, map_build: FakeMapBuild
) -> None:
    map_project_id = ready_map_with_places(client, map_build)
    client.post(f"/api/maps/{map_project_id}/update")

    map_build.fail(DownloadError())

    failed_update = wait_until_build_ends(client, map_project_id)
    assert failed_update["status"] == "ready"
    assert failed_update["failure"] is None
    assert failed_update["update_failure"] == "download_failed"
    assert client.get(f"/api/maps/{map_project_id}/map.pmtiles").status_code == 200


def test_cancelled_update_keeps_the_map(client: TestClient, map_build: FakeMapBuild) -> None:
    map_project_id = ready_map_with_places(client, map_build)
    client.post(f"/api/maps/{map_project_id}/update")

    assert client.delete(f"/api/maps/{map_project_id}/build").status_code == 204

    cancelled_update = client.get(f"/api/maps/{map_project_id}/build").json()
    assert cancelled_update["status"] == "ready"
    assert cancelled_update["update_failure"] == "interrupted"
    assert len(client.get("/api/maps").json()) == 1


def test_map_that_is_not_ready_cannot_be_updated(client: TestClient) -> None:
    map_project_id = create_map(client)

    response = client.post(f"/api/maps/{map_project_id}/update")

    assert response.status_code == 409
    assert response.json()["detail"] == "map_not_ready"


def test_cancelling_a_new_map_build_this_way_does_nothing(
    client: TestClient, map_build: FakeMapBuild
) -> None:
    map_project_id = create_map(client)

    assert client.delete(f"/api/maps/{map_project_id}/build").status_code == 204

    assert client.get(f"/api/maps/{map_project_id}/build").json()["status"] == "processing"
    map_build.finish()


def test_update_stopped_by_a_closed_app_leaves_the_map_ready(
    directories: AppDirectories, map_project: MapProject
) -> None:
    directories.tiles_file(map_project.id).parent.mkdir(parents=True)
    directories.tiles_file(map_project.id).write_bytes(b"previous map")
    with database.open_database(directories.database_file) as connection:
        database.update_map_project_status(connection, map_project.id, MapStatus.PROCESSING)

    create_app(directories)

    with database.open_database(directories.database_file) as connection:
        reopened_map = database.get_map_project(connection, map_project.id)
    assert reopened_map is not None
    assert reopened_map.status is MapStatus.READY


def test_data_date_is_unknown_without_dated_data(
    client: TestClient, map_project: MapProject
) -> None:
    assert client.get(f"/api/maps/{map_project.id}/data").json() == {"data_date": None}
