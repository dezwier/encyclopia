"""Generation jobs on the shared lfd-jobs queue.

A job's execution state (status, progress, result, error, attempts, lease) lives only on its
`lfd_jobs` row. Encyclopia keeps who watches a job (`generation_job_watchers`) and points jobs
at a node through the job's subject, `node:<id>`.

The API and the app speak in public states: queued, running, succeeded, failed.
"""

from __future__ import annotations

from typing import Iterable
from uuid import UUID

from lfd_jobs.queue import Job, JobQueue, LeaseLost
from sqlalchemy import select as sa_select
from sqlalchemy import update as sa_update
from sqlmodel import Session, col, select

from app.core.config import get_settings
from app.core.db import engine
from app.features.platform.models import GenerationJobWatcher

queue = JobQueue(engine, lease_seconds=get_settings().job_lease_seconds, retry_delay_seconds=15)
jobs_table = queue.table

ACTIVE_JOB_STATES = frozenset({"queued", "running"})
QUEUED_PROGRESS = {"stage": "queued", "message": "Waiting for a worker…", "fraction": 0}

_PUBLIC = {"pending": "queued", "running": "running", "completed": "succeeded", "failed": "failed", "cancelled": "failed"}
_INTERNAL = {"queued": ["pending"], "running": ["running"], "succeeded": ["completed"], "failed": ["failed", "cancelled"]}


def public_state(job: Job) -> str:
    return _PUBLIC.get(job.status, job.status)


def internal_statuses(states: Iterable[str]) -> list[str]:
    out: list[str] = []
    for state in states:
        out.extend(_INTERNAL.get(state, [state]))
    return sorted(set(out))


def node_subject(node_id: UUID | str) -> str:
    return f"node:{node_id}"


def job_owner_id(job: Job) -> UUID | None:
    try:
        return UUID(job.owner) if job.owner else None
    except ValueError:
        return None


def job_user_id(session: Session, job: Job) -> UUID:
    """Who the job runs for: its owner, else payload requested_by, else its first watcher."""
    from app.core.errors import AppError
    from app.features.platform.neighborhood_llm import parse_uuid

    user_id = job_owner_id(job) or parse_uuid((job.payload or {}).get("requested_by"))
    if user_id is None:
        watcher = session.exec(
            select(GenerationJobWatcher).where(GenerationJobWatcher.job_id == job.id)
        ).first()
        user_id = watcher.user_id if watcher is not None else None
    if user_id is None:
        raise AppError("VALIDATION_ERROR", "Job is missing a user", 422)
    return user_id


# ---------------------------------------------------------------- reading (in the caller's transaction)


def get_job(session: Session, job_id: UUID | str) -> Job | None:
    row = session.connection().execute(
        sa_select(jobs_table).where(jobs_table.c.id == str(job_id))
    ).mappings().first()
    return Job.from_row(row) if row else None


def get_jobs(session: Session, job_ids: Iterable[UUID | str]) -> dict[str, Job]:
    ids = list(dict.fromkeys(str(i) for i in job_ids))
    if not ids:
        return {}
    rows = session.connection().execute(
        sa_select(jobs_table).where(jobs_table.c.id.in_(ids))
    ).mappings().all()
    return {r["id"]: Job.from_row(r) for r in rows}


def active_jobs_for_node(session: Session, *, job_type: str, node_id: UUID) -> list[Job]:
    """In-flight jobs of this type about the node (any user), newest first."""
    rows = session.connection().execute(
        sa_select(jobs_table)
        .where(jobs_table.c.subject == node_subject(node_id))
        .where(jobs_table.c.kind == job_type)
        .where(jobs_table.c.status.in_(["pending", "running"]))
        .order_by(jobs_table.c.created_at.desc())
    ).mappings().all()
    return [Job.from_row(r) for r in rows]


def active_job_for_node(session: Session, *, job_type: str, node_id: UUID) -> Job | None:
    found = active_jobs_for_node(session, job_type=job_type, node_id=node_id)
    return found[0] if found else None


def job_public_dict(job: Job, *, node_id: UUID | None = None, title: str | None = None) -> dict:
    progress = job.progress if isinstance(job.progress, dict) else {}
    payload = job.payload or {}
    focus = payload.get("focus_id") or payload.get("node_id") or (str(node_id) if node_id else None)
    out = {
        "id": job.id,
        "type": job.kind,
        "state": public_state(job),
        "progress": progress,
        "focus_node_id": str(focus) if focus else None,
        "title": title or payload.get("topic") or "Topic",
        "error_code": job.error_code,
        "error_message": job.error,
    }
    pack_index = payload.get("pack_index")
    if pack_index is not None:
        try:
            out["pack_index"] = int(pack_index)
        except (TypeError, ValueError):
            pass
    return out


