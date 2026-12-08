"""App Check on the API (learnfromdata shared/app_check/SPEC.md): with enforcement on, the
enforced paths (AI generation, uploads) answer 403 app_check_failed without a valid token."""
from fastapi.testclient import TestClient
from lfd_app_check import AppCheck

from app.main import app

NODE = "00000000-0000-0000-0000-000000000000"


def _options():
    return next(m.kwargs for m in app.user_middleware if m.cls is AppCheck)


def _enforcing_client() -> TestClient:
    def verify(token: str) -> dict:
        if token != "good":
            raise ValueError("bad token")
        return {}

    return TestClient(AppCheck(app, **{**_options(), "enforce_now": True, "verify": verify}))


def test_an_enforced_path_needs_a_valid_token():
    client = _enforcing_client()
    for method, path in [
        ("POST", "/api/v1/knowledge/focus"),
        ("POST", f"/api/v1/knowledge/nodes/{NODE}/content"),
        ("POST", f"/api/v1/knowledge/nodes/{NODE}/image"),
        ("PUT", f"/api/v1/knowledge/nodes/{NODE}/packs/0/image"),
        ("PUT", "/api/v1/me/photo"),
    ]:
        for headers in ({}, {"X-Firebase-AppCheck": "forged"}):
            response = client.request(method, path, json={}, headers=headers)
            assert response.status_code == 403, (method, path)
            assert response.json()["code"] == "app_check_failed"


def test_other_paths_are_only_counted():
    client = _enforcing_client()
    assert client.get("/api/v1/config/app-version").status_code == 200
    assert client.get(f"/api/v1/knowledge/nodes/{NODE}/image").status_code != 403


def test_the_admin_and_internal_paths_are_exempt():
    assert "/api/v1/internal" in _options()["exempt"]


def test_request_without_token_passes_while_reporting(client):
    assert client.get("/api/v1/config/app-version").status_code == 200
