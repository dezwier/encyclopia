"""LLM usage moves to the shared lfd_llm_usage table (learnfromdata shared/llm/SPEC.md).

Revision ID: u9k5o2m46p03
Revises: t8j4n1l35o92
Create Date: 2026-12-04 17:00:00.000000
"""

from typing import Sequence, Union

import sqlalchemy as sa
from lfd_llm import usage_table

from alembic import op

revision: str = "u9k5o2m46p03"
down_revision: Union[str, None] = "t8j4n1l35o92"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    usage_table(sa.MetaData()).create(op.get_bind(), checkfirst=True)
    op.execute(
        """
        INSERT INTO lfd_llm_usage (created_at, feature, model, user_id, input_tokens, cached_tokens,
                                   output_tokens, images, audio_seconds, cost_usd)
        SELECT created_at, task, model, user_id::text, input_tokens, 0, output_tokens,
               CASE WHEN task = 'image' THEN 1 ELSE 0 END, 0, estimated_cost_usd
        FROM llm_usage
        """
    )
    op.drop_table("llm_usage")


def downgrade() -> None:
    raise NotImplementedError("llm_usage was folded into lfd_llm_usage")
