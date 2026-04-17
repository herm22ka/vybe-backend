"""initial schema

Revision ID: 0001_initial
Revises:
Create Date: 2026-04-17 00:00:00.000000
"""
from __future__ import annotations

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "0001_initial"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "tracks",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("spotify_id", sa.String(50), nullable=False, unique=True),
        sa.Column("title", sa.Text(), nullable=False),
        sa.Column("artist", sa.Text(), nullable=False),
        sa.Column("album", sa.Text()),
        sa.Column("album_art_url", sa.Text()),
        sa.Column("preview_url", sa.Text()),
        sa.Column("duration_ms", sa.Integer()),
        sa.Column("valence_series", postgresql.ARRAY(sa.Float())),
        sa.Column("arousal_series", postgresql.ARRAY(sa.Float())),
        sa.Column("arc_label", sa.String(50)),
        sa.Column("arc_color_start", sa.String(7)),
        sa.Column("arc_color_end", sa.String(7)),
        sa.Column("spotify_features", postgresql.JSONB()),
        sa.Column("analyzed_at", sa.DateTime(timezone=True)),
        sa.Column("created_at", sa.DateTime(timezone=True)),
    )
    op.create_index("ix_tracks_spotify_id", "tracks", ["spotify_id"], unique=True)

    op.create_table(
        "saved_arcs",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("user_id", sa.String(100), nullable=False),
        sa.Column("name", sa.Text()),
        sa.Column("arc_points", postgresql.JSONB(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True)),
    )
    op.create_index("ix_saved_arcs_user_id", "saved_arcs", ["user_id"])

    op.create_table(
        "search_history",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("user_id", sa.String(100)),
        sa.Column("query_type", sa.String(20)),
        sa.Column("query_text", sa.Text()),
        sa.Column("arc_points", postgresql.JSONB()),
        sa.Column("result_ids", postgresql.ARRAY(sa.Text())),
        sa.Column("created_at", sa.DateTime(timezone=True)),
    )
    op.create_index("ix_search_history_user_id", "search_history", ["user_id"])

    op.create_table(
        "arc_presets",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("slug", sa.String(50), nullable=False, unique=True),
        sa.Column("name", sa.Text(), nullable=False),
        sa.Column("description", sa.Text()),
        sa.Column("arc_points", postgresql.JSONB(), nullable=False),
        sa.Column("color_theme", sa.String(20)),
        sa.Column("emoji", sa.String(10)),
        sa.Column("sample_tracks", postgresql.ARRAY(sa.Text())),
        sa.Column("sort_order", sa.Integer(), server_default="0"),
    )


def downgrade() -> None:
    op.drop_table("arc_presets")
    op.drop_index("ix_search_history_user_id", table_name="search_history")
    op.drop_table("search_history")
    op.drop_index("ix_saved_arcs_user_id", table_name="saved_arcs")
    op.drop_table("saved_arcs")
    op.drop_index("ix_tracks_spotify_id", table_name="tracks")
    op.drop_table("tracks")
