"""Unit tests for Pydantic request/response models."""
from __future__ import annotations

import pytest
from pydantic import ValidationError

from app.models.arc import (
    ArcPoint,
    ArcSearchRequest,
    ArcTranslation,
    MoodSearchRequest,
    TextSearchRequest,
)
from app.models.search import ArcSearchResponse, TextSearchResponse, TrackResult


class TestArcPoint:
    def test_round_trip(self):
        p = ArcPoint(x=0.3, y=0.7)
        assert p.model_dump() == {"x": 0.3, "y": 0.7}

    def test_type_coercion_from_int(self):
        p = ArcPoint(x=1, y=0)
        assert p.x == 1.0 and p.y == 0.0

    def test_missing_field_raises(self):
        with pytest.raises(ValidationError):
            ArcPoint(x=0.5)  # type: ignore[call-arg]


class TestArcSearchRequest:
    def test_defaults(self):
        req = ArcSearchRequest(arc_points=[ArcPoint(x=0, y=0)])
        assert req.limit == 20
        assert req.offset == 0

    def test_arc_points_required(self):
        with pytest.raises(ValidationError):
            ArcSearchRequest()  # type: ignore[call-arg]

    def test_accepts_raw_dicts_for_arc_points(self):
        req = ArcSearchRequest(arc_points=[{"x": 0.1, "y": 0.2}])
        assert req.arc_points[0].y == 0.2


class TestTextSearchRequest:
    def test_query_required(self):
        with pytest.raises(ValidationError):
            TextSearchRequest()  # type: ignore[call-arg]

    def test_default_limit(self):
        assert TextSearchRequest(query="q").limit == 20


class TestMoodSearchRequest:
    def test_minimal_valid(self):
        req = MoodSearchRequest(start_mood="peaceful", end_mood="euphoric")
        assert req.middle_mood is None
        assert req.genre is None
        assert req.limit == 20

    def test_all_fields(self):
        req = MoodSearchRequest(
            start_mood="peaceful",
            end_mood="euphoric",
            middle_mood="hopeful",
            genre="rock",
            limit=10,
        )
        assert req.middle_mood == "hopeful"
        assert req.genre == "rock"
        assert req.limit == 10


class TestArcTranslation:
    def test_roundtrip(self, claude_fixtures):
        tr = ArcTranslation(**claude_fixtures["sunrise_arc"])
        assert tr.arc_label == "sunrise"
        assert tr.color_start == "#1a3a5c"
        assert tr.confidence == pytest.approx(0.92)

    def test_confidence_defaults_to_zero(self):
        tr = ArcTranslation(
            arc_points=[ArcPoint(x=0, y=0)],
            arc_label="x",
            description="d",
            color_start="#000000",
            color_end="#ffffff",
        )
        assert tr.confidence == 0.0


class TestTrackResult:
    def test_minimum_fields(self):
        t = TrackResult(spotify_id="id", title="t", artist="a")
        assert t.album is None
        assert t.duration_ms == 0
        assert t.match_score == 0.0


class TestResponseShapes:
    def test_arc_search_response_defaults(self):
        r = ArcSearchResponse(results=[], arc_label="x", arc_description="d")
        assert r.arc_embedding == []

    def test_text_search_response_inherits_base(self):
        r = TextSearchResponse(results=[], arc_label="x", arc_description="d")
        assert isinstance(r, ArcSearchResponse)
        assert r.interpreted_arc == []
