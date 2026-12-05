"""Tests for /api/flats endpoints."""
import pytest


def _reg_login(client, name="TestUser", email="test@example.com", password="password123"):
    resp = client.post("/api/auth/register", json={"name": name, "email": email, "password": password})
    data = resp.get_json()
    return data.get("user"), data.get("access_token")


def _h(token):
    return {"Authorization": f"Bearer {token}"}


class TestFlats:
    def test_create_flat(self, client):
        _, token = _reg_login(client)
        r = client.post("/api/flats", json={"name": "TestFlat"}, headers=_h(token))
        assert r.status_code == 201
        data = r.get_json()
        assert data["success"] is True
        assert data["flat"]["name"] == "TestFlat"
        assert "invite_code" in data["flat"]

    def test_create_flat_no_name(self, client):
        _, token = _reg_login(client, email="f2@test.com")
        r = client.post("/api/flats", json={}, headers=_h(token))
        assert r.status_code == 400

    def test_get_my_flat(self, client):
        _, token = _reg_login(client, email="myflat@test.com")
        client.post("/api/flats", json={"name": "MyFlat"}, headers=_h(token))
        r = client.get("/api/flats/my", headers=_h(token))
        assert r.status_code == 200
        assert r.get_json()["flat"]["name"] == "MyFlat"

    def test_get_my_flat_not_in_flat(self, client):
        _, token = _reg_login(client, email="alone@test.com")
        r = client.get("/api/flats/my", headers=_h(token))
        assert r.status_code == 404

    def test_join_flat(self, client):
        _, t1 = _reg_login(client, name="Owner", email="owner@test.com")
        resp = client.post("/api/flats", json={"name": "SharedFlat"}, headers=_h(t1))
        invite_code = resp.get_json()["flat"]["invite_code"]

        _, t2 = _reg_login(client, name="Joiner", email="joiner@test.com")
        r = client.post("/api/flats/join", json={"invite_code": invite_code}, headers=_h(t2))
        assert r.status_code == 200
        assert r.get_json()["success"] is True

    def test_join_invalid_code(self, client):
        _, token = _reg_login(client, email="inv@test.com")
        r = client.post("/api/flats/join", json={"invite_code": "ZZZZZZ"}, headers=_h(token))
        assert r.status_code == 404

    def test_join_already_member(self, client):
        _, token = _reg_login(client, email="already@test.com")
        resp = client.post("/api/flats", json={"name": "Flat"}, headers=_h(token))
        code = resp.get_json()["flat"]["invite_code"]
        r = client.post("/api/flats/join", json={"invite_code": code}, headers=_h(token))
        assert r.status_code == 409

    def test_leave_flat(self, client):
        _, token = _reg_login(client, email="leaver@test.com")
        client.post("/api/flats", json={"name": "LeaveFlat"}, headers=_h(token))
        r = client.post("/api/flats/leave", headers=_h(token))
        assert r.status_code == 200

    def test_get_flat_members(self, client):
        _, token = _reg_login(client, email="mem@test.com")
        resp = client.post("/api/flats", json={"name": "MemberFlat"}, headers=_h(token))
        flat_id = resp.get_json()["flat"]["id"]
        r = client.get(f"/api/flats/{flat_id}/members", headers=_h(token))
        assert r.status_code == 200
        assert len(r.get_json()["members"]) >= 1
