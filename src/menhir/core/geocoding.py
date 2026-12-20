from dataclasses import dataclass
from threading import Lock
from time import monotonic, sleep
from typing import Any

import httpx2

from menhir.core.models import BoundingBox

NOMINATIM_SEARCH_URL = "https://nominatim.openstreetmap.org/search"
MIN_SECONDS_BETWEEN_REQUESTS = 1.0
MAX_CANDIDATES = 5


class GeocodingError(Exception):
    """The search service could not be reached or sent an unusable answer."""


@dataclass(frozen=True)
class CityCandidate:
    name: str
    latitude: float
    longitude: float
    bounding_box: BoundingBox


class CityGeocoder:
    """Finds cities by name, following the Nominatim usage policy.

    The policy allows one request per second and one at a time, and requires caching.
    Share a single instance across the whole app so that these limits hold.
    """

    def __init__(self, http_client: httpx2.Client, search_url: str = NOMINATIM_SEARCH_URL) -> None:
        self._http_client = http_client
        self._search_url = search_url
        self._request_lock = Lock()
        self._last_request_time: float | None = None
        self._cached_candidates: dict[tuple[str, str], list[CityCandidate]] = {}

    def search(self, city_name: str, language: str) -> list[CityCandidate]:
        """Return the best matches first, or an empty list when nothing is found."""
        normalized_name = " ".join(city_name.split()).casefold()
        if not normalized_name:
            return []
        cache_key = (normalized_name, language)
        with self._request_lock:
            if cache_key not in self._cached_candidates:
                self._cached_candidates[cache_key] = self._request_candidates(
                    normalized_name, language
                )
            return list(self._cached_candidates[cache_key])

    def _request_candidates(self, city_name: str, language: str) -> list[CityCandidate]:
        self._wait_for_rate_limit()
        try:
            response = self._http_client.get(
                self._search_url,
                params={
                    "q": city_name,
                    "format": "jsonv2",
                    # Covers cities and states, but leaves out countries and single streets.
                    "featureType": "settlement",
                    "accept-language": language,
                    "limit": MAX_CANDIDATES,
                },
            )
            response.raise_for_status()
            return [_candidate_from_json(place) for place in response.json()]
        except httpx2.HTTPError as error:
            raise GeocodingError("could not reach the city search service") from error
        except (KeyError, TypeError, ValueError) as error:
            raise GeocodingError("unexpected answer from the city search service") from error
        finally:
            self._last_request_time = monotonic()

    def _wait_for_rate_limit(self) -> None:
        if self._last_request_time is None:
            return
        elapsed_seconds = monotonic() - self._last_request_time
        if elapsed_seconds < MIN_SECONDS_BETWEEN_REQUESTS:
            sleep(MIN_SECONDS_BETWEEN_REQUESTS - elapsed_seconds)


def _candidate_from_json(place: dict[str, Any]) -> CityCandidate:
    south, north, west, east = (float(limit) for limit in place["boundingbox"])
    return CityCandidate(
        name=place["display_name"],
        latitude=float(place["lat"]),
        longitude=float(place["lon"]),
        bounding_box=BoundingBox(south=south, west=west, north=north, east=east),
    )
