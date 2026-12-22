import re
from pathlib import Path

import pytest
from playwright.sync_api import Page, expect

from menhir.api import atlas
from menhir.core import database
from menhir.core.models import PointDetails
from tests.e2e.conftest import RunningApp
from tests.fixtures.build_fictional_map import TOWN_AREA

# Points in a PDF: A4 is 210 x 297 mm, and a point is 1/72 of an inch.
A4_PORTRAIT_POINTS = (595.92, 842.88)


def test_atlas_pdf_is_made_and_opened(
    page: Page, running_app: RunningApp, monkeypatch: pytest.MonkeyPatch
) -> None:
    opened_files: list[Path] = []
    monkeypatch.setattr(atlas, "open_with_default_app", opened_files.append)
    running_app.add_ready_map("Stonefield")
    with database.open_database(running_app.directories.database_file) as connection:
        [map_project] = database.list_map_projects(connection)
        middle = ((TOWN_AREA.south + TOWN_AREA.north) / 2, (TOWN_AREA.west + TOWN_AREA.east) / 2)
        details = PointDetails("Old Mill", "marker", "#c62828")
        database.create_manual_point(connection, map_project.id, details, *middle)
    page.goto(running_app.address)
    page.get_by_role("button", name="Print atlas").click()
    print_panel = page.get_by_role("region", name="Print atlas")
    print_panel.get_by_label("Format").select_option("Atlas (booklet)")
    print_panel.get_by_role("button", name="Use what is on screen").click()
    expect(print_panel.get_by_text("Total: 5 sheets of map.")).to_be_visible()

    print_panel.get_by_role("button", name="Create PDF").click()
    expect(print_panel.get_by_text("The PDF is ready.")).to_be_visible(timeout=120_000)
    print_panel.get_by_role("button", name="Open PDF").click()

    expect(print_panel.get_by_role("button", name="Create PDF again")).to_be_visible()
    [pdf_file] = opened_files
    pdf = pdf_file.read_bytes()
    assert pdf.startswith(b"%PDF")
    page_sizes = [
        (float(width), float(height))
        for width, height in re.findall(rb"/MediaBox \[0 0 ([\d.]+) ([\d.]+)\]", pdf)
    ]
    # The index, the 1 overview sheet and the 4 street-level sheets, then the list of places.
    assert len(page_sizes) == 7
    assert page_sizes[0] == pytest.approx(A4_PORTRAIT_POINTS[::-1], abs=1)
    for page_size in page_sizes[1:]:
        assert page_size == pytest.approx(A4_PORTRAIT_POINTS, abs=1)

    # The choice is remembered.
    page.reload()
    page.get_by_role("button", name="Print atlas").click()
    expect(print_panel.get_by_label("Format")).to_have_value("atlas")


def test_wall_map_pdf_has_an_assembly_page_and_upright_sheets(
    page: Page, running_app: RunningApp, monkeypatch: pytest.MonkeyPatch
) -> None:
    opened_files: list[Path] = []
    monkeypatch.setattr(atlas, "open_with_default_app", opened_files.append)
    running_app.add_ready_map("Stonefield")
    page.goto(running_app.address)
    page.get_by_role("button", name="Print atlas").click()
    print_panel = page.get_by_role("region", name="Print atlas")
    # The wall map is what comes chosen.
    expect(print_panel.get_by_label("Format")).to_have_value("wall_map")
    expect(print_panel.get_by_text("Sheets to cut and glue")).to_be_visible()

    print_panel.get_by_role("button", name="Create PDF").click()
    expect(print_panel.get_by_text("The PDF is ready.")).to_be_visible(timeout=120_000)
    print_panel.get_by_role("button", name="Open PDF").click()

    expect(print_panel.get_by_role("button", name="Create PDF again")).to_be_visible()
    [pdf_file] = opened_files
    assert pdf_file.name == "wall-map.pdf"
    page_sizes = [
        (float(width), float(height))
        for width, height in re.findall(
            rb"/MediaBox \[0 0 ([\d.]+) ([\d.]+)\]", pdf_file.read_bytes()
        )
    ]
    # The index, how to put it together, and the 1 sheet of the town without street areas.
    assert len(page_sizes) == 3
    assert page_sizes[0] == pytest.approx(A4_PORTRAIT_POINTS[::-1], abs=1)
    for page_size in page_sizes[1:]:
        assert page_size == pytest.approx(A4_PORTRAIT_POINTS, abs=1)

    # The atlas keeps its own PDF.
    print_panel.get_by_label("Format").select_option("Atlas (booklet)")
    expect(print_panel.get_by_role("button", name="Create PDF", exact=True)).to_be_visible()
