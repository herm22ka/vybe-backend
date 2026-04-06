from typing import Dict, List, Optional

from pydantic import BaseModel


class TrackResult(BaseModel):
    spotify_id: str
    title: str
    artist: str
    album: Optional[str] = None
    album_art_url: Optional[str] = None
    preview_url: Optional[str] = None
    duration_ms: int = 0
    match_score: float = 0.0
    arc_label: Optional[str] = None
    arc_description: Optional[str] = None


class ArcSearchResponse(BaseModel):
    results: List[TrackResult]
    arc_label: str
    arc_description: str
    arc_embedding: List[float] = []


class TextSearchResponse(ArcSearchResponse):
    interpreted_arc: List[Dict] = []
