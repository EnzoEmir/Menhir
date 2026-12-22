import sqlite3
from typing import Annotated

from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel, Field

from menhir.api.atlas_builder import (
    AtlasBuilder,
    AtlasBusyError,
    AtlasFailure,
    AtlasStage,
    open_with_default_app,
)
from menhir.core import database
from menhir.core.app_directories import AppDirectories
from menhir.core.models import (
    BoundingBox,
    MapProject,
    PageOrientation,
    PrintArea,
    PrintFormat,
    PrintLevel,
)
from menhir.core.print_atlas.atlas_plan import (
    DEFAULT_DETAIL_SCALE,
    DETAIL_SCALES,
    REGIONAL_SCALES,
    plan_atlas,
    suggest_regional_scale,
)

MAX_DETAIL_AREAS = 50


class PlannedPage(BaseModel):
    number: int
    area: BoundingBox


class PlannedPrintArea(BaseModel):
    print_area: PrintArea
    pages: list[PlannedPage]
    has_too_many_pages: bool


class AtlasPreview(BaseModel):
    areas: list[PlannedPrintArea]
    regional_scales: tuple[int, ...] = REGIONAL_SCALES
    detail_scales: tuple[int, ...] = DETAIL_SCALES


class AtlasProgress(BaseModel):
    # The format of the PDF being made, which may not be the one asked about.
    print_format: PrintFormat | None = None
    stage: AtlasStage | None
    drawn_sheets: int = 0
    total_sheets: int = 0
    failure: AtlasFailure | None = None
    has_pdf: bool


class NewDetailArea(BaseModel):
    bounding_box: BoundingBox
    scale: int = DEFAULT_DETAIL_SCALE
    orientation: PageOrientation = PageOrientation.PORTRAIT


class EditedPrintArea(BaseModel):
    bounding_box: BoundingBox
    scale: Annotated[int, Field(gt=0)]
    orientation: PageOrientation


