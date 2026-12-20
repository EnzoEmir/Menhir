from pathlib import Path

import osmium
from osmium.osm import NODE, RELATION, WAY, Box

from menhir.core.models import BoundingBox


def clip_extract(extract_file: Path, area: BoundingBox, clipped_file: Path) -> None:
    """Write the part of the extract that touches the area.

    Streets and shapes that cross the edge of the area are kept whole, never cut in half.
    """
    clipped_file.parent.mkdir(parents=True, exist_ok=True)
    partial_file = clipped_file.with_name(f"partial-{clipped_file.name}")
    try:
        kept_objects = _select_objects(extract_file, area)
        _write_objects(extract_file, kept_objects, area, partial_file)
        partial_file.replace(clipped_file)
    finally:
        partial_file.unlink(missing_ok=True)


def _select_objects(extract_file: Path, area: BoundingBox) -> osmium.IdTracker:
    kept_objects = osmium.IdTracker()
    for node in osmium.FileProcessor(extract_file, NODE):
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
    extract_file: Path, kept_objects: osmium.IdTracker, area: BoundingBox, output_file: Path
) -> None:
    header = osmium.io.Header()
    header.add_box(Box(area.west, area.south, area.east, area.north))
    with osmium.SimpleWriter(output_file, header=header, overwrite=True) as writer:
        for osm_object in osmium.FileProcessor(extract_file).with_filter(kept_objects.id_filter()):
            writer.add(osm_object)
