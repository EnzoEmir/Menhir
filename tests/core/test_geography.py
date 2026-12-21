import pytest

from menhir.core.geography import (
    distance_in_km,
    expand_by_margin,
    from_web_mercator,
    size_in_km,
    to_web_mercator,
)
from menhir.core.models import BoundingBox


def test_one_degree_is_shorter_from_west_to_east_away_from_the_equator() -> None:
    at_equator = size_in_km(BoundingBox(south=-0.5, west=10, north=0.5, east=11))
    at_60_degrees = size_in_km(BoundingBox(south=59.5, west=10, north=60.5, east=11))

    assert at_equator == pytest.approx((111.3, 111.3), abs=0.2)
    assert at_60_degrees == pytest.approx((55.7, 111.3), abs=0.2)


def test_margin_is_added_on_every_side() -> None:
    area = BoundingBox(south=39.9, west=10, north=40.1, east=10.2)
    original_width, original_height = size_in_km(area)

    expanded_width, expanded_height = size_in_km(expand_by_margin(area, margin_km=5))

    assert expanded_width == pytest.approx(original_width + 10, abs=0.1)
    assert expanded_height == pytest.approx(original_height + 10, abs=0.1)


def test_margin_stops_at_the_edge_of_the_world() -> None:
    area = BoundingBox(south=-10, west=-179.99, north=-9, east=-179)

    assert expand_by_margin(area, margin_km=50).west == -180


def test_distance_follows_the_curve_of_the_earth() -> None:
    one_degree_north = distance_in_km((0, 10), (1, 10))
    one_degree_east_far_north = distance_in_km((60, 10), (60, 11))

    assert one_degree_north == pytest.approx(111.2, abs=0.1)
    assert one_degree_east_far_north == pytest.approx(55.6, abs=0.1)
    assert distance_in_km((5, 5), (5, 5)) == 0


@pytest.mark.parametrize("location", [(0, 0), (-15.8, -47.9), (60, 179.9), (-84, -179.9)])
def test_web_map_projection_goes_and_comes_back(location: tuple[float, float]) -> None:
    assert from_web_mercator(*to_web_mercator(*location)) == pytest.approx(location)


def test_web_map_projection_matches_known_points() -> None:
    assert to_web_mercator(0, 0) == pytest.approx((0, 0), abs=1e-6)
    assert to_web_mercator(0, 180)[0] == pytest.approx(20_037_508.34, abs=0.01)
    assert to_web_mercator(85.0511287798, 0)[1] == pytest.approx(20_037_508.34, abs=0.01)
