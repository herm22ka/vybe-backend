"""Unit tests for app.config.Settings."""
from __future__ import annotations


def test_settings_has_expected_fields():
    from app.config import Settings

    s = Settings()
    # All Settings fields should exist with some default
    for field in (
        "database_url",
        "redis_url",
        "spotify_client_id",
        "spotify_client_secret",
        "spotify_redirect_uri",
        "anthropic_api_key",
        "faiss_index_path",
        "secret_key",
        "frontend_url",
    ):
        assert hasattr(s, field)


def test_env_vars_override_defaults(monkeypatch):
    monkeypatch.setenv("DATABASE_URL", "postgresql+asyncpg://env-host/envdb")
    monkeypatch.setenv("SPOTIFY_CLIENT_ID", "from-env")
    monkeypatch.setenv("ANTHROPIC_API_KEY", "env-anthropic-key")

    from app.config import Settings

    s = Settings(_env_file=None)
    assert s.database_url == "postgresql+asyncpg://env-host/envdb"
    assert s.spotify_client_id == "from-env"
    assert s.anthropic_api_key == "env-anthropic-key"


def test_default_redirect_uri_points_at_callback():
    from app.config import Settings

    s = Settings(_env_file=None)
    assert s.spotify_redirect_uri.endswith("/api/spotify/auth/callback")
