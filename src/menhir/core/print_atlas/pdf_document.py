from html import escape

from menhir.core.print_atlas.sheets import Sheet

ATTRIBUTION = "© OpenMapTiles © OpenStreetMap contributors"

DOCUMENT_STYLE = """
@font-face {
  font-family: "Overpass";
  src: url("/static/vendor/overpass/Overpass.ttf");
  font-weight: 100 900;
}
@page portrait { size: A4 portrait; margin: 0; }
@page landscape { size: A4 landscape; margin: 0; }
* { box-sizing: border-box; }
body { margin: 0; color: #000000; font-family: "Overpass", sans-serif; }
.sheet { position: relative; overflow: hidden; break-after: page; }
.sheet.portrait { page: portrait; width: 210mm; height: 297mm; }
.sheet.landscape { page: landscape; width: 297mm; height: 210mm; }
.map { position: absolute; display: block; border: 0.3mm solid #000000; }
footer {
  position: absolute;
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 5mm;
  font-size: 8pt;
}
.page-number { font-size: 20pt; font-weight: 800; }
"""


def build_document(sheets: list[Sheet], map_name: str, image_address: str) -> str:
    """Return the HTML of the whole atlas. Each sheet shows the image at image_address/number."""
    sheet_html = "".join(_sheet_html(sheet, map_name, image_address) for sheet in sheets)
    return (
        "<!doctype html><html><head><meta charset='utf-8'>"
        f"<style>{DOCUMENT_STYLE}</style></head><body>{sheet_html}</body></html>"
    )


def _sheet_html(sheet: Sheet, map_name: str, image_address: str) -> str:
    layout = sheet.layout
    map_position = (
        f"left: {layout.margin_mm}mm; top: {layout.margin_mm}mm; "
        f"width: {layout.map_width_mm}mm; height: {layout.map_height_mm}mm;"
    )
    footer_position = (
        f"left: {layout.margin_mm}mm; right: {layout.margin_mm}mm; "
        f"bottom: {layout.margin_mm}mm; height: {layout.footer_mm}mm;"
    )
    return (
        f"<section class='sheet {sheet.orientation}'>"
        f"<img class='map' style='{map_position}' src='{image_address}/{sheet.number}' alt=''>"
        f"<footer style='{footer_position}'>"
        f"<span>{escape(map_name)}<br>{ATTRIBUTION}</span>"
        f"<span class='page-number'>{sheet.number}</span>"
        "</footer></section>"
    )
