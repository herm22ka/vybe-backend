"""Integration tests for /api/arc endpoints.

External Spotify HTTP is mocked with respx; no real network calls are made.
The arc router doesn't touch the database in unit-mode so we use `unit_client`
(no Docker required); DB-backed tests live in `test_db_models.py`.
"""
from __future__ import annotations

import pytest
import respx


class TestSearchByArc:
    async def test_rising_arc_returns_ascent_with_theme(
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
                "limit": 5,
            },
        )
        assert response.status_code == 200
        body = response.json()
        assert body["arc_label"] == "Ascent"
        assert body["emoji"]
        assert body["color_start"].startswith("#")
        assert body["color_end"].startswith("#")
        assert 0.0 <= body["target_energy"] <= 1.0
        assert 0.0 <= body["target_valence"] <= 1.0
        assert len(body["results"]) >= 1

    async def test_recommendations_called_with_audio_targets(
        self, unit_client, respx_spotify, respx_spotify_auth
    ):
        """The arc's energy + valence must reach Spotify's /recommendations."""
        await unit_client.post(
            "/api/arc/search",
            json={
                "arc_points": [
                    {"x": 0.0, "y": 0.1},
                    {"x": 0.5, "y": 0.5},
                    {"x": 1.0, "y": 0.9},
                ],
                "limit": 5,
            },
        )
        # Route index 3 is /v1/recommendations in conftest.respx_spotify
        rec_route = respx_spotify.routes[3]
        assert rec_route.call_count == 1
        params = rec_route.calls.last.request.url.params
        assert 0.0 <= float(params["target_energy"]) <= 1.0
        assert 0.0 <= float(params["target_valence"]) <= 1.0
        assert "seed_genres" in params

    async def test_different_arcs_produce_different_targets(
        self, unit_client, respx_spotify, respx_spotify_auth
    ):
        """Moving the arc up/down must change the audio targets sent to Spotify."""
        await unit_client.post(
            "/api/arc/search",
            json={"arc_points": [{"x": 0, "y": 0.1}, {"x": 1, "y": 0.1}]},
        )
        low = respx_spotify.routes[3].calls.last.request.url.params["target_energy"]

        await unit_client.post(
            "/api/arc/search",
            json={"arc_points": [{"x": 0, "y": 0.9}, {"x": 1, "y": 0.9}]},
        )
        high = respx_spotify.routes[3].calls.last.request.url.params["target_energy"]

        assert float(low) != float(high)
        assert float(high) > float(low)

    async def test_custom_seed_genres_are_forwarded(
        self, unit_client, respx_spotify, respx_spotify_auth
    ):
        await unit_client.post(
            "/api/arc/search",
            json={
                "arc_points": [{"x": 0, "y": 0.5}, {"x": 1, "y": 0.5}],
                "seed_genres": ["jazz", "blues"],
            },
        )
        params = respx_spotify.routes[3].calls.last.request.url.params
        assert params["seed_genres"] == "jazz,blues"

    async def test_empty_arc_points_returns_400(self, unit_client):
        response = await unit_client.post("/api/arc/search", json={"arc_points": []})
        assert response.status_code == 400
        assert "required" in response.json()["detail"].lower()

    async def test_spotify_5xx_is_translated_to_502(
        self, unit_client, respx_spotify_auth
    ):
        with respx.mock(base_url="https://api.spotify.com") as mock:
            mock.get("/v1/recommendations").respond(500, json={"error": "boom"})
            mock.get("/v1/search").respond(500, json={"error": "boom"})
            response = await unit_client.post(
                "/api/arc/search",
                json={"arc_points": [{"x": 0, "y": 0.5}]},
            )
        assert response.status_code == 502

    async def test_recommendations_404_falls_back_to_search(
        self, unit_client, respx_spotify_auth, spotify_fixtures
    ):
        """If /recommendations is unavailable (common on new Spotify apps),
        /search is used transparently and the response still succeeds."""
        with respx.mock(base_url="https://api.spotify.com") as mock:
            mock.get("/v1/recommendations").respond(
                404, json={"error": "not_found"}
            )
            search_route = mock.get("/v1/search").respond(
                200, json=spotify_fixtures["search_tracks"]
            )
            response = await unit_client.post(
                "/api/arc/search",
                json={"arc_points": [{"x": 0, "y": 0.5}, {"x": 1, "y": 0.5}]},
            )
        assert response.status_code == 200
        assert search_route.call_count == 1
        assert len(response.json()["results"]) >= 1

    async def test_missing_optional_fields_do_not_crash_mapping(
        self, unit_client, respx_spotify_auth
    ):
        """Tracks without album, artists, duration, or preview_url must still
        render cleanly."""
        skinny = {
            "tracks": [
                {"id": "x1", "name": "Bare Minimum", "artists": [], "album": {}}
            ]
        }
        with respx.mock(base_url="https://api.spotify.com") as mock:
            mock.get("/v1/recommendations").respond(200, json={"tracks": skinny["tracks"]})
            response = await unit_client.post(
                "/api/arc/search",
                json={"arc_points": [{"x": 0, "y": 0.5}]},
            )
        assert response.status_code == 200
        track = response.json()["results"][0]
        assert track["spotify_id"] == "x1"
        assert track["title"] == "Bare Minimum"
        assert track["album"] is None
        assert track["album_art_url"] is None
        assert track["preview_url"] is None

    async def test_malformed_tracks_are_skipped(
        self, unit_client, respx_spotify_auth
    ):
        """Tracks without an id or name are silently dropped, not crash-causing."""
        payload = {
            "tracks": [
                {"name": "Orphan"},  # no id
                {"id": "valid", "name": "Valid", "artists": [], "album": {}},
            ]
        }
        with respx.mock(base_url="https://api.spotify.com") as mock:
            mock.get("/v1/recommendations").respond(200, json=payload)
            response = await unit_client.post(
                "/api/arc/search",
                json={"arc_points": [{"x": 0, "y": 0.5}]},
            )
        assert response.status_code == 200
        assert [t["spotify_id"] for t in response.json()["results"]] == ["valid"]