def list_and_watch_node_jobs(
    session: Session,
    *,
    user_id: UUID,
    node_id: UUID,
    title: str | None = None,
) -> list[dict]:
    """Active jobs for a node across users; attach the caller as a watcher."""
    found: list[Job] = []
    for job_type in ("expand_neighborhood", "expand_content", "generate_image"):
        job = active_job_for_node(session, job_type=job_type, node_id=node_id)
        if job is not None:
            found.append(job)
    found.extend(active_jobs_for_node(session, job_type="generate_pack_image", node_id=node_id))
    out: list[dict] = []
    for job in found:
        watcher = ensure_watcher(
            session,
            job=job,
            user_id=user_id,
            node_id=node_id,
            title=title or (job.payload or {}).get("topic") or "Topic",
        )
        out.append(job_public_dict(job, node_id=node_id, title=watcher.title or title))
    return out


# ---------------------------------------------------------------- producers


def enqueue(
    session: Session,
    *,
    job_type: str,
    payload: dict,
    user_id: UUID | None = None,
    idempotency_key: str | None = None,
    shared: bool = False,
) -> Job:
    """Enqueue a job in the caller's transaction and return it.

    With an idempotency key, an in-flight job with the same key is reused (across all users
    when shared, else per user). Finished jobs never block a fresh one.
    """
    dedupe = None
    if idempotency_key:
        dedupe = idempotency_key if shared else f"user:{user_id or '-'}:{idempotency_key}"
    node = payload.get("focus_id") or payload.get("node_id")
    job_id = queue.enqueue(
        job_type,
        payload,
        subject=node_subject(node) if node else None,
        owner=None if shared or user_id is None else str(user_id),
        dedupe_key=dedupe,
        max_attempts=get_settings().job_max_attempts,
        progress=QUEUED_PROGRESS,
        conn=session,
    )
    job = get_job(session, job_id)
    assert job is not None
    return job


def release_user_jobs(session: Session, user_id: UUID) -> None:
    """Account deletion: jobs stay (they build shared content) but no longer name the user."""
    session.connection().execute(
        sa_update(jobs_table).where(jobs_table.c.owner == str(user_id)).values(owner=None, dedupe_key=None)
    )


# ---------------------------------------------------------------- watchers


def ensure_watcher(
    session: Session,
    *,
    job: Job,
    user_id: UUID,
    node_id: UUID,
    title: str,
) -> GenerationJobWatcher:
    existing = session.exec(
        select(GenerationJobWatcher).where(
            GenerationJobWatcher.job_id == job.id,
            GenerationJobWatcher.user_id == user_id,
        )
    ).first()
    if existing is not None:
        if title and existing.title != title:
            existing.title = title[:512]
            session.add(existing)
        return existing
    row = GenerationJobWatcher(
        job_id=job.id,
        user_id=user_id,
        node_id=node_id,
        title=(title or "")[:512],
    )
    session.add(row)
    session.flush()
    return row


def user_watches_job(session: Session, *, job_id: UUID | str, user_id: UUID) -> bool:
    return (
        session.exec(
            select(GenerationJobWatcher.id).where(
                GenerationJobWatcher.job_id == str(job_id),
                GenerationJobWatcher.user_id == user_id,
            )
        ).first()
        is not None
    )


def list_watched_jobs(
    session: Session,
    *,
    user_id: UUID,
    states: set[str] | None = None,
) -> list[dict]:
    wanted = set(internal_statuses(states or ACTIVE_JOB_STATES))
    watchers = session.exec(
        select(GenerationJobWatcher)
        .where(GenerationJobWatcher.user_id == user_id)
        .order_by(col(GenerationJobWatcher.created_at).desc())
    ).all()
    jobs = get_jobs(session, (w.job_id for w in watchers))
    out: list[dict] = []
    for watcher in watchers:
        job = jobs.get(watcher.job_id)
        if job is None or job.status not in wanted:
            continue
        row = job_public_dict(job, node_id=watcher.node_id, title=watcher.title)
        row["focus_node_id"] = str((job.payload or {}).get("focus_id") or watcher.node_id)
        row["created_at"] = watcher.created_at.isoformat() if watcher.created_at else None
        out.append(row)
    return out


# ---------------------------------------------------------------- workers


def renew_lease(session: Session, job: Job) -> None:
    """Commit the handler's work so far, record the job's progress and payload, renew the lease.

    Raises LeaseLost when another worker took the job. A job that was never claimed (a handler
    called directly) has no lease; then only the session commits.
    """
    session.commit()
    if job.lease_token is None:
        return
    queue.progress(job, job.progress, payload=job.payload)


__all__ = [
    "ACTIVE_JOB_STATES",
    "Job",
    "LeaseLost",
    "active_job_for_node",
    "active_jobs_for_node",
    "enqueue",
    "ensure_watcher",
    "get_job",
    "get_jobs",
    "job_owner_id",
    "job_public_dict",
    "job_user_id",
    "list_and_watch_node_jobs",
    "list_watched_jobs",
    "node_subject",
    "public_state",
    "queue",
    "release_user_jobs",
    "renew_lease",
    "user_watches_job",
]

