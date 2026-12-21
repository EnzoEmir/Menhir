from menhir.core.models import BoundingBox, PageOrientation, PrintArea, PrintLevel
from menhir.core.print_atlas.atlas_plan import plan_atlas, suggest_regional_scale

TOWN = BoundingBox(south=-15.85, west=-47.95, north=-15.75, east=-47.85)
BLOCK = BoundingBox(south=-15.801, west=-47.901, north=-15.799, east=-47.899)
LARGE_REGION = BoundingBox(south=-17, west=-49, north=-15, east=-47)


def print_area(area_id: int, area: BoundingBox, scale: int) -> PrintArea:
    return PrintArea(
        id=area_id,
        map_project_id=1,
        level=PrintLevel.DETAIL,
        bounding_box=area,
        scale=scale,
        orientation=PageOrientation.PORTRAIT,
    )


def test_pages_are_numbered_across_all_areas() -> None:
    town_area = print_area(1, TOWN, 25_000)
    block_area = print_area(2, BLOCK, 5_000)

    town_plan, block_plan = plan_atlas([town_area, block_area])

    assert town_plan.grid is not None and block_plan.grid is not None
    town_pages = len(town_plan.grid.pages)
    assert [page.number for page in town_plan.grid.pages] == list(range(1, town_pages + 1))
    assert block_plan.grid.pages[0].number == town_pages + 1


def test_area_with_too_many_pages_is_marked_and_skipped_in_the_numbering() -> None:
    too_large_area = print_area(1, LARGE_REGION, 5_000)
    block_area = print_area(2, BLOCK, 5_000)

    large_plan, block_plan = plan_atlas([too_large_area, block_area])

    assert large_plan.grid is None
    assert block_plan.grid is not None
    assert block_plan.grid.pages[0].number == 1


def test_suggested_regional_scale_is_the_most_detailed_one_with_few_pages() -> None:
    assert suggest_regional_scale(BLOCK, PageOrientation.PORTRAIT) == 25_000
    assert suggest_regional_scale(TOWN, PageOrientation.PORTRAIT) == 25_000
    # At 1:200,000 this region needs 30 pages, more than the 20 suggested, and 9 at 1:400,000.
    assert suggest_regional_scale(LARGE_REGION, PageOrientation.PORTRAIT) == 400_000
