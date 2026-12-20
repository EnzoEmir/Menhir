import re
import shutil
import subprocess
from collections.abc import Callable
from enum import StrEnum
from pathlib import Path

from menhir.core.map_tools import MapTools, find_map_tools


class GenerationStage(StrEnum):
    PREPARING = "preparing"
    READING_MAP_DATA = "reading_map_data"
    WRITING_MAP = "writing_map"


StageCallback = Callable[[GenerationStage], None]

PLANETILER_STAGES = {
    "osm_pass1": GenerationStage.READING_MAP_DATA,
    "archive": GenerationStage.WRITING_MAP,
}
STAGE_START_PATTERN = re.compile(r"^[\d:]+ \[(\w+)\] Starting")


class MapToolsMissingError(Exception):
    """The portable Java or Planetiler is not installed yet."""


class MapGenerationError(Exception):
    """Planetiler failed. The message is the reason it gave."""


def generate_map_tiles(
    tools_directory: Path,
    clipped_extract: Path,
    sources_cache: Path,
    tiles_file: Path,
    report_stage: StageCallback,
) -> None:
    """Turn the clipped extract into a .pmtiles file. Needs internet the first time.

    Planetiler downloads water and low zoom shapes for the area and keeps them in sources_cache.
    """
    map_tools = find_map_tools(tools_directory)
    if map_tools is None:
        raise MapToolsMissingError("java or planetiler is missing")
    tiles_file.parent.mkdir(parents=True, exist_ok=True)
    partial_file = tiles_file.with_name(f"partial-{tiles_file.name}")
    working_directory = tiles_file.with_name(f"partial-{tiles_file.stem}-files")
    command = _build_command(
        map_tools, clipped_extract, sources_cache, partial_file, working_directory
    )
    report_stage(GenerationStage.PREPARING)
    try:
        _run_planetiler(command, partial_file.parent, report_stage)
        partial_file.replace(tiles_file)
    finally:
        partial_file.unlink(missing_ok=True)
        shutil.rmtree(working_directory, ignore_errors=True)


def _build_command(
    map_tools: MapTools,
    clipped_extract: Path,
    sources_cache: Path,
    output_file: Path,
    working_directory: Path,
) -> list[str]:
    return [
        str(map_tools.java_executable.resolve()),
        "-jar",
        str(map_tools.planetiler_jar.resolve()),
        "openmaptiles",
        f"--osm-path={clipped_extract.resolve()}",
        f"--download-dir={sources_cache.resolve()}",
        f"--tmpdir={working_directory.resolve()}",
        # Only the name: Planetiler mistakes the drive letter of a Windows path for a URL scheme.
        f"--output={output_file.name}",
        "--force",
        "--color=false",
    ]


def _run_planetiler(
    command: list[str], output_directory: Path, report_stage: StageCallback
) -> None:
    failure_reason = "planetiler stopped without giving a reason"
    with subprocess.Popen(
        command,
        cwd=output_directory,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        encoding="utf-8",
        errors="replace",
        # Without this, Windows opens a black console window on top of the app.
        creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
    ) as process:
        try:
            for line in process.stdout or ():
                if line.startswith("ERROR "):
                    failure_reason = line.removeprefix("ERROR ").strip()
                stage_start = STAGE_START_PATTERN.match(line)
                if stage_start and stage_start[1] in PLANETILER_STAGES:
                    report_stage(PLANETILER_STAGES[stage_start[1]])
        except BaseException:
            process.kill()
            raise
    if process.returncode != 0:
        raise MapGenerationError(failure_reason)
