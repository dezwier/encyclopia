"""Job handlers. Each runs in its own session; the shared queue records the outcome."""

from __future__ import annotations

import logging
from typing import Callable

from lfd_jobs.queue import Job, JobFailed, LeaseLost, Retry
from sqlmodel import Session

from app.core.db import engine
from app.core.errors import AppError
from app.core.time import utcnow
from app.features.content.generate import expand_content
from app.features.knowledge_graph.neighborhood import expand_neighborhood
from app.features.node_image.generate import generate_image
from app.features.node_image.pack_generate import generate_pack_image
from app.features.platform.models import WorkerHeartbeat

logger = logging.getLogger(__name__)

FAILED_PROGRESS = {"stage": "failed", "message": "Could not generate related topics", "fraction": 1.0}


def _noop(session: Session, job: Job) -> dict:
    beat = session.get(WorkerHeartbeat, "worker")
    if beat is None:
        session.add(WorkerHeartbeat(id="worker", beat_at=utcnow()))
    else:
        beat.beat_at = utcnow()
        session.add(beat)
    session.commit()
    return {"ok": True, "payload": job.payload}


def retry_delay_seconds(attempts: int) -> int:
    """Space retries so the app does not thrash between states every few seconds."""
    return min(300, max(20, 15 * (2 ** max(0, attempts - 1))))


def _with_session(fn: Callable[[Session, Job], dict]) -> Callable[[Job], dict]:
    def run(job: Job) -> dict:
        with Session(engine, expire_on_commit=False) as session:
            try:
                result = fn(session, job)
                session.commit()
                return result
            except LeaseLost:
                session.rollback()
                raise
            except Exception as exc:
                session.rollback()
                app_error = isinstance(exc, AppError)
                code = exc.code if app_error else "GENERATION_UNAVAILABLE"
                message = (exc.message if app_error else str(exc))[:500]
                if app_error:
                    logger.info("job %s failed: %s", job.id, code)
                else:
                    logger.exception("job %s crashed", job.id)
                terminal = app_error and bool(exc.details.get("terminal"))
                if terminal or job.attempts >= job.max_attempts:
                    raise JobFailed(message, code=code, progress=FAILED_PROGRESS) from exc
                delay = retry_delay_seconds(job.attempts)
                raise Retry(
                    message,
                    delay_seconds=delay,
                    count_attempt=True,
                    code=code,
                    progress={
                        "stage": "retry",
                        "message": f"Model hiccup — retrying in about {delay}s…",
                        "fraction": 0.12,
                    },
                ) from exc

    return run


HANDLERS: dict[str, Callable[[Job], dict]] = {
    "noop": _with_session(_noop),
    "expand_neighborhood": _with_session(expand_neighborhood),
    "expand_content": _with_session(expand_content),
    "generate_image": _with_session(generate_image),
    "generate_pack_image": _with_session(generate_pack_image),
}
