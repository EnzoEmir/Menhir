from collections.abc import Collection, Iterable, Iterator, Mapping
from dataclasses import dataclass
from pathlib import Path

import osmium
from osmium.filter import KeyFilter
from osmium.osm import Area, Node

from menhir.core.geography import distance_in_km
from menhir.core.models import BoundingBox
from menhir.core.place_queries import PlaceQuery
from menhir.core.poi_categories import PoiCategory

MAX_KM_BETWEEN_DUPLICATES = 0.3
ADDRESS_KEYS = ("addr:street", "addr:housenumber", "addr:suburb")


@dataclass(frozen=True)
class Candidate:
    """An OSM object that may be what the person is looking for."""

    osm_id: str
    tags: Mapping[str, str]
    latitude: float
    longitude: float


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


def read_candidates(extract_file: Path, query: PlaceQuery) -> Iterator[Candidate]:
    """Read from the downloaded file the objects that may match the query."""
    key_filters = [KeyFilter(*key_group) for key_group in query.key_groups]
    osm_objects = osmium.FileProcessor(extract_file).with_areas(*key_filters)
    for key_filter in key_filters:
        osm_objects = osm_objects.with_filter(key_filter)
    for osm_object in osm_objects:
        # Buildings come twice, as a line and as an area. Only the area is used.
        if not (osm_object.is_node() or osm_object.is_area()):
            continue
        location = _location_of(osm_object)
        if location:
            yield Candidate(_osm_id_of(osm_object), dict(osm_object.tags), *location)


def select_places(
    candidates: Iterable[Candidate],
    query: PlaceQuery,
    map_area: BoundingBox,
    center: tuple[float, float],
    radius_km: float,
    accepted_osm_ids: Collection[str] = (),
) -> list[FoundPlace]:
    """Keep the candidates that match, near the center and inside the map, nearest first.

    Places that were already accepted are left out.
    """
    matching_places = [
        place
        for candidate in candidates
        if (place := _match(candidate, query, center))
        and place.distance_km <= radius_km
        and map_area.contains(place.latitude, place.longitude)
    ]
    # Accepted places go first, so that their duplicates are dropped instead of offered again.
    matching_places.sort(
        key=lambda place: (place.osm_id not in accepted_osm_ids, place.distance_km)
    )
    unique_places = _without_duplicates(matching_places)
    return [place for place in unique_places if place.osm_id not in accepted_osm_ids]


def _match(
    candidate: Candidate, query: PlaceQuery, center: tuple[float, float]
) -> FoundPlace | None:
    tags = candidate.tags
    category = query.category_for(tags)
    if category is None or "disused" in tags:
        return None
    location = (candidate.latitude, candidate.longitude)
    address_parts = [tags[key] for key in ADDRESS_KEYS if key in tags]
    return FoundPlace(
        osm_id=candidate.osm_id,
        category=category,
        name=tags.get("name") or tags.get("brand") or tags.get("operator"),
        latitude=candidate.latitude,
        longitude=candidate.longitude,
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


def _location_of(osm_object: Node | Area) -> tuple[float, float] | None:
    """Return None for areas whose outline is broken in the OSM data."""
    if osm_object.is_node():
        return osm_object.lat, osm_object.lon
    corners = [node for outline in osm_object.outer_rings() for node in outline]
    if not corners:
        return None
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
