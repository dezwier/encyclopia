"""Images live only on the shared lfd-media store, as full.webp + thumb.webp."""

import io

from lfd_media import MediaConfig, MediaStore
from PIL import Image

from app.core import media
from app.features.accounts.models import User
from app.features.knowledge_graph.node_models import KnowledgeNode
from app.features.node_image.service import image_path_for, store_generated_image
from scripts import convert_images_webp


def _missing() -> Exception:
    error = Exception("NoSuchKey")
    error.response = {"Error": {"Code": "NoSuchKey"}}
    return error


class FakeS3:
    def __init__(self):
        self.objects = {}

    def put_object(self, Bucket, Key, Body, ContentType, **extra):
        self.objects[Key] = (Body, ContentType)

    def get_object(self, Bucket, Key):
        if Key not in self.objects:
            raise _missing()
        return {"Body": io.BytesIO(self.objects[Key][0])}

    def head_object(self, Bucket, Key):
        if Key not in self.objects:
            raise _missing()
        return {}

    def delete_object(self, Bucket, Key):
        self.objects.pop(Key, None)

    def list_objects_v2(self, Bucket, Prefix, ContinuationToken=None):
        return {"Contents": [{"Key": k} for k in self.objects if k.startswith(Prefix)], "IsTruncated": False}


def _png(size=(64, 64), fmt="PNG") -> bytes:
    out = io.BytesIO()
    Image.new("RGB", size, (200, 30, 30)).save(out, format=fmt)
    return out.getvalue()


def _bucket(monkeypatch, public_url=""):
    s3 = FakeS3()
    store = MediaStore(
        MediaConfig(bucket="encyclopia-media", access_key_id="k", secret_access_key="s", public_url=public_url),
        client=s3,
    )
    monkeypatch.setattr(media, "get_media", lambda: store)
    return s3


def test_bucket_image_redirects_to_public_origin(client, auth, session, monkeypatch):
    s3 = _bucket(monkeypatch, public_url="https://media.example")
    node = KnowledgeNode(name="Attention", name_key="attention", description="d")
    session.add(node)
    session.commit()
    store_generated_image(node, _png())
    session.add(node)
    session.commit()

    assert set(s3.objects) == {f"nodes/{node.id}/full.webp", f"nodes/{node.id}/thumb.webp"}
    url = f"/api/v1/knowledge/nodes/{node.id}/image/file?variant=thumb"
    served = client.get(url, headers=auth, follow_redirects=False)
    assert served.status_code == 302
    assert served.headers["location"] == f"https://media.example/nodes/{node.id}/thumb.webp"


def test_missing_image_is_404(client, auth, session, monkeypatch):
    _bucket(monkeypatch)
    node = KnowledgeNode(name="Attention", name_key="attention", description="d")
    session.add(node)
    session.commit()
    assert client.get(f"/api/v1/knowledge/nodes/{node.id}/image/file", headers=auth).status_code == 404


def test_new_image_goes_to_bucket_only(client, auth, session, monkeypatch):
    s3 = _bucket(monkeypatch)
    node = KnowledgeNode(name="Attention", name_key="attention", description="d")
    session.add(node)
    session.commit()
    store_generated_image(node, _png())
    session.add(node)
    session.commit()
    session.refresh(node)

    assert node.image_url == image_path_for(node.id)
    assert s3.objects[f"nodes/{node.id}/full.webp"][1] == "image/webp"
    served = client.get(f"/api/v1/knowledge/nodes/{node.id}/image/file", headers=auth)
    assert served.status_code == 200 and served.content == s3.objects[f"nodes/{node.id}/full.webp"][0]


def test_full_keeps_its_size_and_thumb_is_a_512_square(session, monkeypatch):
    s3 = _bucket(monkeypatch)
    node = KnowledgeNode(name="Attention", name_key="attention", description="d")
    session.add(node)
    session.commit()
    store_generated_image(node, _png((1200, 900)))

    full = Image.open(io.BytesIO(s3.objects[f"nodes/{node.id}/full.webp"][0]))
    thumb = Image.open(io.BytesIO(s3.objects[f"nodes/{node.id}/thumb.webp"][0]))
    assert (full.format, full.size) == ("WEBP", (1200, 900))
    assert (thumb.format, thumb.size) == ("WEBP", (512, 512))


def _legacy_node(session, s3):
    node = KnowledgeNode(name="Attention", name_key="attention", description="d")
    node.image_url = image_path_for(node.id)
    session.add(node)
    session.commit()
    s3.objects[f"nodes/{node.id}/full.png"] = (_png((1024, 1024)), "image/png")
    s3.objects[f"nodes/{node.id}/thumb.jpg"] = (_png((512, 512), "JPEG"), "image/jpeg")
    return node


def test_legacy_images_are_served_until_converted(client, auth, session, monkeypatch):
    s3 = _bucket(monkeypatch, public_url="https://media.example")
    node = _legacy_node(session, s3)
    url = f"/api/v1/knowledge/nodes/{node.id}/image/file"

    for variant, old in (("full", "full.png"), ("thumb", "thumb.jpg")):
        served = client.get(f"{url}?variant={variant}", headers=auth, follow_redirects=False)
        assert served.headers["location"] == f"https://media.example/nodes/{node.id}/{old}"

    assert convert_images_webp.main([]) == 0
    for variant in ("full", "thumb"):
        served = client.get(f"{url}?variant={variant}", headers=auth, follow_redirects=False)
        assert served.headers["location"] == f"https://media.example/nodes/{node.id}/{variant}.webp"


def test_backfill_converts_idempotently_and_deletes_old_only_on_request(session, monkeypatch, user: User):
    s3 = _bucket(monkeypatch)
    node = _legacy_node(session, s3)
    s3.objects[f"packs/{node.id}/2/full.png"] = (_png((1024, 1024)), "image/png")
    s3.objects[f"packs/{node.id}/2/thumb.jpg"] = (_png((512, 512), "JPEG"), "image/jpeg")
    user.photo_bytes = _png((600, 400), "JPEG")
    session.add(user)
    session.commit()

    before = dict(s3.objects)
    assert convert_images_webp.main(["--dry-run", "--delete-old"]) == 0
    assert s3.objects == before

    assert convert_images_webp.main([]) == 0
    for folder in (f"nodes/{node.id}", f"packs/{node.id}/2"):
        assert s3.objects[f"{folder}/full.webp"][1] == "image/webp"
        assert s3.objects[f"{folder}/thumb.webp"][1] == "image/webp"
        assert f"{folder}/full.png" in s3.objects and f"{folder}/thumb.jpg" in s3.objects
    session.refresh(user)
    assert bytes(user.photo_bytes)[8:12] == b"WEBP"

    converted = dict(s3.objects)
    assert convert_images_webp.main(["--delete-old"]) == 0
    assert set(s3.objects) == {k for k in converted if k.endswith(".webp")}
    assert all(s3.objects[k] == converted[k] for k in s3.objects)
