import shutil
from collections.abc import Callable
from dataclasses import dataclass
from enum import StrEnum
from pathlib import Path

import httpx2

from menhir.core.app_directories import AppDirectories
from menhir.core.map_tools import find_map_tools, install_java, install_planetiler
from menhir.core.models import MapProject
from menhir.core.osm_clip import clip_extract
from menhir.core.osm_download import download_extract, find_smallest_extract
from menhir.core.tiles import generate_map_tiles


class BuildStage(StrEnum):
    INSTALLING_TOOLS = "installing_tools"
    DOWNLOADING_REGION = "downloading_region"
    CLIPPING_AREA = "clipping_area"
    DRAWING_MAP = "drawing_map"


@dataclass(frozen=True)
class BuildProgress:
    stage: BuildStage
    downloaded_bytes: int | None = None
    total_bytes: int | None = None


def build_map(
    directories: AppDirectories,
    http_client: httpx2.Client,
    map_project: MapProject,
    report_progress: Callable[[BuildProgress], None],
    stop_if_cancelled: Callable[[], None],
    *,
    refresh_data: bool = False,
) -> None:
    """Download the data of the area and turn it into an offline map. Needs internet.

    The files of the map only change when the new ones are complete, so a map that is being
    updated stays as it was if this fails. With refresh_data, the region is downloaded again
    when Geofabrik has newer data; otherwise a region downloaded before is reused.
    stop_if_cancelled is called often, and cancels the work by raising an exception.
    """
    build_directory = directories.map_build_directory(map_project.id)
    shutil.rmtree(build_directory, ignore_errors=True)
    try:
        _build_in(
            build_directory,
            directories,
            http_client,
            map_project,
            report_progress,
            stop_if_cancelled,
            refresh_data,
        )
    finally:
        shutil.rmtree(build_directory, ignore_errors=True)


def _build_in(
    build_directory: Path,
    directories: AppDirectories,
    http_client: httpx2.Client,
    map_project: MapProject,
    report_progress: Callable[[BuildProgress], None],
    stop_if_cancelled: Callable[[], None],
    refresh_data: bool,
) -> None:

    def start_stage(stage: BuildStage) -> Callable[[int, int | None], None]:
        stop_if_cancelled()
        report_progress(BuildProgress(stage))

        def report_download(downloaded_bytes: int, total_bytes: int | None) -> None:
            stop_if_cancelled()
            report_progress(BuildProgress(stage, downloaded_bytes, total_bytes))

        return report_download

    report_download = start_stage(BuildStage.INSTALLING_TOOLS)
    if find_map_tools(directories.tools) is None:
        install_java(http_client, directories.tools, report_download)
        install_planetiler(http_client, directories.tools, report_download)

    report_download = start_stage(BuildStage.DOWNLOADING_REGION)
    extract = find_smallest_extract(http_client, map_project.bounding_box)
    extract_file = download_extract(
        http_client,
        extract,
        directories.extracts_cache,
        report_download,
        check_for_newer=refresh_data,
    )

    start_stage(BuildStage.CLIPPING_AREA)
    clipped_extract = build_directory / directories.clipped_extract(map_project.id).name
    clip_extract(extract_file, map_project.bounding_box, clipped_extract, stop_if_cancelled)

    start_stage(BuildStage.DRAWING_MAP)
    tiles_file = build_directory / directories.tiles_file(map_project.id).name
    generate_map_tiles(
        directories.tools,
        clipped_extract,
        directories.tile_sources_cache,
        tiles_file,
        stop_if_cancelled,
    )
    stop_if_cancelled()
    # The map first: it is what the person sees, and the search data follows it.
    tiles_file.replace(directories.tiles_file(map_project.id))
    clipped_extract.replace(directories.clipped_extract(map_project.id))
