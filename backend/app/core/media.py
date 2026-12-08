"""Topic and pack images on the shared lfd-media store (R2 bucket encyclopia-media).

Stored in the shared formats (learnfromdata shared/media/SPEC.md, "Formats"): ``full.webp``
(WebP q85 at its own size, at most 2048 px) and ``thumb.webp`` (512 px centre square).
Without MEDIA_BUCKET (dev, tests) they go to MEDIA_LOCAL_DIR. The API's image routes serve
them: a redirect when MEDIA_PUBLIC_URL is set, otherwise the bytes. The apps and the
database only know the API routes (``/knowledge/nodes/<id>/image/file``), never the keys.
"""

from __future__ import annotations

from functools import lru_cache
from uuid import UUID

from fastapi import Response
from lfd_media import Cache, MediaConfig, MediaStore
from lfd_media.fastapi import serve
from lfd_media.optimize import image_webp, thumbnail_webp

# Images are regenerated in place, so caches must not keep them for a year.
CACHE_CONTROL = Cache.DAY
IMAGE_TYPE = "image/webp"

FULL_NAME = "full.webp"
THUMB_NAME = "thumb.webp"
# Before the shared formats: full.png (1024 px PNG) and thumb.jpg (512 px JPEG).
# scripts/convert_images_webp.py converts them; the routes serve them until it has run.
LEGACY_NAMES = {FULL_NAME: "full.png", THUMB_NAME: "thumb.jpg"}

# WebP keys seen in the store: the legacy fallback costs one lookup per key per process.
_present: set[str] = set()


@lru_cache
def get_media() -> MediaStore:
    return MediaStore(MediaConfig.from_env())


def node_key(node_id: UUID, variant: str) -> str:
    return f"nodes/{node_id}/{_name(variant)}"


def pack_key(node_id: UUID, pack_index: int, variant: str) -> str:
    return f"packs/{node_id}/{pack_index}/{_name(variant)}"


def _name(variant: str) -> str:
    return THUMB_NAME if variant == "thumb" else FULL_NAME


def legacy_key(key: str) -> str | None:
    """The pre-WebP key of a full.webp / thumb.webp key, else None."""
    head, _, name = key.rpartition("/")
    old = LEGACY_NAMES.get(name)
    return f"{head}/{old}" if old else None


def image_pair(raw: bytes) -> tuple[bytes, bytes]:
    """(full, thumb) in the shared formats from one generated or uploaded image."""
    return image_webp(raw), thumbnail_webp(raw, square=True)


def put_pair(full_key: str, thumb_key: str, raw: bytes) -> None:
    """Store ``raw`` as the full and thumb WebP."""
    full, thumb = image_pair(raw)
    store = get_media()
    store.put(full_key, full, content_type=IMAGE_TYPE, cache_control=CACHE_CONTROL)
    store.put(thumb_key, thumb, content_type=IMAGE_TYPE, cache_control=CACHE_CONTROL)
    _present.update((full_key, thumb_key))


def image_response(key: str) -> Response | None:
    """The stored image, or None when there is none.

    An image not converted yet is served from its legacy full.png / thumb.jpg."""
    store = get_media()
    if key not in _present:
        if store.exists(key):
            _present.add(key)
        else:
            old = legacy_key(key)
            if old is not None and store.exists(old):
                key = old
    return serve(store, key, cache=CACHE_CONTROL)
