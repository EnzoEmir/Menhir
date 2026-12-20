from fastapi import APIRouter, HTTPException
from fastapi.responses import FileResponse

from menhir.core import database
from menhir.core.app_directories import AppDirectories
from menhir.core.models import MapProject


def create_maps_router(directories: AppDirectories) -> APIRouter:
    router = APIRouter(prefix="/api/maps")

    @router.get("")
    def list_maps() -> list[MapProject]:
        with database.open_database(directories.database_file) as connection:
            return database.list_map_projects(connection)

    # The map library reads small pieces of this file with HTTP range requests.
    @router.get("/{map_project_id}/map.pmtiles", response_class=FileResponse)
    def read_tiles(map_project_id: int) -> FileResponse:
        tiles_file = directories.tiles_file(map_project_id)
        if not tiles_file.exists():
            raise HTTPException(status_code=404)
        return FileResponse(tiles_file, media_type="application/vnd.pmtiles")

    return router
