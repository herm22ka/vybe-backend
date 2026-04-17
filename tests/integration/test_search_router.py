"""Integration tests for /api/search stubs."""
from __future__ import annotations


async def test_search_tracks_stub(unit_client):
    response = await unit_client.get("/api/search/tracks", params={"q": "hello"})
    assert response.status_code == 200
    assert response.json() == {"query": "hello", "tracks": []}
