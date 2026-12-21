import pytest
from playwright.sync_api import Page, expect

from tests.e2e.conftest import RunningApp


@pytest.fixture
def map_page(page: Page, running_app: RunningApp) -> Page:
    running_app.add_ready_map("Stonefield")
    page.goto(running_app.address)
    expect(page.locator("#map canvas")).to_be_visible()
    return page


@pytest.mark.parametrize(
    ("open_button", "panel_name"),
    [("Find places", "Find places"), ("Print atlas", "Print atlas")],
)
def test_panels_close_with_the_button_at_their_top(
    map_page: Page, open_button: str, panel_name: str
) -> None:
    map_page.get_by_role("button", name=open_button).click()
    panel = map_page.get_by_role("region", name=panel_name)

    panel.get_by_role("button", name="Close panel").click()

    expect(panel).to_be_hidden()
    expect(map_page.get_by_role("button", name=open_button)).to_be_visible()
