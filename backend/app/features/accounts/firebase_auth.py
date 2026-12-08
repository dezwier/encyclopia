"""Firebase sign-in for the accounts feature, on the shared lfd-account package.

Contract: learnfromdata shared/account/SPEC.md.
"""

from __future__ import annotations

import contextlib
import os

from lfd_account import (
    Claims,
    EmailInUse,
    FirebaseUnavailable,
    InvalidToken,
    delete_user_after_rows,
    firebase_app,
    sign_in_with_token,
    verify_id_token,
)
from sqlmodel import Session

from app.core.analytics import analytics
from app.core.config import get_settings
from app.core.errors import AppError
from app.core.security import create_access_token
from app.features.accounts.models import User


def _firebase() -> None:
    """Start Firebase Admin from settings (key JSON or the Auth emulator)."""
    settings = get_settings()
    if settings.firebase_auth_emulator_host:
        os.environ["FIREBASE_AUTH_EMULATOR_HOST"] = settings.firebase_auth_emulator_host
    if not settings.firebase_service_account_json and not settings.firebase_auth_emulator_host:
        raise AppError("AUTH_UNAVAILABLE", "Firebase is not configured", 503)
    try:
        firebase_app(settings.firebase_service_account_json or None)
    except FirebaseUnavailable as exc:
        raise AppError("AUTH_UNAVAILABLE", str(exc), 503) from exc


def verify_firebase_id_token(id_token: str) -> Claims:
    _firebase()
    try:
        return verify_id_token(id_token)
    except InvalidToken as exc:
        raise AppError("UNAUTHORIZED", str(exc), 401) from exc


def delete_firebase_user(uid: str | None) -> None:
    """Delete the Firebase user once the account's rows are committed (lfd-account SPEC).

    A failure is logged, never raised: the rows are gone, so the deletion succeeded.
    """
    with contextlib.suppress(AppError):
        _firebase()  # without Firebase configured, the shared call below fails and logs
    delete_user_after_rows(uid)


def exchange_firebase_token(session: Session, id_token: str) -> tuple[User, str]:
    """Find or create the user of a Firebase ID token (shared lfd-account rules) and a session."""
    providers: list[str | None] = []

    def create(c: Claims) -> User:
        providers.append(c.provider)
        return User(firebase_uid=c.uid, email=c.email, display_name=c.name or c.email, timezone="UTC")

    try:
        result = sign_in_with_token(
            session,
            id_token,
            model=User,
            verify=lambda token: verify_firebase_id_token(token),
            create=create,
        )
    except EmailInUse as exc:
        raise AppError(
            "email_in_use",
            "This email already has an account. Sign in with your original method.",
            409,
        ) from exc
    user = result.user
    if result.created:
        analytics.track(user.id, "signed_up", {"provider": providers[0] if providers else None})
    return user, create_access_token(user.id)
