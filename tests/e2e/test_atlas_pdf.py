import re
from pathlib import Path

import pytest
from playwright.sync_api import Page, expect

from menhir.api import atlas
from tests.e2e.conftest import RunningApp

# Points in a PDF: A4 is 210 x 297 mm, and a point is 1/72 of an inch.
A4_PORTRAIT_POINTS = (595.92, 842.88)


def test_atlas_pdf_is_made_and_opened(
    page: Page, running_app: RunningApp, monkeypatch: pytest.MonkeyPatch
) -> None:
    opened_files: list[Path] = []
    monkeypatch.setattr(atlas, "open_with_default_app", opened_files.append)
    running_app.add_ready_map("Stonefield")
    page.goto(running_app.address)
    page.get_by_role("button", name="Print atlas").click()
    print_panel = page.get_by_role("region", name="Print atlas")
    print_panel.get_by_role("button", name="Use what is on screen").click()
    expect(print_panel.get_by_text("Total: 5 sheets of map.")).to_be_visible()

    print_panel.get_by_role("button", name="Create PDF").click()
    expect(print_panel.get_by_text("The PDF is ready.")).to_be_visible(timeout=120_000)
    print_panel.get_by_role("button", name="Open PDF").click()

    expect(print_panel.get_by_role("button", name="Create PDF again")).to_be_visible()
    [pdf_file] = opened_files
    pdf = pdf_file.read_bytes()
    assert pdf.startswith(b"%PDF")
    page_sizes = re.findall(rb"/MediaBox \[0 0 ([\d.]+) ([\d.]+)\]", pdf)
    assert len(page_sizes) == 5
    for width, height in page_sizes:
        assert sorted([float(width), float(height)]) == pytest.approx(A4_PORTRAIT_POINTS, abs=1)
