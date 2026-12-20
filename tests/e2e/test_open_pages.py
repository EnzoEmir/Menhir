import threading
from collections.abc import Iterator
from pathlib import Path

import pytest
from playwright.sync_api import Page

from menhir.api import open_pages
from menhir.api.app import create_app
from menhir.api.open_pages import OpenPages
from menhir.core.app_directories import AppDirectories
from tests.e2e.conftest import serve

SECONDS_WITHOUT_PAGES = 1.0


@pytest.fixture
def app_stopped() -> threading.Event:
    return threading.Event()


@pytest.fixture
def app_address(
    tmp_path: Path, app_stopped: threading.Event, monkeypatch: pytest.MonkeyPatch
) -> Iterator[str]:
    monkeypatch.setattr(open_pages, "SECONDS_WITHOUT_PAGES", SECONDS_WITHOUT_PAGES)
    app = create_app(AppDirectories(root=tmp_path), OpenPages(app_stopped.set))
    with serve(app) as address:
        yield address


def open_and_wait_for_connection(page: Page, app_address: str) -> None:
    with page.expect_response("**/api/open-page"):
        page.goto(app_address)


def test_app_stops_after_the_last_page_is_closed(
    page: Page, app_address: str, app_stopped: threading.Event
) -> None:
    open_and_wait_for_connection(page, app_address)
    assert not app_stopped.wait(SECONDS_WITHOUT_PAGES * 2)

    page.close()

    assert app_stopped.wait(10)


def test_reloading_the_page_keeps_the_app_running(
    page: Page, app_address: str, app_stopped: threading.Event
) -> None:
    open_and_wait_for_connection(page, app_address)

    open_and_wait_for_connection(page, app_address)

    assert not app_stopped.wait(SECONDS_WITHOUT_PAGES * 2)
