"""Integration: health check + CORS middleware."""
from __future__ import annotations


async def test_health_returns_ok(unit_client):
    response = await unit_client.get("/api/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok", "service": "vybe"}


async def test_cors_headers_present(unit_client):
    response = await unit_client.options(
        "/api/health",
        headers={
            "Origin": "https://example.com",
            "Access-Control-Request-Method": "GET",
        },
    )
    # FastAPI CORS middleware should emit the access-control-allow-origin header
    assert response.headers.get("access-control-allow-origin") in {"*", "https://example.com"}


async def test_unknown_route_returns_404(unit_client):
    response = await unit_client.get("/api/does-not-exist")
    assert response.status_code == 404
