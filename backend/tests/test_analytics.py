"""Usage events (shared lfd-analytics): the phone's endpoint, the server's steps, the admin page."""

from fastapi.testclient import TestClient
from lfd_account import Claims
from sqlalchemy import func, select

from app.core.analytics import analytics
from app.core.config import get_settings
from app.core.db import engine

KEY = "gateway-test-key-0123456789"


def _events(who=None, name=None) -> int:
    t = analytics.table
    q = select(func.count()).select_from(t)
    if who is not None:
        q = q.where(t.c.who == str(who))
    if name is not None:
        q = q.where(t.c.name == name)
    with engine.connect() as conn:
        return conn.execute(q).scalar_one()


def test_phone_events_before_and_after_sign_in(client: TestClient, auth, user):
    before = client.post("/api/v1/analytics/events", json={"events": [{"name": "app_open"}], "install_id": "abc"})
    assert before.status_code == 200 and before.json() == {"saved": 1}
    signed_in = client.post("/api/v1/analytics/events", json={"events": [{"name": "app_open"}]}, headers=auth)
    assert signed_in.json() == {"saved": 1}
    assert _events(who=user.id) == 1 and _events(who="i:abc") == 1

    bad = client.post("/api/v1/analytics/events", json={"events": [{"name": "Bad"}], "install_id": "abc"})
    assert bad.status_code == 422
    # A bad or expired token is not a 401: the event counts for the install.
    stale = {"Authorization": "Bearer nope"}
    assert client.post(
        "/api/v1/analytics/events", json={"events": [{"name": "app_open"}], "install_id": "abc"}, headers=stale
    ).json() == {"saved": 1}


def test_sign_up_and_topic_are_recorded_and_forgotten(client: TestClient, monkeypatch):
    monkeypatch.setattr(
        "app.features.accounts.firebase_auth.verify_firebase_id_token",
        lambda token: Claims(uid="fb-9", email="new@example.com", email_verified=True, provider="google.com"),
    )
    monkeypatch.setattr("app.api.v1.router.delete_firebase_user", lambda uid: None)
    body = client.post("/api/v1/auth/firebase", json={"id_token": "t"}).json()
    user_id = body["user"]["id"]
    auth = {"Authorization": f"Bearer {body['access_token']}"}
    client.post("/api/v1/auth/firebase", json={"id_token": "t"})  # signing in again is no sign-up
    assert _events(who=user_id, name="signed_up") == 1

    assert client.post("/api/v1/knowledge/focus", headers=auth, json={"topic": "Attention"}).status_code in (200, 202)
    assert _events(who=user_id, name="topic_opened") == 1

    assert client.delete("/api/v1/account", headers=auth).status_code == 204
    assert _events(who=user_id) == 0


def test_admin_analytics_page(client: TestClient, user, monkeypatch):
    client.post("/api/v1/analytics/events", json={"events": [{"name": "app_open"}], "install_id": "abc"})
    monkeypatch.setattr(get_settings(), "admin_gateway_key", KEY)
    monkeypatch.setattr(get_settings(), "admin_gateway_user_email", "nobody@example.com")
    gateway = {"X-Admin-Gateway-Key": KEY}

    active = client.get("/api/v1/admin/lfd/analytics/active", params={"days": 30}, headers=gateway)
    assert active.status_code == 200 and active.json()["dau"] >= 1
    events = client.get("/api/v1/admin/lfd/analytics/events", params={"days": 7}, headers=gateway).json()
    assert any(e["name"] == "app_open" for e in events["items"])


def test_prune_is_a_scheduled_job():
    from app.cron.__main__ import scheduler

    job = scheduler().job("analytics_prune")
    assert job.enabled is True and job.params == {"keep_days": 400}
