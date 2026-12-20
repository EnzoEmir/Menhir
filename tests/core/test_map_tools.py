import hashlib
import io
import platform
import tarfile
import zipfile
from pathlib import Path

import httpx2
import pytest

from menhir.core import map_tools
from menhir.core.file_download import ChecksumMismatchError
from menhir.core.http_client import create_http_client
from menhir.core.map_tools import (
    MapTools,
    ToolRelease,
    UnsupportedPlatformError,
    find_map_tools,
    install_java,
    install_planetiler,
)

JAVA_CONTENT = b"fictional java"
PLANETILER_CONTENT = b"fictional planetiler"


def build_zip() -> bytes:
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as archive:
        archive.writestr("jre/bin/java.exe", JAVA_CONTENT)
    return buffer.getvalue()


def build_tar() -> bytes:
    buffer = io.BytesIO()
    with tarfile.open(fileobj=buffer, mode="w:gz") as archive:
        java_entry = tarfile.TarInfo("jre/bin/java")
        java_entry.size = len(JAVA_CONTENT)
        java_entry.mode = 0o755
        archive.addfile(java_entry, io.BytesIO(JAVA_CONTENT))
    return buffer.getvalue()


def release_of(content: bytes, file_name: str) -> ToolRelease:
    return ToolRelease(
        version="1.0",
        url=f"https://example.test/{file_name}",
        sha256=hashlib.sha256(content).hexdigest(),
    )


class FakeDownloadServer:
    def __init__(self) -> None:
        self.files = {
            "/java.zip": build_zip(),
            "/java.tar.gz": build_tar(),
            "/planetiler.jar": PLANETILER_CONTENT,
        }
        self.request_count = 0

    def handle(self, request: httpx2.Request) -> httpx2.Response:
        self.request_count += 1
        return httpx2.Response(200, content=self.files[request.url.path])


@pytest.fixture
def server(monkeypatch: pytest.MonkeyPatch) -> FakeDownloadServer:
    server = FakeDownloadServer()
    java_releases = {
        ("Windows", "AMD64"): release_of(server.files["/java.zip"], "java.zip"),
        ("Linux", "x86_64"): release_of(server.files["/java.tar.gz"], "java.tar.gz"),
    }
    monkeypatch.setattr(map_tools, "JAVA_RELEASES", java_releases)
    monkeypatch.setattr(
        map_tools, "PLANETILER_RELEASE", release_of(PLANETILER_CONTENT, "planetiler.jar")
    )
    use_platform(monkeypatch, "Windows", "AMD64")
    return server


@pytest.fixture
def http_client(server: FakeDownloadServer) -> httpx2.Client:
    return create_http_client(httpx2.MockTransport(server.handle))


def use_platform(monkeypatch: pytest.MonkeyPatch, system: str, machine: str) -> None:
    monkeypatch.setattr(platform, "system", lambda: system)
    monkeypatch.setattr(platform, "machine", lambda: machine)


def ignore_progress(downloaded_bytes: int, total_bytes: int | None) -> None:
    pass


def install_everything(http_client: httpx2.Client, tools_directory: Path) -> MapTools | None:
    install_java(http_client, tools_directory, ignore_progress)
    install_planetiler(http_client, tools_directory, ignore_progress)
    return find_map_tools(tools_directory)


@pytest.mark.parametrize(
    ("system", "machine", "executable_name"),
    [("Windows", "AMD64", "java.exe"), ("Linux", "x86_64", "java")],
)
def test_installed_tools_are_found(
    http_client: httpx2.Client,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    system: str,
    machine: str,
    executable_name: str,
) -> None:
    use_platform(monkeypatch, system, machine)

    installed_tools = install_everything(http_client, tmp_path)

    assert installed_tools is not None
    assert installed_tools.java_executable.name == executable_name
    assert installed_tools.java_executable.read_bytes() == JAVA_CONTENT
    assert installed_tools.planetiler_jar.read_bytes() == PLANETILER_CONTENT
    # Checks our own files only: antivirus programs may create short-lived copies next to them.
    assert not (tmp_path / "java.zip").exists()
    assert not (tmp_path / "java.tar.gz").exists()


def test_tools_are_missing_until_both_are_installed(
    http_client: httpx2.Client, tmp_path: Path
) -> None:
    assert find_map_tools(tmp_path) is None

    install_java(http_client, tmp_path, ignore_progress)
    assert find_map_tools(tmp_path) is None

    install_planetiler(http_client, tmp_path, ignore_progress)
    assert find_map_tools(tmp_path) is not None


def test_installed_tools_are_not_downloaded_again(
    server: FakeDownloadServer, http_client: httpx2.Client, tmp_path: Path
) -> None:
    install_everything(http_client, tmp_path)
    requests_before = server.request_count

    install_everything(http_client, tmp_path)

    assert server.request_count == requests_before


@pytest.mark.parametrize("tampered_file", ["/java.zip", "/planetiler.jar"])
def test_tampered_download_is_refused(
    server: FakeDownloadServer, http_client: httpx2.Client, tmp_path: Path, tampered_file: str
) -> None:
    server.files[tampered_file] = b"tampered"

    with pytest.raises(ChecksumMismatchError):
        install_everything(http_client, tmp_path)

    assert find_map_tools(tmp_path) is None


def test_interrupted_extraction_is_repaired(
    http_client: httpx2.Client, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    def extract_partially(archive_file: Path, target_directory: Path) -> None:
        incomplete_java = target_directory / "jre" / "bin" / "java.exe"
        incomplete_java.parent.mkdir(parents=True)
        incomplete_java.write_bytes(b"incomplete")
        raise OSError("disk full")

    with monkeypatch.context() as broken_disk:
        broken_disk.setattr(map_tools, "_extract_archive", extract_partially)
        with pytest.raises(OSError, match="disk full"):
            install_java(http_client, tmp_path, ignore_progress)

    repaired_tools = install_everything(http_client, tmp_path)

    assert repaired_tools is not None
    assert repaired_tools.java_executable.read_bytes() == JAVA_CONTENT


def test_unsupported_platform_is_reported(
    http_client: httpx2.Client, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    use_platform(monkeypatch, "Plan9", "mips")

    with pytest.raises(UnsupportedPlatformError):
        install_java(http_client, tmp_path, ignore_progress)
