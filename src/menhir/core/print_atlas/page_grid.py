from dataclasses import dataclass, field
from enum import StrEnum
from math import ceil, cos, radians

from menhir.core.geography import from_web_mercator, to_web_mercator
from menhir.core.models import BoundingBox

MILLIMETERS_PER_METER = 1000
MAX_PAGES = 1000
# How much map neighbor sheets share, so that nothing is lost where they meet.
SHEET_OVERLAP_MM = 10


class Direction(StrEnum):
    NORTH = "north"
    SOUTH = "south"
    EAST = "east"
    WEST = "west"


@dataclass(frozen=True)
class PageLayout:
    """A sheet of paper and the part of it where the map is drawn."""

    paper_width_mm: float
    paper_height_mm: float
    # Most home printers cannot print closer to the edge than this.
    margin_mm: float = 10
    # Room below the map for the page number, scale bar, north arrow, legend and credits.
    footer_mm: float = 18

    @property
    def map_width_mm(self) -> float:
        return self.paper_width_mm - 2 * self.margin_mm

    @property
    def map_height_mm(self) -> float:
        return self.paper_height_mm - 2 * self.margin_mm - self.footer_mm


A4_PORTRAIT = PageLayout(paper_width_mm=210, paper_height_mm=297)
A4_LANDSCAPE = PageLayout(paper_width_mm=297, paper_height_mm=210)


@dataclass(frozen=True)
class AtlasPage:
    number: int
    # Counted from the top left page, starting at 0.
    row: int
    column: int
    area: BoundingBox
    # Page number of the neighbor in each direction, for the "continues on page" arrows.
    neighbors: dict[Direction, int] = field(default_factory=dict)


@dataclass(frozen=True)
class PageGrid:
    scale: int
    layout: PageLayout
    overlap_mm: float
    rows: int
    columns: int
    pages: list[AtlasPage]
    # Larger than the requested area: the pages are centered on it and cover it entirely.
    covered_area: BoundingBox


class TooManyPagesError(Exception):
    """The area would need more pages than an atlas can reasonably have at this scale."""


def build_page_grid(
    area: BoundingBox,
    scale: int,
    layout: PageLayout,
    overlap_mm: float = SHEET_OVERLAP_MM,
    first_page_number: int = 1,
) -> PageGrid:
    """Split the area into pages of a fixed scale (1:scale) that overlap their neighbors.

    Pages are numbered from the top left, row by row, like the text of a book.
    """
    if not 0 <= overlap_mm < min(layout.map_width_mm, layout.map_height_mm):
        raise ValueError("the overlap must be smaller than the map on the page")
    # Distances on the web map projection grow toward the poles by 1 / cos(latitude).
    stretch = 1 / cos(radians((area.south + area.north) / 2))
    meters_per_paper_mm = scale / MILLIMETERS_PER_METER * stretch
    page_width = layout.map_width_mm * meters_per_paper_mm
    page_height = layout.map_height_mm * meters_per_paper_mm
    overlap = overlap_mm * meters_per_paper_mm

    west, south = to_web_mercator(area.south, area.west)
    east, north = to_web_mercator(area.north, area.east)
    columns = _pages_to_cover(east - west, page_width, overlap)
    rows = _pages_to_cover(north - south, page_height, overlap)
    if rows * columns > MAX_PAGES:
        raise TooManyPagesError(f"{rows * columns} pages, more than {MAX_PAGES}")

    covered_width = columns * page_width - (columns - 1) * overlap
    covered_height = rows * page_height - (rows - 1) * overlap
    grid_west = (west + east - covered_width) / 2
    grid_north = (south + north + covered_height) / 2

    def page_area(row: int, column: int) -> BoundingBox:
        page_west = grid_west + column * (page_width - overlap)
        page_north = grid_north - row * (page_height - overlap)
        return _area_between(
            page_west, page_north - page_height, page_west + page_width, page_north
        )

    pages = [
        AtlasPage(
            number=first_page_number + row * columns + column,
            row=row,
            column=column,
            area=page_area(row, column),
            neighbors=_neighbors(row, column, rows, columns, first_page_number),
        )
        for row in range(rows)
        for column in range(columns)
    ]
    covered_area = _area_between(
        grid_west, grid_north - covered_height, grid_west + covered_width, grid_north
    )
    return PageGrid(scale, layout, overlap_mm, rows, columns, pages, covered_area)


def fit_to_frame(area: BoundingBox, width_mm: float, height_mm: float) -> BoundingBox:
    """Grow the area on one side so that it has the shape of the frame, keeping its center."""
    west, south = to_web_mercator(area.south, area.west)
    east, north = to_web_mercator(area.north, area.east)
    frame_shape = width_mm / height_mm
    if (east - west) / (north - south) < frame_shape:
        extra_width = (north - south) * frame_shape - (east - west)
        west, east = west - extra_width / 2, east + extra_width / 2
    else:
        extra_height = (east - west) / frame_shape - (north - south)
        south, north = south - extra_height / 2, north + extra_height / 2
    return _area_between(west, south, east, north)


def _pages_to_cover(length: float, page_length: float, overlap: float) -> int:
    """Each page after the first adds its length minus the part it shares with the previous."""
    if length <= page_length:
        return 1
    return 1 + ceil((length - page_length) / (page_length - overlap))


def _area_between(west: float, south: float, east: float, north: float) -> BoundingBox:
    south_latitude, west_longitude = from_web_mercator(west, south)
    north_latitude, east_longitude = from_web_mercator(east, north)
    return BoundingBox(
        south=south_latitude, west=west_longitude, north=north_latitude, east=east_longitude
    )


def _neighbors(
    row: int, column: int, rows: int, columns: int, first_page_number: int
) -> dict[Direction, int]:
    positions = {
        Direction.NORTH: (row - 1, column),
        Direction.SOUTH: (row + 1, column),
        Direction.WEST: (row, column - 1),
        Direction.EAST: (row, column + 1),
    }
    return {
        direction: first_page_number + neighbor_row * columns + neighbor_column
        for direction, (neighbor_row, neighbor_column) in positions.items()
        if 0 <= neighbor_row < rows and 0 <= neighbor_column < columns
    }
