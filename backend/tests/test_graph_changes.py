from datetime import timedelta

import pytest
from jobs_helpers import run_queued
from lfd_jobs.queue import LeaseLost
from sqlalchemy import update

from app.core.errors import AppError
from app.core.time import utcnow
from app.features.platform.jobs import (
    enqueue,
    get_job,
    jobs_table,
    public_state,
    queue,
    renew_lease,
)
from app.workers import handlers


def _expire_lease(session, job_id: str) -> None:
    session.connection().execute(
        update(jobs_table).where(jobs_table.c.id == job_id).values(locked_until=utcnow() - timedelta(seconds=1))
    )
    session.commit()


def test_job_claim_skip_locked(session, user):
    enqueue(session, job_type="noop", user_id=user.id, payload={"n": 1})
    enqueue(session, job_type="noop", user_id=user.id, payload={"n": 2})
    session.commit()
    first = queue.claim()
    second = queue.claim()
    assert first is not None and second is not None
    assert first.id != second.id


def test_expired_lease_is_reclaimed(session, user):
    job = enqueue(session, job_type="noop", user_id=user.id, payload={})
    session.commit()
    claimed = queue.claim()
    _expire_lease(session, claimed.id)
    queue.requeue_stale()
    again = queue.claim()
    assert again is not None and again.id == job.id
    assert again.lease_token != claimed.lease_token


def test_crash_retries_later_with_backoff(session, user, monkeypatch):
    def boom(job):
        raise RuntimeError("model down")

    monkeypatch.setitem(handlers.HANDLERS, "noop", handlers._with_session(lambda s, j: boom(j)))
    enqueue(session, job_type="noop", user_id=user.id, payload={})
    session.commit()
    job = run_queued(session)
    assert public_state(job) == "queued"
    assert job.error_code == "GENERATION_UNAVAILABLE"
    assert job.progress["stage"] == "retry"
    assert job.run_after > utcnow() + timedelta(seconds=15)
    assert queue.claim() is None  # the backoff hides the retry


def test_terminal_error_fails_at_once(session, user, monkeypatch):
    def refuse(session_, job):
        raise AppError("TOPIC_REJECTED", "Not a topic", 422, details={"terminal": True})

    monkeypatch.setitem(handlers.HANDLERS, "noop", handlers._with_session(refuse))
    enqueue(session, job_type="noop", user_id=user.id, payload={})
    session.commit()
    job = run_queued(session)
    assert public_state(job) == "failed"
    assert job.error_code == "TOPIC_REJECTED"
    assert job.progress == handlers.FAILED_PROGRESS


def test_renew_lease_extends_and_detects_steal(session, user):
    enqueue(session, job_type="noop", user_id=user.id, payload={})
    session.commit()
    claimed = queue.claim()
    _expire_lease(session, claimed.id)

    claimed.progress = {"stage": "generate", "message": "…", "fraction": 0.4}
    renew_lease(session, claimed)
    row = session.connection().execute(
        jobs_table.select().where(jobs_table.c.id == claimed.id)
    ).mappings().one()
    assert row["locked_until"] > utcnow()
    assert get_job(session, claimed.id).progress["stage"] == "generate"

    # Another worker takes the job after the lease lapses; the first may not write any more.
    _expire_lease(session, claimed.id)
    queue.requeue_stale()
    stolen = queue.claim()
    assert stolen is not None and stolen.id == claimed.id
    with pytest.raises(LeaseLost):
        renew_lease(session, claimed)
