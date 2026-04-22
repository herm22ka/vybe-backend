from typing import List, Optional

from pydantic import BaseModel


class ArcPoint(BaseModel):
    x: float
    y: float


class ArcSearchRequest(BaseModel):
    arc_points: List[ArcPoint]
    limit: int = 20
    offset: int = 0
    seed_genres: Optional[List[str]] = None
    user_id: Optional[str] = None


class TextSearchRequest(BaseModel):
    query: str
    limit: int = 20


class MoodSearchRequest(BaseModel):
    start_mood: str
    end_mood: str
    middle_mood: Optional[str] = None
    genre: Optional[str] = None
    limit: int = 20


class ArcTranslation(BaseModel):
    arc_points: List[ArcPoint]
    arc_label: str
    description: str
    color_start: str
    color_end: str
    confidence: float = 0.0
