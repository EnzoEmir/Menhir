from collections.abc import Callable, Iterable, Iterator
from datetime import date, datetime
from pathlib import Path

import osmium
from osmium.osm import NODE, RELATION, WAY, Box

from menhir.core.models import BoundingBox

OBJECTS_BETWEEN_CHECKS = 100_000
# Where Geofabrik writes the moment its copy of OpenStreetMap was taken.
DATA_TIMESTAMP_OPTION = "osmosis_replication_timestamp"


def clip_extract(
    extract_file: Path,
    area: BoundingBox,
    clipped_file: Path,
    stop_if_cancelled: Callable[[], None],
) -> None:
    """Write the part of the extract that touches the area.

    Streets and shapes that cross the edge of the area are kept whole, never cut in half.
    stop_if_cancelled is called often, and cancels the work by raising an exception.
    """
    clipped_file.parent.mkdir(parents=True, exist_ok=True)
    partial_file = clipped_file.with_name(f"partial-{clipped_file.name}")
    try:
        kept_objects = _select_objects(extract_file, area, stop_if_cancelled)
        _write_objects(extract_file, kept_objects, area, partial_file, stop_if_cancelled)
        partial_file.replace(clipped_file)
    finally:
        partial_file.unlink(missing_ok=True)


def _select_objects(
    extract_file: Path, area: BoundingBox, stop_if_cancelled: Callable[[], None]
) -> osmium.IdTracker:
    kept_objects = osmium.IdTracker()
    for node in _cancellable(osmium.FileProcessor(extract_file, NODE), stop_if_cancelled):
        if area.south <= node.lat <= area.north and area.west <= node.lon <= area.east:
            kept_objects.add_node(node.id)

    touching_ways = osmium.FileProcessor(extract_file, WAY).with_filter(
        kept_objects.contains_filter()
    )
    for way in touching_ways:
        kept_objects.add_way(way.id)

    # Lakes and parks need their full outline to be drawn. Other relations, such as bus routes
    # and state borders, can reach hundreds of kilometers away, so they stay incomplete.
    incomplete_relation_ids = []
    touching_relations = osmium.FileProcessor(extract_file, RELATION).with_filter(
        kept_objects.contains_filter()
    )
    for relation in touching_relations:
        if relation.tags.get("type") == "multipolygon":
            kept_objects.add_relation(relation.id)
        else:
            incomplete_relation_ids.append(relation.id)

    kept_objects.complete_backward_references(extract_file, relation_depth=1)
    for relation_id in incomplete_relation_ids:
        kept_objects.add_relation(relation_id)
    return kept_objects


def _write_objects(
    extract_file: Path,
    kept_objects: osmium.IdTracker,
    area: BoundingBox,
    output_file: Path,
    stop_if_cancelled: Callable[[], None],
) -> None:
    header = osmium.io.Header()
    header.add_box(Box(area.west, area.south, area.east, area.north))
    data_timestamp = _header_of(extract_file).get(DATA_TIMESTAMP_OPTION)
    if data_timestamp:
        header.set(DATA_TIMESTAMP_OPTION, data_timestamp)
    objects_to_write = osmium.FileProcessor(extract_file).with_filter(kept_objects.id_filter())
    with osmium.SimpleWriter(output_file, header=header, overwrite=True) as writer:
        for osm_object in _cancellable(objects_to_write, stop_if_cancelled):
            writer.add(osm_object)


def read_data_date(osm_file: Path) -> date | None:
    """The day the OpenStreetMap data in the file was taken, if the file says it."""
    timestamp = _header_of(osm_file).get(DATA_TIMESTAMP_OPTION)
    try:
        return datetime.fromisoformat(timestamp).date() if timestamp else None
    except ValueError:
        return None


def _header_of(osm_file: Path) -> osmium.io.Header:
    # The path itself, not its text: osmium misreads text with accents on Windows.
    with osmium.io.Reader(osm_file, osmium.osm.osm_entity_bits.NOTHING) as reader:
        return reader.header()


def _cancellable[OsmObject](
    osm_objects: Iterable[OsmObject], stop_if_cancelled: Callable[[], None]
) -> Iterator[OsmObject]:
    for position, osm_object in enumerate(osm_objects):
        if position % OBJECTS_BETWEEN_CHECKS == 0:
            stop_if_cancelled()
        yield osm_object
