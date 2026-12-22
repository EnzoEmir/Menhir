from dataclasses import asdict
from typing import Any

from menhir.core.models import MapProject, Point, PrintFormat, PrintLevel
from menhir.core.print_atlas.coordinate_grid import CoordinateGrid
from menhir.core.print_atlas.page_grid import SHEET_OVERLAP_MM, PageLayout
from menhir.core.print_atlas.places_index import places_index_of
from menhir.core.print_atlas.sheets import Sheet, SheetIndex, atlas_area_of


def build_atlas_data(
    map_project: MapProject,
    sheet_index: SheetIndex,
    sheets: list[Sheet],
    points: list[Point],
    print_format: PrintFormat = PrintFormat.ATLAS,
) -> dict[str, Any]:
    """Everything the atlas document page needs to lay out the pages around the map images."""
    grid = CoordinateGrid(atlas_area_of(map_project.bounding_box, sheets))
    return {
        "map_name": map_project.name,
        "format": print_format,
        "overlap_mm": SHEET_OVERLAP_MM,
        "areas": _areas_of(sheets),
        "index": {
            "area": asdict(sheet_index.area),
            "layout": _layout_of(sheet_index.layout),
            "frames": [
                {"number": frame.label, "level": frame.level, "area": asdict(frame.area)}
                for frame in sheet_index.frames
            ],
        },
        "sheets": [
            {
                "number": sheet.number,
                "level": sheet.level,
                "orientation": sheet.orientation,
                "layout": _layout_of(sheet.layout),
                "scale": sheet.scale,
                "neighbors": sheet.neighbors,
                "overview_page": sheet.overview_page,
                "grid": asdict(grid.lines_on(sheet.area, sheet.layout.map_width_mm)),
                "area_number": sheet.area_number,
                "row": sheet.row,
                "column": sheet.column,
                "rows": sheet.rows,
                "columns": sheet.columns,
            }
            for sheet in sheets
        ],
        "places": [asdict(entry) for entry in places_index_of(points, sheets, grid)],
    }


def _areas_of(sheets: list[Sheet]) -> list[dict[str, Any]]:
    """Each printed area with how its sheets are arranged, for the plan of a wall map."""
    areas: list[dict[str, Any]] = []
    detail_count = 0
    for sheet in sheets:
        if areas and areas[-1]["number"] == sheet.area_number:
            continue
        if sheet.level is PrintLevel.DETAIL:
            detail_count += 1
        areas.append(
            {
                "number": sheet.area_number,
                "level": sheet.level,
                # Street-level areas are named "Area 1", "Area 2"... as in the print panel.
                "detail_number": detail_count if sheet.level is PrintLevel.DETAIL else None,
                "scale": sheet.scale,
                "rows": sheet.rows,
                "columns": sheet.columns,
                "first_page": sheet.number,
            }
        )
    return areas


def _layout_of(layout: PageLayout) -> dict[str, float]:
    return {
        "paper_width_mm": layout.paper_width_mm,
        "paper_height_mm": layout.paper_height_mm,
        "margin_mm": layout.margin_mm,
        "footer_mm": layout.footer_mm,
        "map_width_mm": layout.map_width_mm,
        "map_height_mm": layout.map_height_mm,
    }
