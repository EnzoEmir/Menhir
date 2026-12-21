from collections.abc import Callable

from fastapi import APIRouter, HTTPException


def create_removal_router(remove_everything: Callable[[], None] | None) -> APIRouter:
    router = APIRouter(prefix="/api")

    @router.post("/remove-everything", status_code=202)
    def remove_everything_and_close() -> None:
        """Close the app, which then deletes its files. They are in use until it stops."""
        if remove_everything is None:
            raise HTTPException(404, "removal_unavailable")
        remove_everything()

    return router
