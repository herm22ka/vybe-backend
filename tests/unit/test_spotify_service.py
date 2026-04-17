"""Unit tests for app.services.spotify_service.SpotifyService.

External HTTP is mocked via respx. We assert URL, method, body, and headers
on outbound calls and the shape of parsed responses.
"""
from __future__ import annotations

import base64
import hashlib
from urllib.parse import parse_qs, urlparse

import httpx
import pytest
import respx
from freezegun import freeze_time

from app.services.spotify_service import (
    SPOTIFY_API_BASE,
    SPOTIFY_AUTH_URL,
    SPOTIFY_TOKEN_URL,
    SCOPES,
    SpotifyService,
)


class TestBuildAuthUrl:
    def test_pkce_challenge_matches_rfc7636(self, fresh_spotify_service):
        verifier = "test-verifier-abc-123"
        url = fresh_spotify_service.build_auth_url(state="st-1", code_verifier=verifier)

        parsed = urlparse(url)
        assert f"{parsed.scheme}://{parsed.netloc}{parsed.path}" == SPOTIFY_AUTH_URL
        qs = parse_qs(parsed.query)

        expected = (
            base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest())
            .rstrip(b"=")
            .decode()
        )
        assert qs["code_challenge"][0] == expected
        assert qs["code_challenge_method"][0] == "S256"
        assert qs["state"][0] == "st-1"
        assert qs["response_type"][0] == "code"
        assert qs["client_id"][0] == "test-client-id"

    def test_all_scopes_joined_with_spaces(self, fresh_spotify_service):
        url = fresh_spotify_service.build_auth_url(state="s", code_verifier="v")
        # Manual scope join since quote is not used (scope contains %20 via build when URL-encoded)
        for scope in SCOPES:
            assert scope in url


class TestExchangeCode:
    async def test_happy_path(self, fresh_spotify_service, respx_spotify_auth, spotify_fixtures):
        tokens = await fresh_spotify_service.exchange_code(code="c", code_verifier="v")
        assert tokens == spotify_fixtures["user_token"]
        route = respx_spotify_auth.routes[0]
        assert route.called
        last = route.calls.last.request
        body = dict(x.split("=", 1) for x in last.content.decode().split("&"))
        assert body["grant_type"] == "authorization_code"
        assert body["code"] == "c"
        assert body["code_verifier"] == "v"
        assert body["client_id"] == "test-client-id"

    async def test_http_error_raises(self, fresh_spotify_service):
        with respx.mock(base_url="https://accounts.spotify.com") as mock:
            mock.post("/api/token").respond(400, json={"error": "invalid_grant"})
            with pytest.raises(httpx.HTTPStatusError):
                await fresh_spotify_service.exchange_code("c", "v")


class TestRefreshAccessToken:
    async def test_happy_path(self, fresh_spotify_service, respx_spotify_auth, spotify_fixtures):
        tokens = await fresh_spotify_service.refresh_access_token("old-refresh")
        assert tokens == spotify_fixtures["refreshed_token"]
        body = dict(
            x.split("=", 1)
            for x in respx_spotify_auth.routes[0].calls.last.request.content.decode().split("&")
        )
        assert body["grant_type"] == "refresh_token"
        assert body["refresh_token"] == "old-refresh"


class TestGetClientToken:
    async def test_fetches_on_first_call(
        self, fresh_spotify_service, respx_spotify_auth, spotify_fixtures
    ):
        token = await fresh_spotify_service.get_client_token()
        assert token == spotify_fixtures["client_credentials_token"]["access_token"]
        # Authorization: Basic base64(client_id:client_secret)
        call = respx_spotify_auth.routes[0].calls.last.request
        expected_basic = base64.b64encode(b"test-client-id:test-client-secret").decode()
        assert call.headers["authorization"] == f"Basic {expected_basic}"

    async def test_caches_within_ttl(self, fresh_spotify_service, respx_spotify_auth):
        with freeze_time("2026-01-01 00:00:00"):
            t1 = await fresh_spotify_service.get_client_token()
        with freeze_time("2026-01-01 00:30:00"):
            t2 = await fresh_spotify_service.get_client_token()
        assert t1 == t2
        assert respx_spotify_auth.routes[0].call_count == 1

    async def test_refreshes_after_expiry(self, fresh_spotify_service, respx_spotify_auth):
        with freeze_time("2026-01-01 00:00:00"):
            await fresh_spotify_service.get_client_token()
        # expires_in=3600, 60s safety margin -> re-fetch after 3540s
        with freeze_time("2026-01-01 01:00:00"):
            await fresh_spotify_service.get_client_token()
        assert respx_spotify_auth.routes[0].call_count == 2


