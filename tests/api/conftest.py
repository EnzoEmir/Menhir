from collections.abc import Iterator
from pathlib import Path

import httpx2
import pytest
from fastapi.testclient import TestClient

from menhir.api.app import create_app
from menhir.core.app_directories import AppDirectories
from menhir.core.http_client import create_http_client
from tests.fakes import FakeMapBuild, answer_city_search


@pytest.fixture
def directories(tmp_path: Path) -> AppDirectories:
    return AppDirectories(root=tmp_path)


@pytest.fixture
def map_build(monkeypatch: pytest.MonkeyPatch) -> Iterator[FakeMapBuild]:
    fake_build = FakeMapBuild()
    fake_build.replace_real_one(monkeypatch)
    yield fake_build
    fake_build.finish()


@pytest.fixture
def client(directories: AppDirectories, map_build: FakeMapBuild) -> Iterator[TestClient]:
    http_client = create_http_client(httpx2.MockTransport(answer_city_search))
    app = create_app(directories, http_client=http_client)
    with TestClient(app, base_url="http://127.0.0.1") as client:
        yield client
