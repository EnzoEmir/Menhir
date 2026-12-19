import pytest

from menhir.core.models import BoundingBox, PointDetails


@pytest.mark.parametrize(
    ("south", "west", "north", "east"),
    [
        (2.0, 10.0, 1.0, 11.0),
        (1.0, 11.0, 2.0, 10.0),
        (1.0, 10.0, 1.0, 11.0),
        (-91.0, 10.0, 1.0, 11.0),
        (1.0, 10.0, 2.0, 181.0),
    ],
)
def test_bounding_box_rejects_invalid_limits(
    south: float, west: float, north: float, east: float
) -> None:
    with pytest.raises(ValueError):
        BoundingBox(south=south, west=west, north=north, east=east)


@pytest.mark.parametrize("color", ["red", "#12345", "#1234567", "#12345g", "#123456\n"])
def test_point_details_reject_invalid_color(color: str) -> None:
    with pytest.raises(ValueError):
        PointDetails(name="Lighthouse", icon="star", color=color)
