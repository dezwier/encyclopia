from __future__ import annotations

import json
import os

from sqlalchemy import func
from sqlmodel import Session, select

from app.core.config import get_settings
from app.core.errors import AppError
from app.core.security import create_access_token
from app.features.accounts.models import User

_firebase_ready = False


def firebase_admin_auth():
    """The firebase_admin.auth module, with the app initialized once."""
    global _firebase_ready
    settings = get_settings()
    if settings.firebase_auth_emulator_host:
        os.environ["FIREBASE_AUTH_EMULATOR_HOST"] = settings.firebase_auth_emulator_host
    if not settings.firebase_service_account_json and not settings.firebase_auth_emulator_host:
        raise AppError("AUTH_UNAVAILABLE", "Firebase is not configured", 503)
    import firebase_admin
    from firebase_admin import auth, credentials

    if not _firebase_ready:
        if settings.firebase_service_account_json:
            info = json.loads(settings.firebase_service_account_json)
            cred = credentials.Certificate(info)
            firebase_admin.initialize_app(cred)
        else:
            firebase_admin.initialize_app()
        _firebase_ready = True
    return auth


def verify_firebase_id_token(id_token: str) -> dict:
    return firebase_admin_auth().verify_id_token(id_token)


def exchange_firebase_token(session: Session, id_token: str) -> tuple[User, str]:
    decoded = verify_firebase_id_token(id_token)
    uid = decoded.get("uid") or decoded.get("user_id")
    if not uid:
        raise AppError("UNAUTHORIZED", "Firebase token has no uid", 401)
    email = (decoded.get("email") or "").strip().lower() or None
    user = session.exec(select(User).where(User.firebase_uid == uid)).first()
    if user is None:
        # The uid is the identity; an email that already has a user means a
        # second Firebase account for the same person.
        if email and session.exec(select(User).where(func.lower(User.email) == email)).first():
            raise AppError(
                "email_in_use",
                "This email already has an account. Sign in with your original method.",
                409,
            )
        user = User(
            firebase_uid=uid,
            email=email,
            display_name=decoded.get("name") or email,
            timezone="UTC",
        )
        session.add(user)
        session.flush()
    elif email and decoded.get("email_verified") and email != (user.email or "").lower():
        # How a confirmed email change in Firebase reaches the app.
        user.email = email
        session.add(user)
    return user, create_access_token(user.id)
