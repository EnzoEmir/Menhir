import mimetypes
from collections.abc import AsyncIterator, Awaitable, Callable
from contextlib import asynccontextmanager
from pathlib import Path

import httpx2
from fastapi import FastAPI, Request, Response
from fastapi.concurrency import run_in_threadpool
from fastapi.staticfiles import StaticFiles
from starlette.middleware.trustedhost import TrustedHostMiddleware

from menhir.api.atlas import create_atlas_router
from menhir.api.atlas_builder import AtlasBuilder
from menhir.api.cities import create_cities_router
from menhir.api.map_builder import MapBuilder
from menhir.api.maps import create_maps_router
from menhir.api.open_pages import OpenPages, create_open_pages_router
from menhir.api.points import create_points_router
from menhir.api.removal import create_removal_router
from menhir.api.settings import create_settings_router
from menhir.core import database
from menhir.core.app_directories import AppDirectories
from menhir.core.geocoding import CityGeocoder
from menhir.core.http_client import create_http_client
from menhir.core.models import MapStatus
from menhir.core.overpass import OverpassSearcher

PACKAGE_DIRECTORY = Path(__file__).parent.parent
WEB_DIRECTORY = PACKAGE_DIRECTORY / "web"
TRANSLATIONS_DIRECTORY = PACKAGE_DIRECTORY / "i18n"
LOCAL_HOST = "127.0.0.1"

SECURITY_HEADERS = {
    # Blocks every remote script, font, image and request, so the interface stays offline.
    "Content-Security-Policy": (
        "default-src 'self'; img-src 'self' data: blob:; frame-ancestors 'none'"
    ),
    "X-Content-Type-Options": "nosniff",
    "Referrer-Policy": "no-referrer",
    # Without this, the window could keep showing old files after an app update.
    "Cache-Control": "no-cache",
}


def create_app(
    directories: AppDirectories,
    open_pages: OpenPages | None = None,
    http_client: httpx2.Client | None = None,
    remove_everything: Callable[[], None] | None = None,
) -> FastAPI:
    """remove_everything closes the app so that its files can be deleted.

    Without it, as in the tests, the app cannot remove itself.
    """
    _register_script_types()
    _prepare_database(directories)
    http_client = http_client or create_http_client()
    map_builder = MapBuilder(directories, http_client)
    atlas_builder = AtlasBuilder(directories)

    @asynccontextmanager
    async def close_when_app_stops(_: FastAPI) -> AsyncIterator[None]:
        yield
        await run_in_threadpool(map_builder.close)
        await run_in_threadpool(atlas_builder.close)
        http_client.close()

    app = FastAPI(
        title="Menhir",
        lifespan=close_when_app_stops,
        # The built-in documentation pages load scripts from a CDN.
        docs_url=None,
        redoc_url=None,
        openapi_url=None,
        # Requests contain home coordinates, so they must never reach a monitoring service.
        telemetry={"tracing": False, "metrics": False, "logs": False, "auto_configure": False},
    )
    # Stops other websites from reaching the app through a domain that points to 127.0.0.1.
    app.add_middleware(TrustedHostMiddleware, allowed_hosts=[LOCAL_HOST])
    app.middleware("http")(_refuse_requests_from_other_sites)
    app.middleware("http")(_add_security_headers)
    app.include_router(create_cities_router(CityGeocoder(http_client)))
    app.include_router(create_maps_router(directories, map_builder, atlas_builder))
    app.include_router(create_points_router(directories, OverpassSearcher(http_client)))
    app.include_router(create_settings_router(directories))
    app.include_router(create_atlas_router(directories, atlas_builder))
    app.include_router(create_open_pages_router(open_pages))
    app.include_router(create_removal_router(remove_everything))
    app.mount("/i18n", StaticFiles(directory=TRANSLATIONS_DIRECTORY))
    app.mount("/", StaticFiles(directory=WEB_DIRECTORY, html=True))
    return app


def _register_script_types() -> None:
    # Windows reads file types from the registry, where other programs often break them.
    mimetypes.add_type("text/javascript", ".js")
    mimetypes.add_type("text/javascript", ".mjs")
    mimetypes.add_type("text/css", ".css")


def _prepare_database(directories: AppDirectories) -> None:
    # Creates or upgrades the database now, so that simultaneous requests do not race to do it.
    with database.open_database(directories.database_file) as connection:
        for map_project in database.list_map_projects(connection):
            if map_project.status in (MapStatus.PENDING, MapStatus.PROCESSING):
                # Stopped while being built: an update left the previous map in place.
                has_map = directories.tiles_file(map_project.id).exists()
                status = MapStatus.READY if has_map else MapStatus.FAILED
                database.update_map_project_status(connection, map_project.id, status)


async def _refuse_requests_from_other_sites(
    request: Request, call_next: Callable[[Request], Awaitable[Response]]
) -> Response:
    # Browsers add this header, which tells whether another website sent the request.
    if request.headers.get("Sec-Fetch-Site", "none") not in ("same-origin", "none"):
        return Response(status_code=403)
    return await call_next(request)


async def _add_security_headers(
    request: Request, call_next: Callable[[Request], Awaitable[Response]]
) -> Response:
    response = await call_next(request)
    response.headers.update(SECURITY_HEADERS)
    return response
