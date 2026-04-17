"""Integration tests for SQLAlchemy ORM models against a real Postgres container."""
from __future__ import annotations

import uuid

import pytest
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from app.models.track import ArcPreset, SavedArc, SearchHistory, Track

pytestmark = pytest.mark.integration


class TestTrack:
    async def test_insert_and_query(self, db_session):
        track = Track(
            spotify_id="spot-1",
            title="Song",
            artist="Artist",
            album="Album",
            album_art_url="https://cdn/x.jpg",
            preview_url=None,
            duration_ms=180000,
            valence_series=[0.1, 0.5, 0.9],
            arousal_series=[0.2, 0.6, 0.95],
            arc_label="sunrise",
            arc_color_start="#1a3a5c",
            arc_color_end="#ff9500",
            spotify_features={"energy": 0.7, "valence": 0.6},
        )
        db_session.add(track)
        await db_session.flush()

        result = await db_session.execute(
            select(Track).where(Track.spotify_id == "spot-1")
        )
        found = result.scalar_one()
        assert found.valence_series == [0.1, 0.5, 0.9]
        assert found.spotify_features == {"energy": 0.7, "valence": 0.6}
        assert isinstance(found.id, uuid.UUID)

    async def test_spotify_id_unique_constraint(self, db_session):
        db_session.add(Track(spotify_id="dup", title="a", artist="a"))
        await db_session.flush()
        db_session.add(Track(spotify_id="dup", title="b", artist="b"))
        with pytest.raises(IntegrityError):
            await db_session.flush()

    async def test_title_required(self, db_session):
        db_session.add(Track(spotify_id="x", artist="a"))  # type: ignore[call-arg]
        with pytest.raises(IntegrityError):
            await db_session.flush()


class TestSavedArc:
    async def test_insert_and_query_by_user(self, db_session):
        points = [{"x": 0.0, "y": 0.1}, {"x": 1.0, "y": 0.9}]
        arc = SavedArc(user_id="user-1", name="My Sunrise", arc_points=points)
        db_session.add(arc)
        await db_session.flush()

        result = await db_session.execute(
            select(SavedArc).where(SavedArc.user_id == "user-1")
        )
        found = result.scalar_one()
        assert found.arc_points == points

    async def test_arc_points_required(self, db_session):
        db_session.add(SavedArc(user_id="u"))  # type: ignore[call-arg]
        with pytest.raises(IntegrityError):
            await db_session.flush()


class TestSearchHistory:
    async def test_insert_and_query(self, db_session):
        history = SearchHistory(
            user_id="user-1",
            query_type="text",
            query_text="moody evening",
            arc_points=[{"x": 0.0, "y": 0.5}],
            result_ids=["spot1", "spot2"],
        )
        db_session.add(history)
        await db_session.flush()

        result = await db_session.execute(
            select(SearchHistory).where(SearchHistory.user_id == "user-1")
        )
        found = result.scalar_one()
        assert found.query_type == "text"
        assert found.result_ids == ["spot1", "spot2"]


class TestArcPreset:
    async def test_insert_and_fetch_by_slug(self, db_session):
        preset = ArcPreset(
            slug="sunrise",
            name="Sunrise",
            description="Gentle rise",
            arc_points=[{"x": 0, "y": 0.1}, {"x": 1, "y": 0.9}],
            color_theme="warm",
            emoji="\U0001f305",
            sample_tracks=["spot1", "spot2"],
            sort_order=1,
        )
        db_session.add(preset)
        await db_session.flush()

        result = await db_session.execute(
            select(ArcPreset).where(ArcPreset.slug == "sunrise")
        )
        found = result.scalar_one()
        assert found.name == "Sunrise"
        assert found.sample_tracks == ["spot1", "spot2"]

    async def test_slug_unique(self, db_session):
        db_session.add(ArcPreset(slug="dup", name="A", arc_points=[]))
        await db_session.flush()
        db_session.add(ArcPreset(slug="dup", name="B", arc_points=[]))
        with pytest.raises(IntegrityError):
            await db_session.flush()


async def test_get_db_dependency_yields_session():
    """get_db() should yield a usable AsyncSession and close it cleanly."""
    from app.db.database import get_db
    from sqlalchemy.ext.asyncio import AsyncSession

    agen = get_db()
    session = await agen.__anext__()
    assert isinstance(session, AsyncSession)
    # Closing the generator triggers the async-context exit path.
    with pytest.raises(StopAsyncIteration):
        await agen.__anext__()
