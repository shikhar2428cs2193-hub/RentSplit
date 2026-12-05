"""Tests for /api/settlements endpoints."""
import pytest


def _reg_login(client, name="TestUser", email="test@example.com", password="password123"):
    resp = client.post("/api/auth/register", json={"name": name, "email": email, "password": password})
    data = resp.get_json()
    return data.get("user"), data.get("access_token")


def _h(token):
    return {"Authorization": f"Bearer {token}"}


def setup_flat_expense(client, suffix=""):
    u1, t1 = _reg_login(client, name="A", email=f"a{suffix}@test.com")
    resp = client.post("/api/flats", json={"name": "StFlat"}, headers=_h(t1))
    flat = resp.get_json()["flat"]
    flat_id = flat["id"]
    code = flat["invite_code"]
    u2, t2 = _reg_login(client, name="B", email=f"b{suffix}@test.com")
    client.post("/api/flats/join", json={"invite_code": code}, headers=_h(t2))
    client.post("/api/expenses", json={
        "title": "Shared Dinner", "amount": 400, "paid_by_id": u1["id"]
    }, headers=_h(t1))
    return t1, t2, flat_id, u1["id"], u2["id"]


class TestSettlements:
    def test_create_settlement(self, client):
        t1, t2, flat_id, uid1, uid2 = setup_flat_expense(client, "1")
        r = client.post("/api/settlements", json={
            "payee_id": uid1, "amount": 200.0, "note": "My share"
        }, headers=_h(t2))
        assert r.status_code == 201
        data = r.get_json()
        assert data["success"] is True
        assert data["settlement"]["amount"] == 200.0

    def test_settle_yourself(self, client):
        t1, t2, flat_id, uid1, uid2 = setup_flat_expense(client, "2")
        r = client.post("/api/settlements", json={
            "payee_id": uid1, "amount": 100
        }, headers=_h(t1))
        assert r.status_code == 400

    def test_list_settlements(self, client):
        t1, t2, flat_id, uid1, uid2 = setup_flat_expense(client, "3")
        client.post("/api/settlements", json={"payee_id": uid1, "amount": 100}, headers=_h(t2))
        r = client.get("/api/settlements", headers=_h(t1))
        assert r.status_code == 200
        assert len(r.get_json()["settlements"]) >= 1

    def test_suggested_settlements(self, client):
        t1, t2, flat_id, uid1, uid2 = setup_flat_expense(client, "4")
        r = client.get("/api/settlements/suggested", headers=_h(t1))
        assert r.status_code == 200
        suggestions = r.get_json()["suggestions"]
        assert isinstance(suggestions, list)
        if suggestions:
            assert suggestions[0]["amount"] == 200.0

    def test_delete_settlement(self, client):
        t1, t2, flat_id, uid1, uid2 = setup_flat_expense(client, "5")
        resp = client.post("/api/settlements", json={"payee_id": uid1, "amount": 50}, headers=_h(t2))
        st_id = resp.get_json()["settlement"]["id"]
        r = client.delete(f"/api/settlements/{st_id}", headers=_h(t2))
        assert r.status_code == 200

        