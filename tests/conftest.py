"""Global test fixtures.

Fixtures are split into two groups:
  * Always available: `settings_override`, `spotify_fixtures`, `claude_fixtures`,
    `respx_spotify`, `respx_claude`, `fresh_spotify_service`.
  * Requires Docker (testcontainers): `postgres_container`, `db_engine`,
    `db_session`, `client`. These are marked with `pytest.mark.integration`
    at the test level.
"""
from __future__ import annotations

import json
import os
from pathlib import Path
from typing import AsyncIterator, Iterator

import pytest
import pytest_asyncio
import respx

FIXTURES_DIR = Path(__file__).parent / "fixtures"


@pytest.fixture(scope="session")
def spotify_fixtures() -> dict:
    return json.loads((FIXTURES_DIR / "spotify_responses.json").read_text())


@pytest.fixture(scope="session")
def claude_fixtures() -> dict:
    return json.loads((FIXTURES_DIR / "claude_responses.json").read_text())


@pytest.fixture(autouse=True)
def settings_override(monkeypatch: pytest.MonkeyPatch) -> None:
    """Point settings at safe, obviously-fake test values.

    Autouse so any test touching `app.config.settings` gets deterministic input
    regardless of the host environment / .env file.
    """
    from app.config import settings

    monkeypatch.setattr(settings, "spotify_client_id", "test-client-id", raising=False)
    monkeypatch.setattr(settings, "spotify_client_secret", "test-client-secret", raising=False)
    monkeypatch.setattr(
        settings,
        "spotify_redirect_uri",
        "http://testserver/api/spotify/auth/callback",
        raising=False,
    )
    monkeypatch.setattr(settings, "anthropic_api_key", "test-anthropic-key", raising=False)
    monkeypatch.setattr(settings, "secret_key", "test-secret-key", raising=False)


@pytest.fixture
def fresh_spotify_service():
    """Return a freshly instantiated SpotifyService with empty token cache."""
    from app.services.spotify_service import SpotifyService

    return SpotifyService()


@pytest.fixture(autouse=True)
def reset_router_singletons():
    """Reset module-level SpotifyService singletons + state store between tests.

    `app.routers.arc.spotify` and `app.routers.spotify.spotify` are module-level
    instances; their cached tokens and in-memory state would leak across tests.
    """
    from app.routers import arc as arc_router
    from app.routers import spotify as spotify_router

    for svc in (arc_router.spotify, spotify_router.spotify):
        svc._client_token = None
        svc._client_token_expires_at = 0
    spotify_router._state_store.clear()
    yield
    for svc in (arc_router.spotify, spotify_router.spotify):
        svc._client_token = None
        svc._client_token_expires_at = 0
    spotify_router._state_store.clear()


@pytest.fixture
def respx_spotify(spotify_fixtures) -> Iterator[respx.MockRouter]:
    """Mock Spotify API endpoints with respx. Use `.routes[...]` to assert calls."""
    with respx.mock(assert_all_called=False, base_url="https://api.spotify.com") as mock:
        mock.get("/v1/search").respond(200, json=spotify_fixtures["search_tracks"])
        mock.get(url__regex=r"/v1/audio-features/.*").respond(
            200, json=spotify_fixtures["audio_features"]
        )
        mock.get(url__regex=r"/v1/audio-analysis/.*").respond(
            200, json=spotify_fixtures["audio_analysis"]
        )
        mock.get("/v1/recommendations").respond(200, json=spotify_fixtures["recommendations"])
        mock.get("/v1/me").respond(200, json=spotify_fixtures["current_user"])
        mock.post(url__regex=r"/v1/users/[^/]+/playlists").respond(
            201, json=spotify_fixtures["create_playlist"]
        )
        mock.post(url__regex=r"/v1/playlists/[^/]+/tracks").respond(
            201, json=spotify_fixtures["add_tracks"]
        )
        yield mock


