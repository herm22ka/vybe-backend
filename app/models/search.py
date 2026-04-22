from typing import Dict, List, Optional

from pydantic import BaseModel


class TrackResult(BaseModel):
    spotify_id: str
    title: str
    artist: str
    album: Optional[str] = None
    album_art_url: Optional[str] = None
    preview_url: Optional[str] = None
    spotify_url: Optional[str] = None
    duration_ms: int = 0
    match_score: float = 0.0
    arc_label: Optional[str] = None
    arc_description: Optional[str] = None


class ArcSearchResponse(BaseModel):
    results: List[TrackResult]
    arc_label: str
    arc_description: str
    arc_embedding: List[float] = []
    color_start: Optional[str] = None
    color_end: Optional[str] = None
    emoji: Optional[str] = None
    vibe: Optional[str] = None
    target_energy: Optional[float] = None
    target_valence: Optional[float] = None


class TextSearchResponse(ArcSearchResponse):
    interpreted_arc: List[Dict] = []


class PresetResponse(BaseModel):
    slug: str
    name: str
    description: str
    emoji: str
    color_start: str
    color_end: str
    color_theme: Optional[str] = None
    arc_points: List[Dict]
    arc_label: str
    sample_tracks: List[TrackResult] = []
    sort_order: int = 0


class SavedArcCreate(BaseModel):
    user_id: str
    name: Optional[str] = None
    arc_points: List[Dict]


class SavedArcResponse(BaseModel):
    id: str
    user_id: str
    name: Optional[str] = None
    arc_points: List[Dict]
    created_at: str


class SearchHistoryResponse(BaseModel):
    id: str
    user_id: Optional[str] = None
    query_type: Optional[str] = None
    query_text: Optional[str] = None
    arc_points: Optional[List[Dict]] = None
    result_ids: Optional[List[str]] = None
    created_at: str
