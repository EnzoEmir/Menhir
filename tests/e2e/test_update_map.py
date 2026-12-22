import pytest
from playwright.sync_api import Page, expect

from menhir.core.file_download import DownloadError
from tests.e2e.conftest import RunningApp
from tests.fakes import FakeMapBuild


@pytest.fixture
def map_page(page: Page, running_app: RunningApp) -> Page:
    running_app.add_ready_map("Stonefield")
    page.goto(running_app.address)
    expect(page.locator("#map canvas")).to_be_visible()
    return page


def start_update(page: Page) -> None:
    page.locator("#map-name").click()
    page.get_by_role("button", name="Update map data").click()
    confirmation = page.get_by_role("alertdialog", name="Update the data of Stonefield?")
    expect(confirmation).to_contain_text("Your places, print areas and settings stay as they are.")
    confirmation.get_by_role("button", name="Update").click()
    expect(page.get_by_role("heading", name="Updating your map")).to_be_visible()


def test_updated_map_comes_back_when_the_update_ends(
    map_page: Page, map_build: FakeMapBuild
) -> None:
    start_update(map_page)

    map_build.finish()

    expect(map_page.locator("#map canvas")).to_be_visible()
    expect(map_page.get_by_role("button", name="Add place")).to_be_visible()
    assert map_build.refreshed_data == [True]


def test_failed_update_shows_the_reason_and_the_previous_map(
    map_page: Page, map_build: FakeMapBuild
) -> None:
    start_update(map_page)

    map_build.fail(DownloadError())

    expect(map_page.get_by_role("alert")).to_contain_text("keeps its previous data")
    expect(map_page.locator("#map canvas")).to_be_visible()


def test_cancelled_update_keeps_the_map(map_page: Page) -> None:
    start_update(map_page)

    map_page.get_by_role("button", name="Cancel update").click()

    expect(map_page.locator("#map canvas")).to_be_visible()
    map_page.locator("#map-name").click()
    # The exact name: a map that is not ready shows its state next to it.
    listed_map = map_page.locator("#maps-list").get_by_role("button", name="Stonefield", exact=True)
    expect(listed_map).to_be_visible()