def create_atlas_router(directories: AppDirectories, atlas_builder: AtlasBuilder) -> APIRouter:
    router = APIRouter(prefix="/api")

    @router.get("/maps/{map_project_id}/atlas")
    def preview_atlas(
        map_project_id: int, print_format: PrintFormat = PrintFormat.ATLAS
    ) -> AtlasPreview:
        with database.open_database(directories.database_file) as connection:
            map_project = _require_map(database.get_map_project(connection, map_project_id))
            print_areas = database.list_print_areas(connection, map_project_id)
            if not any(area.level is PrintLevel.REGIONAL for area in print_areas):
                # Every map starts with an overview of its whole area.
                print_areas.insert(0, _create_regional_area(connection, map_project))
        planned_areas = [
            PlannedPrintArea(
                print_area=planned.print_area,
                pages=[
                    PlannedPage(number=page.number, area=page.area)
                    for page in (planned.grid.pages if planned.grid else [])
                ],
                has_too_many_pages=planned.grid is None,
            )
            for planned in plan_atlas(print_areas, print_format)
        ]
        return AtlasPreview(areas=planned_areas)

    @router.post("/maps/{map_project_id}/atlas/pdf", status_code=202)
    def make_pdf(
        map_project_id: int, request: Request, print_format: PrintFormat = PrintFormat.ATLAS
    ) -> None:
        with database.open_database(directories.database_file) as connection:
            _require_map(database.get_map_project(connection, map_project_id))
        # The sheets are drawn by this same app, at the address the page came from.
        server_address = str(request.base_url).rstrip("/")
        try:
            atlas_builder.start(map_project_id, server_address, print_format)
        except AtlasBusyError as error:
            raise HTTPException(409, "another_atlas_is_being_made") from error

    @router.get("/maps/{map_project_id}/atlas/pdf/progress")
    def read_pdf_progress(
        map_project_id: int, print_format: PrintFormat = PrintFormat.ATLAS
    ) -> AtlasProgress:
        job = atlas_builder.job_of(map_project_id)
        has_pdf = directories.atlas_file(map_project_id, print_format).exists()
        if job is None:
            return AtlasProgress(stage=None, has_pdf=has_pdf)
        return AtlasProgress(
            print_format=job.print_format,
            stage=job.stage,
            drawn_sheets=job.drawn_sheets,
            total_sheets=job.total_sheets,
            failure=job.failure,
            has_pdf=has_pdf,
        )

    @router.delete("/maps/{map_project_id}/atlas/pdf/progress", status_code=204)
    def cancel_pdf(map_project_id: int) -> None:
        atlas_builder.cancel(map_project_id)

    @router.post("/maps/{map_project_id}/atlas/pdf/open", status_code=204)
    def open_pdf(map_project_id: int, print_format: PrintFormat = PrintFormat.ATLAS) -> None:
        atlas_file = directories.atlas_file(map_project_id, print_format)
        if not atlas_file.exists():
            raise HTTPException(404, "atlas_not_found")
        open_with_default_app(atlas_file)

    @router.post("/maps/{map_project_id}/print-areas", status_code=201)
    def create_detail_area(map_project_id: int, new_area: NewDetailArea) -> PrintArea:
        _require_scale(new_area.scale, DETAIL_SCALES)
        with database.open_database(directories.database_file) as connection:
            map_project = _require_map(database.get_map_project(connection, map_project_id))
            areas = database.list_print_areas(connection, map_project_id)
            if len(areas) > MAX_DETAIL_AREAS:
                raise HTTPException(422, "too_many_print_areas")
            return database.create_print_area(
                connection,
                map_project_id,
                PrintLevel.DETAIL,
                _inside_map(new_area.bounding_box, map_project),
                new_area.scale,
                new_area.orientation,
            )

    @router.put("/print-areas/{print_area_id}")
    def update_print_area(print_area_id: int, edited_area: EditedPrintArea) -> PrintArea:
        with database.open_database(directories.database_file) as connection:
            print_area = _require_print_area(database.get_print_area(connection, print_area_id))
            map_project = database.get_map_project(connection, print_area.map_project_id)
            is_regional = print_area.level is PrintLevel.REGIONAL
            _require_scale(edited_area.scale, REGIONAL_SCALES if is_regional else DETAIL_SCALES)
            updated_area = database.update_print_area(
                connection,
                print_area_id,
                _inside_map(edited_area.bounding_box, _require_map(map_project)),
                edited_area.scale,
                edited_area.orientation,
            )
            return _require_print_area(updated_area)

    @router.delete("/print-areas/{print_area_id}", status_code=204)
    def delete_print_area(print_area_id: int) -> None:
        with database.open_database(directories.database_file) as connection:
            print_area = _require_print_area(database.get_print_area(connection, print_area_id))
            if print_area.level is PrintLevel.REGIONAL:
                raise HTTPException(422, "overview_cannot_be_deleted")
            database.delete_print_area(connection, print_area_id)

    return router


def _create_regional_area(connection: sqlite3.Connection, map_project: MapProject) -> PrintArea:
    orientation = PageOrientation.PORTRAIT
    area = map_project.bounding_box
    scale = suggest_regional_scale(area, orientation)
    return database.create_print_area(
        connection, map_project.id, PrintLevel.REGIONAL, area, scale, orientation
    )


def _inside_map(area: BoundingBox, map_project: MapProject) -> BoundingBox:
    """Cut the area to the map, since there is no data to print outside it."""
    map_area = map_project.bounding_box
    try:
        return BoundingBox(
            south=max(area.south, map_area.south),
            west=max(area.west, map_area.west),
            north=min(area.north, map_area.north),
            east=min(area.east, map_area.east),
        )
    except ValueError as error:
        raise HTTPException(422, "print_area_outside_map") from error


def _require_scale(scale: int, allowed_scales: tuple[int, ...]) -> None:
    if scale not in allowed_scales:
        raise HTTPException(422, "unknown_scale")


def _require_map(map_project: MapProject | None) -> MapProject:
    if map_project is None:
        raise HTTPException(404, "map_not_found")
    return map_project


def _require_print_area(print_area: PrintArea | None) -> PrintArea:
    if print_area is None:
        raise HTTPException(404, "print_area_not_found")
    return print_area
