from collections.abc import Collection, Iterator
from dataclasses import dataclass
from pathlib import Path

import osmium
from osmium.filter import KeyFilter
from osmium.osm import Area, Node

from menhir.core.geography import distance_in_km
from menhir.core.models import BoundingBox
from menhir.core.poi_categories import CATEGORY_KEYS, PoiCategory, category_of

MAX_KM_BETWEEN_DUPLICATES = 0.3
ADDRESS_KEYS = ("addr:street", "addr:housenumber", "addr:suburb")


@dataclass(frozen=True)
class FoundPlace:
    osm_id: str
    category: PoiCategory
    name: str | None
    latitude: float
    longitude: float
    distance_km: float
    address: str | None
    phone: str | None
    opening_hours: str | None


def search_category(
    extract_file: Path,
    map_area: BoundingBox,
    category: PoiCategory,
    center: tuple[float, float],
    radius_km: float,
    accepted_osm_ids: Collection[str] = (),
) -> list[FoundPlace]:
    """Find the places of a category around the center (latitude, longitude), nearest first.

    Places that were already accepted are left out.
    """
    places_in_radius = [
        place
        for place in _read_places(extract_file, category, center)
        if place.distance_km <= radius_km and map_area.contains(place.latitude, place.longitude)
    ]
    # Accepted places go first, so that their duplicates are dropped instead of offered again.
    places_in_radius.sort(
        key=lambda place: (place.osm_id not in accepted_osm_ids, place.distance_km)
    )
    unique_places = _without_duplicates(places_in_radius)
    return [place for place in unique_places if place.osm_id not in accepted_osm_ids]


def _read_places(
    extract_file: Path, category: PoiCategory, center: tuple[float, float]
) -> Iterator[FoundPlace]:
    has_category_key = KeyFilter(*CATEGORY_KEYS)
    osm_objects = (
        osmium.FileProcessor(extract_file)
        .with_areas(has_category_key)
        .with_filter(has_category_key)
    )
    for osm_object in osm_objects:
        # Buildings come twice, as a line and as an area. Only the area is used.
        if not (osm_object.is_node() or osm_object.is_area()):
            continue
        if category_of(osm_object.tags) is category and "disused" not in osm_object.tags:
            yield _create_place(osm_object, category, center)


def _create_place(
    osm_object: Node | Area, category: PoiCategory, center: tuple[float, float]
) -> FoundPlace:
    tags = osm_object.tags
    location = _location_of(osm_object)
    address_parts = [tags[key] for key in ADDRESS_KEYS if key in tags]
    return FoundPlace(
        osm_id=_osm_id_of(osm_object),
        category=category,
        name=tags.get("name") or tags.get("brand") or tags.get("operator"),
        latitude=location[0],
        longitude=location[1],
        distance_km=distance_in_km(center, location),
        address=", ".join(address_parts) or None,
        phone=tags.get("phone") or tags.get("contact:phone"),
        opening_hours=tags.get("opening_hours"),
    )


def _osm_id_of(osm_object: Node | Area) -> str:
    if osm_object.is_node():
        return f"node/{osm_object.id}"
    original_type = "way" if osm_object.from_way() else "relation"
    return f"{original_type}/{osm_object.orig_id()}"


def _location_of(osm_object: Node | Area) -> tuple[float, float]:
    if osm_object.is_node():
        return osm_object.lat, osm_object.lon
    corners = [node for outline in osm_object.outer_rings() for node in outline]
    latitudes = [corner.lat for corner in corners]
    longitudes = [corner.lon for corner in corners]
    return (min(latitudes) + max(latitudes)) / 2, (min(longitudes) + max(longitudes)) / 2


def _without_duplicates(places: list[FoundPlace]) -> list[FoundPlace]:
    """Drop places that were mapped twice, for example as a point and as a building."""
    unique_places: list[FoundPlace] = []
    for place in places:
        if not any(_is_same_place(place, unique_place) for unique_place in unique_places):
            unique_places.append(place)
    return unique_places


def _is_same_place(place: FoundPlace, other: FoundPlace) -> bool:
    if place.name is None or other.name is None or place.name.casefold() != other.name.casefold():
        return False
    distance_km = distance_in_km(
        (place.latitude, place.longitude), (other.latitude, other.longitude)
    )
    return distance_km <= MAX_KM_BETWEEN_DUPLICATES
