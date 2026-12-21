import xml.etree.ElementTree as ElementTree
from datetime import UTC, datetime

import pytest

from menhir.core.export import (
    ExportFormat,
    export_file_name,
    organic_maps_color_of,
    places_to_gpx,
    places_to_kml,
)
from menhir.core.models import Point, PointDetails, PointSource

KML = {"kml": "http://www.opengis.net/kml/2.2"}
GPX = {"gpx": "http://www.topografix.com/GPX/1/1", "osmand": "https://osmand.net"}


def point(name: str, color: str = "#c0392b", notes: str = "") -> Point:
    now = datetime.now(UTC)
    details = PointDetails(name, "marker", color, notes)
    return Point(1, 1, details, -15.8, -47.9, PointSource.MANUAL, None, None, now, now)


def test_kml_has_the_name_notes_and_place_of_each_point() -> None:
    kml = ElementTree.fromstring(
        places_to_kml("Stonefield", [point("Mill", notes="Open\non Sundays")])
    )

    [placemark] = kml.findall("kml:Document/kml:Placemark", KML)
    assert placemark.findtext("kml:name", namespaces=KML) == "Mill"
    assert placemark.findtext("kml:description", namespaces=KML) == "Open\non Sundays"
    # KML puts the longitude first.
    assert (
        placemark.findtext("kml:Point/kml:coordinates", namespaces=KML) == "-47.9000000,-15.8000000"
    )


def test_kml_colors_use_the_style_names_that_organic_maps_knows() -> None:
    kml = ElementTree.fromstring(places_to_kml("Stonefield", [point("Market", "#c2185b")]))

    [style] = kml.findall("kml:Document/kml:Style", KML)
    assert style.get("id") == "placemark-pink"
    # The exact color for other apps, in the order of KML: opacity, blue, green, red.
    assert style.findtext("kml:IconStyle/kml:color", namespaces=KML) == "ff5b18c2"
    style_url = kml.findtext("kml:Document/kml:Placemark/kml:styleUrl", namespaces=KML)
    assert style_url == "#placemark-pink"


@pytest.mark.parametrize(
    ("color", "organic_maps_color"),
    [
        ("#c0392b", "red"),
        ("#c2185b", "pink"),
        ("#7b3fa0", "purple"),
        ("#4a5559", "gray"),
        # Not one of the app colors: the nearest one.
        ("#ffd000", "yellow"),
    ],
)
def test_each_color_has_an_organic_maps_color(color: str, organic_maps_color: str) -> None:
    assert organic_maps_color_of(color) == organic_maps_color


def test_gpx_has_the_name_notes_place_and_color_of_each_point() -> None:
    gpx = ElementTree.fromstring(places_to_gpx("Stonefield", [point("Mill", notes="Open")]))

    [waypoint] = gpx.findall("gpx:wpt", GPX)
    assert (waypoint.get("lat"), waypoint.get("lon")) == ("-15.8000000", "-47.9000000")
    assert waypoint.findtext("gpx:name", namespaces=GPX) == "Mill"
    assert waypoint.findtext("gpx:desc", namespaces=GPX) == "Open"
    assert waypoint.findtext("gpx:type", namespaces=GPX) == "Stonefield"
    assert waypoint.findtext("gpx:extensions/osmand:color", namespaces=GPX) == "#c0392b"


def test_names_with_xml_symbols_and_control_characters_stay_readable() -> None:
    kml = ElementTree.fromstring(places_to_kml("Stonefield", [point("Tom & <Jerry>\x01")]))

    assert kml.findtext("kml:Document/kml:Placemark/kml:name", namespaces=KML) == "Tom & <Jerry>"


def test_file_names_leave_out_characters_that_files_cannot_have() -> None:
    assert export_file_name("São Paulo", ExportFormat.KML) == "São Paulo.kml"
    assert export_file_name('North/South: "Old"?', ExportFormat.GPX) == "NorthSouth Old.gpx"
    assert export_file_name("???", ExportFormat.GPX) == "places.gpx"
