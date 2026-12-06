"""Phone-friendly full and hex-thumb sizes from one generated image (shaped by lfd-images)."""

from __future__ import annotations

from lfd_images import Shape, render_all

# Topic screen, retina detail. Model output is typically already ~1024.
FULL = Shape(aspect=(1, 1), max_width=1024, max_height=1024)
# Graph hex tiles: neighbour ~120–180 CSS px @3x; focus flower a bit larger.
THUMB = Shape(aspect=(1, 1), max_width=512, max_height=512, format="JPEG", quality=82)


def prepare_node_images(raw: bytes) -> tuple[bytes, bytes]:
    """(full PNG, thumb JPEG), both centre-cropped square, never upscaled."""
    out = render_all(raw, {"full": FULL, "thumb": THUMB})
    return out["full"], out["thumb"]
