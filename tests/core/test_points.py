import sqlite3
from datetime import UTC, datetime

import pytest

from menhir.core import database
from menhir.core.models import (
    AcceptedPlace,
    BoundingBox,
    MapProject,
    Point,
    PointDetails,
    PointSource,
)

FICTIONAL_AREA = BoundingBox(south=1.0, west=10.0, north=1.5, east=10.5)
LIGHTHOUSE = PointDetails(name="Lighthouse", icon="star", color="#cc3300", notes="Open at night")
LATER = datetime(2100, 1, 1, tzinfo=UTC)


@pytest.fixture
def map_project(connection: sqlite3.Connection) -> MapProject:
    return database.create_map_project(connection, "Stonefield", FICTIONAL_AREA)


@pytest.fixture
def lighthouse(connection: sqlite3.Connection, map_project: MapProject) -> Point:
    return database.create_manual_point(
        connection, map_project.id, LIGHTHOUSE, latitude=1.2, longitude=10.3
    )


def test_created_point_can_be_read_back(
    connection: sqlite3.Connection, map_project: MapProject, lighthouse: Point
) -> None:
    assert lighthouse.map_project_id == map_project.id
    assert lighthouse.details == LIGHTHOUSE
    assert (lighthouse.latitude, lighthouse.longitude) == (1.2, 10.3)
    assert lighthouse.source is PointSource.MANUAL
    assert lighthouse.osm_id is None
    assert database.get_point(connection, lighthouse.id) == lighthouse


def test_points_are_listed_by_name_for_one_map_only(
    connection: sqlite3.Connection, map_project: MapProject, lighthouse: Point
) -> None:
    other_project = database.create_map_project(connection, "Riverton", FICTIONAL_AREA)
    bakery_details = PointDetails(name="bakery", icon="shop", color="#0033cc")
    bakery = database.create_manual_point(connection, map_project.id, bakery_details, 1.1, 10.1)
    database.create_manual_point(connection, other_project.id, bakery_details, 1.1, 10.1)

    assert database.list_points(connection, map_project.id) == [bakery, lighthouse]


@pytest.mark.parametrize(("latitude", "longitude"), [(90.1, 10.0), (1.0, -180.1)])
def test_coordinates_outside_the_world_are_rejected(
    connection: sqlite3.Connection,
    map_project: MapProject,
    lighthouse: Point,
    latitude: float,
    longitude: float,
) -> None:
    with pytest.raises(sqlite3.IntegrityError):
        database.create_manual_point(connection, map_project.id, LIGHTHOUSE, latitude, longitude)
    with pytest.raises(sqlite3.IntegrityError):
        database.move_point(connection, lighthouse.id, latitude, longitude)

    assert database.list_points(connection, map_project.id) == [lighthouse]


def test_point_needs_an_existing_map_project(connection: sqlite3.Connection) -> None:
    with pytest.raises(sqlite3.IntegrityError):
        database.create_manual_point(connection, 999, LIGHTHOUSE, 1.2, 10.3)


def test_editing_details_keeps_the_location(
    connection: sqlite3.Connection, lighthouse: Point, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(database, "_current_timestamp", LATER.isoformat)
    new_details = PointDetails(name="Old lighthouse", icon="flag", color="#009966")

    edited_point = database.update_point_details(connection, lighthouse.id, new_details)

    assert edited_point is not None
    assert edited_point.details == new_details
    assert (edited_point.latitude, edited_point.longitude) == (1.2, 10.3)
    assert edited_point.created_at == lighthouse.created_at
    assert edited_point.updated_at == LATER
    assert database.get_point(connection, lighthouse.id) == edited_point


def test_moving_keeps_the_details(
    connection: sqlite3.Connection, lighthouse: Point, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(database, "_current_timestamp", LATER.isoformat)

    moved_point = database.move_point(connection, lighthouse.id, latitude=1.4, longitude=10.4)

    assert moved_point is not None
    assert (moved_point.latitude, moved_point.longitude) == (1.4, 10.4)
    assert moved_point.details == LIGHTHOUSE
    assert moved_point.updated_at == LATER
    assert database.get_point(connection, lighthouse.id) == moved_point


def test_changing_an_unknown_point_returns_none(
    connection: sqlite3.Connection, map_project: MapProject
) -> None:
    assert database.update_point_details(connection, 999, LIGHTHOUSE) is None
    assert database.move_point(connection, 999, 1.2, 10.3) is None


def test_deleted_point_is_gone(
    connection: sqlite3.Connection, map_project: MapProject, lighthouse: Point
) -> None:
    database.delete_point(connection, lighthouse.id)

    assert database.list_points(connection, map_project.id) == []


def test_deleting_a_map_project_deletes_its_points(
    connection: sqlite3.Connection, map_project: MapProject, lighthouse: Point
) -> None:
    database.delete_map_project(connection, map_project.id)

    assert database.get_point(connection, lighthouse.id) is None


def test_accepted_place_is_saved_only_once(
    connection: sqlite3.Connection, map_project: MapProject
) -> None:
    clinic = AcceptedPlace("node/1", "clinic", LIGHTHOUSE, latitude=1.2, longitude=10.3)
    pharmacy = AcceptedPlace("node/2", "pharmacy", LIGHTHOUSE, latitude=1.3, longitude=10.2)

    [saved_clinic] = database.create_osm_points(connection, map_project.id, [clinic])
    [saved_pharmacy] = database.create_osm_points(connection, map_project.id, [clinic, pharmacy])

    assert saved_clinic.source is PointSource.OSM
    assert (saved_clinic.osm_id, saved_clinic.category) == ("node/1", "clinic")
    assert saved_pharmacy.osm_id == "node/2"
    assert len(database.list_points(connection, map_project.id)) == 2
