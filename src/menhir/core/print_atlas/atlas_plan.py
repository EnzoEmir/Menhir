from dataclasses import dataclass

from menhir.core.models import BoundingBox, PageOrientation, PrintArea, PrintFormat
from menhir.core.print_atlas.page_grid import (
    A4_LANDSCAPE,
    A4_PORTRAIT,
    PageGrid,
    PageLayout,
    TooManyPagesError,
    build_page_grid,
)

REGIONAL_SCALES = (25_000, 50_000, 100_000, 200_000, 400_000)
DETAIL_SCALES = (5_000, 7_500, 10_000, 15_000, 20_000)
DEFAULT_DETAIL_SCALE = 10_000
# The overview should fit in a thin booklet, so that it is quick to find a place in it.
MAX_SUGGESTED_REGIONAL_PAGES = 20

LAYOUTS = {PageOrientation.PORTRAIT: A4_PORTRAIT, PageOrientation.LANDSCAPE: A4_LANDSCAPE}
# Sheets of a wall map have no footer: once glued, they make one map with one legend.
WALL_MAP_LAYOUTS = {
    orientation: PageLayout(layout.paper_width_mm, layout.paper_height_mm, footer_mm=0)
    for orientation, layout in LAYOUTS.items()
}


@dataclass(frozen=True)
class PlannedArea:
    print_area: PrintArea
    # None when the area would need too many pages at its scale.
    grid: PageGrid | None


def layouts_for(print_format: PrintFormat) -> dict[PageOrientation, PageLayout]:
    return WALL_MAP_LAYOUTS if print_format is PrintFormat.WALL_MAP else LAYOUTS


def plan_atlas(
    print_areas: list[PrintArea], print_format: PrintFormat = PrintFormat.ATLAS
) -> list[PlannedArea]:
    """Lay out the pages of every area, numbered one after the other, in the given order."""
    layouts = layouts_for(print_format)
    planned_areas = []
    next_page_number = 1
    for print_area in print_areas:
        try:
            grid = build_page_grid(
                print_area.bounding_box,
                print_area.scale,
                layouts[print_area.orientation],
                first_page_number=next_page_number,
            )
            next_page_number += len(grid.pages)
        except TooManyPagesError:
            grid = None
        planned_areas.append(PlannedArea(print_area, grid))
    return planned_areas


def suggest_regional_scale(area: BoundingBox, orientation: PageOrientation) -> int:
    """Return the most detailed regional scale that keeps the overview short."""
    for scale in REGIONAL_SCALES:
        try:
            grid = build_page_grid(area, scale, LAYOUTS[orientation])
        except TooManyPagesError:
            continue
        if len(grid.pages) <= MAX_SUGGESTED_REGIONAL_PAGES:
            return scale
    return REGIONAL_SCALES[-1]
