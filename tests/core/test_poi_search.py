from collections.abc import Collection
from pathlib import Path

import osmium
import pytest
from osmium.osm.mutable import Node, Relation, Way

from menhir.core.models import BoundingBox
from menhir.core.place_queries import PlaceQuery, query_for_category, query_for_text
from menhir.core.poi_categories import PoiCategory, category_of
from menhir.core.poi_search import FoundPlace, read_candidates, select_places

CENTER = (1.0, 10.0)
MAP_AREA = BoundingBox(south=0.9, west=9.9, north=1.1, east=10.1)
# About 111 meters, close to the equator.
HUNDRED_METERS = 0.001


class FictionalTown:
    """Builds a small OSM file. Places are put north of the center, at the given distance."""

    def __init__(self) -> None:
        self.nodes: list[Node] = []
        self.ways: list[Way] = []
        self.relations: list[Relation] = []

    def add_point(self, steps_north: float, tags: dict[str, str]) -> str:
        location = (CENTER[1], CENTER[0] + steps_north * HUNDRED_METERS)
        self.nodes.append(Node(id=len(self.nodes) + 1, location=location, tags=tags))
        return f"node/{len(self.nodes)}"

    def add_building(self, steps_north: float, tags: dict[str, str]) -> str:
        first_node_id = len(self.nodes) + 1
        for east, north in ((-0.2, -0.2), (0.2, -0.2), (0.2, 0.2), (-0.2, 0.2)):
            longitude = CENTER[1] + east * HUNDRED_METERS
            latitude = CENTER[0] + (steps_north + north) * HUNDRED_METERS
            self.nodes.append(Node(id=len(self.nodes) + 1, location=(longitude, latitude)))
        corner_ids = [*range(first_node_id, first_node_id + 4), first_node_id]
        self.ways.append(Way(id=len(self.ways) + 1, nodes=corner_ids, tags=tags))
        return f"way/{len(self.ways)}"

    def add_complex_building(self, steps_north: float, tags: dict[str, str]) -> str:
        self.add_building(steps_north, {})
        relation_id = len(self.relations) + 1
        members = [("w", len(self.ways), "outer")]
        relation_tags = {"type": "multipolygon", **tags}
        self.relations.append(Relation(id=relation_id, members=members, tags=relation_tags))
        return f"relation/{relation_id}"

    def save(self, osm_file: Path) -> Path:
        with osmium.SimpleWriter(osm_file) as writer:
            for node in self.nodes:
                writer.add_node(node)
            for way in self.ways:
                writer.add_way(way)
            for relation in self.relations:
                writer.add_relation(relation)
        return osm_file


@pytest.fixture
def town() -> FictionalTown:
    return FictionalTown()


@pytest.fixture
def town_file(tmp_path: Path) -> Path:
    return tmp_path / "town.osm.pbf"


def search(
    town_file: Path,
    query: PlaceQuery,
    radius_km: float = 10,
    accepted_osm_ids: Collection[str] = (),
) -> list[FoundPlace]:
    candidates = read_candidates(town_file, query)
    return select_places(candidates, query, MAP_AREA, CENTER, radius_km, accepted_osm_ids)


def search_hospitals(
    town_file: Path, radius_km: float = 10, accepted_osm_ids: Collection[str] = ()
) -> list[FoundPlace]:
    query = query_for_category(PoiCategory.EMERGENCY)
    return search(town_file, query, radius_km, accepted_osm_ids)


def test_points_and_buildings_are_found_nearest_first(town: FictionalTown, town_file: Path) -> None:
    far_point = town.add_point(30, {"amenity": "hospital", "name": "Hill Hospital"})
    near_building = town.add_building(10, {"healthcare": "hospital", "name": "Corner Hospital"})
    complex_building = town.add_complex_building(20, {"amenity": "hospital", "name": "Big One"})
    town.add_point(5, {"amenity": "pharmacy", "name": "Not a hospital"})

    found_places = search_hospitals(town.save(town_file))

    assert [place.osm_id for place in found_places] == [near_building, complex_building, far_point]
    assert found_places[0].latitude == pytest.approx(CENTER[0] + 10 * HUNDRED_METERS)
    assert found_places[0].distance_km == pytest.approx(1.11, abs=0.01)


def test_places_beyond_the_radius_or_the_map_are_left_out(
    town: FictionalTown, town_file: Path
) -> None:
    for steps_north in (40, 10, 30, 150):
        tags = {"amenity": "hospital", "name": f"Hospital {steps_north}"}
        town.add_point(steps_north, tags)
    town.save(town_file)

    inside_radius = search_hospitals(town_file, radius_km=3.5)
    inside_map = search_hospitals(town_file, radius_km=100)

    assert [place.name for place in inside_radius] == ["Hospital 10", "Hospital 30"]
    assert [place.name for place in inside_map] == ["Hospital 10", "Hospital 30", "Hospital 40"]


def test_accepted_places_are_not_offered_again(town: FictionalTown, town_file: Path) -> None:
    town.add_building(10, {"amenity": "hospital", "name": "Hill Hospital"})
    accepted_point = town.add_point(11, {"amenity": "hospital", "name": "Hill Hospital"})
    town.add_point(20, {"amenity": "hospital", "name": "New Hospital"})
    town.save(town_file)

    found_places = search_hospitals(town_file, accepted_osm_ids={accepted_point})

    assert [place.name for place in found_places] == ["New Hospital"]


