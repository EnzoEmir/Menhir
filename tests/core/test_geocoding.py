from collections.abc import Callable

import httpx2
import pytest

from menhir.core import geocoding
from menhir.core.geocoding import CityCandidate, CityGeocoder, GeocodingError
from menhir.core.http_client import create_http_client
from menhir.core.models import BoundingBox

STONEFIELD_JSON = {
    "display_name": "Stonefield, Fictional State",
    "lat": "1.25",
    "lon": "10.25",
    "boundingbox": ["1.0", "1.5", "10.0", "10.5"],
}
STONEFIELD = CityCandidate(
    name="Stonefield, Fictional State",
    latitude=1.25,
    longitude=10.25,
    bounding_box=BoundingBox(south=1.0, west=10.0, north=1.5, east=10.5),
)


class FakeNominatim:
    def __init__(self, answer: Callable[[], httpx2.Response]) -> None:
        self.answer = answer
        self.requests: list[httpx2.Request] = []

    def handle(self, request: httpx2.Request) -> httpx2.Response:
        self.requests.append(request)
        return self.answer()

    def create_geocoder(self) -> CityGeocoder:
        return CityGeocoder(create_http_client(httpx2.MockTransport(self.handle)))


class FakeClock:
    def __init__(self) -> None:
        self.now = 100.0
        self.sleeps: list[float] = []

    def monotonic(self) -> float:
        return self.now

    def sleep(self, seconds: float) -> None:
        self.sleeps.append(seconds)
        self.now += seconds


@pytest.fixture(autouse=True)
def fake_clock(monkeypatch: pytest.MonkeyPatch) -> FakeClock:
    clock = FakeClock()
    monkeypatch.setattr(geocoding, "monotonic", clock.monotonic)
    monkeypatch.setattr(geocoding, "sleep", clock.sleep)
    return clock


@pytest.fixture
def nominatim() -> FakeNominatim:
    return FakeNominatim(lambda: httpx2.Response(200, json=[STONEFIELD_JSON]))


def test_search_returns_candidates_with_their_area(nominatim: FakeNominatim) -> None:
    assert nominatim.create_geocoder().search("Stonefield", "en") == [STONEFIELD]


def test_request_identifies_the_app_and_sends_the_language(nominatim: FakeNominatim) -> None:
    nominatim.create_geocoder().search("São Pedra", "pt-BR")

    [request] = nominatim.requests
    assert request.headers["User-Agent"].startswith("Menhir/")
    assert request.url.params["q"] == "são pedra"
    assert request.url.params["accept-language"] == "pt-BR"


def test_requests_are_at_least_one_second_apart(
    nominatim: FakeNominatim, fake_clock: FakeClock
) -> None:
    geocoder = nominatim.create_geocoder()

    geocoder.search("Stonefield", "en")
    fake_clock.now += 0.25
    geocoder.search("Riverton", "en")
    fake_clock.now += 5
    geocoder.search("Oakdale", "en")

    assert fake_clock.sleeps == [0.75]


def test_repeated_search_uses_the_cache(nominatim: FakeNominatim) -> None:
    geocoder = nominatim.create_geocoder()

    first_candidates = geocoder.search("Stonefield", "en")
    repeated_candidates = geocoder.search("  stonefield ", "en")

    assert repeated_candidates == first_candidates
    assert len(nominatim.requests) == 1


def test_blank_name_makes_no_request(nominatim: FakeNominatim) -> None:
    assert nominatim.create_geocoder().search("   ", "en") == []
    assert nominatim.requests == []


def test_no_match_returns_empty_list() -> None:
    nominatim = FakeNominatim(lambda: httpx2.Response(200, json=[]))

    assert nominatim.create_geocoder().search("Nowhere", "en") == []


@pytest.mark.parametrize(
    "bad_answer",
    [
        {"error": "unexpected"},
        [{"display_name": "Stonefield"}],
        [{**STONEFIELD_JSON, "boundingbox": ["1.5", "1.0", "10.0", "10.5"]}],
    ],
)
def test_unusable_answer_raises_geocoding_error(bad_answer: object) -> None:
    nominatim = FakeNominatim(lambda: httpx2.Response(200, json=bad_answer))

    with pytest.raises(GeocodingError):
        nominatim.create_geocoder().search("Stonefield", "en")


def test_failure_is_reported_and_not_cached(nominatim: FakeNominatim) -> None:
    def fail_without_internet() -> httpx2.Response:
        raise httpx2.ConnectError("no internet")

    working_answer = nominatim.answer
    geocoder = nominatim.create_geocoder()

    nominatim.answer = fail_without_internet
    with pytest.raises(GeocodingError):
        geocoder.search("Stonefield", "en")
    nominatim.answer = lambda: httpx2.Response(503)
    with pytest.raises(GeocodingError):
        geocoder.search("Stonefield", "en")

    nominatim.answer = working_answer
    assert geocoder.search("Stonefield", "en") == [STONEFIELD]
