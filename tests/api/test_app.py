from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from menhir.api import server
from menhir.api.app import create_app
from menhir.core.app_directories import AppDirectories


@pytest.fixture
def client(tmp_path: Path) -> TestClient:
    return TestClient(create_app(AppDirectories(root=tmp_path)), base_url="http://127.0.0.1")


def test_interface_is_served(client: TestClient) -> None:
    page = client.get("/")

    assert page.status_code == 200
    assert "<title>Menhir</title>" in page.text


@pytest.mark.parametrize(
    ("path", "content_type"),
    [
        ("/static/css/app.css", "text/css"),
        ("/static/js/app.js", "text/javascript"),
        ("/static/vendor/maplibre-gl-6.23.0/maplibre-gl.mjs", "text/javascript"),
    ],
)
def test_files_have_the_type_that_browsers_require(
    client: TestClient, path: str, content_type: str
) -> None:
    assert client.get(path).headers["Content-Type"].startswith(content_type)


def test_remote_resources_are_blocked(client: TestClient) -> None:
    content_security_policy = client.get("/").headers["Content-Security-Policy"]

    assert "default-src 'self'" in content_security_policy
    assert "http" not in content_security_policy


def test_requests_through_other_domains_are_refused(client: TestClient) -> None:
    response = client.get("/", headers={"Host": "attacker.example"})

    assert response.status_code == 400


@pytest.mark.parametrize("path", ["/docs", "/redoc", "/openapi.json", "/../api/app.py"])
def test_nothing_else_is_exposed(client: TestClient, path: str) -> None:
    assert client.get(path).status_code == 404


def test_server_only_listens_on_this_computer(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    run_options: dict[str, object] = {}
    monkeypatch.setattr(server, "AppDirectories", lambda: AppDirectories(root=tmp_path))
    monkeypatch.setattr(server.uvicorn, "run", lambda app, **options: run_options.update(options))

    server.main()

    assert run_options["host"] == "127.0.0.1"
