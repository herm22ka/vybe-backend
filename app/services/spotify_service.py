import base64
import hashlib
import time
from typing import Dict, List, Optional

import httpx

from app.config import settings

SPOTIFY_AUTH_URL = "https://accounts.spotify.com/authorize"
SPOTIFY_TOKEN_URL = "https://accounts.spotify.com/api/token"
SPOTIFY_API_BASE = "https://api.spotify.com/v1"

SCOPES = [
    "streaming",
    "user-read-email",
    "user-read-private",
    "user-library-read",
    "user-library-modify",
    "playlist-modify-public",
    "playlist-modify-private",
]


class SpotifyService:
    def __init__(self):
        self._client_token: Optional[str] = None
        self._client_token_expires_at: float = 0
    def build_auth_url(self, state: str, code_verifier: str) -> str:
        code_challenge = (
            base64.urlsafe_b64encode(
                hashlib.sha256(code_verifier.encode()).digest()
            )
            .rstrip(b"=")
            .decode()
        )

        params = {
            "client_id": settings.spotify_client_id,
            "response_type": "code",
            "redirect_uri": settings.spotify_redirect_uri,
            "state": state,
            "scope": " ".join(SCOPES),
            "code_challenge_method": "S256",
            "code_challenge": code_challenge,
        }

        query = "&".join(f"{k}={v}" for k, v in params.items())
        return f"{SPOTIFY_AUTH_URL}?{query}"

    async def exchange_code(
        self, code: str, code_verifier: str
    ) -> dict:
        async with httpx.AsyncClient() as client:
            response = await client.post(
                SPOTIFY_TOKEN_URL,
                data={
                    "client_id": settings.spotify_client_id,
                    "grant_type": "authorization_code",
                    "code": code,
                    "redirect_uri": settings.spotify_redirect_uri,
                    "code_verifier": code_verifier,
                },
            )
            response.raise_for_status()
            return response.json()

    async def refresh_access_token(self, refresh_token: str) -> dict:
        async with httpx.AsyncClient() as client:
            response = await client.post(
                SPOTIFY_TOKEN_URL,
                data={
                    "client_id": settings.spotify_client_id,
                    "grant_type": "refresh_token",
                    "refresh_token": refresh_token,
                },
            )
            response.raise_for_status()
            return response.json()

    async def search_tracks(
        self, query: str, access_token: str, limit: int = 20
    ) -> dict:
        async with httpx.AsyncClient() as client:
            response = await client.get(
                f"{SPOTIFY_API_BASE}/search",
                params={"q": query, "type": "track", "limit": limit},
                headers={"Authorization": f"Bearer {access_token}"},
            )
            response.raise_for_status()
            return response.json()

    async def get_audio_features(
        self, track_id: str, access_token: str
    ) -> dict:
        async with httpx.AsyncClient() as client:
            response = await client.get(
                f"{SPOTIFY_API_BASE}/audio-features/{track_id}",
                headers={"Authorization": f"Bearer {access_token}"},
            )
            response.raise_for_status()
            return response.json()

    async def get_audio_analysis(
        self, track_id: str, access_token: str
    ) -> dict:
        async with httpx.AsyncClient() as client:
            response = await client.get(
                f"{SPOTIFY_API_BASE}/audio-analysis/{track_id}",
                headers={"Authorization": f"Bearer {access_token}"},
            )
            response.raise_for_status()
            return response.json()

    async def get_client_token(self) -> str:
        """Get a client credentials token for non-user API calls (search, recommendations)."""
        if self._client_token and time.time() < self._client_token_expires_at:
            return self._client_token

        credentials = f"{settings.spotify_client_id}:{settings.spotify_client_secret}"
        encoded = base64.b64encode(credentials.encode()).decode()

        async with httpx.AsyncClient() as client:
            response = await client.post(
                SPOTIFY_TOKEN_URL,
                data={"grant_type": "client_credentials"},
                headers={"Authorization": f"Basic {encoded}"},
            )
            response.raise_for_status()
            data = response.json()

        self._client_token = data["access_token"]
        self._client_token_expires_at = time.time() + data.get("expires_in", 3600) - 60
        return self._client_token

    async def get_recommendations(
        self,
        seed_genres: List[str],
        target_energy: float,
        target_valence: float,
        limit: int = 20,
        access_token: Optional[str] = None,
    ) -> dict:
        """Get track recommendations from Spotify based on seed genres and audio targets."""
        if access_token is None:
            access_token = await self.get_client_token()

        params = {
            "seed_genres": ",".join(seed_genres),
            "target_energy": target_energy,
            "target_valence": target_valence,
            "limit": limit,
        }
        async with httpx.AsyncClient() as client:
            response = await client.get(
                f"{SPOTIFY_API_BASE}/recommendations",
                params=params,
                headers={"Authorization": f"Bearer {access_token}"},
            )
            response.raise_for_status()
            return response.json()

    async def get_current_user(self, access_token: str) -> dict:
        """Get the current user's Spotify profile."""
        async with httpx.AsyncClient() as client:
            response = await client.get(
                f"{SPOTIFY_API_BASE}/me",
                headers={"Authorization": f"Bearer {access_token}"},
            )
            response.raise_for_status()
            return response.json()

    async def create_playlist(
        self,
        user_id: str,
        name: str,
        description: str = "",
        is_public: bool = True,
        access_token: str = "",
    ) -> dict:
        """Create a new playlist for a user."""
        async with httpx.AsyncClient() as client:
            response = await client.post(
                f"{SPOTIFY_API_BASE}/users/{user_id}/playlists",
                json={
                    "name": name,
                    "description": description,
                    "public": is_public,
                },
                headers={"Authorization": f"Bearer {access_token}"},
            )
            response.raise_for_status()
            return response.json()

    async def add_tracks_to_playlist(
        self,
        playlist_id: str,
        uris: List[str],
        access_token: str = "",
    ) -> dict:
        """Add tracks to a playlist."""
        async with httpx.AsyncClient() as client:
            response = await client.post(
                f"{SPOTIFY_API_BASE}/playlists/{playlist_id}/tracks",
                json={"uris": uris},
                headers={"Authorization": f"Bearer {access_token}"},
            )
            response.raise_for_status()
            return response.json()
