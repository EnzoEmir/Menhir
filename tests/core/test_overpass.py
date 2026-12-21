import httpx2
import pytest

from menhir.core.http_client import create_http_client
from menhir.core.overpass import OverpassError, OverpassSearcher
from menhir.core.place_queries import query_for_category, query_for_text
from menhir.core.poi_categories import PoiCategory
from menhir.core.poi_search import Candidate

ANSWER = {
    "elements": [
        {"type": "node", "id": 1, "lat": 1.01, "lon": 10.0, "tags": {"amenity": "pharmacy"}},
        {"type": "way", "id": 2, "center": {"lat": 1.02, "lon": 10.0}, "tags": {"shop": "x"}},
    ]
}


class FakeOverpass:
    def __init__(self, response: httpx2.Response) -> None:
        self.response = response
        self.requests: list[str] = []

    def handle(self, request: httpx2.Request) -> httpx2.Response:
        self.requests.append(request.content.decode())
        return self.response

    def searcher(self) -> OverpassSearcher:
        return OverpassSearcher(create_http_client(httpx2.MockTransport(self.handle)))


def test_points_and_buildings_become_candidates() -> None:
    overpass = FakeOverpass(httpx2.Response(200, json=ANSWER))

    candidates = overpass.searcher().find(
        query_for_category(PoiCategory.PHARMACY), (1.0, 10.0), radius_km=2
    )

    assert candidates == [
        Candidate("node/1", {"amenity": "pharmacy"}, 1.01, 10.0),
        Candidate("way/2", {"shop": "x"}, 1.02, 10.0),
    ]


def test_request_asks_for_every_tag_of_the_category_around_the_center() -> None:
    overpass = FakeOverpass(httpx2.Response(200, json={"elements": []}))

    overpass.searcher().find(query_for_category(PoiCategory.PHARMACY), (1.5, 10.25), 2.5)

    [request] = overpass.requests
    assert "%22amenity%22%3D%22pharmacy%22" in request
    assert "%22healthcare%22%3D%22pharmacy%22" in request
    assert "around%3A2500%2C1.5%2C10.25" in request


def test_name_search_online_tolerates_accents() -> None:
    query = query_for_text("Farmacia")

    [name_filter] = query.overpass_filters

    assert "f[aáàâãä]rm[aáàâãä][cç][iíìîï][aáàâãä]" in name_filter


@pytest.mark.parametrize(
    "response",
    [httpx2.Response(504), httpx2.Response(429), httpx2.Response(200, json={"remark": "x"})],
)
def test_busy_or_broken_service_is_reported(response: httpx2.Response) -> None:
    with pytest.raises(OverpassError):
        FakeOverpass(response).searcher().find(query_for_text("shop=*"), (1.0, 10.0), 2)


@pytest.mark.online
def test_real_overpass_finds_places() -> None:
    searcher = OverpassSearcher(create_http_client())

    candidates = searcher.find(query_for_text("shop=*"), (48.8566, 2.3522), radius_km=0.3)

    assert candidates
