import shutil
from datetime import date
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
from menhir.core.osm_clip import read_data_date

MAX_MAP_SIDE_KM = 300


class NewMap(BaseModel):
    name: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=80)]
    city_area: BoundingBox
    margin_km: Annotated[float, Field(ge=0, le=100)]


class BuildReport(BaseModel):
    status: MapStatus
    progress: BuildProgress | None
    failure: BuildFailure | None
    is_update: bool = False
    # Why the last update did not finish. The map stays ready, with its previous data.
    update_failure: BuildFailure | None = None


class MapData(BaseModel):
    # The day the OpenStreetMap data was taken, unknown for maps made by older versions.
    data_date: date | None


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

    def start_build(map_project: MapProject, *, is_update: bool = False) -> None:
        try:
            map_builder.start(map_project, is_update=is_update)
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
        return BuildReport(
            status=status,
            progress=progress,
            failure=failure,
            is_update=map_builder.is_updating(map_project_id),
            update_failure=map_builder.update_failure_of(map_project_id),
        )

    @router.post("/{map_project_id}/build", status_code=202)
    def retry_build(map_project_id: int) -> None:
        start_build(find_map(map_project_id))

    @router.delete("/{map_project_id}/build", status_code=204)
    def cancel_update(map_project_id: int) -> None:
        """Stop an update. The map goes back to its previous data."""
        if map_builder.is_updating(map_project_id):
            map_builder.cancel(map_project_id)

    @router.post("/{map_project_id}/update", status_code=202)
    def update_map(map_project_id: int) -> None:
        """Download the latest data of the map and draw it again, keeping its places."""
        map_project = find_map(map_project_id)
        if map_project.status is not MapStatus.READY:
            raise HTTPException(409, "map_not_ready")
        # The atlas is drawn from the map file, which the update replaces.
        atlas_builder.cancel(map_project_id)
        start_build(map_project, is_update=True)

    @router.get("/{map_project_id}/data")
    def read_map_data(map_project_id: int) -> MapData:
        find_map(map_project_id)
        clipped_extract = directories.clipped_extract(map_project_id)
        data_date = read_data_date(clipped_extract) if clipped_extract.exists() else None
        return MapData(data_date=data_date)

    # The map library reads small pieces of this file with HTTP range requests.
    @router.get("/{map_project_id}/map.pmtiles", response_class=FileResponse)
    def read_tiles(map_project_id: int) -> FileResponse:
        tiles_file = directories.tiles_file(map_project_id)
        if not tiles_file.exists():
            raise HTTPException(404, "map_not_found")
        return FileResponse(tiles_file, media_type="application/vnd.pmtiles")

    return router
