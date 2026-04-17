"""Unit tests for pure helper functions in app.routers.arc."""
from __future__ import annotations

import pytest

from app.models.arc import ArcPoint
from app.routers.arc import (
    MOOD_DESCRIPTIONS,
    MOOD_SEARCH_TERMS,
    arc_to_spotify_params,
    build_mood_description,
    build_search_query,
    spotify_tracks_to_results,
)


class TestArcToSpotifyParams:
    def test_flat_low_arc_maps_to_low_energy(self):
        pts = [ArcPoint(x=i / 4, y=0.0) for i in range(5)]
        energy, valence = arc_to_spotify_params(pts)
        assert energy == 0.0
        # Perfectly flat -> trend is 0 -> valence anchored at 0.5
        assert valence == pytest.approx(0.5)

    def test_flat_high_arc_maps_to_high_energy(self):
        pts = [ArcPoint(x=i / 4, y=1.0) for i in range(5)]
        energy, valence = arc_to_spotify_params(pts)
        assert energy == 1.0
        assert valence == pytest.approx(0.5)

    def test_rising_arc_increases_valence(self):
        pts = [ArcPoint(x=0, y=0.1), ArcPoint(x=0.5, y=0.5), ArcPoint(x=1, y=0.9)]
        _, valence = arc_to_spotify_params(pts)
        assert valence > 0.5

    def test_falling_arc_decreases_valence(self):
        pts = [ArcPoint(x=0, y=0.9), ArcPoint(x=0.5, y=0.5), ArcPoint(x=1, y=0.1)]
        _, valence = arc_to_spotify_params(pts)
        assert valence < 0.5

    def test_clamps_energy_within_0_1(self):
        # Pydantic doesn't bound ArcPoint.y, so extreme inputs must still clamp.
        pts = [ArcPoint(x=0, y=5.0), ArcPoint(x=1, y=-3.0)]
        energy, valence = arc_to_spotify_params(pts)
        assert 0.0 <= energy <= 1.0
        assert 0.0 <= valence <= 1.0

    def test_single_point_arc(self):
        energy, valence = arc_to_spotify_params([ArcPoint(x=0.5, y=0.3)])
        assert energy == pytest.approx(0.3)
        assert valence == pytest.approx(0.5)

    def test_three_point_arc_exercises_third_boundary(self):
        pts = [ArcPoint(x=0, y=0.2), ArcPoint(x=0.5, y=0.5), ArcPoint(x=1, y=0.8)]
        energy, valence = arc_to_spotify_params(pts)
        assert energy == pytest.approx(0.5)
        # trend = 0.8 - 0.2 = 0.6 -> valence = 0.5 + 0.3 = 0.8
        assert valence == pytest.approx(0.8)


class TestBuildMoodDescription:
    def test_known_moods_use_narrative_descriptions(self):
        desc = build_mood_description("peaceful", "euphoric")
        assert "peaceful and serene" in desc
        assert "euphoric and ecstatic" in desc

    def test_unknown_mood_falls_back_to_raw_id(self):
        desc = build_mood_description("unknown_a", "unknown_b")
        assert "unknown_a" in desc
        assert "unknown_b" in desc

    def test_middle_mood_inserts_transition_phrase(self):
        desc = build_mood_description("peaceful", "euphoric", middle_mood="hopeful")
        assert "transitions through hopeful" in desc

    def test_no_middle_mood_omits_transition(self):
        desc = build_mood_description("peaceful", "euphoric")
        assert "transitions through" not in desc


class TestBuildSearchQuery:
    def test_known_moods_emit_first_keywords(self):
        q = build_search_query("peaceful", "euphoric")
        # First keyword from peaceful=calm, euphoric=euphoric
        assert q == "calm euphoric"

    def test_genre_appended_when_not_any(self):
        q = build_search_query("peaceful", "euphoric", genre="rock")
        assert q.endswith("rock")

    def test_genre_any_is_dropped(self):
        q = build_search_query("peaceful", "euphoric", genre="any")
        assert "any" not in q

    def test_unknown_moods_pass_through(self):
        q = build_search_query("foo", "bar")
        assert "foo" in q and "bar" in q

    def test_all_documented_moods_have_descriptions_and_terms(self):
        # Guard against drift: the two dicts must cover the same keys.
        assert set(MOOD_DESCRIPTIONS) == set(MOOD_SEARCH_TERMS)


class TestSpotifyTracksToResults:
    def test_empty_list_yields_empty(self):
        assert spotify_tracks_to_results([]) == []

    def test_maps_fields_and_joins_artists(self, spotify_fixtures):
        items = spotify_fixtures["search_tracks"]["tracks"]["items"]
        results = spotify_tracks_to_results(items)
        assert len(results) == 3
        assert results[1].artist == "Aurora, Dusk"
        assert results[0].album_art_url == "https://cdn/aurora.jpg"
        # Track with empty images list -> album_art_url is None
        assert results[1].album_art_url is None
        # Track missing preview_url key entirely -> None
        assert results[2].preview_url is None
        # Duration defaults to 0 if absent; sample payloads all set it
        assert results[2].duration_ms == 240000

    def test_match_score_decays_per_index(self):
        items = [
            {"id": f"t{i}", "name": "n", "artists": [{"name": "a"}], "album": {}}
            for i in range(5)
        ]
        results = spotify_tracks_to_results(items, match_base=0.7)
        scores = [r.match_score for r in results]
        assert scores == sorted(scores, reverse=True)

    def test_match_score_floor_is_half(self):
        items = [
            {"id": f"t{i}", "name": "n", "artists": [], "album": {}}
            for i in range(100)
        ]
        results = spotify_tracks_to_results(items)
        assert all(r.match_score >= 0.5 for r in results)

    def test_missing_duration_defaults_to_zero(self):
        items = [{"id": "x", "name": "n", "artists": [], "album": {}}]
        results = spotify_tracks_to_results(items)
        assert results[0].duration_ms == 0
