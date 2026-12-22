import hashlib
from pathlib import Path
from typing import Any

import httpx2
import pytest

from menhir.core import file_download
from menhir.core.file_download import (
    ChecksumMismatchError,
    DownloadError,
    NotEnoughSpaceError,
)
from menhir.core.http_client import create_http_client
from menhir.core.models import BoundingBox
from menhir.core.osm_download import (
    GEOFABRIK_INDEX_URL,
    AreaNotCoveredError,
    OsmExtract,
    download_extract,
    find_smallest_extract,
)

EXTRACT_CONTENT = b"fictional osm extract" * 10_000
LATEST_URL = "https://example.test/stonefield-latest.osm.pbf"
DATED_URL = "https://example.test/stonefield-260101.osm.pbf"
NEXT_DAY_URL = "https://example.test/stonefield-260102.osm.pbf"
NEXT_DAY_CONTENT = b"newer fictional osm extract" * 10_000
STONEFIELD = OsmExtract(region_id="fictional/stonefield", name="Stonefield", url=LATEST_URL)


def rectangular_region(region_id: str, size_in_degrees: float) -> dict[str, Any]:
    limit = size_in_degrees
    corners = [[0, 0], [limit, 0], [limit, limit], [0, limit], [0, 0]]
    return {
        "properties": {
            "id": region_id,
            "name": region_id.title(),
            "urls": {"pbf": f"https://example.test/{region_id}-latest.osm.pbf"},
        },
        "geometry": {"type": "MultiPolygon", "coordinates": [[corners]]},
    }


class FakeGeofabrik:
    def __init__(self) -> None:
        self.checksum = hashlib.md5(EXTRACT_CONTENT).hexdigest()
        self.content = EXTRACT_CONTENT
        self.is_online = True
        self.request_count = 0
        self.downloaded_urls: list[str] = []
        self.has_next_day = False

    def handle(self, request: httpx2.Request) -> httpx2.Response:
        self.request_count += 1
        if not self.is_online:
            raise httpx2.ConnectError("no internet")
        match str(request.url):
            case address if address == GEOFABRIK_INDEX_URL:
                regions = [
                    rectangular_region("country", 20),
                    rectangular_region("state", 5),
                    rectangular_region("town", 1),
                ]
                return httpx2.Response(200, json={"features": regions})
            case address if address == LATEST_URL:
                latest = NEXT_DAY_URL if self.has_next_day else DATED_URL
                return httpx2.Response(307, headers={"Location": latest})
            case address if address == f"{DATED_URL}.md5":
                return httpx2.Response(200, text=f"{self.checksum}  stonefield-260101.osm.pbf\n")
            case address if address == DATED_URL:
                if request.method == "GET":
                    self.downloaded_urls.append(address)
                return httpx2.Response(200, content=self.content)
            case address if address == f"{NEXT_DAY_URL}.md5":
                checksum = hashlib.md5(NEXT_DAY_CONTENT).hexdigest()
                return httpx2.Response(200, text=f"{checksum}  stonefield-260102.osm.pbf\n")
            case address if address == NEXT_DAY_URL:
                if request.method == "GET":
                    self.downloaded_urls.append(address)
                return httpx2.Response(200, content=NEXT_DAY_CONTENT)
        return httpx2.Response(404)


@pytest.fixture
def geofabrik() -> FakeGeofabrik:
    return FakeGeofabrik()


@pytest.fixture
def http_client(geofabrik: FakeGeofabrik) -> httpx2.Client:
    return create_http_client(httpx2.MockTransport(geofabrik.handle))


def ignore_progress(downloaded_bytes: int, total_bytes: int | None) -> None:
    pass


@pytest.mark.parametrize(
    ("area", "expected_region"),
    [
        (BoundingBox(south=0.2, west=0.2, north=0.8, east=0.8), "town"),
        (BoundingBox(south=0.2, west=0.2, north=1.2, east=0.8), "state"),
        (BoundingBox(south=6, west=6, north=7, east=7), "country"),
    ],
)
def test_smallest_region_containing_the_whole_area_is_chosen(
    http_client: httpx2.Client, area: BoundingBox, expected_region: str
) -> None:
    assert find_smallest_extract(http_client, area).region_id == expected_region


