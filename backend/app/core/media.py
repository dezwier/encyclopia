"""Topic and pack images on the shared lfd-media store (R2 bucket encyclopia-media).

Without MEDIA_BUCKET (dev, tests) they go to MEDIA_LOCAL_DIR. The API's image routes serve
them: a redirect when MEDIA_PUBLIC_URL is set, otherwise the bytes.
"""

from __future__ import annotations

from functools import lru_cache
from typing import Optional
from uuid import UUID

from fastapi import Response
from lfd_media import Cache, MediaConfig, MediaStore
from lfd_media.fastapi import serve

# Images are regenerated in place, so caches must not keep them for a year.
CACHE_CONTROL = Cache.DAY
FULL_TYPE = "image/png"
THUMB_TYPE = "image/jpeg"


@lru_cache
def get_media() -> MediaStore:
    return MediaStore(MediaConfig.from_env())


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


def image_response(key: str) -> Optional[Response]:
    """The stored image, or None when there is none."""
    media_type = THUMB_TYPE if key.endswith(".jpg") else FULL_TYPE
    return serve(get_media(), key, cache=CACHE_CONTROL, media_type=media_type)
