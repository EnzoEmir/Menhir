import unicodedata
from dataclasses import dataclass

from menhir.core.models import Point, PrintLevel
from menhir.core.print_atlas.coordinate_grid import CoordinateGrid
from menhir.core.print_atlas.sheets import Sheet

# Places without a category are shown and hidden with this group on the map.
PLACES_GROUP = "places"


@dataclass(frozen=True)
class PlaceEntry:
    """One line of the list of places at the end of the atlas."""

    name: str
    page: int
    square: str


def printed_points(points: list[Point], hidden_groups: tuple[str, ...]) -> list[Point]:
    """The points drawn on the sheets: the layer panel may hide all of them or some categories."""
    if PLACES_GROUP in hidden_groups:
        return []
    return [point for point in points if (point.category or PLACES_GROUP) not in hidden_groups]


def places_index_of(
    points: list[Point], sheets: list[Sheet], grid: CoordinateGrid
) -> list[PlaceEntry]:
    """Where to find each point on paper, in alphabetical order. Points on no sheet are left out."""
    entries = []
    for point in points:
        sheet = _best_sheet_for(point, sheets)
        if sheet is None:
            continue
        square = grid.cell_of(point.latitude, point.longitude)
        entries.append(PlaceEntry(point.details.name, sheet.number, square))
    return sorted(entries, key=lambda entry: (_sort_key(entry.name), entry.name, entry.page))


def _best_sheet_for(point: Point, sheets: list[Sheet]) -> Sheet | None:
    """The sheet that shows the point largest, and away from the edges where sheets overlap."""
    candidates = [sheet for sheet in sheets if sheet.area.contains(point.latitude, point.longitude)]
    if not candidates:
        return None
    return max(
        candidates,
        key=lambda sheet: (
            sheet.level is PrintLevel.DETAIL,
            -sheet.scale,
            _distance_to_edge(point, sheet),
        ),
    )


def _distance_to_edge(point: Point, sheet: Sheet) -> float:
    """From 0 on an edge of the sheet to 0.5 at its center."""
    area = sheet.area
    across = (point.longitude - area.west) / (area.east - area.west)
    down = (point.latitude - area.south) / (area.north - area.south)
    return min(across, 1 - across, down, 1 - down)


def _sort_key(name: str) -> str:
    # "Água" goes with the A's and "posto" with "Posto", as in a printed index.
    letters = unicodedata.normalize("NFKD", name)
    return "".join(letter for letter in letters if not unicodedata.combining(letter)).casefold()
