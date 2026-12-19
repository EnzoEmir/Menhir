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


@dataclass(frozen=True)
class MapProject:
    id: int
    name: str
    bounding_box: BoundingBox
    status: MapStatus
    created_at: datetime


@dataclass(frozen=True)
class Point:
    id: int
    map_project_id: int
    name: str
    latitude: float
    longitude: float
    icon: str
    color: str
    notes: str
    source: PointSource
    osm_id: str | None
    category: str | None
    created_at: datetime
    updated_at: datetime
