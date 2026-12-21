import shutil
from typing import Annotated

from fastapi import APIRouter, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field, StringConstraints

from menhir.api.atlas_builder import AtlasBuilder
from menhir.api.map_builder import BuilderBusyError, BuildFailure, MapBuilder
from menhir.core import database
from menhir.core.app_directories import AppDirectories
from menhir.core.geography import expand_by_margin, size_in_km
from menhir.core.map_build import BuildProgress
from menhir.core.models import BoundingBox, MapProject, MapStatus

MAX_MAP_SIDE_KM = 300


class NewMap(BaseModel):
    name: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=80)]
    city_area: BoundingBox
    margin_km: Annotated[float, Field(ge=0, le=100)]


class BuildReport(BaseModel):
    status: MapStatus
    progress: BuildProgress | None
    failure: BuildFailure | None


def create_maps_router(
    directories: AppDirectories, map_builder: MapBuilder, atlas_builder: AtlasBuilder
) -> APIRouter:
    router = APIRouter(prefix="/api/maps")

    def find_map(map_project_id: int) -> MapProject:
        with database.open_database(directories.database_file) as connection:
            map_project = database.get_map_project(connection, map_project_id)
        if map_project is None:
            raise HTTPException(404, "map_not_found")
        return map_project

    def start_build(map_project: MapProject) -> None:
        try:
            map_builder.start(map_project)
        except BuilderBusyError as error:
            raise HTTPException(409, "another_map_is_being_built") from error

    @router.get("")
    def list_maps() -> list[MapProject]:
        with database.open_database(directories.database_file) as connection:
            return database.list_map_projects(connection)

    @router.post("", status_code=201)
    def create_map(new_map: NewMap) -> MapProject:
        area = expand_by_margin(new_map.city_area, new_map.margin_km)
        if max(size_in_km(area)) > MAX_MAP_SIDE_KM:
            raise HTTPException(422, "area_too_large")
        if map_builder.is_busy():
            raise HTTPException(409, "another_map_is_being_built")
        with database.open_database(directories.database_file) as connection:
            map_project = database.create_map_project(connection, new_map.name, area)
        start_build(map_project)
        return find_map(map_project.id)

    @router.delete("/{map_project_id}", status_code=204)
    def delete_map(map_project_id: int) -> None:
        find_map(map_project_id)
        map_builder.cancel(map_project_id)
        atlas_builder.cancel(map_project_id)
        map_directory = directories.map_directory(map_project_id)
        if map_directory.exists():
            shutil.rmtree(map_directory)
        with database.open_database(directories.database_file) as connection:
            database.delete_map_project(connection, map_project_id)

    @router.get("/{map_project_id}/build")
    def read_build(map_project_id: int) -> BuildReport:
        # Read before the status, so that a build that ends in between is not seen as stuck.
        progress = map_builder.progress_of(map_project_id)
        status = find_map(map_project_id).status
        failure = map_builder.failure_of(map_project_id) if status is MapStatus.FAILED else None
        return BuildReport(status=status, progress=progress, failure=failure)

    @router.post("/{map_project_id}/build", status_code=202)
    def retry_build(map_project_id: int) -> None:
        start_build(find_map(map_project_id))

    # The map library reads small pieces of this file with HTTP range requests.
    @router.get("/{map_project_id}/map.pmtiles", response_class=FileResponse)
    def read_tiles(map_project_id: int) -> FileResponse:
        tiles_file = directories.tiles_file(map_project_id)
        if not tiles_file.exists():
            raise HTTPException(404, "map_not_found")
        return FileResponse(tiles_file, media_type="application/vnd.pmtiles")

    return router
