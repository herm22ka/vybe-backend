import secrets
from typing import List

from fastapi import APIRouter, HTTPException, Header
from pydantic import BaseModel

from app.config import settings
from app.services.spotify_service import SpotifyService

router = APIRouter()
spotify = SpotifyService()

# In-memory state store for PKCE (use Redis in production)
_state_store: dict[str, str] = {}


class PlaylistCreateRequest(BaseModel):
    name: str
    description: str = ""
    is_public: bool = True
    track_uris: List[str] = []


@router.get("/auth/url")
async def get_auth_url():
    """Generate Spotify OAuth authorization URL with PKCE."""
    state = secrets.token_urlsafe(32)
    code_verifier = secrets.token_urlsafe(64)
    _state_store[state] = code_verifier

    url = spotify.build_auth_url(state, code_verifier)
    return {"url": url}


@router.get("/auth/callback")
async def auth_callback(code: str, state: str):
    """Handle Spotify OAuth callback."""
    code_verifier = _state_store.pop(state, None)
    if not code_verifier:
        raise HTTPException(status_code=400, detail="Invalid state parameter")

    tokens = await spotify.exchange_code(code, code_verifier)
    # In production, store tokens server-side and return a session token
    return tokens


@router.post("/auth/refresh")
async def refresh_token(refresh_token: str):
    """Refresh an expired Spotify access token."""
    tokens = await spotify.refresh_access_token(refresh_token)
    return tokens


@router.get("/search")
async def search(q: str, limit: int = 20):
    """Search Spotify tracks using client credentials (no user login required)."""
    try:
        token = await spotify.get_client_token()
        results = await spotify.search_tracks(q, token, limit)
        return results
    except Exception as e:
        raise HTTPException(status_code=502, detail=f"Spotify search error: {e}")


@router.get("/track/{spotify_id}")
async def get_track(spotify_id: str):
    """Get track metadata from Spotify."""
    # TODO: implement full track endpoint
    return {"id": spotify_id}


@router.post("/playlist")
async def create_playlist(
    request: PlaylistCreateRequest,
    authorization: str = Header(..., description="Bearer <spotify_access_token>"),
):
    """Create a Spotify playlist and optionally add tracks. Requires user OAuth token."""
    if not authorization.startswith("Bearer "):
        raise HTTPException(status_code=401, detail="Invalid Authorization header")

    access_token = authorization.removeprefix("Bearer ").strip()

    try:
        user = await spotify.get_current_user(access_token)
        user_id = user["id"]
    except Exception as e:
        raise HTTPException(status_code=401, detail=f"Failed to get user profile: {e}")

    try:
        playlist = await spotify.create_playlist(
            user_id=user_id,
            name=request.name,
            description=request.description,
            is_public=request.is_public,
            access_token=access_token,
        )
    except Exception as e:
        raise HTTPException(status_code=502, detail=f"Failed to create playlist: {e}")

    if request.track_uris:
        try:
            await spotify.add_tracks_to_playlist(
                playlist_id=playlist["id"],
                uris=request.track_uris,
                access_token=access_token,
            )
        except Exception as e:
            raise HTTPException(
                status_code=502,
                detail=f"Playlist created but failed to add tracks: {e}",
            )

    return {
        "playlist_id": playlist["id"],
        "external_url": playlist.get("external_urls", {}).get("spotify"),
        "name": playlist["name"],
        "tracks_added": len(request.track_uris),
    }
