from dataclasses import dataclass

from menhir.core.models import BoundingBox, PageOrientation
from menhir.core.print_atlas.atlas_plan import LAYOUTS, PlannedArea
from menhir.core.print_atlas.page_grid import PageLayout


@dataclass(frozen=True)
class Sheet:
    """One printed page of the atlas."""

    number: int
    area: BoundingBox
    orientation: PageOrientation
    layout: PageLayout
    scale: int


def sheets_of(planned_areas: list[PlannedArea]) -> list[Sheet]:
    """Every sheet of the atlas, in page order. Areas with too many pages are left out."""
    return [
        Sheet(
            number=page.number,
            area=page.area,
            orientation=planned.print_area.orientation,
            layout=LAYOUTS[planned.print_area.orientation],
            scale=planned.print_area.scale,
        )
        for planned in planned_areas
        if planned.grid
        for page in planned.grid.pages
    ]
