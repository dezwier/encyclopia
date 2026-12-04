"""LLM contracts for neighborhood generation and topic sameness."""

from __future__ import annotations

from app.features.platform.neighborhood_llm.core import (
    BUCKETS,
    PROMPT_NEIGHBORHOOD,
    PROMPT_SAMENESS,
    NeighborhoodLLM,
    build_neighborhood_prompt,
    build_sameness_prompt,
    get_neighborhood_llm,
    parse_uuid,
)
from app.features.platform.neighborhood_llm.providers import (
    FakeNeighborhoodLLM,
    OpenAINeighborhoodLLM,
)

__all__ = [
    "BUCKETS",
    "PROMPT_NEIGHBORHOOD",
    "PROMPT_SAMENESS",
    "FakeNeighborhoodLLM",
    "NeighborhoodLLM",
    "OpenAINeighborhoodLLM",
    "build_neighborhood_prompt",
    "build_sameness_prompt",
    "get_neighborhood_llm",
    "parse_uuid",
]
