"""Profile avatars: one of the shared ids, never an uploaded photo (learnfromdata shared/account, Avatars)."""

from lfd_account import AVATAR_IDS, fallback_avatar

from app.features.accounts.models import User


def test_me_has_the_fallback_avatar_until_one_is_picked(client, auth, user: User):
    body = client.get("/api/v1/me", headers=auth).json()
    assert body["avatar"] == fallback_avatar(user.id)
    assert body["avatar"] in AVATAR_IDS
    assert "photo_url" not in body


def test_patch_me_sets_and_clears_the_avatar(client, auth, session, user: User):
    response = client.patch("/api/v1/me", headers=auth, json={"avatar": "a07"})
    assert response.status_code == 200
    assert response.json()["avatar"] == "a07"
    session.refresh(user)
    assert user.preferences["profile"]["avatar"] == "a07"
    assert client.get("/api/v1/me", headers=auth).json()["avatar"] == "a07"

    # Other profile fields leave the avatar alone.
    assert client.patch("/api/v1/me", headers=auth, json={"full_name": "Ada L"}).json()["avatar"] == "a07"

    cleared = client.patch("/api/v1/me", headers=auth, json={"avatar": None})
    assert cleared.json()["avatar"] == fallback_avatar(user.id)


def test_patch_me_rejects_an_unknown_avatar(client, auth, session, user: User):
    for value in ("a25", "https://example.com/me.png", ""):
        response = client.patch("/api/v1/me", headers=auth, json={"avatar": value})
        assert response.status_code == 422, value
    session.refresh(user)
    assert "avatar" not in (user.preferences.get("profile") or {})


def test_photo_endpoints_are_gone(client, auth):
    assert client.get("/api/v1/me/photo", headers=auth).status_code in (404, 405)
    assert client.put("/api/v1/me/photo", headers=auth, files={"file": ("a.png", b"x", "image/png")}).status_code in (404, 405)
