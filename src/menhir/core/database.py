"""The only module that contains SQL. Everything else calls the functions below."""

import sqlite3
from collections.abc import Iterator
from contextlib import contextmanager
from datetime import UTC, datetime
from pathlib import Path

from menhir.core.models import BoundingBox, MapProject, MapStatus

# Each entry upgrades the schema by one version. Never edit a released entry: append a new one.
MIGRATIONS = (
    """
    CREATE TABLE map_projects (
        id INTEGER PRIMARY KEY,
        name TEXT NOT NULL CHECK (trim(name) <> ''),
        south REAL NOT NULL,
        west REAL NOT NULL,
        north REAL NOT NULL,
        east REAL NOT NULL,
        status TEXT NOT NULL CHECK (status IN ('pending', 'processing', 'ready', 'failed')),
        created_at TEXT NOT NULL
    ) STRICT;

    -- OSM numbers nodes, ways and relations separately, so osm_id includes the type: 'node/123'.
    CREATE TABLE points (
        id INTEGER PRIMARY KEY,
        map_project_id INTEGER NOT NULL REFERENCES map_projects (id) ON DELETE CASCADE,
        name TEXT NOT NULL CHECK (trim(name) <> ''),
        latitude REAL NOT NULL CHECK (latitude BETWEEN -90 AND 90),
        longitude REAL NOT NULL CHECK (longitude BETWEEN -180 AND 180),
        icon TEXT NOT NULL,
        color TEXT NOT NULL,
        notes TEXT NOT NULL,
        source TEXT NOT NULL CHECK (source IN ('manual', 'osm')),
        osm_id TEXT,
        category TEXT,
        created_at TEXT NOT NULL,
        updated_at TEXT NOT NULL,
        UNIQUE (map_project_id, osm_id),
        CHECK ((source = 'osm') = (osm_id IS NOT NULL))
    ) STRICT;
    """,
)


class UnsupportedDatabaseError(Exception):
    """The database was created by a newer version of the app."""


@contextmanager
def open_database(database_path: Path) -> Iterator[sqlite3.Connection]:
    """Open the database, creating it or upgrading its schema when needed."""
    database_path.parent.mkdir(parents=True, exist_ok=True)
    connection = sqlite3.connect(database_path)
    try:
        connection.row_factory = sqlite3.Row
        connection.execute("PRAGMA foreign_keys = ON")
        _upgrade_schema(connection)
        yield connection
    finally:
        connection.close()


def create_map_project(
    connection: sqlite3.Connection, name: str, bounding_box: BoundingBox
) -> MapProject:
    with connection:
        [created_row] = connection.execute(
            """
            INSERT INTO map_projects (name, south, west, north, east, status, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            RETURNING *
            """,
            (
                name,
                bounding_box.south,
                bounding_box.west,
                bounding_box.north,
                bounding_box.east,
                MapStatus.PENDING,
                datetime.now(UTC).isoformat(),
            ),
        ).fetchall()
    return _map_project_from_row(created_row)


def get_map_project(connection: sqlite3.Connection, map_project_id: int) -> MapProject | None:
    row = connection.execute(
        "SELECT * FROM map_projects WHERE id = ?", (map_project_id,)
    ).fetchone()
    return _map_project_from_row(row) if row else None


def list_map_projects(connection: sqlite3.Connection) -> list[MapProject]:
    rows = connection.execute("SELECT * FROM map_projects ORDER BY name COLLATE NOCASE, id")
    return [_map_project_from_row(row) for row in rows]


def delete_map_project(connection: sqlite3.Connection, map_project_id: int) -> None:
    """Delete the map project and all of its points."""
    with connection:
        connection.execute("DELETE FROM map_projects WHERE id = ?", (map_project_id,))


def _upgrade_schema(connection: sqlite3.Connection) -> None:
    [current_version] = connection.execute("PRAGMA user_version").fetchone()
    if current_version > len(MIGRATIONS):
        raise UnsupportedDatabaseError(
            f"database version {current_version} is newer than supported ({len(MIGRATIONS)})"
        )
    for version, migration in enumerate(MIGRATIONS[current_version:], start=current_version + 1):
        # PRAGMA does not accept query parameters. The version is our own counter, not user input.
        connection.executescript(f"BEGIN; {migration} PRAGMA user_version = {version}; COMMIT;")


def _map_project_from_row(row: sqlite3.Row) -> MapProject:
    return MapProject(
        id=row["id"],
        name=row["name"],
        bounding_box=BoundingBox(
            south=row["south"], west=row["west"], north=row["north"], east=row["east"]
        ),
        status=MapStatus(row["status"]),
        created_at=datetime.fromisoformat(row["created_at"]),
    )
