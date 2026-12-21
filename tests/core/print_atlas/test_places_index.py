from datetime import UTC, datetime

from menhir.core.models import (
    BoundingBox,
    PageOrientation,
    Point,
    PointDetails,
    PointSource,
    PrintLevel,
)
from menhir.core.print_atlas.atlas_plan import LAYOUTS
from menhir.core.print_atlas.coordinate_grid import CoordinateGrid
from menhir.core.print_atlas.places_index import places_index_of, printed_points
from menhir.core.print_atlas.sheets import Sheet

OVERVIEW_AREA = BoundingBox(south=-0.5, west=10.0, north=0.0, east=10.5)
# Two street sheets side by side, overlapping between longitudes 10.09 and 10.1.
WEST_STREETS = BoundingBox(south=-0.1, west=10.0, north=0.0, east=10.1)
EAST_STREETS = BoundingBox(south=-0.1, west=10.09, north=0.0, east=10.19)
# Close to the equator, a degree is about 111.3 km, so 1 km is about 0.009 degrees.
KM = 1 / 111.32


def sheet(number: int, level: PrintLevel, area: BoundingBox, scale: int) -> Sheet:
    orientation = PageOrientation.PORTRAIT
    return Sheet(number, level, area, orientation, LAYOUTS[orientation], scale, {}, None)


SHEETS = [
    sheet(1, PrintLevel.REGIONAL, OVERVIEW_AREA, 50_000),
    sheet(2, PrintLevel.DETAIL, WEST_STREETS, 10_000),
    sheet(3, PrintLevel.DETAIL, EAST_STREETS, 10_000),
]
GRID = CoordinateGrid(OVERVIEW_AREA)


def point(name: str, latitude: float, longitude: float, category: str | None = None) -> Point:
    now = datetime.now(UTC)
    details = PointDetails(name, "marker", "#c62828")
    source = PointSource.OSM if category else PointSource.MANUAL
    return Point(1, 1, details, latitude, longitude, source, None, category, now, now)


def test_places_point_to_the_street_sheet_rather_than_the_overview() -> None:
    entries = places_index_of([point("Library", -0.05, 10.05)], SHEETS, GRID)

    assert [entry.page for entry in entries] == [2]


def test_places_where_sheets_overlap_point_to_the_sheet_they_are_further_inside() -> None:
    # 0.07 of the west sheet away from its east edge, but only 0.03 inside the east sheet.
    entries = places_index_of([point("Bakery", -0.05, 10.093)], SHEETS, GRID)

    assert [entry.page for entry in entries] == [2]


def test_places_outside_the_street_sheets_point_to_the_overview() -> None:
    entries = places_index_of([point("Farm", -0.3, 10.3)], SHEETS, GRID)

    assert [entry.page for entry in entries] == [1]


def test_places_on_no_sheet_are_left_out() -> None:
    assert places_index_of([point("Far away", -0.6, 10.3)], SHEETS, GRID) == []


def test_places_have_the_square_of_the_grid_they_are_in() -> None:
    # Half a square below the top edge, two and a half squares from the left one.
    entries = places_index_of([point("Library", -KM / 2, 10 + 2.5 * KM)], SHEETS, GRID)

    assert [entry.square for entry in entries] == ["C1"]


def test_places_are_in_alphabetical_order_whatever_the_accents_and_case() -> None:
    points = [
        point("posto", -0.3, 10.3),
        point("Água Mineral", -0.3, 10.3),
        point("Banco", -0.3, 10.3),
    ]

    entries = places_index_of(points, SHEETS, GRID)

    assert [entry.name for entry in entries] == ["Água Mineral", "Banco", "posto"]


def test_only_the_places_shown_on_the_map_are_printed() -> None:
    home = point("Home", -0.3, 10.3)
    pharmacy = point("Pharmacy", -0.3, 10.3, "pharmacy")
    police = point("Police", -0.3, 10.3, "police")
    points = [home, pharmacy, police]

    assert printed_points(points, ("boundaries", "pharmacy")) == [home, police]
    assert printed_points(points, ("places",)) == []
