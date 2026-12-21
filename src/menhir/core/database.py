"""The only module that contains SQL. Everything else calls the functions below."""

import json
import sqlite3
from collections.abc import Iterable, Iterator
from contextlib import contextmanager
from datetime import UTC, datetime
from pathlib import Path

from menhir.core.models import (
    AcceptedPlace,
    AppSettings,
    BoundingBox,
    MapProject,
    MapStatus,
    PageOrientation,
    Point,
    PointDetails,
    PointSource,
    PrintArea,
    PrintLevel,
)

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
    """
    CREATE TABLE settings (
        name TEXT PRIMARY KEY,
        value TEXT NOT NULL
    ) STRICT;
    """,
    """
    CREATE TABLE print_areas (
        id INTEGER PRIMARY KEY,
        map_project_id INTEGER NOT NULL REFERENCES map_projects (id) ON DELETE CASCADE,
        level TEXT NOT NULL CHECK (level IN ('regional', 'detail')),
        south REAL NOT NULL,
        west REAL NOT NULL,
        north REAL NOT NULL,
        east REAL NOT NULL,
        scale INTEGER NOT NULL CHECK (scale > 0),
        orientation TEXT NOT NULL CHECK (orientation IN ('portrait', 'landscape'))
    ) STRICT;

    CREATE UNIQUE INDEX one_regional_area_per_map
        ON print_areas (map_project_id) WHERE level = 'regional';
    """,
)


INSERT_POINT = """
    INSERT INTO points (
        map_project_id, name, icon, color, notes, latitude, longitude,
        source, osm_id, category, created_at, updated_at
    )
    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
    ON CONFLICT (map_project_id, osm_id) DO NOTHING
    RETURNING *
"""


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
                _current_timestamp(),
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


def update_map_project_status(
    connection: sqlite3.Connection, map_project_id: int, status: MapStatus
) -> None:
    with connection:
        connection.execute(
            "UPDATE map_projects SET status = ? WHERE id = ?", (status, map_project_id)
        )


def fail_unfinished_map_projects(connection: sqlite3.Connection) -> None:
    """Mark as failed the maps that were still being built when the app stopped."""
    with connection:
        connection.execute(
            "UPDATE map_projects SET status = ? WHERE status IN (?, ?)",
            (MapStatus.FAILED, MapStatus.PENDING, MapStatus.PROCESSING),
        )


def delete_map_project(connection: sqlite3.Connection, map_project_id: int) -> None:
    """Delete the map project and all of its points."""
    with connection:
        connection.execute("DELETE FROM map_projects WHERE id = ?", (map_project_id,))


def create_manual_point(
    connection: sqlite3.Connection,
    map_project_id: int,
    details: PointDetails,
    latitude: float,
    longitude: float,
) -> Point:
    with connection:
        [created_row] = connection.execute(
            INSERT_POINT,
            _point_values(map_project_id, details, latitude, longitude, PointSource.MANUAL),
        ).fetchall()
    return _point_from_row(created_row)


def create_osm_points(
    connection: sqlite3.Connection, map_project_id: int, accepted_places: Iterable[AcceptedPlace]
) -> list[Point]:
    """Save the accepted places and return the new points. Skips the ones that already exist."""
    created_rows: list[sqlite3.Row] = []
    with connection:
        for place in accepted_places:
            values = _point_values(
                map_project_id,
                place.details,
                place.latitude,
                place.longitude,
                PointSource.OSM,
                place.osm_id,
                place.category,
            )
            created_rows += connection.execute(INSERT_POINT, values).fetchall()
    return [_point_from_row(row) for row in created_rows]


def get_point(connection: sqlite3.Connection, point_id: int) -> Point | None:
    row = connection.execute("SELECT * FROM points WHERE id = ?", (point_id,)).fetchone()
    return _point_from_row(row) if row else None


def list_points(connection: sqlite3.Connection, map_project_id: int) -> list[Point]:
    rows = connection.execute(
        "SELECT * FROM points WHERE map_project_id = ? ORDER BY name COLLATE NOCASE, id",
        (map_project_id,),
    )
    return [_point_from_row(row) for row in rows]


def update_point_details(
    connection: sqlite3.Connection, point_id: int, details: PointDetails
) -> Point | None:
    """Return the updated point, or None when it does not exist."""
    with connection:
        updated_rows = connection.execute(
            """
            UPDATE points SET name = ?, icon = ?, color = ?, notes = ?, updated_at = ?
            WHERE id = ?
            RETURNING *
            """,
            (
                details.name,
                details.icon,
                details.color,
                details.notes,
                _current_timestamp(),
                point_id,
            ),
        ).fetchall()
    return _point_from_row(updated_rows[0]) if updated_rows else None


def move_point(
    connection: sqlite3.Connection, point_id: int, latitude: float, longitude: float
) -> Point | None:
    """Return the moved point, or None when it does not exist."""
    with connection:
        moved_rows = connection.execute(
            """
            UPDATE points SET latitude = ?, longitude = ?, updated_at = ?
            WHERE id = ?
            RETURNING *
            """,
            (latitude, longitude, _current_timestamp(), point_id),
        ).fetchall()
    return _point_from_row(moved_rows[0]) if moved_rows else None


def delete_point(connection: sqlite3.Connection, point_id: int) -> None:
    with connection:
        connection.execute("DELETE FROM points WHERE id = ?", (point_id,))


