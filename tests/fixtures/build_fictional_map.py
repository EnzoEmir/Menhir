"""Rebuild stonefield.pmtiles, the fictional town used by the interface tests.

Run from the project root, with internet: uv run python tests/fixtures/build_fictional_map.py
"""

import tempfile
from pathlib import Path

import osmium
from osmium.osm.mutable import Node, Relation, Way

from menhir.core.app_directories import AppDirectories
from menhir.core.http_client import create_http_client
from menhir.core.map_tools import install_java, install_planetiler
from menhir.core.models import BoundingBox
from menhir.core.osm_clip import clip_extract
from menhir.core.tiles import generate_map_tiles

# An empty stretch of the Sahara, so that nothing real shows up on the map.
TOWN_AREA = BoundingBox(south=23.0, west=5.0, north=23.03, east=5.03)
TILES_FILE = Path(__file__).with_name("stonefield.pmtiles")

NAMED_STREETS = {
    "Granite Street": ("residential", [(0.004, 0.006), (0.026, 0.006)]),
    "Quarry Street": ("residential", [(0.004, 0.010), (0.026, 0.010)]),
    "Lichen Street": ("residential", [(0.004, 0.020), (0.026, 0.020)]),
    "Dolmen Street": ("residential", [(0.004, 0.024), (0.026, 0.024)]),
    "Cairn Lane": ("residential", [(0.008, 0.004), (0.008, 0.026)]),
    "Basalt Lane": ("residential", [(0.020, 0.004), (0.020, 0.026)]),
    "Menhir Avenue": ("primary", [(0.001, 0.015), (0.029, 0.015)]),
    "Standing Stone Road": ("trunk", [(0.014, 0.001), (0.014, 0.029)]),
}
AREAS = {
    "Mossy Park": ({"leisure": "park"}, (0.009, 0.0107, 0.013, 0.0143)),
    "Mirror Lake": ({"natural": "water", "water": "lake"}, (0.0215, 0.0107, 0.0275, 0.0143)),
}
DISTRICT_BORDER = [(0.002, 0.003), (0.028, 0.003), (0.028, 0.027), (0.002, 0.027)]
METRO_LINE = [(0.002, 0.002), (0.011, 0.013), (0.028, 0.028)]


def build_town(osm_file: Path) -> None:
    nodes: list[Node] = []
    ways: list[Way] = []

    def add_way(offsets: list[tuple[float, float]], tags: dict[str, str]) -> None:
        first_node_id = len(nodes) + 1
        for east_offset, north_offset in offsets:
            location = (TOWN_AREA.west + east_offset, TOWN_AREA.south + north_offset)
            nodes.append(Node(id=len(nodes) + 1, version=1, location=location))
        node_ids = list(range(first_node_id, len(nodes) + 1))
        if "highway" not in tags and "railway" not in tags:
            node_ids.append(first_node_id)
        ways.append(Way(id=len(ways) + 1, version=1, nodes=node_ids, tags=tags))

    for name, (road_type, offsets) in NAMED_STREETS.items():
        add_way(offsets, {"highway": road_type, "name": name})
    for name, (tags, (west, south, east, north)) in AREAS.items():
        corners = [(west, south), (east, south), (east, north), (west, north)]
        add_way(corners, {**tags, "name": name})
    add_way(METRO_LINE, {"railway": "subway", "name": "Line 1"})

    border_tags = {"boundary": "administrative", "admin_level": "8"}
    add_way(DISTRICT_BORDER, border_tags)
    district = Relation(
        id=1,
        version=1,
        tags={"type": "boundary", "name": "Stonefield District", **border_tags},
        members=[("w", len(ways), "outer")],
    )

    station_location = (TOWN_AREA.west + 0.011, TOWN_AREA.south + 0.013)
    station_tags = {"railway": "station", "station": "subway", "name": "Old Stone Station"}
    nodes.append(Node(id=len(nodes) + 1, version=1, location=station_location, tags=station_tags))

    town_center = (TOWN_AREA.west + 0.015, TOWN_AREA.south + 0.017)
    town_tags = {"place": "town", "name": "Stonefield", "population": "20000"}
    nodes.append(Node(id=len(nodes) + 1, version=1, location=town_center, tags=town_tags))

    with osmium.SimpleWriter(osm_file, overwrite=True) as writer:
        for node in nodes:
            writer.add_node(node)
        for way in ways:
            writer.add_way(way)
        writer.add_relation(district)


def main() -> None:
    directories = AppDirectories()
    with create_http_client() as http_client:
        install_java(http_client, directories.tools, lambda *_: None)
        install_planetiler(http_client, directories.tools, lambda *_: None)
    with tempfile.TemporaryDirectory() as working_directory:
        town_file = Path(working_directory) / "town.osm.pbf"
        clipped_file = Path(working_directory) / "clipped.osm.pbf"
        build_town(town_file)
        clip_extract(town_file, TOWN_AREA, clipped_file, lambda: None)
        generate_map_tiles(
            directories.tools,
            clipped_file,
            directories.tile_sources_cache,
            TILES_FILE,
            lambda: None,
        )


if __name__ == "__main__":
    main()