def test_area_outside_every_region_is_reported(http_client: httpx2.Client) -> None:
    with pytest.raises(AreaNotCoveredError):
        find_smallest_extract(http_client, BoundingBox(south=19, west=19, north=21, east=21))


def test_extract_is_downloaded_with_progress(http_client: httpx2.Client, tmp_path: Path) -> None:
    progress_reports: list[tuple[int, int | None]] = []

    extract_file = download_extract(
        http_client,
        STONEFIELD,
        tmp_path / "cache",
        lambda downloaded, total: progress_reports.append((downloaded, total)),
    )

    assert extract_file == tmp_path / "cache" / "fictional-stonefield.osm.pbf"
    assert extract_file.read_bytes() == EXTRACT_CONTENT
    assert progress_reports[-1] == (len(EXTRACT_CONTENT), len(EXTRACT_CONTENT))


def test_cached_extract_is_reused_without_internet(
    geofabrik: FakeGeofabrik, http_client: httpx2.Client, tmp_path: Path
) -> None:
    downloaded_file = download_extract(http_client, STONEFIELD, tmp_path, ignore_progress)
    geofabrik.is_online = False
    requests_before = geofabrik.request_count

    assert download_extract(http_client, STONEFIELD, tmp_path, ignore_progress) == downloaded_file
    assert geofabrik.request_count == requests_before


def test_newer_extract_replaces_the_cached_one_when_asked(
    geofabrik: FakeGeofabrik, http_client: httpx2.Client, tmp_path: Path
) -> None:
    download_extract(http_client, STONEFIELD, tmp_path, ignore_progress)
    geofabrik.has_next_day = True

    extract_file = download_extract(
        http_client, STONEFIELD, tmp_path, ignore_progress, check_for_newer=True
    )

    assert extract_file.read_bytes() == NEXT_DAY_CONTENT
    assert geofabrik.downloaded_urls == [DATED_URL, NEXT_DAY_URL]


def test_cached_extract_that_is_still_the_latest_is_not_downloaded_again(
    geofabrik: FakeGeofabrik, http_client: httpx2.Client, tmp_path: Path
) -> None:
    download_extract(http_client, STONEFIELD, tmp_path, ignore_progress)

    extract_file = download_extract(
        http_client, STONEFIELD, tmp_path, ignore_progress, check_for_newer=True
    )

    assert extract_file.read_bytes() == EXTRACT_CONTENT
    assert geofabrik.downloaded_urls == [DATED_URL]


def test_corrupted_download_leaves_no_file(
    geofabrik: FakeGeofabrik, http_client: httpx2.Client, tmp_path: Path
) -> None:
    geofabrik.content = b"corrupted"

    with pytest.raises(ChecksumMismatchError):
        download_extract(http_client, STONEFIELD, tmp_path, ignore_progress)

    assert list(tmp_path.iterdir()) == []


def test_interrupted_download_leaves_no_file(http_client: httpx2.Client, tmp_path: Path) -> None:
    def cancel(downloaded_bytes: int, total_bytes: int | None) -> None:
        raise KeyboardInterrupt

    with pytest.raises(KeyboardInterrupt):
        download_extract(http_client, STONEFIELD, tmp_path, cancel)

    assert list(tmp_path.iterdir()) == []


def test_missing_internet_is_reported(
    geofabrik: FakeGeofabrik, http_client: httpx2.Client, tmp_path: Path
) -> None:
    geofabrik.is_online = False

    with pytest.raises(DownloadError):
        find_smallest_extract(http_client, BoundingBox(south=0.2, west=0.2, north=0.8, east=0.8))
    with pytest.raises(DownloadError):
        download_extract(http_client, STONEFIELD, tmp_path, ignore_progress)


def test_download_does_not_start_when_the_disk_is_too_full(
    http_client: httpx2.Client, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(file_download, "RESERVED_DISK_BYTES", 10**18)

    with pytest.raises(NotEnoughSpaceError):
        download_extract(http_client, STONEFIELD, tmp_path, ignore_progress)

    assert list(tmp_path.iterdir()) == []
