import pytest

from menhir.core.geography import distance_in_km, expand_by_margin, size_in_km
from menhir.core.models import BoundingBox
from menhir.core.print_atlas.page_grid import (
    A4_LANDSCAPE,
    A4_PORTRAIT,
    Direction,
    PageGrid,
    PageLayout,
    TooManyPagesError,
    build_page_grid,
)

# At 1:10,000, 1 mm on paper is 10 m on the ground.
STREET_SCALE = 10_000
TOWN = BoundingBox(south=-15.85, west=-47.95, north=-15.75, east=-47.85)
# A map of 100 x 100 mm, to keep the numbers simple.
SQUARE_PAGE = PageLayout(paper_width_mm=120, paper_height_mm=140, margin_mm=10, footer_mm=20)


def page_size_km(grid: PageGrid, page_number: int) -> tuple[float, float]:
    return size_in_km(grid.pages[page_number - 1].area)


def test_map_area_is_the_paper_without_margins_and_footer() -> None:
    assert (A4_PORTRAIT.map_width_mm, A4_PORTRAIT.map_height_mm) == (190, 259)
    assert (A4_LANDSCAPE.map_width_mm, A4_LANDSCAPE.map_height_mm) == (277, 172)


@pytest.mark.parametrize("latitude", [0.0, -15.8, 60.0])
def test_each_page_shows_the_ground_at_the_chosen_scale(latitude: float) -> None:
    area = BoundingBox(south=latitude - 0.001, west=10, north=latitude + 0.001, east=10.001)

    grid = build_page_grid(area, STREET_SCALE, SQUARE_PAGE)

    width_km, height_km = page_size_km(grid, 1)
    assert width_km == pytest.approx(1.0, rel=0.002)
    assert height_km == pytest.approx(1.0, rel=0.002)


def test_small_area_fits_in_one_page_centered_on_it() -> None:
    area = BoundingBox(south=-15.801, west=-47.901, north=-15.799, east=-47.899)

    grid = build_page_grid(area, STREET_SCALE, SQUARE_PAGE)

    [page] = grid.pages
    assert (page.number, page.row, page.column, page.neighbors) == (1, 0, 0, {})
    page_center = ((page.area.south + page.area.north) / 2, (page.area.west + page.area.east) / 2)
    assert distance_in_km(page_center, (-15.8, -47.9)) < 0.001


def test_neighbor_pages_share_the_overlap() -> None:
    grid = build_page_grid(TOWN, STREET_SCALE, SQUARE_PAGE, overlap_mm=10)

    first_page, page_to_the_east = grid.pages[0], grid.pages[1]
    shared_area = BoundingBox(
        south=first_page.area.south,
        west=page_to_the_east.area.west,
        north=first_page.area.north,
        east=first_page.area.east,
    )
    assert size_in_km(shared_area)[0] == pytest.approx(0.1, rel=0.002)


def test_pages_cover_the_whole_area_with_as_few_pages_as_possible() -> None:
    # Each new page adds 90 mm, or 0.9 km: 11 pages cover 9.1 km, which is still too little.
    width_km, height_km = size_in_km(TOWN)

    grid = build_page_grid(TOWN, STREET_SCALE, SQUARE_PAGE, overlap_mm=10)

    assert (width_km, height_km) == pytest.approx((10.7, 11.1), abs=0.05)
    assert (grid.columns, grid.rows) == (12, 13)
    covered = grid.covered_area
    assert covered.south <= TOWN.south and covered.north >= TOWN.north
    assert covered.west <= TOWN.west and covered.east >= TOWN.east
    smaller_grid = build_page_grid(TOWN, STREET_SCALE, SQUARE_PAGE, overlap_mm=0)
    assert (smaller_grid.columns, smaller_grid.rows) == (11, 12)


def test_pages_are_numbered_row_by_row_from_the_top_left() -> None:
    grid = build_page_grid(TOWN, STREET_SCALE, SQUARE_PAGE, first_page_number=5)

    second_row_start = grid.pages[grid.columns]
    assert grid.pages[0].number == 5
    assert (second_row_start.row, second_row_start.column) == (1, 0)
    assert second_row_start.number == 5 + grid.columns
    assert second_row_start.area.north < grid.pages[0].area.north
    assert grid.pages[1].area.west > grid.pages[0].area.west


def test_each_page_knows_its_neighbors() -> None:
    grid = build_page_grid(TOWN, STREET_SCALE, SQUARE_PAGE)
    columns = grid.columns

    corner = grid.pages[0]
    inner = grid.pages[columns + 1]

    assert corner.neighbors == {Direction.EAST: 2, Direction.SOUTH: 1 + columns}
    assert inner.neighbors == {
        Direction.NORTH: 2,
        Direction.SOUTH: 2 + 2 * columns,
        Direction.WEST: 1 + columns,
        Direction.EAST: 3 + columns,
    }


def test_regional_scale_covers_a_city_and_its_surroundings_in_a_few_pages() -> None:
    city_and_surroundings = expand_by_margin(TOWN, margin_km=10)

    grid = build_page_grid(city_and_surroundings, 50_000, A4_LANDSCAPE)

    # 30.7 x 31.1 km, on pages of 13.85 x 8.6 km that share 0.5 km with each neighbor.
    assert (grid.columns, grid.rows) == (3, 4)


def test_too_many_pages_are_refused() -> None:
    large_region = BoundingBox(south=-17, west=-49, north=-15, east=-47)

    with pytest.raises(TooManyPagesError):
        build_page_grid(large_region, 5_000, A4_PORTRAIT)


@pytest.mark.parametrize("overlap_mm", [-1, 100])
def test_impossible_overlap_is_refused(overlap_mm: float) -> None:
    with pytest.raises(ValueError):
        build_page_grid(TOWN, STREET_SCALE, SQUARE_PAGE, overlap_mm=overlap_mm)
