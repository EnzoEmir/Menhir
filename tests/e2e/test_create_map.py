import pytest
from playwright.sync_api import Locator, Page, expect

from menhir.core.file_download import DownloadError
from tests.e2e.conftest import RunningApp
from tests.fakes import FakeMapBuild


@pytest.fixture
def new_map_dialog(page: Page, running_app: RunningApp) -> Locator:
    page.goto(running_app.address)
    page.get_by_role("button", name="New map").click()
    return page.get_by_role("dialog", name="New map")


def search_city(new_map_dialog: Locator, city_name: str) -> None:
    new_map_dialog.get_by_label("City", exact=True).fill(city_name)
    new_map_dialog.get_by_role("button", name="Search").click()


def create_stonefield(new_map_dialog: Locator) -> None:
    search_city(new_map_dialog, "Stonefield")
    new_map_dialog.get_by_role("button", name="Create map").click()


def test_map_is_created_from_a_city_name(
    page: Page, new_map_dialog: Locator, map_build: FakeMapBuild
) -> None:
    expect(new_map_dialog.get_by_role("button", name="Create map")).to_be_disabled()
    search_city(new_map_dialog, "Stonefield")
    expect(new_map_dialog.get_by_role("radio")).to_have_count(2)
    new_map_dialog.get_by_label("Map name").fill("My town")
    new_map_dialog.get_by_role("button", name="Create map").click()

    expect(page.get_by_role("heading", name="Creating your map")).to_be_visible()
    expect(page.get_by_text("50 of 200 MB")).to_be_visible()
    expect(page.locator("[aria-current=step]")).to_have_text("Download the region")

    map_build.finish()
    expect(page.locator("#map canvas")).to_be_visible()
    expect(page.get_by_role("heading", name="My town")).to_be_visible()


def test_size_follows_the_chosen_city_and_margin(new_map_dialog: Locator) -> None:
    search_city(new_map_dialog, "Stonefield")
    expect(new_map_dialog.get_by_text("The map will cover 13 × 13 km.")).to_be_visible()

    new_map_dialog.get_by_label("Extra area around the city").fill("20")
    expect(new_map_dialog.get_by_text("The map will cover 43 × 43 km.")).to_be_visible()

    new_map_dialog.get_by_role("radio", name="Stonefield District").check()
    expect(new_map_dialog.get_by_label("Map name")).to_have_value("Stonefield District")
    expect(new_map_dialog.get_by_text("The map will cover 245 × 263 km.")).to_be_visible()


@pytest.mark.parametrize(
    ("city_name", "explanation"),
    [("Nowhere", "No city found with that name"), ("offline", "Check your internet connection")],
)
def test_search_problems_are_explained(
    new_map_dialog: Locator, city_name: str, explanation: str
) -> None:
    search_city(new_map_dialog, city_name)

    expect(new_map_dialog.get_by_role("status")).to_contain_text(explanation)
    expect(new_map_dialog.get_by_role("button", name="Create map")).to_be_disabled()


def test_failed_map_can_be_retried(
    page: Page, new_map_dialog: Locator, map_build: FakeMapBuild
) -> None:
    create_stonefield(new_map_dialog)
    map_build.fail(DownloadError())

    expect(page.get_by_role("alert")).to_contain_text("The download stopped")

    map_build.wait_again()
    page.get_by_role("button", name="Try again").click()
    expect(page.get_by_role("heading", name="Creating your map")).to_be_visible()
    map_build.finish()
    expect(page.locator("#map canvas")).to_be_visible()


def test_cancelling_a_new_map_asks_first(page: Page, new_map_dialog: Locator) -> None:
    create_stonefield(new_map_dialog)
    confirmation = page.get_by_role("alertdialog", name="Cancel Stonefield?")

    page.get_by_role("button", name="Cancel", exact=True).click()
    confirmation.get_by_role("button", name="Go back").click()
    expect(page.get_by_role("heading", name="Creating your map")).to_be_visible()

    page.get_by_role("button", name="Cancel", exact=True).click()
    confirmation.get_by_role("button", name="Cancel map").click()
    expect(page.get_by_role("heading", name="Create your first map")).to_be_visible()


def test_maps_menu_switches_and_deletes_maps(page: Page, running_app: RunningApp) -> None:
    running_app.add_ready_map("Oakdale")
    running_app.add_ready_map("Riverton")
    page.goto(running_app.address)

    page.get_by_role("button", name="Oakdale", exact=True).click()
    page.get_by_role("button", name="Riverton", exact=True).click()
    expect(page.get_by_role("heading", name="Riverton")).to_be_visible()
    expect(page.locator("#map canvas")).to_have_count(1)

    page.locator("#map-name").click()
    page.get_by_role("button", name="Delete Riverton").click()
    page.get_by_role("alertdialog").get_by_role("button", name="Delete map").click()

    expect(page.get_by_role("heading", name="Oakdale")).to_be_visible()
    page.locator("#map-name").click()
    expect(page.locator("#maps-list li")).to_have_count(1)