class TestApiMethods:
    async def test_search_tracks_sends_auth_and_params(
        self, fresh_spotify_service, respx_spotify, spotify_fixtures
    ):
        result = await fresh_spotify_service.search_tracks("query", "tok", limit=5)
        assert result == spotify_fixtures["search_tracks"]
        call = respx_spotify.routes[0].calls.last.request
        assert call.headers["authorization"] == "Bearer tok"
        assert call.url.params["q"] == "query"
        assert call.url.params["type"] == "track"
        assert call.url.params["limit"] == "5"

    async def test_get_audio_features(self, fresh_spotify_service, respx_spotify):
        result = await fresh_spotify_service.get_audio_features("track1", "tok")
        assert result["energy"] == 0.72
        call = respx_spotify.routes[1].calls.last.request
        assert str(call.url).endswith("/v1/audio-features/track1")

    async def test_get_audio_analysis(self, fresh_spotify_service, respx_spotify):
        await fresh_spotify_service.get_audio_analysis("track1", "tok")
        call = respx_spotify.routes[2].calls.last.request
        assert str(call.url).endswith("/v1/audio-analysis/track1")

    async def test_get_recommendations_serializes_seed_genres(
        self, fresh_spotify_service, respx_spotify
    ):
        result = await fresh_spotify_service.get_recommendations(
            seed_genres=["rock", "pop"],
            target_energy=0.8,
            target_valence=0.4,
            access_token="tok",
        )
        assert result["tracks"][0]["id"] == "rec1"
        call = respx_spotify.routes[3].calls.last.request
        assert call.url.params["seed_genres"] == "rock,pop"
        assert call.url.params["target_energy"] == "0.8"
        assert call.url.params["target_valence"] == "0.4"

    async def test_get_recommendations_fetches_client_token_when_missing(
        self, fresh_spotify_service, respx_spotify, respx_spotify_auth
    ):
        await fresh_spotify_service.get_recommendations(
            seed_genres=["jazz"], target_energy=0.5, target_valence=0.5
        )
        # One call to the token endpoint to bootstrap client creds
        assert respx_spotify_auth.routes[0].call_count == 1

    async def test_get_current_user(self, fresh_spotify_service, respx_spotify, spotify_fixtures):
        user = await fresh_spotify_service.get_current_user("tok")
        assert user == spotify_fixtures["current_user"]

    async def test_create_playlist_posts_json(self, fresh_spotify_service, respx_spotify):
        result = await fresh_spotify_service.create_playlist(
            user_id="user-xyz",
            name="My Arc",
            description="desc",
            is_public=False,
            access_token="tok",
        )
        assert result["id"] == "playlist-abc"
        call = respx_spotify.routes[5].calls.last.request
        assert str(call.url).endswith("/v1/users/user-xyz/playlists")
        import json as _json

        body = _json.loads(call.content)
        assert body == {"name": "My Arc", "description": "desc", "public": False}

    async def test_add_tracks_to_playlist(self, fresh_spotify_service, respx_spotify):
        result = await fresh_spotify_service.add_tracks_to_playlist(
            playlist_id="playlist-abc",
            uris=["spotify:track:1", "spotify:track:2"],
            access_token="tok",
        )
        assert result["snapshot_id"] == "snap-123"
        call = respx_spotify.routes[6].calls.last.request
        assert str(call.url).endswith("/v1/playlists/playlist-abc/tracks")


class TestErrorPaths:
    async def test_401_bubbles_as_http_status_error(self, fresh_spotify_service):
        with respx.mock(base_url="https://api.spotify.com") as mock:
            mock.get("/v1/me").respond(401, json={"error": "invalid_token"})
            with pytest.raises(httpx.HTTPStatusError):
                await fresh_spotify_service.get_current_user("bad-token")

    async def test_429_bubbles_as_http_status_error(self, fresh_spotify_service):
        with respx.mock(base_url="https://api.spotify.com") as mock:
            mock.get("/v1/search").respond(429, json={"error": "rate_limited"})
            with pytest.raises(httpx.HTTPStatusError):
                await fresh_spotify_service.search_tracks("q", "tok")


def test_constants_do_not_drift():
    """Guard against accidental changes to the published OAuth endpoints."""
    assert SPOTIFY_AUTH_URL == "https://accounts.spotify.com/authorize"
    assert SPOTIFY_TOKEN_URL == "https://accounts.spotify.com/api/token"
    assert SPOTIFY_API_BASE == "https://api.spotify.com/v1"
