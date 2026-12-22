import json
import os
import subprocess
import sys
from collections.abc import Callable
from dataclasses import asdict
from pathlib import Path
from typing import Any

from playwright.sync_api import Browser, Error, Page, Route, sync_playwright

from menhir.core.app_directories import AppDirectories
from menhir.core.models import BoundingBox, MapProject, Point, PrintFormat
from menhir.core.print_atlas.atlas_document import build_atlas_data
from menhir.core.print_atlas.atlas_plan import PlannedArea
from menhir.core.print_atlas.sheets import Sheet, sheet_index_of, sheets_of

DOTS_PER_INCH = 300
CSS_PIXELS_PER_INCH = 96
MILLIMETERS_PER_INCH = 25.4
# Indistinguishable from PNG on paper, at a quarter of the size, so the PDF fits on a phone.
JPEG_QUALITY = 90
SECONDS_PER_SHEET_LIMIT = 120

# Answered by the renderer itself: the app never serves these.
DATA_PATH = "/print-atlas/data"
IMAGES_PATH = "/print-atlas/sheets"
INDEX_IMAGE = "index"


class PrintBrowserError(Exception):
    """The browser that draws the sheets could not be installed or started."""


def install_print_browser(directories: AppDirectories) -> None:
    """Download the browser into the tools folder, unless it is already there. Needs internet."""
    _use_browsers_in(directories)
    if any(directories.print_browser.glob("chromium_headless_shell-*")):
        return
    result = subprocess.run(
        [sys.executable, "-m", "playwright", "install", "chromium", "--only-shell"],
        capture_output=True,
        text=True,
        check=False,
        creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
    )
    if result.returncode != 0:
        raise PrintBrowserError(result.stderr.strip() or result.stdout.strip())


def render_atlas(
    directories: AppDirectories,
    server_address: str,
    map_project: MapProject,
    planned_areas: list[PlannedArea],
    points: list[Point],
    pdf_file: Path,
    report_progress: Callable[[int], None],
    stop_if_cancelled: Callable[[], None],
    print_format: PrintFormat = PrintFormat.ATLAS,
) -> None:
    """Draw the index and every sheet with the map of the running app, and save them as a PDF.

    report_progress receives how many sheets are drawn. stop_if_cancelled is called often,
    and cancels the work by raising an exception.
    """
    _use_browsers_in(directories)
    sheets = sheets_of(planned_areas)
    sheet_index = sheet_index_of(map_project.bounding_box, planned_areas)
    atlas_data = build_atlas_data(map_project, sheet_index, sheets, points, print_format)
    pdf_file.parent.mkdir(parents=True, exist_ok=True)
    partial_file = pdf_file.with_name(f"partial-{pdf_file.name}")
    try:
        with sync_playwright() as playwright:
            try:
                browser = playwright.chromium.launch()
            except Error as error:
                raise PrintBrowserError(str(error)) from error
            map_page = _open_map_page(browser, server_address, map_project.id, sheets)
            images = {
                INDEX_IMAGE: _draw(
                    map_page,
                    sheet_index.area,
                    sheet_index.layout.map_width_mm,
                    sheet_index.layout.map_height_mm,
                    atlas_data["index"]["frames"],
                )
            }
            for drawn_count, sheet in enumerate(sheets, start=1):
                stop_if_cancelled()
                images[str(sheet.number)] = _draw(
                    map_page, sheet.area, sheet.layout.map_width_mm, sheet.layout.map_height_mm
                )
                report_progress(drawn_count)
            stop_if_cancelled()
            _save_pdf(browser, server_address, map_project.id, atlas_data, images, partial_file)
            browser.close()
        partial_file.replace(pdf_file)
    finally:
        partial_file.unlink(missing_ok=True)


def _use_browsers_in(directories: AppDirectories) -> None:
    # Playwright reads this when it starts a browser, and otherwise uses the user profile.
    os.environ["PLAYWRIGHT_BROWSERS_PATH"] = str(directories.print_browser)


def _open_map_page(browser: Browser, server_address: str, map_id: int, sheets: list[Sheet]) -> Page:
    pixels_per_mm = CSS_PIXELS_PER_INCH / MILLIMETERS_PER_INCH
    largest_side_mm = max(
        (max(sheet.layout.map_width_mm, sheet.layout.map_height_mm) for sheet in sheets),
        default=297,
    )
    window_side = round(largest_side_mm * pixels_per_mm) + 10
    page = browser.new_page(
        viewport={"width": window_side, "height": window_side},
        device_scale_factor=DOTS_PER_INCH / CSS_PIXELS_PER_INCH,
    )
    page.set_default_timeout(SECONDS_PER_SHEET_LIMIT * 1000)
    page.goto(f"{server_address}/print.html?map={map_id}")
    return page


def _draw(
    page: Page,
    area: BoundingBox,
    width_mm: float,
    height_mm: float,
    frames: list[dict[str, Any]] | None = None,
) -> bytes:
    page.evaluate(
        "sheet => window.menhirPrint.showSheet(sheet)",
        {**asdict(area), "widthMm": width_mm, "heightMm": height_mm, "frames": frames or []},
    )
    return page.locator("#print-map").screenshot(type="jpeg", quality=JPEG_QUALITY)


def _save_pdf(
    browser: Browser,
    server_address: str,
    map_id: int,
    atlas_data: dict[str, Any],
    images: dict[str, bytes],
    pdf_file: Path,
) -> None:
    page = browser.new_page()
    page.set_default_timeout(SECONDS_PER_SHEET_LIMIT * 1000)

    def answer_image(route: Route) -> None:
        image_name = route.request.url.rsplit("/", 1)[1]
        route.fulfill(body=images[image_name], content_type="image/jpeg")

    page.route(
        f"{server_address}{DATA_PATH}",
        lambda route: route.fulfill(body=json.dumps(atlas_data), content_type="application/json"),
    )
    page.route(f"{server_address}{IMAGES_PATH}/*", answer_image)
    page.goto(f"{server_address}/atlas.html?map={map_id}")
    page.wait_for_selector("body[data-ready]", state="attached")
    page.pdf(path=pdf_file, prefer_css_page_size=True, print_background=True)
    page.close()
