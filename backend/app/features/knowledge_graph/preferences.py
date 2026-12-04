"""Global neighborhood size settings."""

from __future__ import annotations

from typing import Any

from app.features.accounts.models import User

# Shared expand / canvas budget (not per-user).
# Expand aims for `total` direct neighbors; the canvas shows at most
# `canvas_max` tiles (focus + directs + extended), filling extended after directs.
DEFAULTS = {
    "total": 16,
    "extended": 14,
    "canvas_max": 30,
}

def neighborhood_counts(user: User | None = None, raw: dict | None = None) -> dict[str, int]:
    """Global neighborhood sizes. `user` / `raw` ignored (API compat)."""
    del user, raw
    total = DEFAULTS["total"]
    return {
        "total": total,
        "extended": DEFAULTS["extended"],
        "canvas_max": DEFAULTS["canvas_max"],
        "min_per_bucket": min_per_bucket(total),
    }


def min_per_bucket(total: int) -> int:
    """At least one of each when possible; two when the budget is comfortable."""
    if total < 4:
        return 1
    return 2 if total >= 12 else 1


def merge_neighborhood_prefs(preferences: dict | None, updates: dict[str, Any] | None = None) -> dict:
    """Drop any stored personal neighborhood sizes (sizes are global only)."""
    del updates
    current = dict(preferences or {})
    current.pop("neighborhood", None)
    current.pop("llm_provider", None)  # OpenAI only now; no per-user provider
    return current
