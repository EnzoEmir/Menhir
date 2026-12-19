import sqlite3
from collections.abc import Iterator
from pathlib import Path

import pytest

from menhir.core import database


@pytest.fixture
def database_path(tmp_path: Path) -> Path:
    return tmp_path / "data" / "menhir.db"


@pytest.fixture
def connection(database_path: Path) -> Iterator[sqlite3.Connection]:
    with database.open_database(database_path) as open_connection:
        yield open_connection
