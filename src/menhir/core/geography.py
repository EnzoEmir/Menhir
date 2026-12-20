from math import asin, cos, radians, sin, sqrt

from menhir.core.models import BoundingBox

KILOMETERS_PER_DEGREE = 111.32
EARTH_RADIUS_KM = 6371.0


def expand_by_margin(area: BoundingBox, margin_km: float) -> BoundingBox:
    latitude_margin = margin_km / KILOMETERS_PER_DEGREE
    longitude_margin = margin_km / _kilometers_per_longitude_degree(area)
    return BoundingBox(
        south=max(area.south - latitude_margin, -90),
        west=max(area.west - longitude_margin, -180),
        north=min(area.north + latitude_margin, 90),
        east=min(area.east + longitude_margin, 180),
    )


def size_in_km(area: BoundingBox) -> tuple[float, float]:
    """Return the approximate width and height."""
    width = (area.east - area.west) * _kilometers_per_longitude_degree(area)
    height = (area.north - area.south) * KILOMETERS_PER_DEGREE
    return width, height


def distance_in_km(start: tuple[float, float], end: tuple[float, float]) -> float:
    """Return the straight-line distance between two (latitude, longitude) pairs."""
    start_latitude, start_longitude = map(radians, start)
    end_latitude, end_longitude = map(radians, end)
    haversine = (
        sin((end_latitude - start_latitude) / 2) ** 2
        + cos(start_latitude) * cos(end_latitude) * sin((end_longitude - start_longitude) / 2) ** 2
    )
    return 2 * EARTH_RADIUS_KM * asin(sqrt(haversine))


def _kilometers_per_longitude_degree(area: BoundingBox) -> float:
    return KILOMETERS_PER_DEGREE * cos(radians((area.south + area.north) / 2))
