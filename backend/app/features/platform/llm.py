"""OpenAI for Encyclopia, through the shared lfd-llm (learnfromdata shared/llm/SPEC.md).

One `LLM` per process records every call in `lfd_llm_usage` and stops for the day at
LLM_DAILY_LIMIT_USD. On top of that, each user has a daily token quota.
"""

from __future__ import annotations

from contextlib import contextmanager
from functools import lru_cache
from uuid import UUID

from lfd_llm import LLM, LLMError, LLMUnavailable, SpendLimitReached, Usage, UsageStore
from lfd_llm.usage import day_start

from app.core.config import get_settings
from app.core.db import engine
from app.core.errors import generation_unavailable, rate_limited


@lru_cache
def get_llm() -> LLM:
    s = get_settings()
    return LLM(
        app="encyclopia",
        api_key=s.openai_api_key or None,
        store=UsageStore(engine),
        model=s.openai_model,
        image_model=s.openai_image_model,
        image_size=s.openai_image_size,
        image_quality=s.openai_image_quality,
        daily_limit_usd=s.llm_daily_limit_usd,
    )


def use_fakes() -> bool:
    """Tests never call OpenAI."""
    return get_settings().environment == "test"


def record_fake(feature: str, user_id: UUID | None, *, images: int = 0) -> Usage:
    """What a fake provider "used", recorded like a real call so quotas behave the same."""
    usage = Usage(feature=feature, model="fake", user_id=None if user_id is None else str(user_id),
                  input_tokens=0 if images else 12, output_tokens=0 if images else 24, images=images)
    get_llm().store.record(usage)
    return usage


@contextmanager
def app_errors():
    """lfd-llm errors as the API's and the worker's errors (terminal: don't retry the job)."""
    try:
        yield
    except SpendLimitReached as exc:
        raise rate_limited(str(exc)) from exc
    except LLMUnavailable as exc:
        raise generation_unavailable(str(exc), terminal=True) from exc
    except LLMError as exc:
        raise generation_unavailable(str(exc)) from exc


def assert_user_quota(session, user_id: UUID) -> None:
    """Per-user daily token cap, then the app's daily spend cap."""
    del session  # usage lives in lfd_llm_usage, written in its own transaction
    llm = get_llm()
    since = day_start()
    if llm.store.tokens(since, user_id=user_id) >= get_settings().llm_daily_tokens_user_limit:
        raise rate_limited("Daily token quota exceeded")
    limit = llm.daily_limit_usd
    if limit is not None and llm.store.spent_usd(since) >= limit:
        raise rate_limited(f"Daily AI spend limit reached (${limit:g}). Try again tomorrow.")
