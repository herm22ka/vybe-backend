from typing import Dict, List, Optional, Tuple

from fastapi import APIRouter, HTTPException

from app.models.arc import ArcPoint, ArcSearchRequest, MoodSearchRequest, TextSearchRequest
from app.models.search import ArcSearchResponse, TextSearchResponse, TrackResult
from app.services.spotify_service import SpotifyService

router = APIRouter()
spotify = SpotifyService()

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

# Search keywords that map moods to music terms Spotify understands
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


def arc_to_spotify_params(arc_points: List[ArcPoint]) -> Tuple[float, float]:
    """Convert arc points to target_energy and target_valence."""
    ys = [p.y for p in arc_points]
    avg = sum(ys) / len(ys)
    third = max(1, len(ys) // 3)
    first_avg = sum(ys[:third]) / third
    last_avg = sum(ys[-third:]) / third
    trend = last_avg - first_avg

    target_energy = min(1.0, max(0.0, avg))
    target_valence = min(1.0, max(0.0, 0.5 + trend * 0.5))

    return target_energy, target_valence


def build_mood_description(start_mood: str, end_mood: str, middle_mood: Optional[str] = None) -> str:
    """Build a natural language description from mood IDs for Claude."""
    start_desc = MOOD_DESCRIPTIONS.get(start_mood, start_mood)
    end_desc = MOOD_DESCRIPTIONS.get(end_mood, end_mood)

    if middle_mood:
        mid_desc = MOOD_DESCRIPTIONS.get(middle_mood, middle_mood)
        return (
            f"Music that begins {start_desc}, transitions through {mid_desc}, "
            f"and resolves into {end_desc} heights"
        )
    return f"Music that begins {start_desc}, gradually building to {end_desc} heights"


def build_search_query(start_mood: str, end_mood: str, genre: Optional[str] = None) -> str:
    """Build a Spotify search query from mood + genre."""
    # Combine search terms from start and end moods
    start_terms = MOOD_SEARCH_TERMS.get(start_mood, start_mood)
    end_terms = MOOD_SEARCH_TERMS.get(end_mood, end_mood)

    # Take first keyword from each mood for variety
    start_word = start_terms.split()[0]
    end_word = end_terms.split()[0]

    query = f"{start_word} {end_word}"
    if genre and genre != "any":
        query = f"{query} {genre}"

    return query


def spotify_tracks_to_results(tracks: List[Dict], match_base: float = 0.7) -> List[TrackResult]:
    """Map Spotify track objects to TrackResult models."""
    results = []
    for i, track in enumerate(tracks):
        artists = ", ".join(a["name"] for a in track.get("artists", []))
        album = track.get("album", {})
        images = album.get("images", [])
        album_art = images[0]["url"] if images else None
        # Decreasing match score for ranking position
        score = max(0.5, match_base + 0.25 - (i * 0.03))

        results.append(
            TrackResult(
                spotify_id=track["id"],
                title=track["name"],
                artist=artists,
                album=album.get("name"),
                album_art_url=album_art,
                preview_url=track.get("preview_url"),
                duration_ms=track.get("duration_ms", 0),
                match_score=round(score, 2),
            )
        )
    return results


async def search_spotify(query: str, limit: int = 20) -> List[Dict]:
    """Search Spotify and return track items."""
    token = await spotify.get_client_token()
    # Fetch extra to compensate for tracks without previews
    # Dev mode limit is 10; do multiple searches for more results
    fetch_limit = min(10, limit)
    results = await spotify.search_tracks(query, token, fetch_limit)
    return results.get("tracks", {}).get("items", [])


@router.post("/search", response_model=ArcSearchResponse)
async def search_by_arc(request: ArcSearchRequest):
    """Search for tracks matching a drawn emotional arc."""
    if not request.arc_points:
        raise HTTPException(status_code=400, detail="Arc points are required.")

    target_energy, target_valence = arc_to_spotify_params(request.arc_points)

    # Map arc character to search terms
    if target_energy > 0.7:
        query = "energetic intense powerful"
    elif target_energy < 0.3:
        query = "calm ambient peaceful"
    elif target_valence > 0.6:
        query = "uplifting happy bright"
    elif target_valence < 0.4:
        query = "melancholic sad emotional"
    else:
        query = "atmospheric indie alternative"

    try:
        tracks_raw = await search_spotify(query, request.limit)
    except Exception as e:
        raise HTTPException(status_code=502, detail=f"Spotify API error: {e}")

    tracks = spotify_tracks_to_results(tracks_raw[:request.limit])

    return ArcSearchResponse(
        results=tracks,
        arc_label="custom",
        arc_description=f"Custom arc (energy={target_energy:.2f}, valence={target_valence:.2f})",
    )


@router.post("/search/mood", response_model=ArcSearchResponse)
async def search_by_mood(request: MoodSearchRequest):
    """Search for tracks matching a mood arc (start -> end mood)."""
    # Build search query for Spotify
    query = build_search_query(request.start_mood, request.end_mood, request.genre)

    try:
        tracks_raw = await search_spotify(query, request.limit)
    except Exception as e:
        raise HTTPException(status_code=502, detail=f"Spotify API error: {e}")

    tracks = spotify_tracks_to_results(tracks_raw[:request.limit], match_base=0.75)

    # Build arc label from moods
    start_desc = MOOD_DESCRIPTIONS.get(request.start_mood, request.start_mood)
    end_desc = MOOD_DESCRIPTIONS.get(request.end_mood, request.end_mood)
    description = f"From {start_desc} to {end_desc}"

    # Determine arc label
    start_intensity = {"peaceful": 0.15, "melancholy": 0.25, "tender": 0.3, "nostalgic": 0.35,
                       "hopeful": 0.45, "dreamy": 0.3, "confident": 0.65, "joyful": 0.7,
                       "powerful": 0.8, "euphoric": 0.95, "angry": 0.85, "chaotic": 0.9,
                       "dark": 0.55, "bittersweet": 0.4}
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

    return ArcSearchResponse(
        results=tracks,
        arc_label=label,
        arc_description=description,
    )


@router.post("/search/text", response_model=TextSearchResponse)
async def search_by_text(request: TextSearchRequest):
    """Translate text description to search terms and search."""
    # Use the text query directly as Spotify search
    try:
        tracks_raw = await search_spotify(request.query, request.limit)
    except Exception as e:
        raise HTTPException(status_code=502, detail=f"Spotify API error: {e}")

    tracks = spotify_tracks_to_results(tracks_raw[:request.limit])

    return TextSearchResponse(
        results=tracks,
        arc_label="text-search",
        arc_description=f'Searching: "{request.query}"',
        interpreted_arc=[],
    )


@router.get("/presets")
async def get_presets():
    """Get all pre-built arc shapes."""
    return []


@router.get("/presets/{slug}")
async def get_preset(slug: str):
    """Get a specific preset arc with sample tracks."""
    return {"slug": slug, "name": slug.title(), "tracks": []}
