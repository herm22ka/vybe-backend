"""End-to-end happy path through the primary search journeys.

Postgres is real (via testcontainers). Spotify + Claude are mocked.
This test catches wiring regressions that unit tests don't — dependency
injection, middleware ordering, JSON serialization, etc.
"""
from __future__ import annotations

import pytest

pytestmark = [pytest.mark.integration, pytest.mark.e2e]


class TestArcSearchFlow:
    async def test_arc_search_primary_journey(
        self, unit_client, respx_spotify, respx_spotify_auth
    ):
        response = await unit_client.post(
            "/api/arc/search",
            json={
                "arc_points": [
                    {"x": 0.0, "y": 0.1},
                    {"x": 0.5, "y": 0.5},
                    {"x": 1.0, "y": 0.9},
                ],
                "limit": 10,
            },
        )
        assert response.status_code == 200
        body = response.json()
        assert len(body["results"]) >= 1
        # Results must be ordered by match_score descending
        scores = [r["match_score"] for r in body["results"]]
        assert scores == sorted(scores, reverse=True)

        # Exactly one client-credentials token call + one search call
        assert respx_spotify_auth.routes[0].call_count == 1
        assert respx_spotify.routes[0].call_count == 1

    async def test_mood_search_primary_journey(
        self, unit_client, respx_spotify, respx_spotify_auth
    ):
        response = await unit_client.post(
            "/api/arc/search/mood",
            json={"start_mood": "peaceful", "end_mood": "euphoric", "genre": "electronic"},
        )
        assert response.status_code == 200
        body = response.json()
        assert body["arc_label"] == "Ascent"
        assert "peaceful and serene" in body["arc_description"]
        assert "euphoric and ecstatic" in body["arc_description"]

        call = respx_spotify.routes[0].calls.last.request
        assert "electronic" in call.url.params["q"]

    async def test_text_search_primary_journey(
        self, unit_client, respx_spotify, respx_spotify_auth
    ):
        response = await unit_client.post(
            "/api/arc/search/text",
            json={"query": "moody autumn walk"},
        )
        assert response.status_code == 200
        body = response.json()
        assert body["arc_label"] == "text-search"
        call = respx_spotify.routes[0].calls.last.request
        assert call.url.params["q"] == "moody autumn walk"
