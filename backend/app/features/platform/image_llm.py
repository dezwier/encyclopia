"""Topic and pack images: prompts here, generation in lfd-images (through lfd-llm), a fake for tests."""

from __future__ import annotations

import logging
from typing import Protocol
from uuid import UUID

from lfd_images import FAKE_PNG, generate_image
from lfd_llm import Usage

from app.features.platform.llm import app_errors, get_llm, record_fake, use_fakes

logger = logging.getLogger(__name__)

PROMPT_IMAGE = "topic_image_v3"

_NO_TEXT = (
    "CRITICAL — TEXT-FREE IMAGE: "
    "Show zero writing in the frame. No letters, words, numbers, digits, captions, "
    "titles, subtitles, labels, annotations, callouts, arrows with words, sticky notes, "
    "whiteboard writing, chalk writing, book pages with readable prose, posters, "
    "street signs, product packaging text, logos, watermarks, UI chrome, or typography "
    "of any kind. Do not render the topic name or learning title as text. "
    "Do not draw equations, formulas, symbols-as-labels, charts with axis labels, "
    "or diagrams with named boxes — convey those ideas with concrete objects, scenes, "
    "light, gesture, and metaphor instead. "
    "The only exception is when the learning subject IS the craft of writing itself "
    "(e.g. the art of calligraphy, illuminated manuscripts as artifacts) and even then "
    "keep glyphs abstract/illegible rather than spelling real words. "
    "If unsure, omit all text. "
)

_IMAGE_STYLE = (
    "Style: photorealistic, mature editorial photography, clean single-subject "
    "composition, soft natural light, shallow depth of field, no logos, no UI, "
    "no watermarks, no collage, no borders. "
    "Prefer a realistic mature look unless the topic clearly demands another medium "
    "(myth, fantasy, abstract concept, cartoon characters, etc.). "
)


class ImageLLM(Protocol):
    name: str

    def generate_image(
        self,
        name: str,
        description: str | None,
        *,
        prompt: str | None = None,
    ) -> tuple[bytes, dict]: ...


def build_topic_image_prompt(name: str, description: str | None) -> str:
    topic = (name or "Topic").strip() or "Topic"
    desc = (description or "").strip()
    subject = f"{topic}."
    if desc:
        subject = f"{topic}: {desc}"
    return (
        f"{_NO_TEXT}"
        "Create one iconic square image that represents the learning topic below "
        "using only visual imagery — no written language in the picture. "
        f"{_IMAGE_STYLE}"
        f"Topic (for meaning only, never letter it into the image): {subject} "
        f"{_NO_TEXT}"
    )


def build_pack_image_prompt(
    name: str,
    description: str | None,
    *,
    learn_title: str,
    learn_markdown: str,
) -> str:
    topic = (name or "Topic").strip() or "Topic"
    desc = (description or "").strip()
    title = (learn_title or "").strip()
    bit = (learn_markdown or "").strip()
    if len(bit) > 600:
        bit = bit[:600].rstrip() + "…"
    subject_lines = [f"Topic (meaning only): {topic}."]
    if desc:
        subject_lines.append(f"Topic context (meaning only): {desc}")
    if title:
        subject_lines.append(f"Learning bit title (meaning only, never print it): {title}")
    if bit:
        subject_lines.append(
            f"Learning bit (conceptual guidance only — do not copy any of this prose "
            f"or its terms as text in the image): {bit}"
        )
    return (
        f"{_NO_TEXT}"
        "Create one square image that supports the atomic learning below "
        "(illustrate the specific idea with a scene or object, not a generic topic icon, "
        "and not a titled poster or textbook page). "
        f"{_IMAGE_STYLE}"
        + " ".join(subject_lines)
        + f" {_NO_TEXT}"
    )


class FakeImageLLM:
    name = "fake"

    def __init__(self, *, user_id: UUID | None = None) -> None:
        self.user_id = user_id
        self.heartbeat = None

    def generate_image(
        self,
        name: str,
        description: str | None,
        *,
        prompt: str | None = None,
    ) -> tuple[bytes, dict]:
        _ = (name, description, prompt)
        return FAKE_PNG, record_fake("image", self.user_id, images=1)


class OpenAIImageLLM:
    name = "openai"

    def __init__(self, *, user_id: UUID | None = None) -> None:
        self.user_id = user_id
        self.heartbeat = None

    def generate_image(
        self,
        name: str,
        description: str | None,
        *,
        prompt: str | None = None,
    ) -> tuple[bytes, Usage]:
        with app_errors():
            image = generate_image(get_llm(), prompt or build_topic_image_prompt(name, description),
                                   feature="image", user_id=self.user_id,
                                   heartbeat=self.heartbeat if callable(self.heartbeat) else None)
        return image.data, image.usage


def get_image_llm(*, user_id: UUID | None = None) -> ImageLLM:
    """OpenAI (fakes in tests)."""
    return FakeImageLLM(user_id=user_id) if use_fakes() else OpenAIImageLLM(user_id=user_id)
