"""Encyclopia on lfd-llm: quotas, the spend cap, OpenAI providers and error mapping."""

from __future__ import annotations

from types import SimpleNamespace as NS

import pytest
from lfd_llm import LLM, Usage

from app.core.errors import AppError
from app.features.platform import llm as llm_module
from app.features.platform.content_llm import OpenAIContentLLM
from app.features.platform.llm import assert_user_quota, get_llm
from app.features.platform.neighborhood_llm import OpenAINeighborhoodLLM


class FakeOpenAI:
    def __init__(self, *replies):
        self.replies = list(replies)
        self.chat = NS(completions=NS(create=self._create))

    def _create(self, **kwargs):
        reply = self.replies.pop(0)
        if isinstance(reply, Exception):
            raise reply
        return NS(choices=[NS(message=NS(content=reply))],
                  usage=NS(prompt_tokens=100, completion_tokens=50, prompt_tokens_details=None))


@pytest.fixture
def openai_llm(monkeypatch):
    def install(*replies, **options):
        llm = LLM(app="encyclopia", client=FakeOpenAI(*replies), store=get_llm().store, **options)
        monkeypatch.setattr(llm_module, "get_llm", lambda: llm)
        for module in ("content_llm", "neighborhood_llm.providers"):
            monkeypatch.setattr(f"app.features.platform.{module}.get_llm", lambda: llm)
        return llm

    return install


def test_user_token_quota(session, user, monkeypatch):
    monkeypatch.setattr(llm_module.get_settings(), "llm_daily_tokens_user_limit", 100)
    assert_user_quota(session, user.id)
    get_llm().store.record(Usage(feature="content", model="gpt-5-mini", user_id=str(user.id), input_tokens=100))
    with pytest.raises(AppError) as exc:
        assert_user_quota(session, user.id)
    assert exc.value.code == "RATE_LIMITED"


def test_daily_spend_cap(session, user):
    get_llm().store.record(Usage(feature="content", model="gpt-5-mini", cost_usd=3.0))
    with pytest.raises(AppError) as exc:
        assert_user_quota(session, user.id)
    assert "$3" in exc.value.message


def test_openai_neighborhood_records_usage_per_feature(user, openai_llm):
    openai_llm('{"matches": {"k": null}}')
    matched, usage = OpenAINeighborhoodLLM(user_id=user.id).match_topics(
        [{"key": "k", "name": "Cats", "existing": []}])
    assert matched == {"matches": {"k": None}}
    assert usage.feature == "sameness"
    row = get_llm().store.daily(1)[0]
    assert (row["feature"], row["calls"], row["input_tokens"]) == ("sameness", 1, 100)


def test_invalid_json_twice_is_a_retryable_job_error(user, openai_llm):
    openai_llm("nope", "nope")
    with pytest.raises(AppError) as exc:
        OpenAIContentLLM(user_id=user.id).generate_bits("Cats", None)
    assert exc.value.code == "GENERATION_UNAVAILABLE"
    assert not exc.value.details.get("terminal")
    assert get_llm().store.daily(1)[0]["calls"] == 2  # both paid calls are counted


def test_spend_cap_stops_before_calling_openai(user, openai_llm):
    llm = openai_llm(daily_limit_usd=3.0)
    llm.store.record(Usage(feature="content", model="gpt-5-mini", cost_usd=3.0))
    with pytest.raises(AppError) as exc:
        OpenAIContentLLM(user_id=user.id).generate_bits("Cats", None)
    assert exc.value.code == "RATE_LIMITED"
