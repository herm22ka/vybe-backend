"""Arc-based music discovery endpoints.

The /search endpoint is driven by Spotify's /recommendations engine using
target_energy + target_valence derived from the drawn arc. We fall back to
keyword search if /recommendations returns a non-success status (e.g., the
Spotify account's recommendations access is restricted).
"""
from __future__ import annotations

import logging
from typing import Dict, List, Optional, Tuple

import httpx
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession

from app.data.arc_presets import (
    PRESETS,
    arc_to_audio_targets,
    classify_arc_shape,
    default_seed_genres,
    get_preset,
    theme_for_shape,
)
from app.db.database import get_db
from app.models.arc import ArcPoint, ArcSearchRequest, MoodSearchRequest, TextSearchRequest
from app.models.search import (
    ArcSearchResponse,
    PresetResponse,
    TextSearchResponse,
    TrackResult,
)
from app.models.track import SearchHistory
from app.services.spotify_service import SpotifyService

logger = logging.getLogger(__name__)

router = APIRouter()
spotify = SpotifyService()

# Exposed for backwards compatibility with existing callers/tests that use
# the legacy shape classifier thresholds.
MOOD_DESCRIPTIONS = {
    "peaceful": "peaceful and serene",
    "melancholy": "melancholic and introspective",
    "tender": "tender and gentle",
    "nostalgic": "nostalgic and wistful",
    "hopeful": "hopeful and uplifting",
    "dreamy": "dreamy and ethereal",
    "confident": "confident and bold",
    "joyful": "joyful and bright",
    "powerful": "powerful and intense",
    "euphoric": "euphoric and ecstatic",
    "angry": "angry and aggressive",
    "chaotic": "chaotic and unpredictable",
    "dark": "dark and brooding",
    "bittersweet": "bittersweet and complex",
}

MOOD_SEARCH_TERMS = {
    "peaceful": "calm ambient peaceful",
    "melancholy": "sad melancholic slow",
    "tender": "gentle soft acoustic",
    "nostalgic": "nostalgic throwback classic",
    "hopeful": "uplifting hopeful inspiring",
    "dreamy": "dreamy ethereal atmospheric",
    "confident": "confident bold anthem",
    "joyful": "happy joyful upbeat",
    "powerful": "powerful epic intense",
    "euphoric": "euphoric energetic dance",
    "angry": "aggressive angry hard",
    "chaotic": "chaotic experimental intense",
    "dark": "dark moody brooding",
    "bittersweet": "bittersweet emotional indie",
}


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def arc_to_spotify_params(arc_points: List[ArcPoint]) -> Tuple[float, float]:
    """Thin wrapper preserved so existing imports keep working."""
    return arc_to_audio_targets(arc_points)


def build_mood_description(
    start_mood: str, end_mood: str, middle_mood: Optional[str] = None
) -> str:
    start_desc = MOOD_DESCRIPTIONS.get(start_mood, start_mood)
    end_desc = MOOD_DESCRIPTIONS.get(end_mood, end_mood)
    if middle_mood:
        mid_desc = MOOD_DESCRIPTIONS.get(middle_mood, middle_mood)
        return (
            f"Music that begins {start_desc}, transitions through {mid_desc}, "
            f"and resolves into {end_desc} heights"
        )
    return f"Music that begins {start_desc}, gradually building to {end_desc} heights"


def build_search_query(
    start_mood: str, end_mood: str, genre: Optional[str] = None
) -> str:
    start_terms = MOOD_SEARCH_TERMS.get(start_mood, start_mood)
    end_terms = MOOD_SEARCH_TERMS.get(end_mood, end_mood)
    start_word = start_terms.split()[0]
    end_word = end_terms.split()[0]
    query = f"{start_word} {end_word}"
    if genre and genre != "any":
        query = f"{query} {genre}"
    return query


def _score_track_by_audio_targets(
    track: Dict, target_energy: float, target_valence: float, position: int
) -> float:
    """Blend the Spotify ranking position with how close the track's audio
    features are to the target arc. Falls back to position-only if no audio
    features are present (they typically aren't on /recommendations items).
    """
    features = track.get("audio_features") or {}
    if "energy" in features and "valence" in features:
        dist = abs(features["energy"] - target_energy) + abs(
            features["valence"] - target_valence
        )
        # dist in [0, 2]; map to [0.6, 1.0]
        audio_component = max(0.6, 1.0 - dist / 2 * 0.4)
    else:
        audio_component = 0.85
    rank_component = max(0.5, 0.95 - position * 0.02)
    return round(min(1.0, (audio_component + rank_component) / 2 + 0.05), 2)


