"""LLM contracts for shared tile content (atomic learning atoms)."""

from __future__ import annotations

import json
import logging
from typing import Protocol

from uuid import UUID

from app.features.content.models import CHECK_KINDS, CHECK_TYPES, CONTENT_KINDS
from app.features.platform.llm import app_errors, get_llm, record_fake, use_fakes

logger = logging.getLogger(__name__)

PROMPT_CONTENT = "content_bits_v6"


class ContentLLM(Protocol):
    name: str

    def generate_bits(
        self,
        name: str,
        description: str | None,
        *,
        kinds: list[str] | None = None,
        existing_checks: dict[str, dict] | None = None,
        existing_packs: list[dict] | None = None,
        pack_index: int = 1,
    ) -> tuple[dict, dict]: ...


def build_content_prompt(
    name: str,
    description: str | None,
    *,
    kinds: list[str] | None = None,
    existing_checks: dict[str, dict] | None = None,
    existing_packs: list[dict] | None = None,
    pack_index: int = 1,
) -> str:
    required = [k for k in (kinds or list(CONTENT_KINDS)) if k in CONTENT_KINDS]
    if not required:
        required = list(CONTENT_KINDS)
    checks_needed = [k for k in required if k in CHECK_KINDS]
    need_learn = "learn" in required
    topic = (name or "Topic").strip() or "Topic"

    parts = [
        f"Write one atomic learning for {topic}: one interesting learning bit clearly about this topic. "
        "Return JSON only with keys: "
        + ", ".join(required)
        + ".\n\n"
        "Shape:\n"
        "- learn: one short, standalone atomic learning bit — concrete, interesting, worth knowing\n"
        "- three tests (check1–check3): one of each type below, all checking that same bit\n\n"
        "Rules:\n"
        f"- Every sentence must be about {topic} itself (use the topic name when natural).\n"
        "- Do not digress into nearby or related topics; deepen this topic only.\n"
        "- Do not overlap other atomic learnings already written for this topic.\n"
        "- Never mention other learnings or these rules in the learner-facing text.\n"
        "- The learning bit must stand alone (no “as above”, no fluff, no generic intro).\n"
        "- Tests must stand alone and be worth asking — precise, not trivia or paraphrases of each other.\n"
    ]
    if need_learn:
        parts.append(
            "learn = {title, markdown}. Title: short (a few words, not a full sentence). "
            "Markdown: a few short paragraphs max. "
            "Make it interesting: a sharp fact, mechanism, or distinction someone is glad they learned.\n"
        )
    if checks_needed:
        parts.append(
            "Use these three check types (one each when writing a full atom):\n"
            "- mc: {type:'mc', question, choices (exactly 4 short strings), answer_index 0..3, explanation}\n"
            "- true_false: {type:'true_false', statement, answer (boolean), explanation}\n"
            "- cloze: {type:'cloze', prompt (with ___), choices (exactly 4 single-word or "
            "single-number strings), answer_index 0..3, explanation}\n"
            "Wrong answers should be plausible near-misses.\n"
        )
        if existing_checks:
            parts.append(
                "Avoid duplicating these existing checks in this atom: "
                + json.dumps(existing_checks)
                + "\n"
            )
    if existing_packs:
        parts.append(
            "Other atoms on this topic (do not repeat): "
            + json.dumps(existing_packs)
            + "\n"
        )
    parts.append(
        "\n"
        + json.dumps(
            {
                "topic": topic,
                "description": description or "",
                "pack_index": pack_index,
                "required_keys": required,
            }
        )
    )
    return "".join(parts)


