import os
import subprocess
import sys

from sqlalchemy import create_engine, text

# An empty spare database: TEST_MIGRATIONS_DATABASE_URL in CI (learnfromdata shared/ci), else local.
_URL = os.environ.get("TEST_MIGRATIONS_DATABASE_URL") or "postgresql://desiredewaele@localhost:5432/adaptive_mastery_alembic"
_SQLALCHEMY_URL = _URL.replace("postgresql://", "postgresql+psycopg://", 1)


def _reset() -> None:
    subprocess.check_call(
        [
            "psql",
            _URL,
            "-c",
            "DROP SCHEMA public CASCADE; CREATE SCHEMA public;",
        ]
    )


def _alembic(revision: str) -> None:
    env = os.environ.copy()
    env["DATABASE_URL"] = _SQLALCHEMY_URL
    env["SECRET_KEY"] = "test-secret-key-adaptive-mastery-32b"
    env["ENVIRONMENT"] = "test"
    subprocess.check_call([sys.executable, "-m", "alembic", "upgrade", revision], env=env)


def _engine():
    return create_engine(_SQLALCHEMY_URL)


def test_alembic_upgrade_on_empty_database():
    _reset()
    _alembic("head")
    with _engine().connect() as connection:
        tables = {row[0] for row in connection.execute(text("SELECT tablename FROM pg_tables WHERE schemaname = 'public'"))}
    assert "knowledge_nodes" in tables
    assert "knowledge_edges" in tables
    assert "knowledge_requests" in tables
    assert "knowledge_request_nodes" in tables
    assert "knowledge_bits" in tables
    assert "user_topic_events" in tables
    assert "users" in tables
    assert "lfd_jobs" in tables
    assert "generation_jobs" not in tables
    assert "concepts" not in tables
    assert "edges" not in tables
    assert "graphs" not in tables
    assert "extend_requests" not in tables
    assert "knowledge_categories" not in tables
    assert "knowledge_category_edges" not in tables
    assert "learning_goals" not in tables
    assert "graph_releases" not in tables
    assert "trajectories" not in tables
    with _engine().connect() as connection:
        cols = {
            row[0]
            for row in connection.execute(
                text("SELECT column_name FROM information_schema.columns WHERE table_name = 'knowledge_nodes'")
            )
        }
    assert "id" in cols
    assert "name_key" in cols
    assert "qid" not in cols
