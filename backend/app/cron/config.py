"""Where the scheduled jobs are defined: crons.yaml, then the admin's settings per job.

`python -m app.cron` and the shared admin's Ops page (app/features/admin/api.py) both load
them from here.
"""

from __future__ import annotations

from pathlib import Path

from lfd_jobs.settings import SqlCronSettings

CRONS_YAML = Path(__file__).with_name("crons.yaml")


def cron_settings() -> SqlCronSettings:
    """The admin's settings per job (lfd_cron_settings), over crons.yaml."""
    from app.core.db import engine

    return SqlCronSettings(engine)
