"""Places saved as files that phone map apps can open: KML for Organic Maps, GPX for OsmAnd."""

import re
import xml.etree.ElementTree as ElementTree
from enum import StrEnum

from menhir.core.models import Point

KML_NAMESPACE = "http://www.opengis.net/kml/2.2"
GPX_NAMESPACE = "http://www.topografix.com/GPX/1/1"
OSMAND_NAMESPACE = "https://osmand.net"

# Organic Maps only keeps the color of a place when its style has one of these names.
# Values from ColorFromPredefinedColor in the Organic Maps source (libs/kml/types.hpp).
ORGANIC_MAPS_COLORS = {
    "red": (229, 27, 35),
    "pink": (255, 65, 130),
    "purple": (155, 36, 178),
    "deeppurple": (102, 57, 191),
    "blue": (0, 102, 204),
    "lightblue": (36, 156, 242),
    "cyan": (20, 190, 205),
    "teal": (0, 165, 140),
    "green": (60, 140, 60),
    "lime": (147, 191, 57),
    "yellow": (255, 200, 0),
    "orange": (255, 150, 0),
    "deeporange": (240, 100, 50),
    "brown": (128, 70, 51),
    "gray": (115, 115, 115),
    "bluegray": (89, 115, 128),
}
# The colors the app offers. Matched by hand, because the nearest color is not always the same
# hue: the pink of the app is closer to the red of Organic Maps than to its pink.
APP_COLORS_IN_ORGANIC_MAPS = {
    "#c0392b": "red",
    "#c2570c": "deeporange",
    "#2e7d32": "green",
    "#00796b": "teal",
    "#1565c0": "blue",
    "#7b3fa0": "purple",
    "#c2185b": "pink",
    "#4a5559": "gray",
}
# Characters that Windows or Linux do not allow in file names.
NOT_IN_FILE_NAMES = re.compile(r'[<>:"/\\|?*\x00-\x1f]')
# Control characters other than tab and line breaks make the whole file unreadable as XML.
NOT_IN_XML = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f]")
COORDINATE_DIGITS = 7


class ExportFormat(StrEnum):
    KML = "kml"
    GPX = "gpx"


def export_places(map_name: str, points: list[Point], export_format: ExportFormat) -> str:
    if export_format is ExportFormat.KML:
        return places_to_kml(map_name, points)
    return places_to_gpx(map_name, points)


def places_to_kml(map_name: str, points: list[Point]) -> str:
    kml = ElementTree.Element("kml", xmlns=KML_NAMESPACE)
    document = ElementTree.SubElement(kml, "Document")
    _add_text(document, "name", map_name)
    style_names = {
        point.details.color: organic_maps_color_of(point.details.color) for point in points
    }
    for color, style_name in sorted(style_names.items(), key=lambda item: item[1]):
        style = ElementTree.SubElement(document, "Style", id=_style_id(style_name))
        icon_style = ElementTree.SubElement(style, "IconStyle")
        _add_text(icon_style, "color", _kml_color(color))
    for point in points:
        placemark = ElementTree.SubElement(document, "Placemark")
        _add_text(placemark, "name", point.details.name)
        if point.details.notes:
            _add_text(placemark, "description", point.details.notes)
        _add_text(placemark, "styleUrl", f"#{_style_id(style_names[point.details.color])}")
        location = ElementTree.SubElement(placemark, "Point")
        longitude, latitude = _coordinate(point.longitude), _coordinate(point.latitude)
        _add_text(location, "coordinates", f"{longitude},{latitude}")
    return _xml_text(kml)


def places_to_gpx(map_name: str, points: list[Point]) -> str:
    gpx = ElementTree.Element(
        "gpx",
        {
            "version": "1.1",
            "creator": "Menhir",
            "xmlns": GPX_NAMESPACE,
            "xmlns:osmand": OSMAND_NAMESPACE,
        },
    )
    metadata = ElementTree.SubElement(gpx, "metadata")
    _add_text(metadata, "name", map_name)
    for point in points:
        waypoint = ElementTree.SubElement(
            gpx, "wpt", lat=_coordinate(point.latitude), lon=_coordinate(point.longitude)
        )
        _add_text(waypoint, "name", point.details.name)
        if point.details.notes:
            _add_text(waypoint, "desc", point.details.notes)
        # OsmAnd groups its favorites by type, so all places of a map stay together.
        _add_text(waypoint, "type", map_name)
        extensions = ElementTree.SubElement(waypoint, "extensions")
        _add_text(extensions, "osmand:color", point.details.color)
        _add_text(extensions, "osmand:background", "circle")
    return _xml_text(gpx)


def organic_maps_color_of(color: str) -> str:
    """The name of the Organic Maps color for a #rrggbb color: the same one for the app's colors."""
    if color.lower() in APP_COLORS_IN_ORGANIC_MAPS:
        return APP_COLORS_IN_ORGANIC_MAPS[color.lower()]
    red, green, blue = _rgb_of(color)
    return min(
        ORGANIC_MAPS_COLORS,
        key=lambda name: sum(
            (own - theirs) ** 2
            for own, theirs in zip((red, green, blue), ORGANIC_MAPS_COLORS[name], strict=True)
        ),
    )


def export_file_name(map_name: str, export_format: ExportFormat) -> str:
    name = NOT_IN_FILE_NAMES.sub("", map_name).strip().rstrip(".")
    return f"{name or 'places'}.{export_format}"


def _style_id(color_name: str) -> str:
    return f"placemark-{color_name}"


def _kml_color(color: str) -> str:
    # KML writes colors backwards, with the opacity first: aabbggrr.
    red, green, blue = _rgb_of(color)
    return f"ff{blue:02x}{green:02x}{red:02x}"


def _rgb_of(color: str) -> tuple[int, int, int]:
    return int(color[1:3], 16), int(color[3:5], 16), int(color[5:7], 16)


def _coordinate(degrees: float) -> str:
    return f"{degrees:.{COORDINATE_DIGITS}f}"


def _add_text(parent: ElementTree.Element, tag: str, text: str) -> None:
    ElementTree.SubElement(parent, tag).text = NOT_IN_XML.sub("", text)


def _xml_text(root: ElementTree.Element) -> str:
    ElementTree.indent(root)
    return '<?xml version="1.0" encoding="UTF-8"?>\n' + ElementTree.tostring(root, "unicode") + "\n"
