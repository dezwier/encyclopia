"""Profile photo upload and serve (Postgres bytes, API path as photo_url)."""

from __future__ import annotations

from lfd_media.optimize import thumbnail_webp
from sqlmodel import Session

from app.core.errors import not_found
from app.features.accounts.models import User
from app.features.accounts.profile import merge_profile_prefs
from app.features.node_image.validate import read_image_upload

PHOTO_PATH = "/me/photo"
MAX_UPLOAD_BYTES = 5 * 1024 * 1024


def photo_type(data: bytes) -> str:
    """WebP (the shared avatar format), or JPEG for photos stored before it."""
    return "image/webp" if data[:4] == b"RIFF" and data[8:12] == b"WEBP" else "image/jpeg"


def photo_bytes_for(user: User) -> tuple[bytes, str]:
    if user.photo_bytes:
        data = bytes(user.photo_bytes)
        return data, photo_type(data)
    raise not_found("Profile photo not found")


def store_uploaded_photo(session: Session, user: User, raw: bytes, *, content_type: str | None) -> dict:
    payload = read_image_upload(raw, content_type=content_type, max_bytes=MAX_UPLOAD_BYTES)
    # The shared avatar format: a 512 px centre square WebP (lfd_media.optimize).
    user.photo_bytes = thumbnail_webp(payload, square=True)
    user.preferences = merge_profile_prefs(user.preferences, {"photo_url": PHOTO_PATH})
    session.add(user)
    session.flush()
    return {"photo_url": PHOTO_PATH}


def clear_photo(session: Session, user: User) -> dict:
    user.photo_bytes = None
    user.preferences = merge_profile_prefs(user.preferences, {"photo_url": None})
    session.add(user)
    session.flush()
    return {"photo_url": None}


def clear_photo_bytes_if_external_url(user: User, photo_url: str | None) -> None:
    """Clear stored bytes when photo_url is removed or set to a non-API URL."""
    text = str(photo_url).strip() if photo_url is not None else ""
    if not text:
        user.photo_bytes = None
        return
    if text == PHOTO_PATH or text.endswith(PHOTO_PATH):
        return
    user.photo_bytes = None

