from __future__ import annotations

from datetime import datetime
from uuid import UUID, uuid4

from lfd_jobs.queue import jobs_table
from lfd_jobs.settings import cron_settings_table
from sqlalchemy import Column, DateTime, Index
from sqlmodel import Field, SQLModel

from app.core.time import utcnow


class GenerationJobWatcher(SQLModel, table=True):
    """Users who care about a shared job (badge / job list). The job itself is an lfd_jobs row."""

    __tablename__ = "generation_job_watchers"
    __table_args__ = (
        Index("uq_generation_job_watchers_job_user", "job_id", "user_id", unique=True),
        Index("ix_generation_job_watchers_user", "user_id"),
    )

    id: UUID = Field(default_factory=uuid4, primary_key=True)
    job_id: str = Field(max_length=36, index=True)  # lfd_jobs.id
    user_id: UUID = Field(foreign_key="users.id", index=True)
    node_id: UUID = Field(foreign_key="knowledge_nodes.id", index=True)
    title: str = Field(default="", max_length=512)
    created_at: datetime = Field(default_factory=utcnow, sa_column=Column(DateTime(timezone=True), nullable=False))


class WorkerHeartbeat(SQLModel, table=True):
    __tablename__ = "worker_heartbeats"

    id: str = Field(primary_key=True)
    beat_at: datetime = Field(sa_column=Column(DateTime(timezone=True), nullable=False))


# The shared queue's table, so SQLModel.metadata (Alembic, tests) knows it.
LfdJobs = jobs_table(SQLModel.metadata)
# Scheduled-job settings edited in the shared admin (lfd-jobs 0.4).
LfdCronSettings = cron_settings_table(SQLModel.metadata)
