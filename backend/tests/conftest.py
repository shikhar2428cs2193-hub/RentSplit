import pytest
from app import create_app, db as _db
from app.config import TestConfig


@pytest.fixture(scope="session")
def app():
    app = create_app(TestConfig)
    with app.app_context():
        _db.create_all()
        yield app
        _db.drop_all()


@pytest.fixture(scope="function")
def client(app):
    with app.test_client() as client:
        yield client


@pytest.fixture(scope="function", autouse=True)
def clean_db(app):
    with app.app_context():
        yield
        _db.session.rollback()
        for table in reversed(_db.metadata.sorted_tables):
            _db.session.execute(table.delete())
        _db.session.commit()


def reg_login(client, name="TestUser", email="test@example.com", password="password123"):
    """Helper: register user and return (user_data, token)."""
    resp = client.post("/api/auth/register", json={"name": name, "email": email, "password": password})
    data = resp.get_json()
    return data.get("user"), data.get("access_token")


def auth_headers(token):
    return {"Authorization": f"Bearer {token}"}
