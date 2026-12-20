import mimetypes
from collections.abc import Awaitable, Callable
from pathlib import Path

from fastapi import FastAPI, Request, Response
from fastapi.staticfiles import StaticFiles
from starlette.middleware.trustedhost import TrustedHostMiddleware

from menhir.api.maps import create_maps_router
from menhir.api.open_pages import OpenPages, create_open_pages_router
from menhir.core import database
from menhir.core.app_directories import AppDirectories

WEB_DIRECTORY = Path(__file__).parent.parent / "web"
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


def create_app(directories: AppDirectories, open_pages: OpenPages | None = None) -> FastAPI:
    _register_script_types()
    _prepare_database(directories)
    app = FastAPI(
        title="Menhir",
        # The built-in documentation pages load scripts from a CDN.
        docs_url=None,
        redoc_url=None,
        openapi_url=None,
        # Requests contain home coordinates, so they must never reach a monitoring service.
        telemetry={"tracing": False, "metrics": False, "logs": False, "auto_configure": False},
    )
    # Stops other websites from reaching the app through a domain that points to 127.0.0.1.
    app.add_middleware(TrustedHostMiddleware, allowed_hosts=[LOCAL_HOST])
    app.middleware("http")(_add_security_headers)
    app.include_router(create_maps_router(directories))
    app.include_router(create_open_pages_router(open_pages))
    app.mount("/", StaticFiles(directory=WEB_DIRECTORY, html=True))
    return app


def _register_script_types() -> None:
    # Windows reads file types from the registry, where other programs often break them.
    mimetypes.add_type("text/javascript", ".js")
    mimetypes.add_type("text/javascript", ".mjs")
    mimetypes.add_type("text/css", ".css")


def _prepare_database(directories: AppDirectories) -> None:
    # Creates or upgrades the database now, so that simultaneous requests do not race to do it.
    with database.open_database(directories.database_file):
        pass


async def _add_security_headers(
    request: Request, call_next: Callable[[Request], Awaitable[Response]]
) -> Response:
    response = await call_next(request)
    response.headers.update(SECURITY_HEADERS)
    return response