def spotify_tracks_to_results(
    tracks: List[Dict],
    match_base: float = 0.7,
    target_energy: Optional[float] = None,
    target_valence: Optional[float] = None,
) -> List[TrackResult]:
    """Map Spotify track objects to TrackResult. Resilient to missing fields."""
    results = []
    for i, track in enumerate(tracks):
        if not track or "id" not in track or "name" not in track:
            continue
        artists = ", ".join(
            a.get("name", "") for a in (track.get("artists") or []) if a.get("name")
        )
        album = track.get("album") or {}
        images = album.get("images") or []
        album_art = images[0]["url"] if images and "url" in images[0] else None
        external_urls = track.get("external_urls") or {}

        if target_energy is not None and target_valence is not None:
            score = _score_track_by_audio_targets(
                track, target_energy, target_valence, i
            )
        else:
            score = round(max(0.5, match_base + 0.25 - (i * 0.03)), 2)

        results.append(
            TrackResult(
                spotify_id=track["id"],
                title=track["name"],
                artist=artists,
                album=album.get("name"),
                album_art_url=album_art,
                preview_url=track.get("preview_url"),
                spotify_url=external_urls.get("spotify"),
                duration_ms=track.get("duration_ms") or 0,
                match_score=score,
            )
        )
    return results


async def _fetch_by_recommendations_or_search(
    target_energy: float,
    target_valence: float,
    seed_genres: List[str],
    fallback_query: str,
    limit: int,
) -> List[Dict]:
    """Primary: Spotify /recommendations with audio targets.
    Fallback: keyword search (for accounts without /recommendations access)."""
    token = await spotify.get_client_token()
    try:
        payload = await spotify.get_recommendations(
            seed_genres=seed_genres,
            target_energy=target_energy,
            target_valence=target_valence,
            limit=min(50, max(1, limit)),
            access_token=token,
        )
        tracks = payload.get("tracks") or []
        if tracks:
            return tracks
        # fall through to keyword search if recs returned 0 tracks
        logger.info("recommendations returned 0 tracks; falling back to search")
    except httpx.HTTPStatusError as exc:
        logger.warning(
            "recommendations unavailable (%s); falling back to search",
            exc.response.status_code,
        )

    results = await spotify.search_tracks(fallback_query, token, min(50, max(1, limit)))
    return (results.get("tracks") or {}).get("items") or []


def _shape_query(shape: str) -> str:
    """A richer keyword query than the 5-branch hack, used as fallback only."""
    return {
        "Ascent": "uplifting hopeful build energetic",
        "Descent": "bittersweet slow melancholic acoustic",
        "Catharsis": "anthem powerful intense epic",
        "Meditation": "ambient calm peaceful atmospheric",
        "Journey": "indie alternative atmospheric moody",
    }.get(shape, "indie alternative")


async def _log_search(
    db: AsyncSession,
    query_type: str,
    query_text: Optional[str],
    arc_points: Optional[List[ArcPoint]],
    user_id: Optional[str],
    results: List[TrackResult],
) -> None:
    """Best-effort write to SearchHistory. Failures never break the response."""
    try:
        entry = SearchHistory(
            user_id=user_id,
            query_type=query_type,
            query_text=query_text,
            arc_points=[p.model_dump() for p in arc_points] if arc_points else None,
            result_ids=[r.spotify_id for r in results],
        )
        db.add(entry)
        await db.commit()
    except Exception:  # pragma: no cover - history must never break search
        await db.rollback()
        logger.exception("failed to write search history")


# ---------------------------------------------------------------------------
# Search endpoints
# ---------------------------------------------------------------------------


@router.post("/search", response_model=ArcSearchResponse)
async def search_by_arc(
    request: ArcSearchRequest,
    db: AsyncSession = Depends(get_db),
):
    """Find tracks whose energy + valence match the drawn emotional arc."""
    if not request.arc_points:
        raise HTTPException(status_code=400, detail="Arc points are required.")

    target_energy, target_valence = arc_to_audio_targets(request.arc_points)
    shape = classify_arc_shape(request.arc_points)
    theme = theme_for_shape(shape)
    seed_genres = request.seed_genres or default_seed_genres(shape)

    try:
        tracks_raw = await _fetch_by_recommendations_or_search(
            target_energy=target_energy,
            target_valence=target_valence,
            seed_genres=seed_genres,
            fallback_query=_shape_query(shape),
            limit=request.limit,
        )
    except Exception as exc:
        raise HTTPException(
            status_code=502, detail=f"Spotify API error: {exc}"
        ) from exc

    tracks = spotify_tracks_to_results(
        tracks_raw[: request.limit],
        target_energy=target_energy,
        target_valence=target_valence,
    )

    await _log_search(
        db,
        query_type="arc",
        query_text=None,
        arc_points=request.arc_points,
        user_id=request.user_id,
        results=tracks,
    )

    return ArcSearchResponse(
        results=tracks,
        arc_label=shape,
        arc_description=theme["vibe"],
        color_start=theme["color_start"],
        color_end=theme["color_end"],
        emoji=theme["emoji"],
        vibe=theme["vibe"],
        target_energy=round(target_energy, 3),
        target_valence=round(target_valence, 3),
    )


