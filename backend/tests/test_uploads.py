"""Topic image uploads."""

from io import BytesIO

from PIL import Image

from app.features.knowledge_graph.node_models import KnowledgeNode


def _png_bytes(size: int = 64) -> bytes:
    buf = BytesIO()
    Image.new("RGB", (size, size), color=(40, 120, 200)).save(buf, format="PNG")
    return buf.getvalue()


def test_upload_node_image_stores_full_and_thumb(client, auth, admin, session):
    node = KnowledgeNode(name="Attention", name_key="attention", description="Weighting.")
    session.add(node)
    session.commit()

    response = client.put(
        f"/api/v1/knowledge/nodes/{node.id}/image",
        headers=auth,
        files={"file": ("topic.png", _png_bytes(800), "image/png")},
    )
    assert response.status_code == 200
    body = response.json()
    assert body["incomplete"] is False
    assert body["image_url"] == f"/knowledge/nodes/{node.id}/image/file"

    from app.core import media

    assert media.get_media().exists(media.node_key(node.id, "full"))
    assert media.get_media().exists(media.node_key(node.id, "thumb"))

    file_resp = client.get(f"/api/v1/knowledge/nodes/{node.id}/image/file", headers=auth)
    assert file_resp.status_code == 200
    assert file_resp.content[8:12] == b"WEBP"


def test_upload_node_image_rejects_non_image(client, auth, admin, session):
    node = KnowledgeNode(name="Softmax", name_key="softmax", description="Normalize.")
    session.add(node)
    session.commit()

    response = client.put(
        f"/api/v1/knowledge/nodes/{node.id}/image",
        headers=auth,
        files={"file": ("notes.txt", b"not an image", "text/plain")},
    )
    assert response.status_code == 422

