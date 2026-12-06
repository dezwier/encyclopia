"""Run history of scheduled jobs (learnfromdata shared/jobs/SPEC.md).

Revision ID: v0l6p3n57q14
Revises: u9k5o2m46p03
Create Date: 2026-12-05 18:00:00.000000
"""

from typing import Sequence, Union

import sqlalchemy as sa
from lfd_jobs.runlog import runs_table

from alembic import op

revision: str = "v0l6p3n57q14"
down_revision: Union[str, None] = "u9k5o2m46p03"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    runs_table(sa.MetaData()).create(op.get_bind(), checkfirst=True)


def downgrade() -> None:
    op.drop_table("lfd_job_runs")
