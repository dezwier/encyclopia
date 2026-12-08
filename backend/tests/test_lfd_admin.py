"""The shared admin pages (lfd-admin): Users and Ops, through the admin gateway key."""

import pytest
from fastapi.testclient import TestClient
from sqlmodel import Session

from app.core.config import get_settings
from app.features.accounts.models import User

KEY = "gateway-test-key-0123456789"
BASE = "/api/v1/admin/lfd"


@pytest.fixture
def gateway(client: TestClient, user, monkeypatch):
    monkeypatch.setattr(get_settings(), "admin_gateway_key", KEY)
    monkeypatch.setattr(get_settings(), "admin_gateway_user_email", "nobody@example.com")
    client.headers["X-Admin-Gateway-Key"] = KEY
    return client


def test_only_the_gateway_gets_in(client: TestClient, monkeypatch):
    monkeypatch.setattr(get_settings(), "admin_gateway_key", KEY)
    assert client.get(f"{BASE}/users").status_code == 401
    assert client.get(f"{BASE}/users", headers={"X-Admin-Gateway-Key": "wrong"}).status_code == 401


def test_users_with_uuid_ids(gateway: TestClient, user, other_user):
    body = gateway.get(f"{BASE}/users").json()
    assert body["total"] == 2 and body["has_admin"] is True
    ada = next(i for i in body["items"] if i["email"] == "ada@example.com")
    assert ada["id"] == str(user.id) and ada["name"] == "Ada" and ada["columns"]["Time zone"] == "Europe/Brussels"
    assert gateway.patch(f"{BASE}/users/{user.id}", json={"is_admin": True}).json()["is_admin"] is True


def test_delete_removes_the_rows_then_the_firebase_user(gateway: TestClient, other_user, session, monkeypatch):
    from app.features.admin import api

    deleted, row_left_at_firebase = [], []
    user_id = other_user.id

    def delete_firebase(uid):
        with Session(session.get_bind()) as other:
            row_left_at_firebase.append(other.get(User, user_id))
        deleted.append(uid)

    monkeypatch.setattr(api, "delete_firebase_user", delete_firebase)
    assert gateway.delete(f"{BASE}/users/{other_user.id}").status_code == 204
    assert deleted == ["grace"]
    assert row_left_at_firebase == [None]
    assert all(i["email"] != "grace@example.com" for i in gateway.get(f"{BASE}/users").json()["items"])


def test_ops_edits_scheduled_jobs_that_the_cron_runner_reads(gateway: TestClient):
    from app.cron.__main__ import scheduler

    body = gateway.get(f"{BASE}/ops").json()
    assert body["editable"] is True
    job = next(j for j in body["scheduled"] if j["id"] == "ranking_daily")
    entry = {"enabled": False, "schedule": "45 4 * * *", "params": job["params"]}
    assert gateway.put(f"{BASE}/ops/scheduled/ranking_daily", json=entry).status_code == 200
    assert scheduler().job("ranking_daily").schedule == "45 4 * * *"
    assert scheduler().job("ranking_daily").enabled is False
    assert gateway.delete(f"{BASE}/ops/scheduled/ranking_daily").status_code == 204
    assert scheduler().job("ranking_daily").schedule == job["default"]["schedule"]
