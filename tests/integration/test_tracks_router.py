"""Integration tests for /api/tracks stubs.

These tests document the current placeholder behavior. They should fail loudly
(prompting the test author to update them) when real implementations land.
"""
from __future__ import annotations


async def test_analyze_is_stub(unit_client):
    response = await unit_client.post("/api/tracks/analyze", params={"spotify_id": "abc"})
    assert response.status_code == 200
    assert response.json() == {"spotify_id": "abc", "status": "not_implemented"}


async def test_get_arc_is_stub(unit_client):
    response = await unit_client.get("/api/tracks/abc/arc")
    assert response.status_code == 200
    body = response.json()
    assert body["spotify_id"] == "abc"
    assert body["arc_points"] == []
    assert body["arc_label"] is None
