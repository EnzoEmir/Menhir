import pytest
from playwright.sync_api import Page, expect

from menhir.core import database
from menhir.core.models import PointDetails
from tests.e2e.conftest import RunningApp
from tests.fixtures.build_fictional_map import TOWN_AREA

# Stands in for desktop.WindowApi, which only exists in the Windows window.
FAKE_WINDOW_API = """
window.pywebview = {
  api: {
    save_text_file: async (fileName, text) => {
      window.savedFile = { fileName, text };
      return true;
    },
  },
};
"""


@pytest.fixture
def map_page(page: Page, running_app: RunningApp) -> Page:
    running_app.add_ready_map("Stonefield")
    with database.open_database(running_app.directories.database_file) as connection:
        [map_project] = database.list_map_projects(connection)
        middle = ((TOWN_AREA.south + TOWN_AREA.north) / 2, (TOWN_AREA.west + TOWN_AREA.east) / 2)
        details = PointDetails("Old Mill", "marker", "#c62828")
        database.create_manual_point(connection, map_project.id, details, *middle)
    return page


def test_places_are_downloaded_in_a_browser(map_page: Page, running_app: RunningApp) -> None:
    map_page.goto(running_app.address)
    expect(map_page.locator("#map canvas")).to_be_visible()
    map_page.locator("#map-name").click()

    with map_page.expect_download() as download_info:
        map_page.get_by_role("button", name="For Organic Maps (KML)").click()

    download = download_info.value
    assert download.suggested_filename == "Stonefield.kml"
    assert "<name>Old Mill</name>" in download.path().read_text(encoding="utf-8")


def test_places_are_saved_by_the_window_in_windows(map_page: Page, running_app: RunningApp) -> None:
    map_page.add_init_script(FAKE_WINDOW_API)
    map_page.goto(running_app.address)
    expect(map_page.locator("#map canvas")).to_be_visible()
    map_page.locator("#map-name").click()

    map_page.get_by_role("button", name="For OsmAnd (GPX)").click()

    # A function, not an expression: the app forbids evaluating text as code.
    map_page.wait_for_function("() => window.savedFile")
    saved_file = map_page.evaluate("window.savedFile")
    assert saved_file["fileName"] == "Stonefield.gpx"
    assert "<name>Old Mill</name>" in saved_file["text"]
    expect(map_page.locator("#maps-menu")).to_be_hidden()
