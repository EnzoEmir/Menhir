import sqlite3
from contextlib import closing
from pathlib import Path

import pytest

from menhir.core import database
from menhir.core.models import BoundingBox, MapStatus

FICTIONAL_AREA = BoundingBox(south=1.0, west=10.0, north=1.5, east=10.5)


def test_created_map_project_can_be_read_back(connection: sqlite3.Connection) -> None:
    created_project = database.create_map_project(connection, "Stonefield", FICTIONAL_AREA)

    assert created_project.name == "Stonefield"
    assert created_project.bounding_box == FICTIONAL_AREA
    assert created_project.status is MapStatus.PENDING
    assert database.get_map_project(connection, created_project.id) == created_project


def test_unknown_map_project_is_none(connection: sqlite3.Connection) -> None:
    assert database.get_map_project(connection, 999) is None


def test_map_projects_are_listed_by_name(connection: sqlite3.Connection) -> None:
    for name in ("stonefield", "Riverton", "Oakdale"):
        database.create_map_project(connection, name, FICTIONAL_AREA)

    listed_names = [project.name for project in database.list_map_projects(connection)]

    assert listed_names == ["Oakdale", "Riverton", "stonefield"]


def test_status_changes_only_for_the_given_map(connection: sqlite3.Connection) -> None:
    finished_project = database.create_map_project(connection, "Stonefield", FICTIONAL_AREA)
    waiting_project = database.create_map_project(connection, "Riverton", FICTIONAL_AREA)

    database.update_map_project_status(connection, finished_project.id, MapStatus.READY)

    statuses = {project.id: project.status for project in database.list_map_projects(connection)}
    assert statuses == {
        finished_project.id: MapStatus.READY,
        waiting_project.id: MapStatus.PENDING,
    }


def test_blank_map_project_name_is_rejected(connection: sqlite3.Connection) -> None:
    with pytest.raises(sqlite3.IntegrityError):
        database.create_map_project(connection, "  ", FICTIONAL_AREA)


def test_deleting_a_map_project_keeps_the_others(connection: sqlite3.Connection) -> None:
    deleted_project = database.create_map_project(connection, "Stonefield", FICTIONAL_AREA)
    kept_project = database.create_map_project(connection, "Riverton", FICTIONAL_AREA)

    database.delete_map_project(connection, deleted_project.id)

    assert database.list_map_projects(connection) == [kept_project]


def test_data_survives_reopening(database_path: Path) -> None:
    with database.open_database(database_path) as first_connection:
        created_project = database.create_map_project(
            first_connection, "Stonefield", FICTIONAL_AREA
        )

    with database.open_database(database_path) as second_connection:
        assert database.list_map_projects(second_connection) == [created_project]


def test_new_migration_upgrades_existing_database(
    database_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    with database.open_database(database_path) as old_connection:
        created_project = database.create_map_project(old_connection, "Stonefield", FICTIONAL_AREA)
    new_migration = "CREATE TABLE later_addition (id INTEGER PRIMARY KEY);"
    monkeypatch.setattr(database, "MIGRATIONS", (*database.MIGRATIONS, new_migration))

    with database.open_database(database_path) as upgraded_connection:
        [version] = upgraded_connection.execute("PRAGMA user_version").fetchone()
        assert version == len(database.MIGRATIONS)
        assert database.list_map_projects(upgraded_connection) == [created_project]


def test_failed_migration_leaves_database_unchanged(
    database_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    with database.open_database(database_path):
        pass
    released_migrations = database.MIGRATIONS
    broken_migration = "CREATE TABLE half_done (id INTEGER PRIMARY KEY); INVALID SQL;"
    monkeypatch.setattr(database, "MIGRATIONS", (*released_migrations, broken_migration))

    with pytest.raises(sqlite3.OperationalError), database.open_database(database_path):
        pass

    with closing(sqlite3.connect(database_path)) as raw_connection:
        [version] = raw_connection.execute("PRAGMA user_version").fetchone()
        tables = raw_connection.execute("SELECT name FROM sqlite_master").fetchall()
    assert version == len(released_migrations)
    assert ("half_done",) not in tables


def test_database_from_newer_app_is_refused(database_path: Path) -> None:
    with database.open_database(database_path) as connection:
        connection.execute("PRAGMA user_version = 999")

    with (
        pytest.raises(database.UnsupportedDatabaseError),
        database.open_database(database_path),
    ):
        pass
