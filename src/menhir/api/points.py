from typing import Annotated

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field, StringConstraints

from menhir.core import database
from menhir.core.app_directories import AppDirectories
from menhir.core.models import MapProject, Point, PointDetails


class EditedDetails(BaseModel):
    name: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=80)]
    icon: Annotated[str, StringConstraints(pattern=r"^[a-z-]{1,40}$")]
    color: Annotated[str, StringConstraints(pattern=r"^#[0-9a-f]{6}$")]
    notes: Annotated[str, StringConstraints(strip_whitespace=True, max_length=2000)] = ""

    def to_details(self) -> PointDetails:
        return PointDetails(**self.model_dump())


class EditedPoint(BaseModel):
    details: EditedDetails
    latitude: Annotated[float, Field(ge=-90, le=90)]
    longitude: Annotated[float, Field(ge=-180, le=180)]


def create_points_router(directories: AppDirectories) -> APIRouter:
    router = APIRouter(prefix="/api")

    @router.get("/maps/{map_project_id}/points")
    def list_points(map_project_id: int) -> list[Point]:
        with database.open_database(directories.database_file) as connection:
            _require_map(database.get_map_project(connection, map_project_id))
            return database.list_points(connection, map_project_id)

    @router.post("/maps/{map_project_id}/points", status_code=201)
    def create_point(map_project_id: int, new_point: EditedPoint) -> Point:
        with database.open_database(directories.database_file) as connection:
            map_project = _require_map(database.get_map_project(connection, map_project_id))
            _require_inside_map(new_point, map_project)
            return database.create_manual_point(
                connection,
                map_project_id,
                new_point.details.to_details(),
                new_point.latitude,
                new_point.longitude,
            )

    @router.put("/points/{point_id}")
    def update_point(point_id: int, edited_point: EditedPoint) -> Point:
        with database.open_database(directories.database_file) as connection:
            current_point = _require_point(database.get_point(connection, point_id))
            map_project = database.get_map_project(connection, current_point.map_project_id)
            _require_inside_map(edited_point, _require_map(map_project))
            database.update_point_details(connection, point_id, edited_point.details.to_details())
            moved_point = database.move_point(
                connection, point_id, edited_point.latitude, edited_point.longitude
            )
            return _require_point(moved_point)

    @router.delete("/points/{point_id}", status_code=204)
    def delete_point(point_id: int) -> None:
        with database.open_database(directories.database_file) as connection:
            database.delete_point(connection, point_id)

    return router


def _require_map(map_project: MapProject | None) -> MapProject:
    if map_project is None:
        raise HTTPException(404, "map_not_found")
    return map_project


def _require_point(point: Point | None) -> Point:
    if point is None:
        raise HTTPException(404, "place_not_found")
    return point


def _require_inside_map(point: EditedPoint, map_project: MapProject) -> None:
    if not map_project.bounding_box.contains(point.latitude, point.longitude):
        raise HTTPException(422, "place_outside_map")
