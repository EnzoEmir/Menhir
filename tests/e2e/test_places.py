import re

import pytest
from playwright.sync_api import Locator, Page, expect

from tests.e2e.conftest import RunningApp

MAP_CENTER = {"x": 600, "y": 400}
DRAFT_PIN = "#map .maplibregl-marker"


@pytest.fixture
def map_page(page: Page, running_app: RunningApp) -> Page:
    running_app.add_ready_map("Stonefield")
    page.goto(running_app.address)
    expect(page.get_by_role("button", name="Add place")).to_be_visible()
    return page


def start_new_place(map_page: Page) -> Locator:
    map_page.get_by_role("button", name="Add place").click()
    return map_page.get_by_role("region", name="New place")


def add_place_at_center(map_page: Page, name: str, notes: str = "") -> None:
    editor = start_new_place(map_page)
    map_page.locator("#map").click(position=MAP_CENTER)
    editor.get_by_label("Name").fill(name)
    editor.get_by_label("Notes").fill(notes)
    editor.get_by_role("button", name="Save place").click()
    expect(editor).to_be_hidden()


def open_place_at_center(map_page: Page, name: str) -> Locator:
    card = map_page.get_by_role("region", name=name)

    # The pin is drawn a moment after saving, so the first clicks may find nothing.
    def click_pin_and_check() -> None:
        map_page.locator("#map").click(position={"x": 600, "y": 380})
        expect(card).to_be_visible(timeout=500)

    for _ in range(10):
        try:
            click_pin_and_check()
            return card
        except AssertionError:
            continue
    raise AssertionError(f"the pin of {name} never showed up")


def test_place_is_added_by_clicking_on_the_map(map_page: Page) -> None:
    add_place_at_center(map_page, "Old well", notes="Ask for Petra\nClosed on Mondays")

    card = open_place_at_center(map_page, "Old well")
    expect(card.get_by_text("Ask for Petra")).to_be_visible()

    map_page.reload()
    open_place_at_center(map_page, "Old well")


def test_place_is_added_by_typing_coordinates(map_page: Page) -> None:
    editor = start_new_place(map_page)
    editor.get_by_label("Location").fill("23.015, 5.015")
    expect(map_page.locator(DRAFT_PIN)).to_be_visible()
    editor.get_by_label("Name").fill("Old well")
    editor.get_by_role("button", name="Save place").click()

    card = open_place_at_center(map_page, "Old well")
    expect(card.get_by_text("23.015000, 5.015000")).to_be_visible()


def test_icon_and_color_are_kept(map_page: Page) -> None:
    editor = start_new_place(map_page)
    map_page.locator("#map").click(position=MAP_CENTER)
    editor.get_by_label("Name").fill("Clinic")
    editor.get_by_role("radio", name="Hospital").check(force=True)
    editor.get_by_role("radio", name="Blue").check(force=True)
    editor.get_by_role("button", name="Save place").click()

    open_place_at_center(map_page, "Clinic").get_by_role("button", name="Edit").click()

    editor = map_page.get_by_role("region", name="Edit place")
    expect(editor.get_by_role("radio", name="Hospital")).to_be_checked()
    expect(editor.get_by_role("radio", name="Blue")).to_be_checked()


def test_place_is_moved_by_dragging_its_pin(map_page: Page) -> None:
    add_place_at_center(map_page, "Old well")
    open_place_at_center(map_page, "Old well").get_by_role("button", name="Edit").click()
    editor = map_page.get_by_role("region", name="Edit place")
    original_location = editor.get_by_label("Location").input_value()

    map_page.locator(DRAFT_PIN).hover()
    map_page.mouse.down()
    map_page.mouse.move(800, 600, steps=5)
    map_page.mouse.up()
    expect(editor.get_by_label("Location")).not_to_have_value(original_location)
    editor.get_by_role("button", name="Save place").click()

    expect(editor).to_be_hidden()
    map_page.locator("#map").click(position=MAP_CENTER)
    expect(map_page.get_by_role("region", name="Old well")).to_be_hidden()


def test_going_back_discards_the_changes(map_page: Page) -> None:
    add_place_at_center(map_page, "Old well")
    open_place_at_center(map_page, "Old well").get_by_role("button", name="Edit").click()
    editor = map_page.get_by_role("region", name="Edit place")

    editor.get_by_label("Name").fill("Another name")
    editor.get_by_role("button", name="Go back").click()

    expect(map_page.locator(DRAFT_PIN)).to_have_count(0)
    open_place_at_center(map_page, "Old well")


def test_deleting_a_place_asks_first(map_page: Page) -> None:
    add_place_at_center(map_page, "Old well")
    card = open_place_at_center(map_page, "Old well")
    confirmation = map_page.get_by_role("alertdialog", name="Delete Old well?")

    card.get_by_role("button", name="Delete").click()
    confirmation.get_by_role("button", name="Go back").click()
    expect(card).to_be_visible()

    card.get_by_role("button", name="Delete").click()
    confirmation.get_by_role("button", name="Delete place").click()
    expect(card).to_be_hidden()
    map_page.reload()
    expect(map_page.get_by_role("button", name="Add place")).to_be_visible()
    map_page.locator("#map").click(position={"x": 600, "y": 380})
    expect(card).to_be_hidden()


def test_location_outside_the_map_is_explained(map_page: Page) -> None:
    editor = start_new_place(map_page)
    editor.get_by_label("Location").fill("48.85, 2.35")
    editor.get_by_label("Name").fill("Too far")
    editor.get_by_role("button", name="Save place").click()

    expect(editor.get_by_role("alert")).to_contain_text("outside the map area")


def test_every_icon_can_be_drawn(map_page: Page) -> None:
    start_new_place(map_page)

    broken_icons = map_page.evaluate(
        """async () => {
          const { PLACE_COLORS, PLACE_ICONS, drawPin } = await import("/static/js/place-pin.js");
          const results = await Promise.allSettled(
            PLACE_ICONS.map((icon) => drawPin(icon, PLACE_COLORS.red)),
          );
          return PLACE_ICONS.filter((_, position) => results[position].status === "rejected");
        }"""
    )

    assert broken_icons == []
    icon_names = [
        image.get_attribute("alt") for image in map_page.locator("#place-icons img").all()
    ]
    assert all(re.match(r"^[A-Z]", icon_name or "") for icon_name in icon_names)
