import pytest

from menhir.core.geography import distance_in_km
from menhir.core.models import BoundingBox
from menhir.core.print_atlas.coordinate_grid import CoordinateGrid

# Covers every sheet of the atlas. Its northwest corner is where square A1 starts.
MAP_AREA = BoundingBox(south=-0.5, west=10.0, north=0.0, east=10.5)
# Close to the equator, a degree is about 111.3 km, so 1 km is about 0.009 degrees.
KM = 1 / 111.32


def test_squares_are_named_like_the_cells_of_a_spreadsheet() -> None:
    grid = CoordinateGrid(MAP_AREA)
    just_inside = KM / 2

    assert grid.cell_of(-just_inside, 10 + just_inside) == "A1"
    assert grid.cell_of(-just_inside, 10 + 25 * KM + just_inside) == "Z1"
    assert grid.cell_of(-just_inside, 10 + 26 * KM + just_inside) == "AA1"
    assert grid.cell_of(-(9 * KM + just_inside), 10 + 27 * KM + just_inside) == "AB10"


def test_squares_are_1_km_wide_on_the_ground() -> None:
    grid = CoordinateGrid(MAP_AREA)
    one_km_east = 10 + KM * 1.001

    assert grid.cell_of(-0.001, 10.0001) == "A1"
    assert grid.cell_of(-0.001, one_km_east) == "B1"
    assert distance_in_km((-0.001, 10.0), (-0.001, one_km_east)) == pytest.approx(1, abs=0.01)


def test_lines_on_a_street_sheet_fall_on_the_square_edges() -> None:
    grid = CoordinateGrid(MAP_AREA)
    # 2.5 km wide on 250 mm of paper: one line every 100 mm, at 0.5 km, 1.5 km and 2.5 km.
    sheet_area = BoundingBox(south=-3 * KM, west=10 + 0.5 * KM, north=-0.5 * KM, east=10 + 3 * KM)

    sheet_grid = grid.lines_on(sheet_area, map_width_mm=250)

    assert [line.label for line in sheet_grid.columns] == ["B", "C"]
    assert [line.position for line in sheet_grid.columns] == pytest.approx([0.2, 0.6], abs=0.001)
    assert [line.label for line in sheet_grid.rows] == ["2", "3"]
    assert (sheet_grid.first_column_label, sheet_grid.first_row_label) == ("A", "1")


def test_lines_are_thinned_out_when_too_close_on_paper() -> None:
    grid = CoordinateGrid(MAP_AREA)
    # 50 km on 125 mm of paper: squares of 2.5 mm, so only every fifth line is drawn.
    overview_area = BoundingBox(south=-0.45, west=10.0, north=0.0, east=10 + 50 * KM)

    sheet_grid = grid.lines_on(overview_area, map_width_mm=125)

    assert [line.label for line in sheet_grid.columns[:3]] == ["F", "K", "P"]
