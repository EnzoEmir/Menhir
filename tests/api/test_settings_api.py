from typing import Any

import pytest
from fastapi.testclient import TestClient

PORTUGUESE_WITHOUT_METRO = {
    "language": "pt-BR",
    "hidden_layer_groups": ["metro", "boundaries"],
    "print_style": "black_and_white",
    "print_format": "atlas",
}


def test_first_visit_starts_in_english_without_boundaries(client: TestClient) -> None:
    assert client.get("/api/settings").json() == {
        "language": "en",
        "hidden_layer_groups": ["boundaries"],
        "print_style": "ink_saving",
        "print_format": "wall_map",
    }


def test_saved_settings_are_kept(client: TestClient) -> None:
    client.put("/api/settings", json=PORTUGUESE_WITHOUT_METRO)

    assert client.get("/api/settings").json() == {
        "language": "pt-BR",
        "hidden_layer_groups": ["boundaries", "metro"],
        "print_style": "black_and_white",
        "print_format": "atlas",
    }


@pytest.mark.parametrize(
    "invalid_change",
    [
        {"language": "fr"},
        {"language": "../en"},
        {"hidden_layer_groups": ["<b>"]},
        {"print_style": "neon"},
        {"print_format": "poster"},
    ],
)
def test_invalid_settings_are_refused(client: TestClient, invalid_change: dict[str, Any]) -> None:
    response = client.put("/api/settings", json={**PORTUGUESE_WITHOUT_METRO, **invalid_change})

    assert response.status_code == 422
    assert client.get("/api/settings").json()["language"] == "en"
