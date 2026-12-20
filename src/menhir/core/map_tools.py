import platform
import shutil
import tarfile
import zipfile
from dataclasses import dataclass
from pathlib import Path

import httpx2

from menhir.core.file_download import ProgressCallback, download_verified_file


@dataclass(frozen=True)
class ToolRelease:
    version: str
    url: str
    sha256: str


JAVA_DOWNLOAD_FOLDER = (
    "https://github.com/adoptium/temurin25-binaries/releases/download/jdk-25.0.5.1%2B2"
)
JAVA_RELEASES = {
    ("Windows", "AMD64"): ToolRelease(
        version="25.0.5.1",
        url=f"{JAVA_DOWNLOAD_FOLDER}/OpenJDK25U-jre_x64_windows_hotspot_25.0.5.1_2.zip",
        sha256="3260a1b9899f30ac80d737daafc053042c525249f52d066101fbf81d78d73f25",
    ),
    ("Linux", "x86_64"): ToolRelease(
        version="25.0.5.1",
        url=f"{JAVA_DOWNLOAD_FOLDER}/OpenJDK25U-jre_x64_linux_hotspot_25.0.5.1_2.tar.gz",
        sha256="2edef9e4f81ec5ee426d023336d4cfbd7b4644e99884e7a73a6a867b70b17acf",
    ),
}
PLANETILER_RELEASE = ToolRelease(
    version="0.11.2",
    url="https://github.com/onthegomap/planetiler/releases/download/v0.11.2/planetiler.jar",
    sha256="ef972d7ce4688c182fe05399dbebc877cb23ea38467f91454f61c9d95fb32248",
)


class UnsupportedPlatformError(Exception):
    """There is no portable Java configured for this operating system and processor."""


@dataclass(frozen=True)
class MapTools:
    java_executable: Path
    planetiler_jar: Path


def find_map_tools(tools_directory: Path) -> MapTools | None:
    """Return the installed tools, or None when any of them is missing or outdated."""
    java_executable = _find_java_executable(tools_directory)
    planetiler_jar = _planetiler_jar_path(tools_directory)
    if java_executable is None or not planetiler_jar.exists():
        return None
    return MapTools(java_executable, planetiler_jar)


def install_java(
    http_client: httpx2.Client, tools_directory: Path, report_progress: ProgressCallback
) -> None:
    """Install the portable Java inside the tools folder, unless it is already there."""
    if _find_java_executable(tools_directory):
        return
    release = _java_release()
    java_directory = _java_directory(tools_directory)
    archive_file = tools_directory / release.url.rsplit("/", maxsplit=1)[-1]
    try:
        download_verified_file(
            http_client, release.url, archive_file, "sha256", release.sha256, report_progress
        )
        if java_directory.exists():
            shutil.rmtree(java_directory)
        _extract_archive(archive_file, java_directory)
        _installed_marker(java_directory).touch()
    finally:
        archive_file.unlink(missing_ok=True)


def install_planetiler(
    http_client: httpx2.Client, tools_directory: Path, report_progress: ProgressCallback
) -> None:
    """Install Planetiler inside the tools folder, unless it is already there."""
    planetiler_jar = _planetiler_jar_path(tools_directory)
    if planetiler_jar.exists():
        return
    download_verified_file(
        http_client,
        PLANETILER_RELEASE.url,
        planetiler_jar,
        "sha256",
        PLANETILER_RELEASE.sha256,
        report_progress,
    )


def _java_release() -> ToolRelease:
    current_platform = (platform.system(), platform.machine())
    if current_platform not in JAVA_RELEASES:
        raise UnsupportedPlatformError(f"unsupported platform: {' '.join(current_platform)}")
    return JAVA_RELEASES[current_platform]


def _java_directory(tools_directory: Path) -> Path:
    return tools_directory / f"java-{_java_release().version}"


def _planetiler_jar_path(tools_directory: Path) -> Path:
    return tools_directory / f"planetiler-{PLANETILER_RELEASE.version}.jar"


def _installed_marker(java_directory: Path) -> Path:
    # Written last, so that an interrupted extraction is never mistaken for a working Java.
    return java_directory / "installed"


def _find_java_executable(tools_directory: Path) -> Path | None:
    java_directory = _java_directory(tools_directory)
    if not _installed_marker(java_directory).exists():
        return None
    executable_name = "java.exe" if platform.system() == "Windows" else "java"
    return next(java_directory.glob(f"*/bin/{executable_name}"), None)


def _extract_archive(archive_file: Path, target_directory: Path) -> None:
    if archive_file.suffix == ".zip":
        with zipfile.ZipFile(archive_file) as zip_archive:
            zip_archive.extractall(target_directory)
    else:
        with tarfile.open(archive_file) as tar_archive:
            tar_archive.extractall(target_directory, filter="data")
