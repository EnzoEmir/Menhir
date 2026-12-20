from importlib.metadata import version

import httpx2

# OSM services block generic user agents, so every request must identify the app.
USER_AGENT = f"Menhir/{version('menhir')}"


def create_http_client(transport: httpx2.BaseTransport | None = None) -> httpx2.Client:
    """Create the client shared by all online steps. Tests pass a fake transport."""
    return httpx2.Client(
        headers={"User-Agent": USER_AGENT},
        timeout=httpx2.Timeout(30.0, connect=10.0),
        follow_redirects=True,
        transport=transport,
    )
