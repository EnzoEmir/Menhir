from collections.abc import Awaitable, Callable
from pathlib import Path

from fastapi import FastAPI, Request, Response
from fastapi.staticfiles import StaticFiles
from starlette.middleware.trustedhost import TrustedHostMiddleware

WEB_DIRECTORY = Path(__file__).parent.parent / "web"
LOCAL_HOST = "127.0.0.1"

SECURITY_HEADERS = {
    # Blocks every remote script, font, image and request, so the interface stays offline.
    "Content-Security-Policy": "default-src 'self'; frame-ancestors 'none'",
    "X-Content-Type-Options": "nosniff",
    "Referrer-Policy": "no-referrer",
    # Without this, the window could keep showing old files after an app update.
    "Cache-Control": "no-cache",
}


def create_app() -> FastAPI:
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
    app.mount("/", StaticFiles(directory=WEB_DIRECTORY, html=True))
    return app


async def _add_security_headers(
    request: Request, call_next: Callable[[Request], Awaitable[Response]]
) -> Response:
    response = await call_next(request)
    response.headers.update(SECURITY_HEADERS)
    return response
