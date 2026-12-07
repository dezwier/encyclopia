"""lfd_cron_settings: scheduled-job settings edited in the shared admin (lfd-jobs 0.4).

Revision ID: x2c8r5p79s36
Revises: w1m7q4o68r25
"""

from lfd_jobs.settings import cron_settings_table
from sqlalchemy import MetaData

from alembic import op

revision = "x2c8r5p79s36"
down_revision = "w1m7q4o68r25"
branch_labels = None
depends_on = None


def upgrade() -> None:
    cron_settings_table(MetaData()).create(op.get_bind(), checkfirst=True)


def downgrade() -> None:
    cron_settings_table(MetaData()).drop(op.get_bind(), checkfirst=True)
