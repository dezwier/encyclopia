"""lfd_events: usage events for the shared admin's Analytics page (lfd-analytics).

Revision ID: z4e0t7r91u58
Revises: y3d9s6q80t47
"""

import sqlalchemy as sa
from lfd_analytics import analytics_tables

from alembic import op

revision = "z4e0t7r91u58"
down_revision = "y3d9s6q80t47"
branch_labels = None
depends_on = None


def upgrade() -> None:
    analytics_tables(sa.MetaData()).create(op.get_bind(), checkfirst=True)


def downgrade() -> None:
    op.drop_table("lfd_events")