def read_settings(connection: sqlite3.Connection) -> AppSettings:
    """Return the saved settings, with the defaults for the ones never saved."""
    saved_values = {
        name: json.loads(value)
        for name, value in connection.execute("SELECT name, value FROM settings")
    }
    defaults = AppSettings()
    return AppSettings(
        language=saved_values.get("language", defaults.language),
        hidden_layer_groups=tuple(
            saved_values.get("hidden_layer_groups", defaults.hidden_layer_groups)
        ),
        print_style=saved_values.get("print_style", defaults.print_style),
    )


def save_settings(connection: sqlite3.Connection, settings: AppSettings) -> None:
    values = {
        "language": settings.language,
        "hidden_layer_groups": list(settings.hidden_layer_groups),
        "print_style": settings.print_style,
    }
    with connection:
        connection.executemany(
            """
            INSERT INTO settings (name, value) VALUES (?, ?)
            ON CONFLICT (name) DO UPDATE SET value = excluded.value
            """,
            [(name, json.dumps(value)) for name, value in values.items()],
        )


def list_print_areas(connection: sqlite3.Connection, map_project_id: int) -> list[PrintArea]:
    """Return the regional area first, then the detail areas in the order they were drawn."""
    rows = connection.execute(
        "SELECT * FROM print_areas WHERE map_project_id = ? ORDER BY level = 'detail', id",
        (map_project_id,),
    )
    return [_print_area_from_row(row) for row in rows]


def get_print_area(connection: sqlite3.Connection, print_area_id: int) -> PrintArea | None:
    row = connection.execute("SELECT * FROM print_areas WHERE id = ?", (print_area_id,)).fetchone()
    return _print_area_from_row(row) if row else None


def create_print_area(
    connection: sqlite3.Connection,
    map_project_id: int,
    level: PrintLevel,
    bounding_box: BoundingBox,
    scale: int,
    orientation: PageOrientation,
) -> PrintArea:
    with connection:
        [created_row] = connection.execute(
            """
            INSERT INTO print_areas
                (map_project_id, level, south, west, north, east, scale, orientation)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            RETURNING *
            """,
            (map_project_id, level, *_limits_of(bounding_box), scale, orientation),
        ).fetchall()
    return _print_area_from_row(created_row)


def update_print_area(
    connection: sqlite3.Connection,
    print_area_id: int,
    bounding_box: BoundingBox,
    scale: int,
    orientation: PageOrientation,
) -> PrintArea | None:
    """Return the updated area, or None when it does not exist."""
    with connection:
        updated_rows = connection.execute(
            """
            UPDATE print_areas
            SET south = ?, west = ?, north = ?, east = ?, scale = ?, orientation = ?
            WHERE id = ?
            RETURNING *
            """,
            (*_limits_of(bounding_box), scale, orientation, print_area_id),
        ).fetchall()
    return _print_area_from_row(updated_rows[0]) if updated_rows else None


def delete_print_area(connection: sqlite3.Connection, print_area_id: int) -> None:
    with connection:
        connection.execute("DELETE FROM print_areas WHERE id = ?", (print_area_id,))


def _upgrade_schema(connection: sqlite3.Connection) -> None:
    [current_version] = connection.execute("PRAGMA user_version").fetchone()
    if current_version > len(MIGRATIONS):
        raise UnsupportedDatabaseError(
            f"database version {current_version} is newer than supported ({len(MIGRATIONS)})"
        )
    for version, migration in enumerate(MIGRATIONS[current_version:], start=current_version + 1):
        # PRAGMA does not accept query parameters. The version is our own counter, not user input.
        connection.executescript(f"BEGIN; {migration} PRAGMA user_version = {version}; COMMIT;")


def _point_values(
    map_project_id: int,
    details: PointDetails,
    latitude: float,
    longitude: float,
    source: PointSource,
    osm_id: str | None = None,
    category: str | None = None,
) -> tuple[object, ...]:
    """Return the values of INSERT_POINT, in order."""
    created_at = _current_timestamp()
    return (
        map_project_id,
        details.name,
        details.icon,
        details.color,
        details.notes,
        latitude,
        longitude,
        source,
        osm_id,
        category,
        created_at,
        created_at,
    )


def _current_timestamp() -> str:
    return datetime.now(UTC).isoformat()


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


def _point_from_row(row: sqlite3.Row) -> Point:
    return Point(
        id=row["id"],
        map_project_id=row["map_project_id"],
        details=PointDetails(
            name=row["name"], icon=row["icon"], color=row["color"], notes=row["notes"]
        ),
        latitude=row["latitude"],
        longitude=row["longitude"],
        source=PointSource(row["source"]),
        osm_id=row["osm_id"],
        category=row["category"],
        created_at=datetime.fromisoformat(row["created_at"]),
        updated_at=datetime.fromisoformat(row["updated_at"]),
    )


def _limits_of(bounding_box: BoundingBox) -> tuple[float, float, float, float]:
    return bounding_box.south, bounding_box.west, bounding_box.north, bounding_box.east


def _print_area_from_row(row: sqlite3.Row) -> PrintArea:
    return PrintArea(
        id=row["id"],
        map_project_id=row["map_project_id"],
        level=PrintLevel(row["level"]),
        bounding_box=BoundingBox(
            south=row["south"], west=row["west"], north=row["north"], east=row["east"]
        ),
        scale=row["scale"],
        orientation=PageOrientation(row["orientation"]),
    )
