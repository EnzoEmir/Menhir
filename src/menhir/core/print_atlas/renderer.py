import os
import subprocess
import sys
from collections.abc import Callable
from pathlib import Path

from playwright.sync_api import Browser, Error, sync_playwright

from menhir.core.app_directories import AppDirectories
from menhir.core.print_atlas.pdf_document import build_document
from menhir.core.print_atlas.sheets import Sheet

DOTS_PER_INCH = 300
CSS_PIXELS_PER_INCH = 96
MILLIMETERS_PER_INCH = 25.4
# Indistinguishable from PNG on paper, at a quarter of the size, so the PDF fits on a phone.
JPEG_QUALITY = 90
SECONDS_PER_SHEET_LIMIT = 120

DOCUMENT_PATH = "/print-atlas/document"
IMAGES_PATH = "/print-atlas/sheets"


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
    map_id: int,
    map_name: str,
    sheets: list[Sheet],
    pdf_file: Path,
    report_progress: Callable[[int], None],
    stop_if_cancelled: Callable[[], None],
) -> None:
    """Draw every sheet with the map of the running app and save them as one PDF.

    report_progress receives how many sheets are drawn. stop_if_cancelled is called often,
    and cancels the work by raising an exception.
    """
    _use_browsers_in(directories)
    pdf_file.parent.mkdir(parents=True, exist_ok=True)
    partial_file = pdf_file.with_name(f"partial-{pdf_file.name}")
    try:
        with sync_playwright() as playwright:
            try:
                browser = playwright.chromium.launch()
            except Error as error:
                raise PrintBrowserError(str(error)) from error
            images = _draw_sheets(
                browser, server_address, map_id, sheets, report_progress, stop_if_cancelled
            )
            stop_if_cancelled()
            document = build_document(sheets, map_name, f"{server_address}{IMAGES_PATH}")
            _save_pdf(browser, server_address, document, images, partial_file)
            browser.close()
        partial_file.replace(pdf_file)
    finally:
        partial_file.unlink(missing_ok=True)


def _use_browsers_in(directories: AppDirectories) -> None:
    # Playwright reads this when it starts, and otherwise uses a folder in the user profile.
    os.environ["PLAYWRIGHT_BROWSERS_PATH"] = str(directories.print_browser)


def _draw_sheets(
    browser: Browser,
    server_address: str,
    map_id: int,
    sheets: list[Sheet],
    report_progress: Callable[[int], None],
    stop_if_cancelled: Callable[[], None],
) -> dict[int, bytes]:
    pixels_per_mm = CSS_PIXELS_PER_INCH / MILLIMETERS_PER_INCH
    largest_side_mm = max(max(s.layout.map_width_mm, s.layout.map_height_mm) for s in sheets)
    window_side = round(largest_side_mm * pixels_per_mm) + 10
    page = browser.new_page(
        viewport={"width": window_side, "height": window_side},
        device_scale_factor=DOTS_PER_INCH / CSS_PIXELS_PER_INCH,
    )
    page.set_default_timeout(SECONDS_PER_SHEET_LIMIT * 1000)
    page.goto(f"{server_address}/print.html?map={map_id}")
    images = {}
    for drawn_count, sheet in enumerate(sheets, start=1):
        stop_if_cancelled()
        page.evaluate(
            "sheet => window.menhirPrint.showSheet(sheet)",
            {
                "south": sheet.area.south,
                "west": sheet.area.west,
                "north": sheet.area.north,
                "east": sheet.area.east,
                "widthMm": sheet.layout.map_width_mm,
                "heightMm": sheet.layout.map_height_mm,
            },
        )
        images[sheet.number] = page.locator("#print-map").screenshot(
            type="jpeg", quality=JPEG_QUALITY
        )
        report_progress(drawn_count)
    page.close()
    return images


def _save_pdf(
    browser: Browser,
    server_address: str,
    document: str,
    images: dict[int, bytes],
    pdf_file: Path,
) -> None:
    page = browser.new_page()
    # The document and its images are answered here, without going through the app.
    page.route(
        f"{server_address}{DOCUMENT_PATH}",
        lambda route: route.fulfill(body=document, content_type="text/html; charset=utf-8"),
    )
    page.route(
        f"{server_address}{IMAGES_PATH}/*",
        lambda route: route.fulfill(
            body=images[int(route.request.url.rsplit("/", 1)[1])], content_type="image/jpeg"
        ),
    )
    page.goto(f"{server_address}{DOCUMENT_PATH}")
    page.evaluate("document.fonts.ready")
    page.pdf(path=pdf_file, prefer_css_page_size=True, print_background=True)
    page.close()
