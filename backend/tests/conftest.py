import os

# TEST_DATABASE_URL in CI (learnfromdata shared/ci); the local database otherwise.
_url = os.environ.get("TEST_DATABASE_URL") or "postgresql://desiredewaele@localhost:5432/adaptive_mastery_test"
os.environ["DATABASE_URL"] = _url.replace("postgres://", "postgresql://", 1).replace("postgresql://", "postgresql+psycopg://", 1)
os.environ["SECRET_KEY"] = "test-secret-key-adaptive-mastery-32b"
os.environ["ENVIRONMENT"] = "test"
os.environ["LLM_USER_DAILY_LIMIT_USD"] = "1.0"
os.environ["LLM_DAILY_LIMIT_USD"] = "3"
os.environ["SENTRY_DSN"] = ""

import pytest
from alembic.config import Config
from fastapi.testclient import TestClient
from sqlalchemy import text
from sqlmodel import Session

from alembic import command
from app.core.db import engine
from app.core.security import create_access_token
from app.features.accounts.models import User
from app.model_registry import register_models

register_models()


@pytest.fixture(scope="session", autouse=True)
def migrated():
    config = Config("alembic.ini")
    command.upgrade(config, "head")


@pytest.fixture(autouse=True)
def local_media(tmp_path, monkeypatch):
    """Images go to a temporary folder (production: the R2 bucket)."""
    from lfd_media import MediaConfig, MediaStore

    from app.core import media

    store = MediaStore(MediaConfig(local_dir=str(tmp_path / "media")))
    monkeypatch.setattr(media, "get_media", lambda: store)
    return store


@pytest.fixture(autouse=True)
def clean_db():
    with Session(engine, expire_on_commit=False) as session:
        session.exec(
            text(
                "TRUNCATE TABLE user_pack_reviews, user_topic_events, quiz_bit_feedback, knowledge_request_nodes, knowledge_requests, "
                "knowledge_edges, knowledge_nodes, knowledge_bits, knowledge_pack_images, "
                "lfd_llm_usage, generation_job_watchers, lfd_jobs, "
                "worker_heartbeats, cron_runs, ranking_config, lfd_cron_settings, "
                "lfd_config, lfd_config_history, lfd_events, users RESTART IDENTITY CASCADE"
            )
        )
        session.commit()
    from app.core.admin_config import config

    config.refresh()
    yield


@pytest.fixture
def session():
    with Session(engine, expire_on_commit=False) as db:
        yield db


@pytest.fixture
def client():
    from app.main import app

    return TestClient(app)


@pytest.fixture
def user(session: Session) -> User:
    row = User(firebase_uid="ada", email="ada@example.com", display_name="Ada", timezone="Europe/Brussels")
    session.add(row)
    session.commit()
    session.refresh(row)
    return row


@pytest.fixture
def other_user(session: Session) -> User:
    row = User(firebase_uid="grace", email="grace@example.com", display_name="Grace", timezone="UTC")
    session.add(row)
    session.commit()
    session.refresh(row)
    return row


@pytest.fixture
def auth(user: User) -> dict:
    return {"Authorization": f"Bearer {create_access_token(user.id)}"}


@pytest.fixture
def admin(session: Session, user: User) -> User:
    """`user` (and so `auth`) as an admin."""
    user.is_admin = True
    session.add(user)
    session.commit()
    return user


@pytest.fixture
def other_auth(other_user: User) -> dict:
    return {"Authorization": f"Bearer {create_access_token(other_user.id)}"}
