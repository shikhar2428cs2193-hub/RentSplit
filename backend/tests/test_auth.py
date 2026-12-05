"""Tests for /api/auth endpoints."""
import pytest


def _reg_login(client, name="TestUser", email="test@example.com", password="password123"):
    resp = client.post("/api/auth/register", json={"name": name, "email": email, "password": password})
    data = resp.get_json()
    return data.get("user"), data.get("access_token")


def _h(token):
    return {"Authorization": f"Bearer {token}"}


class TestAuth:
    def test_health_check(self, client):
        r = client.get("/api/health")
        assert r.status_code == 200
        assert r.get_json()["status"] == "healthy"

    def test_register_success(self, client):
        r = client.post("/api/auth/register", json={
            "name": "Alice", "email": "alice@test.com", "password": "secret123"
        })
        assert r.status_code == 201
        data = r.get_json()
        assert data["success"] is True
        assert "access_token" in data
        assert data["user"]["email"] == "alice@test.com"

    def test_register_duplicate_email(self, client):
        client.post("/api/auth/register", json={"name": "A", "email": "dup@test.com", "password": "pass123"})
        r = client.post("/api/auth/register", json={"name": "B", "email": "dup@test.com", "password": "pass123"})
        assert r.status_code == 409
        assert r.get_json()["success"] is False

    def test_register_missing_fields(self, client):
        r = client.post("/api/auth/register", json={"name": "No"})
        assert r.status_code == 400

    def test_register_short_password(self, client):
        r = client.post("/api/auth/register", json={"name": "X", "email": "x@test.com", "password": "123"})
        assert r.status_code == 400

    def test_login_success(self, client):
        client.post("/api/auth/register", json={"name": "Bob", "email": "bob@test.com", "password": "mypassword"})
        r = client.post("/api/auth/login", json={"email": "bob@test.com", "password": "mypassword"})
        assert r.status_code == 200
        data = r.get_json()
        assert data["success"] is True
        assert "access_token" in data

    def test_login_wrong_password(self, client):
        client.post("/api/auth/register", json={"name": "C", "email": "c@test.com", "password": "rightpass"})
        r = client.post("/api/auth/login", json={"email": "c@test.com", "password": "wrongpass"})
        assert r.status_code == 401

    def test_login_nonexistent(self, client):
        r = client.post("/api/auth/login", json={"email": "nobody@test.com", "password": "pass"})
        assert r.status_code == 401

    def test_get_me(self, client):
        user, token = _reg_login(client)
        r = client.get("/api/auth/me", headers=_h(token))
        assert r.status_code == 200
        assert r.get_json()["user"]["id"] == user["id"]

    def test_get_me_no_token(self, client):
        r = client.get("/api/auth/me")
        assert r.status_code == 401

    def test_update_me(self, client):
        _, token = _reg_login(client, name="OldName", email="upd@test.com")
        r = client.put("/api/auth/me", json={"name": "NewName"}, headers=_h(token))
        assert r.status_code == 200
        assert r.get_json()["user"]["name"] == "NewName"

    def test_change_password(self, client):
        _, token = _reg_login(client, email="pw@test.com", password="oldpass1")
        r = client.post("/api/auth/change-password", json={
            "old_password": "oldpass1", "new_password": "newpass1"
        }, headers=_h(token))
        assert r.status_code == 200
        r2 = client.post("/api/auth/login", json={"email": "pw@test.com", "password": "newpass1"})
        assert r2.status_code == 200
