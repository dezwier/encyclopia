"""The shared admin pages, Users, Ops, Config and Analytics (learnfromdata shared/admin/SPEC.md), for Encyclopia.

Mounted at /api/v1/admin/lfd. Only the admin gateway (private.learnfromdata.ai) gets in, with
ADMIN_GATEWAY_KEY. Ops shows the job queue and the scheduled jobs (app/cron/crons.yaml), whose
settings the admin edits in lfd_cron_settings; `python -m app.cron` reads them the same way.
"""

from uuid import UUID

from lfd_admin import AdminApp, admin_router
from lfd_jobs import load_jobs
from lfd_jobs.runlog import SqlRunLog
from sqlmodel import Session

from app.core.admin_config import config
from app.core.analytics import analytics
from app.core.config import get_settings
from app.core.db import engine, get_session
from app.cron.config import CRONS_YAML, cron_settings
from app.features.accounts.firebase_auth import delete_firebase_user
from app.features.accounts.lifecycle import delete_account
from app.features.accounts.models import User
from app.features.platform.jobs import queue


def _delete_user(session: Session, user_id: UUID) -> None:
    """As DELETE /account: the rows, then the Firebase user."""
    user = session.get(User, user_id)
    if user is None:
        return
    uid = user.firebase_uid
    delete_account(session, user)
    session.commit()
    delete_firebase_user(uid)


router = admin_router(
    AdminApp(
        session=get_session,
        user_model=User,
        name_fields=("display_name",),
        delete_user=_delete_user,
        gateway_key=lambda: get_settings().admin_gateway_key,
        gateway_user_email=lambda: get_settings().admin_gateway_user_email,
        user_columns=lambda _s, users: {u.id: {"Time zone": u.timezone} for u in users},
        jobs=queue,
        scheduled=lambda: load_jobs(CRONS_YAML, overlay=cron_settings().overlay),
        runs=SqlRunLog(engine),
        cron_defaults=lambda: load_jobs(CRONS_YAML, env={}),
        cron_settings=cron_settings(),
        config=config,
        analytics=analytics,
    )
)