@pytest.fixture
def respx_spotify_auth(spotify_fixtures) -> Iterator[respx.MockRouter]:
    """Mock Spotify accounts endpoints (token exchange + refresh + client creds)."""
    with respx.mock(assert_all_called=False, base_url="https://accounts.spotify.com") as mock:
        # The token endpoint returns different payloads depending on the grant_type.
        # We wire a side effect so each call is evaluated independently.
        def token_handler(request):
            body = dict(x.split("=", 1) for x in request.content.decode().split("&") if x)
            grant = body.get("grant_type")
            import httpx

            if grant == "client_credentials":
                return httpx.Response(200, json=spotify_fixtures["client_credentials_token"])
            if grant == "authorization_code":
                return httpx.Response(200, json=spotify_fixtures["user_token"])
            if grant == "refresh_token":
                return httpx.Response(200, json=spotify_fixtures["refreshed_token"])
            return httpx.Response(400, json={"error": "invalid_grant"})

        mock.post("/api/token").mock(side_effect=token_handler)
        yield mock


# ---------------------------------------------------------------------------
# Postgres-backed fixtures (integration + e2e)
# ---------------------------------------------------------------------------


@pytest.fixture(scope="session")
def postgres_container():
    """Boot a Postgres testcontainer for the whole session. Skips if Docker unavailable."""
    try:
        from testcontainers.postgres import PostgresContainer
    except ImportError:
        pytest.skip("testcontainers not installed")

    try:
        container = PostgresContainer("postgres:14-alpine", driver="asyncpg")
        container.start()
    except Exception as exc:  # pragma: no cover - environment-specific
        pytest.skip(f"Docker unavailable for Postgres testcontainer: {exc}")

    try:
        yield container
    finally:
        container.stop()


@pytest_asyncio.fixture(scope="session")
async def db_engine(postgres_container):
    """Build an async SQLAlchemy engine against the testcontainer and create schema."""
    from sqlalchemy.ext.asyncio import create_async_engine

    from app.db.database import Base
    # Import models so their tables register on Base.metadata before create_all.
    from app.models import track  # noqa: F401

    url = postgres_container.get_connection_url()
    engine = create_async_engine(url, echo=False)
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    try:
        yield engine
    finally:
        async with engine.begin() as conn:
            await conn.run_sync(Base.metadata.drop_all)
        await engine.dispose()


@pytest_asyncio.fixture
async def db_session(db_engine) -> AsyncIterator:
    """Yield an async session wrapped in a transaction that is rolled back."""
    from sqlalchemy.ext.asyncio import AsyncSession

    async with db_engine.connect() as conn:
        trans = await conn.begin()
        session = AsyncSession(bind=conn, expire_on_commit=False)
        try:
            yield session
        finally:
            await session.close()
            await trans.rollback()


@pytest_asyncio.fixture
async def client(db_session) -> AsyncIterator:
    """FastAPI ASGI client with DB dependency overridden to the test session."""
    import httpx

    from app.db.database import get_db
    from app.main import app

    async def _override_get_db():
        yield db_session

    app.dependency_overrides[get_db] = _override_get_db
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://testserver") as ac:
        yield ac
    app.dependency_overrides.pop(get_db, None)


class _NullSession:
    """In-memory no-op AsyncSession stand-in for unit tests.

    `app.routers.arc` writes best-effort search history on every search. Tests
    that don't care about that behavior use this stub so they don't need a
    real Postgres container.
    """

    def add(self, *args, **kwargs) -> None:
        return None

    async def commit(self) -> None:
        return None

    async def rollback(self) -> None:
        return None

    async def refresh(self, *args, **kwargs) -> None:
        return None

    async def close(self) -> None:
        return None


@pytest_asyncio.fixture
async def unit_client() -> AsyncIterator:
    """ASGI client without DB. For router tests that don't touch the database."""
    import httpx

    from app.db.database import get_db
    from app.main import app

    async def _null_db():
        yield _NullSession()

    app.dependency_overrides[get_db] = _null_db
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://testserver") as ac:
        yield ac
    app.dependency_overrides.pop(get_db, None)
