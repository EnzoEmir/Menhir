from datetime import date
from pathlib import Path

import osmium
import pytest
from osmium.osm.mutable import Node, Relation, Way

from menhir.core.models import BoundingBox
from menhir.core.osm_clip import clip_extract, read_data_date

AREA = BoundingBox(south=1.0, west=10.0, north=2.0, east=11.0)

INSIDE_SHOP, INSIDE_CORNER, OUTSIDE_CORNER, FAR_CORNER, FAR_END, FARTHEST_END = range(1, 7)
CROSSING_STREET, FAR_STREET, FARTHEST_STREET = range(1, 4)
LAKE, BUS_ROUTE, FAR_LAKE = range(1, 4)


@pytest.fixture
def extract_file(tmp_path: Path) -> Path:
    # The accent makes sure that osmium handles non-ASCII folders, which are common on Windows.
    folder = tmp_path / "São João"
    folder.mkdir()
    extract_file = folder / "region.osm.pbf"
    header = osmium.io.Header()
    # Geofabrik writes the moment its copy of OpenStreetMap was taken.
    header.set("osmosis_replication_timestamp", "2026-01-02T21:21:19Z")
    with osmium.SimpleWriter(extract_file, header=header) as writer:
        writer.add_node(Node(id=INSIDE_SHOP, location=(10.5, 1.5), tags={"shop": "bakery"}))
        writer.add_node(Node(id=INSIDE_CORNER, location=(10.9, 1.5)))
        writer.add_node(Node(id=OUTSIDE_CORNER, location=(11.1, 1.5)))
        writer.add_node(Node(id=FAR_CORNER, location=(15.0, 5.0)))
        writer.add_node(Node(id=FAR_END, location=(15.1, 5.0)))
        writer.add_node(Node(id=FARTHEST_END, location=(15.2, 5.0)))
        writer.add_way(Way(id=CROSSING_STREET, nodes=[INSIDE_CORNER, OUTSIDE_CORNER]))
        writer.add_way(Way(id=FAR_STREET, nodes=[FAR_CORNER, FAR_END]))
        writer.add_way(Way(id=FARTHEST_STREET, nodes=[FAR_END, FARTHEST_END]))
        writer.add_relation(
            Relation(
                id=LAKE,
                tags={"type": "multipolygon", "natural": "water"},
                members=[("w", CROSSING_STREET, "outer"), ("w", FAR_STREET, "outer")],
            )
        )
        writer.add_relation(
            Relation(
                id=BUS_ROUTE,
                tags={"type": "route"},
                members=[("w", CROSSING_STREET, ""), ("w", FARTHEST_STREET, "")],
            )
        )
        writer.add_relation(
            Relation(
                id=FAR_LAKE,
                tags={"type": "multipolygon", "natural": "water"},
                members=[("w", FARTHEST_STREET, "outer")],
            )
        )
    return extract_file


def never_cancel() -> None:
    pass


def read_ids(osm_file: Path) -> dict[str, set[int]]:
    ids: dict[str, set[int]] = {"n": set(), "w": set(), "r": set()}
    for osm_object in osmium.FileProcessor(osm_file):
        ids[osm_object.type_str()].add(osm_object.id)
    return ids


def test_clip_keeps_everything_that_touches_the_area(extract_file: Path) -> None:
    clipped_file = extract_file.parent / "maps" / "clipped.osm.pbf"

    clip_extract(extract_file, AREA, clipped_file, never_cancel)

    assert read_ids(clipped_file) == {
        "n": {INSIDE_SHOP, INSIDE_CORNER, OUTSIDE_CORNER, FAR_CORNER, FAR_END},
        "w": {CROSSING_STREET, FAR_STREET},
        "r": {LAKE, BUS_ROUTE},
    }


def test_clip_keeps_tags_and_records_the_area(extract_file: Path) -> None:
    clipped_file = extract_file.parent / "clipped.osm.pbf"

    clip_extract(extract_file, AREA, clipped_file, never_cancel)

    shop_tags = [
        dict(node.tags)
        for node in osmium.FileProcessor(clipped_file, osmium.osm.NODE)
        if node.id == INSIDE_SHOP
    ]
    assert shop_tags == [{"shop": "bakery"}]
    with osmium.io.Reader(clipped_file) as reader:
        recorded_area = reader.header().box()
    assert (recorded_area.bottom_left.lat, recorded_area.bottom_left.lon) == (1.0, 10.0)
    assert (recorded_area.top_right.lat, recorded_area.top_right.lon) == (2.0, 11.0)


def test_failed_clip_keeps_the_previous_file(tmp_path: Path) -> None:
    corrupted_extract = tmp_path / "corrupted.osm.pbf"
    corrupted_extract.write_bytes(b"not an osm file")
    clipped_file = tmp_path / "clipped.osm.pbf"
    clipped_file.write_bytes(b"previous map")

    with pytest.raises(RuntimeError):
        clip_extract(corrupted_extract, AREA, clipped_file, never_cancel)

    assert clipped_file.read_bytes() == b"previous map"
    assert sorted(tmp_path.iterdir()) == [clipped_file, corrupted_extract]


def test_cancelled_clip_leaves_no_file(extract_file: Path) -> None:
    def cancel() -> None:
        raise KeyboardInterrupt

    clipped_file = extract_file.parent / "maps" / "clipped.osm.pbf"

    with pytest.raises(KeyboardInterrupt):
        clip_extract(extract_file, AREA, clipped_file, cancel)

    assert list(clipped_file.parent.iterdir()) == []


def test_clip_keeps_the_date_of_the_data(extract_file: Path, tmp_path: Path) -> None:
    clipped_file = tmp_path / "area.osm.pbf"

    clip_extract(extract_file, AREA, clipped_file, lambda: None)

    assert read_data_date(clipped_file) == date(2026, 1, 2)


def test_files_without_a_date_have_none(tmp_path: Path) -> None:
    undated_file = tmp_path / "undated.osm.pbf"
    with osmium.SimpleWriter(undated_file) as writer:
        writer.add_node(Node(id=1, location=(10.5, 1.5)))

    assert read_data_date(undated_file) is None
