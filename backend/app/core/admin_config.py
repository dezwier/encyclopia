"""Encyclopia's settings an admin changes without a deploy (learnfromdata shared/config/SPEC.md),
on the shared admin's Config page. Defaults come from the env, as before."""

from lfd_config import Config, Setting, config_tables, min_app_version
from sqlmodel import SQLModel

from app.core.config import get_settings
from app.core.db import engine

# On SQLModel's metadata too, so Alembic and the tests know the tables.
LfdConfig, LfdConfigHistory = config_tables(SQLModel.metadata)

config = Config(
    engine,
    [
        min_app_version(default=lambda: get_settings().min_app_version.strip()),
        Setting(
            "llm_user_daily_limit_usd",
            "AI allowance per user per day ($)",
            "float",
            default=lambda: get_settings().llm_user_daily_limit_usd,
            group="AI",
            min=0,
            max=100,
            description=(
                "What one user's generations may cost in a UTC day; 0 turns the cap off. "
                "Default: LLM_USER_DAILY_LIMIT_USD."
            ),
        ),
    ],
)
