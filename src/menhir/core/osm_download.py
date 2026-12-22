from dataclasses import dataclass
from pathlib import Path
from typing import Any

import httpx2
from shapely.geometry import box, shape

from menhir.core.file_download import DownloadError, ProgressCallback, download_verified_file
from menhir.core.models import BoundingBox

GEOFABRIK_INDEX_URL = "https://download.geofabrik.de/index-v1.json"


class AreaNotCoveredError(Exception):
    """No Geofabrik region contains the whole area."""


@dataclass(frozen=True)
class OsmExtract:
    region_id: str
    name: str
    url: str


def find_smallest_extract(http_client: httpx2.Client, area: BoundingBox) -> OsmExtract:
    """Find the smallest Geofabrik region that contains the whole area."""
    regions = _fetch_regions(http_client)
    area_rectangle = box(area.west, area.south, area.east, area.north)
    containing_regions = [
        (region_shape.area, region["properties"])
        for region in regions
        if (region_shape := shape(region["geometry"])).covers(area_rectangle)
    ]
    if not containing_regions:
        raise AreaNotCoveredError("no Geofabrik region contains the whole area")
    _, smallest_region = min(containing_regions, key=lambda region: region[0])
    return OsmExtract(
        region_id=smallest_region["id"],
        name=smallest_region["name"],
        url=smallest_region["urls"]["pbf"],
    )


def download_extract(
    http_client: httpx2.Client,
    extract: OsmExtract,
    cache_directory: Path,
    report_progress: ProgressCallback,
    *,
    check_for_newer: bool = False,
) -> Path:
    """Return the local extract file, downloading it only when it is not cached yet.

    With check_for_newer, a cached file is replaced when Geofabrik has a newer one.
    """
    extract_file = cache_directory / f"{extract.region_id.replace('/', '-')}.osm.pbf"
    if extract_file.exists() and not check_for_newer:
        return extract_file
    dated_url, expected_checksum = _resolve_dated_file(http_client, extract.url)
    source_file = extract_file.with_name(f"{extract_file.name}.source")
    # Geofabrik asks to avoid downloading the same file again: it publishes once a day.
    if extract_file.exists() and _read_text(source_file) == dated_url:
        return extract_file
    download_verified_file(
        http_client, dated_url, extract_file, "md5", expected_checksum, report_progress
    )
    source_file.write_text(dated_url, encoding="utf-8")
    return extract_file


def _read_text(file: Path) -> str | None:
    return file.read_text(encoding="utf-8") if file.exists() else None


def _fetch_regions(http_client: httpx2.Client) -> list[dict[str, Any]]:
    try:
        return http_client.get(GEOFABRIK_INDEX_URL).raise_for_status().json()["features"]
    except (httpx2.HTTPError, KeyError, TypeError, ValueError) as error:
        raise DownloadError("could not read the list of Geofabrik regions") from error


def _resolve_dated_file(http_client: httpx2.Client, latest_url: str) -> tuple[str, str]:
    """Return the URL and the checksum of the file that "latest" points to right now.

    "latest" changes every day. Using the dated URL keeps the file and its checksum in sync.
    """
    try:
        dated_url = str(http_client.head(latest_url).raise_for_status().url)
        checksum_text = http_client.get(f"{dated_url}.md5").raise_for_status().text
        return dated_url, checksum_text.split()[0]
    except (httpx2.HTTPError, IndexError) as error:
        raise DownloadError(f"could not read the checksum of {latest_url}") from error
