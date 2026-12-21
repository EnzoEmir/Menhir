import pytest
from playwright.sync_api import Page, expect

from tests.e2e.conftest import RunningApp


@pytest.fixture
def map_page(page: Page, running_app: RunningApp) -> Page:
    running_app.add_ready_map("Stonefield")
    page.goto(running_app.address)
    expect(page.locator("#map canvas")).to_be_visible()
    return page


def choose_language(page: Page, settings_button: str, language: str, save_button: str) -> None:
    page.locator("#map-name").click()
    page.get_by_role("button", name=settings_button).click()
    page.get_by_role("combobox").select_option(language)
    page.get_by_role("button", name=save_button).click()


def test_language_can_be_changed_and_is_remembered(map_page: Page) -> None:
    choose_language(map_page, "Settings", "Português (Brasil)", "Save")

    expect(map_page.get_by_role("button", name="Adicionar lugar")).to_be_visible()
    expect(map_page.locator("html")).to_have_attribute("lang", "pt-BR")
    expect(map_page.get_by_role("button", name="Aproximar")).to_be_attached()

    map_page.reload()
    expect(map_page.get_by_role("button", name="Buscar lugares")).to_be_visible()

    choose_language(map_page, "Configurações", "English", "Salvar")
    expect(map_page.get_by_role("button", name="Add place")).to_be_visible()


def test_distances_use_the_decimal_separator_of_the_language(map_page: Page) -> None:
    choose_language(map_page, "Settings", "Português (Brasil)", "Save")
    map_page.get_by_role("button", name="Buscar lugares").click()
    map_page.get_by_label("O que buscar").select_option("Farmácias")
    map_page.get_by_role("button", name="Buscar", exact=True).click()

    expect(map_page.get_by_role("listitem").last).to_contain_text("1,5 km")


def test_hidden_layers_stay_hidden_after_reopening(map_page: Page) -> None:
    map_page.get_by_text("Layers", exact=True).click()
    map_page.get_by_role("checkbox", name="Metro").uncheck()
    map_page.get_by_role("checkbox", name="Boundaries").check()
    map_page.wait_for_timeout(500)

    map_page.reload()
    map_page.get_by_text("Layers", exact=True).click()

    expect(map_page.get_by_role("checkbox", name="Metro")).not_to_be_checked()
    expect(map_page.get_by_role("checkbox", name="Boundaries")).to_be_checked()
