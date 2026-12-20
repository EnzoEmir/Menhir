from math import cos, radians

from menhir.core.models import BoundingBox

KILOMETERS_PER_DEGREE = 111.32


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


def _kilometers_per_longitude_degree(area: BoundingBox) -> float:
    return KILOMETERS_PER_DEGREE * cos(radians((area.south + area.north) / 2))
