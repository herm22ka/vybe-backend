import uuid
from datetime import datetime

from sqlalchemy import Column, DateTime, Float, Integer, String, Text
from sqlalchemy.dialects.postgresql import ARRAY, JSONB, UUID

from app.db.database import Base


class Track(Base):
    __tablename__ = "tracks"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    spotify_id = Column(String(50), unique=True, nullable=False, index=True)
    title = Column(Text, nullable=False)
    artist = Column(Text, nullable=False)
    album = Column(Text)
    album_art_url = Column(Text)
    preview_url = Column(Text)
    duration_ms = Column(Integer)

    # Emotional arc data
    valence_series = Column(ARRAY(Float))
    arousal_series = Column(ARRAY(Float))
    arc_label = Column(String(50))
    arc_color_start = Column(String(7))
    arc_color_end = Column(String(7))

    # Metadata
    spotify_features = Column(JSONB)
    analyzed_at = Column(DateTime(timezone=True), default=datetime.utcnow)
    created_at = Column(DateTime(timezone=True), default=datetime.utcnow)


class SavedArc(Base):
    __tablename__ = "saved_arcs"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id = Column(String(100), nullable=False, index=True)
    name = Column(Text)
    arc_points = Column(JSONB, nullable=False)
    created_at = Column(DateTime(timezone=True), default=datetime.utcnow)


class SearchHistory(Base):
    __tablename__ = "search_history"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id = Column(String(100), index=True)
    query_type = Column(String(20))
    query_text = Column(Text)
    arc_points = Column(JSONB)
    result_ids = Column(ARRAY(Text))
    created_at = Column(DateTime(timezone=True), default=datetime.utcnow)


class ArcPreset(Base):
    __tablename__ = "arc_presets"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    slug = Column(String(50), unique=True, nullable=False)
    name = Column(Text, nullable=False)
    description = Column(Text)
    arc_points = Column(JSONB, nullable=False)
    color_theme = Column(String(20))
    emoji = Column(String(10))
    sample_tracks = Column(ARRAY(Text))
    sort_order = Column(Integer, default=0)