def test_place_mapped_twice_is_shown_once(town: FictionalTown, town_file: Path) -> None:
    town.add_building(10, {"amenity": "hospital", "name": "Hill Hospital"})
    town.add_point(11, {"amenity": "hospital", "name": "HILL HOSPITAL"})
    town.add_point(50, {"amenity": "hospital", "name": "Hill Hospital"})
    town.add_point(12, {"amenity": "hospital"})
    town.add_point(13, {"amenity": "hospital"})

    found_names = [place.name for place in search_hospitals(town.save(town_file))]

    assert found_names == ["Hill Hospital", None, None, "Hill Hospital"]


def test_useful_details_are_kept(town: FictionalTown, town_file: Path) -> None:
    town.add_point(
        10,
        {
            "amenity": "hospital",
            "brand": "Stone Health",
            "addr:street": "Quarry Street",
            "addr:housenumber": "12",
            "contact:phone": "555 0100",
            "opening_hours": "24/7",
        },
    )

    [place] = search_hospitals(town.save(town_file))

    assert place.name == "Stone Health"
    assert place.address == "Quarry Street, 12"
    assert place.phone == "555 0100"
    assert place.opening_hours == "24/7"


def test_closed_places_are_left_out(town: FictionalTown, town_file: Path) -> None:
    town.add_point(10, {"amenity": "hospital", "name": "Old Hospital", "disused": "yes"})

    assert search_hospitals(town.save(town_file)) == []


@pytest.mark.parametrize(
    ("tags", "expected_category"),
    [
        ({"amenity": "hospital"}, PoiCategory.EMERGENCY),
        ({"healthcare": "hospital"}, PoiCategory.EMERGENCY),
        ({"amenity": "clinic"}, PoiCategory.CLINIC),
        ({"healthcare": "laboratory"}, PoiCategory.CLINIC),
        ({"amenity": "clinic", "name": "UPA Pedra Alta"}, PoiCategory.EMERGENCY),
        ({"amenity": "clinic", "name": "Pronto-Socorro Central"}, PoiCategory.EMERGENCY),
        ({"amenity": "clinic", "name": "Unidade Básica de Saúde 3"}, PoiCategory.HEALTH_POST),
        ({"amenity": "hospital", "name": "CENTRO DE SAUDE 1"}, PoiCategory.HEALTH_POST),
        ({"amenity": "clinic", "name": "Clínica da Família 2"}, PoiCategory.HEALTH_POST),
        ({"amenity": "clinic", "name": "Clínica Upanema"}, PoiCategory.CLINIC),
        ({"shop": "supermarket", "name": "Mercado UPA"}, PoiCategory.SUPERMARKET),
        ({"amenity": "pharmacy", "healthcare": "hospital"}, PoiCategory.PHARMACY),
        ({"amenity": "hospital", "emergency": "no"}, PoiCategory.CLINIC),
        ({"amenity": "hospital", "emergency": "yes"}, PoiCategory.EMERGENCY),
        ({"shop": "supermarket"}, PoiCategory.SUPERMARKET),
        ({"amenity": "fuel", "shop": "convenience"}, PoiCategory.FUEL_STATION),
        ({"amenity": "police"}, PoiCategory.POLICE),
        ({"amenity": "fire_station"}, PoiCategory.FIRE_STATION),
        ({"healthcare": "dentist"}, None),
        ({"shop": "bakery"}, None),
    ],
)
def test_tags_lead_to_the_right_category(
    tags: dict[str, str], expected_category: PoiCategory | None
) -> None:
    assert category_of(tags) is expected_category


def test_free_search_finds_part_of_the_name_without_accents(
    town: FictionalTown, town_file: Path
) -> None:
    town.add_point(10, {"shop": "bakery", "name": "Padaria Pão Quente"})
    town.add_point(20, {"amenity": "pharmacy", "name": "Farmácia da PADARIA"})
    town.add_point(30, {"highway": "bus_stop", "name": "Padaria stop"})
    town.add_point(40, {"shop": "bakery", "name": "Other bakery"})

    found_places = search(town.save(town_file), query_for_text("  padaria "))

    assert [place.name for place in found_places] == ["Padaria Pão Quente", "Farmácia da PADARIA"]
    assert [place.category for place in found_places] == [
        PoiCategory.OTHER,
        PoiCategory.PHARMACY,
    ]


@pytest.mark.parametrize(
    ("text", "expected_names"),
    [("shop=bakery", ["Corner Bakery"]), ("shop=*", ["Corner Bakery", "Big Market"])],
)
def test_free_search_finds_tags(
    town: FictionalTown, town_file: Path, text: str, expected_names: list[str]
) -> None:
    town.add_point(10, {"shop": "bakery", "name": "Corner Bakery"})
    town.add_point(20, {"shop": "supermarket", "name": "Big Market"})
    town.add_point(30, {"amenity": "school", "name": "Bakery School"})

    found_places = search(town.save(town_file), query_for_text(text))

    assert [place.name for place in found_places] == expected_names


def test_places_with_a_broken_outline_are_skipped(town: FictionalTown, town_file: Path) -> None:
    town.add_point(10, {"amenity": "hospital", "name": "Hill Hospital"})
    town.add_complex_building(20, {"amenity": "hospital", "name": "Broken"})
    open_outline = town.ways[-1]
    town.ways[-1] = Way(id=open_outline.id, nodes=list(open_outline.nodes)[:-1])

    found_places = search_hospitals(town.save(town_file))

    assert [place.name for place in found_places] == ["Hill Hospital"]
