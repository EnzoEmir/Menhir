import sys
from collections.abc import Callable
from pathlib import Path

import osmium
import pytest
from osmium.osm.mutable import Node, Way

from menhir.core import tiles
from menhir.core.http_client import create_http_client
from menhir.core.map_tools import MapTools, install_java, install_planetiler
from menhir.core.models import BoundingBox
from menhir.core.osm_clip import clip_extract
from menhir.core.tiles import MapGenerationError, MapToolsMissingError, generate_map_tiles

SUCCESSFUL_RUN = """
from pathlib import Path
print("0:00:00 [sources] Starting...")
Path("partial-map.pmtiles").write_bytes(b"new map")
"""
FAILED_RUN = """
from pathlib import Path
Path("partial-map.pmtiles").write_bytes(b"half a map")
print("ERROR Can't reach example.test (no network connection?). Try again later.")
raise SystemExit(1)
"""
ENDLESS_RUN = """
import time
from pathlib import Path
Path("partial-map.pmtiles").write_bytes(b"half a map")
while True:
    print("0:00:00 [archive] still working", flush=True)
    time.sleep(0.05)
"""


def never_cancel() -> None:
    pass


@pytest.fixture
def tiles_file(tmp_path: Path) -> Path:
    tiles_file = tmp_path / "São João" / "map.pmtiles"
    tiles_file.parent.mkdir()
    tiles_file.write_bytes(b"previous map")
    return tiles_file


def replace_planetiler(monkeypatch: pytest.MonkeyPatch, script: str) -> None:
    monkeypatch.setattr(tiles, "find_map_tools", lambda _: MapTools(Path("java"), Path("jar")))
    monkeypatch.setattr(tiles, "_build_command", lambda *_: [sys.executable, "-c", script])


def generate(tiles_file: Path, stop_if_cancelled: Callable[[], None] = never_cancel) -> None:
    generate_map_tiles(
        tools_directory=tiles_file.parent / "tools",
        clipped_extract=tiles_file.parent / "clipped.osm.pbf",
        sources_cache=tiles_file.parent / "cache",
        tiles_file=tiles_file,
        stop_if_cancelled=stop_if_cancelled,
    )


def test_generation_replaces_the_map(tiles_file: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    replace_planetiler(monkeypatch, SUCCESSFUL_RUN)

    generate(tiles_file)

    assert tiles_file.read_bytes() == b"new map"
    assert list(tiles_file.parent.iterdir()) == [tiles_file]


def test_cancelling_stops_planetiler_and_keeps_the_previous_map(
    tiles_file: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    def cancel() -> None:
        raise KeyboardInterrupt

    replace_planetiler(monkeypatch, ENDLESS_RUN)

    with pytest.raises(KeyboardInterrupt):
        generate(tiles_file, stop_if_cancelled=cancel)

    assert tiles_file.read_bytes() == b"previous map"
    assert list(tiles_file.parent.iterdir()) == [tiles_file]


def test_failure_gives_the_reason_and_keeps_the_previous_map(
    tiles_file: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    replace_planetiler(monkeypatch, FAILED_RUN)

    with pytest.raises(MapGenerationError, match="no network connection"):
        generate(tiles_file)

    assert tiles_file.read_bytes() == b"previous map"
    assert list(tiles_file.parent.iterdir()) == [tiles_file]


def test_missing_tools_are_reported(tiles_file: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(tiles, "find_map_tools", lambda _: None)

    with pytest.raises(MapToolsMissingError):
        generate(tiles_file)


def test_output_is_passed_without_drive_letter(tmp_path: Path) -> None:
    command = tiles._build_command(
        MapTools(tmp_path / "java", tmp_path / "planetiler.jar"),
        tmp_path / "clipped.osm.pbf",
        tmp_path / "cache",
        tmp_path / "map.pmtiles",
        tmp_path / "working",
    )

    assert "--output=map.pmtiles" in command


@pytest.mark.online
def test_real_planetiler_generates_a_map(tmp_path: Path) -> None:
    tools_directory = Path("tools")
    with create_http_client() as http_client:
        install_java(http_client, tools_directory, lambda *_: None)
        install_planetiler(http_client, tools_directory, lambda *_: None)
    folder = tmp_path / "São João"
    folder.mkdir()
    extract_file = folder / "region.osm.pbf"
    with osmium.SimpleWriter(extract_file) as writer:
        writer.add_node(Node(id=1, version=1, location=(10.01, 1.01)))
        writer.add_node(Node(id=2, version=1, location=(10.04, 1.04)))
        street_tags = {"highway": "primary", "name": "Fictional Avenue"}
        writer.add_way(Way(id=1, version=1, nodes=[1, 2], tags=street_tags))
    clipped_file = folder / "clipped.osm.pbf"
    area = BoundingBox(south=1, west=10, north=1.05, east=10.05)
    clip_extract(extract_file, area, clipped_file, never_cancel)
    tiles_file = folder / "map.pmtiles"

    generate_map_tiles(tools_directory, clipped_file, folder / "cache", tiles_file, never_cancel)

    assert tiles_file.read_bytes().startswith(b"PMTiles")
