"""Integration tests for /api/arc endpoints.

External Spotify HTTP is mocked with respx; no real network calls are made.
The arc router doesn't touch the database so we use `unit_client` (no Docker
required); DB-backed tests live in `test_db_models.py`.
"""
from __future__ import annotations

import pytest


class TestSearchByArc:
    async def test_valid_arc_returns_results(self, unit_client, respx_spotify, respx_spotify_auth):
        response = await unit_client.post(
            "/api/arc/search",
            json={"arc_points": [{"x": 0, "y": 0.5}, {"x": 1, "y": 0.5}], "limit": 10},
        )
        assert response.status_code == 200
        body = response.json()
        assert body["arc_label"] == "custom"
        assert len(body["results"]) >= 1

    async def test_empty_arc_points_returns_400(self, unit_client):
        response = await unit_client.post("/api/arc/search", json={"arc_points": []})
        assert response.status_code == 400
        assert "required" in response.json()["detail"].lower()

    async def test_spotify_error_is_translated_to_502(
        self, unit_client, respx_spotify_auth
    ):
        import respx

        with respx.mock(base_url="https://api.spotify.com") as mock:
            mock.get("/v1/search").respond(500, json={"error": "boom"})
            response = await unit_client.post(
                "/api/arc/search",
                json={"arc_points": [{"x": 0, "y": 0.5}]},
            )
        assert response.status_code == 502

    @pytest.mark.parametrize(
        "arc,expected_terms",
        [
            ([{"x": 0, "y": 0.9}, {"x": 1, "y": 0.9}], "energetic"),
            ([{"x": 0, "y": 0.1}, {"x": 1, "y": 0.1}], "calm"),
        ],
    )
    async def test_query_branches_on_energy(
        self, unit_client, respx_spotify, respx_spotify_auth, arc, expected_terms
    ):
        response = await unit_client.post("/api/arc/search", json={"arc_points": arc})
        assert response.status_code == 200
        call = respx_spotify.routes[0].calls.last.request
        assert expected_terms in call.url.params["q"]


class TestSearchByMood:
    async def test_ascent_label(self, unit_client, respx_spotify, respx_spotify_auth):
        response = await unit_client.post(
            "/api/arc/search/mood",
            json={"start_mood": "peaceful", "end_mood": "euphoric"},
        )
        assert response.status_code == 200
        body = response.json()
        assert body["arc_label"] == "Ascent"

    async def test_descent_label(self, unit_client, respx_spotify, respx_spotify_auth):
        response = await unit_client.post(
            "/api/arc/search/mood",
            json={"start_mood": "euphoric", "end_mood": "peaceful"},
        )
        assert response.json()["arc_label"] == "Descent"

    async def test_catharsis_label(self, unit_client, respx_spotify, respx_spotify_auth):
        response = await unit_client.post(
            "/api/arc/search/mood",
            json={"start_mood": "joyful", "end_mood": "euphoric"},
        )
        assert response.json()["arc_label"] == "Catharsis"

    async def test_meditation_label(self, unit_client, respx_spotify, respx_spotify_auth):
        response = await unit_client.post(
            "/api/arc/search/mood",
            json={"start_mood": "peaceful", "end_mood": "melancholy"},
        )
        assert response.json()["arc_label"] == "Meditation"

    async def test_journey_label(self, unit_client, respx_spotify, respx_spotify_auth):
        response = await unit_client.post(
            "/api/arc/search/mood",
            json={"start_mood": "hopeful", "end_mood": "bittersweet"},
        )
        assert response.json()["arc_label"] == "Journey"

    async def test_genre_included_in_query(self, unit_client, respx_spotify, respx_spotify_auth):
        await unit_client.post(
            "/api/arc/search/mood",
            json={"start_mood": "peaceful", "end_mood": "euphoric", "genre": "indie"},
        )
        call = respx_spotify.routes[0].calls.last.request
        assert "indie" in call.url.params["q"]


class TestSearchByText:
    async def test_passes_query_through(self, unit_client, respx_spotify, respx_spotify_auth):
        response = await unit_client.post(
            "/api/arc/search/text",
            json={"query": "rainy afternoon"},
        )
        assert response.status_code == 200
        body = response.json()
        assert body["arc_label"] == "text-search"
        assert "rainy afternoon" in body["arc_description"]

        call = respx_spotify.routes[0].calls.last.request
        assert call.url.params["q"] == "rainy afternoon"


class TestPresets:
    async def test_list_presets_returns_list(self, unit_client):
        # Stub: currently returns []. Regression guard so new implementation surfaces.
        response = await unit_client.get("/api/arc/presets")
        assert response.status_code == 200
        assert response.json() == []

    async def test_get_preset_returns_stub(self, unit_client):
        response = await unit_client.get("/api/arc/presets/sunrise")
        assert response.status_code == 200
        assert response.json() == {"slug": "sunrise", "name": "Sunrise", "tracks": []}
