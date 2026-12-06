from __future__ import annotations

import logging

from lfd_jobs.queue import run_queue_worker
from sqlmodel import Session

from app.core.config import get_settings
from app.core.db import engine
from app.core.time import utcnow
from app.features.platform.jobs import queue
from app.features.platform.models import WorkerHeartbeat
from app.workers.handlers import HANDLERS



def beat() -> None:
    with Session(engine, expire_on_commit=False) as session:
        row = session.get(WorkerHeartbeat, "worker")
        if row is None:
            session.add(WorkerHeartbeat(id="worker", beat_at=utcnow()))
        else:
            row.beat_at = utcnow()
            session.add(row)
        session.commit()


def run_forever() -> None:
    """One job at a time; scale with Railway worker replicas. Stops cleanly on deploys."""
    logging.basicConfig(level=logging.INFO)
    run_queue_worker(
        queue,
        HANDLERS,
        heartbeat=beat,
        idle_seconds=get_settings().job_idle_seconds,
        name="encyclopia-worker",
    )
