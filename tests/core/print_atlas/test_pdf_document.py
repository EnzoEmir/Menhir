from menhir.core.models import BoundingBox, PageOrientation, PrintArea, PrintLevel
from menhir.core.print_atlas.atlas_plan import plan_atlas
from menhir.core.print_atlas.pdf_document import ATTRIBUTION, build_document
from menhir.core.print_atlas.sheets import sheets_of

BLOCK = BoundingBox(south=-15.801, west=-47.901, north=-15.799, east=-47.899)
LARGE_REGION = BoundingBox(south=-17, west=-49, north=-15, east=-47)


def print_area(area: BoundingBox, scale: int, orientation: PageOrientation) -> PrintArea:
    return PrintArea(1, 1, PrintLevel.DETAIL, area, scale, orientation)


def test_sheets_follow_the_page_order_and_skip_areas_with_too_many_pages() -> None:
    planned_areas = plan_atlas(
        [
            print_area(BLOCK, 5_000, PageOrientation.LANDSCAPE),
            print_area(LARGE_REGION, 5_000, PageOrientation.PORTRAIT),
            print_area(BLOCK, 10_000, PageOrientation.PORTRAIT),
        ]
    )

    sheets = sheets_of(planned_areas)

    assert [sheet.number for sheet in sheets] == [1, 2]
    assert [sheet.orientation for sheet in sheets] == ["landscape", "portrait"]
    assert sheets[0].layout.map_width_mm == 277


def test_every_sheet_has_its_number_and_the_credits() -> None:
    sheets = sheets_of(plan_atlas([print_area(BLOCK, 5_000, PageOrientation.PORTRAIT)]))

    document = build_document(sheets, "Stonefield <old town>", "http://127.0.0.1/sheets")

    assert document.count("class='sheet portrait'") == 1
    assert document.count(ATTRIBUTION) == 1
    assert "src='http://127.0.0.1/sheets/1'" in document
    assert "<span class='page-number'>1</span>" in document
    assert "Stonefield &lt;old town&gt;" in document
