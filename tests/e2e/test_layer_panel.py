import time

import pytest
from playwright.sync_api import FloatRect, Page, expect

from menhir.core.poi_categories import PoiCategory
from tests.e2e.conftest import RunningApp

READ_LAYERS = """
async (visibleGroups) => {
  const { createMapStyle } = await import("/static/js/map-style.js");
  return createMapStyle("http://example.test/map", new Set(visibleGroups)).layers.map((layer) => ({
    id: layer.id,
    groups: layer.metadata?.groups ?? [],
    isVisible: layer.layout.visibility === "visible",
  }));
}
"""
SECONDS_TO_REDRAW = 10
# Leaves out the layer panel, which changes by itself when a box is clicked.
MAP_ONLY_AREA: FloatRect = {"x": 0, "y": 80, "width": 850, "height": 640}


@pytest.fixture
def map_page(page: Page, running_app: RunningApp) -> Page:
    running_app.add_ready_map("Stonefield")
    page.goto(running_app.address)
    page.get_by_text("Layers", exact=True).click()
    return page


def wait_for_still_picture(page: Page) -> bytes:
    deadline = time.monotonic() + SECONDS_TO_REDRAW
    previous_picture = b""
    while time.monotonic() < deadline:
        current_picture = page.screenshot(clip=MAP_ONLY_AREA)
        if current_picture == previous_picture:
            return current_picture
        previous_picture = current_picture
        page.wait_for_timeout(400)
    raise AssertionError("the map never stopped changing")


def visible_layer_ids(page: Page, visible_groups: list[str]) -> set[str]:
    layers = page.evaluate(READ_LAYERS, visible_groups)
    return {layer["id"] for layer in layers if layer["isVisible"]}


def test_only_boundaries_start_hidden(map_page: Page) -> None:
    expect(map_page.get_by_role("checkbox", checked=False)).to_have_count(1)
    expect(map_page.get_by_role("checkbox", name="Boundaries")).not_to_be_checked()


@pytest.mark.parametrize(
    "layer_name", ["Streets", "Names", "Rivers and lakes", "Green areas", "Metro"]
)
def test_turning_a_layer_off_and_on_changes_the_picture(map_page: Page, layer_name: str) -> None:
    checkbox = map_page.get_by_role("checkbox", name=layer_name)
    complete_picture = wait_for_still_picture(map_page)

    checkbox.uncheck()
    assert wait_for_still_picture(map_page) != complete_picture

    checkbox.check()
    assert wait_for_still_picture(map_page) == complete_picture


def test_boundaries_can_be_shown(map_page: Page) -> None:
    picture_without_boundaries = wait_for_still_picture(map_page)

    map_page.get_by_role("checkbox", name="Boundaries").check()

    assert wait_for_still_picture(map_page) != picture_without_boundaries


def test_every_checkbox_controls_some_layer(map_page: Page) -> None:
    checkboxes = map_page.locator("input[name=layer-group]").all()
    checkbox_groups = {checkbox.get_attribute("value") for checkbox in checkboxes}

    layers = map_page.evaluate(READ_LAYERS, [])

    layer_groups = {group for layer in layers for group in layer["groups"]}
    assert checkbox_groups == {*layer_groups, "places", *PoiCategory}


def test_names_follow_the_layer_they_describe(map_page: Page) -> None:
    assert "main-road-name" in visible_layer_ids(map_page, ["names", "streets"])
    assert "main-road-name" not in visible_layer_ids(map_page, ["names"])
    assert "city-name" in visible_layer_ids(map_page, ["names"])
    assert "city-name" not in visible_layer_ids(map_page, ["streets"])
