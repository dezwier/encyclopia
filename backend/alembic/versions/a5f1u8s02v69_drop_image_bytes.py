"""Drop the image blobs: topic and pack images live only on the lfd-media store (R2).

Production's 179 topic and 52 pack images were checked present in the bucket (full and
thumb) before this ran.

Revision ID: a5f1u8s02v69
Revises: z4e0t7r91u58
"""

import sqlalchemy as sa

from alembic import op

revision = "a5f1u8s02v69"
down_revision = "z4e0t7r91u58"
branch_labels = None
depends_on = None

TABLES = ("knowledge_nodes", "knowledge_pack_images")


def upgrade() -> None:
    for table in TABLES:
        op.drop_column(table, "image_thumb_bytes")
        op.drop_column(table, "image_bytes")


def downgrade() -> None:
    for table in TABLES:
        op.add_column(table, sa.Column("image_bytes", sa.LargeBinary(), nullable=True))
        op.add_column(table, sa.Column("image_thumb_bytes", sa.LargeBinary(), nullable=True))
