from dataclasses import dataclass
from math import cos, floor, radians

from menhir.core.geography import to_web_mercator
from menhir.core.models import BoundingBox

CELL_SIZE_KM = 1.0
# Closer lines than this make the map hard to read, so only every second, fifth... is drawn.
MIN_LINE_SPACING_MM = 8
LINE_STEPS = (1, 2, 5, 10, 20, 50)
LETTERS = "ABCDEFGHIJKLMNOPQRSTUVWXYZ"


@dataclass(frozen=True)
class GridLine:
    # From 0 at the west or north edge of the sheet to 1 at the east or south edge.
    position: float
    # Label of the cell that starts at this line, toward the east or the south.
    label: str


@dataclass(frozen=True)
class SheetGrid:
    columns: list[GridLine]
    rows: list[GridLine]
    # Labels of the cells cut by the west and north edges, which start before the sheet does.
    first_column_label: str
    first_row_label: str


class CoordinateGrid:
    """Squares of fixed size over the whole map, named like A1, B2... AA10.

    The same square has the same name on every sheet of the atlas.
    """

    def __init__(self, atlas_area: BoundingBox) -> None:
        """atlas_area must cover every sheet, so that A1 is the northwest corner of all of them."""
        # Squares of 1 km on the ground, measured at the middle of the atlas.
        stretch = 1 / cos(radians((atlas_area.south + atlas_area.north) / 2))
        self._cell_size = CELL_SIZE_KM * 1000 * stretch
        self._west, self._north = to_web_mercator(atlas_area.north, atlas_area.west)

    def cell_of(self, latitude: float, longitude: float) -> str:
        x, y = to_web_mercator(latitude, longitude)
        return self._column_label(self._column_at(x)) + self._row_label(self._row_at(y))

    def lines_on(self, sheet_area: BoundingBox, map_width_mm: float) -> SheetGrid:
        west, south = to_web_mercator(sheet_area.south, sheet_area.west)
        east, north = to_web_mercator(sheet_area.north, sheet_area.east)
        cell_size_mm = self._cell_size / (east - west) * map_width_mm
        step = next(
            (step for step in LINE_STEPS if cell_size_mm * step >= MIN_LINE_SPACING_MM),
            LINE_STEPS[-1],
        )
        first_column, last_column = self._column_at(west), self._column_at(east)
        first_row, last_row = self._row_at(north), self._row_at(south)
        columns = [
            GridLine((self._x_of(column) - west) / (east - west), self._column_label(column))
            for column in range(first_column + 1, last_column + 1)
            if column % step == 0
        ]
        rows = [
            GridLine((north - self._y_of(row)) / (north - south), self._row_label(row))
            for row in range(first_row + 1, last_row + 1)
            if row % step == 0
        ]
        return SheetGrid(
            columns=columns,
            rows=rows,
            first_column_label=self._column_label(first_column),
            first_row_label=self._row_label(first_row),
        )

    def _column_at(self, x: float) -> int:
        return floor((x - self._west) / self._cell_size)

    def _row_at(self, y: float) -> int:
        return floor((self._north - y) / self._cell_size)

    def _x_of(self, column: int) -> float:
        return self._west + column * self._cell_size

    def _y_of(self, row: int) -> float:
        return self._north - row * self._cell_size

    @staticmethod
    def _column_label(column: int) -> str:
        """0 is A, 25 is Z, 26 is AA, like the columns of a spreadsheet."""
        if column < 0:
            return "-"
        label = ""
        number = column + 1
        while number:
            number, remainder = divmod(number - 1, len(LETTERS))
            label = LETTERS[remainder] + label
        return label

    @staticmethod
    def _row_label(row: int) -> str:
        return str(row + 1) if row >= 0 else "-"
