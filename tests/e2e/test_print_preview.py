import pytest
from playwright.sync_api import FloatRect, Locator, Page, expect

from tests.e2e.conftest import RunningApp, wait_for_still_picture

# The map to the right of the panel, where the page grid is drawn.
MAP_BESIDE_PANEL: FloatRect = {"x": 400, "y": 100, "width": 650, "height": 600}


@pytest.fixture
def print_panel(page: Page, running_app: RunningApp) -> Locator:
    running_app.add_ready_map("Stonefield")
    page.goto(running_app.address)
    page.get_by_role("button", name="Print atlas").click()
    panel = page.get_by_role("region", name="Print atlas")
    expect(panel.get_by_text("Total:")).to_be_visible()
    return panel


def test_overview_starts_with_a_suggested_scale(print_panel: Locator) -> None:
    overview = print_panel.get_by_role("region", name="Overview")

    expect(overview.get_by_label("Scale")).to_have_value("25000")
    expect(overview.get_by_text("1 sheet", exact=True)).to_be_visible()
    expect(print_panel.get_by_text("Total: 1 sheet of map.")).to_be_visible()
    expect(print_panel.get_by_text("None yet.")).to_be_visible()


def test_detail_area_from_the_screen_adds_numbered_sheets(page: Page, print_panel: Locator) -> None:
    grid_with_overview_only = wait_for_still_picture(page, MAP_BESIDE_PANEL)

    print_panel.get_by_role("button", name="Use what is on screen").click()

    area = print_panel.get_by_role("listitem", name="Area 1")
    expect(area.get_by_label("Scale")).to_have_value("10000")
    expect(area.get_by_text("4 sheets")).to_be_visible()
    expect(print_panel.get_by_text("Total: 5 sheets of map.")).to_be_visible()
    assert wait_for_still_picture(page, MAP_BESIDE_PANEL) != grid_with_overview_only


def test_changing_the_scale_changes_the_count(print_panel: Locator) -> None:
    print_panel.get_by_role("button", name="Use what is on screen").click()
    area = print_panel.get_by_role("listitem", name="Area 1")
    expect(area.get_by_text("4 sheets")).to_be_visible()

    area.get_by_label("Scale").select_option("1:5,000")

    # Twice as detailed: each sheet covers half the width and height, so there are more sheets.
    expect(area.get_by_text("4 sheets")).to_be_hidden()
    sheets_at_5000 = int(area.locator(".page-count").inner_text().split()[0])
    assert sheets_at_5000 > 4

    overview = print_panel.get_by_role("region", name="Overview")
    overview.get_by_label("Paper").select_option("Sideways")
    expect(overview.get_by_label("Paper")).to_have_value("landscape")


def test_detail_area_can_be_drawn_with_the_mouse(page: Page, print_panel: Locator) -> None:
    print_panel.get_by_role("button", name="Draw on the map").click()
    expect(print_panel.get_by_role("status")).to_contain_text("Drag on the map")

    page.mouse.move(500, 300)
    page.mouse.down()
    page.mouse.move(650, 420, steps=5)
    page.mouse.up()

    area = print_panel.get_by_role("listitem", name="Area 1")
    expect(area.get_by_text("1 sheet", exact=True)).to_be_visible()


def test_drawing_can_be_cancelled_with_escape(page: Page, print_panel: Locator) -> None:
    print_panel.get_by_role("button", name="Draw on the map").click()
    page.keyboard.press("Escape")

    page.mouse.move(500, 300)
    page.mouse.down()
    page.mouse.move(650, 420, steps=5)
    page.mouse.up()

    expect(print_panel.get_by_text("None yet.")).to_be_visible()


def test_detail_area_can_be_deleted(print_panel: Locator) -> None:
    print_panel.get_by_role("button", name="Use what is on screen").click()

    print_panel.get_by_role("button", name="Delete Area 1").click()

    expect(print_panel.get_by_text("None yet.")).to_be_visible()
    expect(print_panel.get_by_text("Total: 1 sheet of map.")).to_be_visible()


def test_closing_removes_the_grid(page: Page, print_panel: Locator) -> None:
    # Names move a little when something is drawn over them, so they are left out.
    page.get_by_text("Layers", exact=True).click()
    page.get_by_role("checkbox", name="Names").uncheck()
    page.get_by_text("Layers", exact=True).click()
    print_panel.get_by_role("button", name="Close", exact=True).click()
    map_without_grid = wait_for_still_picture(page, MAP_BESIDE_PANEL)

    page.get_by_role("button", name="Print atlas").click()
    expect(print_panel.get_by_text("Total:")).to_be_visible()
    assert wait_for_still_picture(page, MAP_BESIDE_PANEL) != map_without_grid

    print_panel.get_by_role("button", name="Close", exact=True).click()
    assert wait_for_still_picture(page, MAP_BESIDE_PANEL) == map_without_grid
