"""Shared account spec: session exchange, delete data, delete account."""

from lfd_account import Claims
from sqlmodel import select

from app.features.accounts.models import User
from app.features.knowledge_graph.node_models import KnowledgeNode, KnowledgeRequest
from app.features.platform.models import GenerationJob
from app.features.user_events.models import UserTopicEvent


def _firebase(monkeypatch, claims):
    monkeypatch.setattr(
        "app.features.accounts.firebase_auth.verify_firebase_id_token",
        lambda token: Claims(
            uid=claims["uid"],
            email=(claims.get("email") or "").lower() or None,
            email_verified=claims.get("email_verified", False),
            name=claims.get("name"),
        ),
    )


def _focus(client, auth):
    response = client.post("/api/v1/knowledge/focus", headers=auth, json={"topic": "Attention"})
    assert response.status_code == 200


def test_confirmed_email_change_reaches_the_app(client, monkeypatch, session):
    _firebase(monkeypatch, {"uid": "fb-1", "email": "old@example.com", "email_verified": True})
    client.post("/api/v1/auth/firebase", json={"id_token": "t"})
    _firebase(monkeypatch, {"uid": "fb-1", "email": "New@Example.com", "email_verified": True})
    response = client.post("/api/v1/auth/firebase", json={"id_token": "t"})
    assert response.json()["user"]["email"] == "new@example.com"


def test_unverified_email_does_not_overwrite(client, monkeypatch):
    _firebase(monkeypatch, {"uid": "fb-1", "email": "old@example.com", "email_verified": True})
    client.post("/api/v1/auth/firebase", json={"id_token": "t"})
    _firebase(monkeypatch, {"uid": "fb-1", "email": "other@example.com", "email_verified": False})
    response = client.post("/api/v1/auth/firebase", json={"id_token": "t"})
    assert response.json()["user"]["email"] == "old@example.com"


def test_second_firebase_account_for_same_email_is_refused(client, monkeypatch, session):
    _firebase(monkeypatch, {"uid": "fb-1", "email": "ada@example.com"})
    client.post("/api/v1/auth/firebase", json={"id_token": "t"})
    _firebase(monkeypatch, {"uid": "fb-2", "email": "ADA@example.com"})
    response = client.post("/api/v1/auth/firebase", json={"id_token": "t"})
    assert response.status_code == 409
    assert len(session.exec(select(User)).all()) == 1


def test_delete_data_keeps_account_and_shared_graph(client, auth, session, user):
    _focus(client, auth)
    assert client.delete("/api/v1/account/data", headers=auth).status_code == 204

    session.expire_all()
    assert session.get(User, user.id) is not None
    assert session.exec(select(UserTopicEvent)).all() == []
    assert session.exec(select(KnowledgeRequest)).all() == []
    assert session.exec(select(KnowledgeNode)).all() != []
    assert client.get("/api/v1/me", headers=auth).status_code == 200


def test_delete_account_removes_user_and_firebase_user(client, auth, session, user, monkeypatch):
    deleted = []
    monkeypatch.setattr(
        "app.api.v1.router.delete_firebase_user", lambda uid: deleted.append(uid)
    )
    _focus(client, auth)
    uid, user_id = user.firebase_uid, user.id

    assert client.delete("/api/v1/account", headers=auth).status_code == 204

    session.expire_all()
    assert session.get(User, user_id) is None
    assert deleted == [uid]
    assert session.exec(select(KnowledgeNode)).all() != []
    assert all(job.user_id is None for job in session.exec(select(GenerationJob)).all())
    assert client.get("/api/v1/me", headers=auth).status_code == 401
