"""Run and inspect lfd_jobs rows from tests."""

from __future__ import annotations

from lfd_jobs.queue import Job, run_job
from sqlmodel import Session, func, select

from app.features.platform.jobs import get_job, jobs_table, queue
from app.workers.handlers import HANDLERS


def run_queued(session: Session) -> Job | None:
    """Claim the next job, run it like the worker does, return the job as it ended."""
    job = queue.claim(kinds=list(HANDLERS))
    assert job is not None
    run_job(queue, HANDLERS[job.kind], job)
    session.rollback()
    return get_job(session, job.id)


def job_count(session: Session) -> int:
    return session.exec(select(func.count()).select_from(jobs_table)).one()


def all_jobs(session: Session) -> list[Job]:
    rows = session.connection().execute(select(jobs_table)).mappings().all()
    return [Job.from_row(r) for r in rows]