@router.post("/search/mood", response_model=ArcSearchResponse)
async def search_by_mood(
    request: MoodSearchRequest,
    db: AsyncSession = Depends(get_db),
):
    """Search for tracks matching a mood arc (start -> end mood)."""
    query = build_search_query(request.start_mood, request.end_mood, request.genre)

    try:
        token = await spotify.get_client_token()
        search_payload = await spotify.search_tracks(
            query, token, min(50, max(1, request.limit))
        )
        tracks_raw = (search_payload.get("tracks") or {}).get("items") or []
    except Exception as exc:
        raise HTTPException(
            status_code=502, detail=f"Spotify API error: {exc}"
        ) from exc

    tracks = spotify_tracks_to_results(tracks_raw[: request.limit], match_base=0.75)

    start_desc = MOOD_DESCRIPTIONS.get(request.start_mood, request.start_mood)
    end_desc = MOOD_DESCRIPTIONS.get(request.end_mood, request.end_mood)
    description = f"From {start_desc} to {end_desc}"

    start_intensity = {
        "peaceful": 0.15, "melancholy": 0.25, "tender": 0.3, "nostalgic": 0.35,
        "hopeful": 0.45, "dreamy": 0.3, "confident": 0.65, "joyful": 0.7,
        "powerful": 0.8, "euphoric": 0.95, "angry": 0.85, "chaotic": 0.9,
        "dark": 0.55, "bittersweet": 0.4,
    }
    si = start_intensity.get(request.start_mood, 0.5)
    ei = start_intensity.get(request.end_mood, 0.5)
    diff = ei - si
    if diff > 0.3:
        label = "Ascent"
    elif diff < -0.3:
        label = "Descent"
    elif si > 0.6 and ei > 0.6:
        label = "Catharsis"
    elif si < 0.35 and ei < 0.35:
        label = "Meditation"
    else:
        label = "Journey"
    theme = theme_for_shape(label)

    await _log_search(
        db,
        query_type="mood",
        query_text=f"{request.start_mood}->{request.end_mood}",
        arc_points=None,
        user_id=None,
        results=tracks,
    )

    return ArcSearchResponse(
        results=tracks,
        arc_label=label,
        arc_description=description,
        color_start=theme["color_start"],
        color_end=theme["color_end"],
        emoji=theme["emoji"],
        vibe=theme["vibe"],
    )


@router.post("/search/text", response_model=TextSearchResponse)
async def search_by_text(
    request: TextSearchRequest,
    db: AsyncSession = Depends(get_db),
):
    """Translate text description to search terms and search."""
    try:
        token = await spotify.get_client_token()
        search_payload = await spotify.search_tracks(
            request.query, token, min(50, max(1, request.limit))
        )
        tracks_raw = (search_payload.get("tracks") or {}).get("items") or []
    except Exception as exc:
        raise HTTPException(
            status_code=502, detail=f"Spotify API error: {exc}"
        ) from exc

    tracks = spotify_tracks_to_results(tracks_raw[: request.limit])
    theme = theme_for_shape("Journey")

    await _log_search(
        db,
        query_type="text",
        query_text=request.query,
        arc_points=None,
        user_id=None,
        results=tracks,
    )

    return TextSearchResponse(
        results=tracks,
        arc_label="text-search",
        arc_description=f'Searching: "{request.query}"',
        interpreted_arc=[],
        color_start=theme["color_start"],
        color_end=theme["color_end"],
        emoji=theme["emoji"],
        vibe=f'Tracks for: "{request.query}"',
    )


# ---------------------------------------------------------------------------
# Presets
# ---------------------------------------------------------------------------


def _preset_to_response(preset: dict) -> PresetResponse:
    return PresetResponse(
        slug=preset["slug"],
        name=preset["name"],
        description=preset["description"],
        emoji=preset["emoji"],
        color_start=preset["color_start"],
        color_end=preset["color_end"],
        color_theme=preset.get("color_theme"),
        arc_points=preset["arc_points"],
        arc_label=preset["arc_label"],
        sample_tracks=[],
        sort_order=preset.get("sort_order", 0),
    )


@router.get("/presets", response_model=List[PresetResponse])
async def get_presets():
    """Curated arc presets for the homepage / onboarding grid."""
    sorted_presets = sorted(PRESETS, key=lambda p: p.get("sort_order", 0))
    return [_preset_to_response(p) for p in sorted_presets]


@router.get("/presets/{slug}", response_model=PresetResponse)
async def get_preset_by_slug(slug: str):
    """Fetch a single preset (with its arc points) by slug."""
    preset = get_preset(slug)
    if preset is None:
        raise HTTPException(status_code=404, detail=f"Preset '{slug}' not found")
    response = _preset_to_response(preset)
    # Optionally hydrate sample_tracks by running a recommendations search.
    # Kept synchronous-free for now to keep the preset grid snappy; the
    # frontend can call /api/arc/search with the preset's arc_points if the
    # UX wants real tracks on the preset card.
    return response
