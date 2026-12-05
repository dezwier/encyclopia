"""Images on the shared lfd-media bucket, with Postgres as fallback while syncing."""

import io

from PIL import Image

from app.core import media
from app.features.knowledge_graph.node_models import KnowledgeNode
from app.features.node_image.service import store_generated_image
from lfd_media import MediaConfig, MediaStore


class FakeS3:
    def __init__(self):
        self.objects = {}

    def put_object(self, Bucket, Key, Body, ContentType, **extra):
        self.objects[Key] = (Body, ContentType)

    def get_object(self, Bucket, Key):
        if Key not in self.objects:
            raise KeyError(Key)
        return {"Body": io.BytesIO(self.objects[Key][0])}

    def list_objects_v2(self, Bucket, Prefix, ContinuationToken=None):
        return {"Contents": [{"Key": k} for k in self.objects if k.startswith(Prefix)], "IsTruncated": False}


def _png() -> bytes:
    out = io.BytesIO()
    Image.new("RGB", (64, 64), (200, 30, 30)).save(out, format="PNG")
    return out.getvalue()


def _bucket(monkeypatch, public_url=None):
    s3 = FakeS3()
    store = MediaStore(
        MediaConfig(bucket="encyclopia-media", access_key_id="k", secret_access_key="s", public_url=public_url),
        client=s3,
    )
    monkeypatch.setattr(media, "get_media", lambda: store)
    media._synced.clear()
    return s3


def test_old_db_image_is_served_then_synced_then_redirected(client, auth, session, monkeypatch):
    node = KnowledgeNode(name="Attention", name_key="attention", description="d")
    session.add(node)
    session.commit()
    store_generated_image(node, _png())  # written before the bucket existed
    session.add(node)
    session.commit()

    s3 = _bucket(monkeypatch, public_url="https://media.example")
    url = f"/api/v1/knowledge/nodes/{node.id}/image/file"
    before = client.get(url, headers=auth, follow_redirects=False)
    assert before.status_code == 200 and before.headers["content-type"] == "image/png"

    assert media.sync_db_to_bucket() == {"uploaded": 1, "present": 0, "failed": 0}
    assert set(s3.objects) == {f"nodes/{node.id}/full.png", f"nodes/{node.id}/thumb.jpg"}
    assert media.sync_db_to_bucket() == {"uploaded": 0, "present": 1, "failed": 0}

    after = client.get(url + "?variant=thumb", headers=auth, follow_redirects=False)
    assert after.status_code == 302
    assert after.headers["location"] == f"https://media.example/nodes/{node.id}/thumb.jpg"


def test_new_image_goes_to_bucket_only(client, auth, session, monkeypatch):
    s3 = _bucket(monkeypatch)
    node = KnowledgeNode(name="Attention", name_key="attention", description="d")
    session.add(node)
    session.commit()
    store_generated_image(node, _png())
    session.add(node)
    session.commit()
    session.refresh(node)

    assert node.image_bytes is None and node.image_url
    assert s3.objects[f"nodes/{node.id}/full.png"][1] == "image/png"
    served = client.get(f"/api/v1/knowledge/nodes/{node.id}/image/file", headers=auth)
    assert served.status_code == 200 and served.content == s3.objects[f"nodes/{node.id}/full.png"][0]
