from threading import Lock
from typing import Any

import httpx2

from menhir.core.place_queries import PlaceQuery
from menhir.core.poi_search import Candidate

OVERPASS_URL = "https://overpass-api.de/api/interpreter"
SECONDS_OVERPASS_MAY_TAKE = 60


class OverpassError(Exception):
    """The online search could not be reached, was too busy or sent an unusable answer."""


class OverpassSearcher:
    """Searches the latest OpenStreetMap data online.

    Share a single instance, so that the app never runs two online searches at the same time.
    """

    def __init__(self, http_client: httpx2.Client, overpass_url: str = OVERPASS_URL) -> None:
        self._http_client = http_client
        self._overpass_url = overpass_url
        self._lock = Lock()

    def find(
        self, query: PlaceQuery, center: tuple[float, float], radius_km: float
    ) -> list[Candidate]:
        request = _build_request(query, center, radius_km)
        with self._lock:
            try:
                response = self._http_client.post(
                    self._overpass_url,
                    data={"data": request},
                    timeout=SECONDS_OVERPASS_MAY_TAKE + 15,
                )
                response.raise_for_status()
                return [_candidate_from_json(element) for element in response.json()["elements"]]
            except httpx2.HTTPError as error:
                raise OverpassError("the online search failed") from error
            except (KeyError, TypeError, ValueError) as error:
                raise OverpassError("unexpected answer from the online search") from error


def _build_request(query: PlaceQuery, center: tuple[float, float], radius_km: float) -> str:
    area = f"(around:{round(radius_km * 1000)},{center[0]},{center[1]})"
    statements = "".join(
        f"nwr{overpass_filter}{area};" for overpass_filter in query.overpass_filters
    )
    return f"[out:json][timeout:{SECONDS_OVERPASS_MAY_TAKE}];({statements});out center tags;"


def _candidate_from_json(element: dict[str, Any]) -> Candidate:
    # Ways and relations come with their center, nodes with their own location.
    location = element.get("center", element)
    return Candidate(
        osm_id=f"{element['type']}/{element['id']}",
        tags=element.get("tags", {}),
        latitude=float(location["lat"]),
        longitude=float(location["lon"]),
    )
