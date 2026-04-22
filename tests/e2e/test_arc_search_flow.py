"""End-to-end happy path through the primary search journeys.

Postgres is real (via testcontainers in integration mode); for this file we
use `unit_client` with a stubbed DB so the flow still exercises routing,
dependency injection, middleware, and JSON serialization.
"""
from __future__ import annotations

import pytest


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
        assert body["arc_label"] == "Ascent"
        assert body["emoji"]
        assert body["color_start"]
        assert body["color_end"]
        assert body["target_energy"] is not None
        assert body["target_valence"] is not None
        assert len(body["results"]) >= 1
        scores = [r["match_score"] for r in body["results"]]
        assert scores == sorted(scores, reverse=True)

        # One token call + one recommendations call (/v1/recommendations is route index 3)
        assert respx_spotify_auth.routes[0].call_count == 1
        assert respx_spotify.routes[3].call_count == 1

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

    async def test_preset_catalog_is_browsable(self, unit_client):
        response = await unit_client.get("/api/arc/presets")
        assert response.status_code == 200
        presets = response.json()
        assert len(presets) >= 5
        sunrise = next((p for p in presets if p["slug"] == "sunrise"), None)
        assert sunrise is not None
        # The frontend can hydrate straight into a preset card with no extra calls.
        assert sunrise["emoji"] and sunrise["color_start"] and sunrise["color_end"]
