from typing import Annotated

from fastapi import APIRouter
from pydantic import BaseModel, Field, StringConstraints

from menhir.core import database
from menhir.core.app_directories import AppDirectories
from menhir.core.models import LANGUAGES, PRINT_STYLES, AppSettings, PrintFormat

LayerGroup = Annotated[str, StringConstraints(pattern=r"^[a-z_]{1,30}$")]


class EditedSettings(BaseModel):
    language: Annotated[str, StringConstraints(pattern=f"^({'|'.join(LANGUAGES)})$")]
    hidden_layer_groups: Annotated[list[LayerGroup], Field(max_length=50)]
    print_style: Annotated[str, StringConstraints(pattern=f"^({'|'.join(PRINT_STYLES)})$")]
    print_format: PrintFormat = PrintFormat.WALL_MAP


def create_settings_router(directories: AppDirectories) -> APIRouter:
    router = APIRouter(prefix="/api/settings")

    @router.get("")
    def read_settings() -> AppSettings:
        with database.open_database(directories.database_file) as connection:
            return database.read_settings(connection)

    @router.put("")
    def save_settings(edited_settings: EditedSettings) -> AppSettings:
        settings = AppSettings(
            language=edited_settings.language,
            hidden_layer_groups=tuple(sorted(set(edited_settings.hidden_layer_groups))),
            print_style=edited_settings.print_style,
            print_format=edited_settings.print_format,
        )
        with database.open_database(directories.database_file) as connection:
            database.save_settings(connection, settings)
        return settings

    return router