class FakeContentLLM:
    name = "fake"

    def __init__(self, *, user_id: UUID | None = None) -> None:
        self.user_id = user_id
        self.heartbeat = None

    def generate_bits(
        self,
        name: str,
        description: str | None,
        *,
        kinds: list[str] | None = None,
        existing_checks: dict[str, dict] | None = None,
        existing_packs: list[dict] | None = None,
        pack_index: int = 1,
    ) -> tuple[dict, dict]:
        topic = (name or "Topic").strip() or "Topic"
        desc = (description or "").strip()
        required = [k for k in (kinds or list(CONTENT_KINDS)) if k in CONTENT_KINDS]
        facet = f"atom {pack_index}" if pack_index > 1 else "core idea"
        payload: dict = {}
        if "learn" in required:
            payload["learn"] = {
                "title": topic if pack_index == 1 else facet.title(),
                "markdown": (
                    f"**{topic}** ({facet}): "
                    f"{desc or 'One precise idea you can use right away.'} "
                    f"Hold onto that single idea about {topic}."
                ),
            }
        if pack_index == 1:
            check_templates = {
                "check1": {
                    "type": "mc",
                    "question": f"Which statement best fits {topic}?",
                    "choices": [
                        f"{topic} is a learning topic with a clear core idea.",
                        f"{topic} is unrelated to anything nearby.",
                        f"{topic} has no practical uses.",
                        f"{topic} only exists as a random label.",
                    ],
                    "answer_index": 0,
                    "explanation": f"The first choice matches how we introduce {topic}.",
                },
                "check2": {
                    "type": "true_false",
                    "statement": f"{topic} can be introduced with one clear core idea.",
                    "answer": True,
                    "explanation": f"Atomic learning starts from a clear core idea for {topic}.",
                },
                "check3": {
                    "type": "cloze",
                    "prompt": f"Learning {topic} works best in ___ steps.",
                    "choices": ["short", "endless", "random", "silent"],
                    "answer_index": 0,
                    "explanation": f"Short standalone steps fit {topic} best.",
                },
            }
        else:
            check_templates = {
                "check1": {
                    "type": "true_false",
                    "statement": f"{topic} can be learned in short standalone steps.",
                    "answer": True,
                    "explanation": f"Learning atoms are designed for short steps about {topic}.",
                },
                "check2": {
                    "type": "cloze",
                    "prompt": f"An atom about {topic} always includes exactly ___ checks.",
                    "choices": ["3", "1", "5", "10"],
                    "answer_index": 0,
                    "explanation": "Each atom has three test bits.",
                },
                "check3": {
                    "type": "mc",
                    "question": f"Which focus fits a later atom about {topic}?",
                    "choices": [
                        f"A different facet of {topic} not covered yet.",
                        f"A survey of unrelated subjects besides {topic}.",
                        f"Ignoring {topic} entirely.",
                        f"Only memorizing the word {topic}.",
                    ],
                    "answer_index": 0,
                    "explanation": f"Later atoms deepen {topic} without leaving the topic.",
                },
            }
        for kind in CHECK_KINDS:
            if kind not in required:
                continue
            payload[kind] = check_templates[kind]
        return normalize_bits(payload, required_kinds=required), record_fake("content", self.user_id)


class OpenAIContentLLM:
    name = "openai"

    def __init__(self, *, user_id: UUID | None = None) -> None:
        self.user_id = user_id
        self.heartbeat = None

    def generate_bits(
        self,
        name: str,
        description: str | None,
        *,
        kinds: list[str] | None = None,
        existing_checks: dict[str, dict] | None = None,
        existing_packs: list[dict] | None = None,
        pack_index: int = 1,
    ):
        required = [k for k in (kinds or list(CONTENT_KINDS)) if k in CONTENT_KINDS]
        prompt = build_content_prompt(
            name,
            description,
            kinds=required,
            existing_checks=existing_checks,
            existing_packs=existing_packs,
            pack_index=pack_index,
        )
        if callable(self.heartbeat):
            self.heartbeat()
        with app_errors():
            # Reasoning models spend output budget on hidden tokens; keep headroom.
            result = get_llm().json(prompt, feature="content", user_id=self.user_id, max_output_tokens=12288)
        parsed = result.value if isinstance(result.value, dict) else {}
        parsed.setdefault("schema_version", 1)
        parsed.setdefault("prompt_version", PROMPT_CONTENT)
        return normalize_bits(parsed, required_kinds=required), result.usage


def get_content_llm(*, user_id: UUID | None = None) -> ContentLLM:
    """OpenAI (fakes in tests)."""
    return FakeContentLLM(user_id=user_id) if use_fakes() else OpenAIContentLLM(user_id=user_id)


def _normalize_mc(check: dict, *, kind: str) -> dict:
    question = str(check.get("question") or "").strip()
    choices_raw = check.get("choices") if isinstance(check.get("choices"), list) else []
    choices = [str(item).strip() for item in choices_raw if str(item).strip()]
    if len(choices) < 4:
        raise ValueError(f"{kind} must include 4 choices")
    choices = choices[:4]
    try:
        answer_index = int(check.get("answer_index"))
    except (TypeError, ValueError) as exc:
        raise ValueError(f"{kind} answer_index must be an integer") from exc
    if answer_index < 0 or answer_index > 3:
        raise ValueError(f"{kind} answer_index must be 0..3")
    explanation = str(check.get("explanation") or "").strip() or None
    if not question:
        raise ValueError(f"{kind} is missing question")
    return {
        "type": "mc",
        "question": question,
        "choices": choices,
        "answer_index": answer_index,
        "explanation": explanation,
    }


