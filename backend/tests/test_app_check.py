"""App Check (learnfromdata shared/app_check/SPEC.md): report only, since the web build sends no token."""
from lfd_app_check import AppCheck

from app.main import app


def _app_check():
    return next(m for m in app.user_middleware if m.cls is AppCheck)


def test_app_check_reports_and_enforces_nothing():
    kwargs = _app_check().kwargs
    assert kwargs["enforce"] == []
    assert "/api/v1/internal" in kwargs["exempt"]


def test_request_without_token_passes(client):
    assert client.get("/api/v1/config/app-version").status_code == 200
