"""Topic and pack images on the shared lfd-media store (R2 bucket encyclopia-media).

Without MEDIA_BUCKET (dev, tests) images stay in Postgres as before.
With it, new images go to the bucket only, and the API's image routes serve from it:
a redirect when MEDIA_PUBLIC_URL is set, otherwise the bytes.

Images written before the bucket still sit in Postgres. At startup a background
sync copies the ones the bucket lacks; until it finishes, routes fall back to the
database. The database columns are cleared only later, by hand, once confirmed.
"""

from __future__ import annotations

import logging
import threading
from functools import lru_cache
from typing import Optional
from uuid import UUID

from fastapi import Response
from fastapi.responses import RedirectResponse
from lfd_media import MediaConfig, MediaStore

logger = logging.getLogger(__name__)

# Images are regenerated in place, so caches must not keep them for a year.
CACHE_CONTROL = "public, max-age=86400"
FULL_TYPE = "image/png"
THUMB_TYPE = "image/jpeg"

_synced = threading.Event()


@lru_cache
def get_media() -> MediaStore:
    return MediaStore(MediaConfig.from_env())


def on() -> bool:
    return get_media().uses_bucket


def node_key(node_id: UUID, variant: str) -> str:
    return f"nodes/{node_id}/{_name(variant)}"


def pack_key(node_id: UUID, pack_index: int, variant: str) -> str:
    return f"packs/{node_id}/{pack_index}/{_name(variant)}"


def _name(variant: str) -> str:
    return "thumb.jpg" if variant == "thumb" else "full.png"


def put_pair(full_key: str, thumb_key: str, full: bytes, thumb: bytes) -> None:
    store = get_media()
    store.put(full_key, full, content_type=FULL_TYPE, cache_control=CACHE_CONTROL)
    store.put(thumb_key, thumb, content_type=THUMB_TYPE, cache_control=CACHE_CONTROL)


def bucket_response(key: str) -> Optional[Response]:
    """The image from the bucket, or None when it is not (yet) there."""
    store = get_media()
    if not store.uses_bucket:
        return None
    if _synced.is_set() and store.config.public_url:
        return RedirectResponse(store.url(key), status_code=302)
    data = store.get(key)
    if data is None:
        return None
    media_type = THUMB_TYPE if key.endswith(".jpg") else FULL_TYPE
    return Response(content=data, media_type=media_type, headers={"Cache-Control": "private, max-age=86400"})


def sync_db_to_bucket() -> dict:
    """Copy images still only in Postgres to the bucket. Never overwrites."""
    from sqlmodel import Session, select

    from app.core.db import engine
    from app.features.knowledge_graph.node_models import KnowledgeNode
    from app.features.node_image.pack_models import KnowledgePackImage
    from app.features.node_image.resize import prepare_node_images

    store = get_media()
    counts = {"uploaded": 0, "present": 0, "failed": 0}
    try:
        have = {key for key, _ in store.list("nodes/")} | {key for key, _ in store.list("packs/")}
        with Session(engine) as session:
            node_ids = session.exec(select(KnowledgeNode.id).where(KnowledgeNode.image_bytes.is_not(None))).all()
            pack_ids = session.exec(
                select(KnowledgePackImage.node_id, KnowledgePackImage.pack_index).where(
                    KnowledgePackImage.image_bytes.is_not(None)
                )
            ).all()
        jobs = [(node_key(n, "full"), node_key(n, "thumb"), KnowledgeNode, (n,)) for n in node_ids]
        jobs += [(pack_key(n, i, "full"), pack_key(n, i, "thumb"), KnowledgePackImage, (n, i)) for n, i in pack_ids]
        for full_key, thumb_key, model, ident in jobs:
            if full_key in have and thumb_key in have:
                counts["present"] += 1
                continue
            try:
                with Session(engine) as session:
                    row = _row(session, model, ident)
                    full = bytes(row.image_bytes)
                    thumb = bytes(row.image_thumb_bytes) if row.image_thumb_bytes else prepare_node_images(full)[1]
                put_pair(full_key, thumb_key, full, thumb)
                counts["uploaded"] += 1
            except Exception:
                counts["failed"] += 1
                logger.warning("media sync %s failed", full_key, exc_info=True)
        if not counts["failed"]:
            _synced.set()
    except Exception:
        logger.warning("media sync to bucket failed", exc_info=True)
    logger.warning("media sync to bucket: %s", counts)
    return counts


def _row(session, model, ident):
    from sqlmodel import select

    if len(ident) == 1:
        return session.get(model, ident[0])
    node_id, pack_index = ident
    return session.exec(select(model).where(model.node_id == node_id, model.pack_index == pack_index)).one()


def start_background_sync() -> None:
    if on():
        threading.Thread(target=sync_db_to_bucket, name="media-sync", daemon=True).start()
