from dataclasses import dataclass

from menhir.core.models import BoundingBox, PageOrientation, PrintLevel
from menhir.core.print_atlas.atlas_plan import PlannedArea
from menhir.core.print_atlas.page_grid import (
    A4_LANDSCAPE,
    Direction,
    PageGrid,
    PageLayout,
    fit_to_frame,
)


@dataclass(frozen=True)
class Sheet:
    """One printed page of the atlas."""

    number: int
    level: PrintLevel
    area: BoundingBox
    orientation: PageOrientation
    layout: PageLayout
    scale: int
    neighbors: dict[Direction, int]
    # For street-level sheets, the overview page that shows where they are.
    overview_page: int | None
    # Where the sheet goes among those of its area, counted from the top left from 0.
    # A wall map needs it to put the sheets together.
    area_number: int = 1
    row: int = 0
    column: int = 0
    rows: int = 1
    columns: int = 1


@dataclass(frozen=True)
class IndexFrame:
    """An outline on the index page: an overview sheet, or a whole street-level area."""

    label: str
    level: PrintLevel
    area: BoundingBox


@dataclass(frozen=True)
class SheetIndex:
    """The first page: the whole map with every sheet drawn on it."""

    area: BoundingBox
    layout: PageLayout
    frames: list[IndexFrame]


def sheets_of(planned_areas: list[PlannedArea]) -> list[Sheet]:
    """Every sheet of the atlas, in page order. Areas with too many pages are left out."""
    overview_pages = [
        page
        for planned in planned_areas
        if planned.grid and planned.print_area.level is PrintLevel.REGIONAL
        for page in planned.grid.pages
    ]
    sheets = []
    printed_areas = [(planned, planned.grid) for planned in planned_areas if planned.grid]
    for area_number, (planned, grid) in enumerate(printed_areas, start=1):
        level = planned.print_area.level
        for page in grid.pages:
            center = (
                (page.area.south + page.area.north) / 2,
                (page.area.west + page.area.east) / 2,
            )
            overview_page = next(
                (overview.number for overview in overview_pages if overview.area.contains(*center)),
                None,
            )
            sheets.append(
                Sheet(
                    number=page.number,
                    level=level,
                    area=page.area,
                    orientation=planned.print_area.orientation,
                    layout=grid.layout,
                    scale=planned.print_area.scale,
                    neighbors=page.neighbors,
                    overview_page=overview_page if level is PrintLevel.DETAIL else None,
                    area_number=area_number,
                    row=page.row,
                    column=page.column,
                    rows=grid.rows,
                    columns=grid.columns,
                )
            )
    return sheets


def atlas_area_of(map_area: BoundingBox, sheets: list[Sheet]) -> BoundingBox:
    """The smallest area that holds the map and every sheet, which may reach beyond it."""
    areas = [map_area, *(sheet.area for sheet in sheets)]
    return BoundingBox(
        south=min(area.south for area in areas),
        west=min(area.west for area in areas),
        north=max(area.north for area in areas),
        east=max(area.east for area in areas),
    )


def sheet_index_of(map_area: BoundingBox, planned_areas: list[PlannedArea]) -> SheetIndex:
    # The index needs room below the map for the legend and the instructions.
    layout = PageLayout(
        paper_width_mm=A4_LANDSCAPE.paper_width_mm,
        paper_height_mm=A4_LANDSCAPE.paper_height_mm,
        footer_mm=40,
    )
    area = fit_to_frame(map_area, layout.map_width_mm, layout.map_height_mm)
    frames = []
    for planned in planned_areas:
        if planned.grid is None:
            continue
        if planned.print_area.level is PrintLevel.REGIONAL:
            frames += [
                IndexFrame(str(page.number), PrintLevel.REGIONAL, page.area)
                for page in planned.grid.pages
            ]
        else:
            # Street-level sheets are too small on the index to number each one.
            frames.append(_detail_area_frame(planned.grid))
    return SheetIndex(area=area, layout=layout, frames=frames)


def _detail_area_frame(grid: PageGrid) -> IndexFrame:
    first_page, last_page = grid.pages[0].number, grid.pages[-1].number
    label = str(first_page) if first_page == last_page else f"{first_page}–{last_page}"
    return IndexFrame(label, PrintLevel.DETAIL, grid.covered_area)
