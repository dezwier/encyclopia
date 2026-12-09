"""Drop profile photos: users pick a shared avatar instead (learnfromdata shared/account, Avatars).

The avatar id lives in ``users.preferences.profile.avatar``; nothing to add.

Revision ID: b6g2v9t13w70
Revises: a5f1u8s02v69
"""

import sqlalchemy as sa

from alembic import op

revision = "b6g2v9t13w70"
down_revision = "a5f1u8s02v69"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.drop_column("users", "photo_bytes")
    op.execute("UPDATE users SET preferences = preferences #- '{profile,photo_url}' WHERE preferences #> '{profile,photo_url}' IS NOT NULL")


def downgrade() -> None:
    op.add_column("users", sa.Column("photo_bytes", sa.LargeBinary(), nullable=True))
