"""Tests for /api/expenses endpoints."""
import pytest


def _reg_login(client, name="TestUser", email="test@example.com", password="password123"):
    resp = client.post("/api/auth/register", json={"name": name, "email": email, "password": password})
    data = resp.get_json()
    return data.get("user"), data.get("access_token")


def _h(token):
    return {"Authorization": f"Bearer {token}"}


def setup_flat(client, suffix=""):
    u1, t1 = _reg_login(client, name="Payer", email=f"payer{suffix}@test.com")
    resp = client.post("/api/flats", json={"name": "ExpFlat"}, headers=_h(t1))
    flat = resp.get_json()["flat"]
    flat_id = flat["id"]
    code = flat["invite_code"]
    u2, t2 = _reg_login(client, name="Ower", email=f"ower{suffix}@test.com")
    client.post("/api/flats/join", json={"invite_code": code}, headers=_h(t2))
    return t1, t2, flat_id, u1["id"], u2["id"]


class TestExpenses:
    def test_add_equal_expense(self, client):
        t1, t2, flat_id, uid1, uid2 = setup_flat(client, "1")
        r = client.post("/api/expenses", json={
            "title": "Groceries", "amount": 200.0, "split_type": "equal",
            "paid_by_id": uid1, "category": "food"
        }, headers=_h(t1))
        assert r.status_code == 201
        data = r.get_json()
        assert data["success"] is True
        assert data["expense"]["amount"] == 200.0
        splits = data["expense"]["splits"]
        assert len(splits) == 2
        assert all(s["amount"] == 100.0 for s in splits)

    def test_add_expense_missing_title(self, client):
        t1, _, _, uid1, _ = setup_flat(client, "2")
        r = client.post("/api/expenses", json={"amount": 100}, headers=_h(t1))
        assert r.status_code == 400

    def test_add_expense_negative_amount(self, client):
        t1, _, _, uid1, _ = setup_flat(client, "3")
        r = client.post("/api/expenses", json={
            "title": "Bad", "amount": -50, "paid_by_id": uid1
        }, headers=_h(t1))
        assert r.status_code == 400

    def test_list_expenses(self, client):
        t1, t2, flat_id, uid1, uid2 = setup_flat(client, "4")
        client.post("/api/expenses", json={
            "title": "Rent", "amount": 1000, "paid_by_id": uid1
        }, headers=_h(t1))
        r = client.get("/api/expenses", headers=_h(t1))
        assert r.status_code == 200
        assert len(r.get_json()["expenses"]) >= 1

    def test_get_expense(self, client):
        t1, t2, flat_id, uid1, uid2 = setup_flat(client, "5")
        resp = client.post("/api/expenses", json={
            "title": "Electricity", "amount": 500, "paid_by_id": uid1
        }, headers=_h(t1))
        exp_id = resp.get_json()["expense"]["id"]
        r = client.get(f"/api/expenses/{exp_id}", headers=_h(t1))
        assert r.status_code == 200

    def test_delete_expense(self, client):
        t1, t2, flat_id, uid1, uid2 = setup_flat(client, "6")
        resp = client.post("/api/expenses", json={
            "title": "Delete me", "amount": 100, "paid_by_id": uid1
        }, headers=_h(t1))
        exp_id = resp.get_json()["expense"]["id"]
        r = client.delete(f"/api/expenses/{exp_id}", headers=_h(t1))
        assert r.status_code == 200

    def test_expense_summary(self, client):
        t1, t2, flat_id, uid1, uid2 = setup_flat(client, "7")
        client.post("/api/expenses", json={
            "title": "Water", "amount": 100, "paid_by_id": uid1
        }, headers=_h(t1))
        r = client.get("/api/expenses/summary", headers=_h(t1))
        assert r.status_code == 200
        balances = r.get_json()["balances"]
        assert isinstance(balances, list)
        total = sum(b["balance"] for b in balances)
        assert abs(total) < 0.01
