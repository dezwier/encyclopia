"""Neighborhood LLM protocol, prompts, and shared helpers."""

from __future__ import annotations

import json
from typing import Protocol
from uuid import UUID

from app.features.knowledge_graph.identity import canonical_key_for

PROMPT_NEIGHBORHOOD = "neighborhood_v6"
PROMPT_SAMENESS = "sameness_v3"

BUCKETS = ("parents", "siblings", "children", "acquaintances")


class NeighborhoodLLM(Protocol):
    name: str

    def generate_neighborhood(self, topic: str, counts: dict[str, int]) -> tuple[dict, dict]: ...

    def match_topics(self, candidates: list[dict]) -> tuple[dict, dict]: ...




def _topic(name: str, description: str) -> dict:
    return {"name": name, "description": description}


def _distribute(total: int, min_per: int) -> dict[str, int]:
    """Split a total across four buckets with at least min_per each when possible."""
    total = max(0, int(total))
    min_per = max(0, int(min_per))
    if total == 0:
        return {bucket: 0 for bucket in BUCKETS}
    reserved = min(total, min_per * len(BUCKETS))
    base = reserved // len(BUCKETS) if reserved else 0
    sizes = {bucket: base for bucket in BUCKETS}
    leftover = total - base * len(BUCKETS)
    # Prefer children, then acquaintances, siblings, parents for extras.
    order = ("children", "acquaintances", "siblings", "parents")
    index = 0
    while leftover > 0:
        sizes[order[index % len(order)]] += 1
        leftover -= 1
        index += 1
    return sizes


def build_neighborhood_prompt(topic: str, counts: dict) -> str:
    total = int(counts.get("total") or 16)
    prefer = counts.get("prefer_buckets") if isinstance(counts.get("prefer_buckets"), list) else []
    exclude_titles = [
        str(title).strip()
        for title in (counts.get("exclude_titles") or [])
        if str(title).strip()
    ]
    prefer_line = ""
    if prefer:
        prefer_line = (
            f" Prefer adding into these underfilled roles when they fit: "
            f"{', '.join(map(str, prefer))}."
        )
    exclude_line = ""
    if exclude_titles:
        exclude_line = (
            " Do not repeat these existing neighbor titles (or near-variants): "
            + ", ".join(exclude_titles)
            + "."
        )
    return (
        "Build a learning neighborhood around one topic. Return JSON only with keys "
        "focus, parents, siblings, children, acquaintances. "
        "focus is {name, description}. Each other key is an array of {name, description}. "
        f"Aim for about {total} related topics in total. "
        "You decide how many go in each role: vaguely a bit of everything, "
        "usually most as children, otherwise whatever best covers a cloud of related topics."
        f"{prefer_line}{exclude_line} "
        "Parents = broader. Siblings = peers under a shared broader class. "
        "Children = narrower. Acquaintances = related but not parent/sibling/child. "
        "Names: short Wikipedia-style titles; one node per concept "
        "(no singular/plural pairs, British/American spelling pairs, or title vs "
        "title+Documentary/Film/Series). "
        "Descriptions: one short standalone sentence; do not name the seed topic. "
        "No duplicates across buckets. Seed: "
        + json.dumps(
            {
                "topic": topic,
                "total": total,
                "exclude_titles": exclude_titles,
            }
        )
    )


def build_sameness_prompt(candidates: list[dict]) -> str:
    return (
        "Decide which existing topics are the same concept as each candidate. Return JSON "
        '{"matches": {"<key>": "<uuid-or-null>"}}. '
        "Match aggressively when wording differs but the real-world subject is the same. "
        "Always treat these as the same concept: singular↔plural (Dinosaur/Dinosaurs), "
        "common↔scientific taxon labels (Dinosaurs/Dinosauria, Ornithischia/Ornithischians, "
        "Theropoda/Theropods, Sauropoda/Sauropods), "
        "British↔American spelling (Paleontology/Palaeontology, Archaeology/Archeology), "
        "and a work title ↔ the same title plus a medium qualifier "
        "(The Last Dance / The Last Dance Documentary; also Film, Series, Album, Podcast, Show). "
        "Pick the best existing id when several are close. "
        "Return null only when they are clearly different subjects "
        "(Bass the fish vs Bass the musical range).\n"
        + json.dumps({"candidates": candidates})
    )


def _normalize_sameness(parsed: dict) -> dict:
    matches = parsed.get("matches") if isinstance(parsed, dict) else {}
    if not isinstance(matches, dict):
        matches = {}
    cleaned = {
        str(key): (str(value) if value not in (None, "", "null") else None)
        for key, value in matches.items()
    }
    return {"matches": cleaned}


def _exclude_keys(counts: dict) -> set[str]:
    raw = counts.get("exclude_titles") if isinstance(counts, dict) else None
    if not isinstance(raw, list):
        return set()
    return {canonical_key_for(str(title)) for title in raw if str(title).strip()}


def _without_excluded(rows: list[dict], exclude: set[str]) -> list[dict]:
    if not exclude:
        return rows
    return [row for row in rows if canonical_key_for(str(row.get("name") or "")) not in exclude]


def _normalize_neighborhood(raw: dict, counts: dict[str, int]) -> dict:
    focus = raw.get("focus") if isinstance(raw.get("focus"), dict) else {}
    result = {
        "focus": {
            "name": str(focus.get("name") or "Topic").strip() or "Topic",
            "description": str(focus.get("description") or "").strip() or None,
        }
    }
    exclude = _exclude_keys(counts)
    kept: dict[str, list[dict]] = {}
    for bucket in BUCKETS:
        rows = raw.get(bucket) if isinstance(raw.get(bucket), list) else []
        cleaned = []
        for row in rows:
            if not isinstance(row, dict):
                continue
            name = str(row.get("name") or "").strip()
            if not name or canonical_key_for(name) in exclude:
                continue
            cleaned.append(
                {
                    "name": name,
                    "description": str(row.get("description") or "").strip() or None,
                }
            )
        kept[bucket] = cleaned

    # Preserve the model's mix; only drop excluded titles and cap at total.
    total = int(counts.get("total") or sum(len(v) for v in kept.values()) or 16)
    used = sum(len(v) for v in kept.values())
    # Trim extras while preferring to keep children.
    trim_order = ("parents", "siblings", "acquaintances", "children")
    while used > total:
        progressed = False
        for bucket in trim_order:
            if used <= total:
                break
            if kept[bucket]:
                kept[bucket].pop()
                used -= 1
                progressed = True
        if not progressed:
            break
    result.update(kept)
    return result


def get_neighborhood_llm(*, user_id: UUID | None = None) -> NeighborhoodLLM:
    """OpenAI (fakes in tests)."""
    from app.features.platform.llm import use_fakes
    from app.features.platform.neighborhood_llm.providers import (
        FakeNeighborhoodLLM,
        OpenAINeighborhoodLLM,
    )

    if use_fakes():
        return FakeNeighborhoodLLM(user_id=user_id)
    return OpenAINeighborhoodLLM(user_id=user_id)


def parse_uuid(value: object) -> UUID | None:
    if value is None:
        return None
    try:
        return UUID(str(value))
    except (TypeError, ValueError):
        return None
