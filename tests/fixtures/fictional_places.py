from pathlib import Path

import osmium
from osmium.osm.mutable import Node

from tests.fixtures.build_fictional_map import TOWN_AREA

# Offsets in degrees from the southwest corner of the town. Its center is at 0.015, 0.015.
PLACES = [
    (0.015, 0.016, {"amenity": "pharmacy", "name": "Moss Pharmacy", "phone": "555 0101"}),
    (0.015, 0.020, {"amenity": "pharmacy", "name": "Granite Pharmacy"}),
    (0.005, 0.005, {"amenity": "pharmacy"}),
    (0.020, 0.010, {"amenity": "hospital", "name": "Hill Hospital"}),
]


def write_fictional_places(osm_file: Path) -> None:
    with osmium.SimpleWriter(osm_file) as writer:
        for node_id, (east_offset, north_offset, tags) in enumerate(PLACES, start=1):
            location = (TOWN_AREA.west + east_offset, TOWN_AREA.south + north_offset)
            writer.add_node(Node(id=node_id, location=location, tags=tags))
