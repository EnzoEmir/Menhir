import pytest
from playwright.sync_api import FloatRect, Locator, Page, expect

from menhir.core.geography import distance_in_km
from tests.e2e.conftest import RunningApp, wait_for_still_picture

# The part of the map that the search panel leaves visible.
MAP_BESIDE_PANEL = FloatRect(x=400, y=100, width=700, height=600)
# Draws a circle with the module of the app, as the search panel does.
CIRCLE_AROUND = """async ([latitude, longitude, radiusKm]) => {
  const { circleAround } = await import("/static/js/search-area.js");
  return circleAround({ latitude, longitude }, radiusKm).geometry.coordinates[0];
}"""


@pytest.fixture
def search_panel(page: Page, running_app: RunningApp) -> Locator:
    running_app.add_ready_map("Stonefield")
    page.goto(running_app.address)
    page.get_by_role("button", name="Find places").click()
    return page.get_by_role("region", name="Find places")


def search_pharmacies(search_panel: Locator) -> None:
    search_panel.get_by_label("What to find").select_option("Pharmacies")
    search_panel.get_by_role("button", name="Search").click()
    expect(search_panel.get_by_role("listitem")).to_have_count(3)


def saved_names(page: Page) -> list[str]:
    points = page.evaluate("async () => (await fetch('/api/maps/1/points')).json()")
    return [point["details"]["name"] for point in points]


def test_only_added_places_are_saved(page: Page, search_panel: Locator) -> None:
    search_pharmacies(search_panel)
    expect(search_panel.get_by_role("status")).to_contain_text("3 found")
    assert saved_names(page) == []

    search_panel.get_by_role("button", name="Skip Granite Pharmacy").click()
    expect(search_panel.get_by_role("listitem")).to_have_count(2)
    search_panel.get_by_role("button", name="Add Moss Pharmacy").click()
    expect(search_panel.get_by_role("listitem")).to_have_count(1)
    search_panel.get_by_role("button", name="Close", exact=True).click()

    expect(search_panel).to_be_hidden()
    assert saved_names(page) == ["Moss Pharmacy"]


def test_all_places_can_be_added_at_once(page: Page, search_panel: Locator) -> None:
    search_pharmacies(search_panel)

    search_panel.get_by_role("button", name="Add all").click()

    expect(search_panel.get_by_role("status")).to_have_text("All reviewed. Places added: 3.")
    assert saved_names(page) == ["Granite Pharmacy", "Moss Pharmacy", "Pharmacy"]
    search_panel.get_by_role("button", name="Search").click()
    expect(search_panel.get_by_role("status")).to_contain_text("Nothing new found here")


def test_limits_are_explained(search_panel: Locator) -> None:
    search_panel.get_by_label("What to find").select_option("Pharmacies")
    search_panel.get_by_label("How many at most").fill("2")
    search_panel.get_by_role("button", name="Search").click()
    expect(search_panel.get_by_role("status")).to_contain_text("Showing the 2 nearest of 3")

    search_panel.get_by_label("Up to how many km away").fill("0.5")
    search_panel.get_by_role("button", name="Search").click()
    expect(search_panel.get_by_role("status")).to_contain_text("1 found")


def test_search_can_start_from_a_place_of_mine(page: Page, search_panel: Locator) -> None:
    search_panel.get_by_role("button", name="Close", exact=True).click()
    page.get_by_role("button", name="Add place").click()
    page.get_by_label("Location").fill("23.005, 5.005")
    page.get_by_label("Name", exact=True).fill("My house")
    page.get_by_role("button", name="Save place").click()
    page.get_by_role("button", name="Find places").click()
    search_panel.get_by_label("Around").select_option("My house")

    search_pharmacies(search_panel)

    expect(search_panel.get_by_role("listitem").first).to_contain_text("0.0 km")


def test_clicking_a_pin_highlights_its_result(page: Page, search_panel: Locator) -> None:
    search_pharmacies(search_panel)
    search_panel.get_by_role("button", name="Granite Pharmacy", exact=False).first.click()
    page.wait_for_timeout(1000)

    search_panel.get_by_role("button", name="Skip Moss Pharmacy").click()
    page.locator("#map").click(position={"x": 600, "y": 380})

    expect(search_panel.locator("li.selected")).to_contain_text("Granite Pharmacy")


def test_added_categories_can_be_hidden(page: Page, search_panel: Locator) -> None:
    page.get_by_text("Layers", exact=True).click()
    expect(page.get_by_role("checkbox", name="Pharmacies")).to_be_hidden()

    search_pharmacies(search_panel)
    search_panel.get_by_role("button", name="Add all").click()

    expect(page.get_by_role("checkbox", name="Pharmacies")).to_be_checked()
    expect(page.get_by_role("checkbox", name="Police")).to_be_hidden()
    search_panel.get_by_role("button", name="Close", exact=True).click()
    page.wait_for_timeout(1000)
    picture_with_pharmacies = page.screenshot(clip={"x": 300, "y": 80, "width": 550, "height": 600})
    page.get_by_role("checkbox", name="Pharmacies").uncheck()
    page.wait_for_timeout(1000)
    assert (
        page.screenshot(clip={"x": 300, "y": 80, "width": 550, "height": 600})
        != picture_with_pharmacies
    )


def test_something_else_is_found_by_name(page: Page, search_panel: Locator) -> None:
    expect(search_panel.get_by_label("Name or kind of place")).to_be_hidden()
    search_panel.get_by_label("What to find").select_option("Something else…")
    search_panel.get_by_label("Name or kind of place").fill("granite")
    search_panel.get_by_role("button", name="Search").click()

    expect(search_panel.get_by_role("listitem")).to_have_count(1)
    search_panel.get_by_role("button", name="Add Granite Pharmacy").click()
    expect(page.locator("[data-category=pharmacy]")).to_be_attached()
    assert saved_names(page) == ["Granite Pharmacy"]


def test_online_search_problem_is_explained(search_panel: Locator) -> None:
    search_panel.get_by_label("What to find").select_option("Pharmacies")
    search_panel.get_by_label("Search online for the latest data").check()
    search_panel.get_by_role("button", name="Search").click()

    expect(search_panel.get_by_role("status")).to_contain_text("online search did not answer")


def test_search_circle_ends_at_the_search_radius(page: Page, search_panel: Locator) -> None:
    ring = page.evaluate(CIRCLE_AROUND, [-15.8, -47.9, 3])

    distances = [
        distance_in_km((-15.8, -47.9), (latitude, longitude)) for longitude, latitude in ring
    ]
    assert distances == pytest.approx([3] * len(ring), abs=0.001)
    assert ring[0] == ring[-1]


def test_map_shows_the_search_circle_while_the_panel_is_open(
    page: Page, search_panel: Locator
) -> None:
    # Names move a little when something is drawn over them, so they are left out.
    page.get_by_text("Layers", exact=True).click()
    page.get_by_role("checkbox", name="Names").uncheck()
    page.get_by_text("Layers", exact=True).click()
    search_panel.get_by_label("Up to how many km away").fill("0.3")
    with_small_circle = wait_for_still_picture(page, MAP_BESIDE_PANEL)

    search_panel.get_by_label("Up to how many km away").fill("1")
    with_large_circle = wait_for_still_picture(page, MAP_BESIDE_PANEL)
    search_panel.get_by_role("button", name="Close", exact=True).click()
    without_circle = wait_for_still_picture(page, MAP_BESIDE_PANEL)

    assert with_large_circle != with_small_circle
    assert without_circle not in (with_small_circle, with_large_circle)
