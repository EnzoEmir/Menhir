from collections.abc import Iterator
from pathlib import Path

import pytest
from playwright.sync_api import Page, expect

from menhir.api.app import create_app
from menhir.core.app_directories import AppDirectories
from tests.e2e.conftest import serve


class RemovalRequests:
    """Counts the requests instead of closing the app, which would delete its files."""

    def __init__(self) -> None:
        self.count = 0

    def ask(self) -> None:
        self.count += 1


@pytest.fixture
def removal_requests() -> RemovalRequests:
    return RemovalRequests()


@pytest.fixture
def app_address(tmp_path: Path, removal_requests: RemovalRequests) -> Iterator[str]:
    app = create_app(AppDirectories(root=tmp_path), remove_everything=removal_requests.ask)
    with serve(app) as address:
        yield address


def open_removal(page: Page, app_address: str) -> None:
    page.goto(app_address)
    page.locator("#map-name").click()
    page.get_by_role("button", name="Settings").click()
    page.get_by_role("dialog", name="Settings").get_by_role(
        "button", name="Remove everything"
    ).click()


def test_everything_is_removed_after_confirmation(
    page: Page, app_address: str, removal_requests: RemovalRequests
) -> None:
    open_removal(page, app_address)
    confirmation = page.get_by_role("alertdialog", name="Remove everything from Menhir?")
    expect(confirmation).to_contain_text("This cannot be undone.")

    confirmation.get_by_role("button", name="Remove everything").click()

    expect(page.get_by_role("heading", name="Menhir is deleting everything")).to_be_visible()
    assert removal_requests.count == 1


def test_nothing_is_removed_when_the_person_goes_back(
    page: Page, app_address: str, removal_requests: RemovalRequests
) -> None:
    open_removal(page, app_address)

    page.get_by_role("alertdialog", name="Remove everything from Menhir?").get_by_role(
        "button", name="Back"
    ).click()

    expect(page.get_by_role("button", name="New map").first).to_be_visible()
    assert removal_requests.count == 0
