from datetime import UTC, datetime

import pytest

from menhir.core.models import (
    BoundingBox,
    MapProject,
    MapStatus,
    PageOrientation,
    PrintArea,
    PrintFormat,
    PrintLevel,
)
from menhir.core.print_atlas.atlas_document import build_atlas_data
from menhir.core.print_atlas.atlas_plan import plan_atlas
from menhir.core.print_atlas.page_grid import Direction
from menhir.core.print_atlas.sheets import sheet_index_of, sheets_of

TOWN = BoundingBox(south=-15.85, west=-47.95, north=-15.75, east=-47.85)
BLOCK = BoundingBox(south=-15.801, west=-47.901, north=-15.799, east=-47.899)
LARGE_REGION = BoundingBox(south=-17, west=-49, north=-15, east=-47)


def print_area(level: PrintLevel, area: BoundingBox, scale: int) -> PrintArea:
    return PrintArea(1, 1, level, area, scale, PageOrientation.PORTRAIT)


def test_sheets_follow_the_page_order_and_skip_areas_with_too_many_pages() -> None:
    planned_areas = plan_atlas(
        [
            print_area(PrintLevel.REGIONAL, TOWN, 25_000),
            print_area(PrintLevel.DETAIL, LARGE_REGION, 5_000),
            print_area(PrintLevel.DETAIL, BLOCK, 10_000),
        ]
    )
    overview_pages = len(planned_areas[0].grid.pages) if planned_areas[0].grid else 0

    sheets = sheets_of(planned_areas)

    assert [sheet.number for sheet in sheets] == list(range(1, overview_pages + 2))
    assert sheets[0].layout.map_width_mm == 190


def test_street_sheets_point_to_the_overview_page_around_them() -> None:
    planned_areas = plan_atlas(
        [
            print_area(PrintLevel.REGIONAL, TOWN, 25_000),
            print_area(PrintLevel.DETAIL, BLOCK, 10_000),
        ]
    )

    *overview_sheets, block_sheet = sheets_of(planned_areas)

    assert all(sheet.overview_page is None for sheet in overview_sheets)
    # Neighbor sheets overlap, so the block may be on two of them: any of them will do.
    block_center = (-15.8, -47.9)
    pointed_overview = overview_sheets[(block_sheet.overview_page or 0) - 1]
    assert pointed_overview.area.contains(*block_center)


def test_index_numbers_overview_sheets_and_groups_street_sheets() -> None:
    planned_areas = plan_atlas(
        [
            print_area(PrintLevel.REGIONAL, TOWN, 25_000),
            print_area(PrintLevel.DETAIL, TOWN, 10_000),
        ]
    )
    overview_pages = len(planned_areas[0].grid.pages)
    detail_pages = len(planned_areas[1].grid.pages)

    index = sheet_index_of(TOWN, planned_areas)

    labels = [frame.label for frame in index.frames]
    assert labels[:overview_pages] == [str(number) for number in range(1, overview_pages + 1)]
    assert labels[overview_pages:] == [f"{overview_pages + 1}–{overview_pages + detail_pages}"]
    assert index.area.contains(TOWN.south, TOWN.west)
    assert index.area.contains(TOWN.north, TOWN.east)


def test_atlas_data_has_the_grid_and_neighbors_of_each_sheet() -> None:
    map_project = MapProject(1, "Stonefield", TOWN, MapStatus.READY, datetime.now(UTC))
    planned_areas = plan_atlas([print_area(PrintLevel.DETAIL, TOWN, 10_000)])
    sheets = sheets_of(planned_areas)
    columns = planned_areas[0].grid.columns if planned_areas[0].grid else 0

    atlas = build_atlas_data(map_project, sheet_index_of(TOWN, planned_areas), sheets, [])

    first_sheet = atlas["sheets"][0]
    assert atlas["map_name"] == "Stonefield"
    assert first_sheet["neighbors"] == {Direction.EAST: 2, Direction.SOUTH: 1 + columns}
    # The sheets reach beyond the town, so the first one starts square A1, not the town.
    assert first_sheet["grid"]["first_column_label"] == "A"
    assert first_sheet["grid"]["first_row_label"] == "1"
    assert [line["label"] for line in first_sheet["grid"]["columns"]][:1] == ["B"]


def test_wall_map_sheets_have_no_footer_so_each_covers_more_ground() -> None:
    areas = [print_area(PrintLevel.DETAIL, TOWN, 10_000)]

    atlas_grid = plan_atlas(areas)[0].grid
    wall_map_grid = plan_atlas(areas, PrintFormat.WALL_MAP)[0].grid

    assert atlas_grid and wall_map_grid
    assert wall_map_grid.layout.map_height_mm == 297 - 2 * 10
    atlas_sheet = atlas_grid.pages[0].area
    wall_map_sheet = wall_map_grid.pages[0].area
    # 277 mm of map instead of 259 mm, at the same scale.
    assert (wall_map_sheet.north - wall_map_sheet.south) / (
        atlas_sheet.north - atlas_sheet.south
    ) == pytest.approx(277 / 259, rel=0.001)


def test_wall_map_data_says_where_each_sheet_goes() -> None:
    map_project = MapProject(1, "Stonefield", TOWN, MapStatus.READY, datetime.now(UTC))
    planned_areas = plan_atlas(
        [
            print_area(PrintLevel.REGIONAL, TOWN, 25_000),
            print_area(PrintLevel.DETAIL, BLOCK, 10_000),
        ],
        PrintFormat.WALL_MAP,
    )
    sheets = sheets_of(planned_areas)
    overview_grid = planned_areas[0].grid
    assert overview_grid

    atlas = build_atlas_data(
        map_project, sheet_index_of(TOWN, planned_areas), sheets, [], PrintFormat.WALL_MAP
    )

    assert atlas["format"] == "wall_map"
    overview, block = atlas["areas"]
    assert (overview["level"], overview["detail_number"], overview["first_page"]) == (
        "regional",
        None,
        1,
    )
    assert (overview["rows"], overview["columns"]) == (overview_grid.rows, overview_grid.columns)
    assert (block["level"], block["detail_number"]) == ("detail", 1)
    assert block["first_page"] == len(overview_grid.pages) + 1
    last_overview_sheet = atlas["sheets"][len(overview_grid.pages) - 1]
    assert (last_overview_sheet["row"], last_overview_sheet["column"]) == (
        overview_grid.rows - 1,
        overview_grid.columns - 1,
    )
    assert atlas["sheets"][-1]["area_number"] == 2
