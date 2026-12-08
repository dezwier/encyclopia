"""Convert stored images to the shared formats (learnfromdata shared/media/SPEC.md, "Formats").

Topic and pack images: every ``nodes/<id>/`` and ``packs/<id>/<n>/`` folder in the media
store with a legacy ``full.png`` / ``thumb.jpg`` gets ``full.webp`` + ``thumb.webp`` (made
from the PNG, else the JPEG). Profile photos: JPEG ``users.photo_bytes`` become the 512 px
WebP square. Idempotent: what is already WebP is skipped.

The database holds no keys (image_url is the API route, ``/knowledge/nodes/<id>/image/file``),
so it needs no update for the images; the script checks that and reports any that differ.
The API routes serve the legacy files until the WebP exists, then the WebP.

    python -m scripts.convert_images_webp --dry-run      # count only, changes nothing
    python -m scripts.convert_images_webp                # convert
    python -m scripts.convert_images_webp --delete-old   # convert, then delete the legacy
                                                         # files of every converted folder

The apps never ask the bucket for a legacy name themselves (they use the API routes, which
redirect to the WebP), but a redirect to the legacy file may sit in a cache for up to a day
(Cache.DAY): run --delete-old a day after the conversion.
"""

from __future__ import annotations

import argparse
import sys
from collections import defaultdict

from lfd_media.optimize import thumbnail_webp
from sqlmodel import Session, select

from app.core import media
from app.core.db import engine
from app.features.accounts.models import User
from app.features.accounts.photo import photo_type
from app.features.knowledge_graph.node_models import KnowledgeNode
from app.features.node_image.pack_models import KnowledgePackImage
from app.model_registry import register_models

PREFIXES = ("nodes/", "packs/")
LEGACY = {old: new for new, old in media.LEGACY_NAMES.items()}  # full.png -> full.webp


def say(message: str) -> None:
    print(message, flush=True)


def folders(store) -> dict[str, set[str]]:
    """folder -> file names in it, for every image folder in the store."""
    found: dict[str, set[str]] = defaultdict(set)
    for prefix in PREFIXES:
        for key, _ in store.list(prefix):
            folder, _, name = key.rpartition("/")
            found[folder].add(name)
    return found


def convert_images(store, *, dry_run: bool, delete_old: bool) -> dict[str, int]:
    counts = defaultdict(int)
    for folder, names in sorted(folders(store).items()):
        legacy = sorted(n for n in names if n in LEGACY)
        if not legacy:
            continue
        done = {media.FULL_NAME, media.THUMB_NAME} <= names
        if done:
            counts["already_webp"] += 1
        else:
            source_name = "full.png" if "full.png" in names else legacy[0]
            counts["to_convert"] += 1
            if not dry_run:
                raw = store.get(f"{folder}/{source_name}")
                if raw is None:
                    say(f"MISSING {folder}/{source_name}")
                    counts["failed"] += 1
                    continue
                try:
                    media.put_pair(f"{folder}/{media.FULL_NAME}", f"{folder}/{media.THUMB_NAME}", raw)
                except Exception as exc:  # noqa: BLE001 - report it and go on
                    say(f"FAILED {folder}/{source_name}: {exc}")
                    counts["failed"] += 1
                    continue
                counts["converted"] += 1
                done = True
                say(f"converted {folder} ({len(raw)} bytes {source_name})")
        if delete_old and done:
            counts["old_to_delete"] += len(legacy)
            if not dry_run:
                for name in legacy:
                    if store.delete(f"{folder}/{name}"):
                        counts["old_deleted"] += 1
    return counts


def check_references(session: Session) -> dict[str, int]:
    """Image paths in the database: API routes, never bucket keys or file names."""
    counts = defaultdict(int)
    rows = [
        *session.exec(select(KnowledgeNode.id, KnowledgeNode.image_url).where(KnowledgeNode.image_url.is_not(None))),
        *session.exec(
            select(KnowledgePackImage.node_id, KnowledgePackImage.image_url).where(
                KnowledgePackImage.image_url.is_not(None)
            )
        ),
    ]
    for owner, url in rows:
        counts["db_image_urls"] += 1
        if any(ext in url for ext in (".png", ".jpg", ".jpeg")) or not url.startswith("/knowledge/nodes/"):
            counts["db_image_urls_unexpected"] += 1
            say(f"UNEXPECTED image_url for {owner}: {url}")
    return counts


def convert_photos(session: Session, *, dry_run: bool) -> dict[str, int]:
    counts = defaultdict(int)
    users = session.exec(select(User).where(User.photo_bytes.is_not(None))).all()
    for user in users:
        data = bytes(user.photo_bytes)
        if photo_type(data) == "image/webp":
            counts["photos_already_webp"] += 1
            continue
        counts["photos_to_convert"] += 1
        if dry_run:
            continue
        try:
            user.photo_bytes = thumbnail_webp(data, square=True)
        except Exception as exc:  # noqa: BLE001
            say(f"FAILED photo of user {user.id}: {exc}")
            counts["photos_failed"] += 1
            continue
        session.add(user)
        session.commit()
        counts["photos_converted"] += 1
    return counts


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--dry-run", action="store_true", help="count only, change nothing")
    parser.add_argument("--delete-old", action="store_true", help="delete full.png / thumb.jpg once converted")
    args = parser.parse_args(argv)

    register_models()
    store = media.get_media()
    say(f"store: {store.config.bucket or store.config.local_dir}  dry_run={args.dry_run} delete_old={args.delete_old}")
    counts = convert_images(store, dry_run=args.dry_run, delete_old=args.delete_old)
    with Session(engine) as session:
        counts.update(check_references(session))
        counts.update(convert_photos(session, dry_run=args.dry_run))
    say("summary: " + " ".join(f"{k}={v}" for k, v in sorted(counts.items())))
    return 1 if counts.get("failed") or counts.get("photos_failed") else 0


if __name__ == "__main__":
    sys.exit(main())
