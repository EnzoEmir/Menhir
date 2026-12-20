from playwright.sync_api import ConsoleMessage, Page, expect

from tests.e2e.conftest import RunningApp


def test_map_is_drawn_without_any_remote_request(page: Page, running_app: RunningApp) -> None:
    running_app.add_ready_map("Stonefield")
    requested_addresses: list[str] = []
    problems: list[str] = []

    def collect_problem(message: ConsoleMessage) -> None:
        # Speed warnings from the graphics driver, normal in a browser without a real screen.
        if "GL Driver Message" not in message.text:
            problems.append(message.text)

    page.on("request", lambda request: requested_addresses.append(request.url))
    page.on("console", collect_problem)
    page.on("pageerror", lambda error: problems.append(str(error)))

    page.goto(running_app.address)

    expect(page.get_by_role("heading", name="Stonefield")).to_be_visible()
    expect(page.get_by_text("© OpenStreetMap contributors")).to_be_visible()
    expect(page.get_by_text("© OpenMapTiles")).to_be_visible()
    page.wait_for_load_state("networkidle")
    assert problems == []
    assert any(address.endswith("/map.pmtiles") for address in requested_addresses)
    local_schemes = (running_app.address, "blob:", "data:")
    assert [url for url in requested_addresses if not url.startswith(local_schemes)] == []


def test_missing_map_is_explained(page: Page, running_app: RunningApp) -> None:
    page.goto(running_app.address)

    expect(page.get_by_role("status")).to_have_text("No map yet. Create one to see it here.")
