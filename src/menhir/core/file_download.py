import hashlib
import shutil
from collections.abc import Callable
from pathlib import Path

import httpx2

# Called with the bytes downloaded so far and the total, which is None when the server omits it.
ProgressCallback = Callable[[int, int | None], None]

# Space that must be left after a download, for the temporary files of the next steps.
RESERVED_DISK_BYTES = 2_000_000_000


class DownloadError(Exception):
    """The file could not be downloaded."""


class NotEnoughSpaceError(Exception):
    """The disk is too full for the download and the files made from it."""


class ChecksumMismatchError(DownloadError):
    """The downloaded file is corrupted or is not the expected one."""


def download_verified_file(
    http_client: httpx2.Client,
    url: str,
    destination: Path,
    checksum_algorithm: str,
    expected_checksum: str,
    report_progress: ProgressCallback,
) -> None:
    """Download to a temporary file, so that destination only ever holds a complete, valid file."""
    destination.parent.mkdir(parents=True, exist_ok=True)
    partial_file = destination.with_name(f"{destination.name}.part")
    try:
        actual_checksum = _stream_to_file(
            http_client, url, partial_file, checksum_algorithm, report_progress
        )
        if actual_checksum != expected_checksum.lower():
            raise ChecksumMismatchError(f"checksum of {url} does not match")
        partial_file.replace(destination)
    finally:
        partial_file.unlink(missing_ok=True)


def _stream_to_file(
    http_client: httpx2.Client,
    url: str,
    target_file: Path,
    checksum_algorithm: str,
    report_progress: ProgressCallback,
) -> str:
    file_hash = hashlib.new(checksum_algorithm, usedforsecurity=False)
    try:
        with http_client.stream("GET", url) as response, target_file.open("wb") as output:
            response.raise_for_status()
            content_length = response.headers.get("Content-Length")
            total_bytes = int(content_length) if content_length else None
            _check_free_space(target_file.parent, total_bytes or 0)
            for chunk in response.iter_bytes():
                output.write(chunk)
                file_hash.update(chunk)
                report_progress(output.tell(), total_bytes)
    except httpx2.HTTPError as error:
        raise DownloadError(f"could not download {url}") from error
    return file_hash.hexdigest()


def _check_free_space(directory: Path, needed_bytes: int) -> None:
    if shutil.disk_usage(directory).free < needed_bytes + RESERVED_DISK_BYTES:
        raise NotEnoughSpaceError(f"less than {needed_bytes + RESERVED_DISK_BYTES} bytes free")
