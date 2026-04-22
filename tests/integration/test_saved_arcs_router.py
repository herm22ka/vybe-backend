"""Integration tests for /api/saved-arcs (requires real Postgres)."""
from __future__ import annotations

import pytest

pytestmark = pytest.mark.integration


class TestSavedArcsCRUD:
    async def test_create_then_list(self, client):
        payload = {
            "user_id": "user-abc",
            "name": "My Sunrise",
            "arc_points": [{"x": 0, "y": 0.1}, {"x": 1, "y": 0.9}],
        }
        create = await client.post("/api/saved-arcs", json=payload)
        assert create.status_code == 201
        body = create.json()
        assert body["user_id"] == "user-abc"
        assert body["name"] == "My Sunrise"
        assert body["id"]

        listing = await client.get("/api/saved-arcs", params={"user_id": "user-abc"})
        assert listing.status_code == 200
        items = listing.json()
        assert len(items) == 1
        assert items[0]["id"] == body["id"]

    async def test_list_only_returns_requested_users_arcs(self, client):
        await client.post(
            "/api/saved-arcs",
            json={"user_id": "alice", "arc_points": [{"x": 0, "y": 0.5}]},
        )
        await client.post(
            "/api/saved-arcs",
            json={"user_id": "bob", "arc_points": [{"x": 0, "y": 0.8}]},
        )
        alice_arcs = await client.get("/api/saved-arcs", params={"user_id": "alice"})
        assert len(alice_arcs.json()) == 1
        assert alice_arcs.json()[0]["user_id"] == "alice"

    async def test_get_by_id(self, client):
        created = await client.post(
            "/api/saved-arcs",
            json={"user_id": "u", "arc_points": [{"x": 0, "y": 0.3}]},
        )
        arc_id = created.json()["id"]
        fetched = await client.get(f"/api/saved-arcs/{arc_id}")
        assert fetched.status_code == 200
        assert fetched.json()["id"] == arc_id

    async def test_get_unknown_id_returns_404(self, client):
        response = await client.get("/api/saved-arcs/00000000-0000-0000-0000-000000000000")
        assert response.status_code == 404

    async def test_get_invalid_uuid_returns_400(self, client):
        response = await client.get("/api/saved-arcs/not-a-uuid")
        assert response.status_code == 400

    async def test_delete_removes_arc(self, client):
        created = await client.post(
            "/api/saved-arcs",
            json={"user_id": "u", "arc_points": [{"x": 0, "y": 0.3}]},
        )
        arc_id = created.json()["id"]
        delete = await client.delete(f"/api/saved-arcs/{arc_id}")
        assert delete.status_code == 204

        fetched = await client.get(f"/api/saved-arcs/{arc_id}")
        assert fetched.status_code == 404

    async def test_create_requires_arc_points(self, client):
        response = await client.post(
            "/api/saved-arcs",
            json={"user_id": "u", "arc_points": []},
        )
        assert response.status_code == 400


class TestHistory:
    async def test_history_records_arc_search(
        self, client, respx_spotify, respx_spotify_auth
    ):
        search = await client.post(
            "/api/arc/search",
            json={
                "arc_points": [{"x": 0, "y": 0.2}, {"x": 1, "y": 0.8}],
                "user_id": "historian",
                "limit": 3,
            },
        )
        assert search.status_code == 200

        history = await client.get("/api/history", params={"user_id": "historian"})
        assert history.status_code == 200
        items = history.json()
        assert len(items) == 1
        assert items[0]["query_type"] == "arc"
        assert items[0]["user_id"] == "historian"

    async def test_history_is_empty_for_new_user(self, client):
        response = await client.get("/api/history", params={"user_id": "nobody"})
        assert response.status_code == 200
        assert response.json() == []
