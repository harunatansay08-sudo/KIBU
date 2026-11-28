"""pytest fixtures and helpers shared by all tests.

Every test gets a brand-new temporary SQLite database, so tests never touch
the real instance/kibu.sqlite3 and never depend on each other.
CSRF protection stays ENABLED in tests, so the helpers below fetch a real
token from the session before every POST — just like a browser would.
"""

import os
import sys

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from kibu import create_app  # noqa: E402
from kibu.db import get_db  # noqa: E402

PASSWORD = "TestPass123"


@pytest.fixture
def app(tmp_path):
    app = create_app({
        "TESTING": True,
        "SECRET_KEY": "test-secret-key",
        "DATABASE": str(tmp_path / "test.sqlite3"),
        "UPLOAD_FOLDER": str(tmp_path / "uploads"),
        "SEED_DEMO": False,
    })
    os.makedirs(app.config["UPLOAD_FOLDER"], exist_ok=True)
    return app


@pytest.fixture
def client(app):
    return app.test_client()


@pytest.fixture
def make_client(app):
    """Create extra, independent browsers (e.g. one seeker + one employer)."""
    return lambda: app.test_client()


def csrf_token(client):
    with client.session_transaction() as sess:
        token = sess.get("_csrf_token")
    # The token is created when a page containing a form is rendered.
    # Logged-in users always see the logout form (on /about); anonymous users
    # see the login form (/login redirects logged-in users, so try both).
    for url in ("/about", "/login"):
        if token is not None:
            break
        client.get(url)
        with client.session_transaction() as sess:
            token = sess.get("_csrf_token")
    return token


def post(client, url, data=None, **kwargs):
    data = dict(data or {})
    data.setdefault("csrf_token", csrf_token(client))
    return client.post(url, data=data, **kwargs)


def register(client, role="seeker", email=None, name=None, password=PASSWORD):
    email = email or f"{role}@example.com"
    data = {"role": role, "email": email, "password": password, "password_confirm": password,
            "location": "Girne"}
    if role == "seeker":
        data["full_name"] = name or "Ayşe Yılmaz"
    else:
        data["company_name"] = name or "Deniz Yazılım"
    return post(client, "/register", data)


def login(client, email, password=PASSWORD):
    return post(client, "/login", {"email": email, "password": password})


def logout(client):
    return post(client, "/logout")


def create_job(client, **overrides):
    data = {"title": "Junior Python Developer", "company_name": "Deniz Yazılım", "location": "Lefkoşa",
            "employment_type": "full_time", "salary": "₺40.000", "tags": "Python, Flask",
            "description": "Flask ve SQLite ile web uygulamaları geliştirecek ekip arkadaşı arıyoruz."}
    data.update(overrides)
    return post(client, "/employer/jobs/new", data)


def db_one(app, sql, params=()):
    with app.app_context():
        return get_db().execute(sql, params).fetchone()


@pytest.fixture
def employer(make_client):
    c = make_client()
    register(c, "employer", "employer@example.com", "Deniz Yazılım")
    return c


@pytest.fixture
def seeker(make_client):
    c = make_client()
    register(c, "seeker", "seeker@example.com", "Ayşe Yılmaz")
    return c


@pytest.fixture
def job_id(app, employer):
    create_job(employer)
    return db_one(app, "SELECT id FROM jobs ORDER BY id DESC LIMIT 1")["id"]


@pytest.fixture
def application_id(app, seeker, job_id):
    post(seeker, f"/seeker/jobs/{job_id}/apply", {"note": "Merhaba, ilanınızla ilgileniyorum."})
    return db_one(app, "SELECT id FROM applications ORDER BY id DESC LIMIT 1")["id"]
