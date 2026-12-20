import asyncio
from collections.abc import AsyncIterator, Callable

from fastapi import APIRouter, Response
from fastapi.responses import StreamingResponse

# Long enough for a page reload or a short network hiccup.
SECONDS_WITHOUT_PAGES = 15.0
SECONDS_BETWEEN_SIGNALS = 5.0


class OpenPages:
    """Stops the app soon after its last browser tab is closed.

    A closed tab cannot warn the app, so every page keeps a connection open here instead.
    """

    def __init__(self, stop_app: Callable[[], None]) -> None:
        self._stop_app = stop_app
        self._open_page_count = 0
        self._scheduled_stop: asyncio.TimerHandle | None = None

    async def follow_page(self) -> AsyncIterator[str]:
        self._open_page_count += 1
        if self._scheduled_stop:
            self._scheduled_stop.cancel()
        try:
            while True:
                yield "data: connected\n\n"
                await asyncio.sleep(SECONDS_BETWEEN_SIGNALS)
        finally:
            self._open_page_count -= 1
            if self._open_page_count == 0:
                self._scheduled_stop = asyncio.get_running_loop().call_later(
                    SECONDS_WITHOUT_PAGES, self._stop_app
                )


def create_open_pages_router(open_pages: OpenPages | None) -> APIRouter:
    router = APIRouter()

    @router.get("/api/open-page")
    async def follow_page() -> Response:
        if open_pages is None:
            # Tells the page not to connect again: the desktop window needs no tracking.
            return Response(status_code=204)
        return StreamingResponse(open_pages.follow_page(), media_type="text/event-stream")

    return router