class TestSearchByMood:
    async def test_ascent_label_and_theme(self, unit_client, respx_spotify, respx_spotify_auth):
        response = await unit_client.post(
            "/api/arc/search/mood",
            json={"start_mood": "peaceful", "end_mood": "euphoric"},
        )
        assert response.status_code == 200
        body = response.json()
        assert body["arc_label"] == "Ascent"
        assert body["emoji"]
        assert body["color_start"]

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
        assert body["color_start"]
        call = respx_spotify.routes[0].calls.last.request
        assert call.url.params["q"] == "rainy afternoon"


class TestPresets:
    async def test_list_presets_returns_curated_catalog(self, unit_client):
        response = await unit_client.get("/api/arc/presets")
        assert response.status_code == 200
        body = response.json()
        assert len(body) >= 5
        slugs = [p["slug"] for p in body]
        assert "sunrise" in slugs
        assert "heartbreak" in slugs
        # Sorted by sort_order ascending
        orders = [p["sort_order"] for p in body]
        assert orders == sorted(orders)

    async def test_preset_has_full_metadata(self, unit_client):
        response = await unit_client.get("/api/arc/presets")
        sunrise = next(p for p in response.json() if p["slug"] == "sunrise")
        assert sunrise["emoji"]
        assert sunrise["color_start"].startswith("#")
        assert sunrise["color_end"].startswith("#")
        assert len(sunrise["arc_points"]) >= 2
        assert sunrise["arc_label"] in {"Ascent", "Descent", "Catharsis", "Meditation", "Journey"}

    async def test_get_preset_by_slug(self, unit_client):
        response = await unit_client.get("/api/arc/presets/sunrise")
        assert response.status_code == 200
        assert response.json()["slug"] == "sunrise"

    async def test_unknown_preset_returns_404(self, unit_client):
        response = await unit_client.get("/api/arc/presets/does-not-exist")
        assert response.status_code == 404