def _normalize_true_false(check: dict, *, kind: str) -> dict:
    statement = str(check.get("statement") or check.get("question") or "").strip()
    if not statement:
        raise ValueError(f"{kind} is missing statement")
    raw = check.get("answer")
    if isinstance(raw, bool):
        answer = raw
    elif isinstance(raw, str) and raw.strip().lower() in {"true", "false"}:
        answer = raw.strip().lower() == "true"
    elif raw in (0, 1):
        answer = bool(raw)
    else:
        raise ValueError(f"{kind} answer must be a boolean")
    explanation = str(check.get("explanation") or "").strip() or None
    return {
        "type": "true_false",
        "statement": statement,
        "answer": answer,
        "explanation": explanation,
    }


def _is_single_cloze_token(value: str) -> bool:
    """Cloze choices must be one word or one number (no spaces/phrases)."""
    text = value.strip()
    if not text or any(ch.isspace() for ch in text):
        return False
    return True


def _normalize_cloze(check: dict, *, kind: str) -> dict:
    """Cloze = fill-in blank with one-word multiple choice (not free text)."""
    prompt = str(check.get("prompt") or check.get("question") or "").strip()
    if not prompt:
        raise ValueError(f"{kind} is missing prompt")
    choices_raw = check.get("choices") if isinstance(check.get("choices"), list) else []
    choices = [str(item).strip() for item in choices_raw if str(item).strip()]
    if len(choices) < 4:
        raise ValueError(f"{kind} must include 4 one-word choices")
    choices = choices[:4]
    for choice in choices:
        if not _is_single_cloze_token(choice):
            raise ValueError(f"{kind} choices must each be a single word or number")
    try:
        answer_index = int(check.get("answer_index"))
    except (TypeError, ValueError) as exc:
        raise ValueError(f"{kind} answer_index must be an integer") from exc
    if answer_index < 0 or answer_index > 3:
        raise ValueError(f"{kind} answer_index must be 0..3")
    explanation = str(check.get("explanation") or "").strip() or None
    return {
        "type": "cloze",
        "prompt": prompt,
        "choices": choices,
        "answer_index": answer_index,
        "explanation": explanation,
    }


def _normalize_check(raw: object, *, kind: str) -> dict:
    check = raw if isinstance(raw, dict) else {}
    raw_type = str(check.get("type") or "").strip().lower()
    if not raw_type:
        # Legacy bodies without type are multiple-choice.
        if "choices" in check or "answer_index" in check:
            raw_type = "mc"
        elif "statement" in check or isinstance(check.get("answer"), bool):
            raw_type = "true_false"
        elif "prompt" in check:
            raw_type = "cloze"
        else:
            raw_type = "mc"
    if raw_type not in CHECK_TYPES:
        raise ValueError(f"{kind} type must be one of {CHECK_TYPES}")
    if raw_type == "mc":
        return _normalize_mc(check, kind=kind)
    if raw_type == "true_false":
        return _normalize_true_false(check, kind=kind)
    return _normalize_cloze(check, kind=kind)


def normalize_bits(raw: dict, *, required_kinds: list[str] | None = None) -> dict:
    """Validate and normalize requested learn / check bodies."""
    if not isinstance(raw, dict):
        raise ValueError("Content JSON root must be an object")
    required = [k for k in (required_kinds or list(CONTENT_KINDS)) if k in CONTENT_KINDS]
    out: dict[str, dict] = {}
    if "learn" in required:
        row = raw.get("learn") if isinstance(raw.get("learn"), dict) else {}
        title = str(row.get("title") or "").strip() or None
        markdown = str(row.get("markdown") or row.get("text") or "").strip()
        if not markdown:
            raise ValueError("Content bit 'learn' is missing markdown")
        out["learn"] = {"title": title, "markdown": markdown}
    # Accept legacy "check" as check1 when generating check1.
    if "check1" in required and "check1" not in raw and isinstance(raw.get("check"), dict):
        raw = {**raw, "check1": raw["check"]}
    for kind in CHECK_KINDS:
        if kind not in required:
            continue
        out[kind] = _normalize_check(raw.get(kind), kind=kind)
    for kind in required:
        if kind not in out:
            raise ValueError(f"Missing content bit {kind!r}")
    return out


__all__ = [
    "ContentLLM",
    "FakeContentLLM",
    "OpenAIContentLLM",
    "PROMPT_CONTENT",
    "build_content_prompt",
    "get_content_llm",
    "normalize_bits",
]
