"""Generation jobs move to the shared lfd_jobs queue

In-flight generation_jobs are copied to lfd_jobs (running ones go back to pending; the new
workers pick them up). Watchers and knowledge requests keep the job id as text, without a
foreign key. generation_jobs is dropped.

Revision ID: w1m7q4o68r25
Revises: v0l6p3n57q14
"""

from typing import Sequence, Union

import sqlalchemy as sa
from lfd_jobs.queue import jobs_table

from alembic import op

revision: str = "w1m7q4o68r25"
down_revision: Union[str, None] = "v0l6p3n57q14"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    jobs_table(sa.MetaData()).create(op.get_bind(), checkfirst=True)
    op.execute(
        """
        INSERT INTO lfd_jobs (
            id, queue, kind, subject, owner, payload, progress, result, status, error_code, error,
            priority, dedupe_key, attempts, max_attempts, cancel_requested, run_after, created_at,
            updated_at
        )
        SELECT
            id::text, 'default', type,
            'node:' || COALESCE(payload->>'focus_id', payload->>'node_id'),
            user_id::text, payload::json, progress::json, result::json, 'pending', error_code,
            error_message, 0,
            CASE
                WHEN idempotency_key IS NULL THEN NULL
                WHEN user_id IS NULL THEN idempotency_key
                ELSE 'user:' || user_id::text || ':' || idempotency_key
            END,
            LEAST(attempts, GREATEST(max_attempts - 1, 0)), max_attempts, false,
            CASE WHEN state = 'queued' THEN GREATEST(now(), COALESCE(lease_until, now())) ELSE now() END,
            created_at, now()
        FROM generation_jobs
        WHERE state IN ('queued', 'running')
        """
    )

    op.drop_constraint("generation_job_watchers_job_id_fkey", "generation_job_watchers", type_="foreignkey")
    op.alter_column(
        "generation_job_watchers", "job_id", type_=sa.String(36), postgresql_using="job_id::text"
    )
    op.execute("DELETE FROM generation_job_watchers w WHERE NOT EXISTS (SELECT 1 FROM lfd_jobs j WHERE j.id = w.job_id)")

    op.drop_constraint("knowledge_requests_job_id_fkey", "knowledge_requests", type_="foreignkey")
    op.alter_column("knowledge_requests", "job_id", type_=sa.String(36), postgresql_using="job_id::text")

    op.drop_table("generation_jobs")


def downgrade() -> None:
    op.create_table(
        "generation_jobs",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("user_id", sa.Uuid(), sa.ForeignKey("users.id"), nullable=True, index=True),
        sa.Column("type", sa.String(), nullable=False),
        sa.Column("state", sa.String(), nullable=False),
        sa.Column("payload", sa.dialects.postgresql.JSONB(), nullable=False),
        sa.Column("result", sa.dialects.postgresql.JSONB(), nullable=True),
        sa.Column("progress", sa.dialects.postgresql.JSONB(), nullable=False),
        sa.Column("attempts", sa.Integer(), nullable=False),
        sa.Column("max_attempts", sa.Integer(), nullable=False),
        sa.Column("lease_until", sa.DateTime(timezone=True), nullable=True),
        sa.Column("lease_token", sa.Uuid(), nullable=True),
        sa.Column("idempotency_key", sa.String(), nullable=True),
        sa.Column("error_code", sa.String(), nullable=True),
        sa.Column("error_message", sa.String(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_generation_jobs_claim", "generation_jobs", ["state", "lease_until"])
    op.create_index(
        "uq_generation_jobs_user_key", "generation_jobs", ["user_id", "idempotency_key"], unique=True,
        postgresql_where=sa.text("idempotency_key IS NOT NULL AND user_id IS NOT NULL"),
    )
    op.create_index(
        "uq_generation_jobs_system_key", "generation_jobs", ["idempotency_key"], unique=True,
        postgresql_where=sa.text("idempotency_key IS NOT NULL AND user_id IS NULL"),
    )
    op.execute(
        """
        INSERT INTO generation_jobs (
            id, user_id, type, state, payload, result, progress, attempts, max_attempts,
            idempotency_key, error_code, error_message, created_at, updated_at
        )
        SELECT
            id::uuid, owner::uuid, kind,
            CASE status WHEN 'pending' THEN 'queued' WHEN 'completed' THEN 'succeeded'
                        WHEN 'running' THEN 'queued' ELSE 'failed' END,
            payload::jsonb, result::jsonb, COALESCE(progress::jsonb, '{}'::jsonb), attempts, max_attempts,
            CASE WHEN status IN ('pending', 'running') THEN regexp_replace(dedupe_key, '^user:[^:]+:', '') END,
            error_code, error, created_at, updated_at
        FROM lfd_jobs
        """
    )
    op.execute(
        "DELETE FROM generation_job_watchers w WHERE NOT EXISTS (SELECT 1 FROM generation_jobs j WHERE j.id::text = w.job_id)"
    )
    op.execute(
        "UPDATE knowledge_requests r SET job_id = NULL WHERE job_id IS NOT NULL "
        "AND NOT EXISTS (SELECT 1 FROM generation_jobs j WHERE j.id::text = r.job_id)"
    )
    op.alter_column("generation_job_watchers", "job_id", type_=sa.Uuid(), postgresql_using="job_id::uuid")
    op.create_foreign_key(
        "generation_job_watchers_job_id_fkey", "generation_job_watchers", "generation_jobs", ["job_id"], ["id"]
    )
    op.alter_column("knowledge_requests", "job_id", type_=sa.Uuid(), postgresql_using="job_id::uuid")
    op.create_foreign_key("knowledge_requests_job_id_fkey", "knowledge_requests", "generation_jobs", ["job_id"], ["id"])
    jobs_table(sa.MetaData()).drop(op.get_bind(), checkfirst=True)
