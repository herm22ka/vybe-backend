"""Integration tests for /api/spotify endpoints."""
from __future__ import annotations

import pytest

pytestmark = pytest.mark.integration


class TestAuthUrl:
    async def test_returns_url_and_stores_state(self, unit_client):
        from app.routers import spotify as spotify_router

        before = len(spotify_router._state_store)
        response = await unit_client.get("/api/spotify/auth/url")
        assert response.status_code == 200
        url = response.json()["url"]
        assert url.startswith("https://accounts.spotify.com/authorize?")
        assert "code_challenge=" in url
        assert len(spotify_router._state_store) == before + 1

    async def test_concurrent_calls_produce_distinct_states(self, unit_client):
        r1 = await unit_client.get("/api/spotify/auth/url")
        r2 = await unit_client.get("/api/spotify/auth/url")
        assert r1.json()["url"] != r2.json()["url"]


class TestAuthCallback:
    async def test_valid_state_exchanges_code(
        self, unit_client, respx_spotify_auth, spotify_fixtures
    ):
        from app.routers import spotify as spotify_router

        state = "state-123"
        spotify_router._state_store[state] = "verifier-456"
        response = await unit_client.get(
            "/api/spotify/auth/callback",
            params={"code": "auth-code", "state": state},
        )
        assert response.status_code == 200
        assert response.json() == spotify_fixtures["user_token"]
        # State is consumed on success
        assert state not in spotify_router._state_store

    async def test_invalid_state_returns_400(self, unit_client):
        response = await unit_client.get(
            "/api/spotify/auth/callback",
            params={"code": "x", "state": "unknown-state"},
        )
        assert response.status_code == 400
        assert response.json()["detail"] == "Invalid state parameter"


class TestRefreshToken:
    async def test_happy_path(self, unit_client, respx_spotify_auth, spotify_fixtures):
        response = await unit_client.post(
            "/api/spotify/auth/refresh",
            params={"refresh_token": "old"},
        )
        assert response.status_code == 200
        assert response.json() == spotify_fixtures["refreshed_token"]


class TestClientSearch:
    async def test_search_returns_spotify_payload(
        self, unit_client, respx_spotify, respx_spotify_auth, spotify_fixtures
    ):
        response = await unit_client.get("/api/spotify/search", params={"q": "hello"})
        assert response.status_code == 200
        assert response.json() == spotify_fixtures["search_tracks"]


class TestCreatePlaylist:
    async def test_missing_bearer_returns_401(self, unit_client):
        response = await unit_client.post(
            "/api/spotify/playlist",
            json={"name": "x"},
            headers={"Authorization": "NotBearer abc"},
        )
        assert response.status_code == 401
        assert "Invalid Authorization" in response.json()["detail"]

    async def test_missing_authorization_header_returns_422(self, unit_client):
        # Header is required=... so FastAPI returns 422 when absent
        response = await unit_client.post("/api/spotify/playlist", json={"name": "x"})
        assert response.status_code == 422

    async def test_happy_path_creates_and_adds_tracks(
        self, unit_client, respx_spotify, respx_spotify_auth
    ):
        response = await unit_client.post(
            "/api/spotify/playlist",
            json={"name": "My Arc", "track_uris": ["spotify:track:1", "spotify:track:2"]},
            headers={"Authorization": "Bearer user-token"},
        )
        assert response.status_code == 200
        body = response.json()
        assert body["playlist_id"] == "playlist-abc"
        assert body["tracks_added"] == 2
        # /v1/me, /v1/users/{id}/playlists, /v1/playlists/{id}/tracks
        assert respx_spotify.routes[4].call_count == 1  # /v1/me
        assert respx_spotify.routes[5].call_count == 1  # create playlist
        assert respx_spotify.routes[6].call_count == 1  # add tracks

    async def test_user_fetch_failure_returns_401(self, unit_client):
        import respx

        with respx.mock(base_url="https://api.spotify.com") as mock:
            mock.get("/v1/me").respond(401, json={"error": "invalid_token"})
            response = await unit_client.post(
                "/api/spotify/playlist",
                json={"name": "My Arc"},
                headers={"Authorization": "Bearer bad-token"},
            )
        assert response.status_code == 401

    async def test_no_tracks_skips_add_tracks_call(
        self, unit_client, respx_spotify, respx_spotify_auth
    ):
        await unit_client.post(
            "/api/spotify/playlist",
            json={"name": "Empty"},
            headers={"Authorization": "Bearer user-token"},
        )
        assert respx_spotify.routes[6].call_count == 0


async def test_get_track_stub(unit_client):
    response = await unit_client.get("/api/spotify/track/abc")
    assert response.status_code == 200
    assert response.json() == {"id": "abc"}
