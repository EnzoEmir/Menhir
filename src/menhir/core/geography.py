from math import asin, atan, cos, degrees, exp, log, pi, radians, sin, sqrt, tan

from menhir.core.models import BoundingBox

KILOMETERS_PER_DEGREE = 111.32
EARTH_RADIUS_KM = 6371.0
# The sphere used by web maps, so that printed pages line up with the map on screen.
WEB_MERCATOR_RADIUS_M = 6_378_137.0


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


def to_web_mercator(latitude: float, longitude: float) -> tuple[float, float]:
    """Return the (x, y) position in meters on the flat projection used by web maps."""
    x = WEB_MERCATOR_RADIUS_M * radians(longitude)
    y = WEB_MERCATOR_RADIUS_M * log(tan(pi / 4 + radians(latitude) / 2))
    return x, y


def from_web_mercator(x: float, y: float) -> tuple[float, float]:
    """Return the (latitude, longitude) of a position on the web map projection."""
    latitude = degrees(2 * atan(exp(y / WEB_MERCATOR_RADIUS_M)) - pi / 2)
    longitude = degrees(x / WEB_MERCATOR_RADIUS_M)
    return latitude, longitude


def _kilometers_per_longitude_degree(area: BoundingBox) -> float:
    return KILOMETERS_PER_DEGREE * cos(radians((area.south + area.north) / 2))
