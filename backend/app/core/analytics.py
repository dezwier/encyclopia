"""Analytics on the shared lfd-analytics: events in `lfd_events`, in Encyclopia's Postgres.

The phone sends its events to POST /api/v1/analytics/events; the API records the steps that land
on it with `analytics.track`; the admin's Analytics page reads the figures. See learnfromdata
shared/analytics/SPEC.md.
"""

from __future__ import annotations

from lfd_analytics import Analytics, analytics_tables
from sqlmodel import SQLModel

from app.core.db import engine

# On SQLModel's metadata too, so Alembic knows the table; created by migration z4e0t7r91u58.
LfdEvents = analytics_tables(SQLModel.metadata)

analytics = Analytics(engine)
