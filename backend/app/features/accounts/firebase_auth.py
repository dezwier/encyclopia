"""Firebase sign-in for the accounts feature, on the shared lfd-account package.

Contract: learnfromdata shared/account/SPEC.md.
"""

from __future__ import annotations

import os

from lfd_account import (
    Claims,
    EmailInUse,
    FirebaseUnavailable,
    InvalidToken,
    delete_user,
    firebase_app,
    sign_in,
    verify_id_token,
)
from sqlalchemy import func
from sqlmodel import Session, select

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
    """Delete the Firebase user before the app rows; a failure deletes nothing."""
    if not uid:
        return
    _firebase()
    try:
        delete_user(uid)
    except Exception as exc:
        raise AppError(
            "AUTH_UNAVAILABLE", "Could not delete the sign-in. Nothing was deleted; try again.", 502
        ) from exc


def exchange_firebase_token(session: Session, id_token: str) -> tuple[User, str]:
    claims = verify_firebase_id_token(id_token)
    try:
        user = sign_in(
            claims,
            by_uid=lambda uid: session.exec(select(User).where(User.firebase_uid == uid)).first(),
            by_email=lambda email: session.exec(
                select(User).where(func.lower(User.email) == email)
            ).first(),
            create=lambda c: User(
                firebase_uid=c.uid, email=c.email, display_name=c.name or c.email, timezone="UTC"
            ),
        ).user
    except EmailInUse as exc:
        raise AppError(
            "email_in_use",
            "This email already has an account. Sign in with your original method.",
            409,
        ) from exc
    session.add(user)
    session.flush()
    return user, create_access_token(user.id)
