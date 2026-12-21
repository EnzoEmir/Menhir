import pytest
from playwright.sync_api import ConsoleMessage, FloatRect, Locator, Page, expect

from tests.e2e.conftest import RunningApp, wait_for_still_picture

MAP_BESIDE_PANEL: FloatRect = {"x": 400, "y": 100, "width": 650, "height": 600}
READ_THEME = """
async ([themeName, layerId]) => {
  const { createMapStyle } = await import("/static/js/map-style.js");
  const layers = createMapStyle("", new Set(), themeName).layers;
  return layers.find((layer) => layer.id === layerId).paint;
}
"""


@pytest.fixture
def problems(page: Page) -> list[str]:
    collected: list[str] = []

    def collect(message: ConsoleMessage) -> None:
        if "GL Driver Message" not in message.text:
            collected.append(message.text)

    page.on("console", collect)
    page.on("pageerror", lambda error: collected.append(str(error)))
    return collected


@pytest.fixture
def map_page(page: Page, running_app: RunningApp, problems: list[str]) -> Page:
    running_app.add_ready_map("Stonefield")
    page.goto(running_app.address)
    page.get_by_role("button", name="Add place").click()
    page.get_by_label("Location").fill("23.015, 5.015")
    page.get_by_label("Name", exact=True).fill("Old well")
    page.get_by_role("button", name="Save place").click()
    # Names move a little when the colors change, so they are left out of the pictures.
    page.get_by_text("Layers", exact=True).click()
    page.get_by_role("checkbox", name="Names").uncheck()
    page.get_by_text("Layers", exact=True).click()
    return page


def open_print_panel(page: Page) -> Locator:
    page.get_by_role("button", name="Print atlas").click()
    panel = page.get_by_role("region", name="Print atlas")
    expect(panel.get_by_text("Total:")).to_be_visible()
    return panel


def test_each_style_looks_different_and_closing_restores_the_screen(
    map_page: Page, problems: list[str]
) -> None:
    print_panel = open_print_panel(map_page)
    print_panel.get_by_role("button", name="Close", exact=True).click()
    screen_picture = wait_for_still_picture(map_page, MAP_BESIDE_PANEL)

    open_print_panel(map_page)
    color_picture = wait_for_still_picture(map_page, MAP_BESIDE_PANEL)
    print_panel.get_by_label("Style").select_option("Black and white")
    black_and_white_picture = wait_for_still_picture(map_page, MAP_BESIDE_PANEL)
    print_panel.get_by_role("button", name="Close", exact=True).click()

    assert len({screen_picture, color_picture, black_and_white_picture}) == 3
    assert wait_for_still_picture(map_page, MAP_BESIDE_PANEL) == screen_picture
    assert problems == []


def test_chosen_style_is_remembered(map_page: Page) -> None:
    print_panel = open_print_panel(map_page)
    print_panel.get_by_label("Style").select_option("Black and white")
    map_page.wait_for_timeout(500)

    map_page.reload()
    print_panel = open_print_panel(map_page)

    expect(print_panel.get_by_label("Style")).to_have_value("black_and_white")


def test_ink_saving_style_leaves_buildings_and_blocks_white(map_page: Page) -> None:
    building = map_page.evaluate(READ_THEME, ["ink_saving", "building"])
    built_up_area = map_page.evaluate(READ_THEME, ["ink_saving", "built-up-area"])

    assert building["fill-color"] == "rgba(0, 0, 0, 0)"
    assert built_up_area["fill-color"] == "#ffffff"


def test_black_and_white_style_uses_patterns_and_no_colors(map_page: Page) -> None:
    water = map_page.evaluate(READ_THEME, ["black_and_white", "water-pattern"])
    metro = map_page.evaluate(READ_THEME, ["black_and_white", "metro-line"])
    main_road = map_page.evaluate(READ_THEME, ["black_and_white", "road-primary-edge"])

    assert water["fill-pattern"] == "pattern-lines"
    assert "fill-color" not in water
    for paint in (metro, main_road):
        assert paint["line-color"] == "#000000"
