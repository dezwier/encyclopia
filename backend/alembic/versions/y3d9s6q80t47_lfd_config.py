"""lfd_config: settings edited on the shared admin's Config page (lfd-config).

Revision ID: y3d9s6q80t47
Revises: x2c8r5p79s36
"""

from lfd_config import config_tables
from sqlalchemy import MetaData

from alembic import op

revision = "y3d9s6q80t47"
down_revision = "x2c8r5p79s36"
branch_labels = None
depends_on = None


def upgrade() -> None:
    for table in config_tables(MetaData()):
        table.create(op.get_bind(), checkfirst=True)


def downgrade() -> None:
    for table in reversed(config_tables(MetaData())):
        table.drop(op.get_bind(), checkfirst=True)
