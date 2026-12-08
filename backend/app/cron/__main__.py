"""Scheduled jobs: python -m app.cron (see crons.yaml; --job ID runs one now, --list shows them)."""

from __future__ import annotations

import logging

from lfd_jobs import Scheduler, load_jobs
from lfd_jobs.cli import main
from lfd_jobs.runlog import SqlRunLog, advisory_lock
from sqlmodel import Session

from app.core.db import engine
from app.cron.config import CRONS_YAML, cron_settings
from app.features.ranking.cron_run import run_daily_cron
from app.model_registry import register_models

log = logging.getLogger("app.cron")


def ranking_daily(_params: dict) -> int:
    """Enqueue the day's top neighbor and learn jobs; the worker does the work."""
    with Session(engine, expire_on_commit=False) as session:
        try:
            run = run_daily_cron(session)
            session.commit()
        except Exception:
            session.commit()  # keep the failed CronRun row
            raise
    log.info("ranking status=%s neighbors=%d learn=%d", run.status, len(run.neighbor_jobs or []), len(run.learn_jobs or []))
    return 0


def analytics_prune(params: dict) -> int:
    """Delete usage events older than keep_days (shared lfd-analytics)."""
    from app.core.analytics import analytics

    removed = analytics.prune(keep_days=int(params.get("keep_days", 400)))
    log.info("analytics_prune: %d events removed", removed)
    return 0


def scheduler() -> Scheduler:
    return Scheduler(
        lambda: load_jobs(CRONS_YAML, overlay=cron_settings().overlay),  # the admin's settings over the YAML
        {"ranking_daily": ranking_daily, "analytics_prune": analytics_prune},
        SqlRunLog(engine),
        lock=lambda: advisory_lock(engine, "encyclopia-cron"),
    )


if __name__ == "__main__":
    register_models()
    raise SystemExit(main(scheduler(), description="Encyclopia scheduled jobs"))
