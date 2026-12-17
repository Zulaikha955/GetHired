"""End-to-end API tests with FastAPI's TestClient (no server needed)."""
import uuid

import pytest
from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)

RESUME = """EDUCATION
BS Computer Science, Example University
PROJECTS
Parking detector with YOLOv8 and OpenCV, served with FastAPI
SKILLS
Python, PyTorch, Machine Learning, Git"""


def register(email=None):
    email = email or f"user-{uuid.uuid4().hex[:8]}@test.com"
    r = client.post("/auth/register", json={"email": email, "name": "Test", "password": "secret123"})
    assert r.status_code == 200, r.text
    return {"Authorization": f"Bearer {r.json()['access_token']}"}


@pytest.fixture
def auth():
    headers = register()
    r = client.post("/user/resume-text", json={"resume_text": RESUME}, headers=headers)
    assert r.status_code == 200, r.text
    return headers


def test_sample_jobs_seeded_on_startup():
    assert len(client.get("/jobs").json()) == 6


def test_protected_endpoints_need_login():
    for method, url in [("get", "/user/me"), ("get", "/user/matches"), ("get", "/user/resume"),
                        ("get", "/user/applications"), ("post", "/jobs/1/apply"),
                        ("get", "/jobs/1/match-reasoning")]:
        assert getattr(client, method)(url).status_code == 401, url


def test_token_in_url_no_longer_works(auth):
    token = auth["Authorization"].split()[1]
    assert client.get(f"/user/me?token={token}").status_code == 401


def test_bad_token_rejected():
    assert client.get("/user/me", headers={"Authorization": "Bearer not-a-real-token"}).status_code == 401


def test_login_and_me():
    email = f"login-{uuid.uuid4().hex[:8]}@test.com"
    register(email)
    assert client.post("/auth/login", json={"email": email, "password": "wrong"}).status_code == 401
    r = client.post("/auth/login", json={"email": email, "password": "secret123"})
    headers = {"Authorization": f"Bearer {r.json()['access_token']}"}
    assert client.get("/user/me", headers=headers).json()["email"] == email


def test_matches(auth):
    data = client.get("/user/matches", headers=auth).json()
    top = data["matches"][0]
    assert top["title"] == "ML Engineer" and top["match_score"] == 100


def test_apply_once(auth):
    assert client.post("/jobs/2/apply", headers=auth).status_code == 200
    assert client.post("/jobs/2/apply", headers=auth).status_code == 400  # duplicate
    assert client.get("/user/applications", headers=auth).json()["total_applications"] == 1
    assert client.post("/jobs/999/apply", headers=auth).status_code == 404


def test_match_reasoning_without_gemini_uses_rules(auth):
    r = client.get("/jobs/5/match-reasoning", headers=auth).json()
    assert r["reasoning"]["source"] == "rules"
    assert r["missing_skills"] == ["PostgreSQL", "API Design"]


def test_admin_only_for_admins(auth):
    assert client.post("/admin/seed-jobs").status_code == 401
    assert client.post("/admin/seed-jobs", headers=auth).status_code == 403
    admin = register("admin@test.com")
    r = client.post("/admin/seed-jobs", headers=admin)
    assert r.status_code == 200 and "already exist" in r.json()["message"]
