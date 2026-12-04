"""Optional iconic image for one atomic learning pack."""

from __future__ import annotations

from datetime import datetime
from uuid import UUID, uuid4

from sqlalchemy import Column, DateTime, ForeignKey, Integer, LargeBinary, Text, UniqueConstraint
from sqlalchemy.orm import deferred
from sqlmodel import Field, SQLModel

from app.core.time import utcnow


# Image blobs (a ~1-2 MB PNG and a JPEG thumb per row) are deferred: they load only when
# read, so queries that list rows don't pull every image into the API's memory.
_PACK_IMAGE = Column("image_bytes", LargeBinary, nullable=True)
_PACK_THUMB = Column("image_thumb_bytes", LargeBinary, nullable=True)


class KnowledgePackImage(SQLModel, table=True):
    """One shared image for a topic pack (node_id + pack_index)."""

    __mapper_args__ = {"properties": {"image_bytes": deferred(_PACK_IMAGE), "image_thumb_bytes": deferred(_PACK_THUMB)}}
    __tablename__ = "knowledge_pack_images"
    __table_args__ = (
        UniqueConstraint(
            "node_id",
            "pack_index",
            name="uq_knowledge_pack_images_node_pack",
        ),
    )

    id: UUID = Field(default_factory=uuid4, primary_key=True)
    node_id: UUID = Field(
        sa_column=Column(ForeignKey("knowledge_nodes.id", ondelete="CASCADE"), nullable=False, index=True)
    )
    pack_index: int = Field(sa_column=Column(Integer, nullable=False))
    image_url: str | None = Field(default=None, sa_column=Column(Text, nullable=True))
    image_bytes: bytes | None = Field(default=None, sa_column=_PACK_IMAGE)
    image_thumb_bytes: bytes | None = Field(default=None, sa_column=_PACK_THUMB)
    created_at: datetime = Field(
        default_factory=utcnow,
        sa_column=Column(DateTime(timezone=True), nullable=False),
    )
