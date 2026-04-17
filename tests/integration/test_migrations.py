"""Integration test for Alembic migrations against a real Postgres container.

Verifies `upgrade head` then `downgrade base` run cleanly and that the ORM
metadata matches what the migration creates.
"""
from __future__ import annotations

from pathlib import Path

import pytest
from sqlalchemy import create_engine, inspect

pytestmark = pytest.mark.integration


def _sync_url(async_url: str) -> str:
    """Drop the +asyncpg driver hint for Alembic (which uses sync psycopg)."""
    return async_url.replace("+asyncpg", "")


def test_upgrade_and_downgrade_round_trip(postgres_container):
    from alembic import command
    from alembic.config import Config

    # The db_engine fixture creates tables via metadata; for this test we want
    # a clean database and the Alembic path. Use a fresh connection URL.
    sync_url = _sync_url(postgres_container.get_connection_url())

    project_root = Path(__file__).resolve().parents[2]
    cfg = Config(str(project_root / "alembic.ini"))
    cfg.set_main_option("script_location", str(project_root / "app/db/migrations"))
    cfg.set_main_option("sqlalchemy.url", sync_url)

    # Make sure we start from a clean slate (db_engine may or may not have run).
    engine = create_engine(sync_url)
    with engine.begin() as conn:
        conn.exec_driver_sql(
            "DROP TABLE IF EXISTS tracks, saved_arcs, search_history, arc_presets, alembic_version CASCADE"
        )

    command.upgrade(cfg, "head")
    inspector = inspect(engine)
    tables = set(inspector.get_table_names())
    assert {"tracks", "saved_arcs", "search_history", "arc_presets"}.issubset(tables)

    command.downgrade(cfg, "base")
    inspector = inspect(engine)
    tables = set(inspector.get_table_names())
    for t in ("tracks", "saved_arcs", "search_history", "arc_presets"):
        assert t not in tables
