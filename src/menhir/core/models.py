import re
from dataclasses import dataclass
from datetime import datetime
from enum import StrEnum


class MapStatus(StrEnum):
    PENDING = "pending"
    PROCESSING = "processing"
    READY = "ready"
    FAILED = "failed"


class PointSource(StrEnum):
    MANUAL = "manual"
    OSM = "osm"


LANGUAGES = ("en", "pt-BR")
PRINT_STYLES = ("ink_saving", "black_and_white")


class PrintFormat(StrEnum):
    # A booklet: each page has a footer and arrows to the pages around it.
    ATLAS = "atlas"
    # Sheets to cut and glue into one large map.
    WALL_MAP = "wall_map"


@dataclass(frozen=True)
class AppSettings:
    language: str = "en"
    # Saved as the hidden ones, so that groups added later start visible.
    hidden_layer_groups: tuple[str, ...] = ("boundaries",)
    print_style: str = "ink_saving"
    print_format: PrintFormat = PrintFormat.WALL_MAP


@dataclass(frozen=True)
class BoundingBox:
    south: float
    west: float
    north: float
    east: float

    def __post_init__(self) -> None:
        if not -90 <= self.south < self.north <= 90:
            raise ValueError("south must be below north, both between -90 and 90")
        if not -180 <= self.west < self.east <= 180:
            raise ValueError("west must be left of east, both between -180 and 180")

    def contains(self, latitude: float, longitude: float) -> bool:
        return self.south <= latitude <= self.north and self.west <= longitude <= self.east


@dataclass(frozen=True)
class MapProject:
    id: int
    name: str
    bounding_box: BoundingBox
    status: MapStatus
    created_at: datetime


@dataclass(frozen=True)
class PointDetails:
    """The part of a point that the user can edit."""

    name: str
    icon: str
    color: str
    notes: str = ""

    def __post_init__(self) -> None:
        if not re.fullmatch(r"#[0-9a-fA-F]{6}", self.color):
            raise ValueError("color must be in the #rrggbb format")


class PrintLevel(StrEnum):
    # One per map: the whole area at a small scale, with main roads and towns.
    REGIONAL = "regional"
    # Areas chosen by the person, at street scale.
    DETAIL = "detail"


class PageOrientation(StrEnum):
    PORTRAIT = "portrait"
    LANDSCAPE = "landscape"


@dataclass(frozen=True)
class PrintArea:
    id: int
    map_project_id: int
    level: PrintLevel
    bounding_box: BoundingBox
    scale: int
    orientation: PageOrientation


@dataclass(frozen=True)
class AcceptedPlace:
    """A place found in the OSM data that the user chose to keep."""

    osm_id: str
    category: str
    details: PointDetails
    latitude: float
    longitude: float


@dataclass(frozen=True)
class Point:
    id: int
    map_project_id: int
    details: PointDetails
    latitude: float
    longitude: float
    source: PointSource
    osm_id: str | None
    category: str | None
    created_at: datetime
    updated_at: datetime
