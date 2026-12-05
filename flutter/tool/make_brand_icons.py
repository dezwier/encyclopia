"""Render the Encyclopia brand mark: a focus tile with its role-coloured
knowledge-graph neighbourhood (parents above, siblings at the sides, children
below, related in ochre, extended tiles fading outward).

Writes the PNGs in assets/branding/. Run from flutter/:
    python3 tool/make_brand_icons.py [--site PATH]   # --site PATH also writes a 256px transparent dark mark
Then: dart run flutter_launcher_icons && dart run flutter_native_splash:create
"""

import math
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter

OUT = Path(__file__).resolve().parent.parent / "assets" / "branding"
SIZE = 1024
SS = 4  # supersampling
SQ3 = math.sqrt(3)

PAPER = {"light": (244, 241, 234), "dark": (22, 24, 28)}

# Role fills, lifted from graph_layout.dart roleFill (light), brighter mid-tones for dark.
ROLES = {
    "light": {
        "focus": (74, 85, 102),
        "parent": (138, 175, 207),
        "sibling": (217, 142, 150),
        "child": (151, 191, 136),
        "related": (220, 173, 106),
    },
    "dark": {
        "focus": (214, 218, 226),
        "parent": (100, 138, 176),
        "sibling": (172, 98, 110),
        "child": (96, 146, 112),
        "related": (186, 142, 80),
    },
}

# Flat-top axial cells (q, r) -> (role, fade toward paper 0..1): the focus tile, its
# neighbours in full colour, then an uneven outer ring fading out.
TILES = {
    (0, 0): ("focus", 0.0),
    (0, -1): ("parent", 0.0),
    (1, -1): ("parent", 0.0),
    (1, 0): ("sibling", 0.0),
    (0, 1): ("child", 0.0),
    (-1, 1): ("child", 0.0),
    (-1, 0): ("sibling", 0.0),
    (-1, -1): ("parent", 0.4),
    (0, -2): ("parent", 0.4),
    (2, -1): ("related", 0.0),
    (2, -2): ("parent", 0.55),
    (1, 1): ("child", 0.4),
    (-2, 1): ("related", 0.0),
    (-1, 2): ("child", 0.45),
    (1, -3): ("parent", 0.7),
    (3, -1): ("sibling", 0.65),
    (-2, 3): ("child", 0.7),
}

# Splash mark width in dp, the same in every splash. Android 12+ shows its splash icon
# at 288dp clipped to a 192dp circle, and the mark's farthest corner sits 0.67 widths
# from its centre, so it must stay under ~140dp to show whole there too.
SPLASH_MARK_DP = 136
FLUTTER_SPLASH_DP = 256  # BrandedSplash.markSize and the native launch image size
ANDROID12_ICON_DP = 288

GAP = 0.09  # inset per tile, in lattice units
CORNER = 0.16


def axial(q, r):
    return 1.5 * q, SQ3 / 2 * q + SQ3 * r


def hex_verts(cx, cy, rad):
    return [(cx + rad * math.cos(math.radians(60 * i)), cy + rad * math.sin(math.radians(60 * i))) for i in range(6)]


def rounded(verts, corner, steps=10):
    """Polyline approximating roundedPolygonPath (quadratic corners)."""
    n = len(verts)
    pts = []
    for i in range(n):
        px, py = verts[i - 1]
        cx, cy = verts[i]
        nx, ny = verts[(i + 1) % n]
        dp = math.hypot(px - cx, py - cy)
        dn = math.hypot(nx - cx, ny - cy)
        r = min(corner, min(dp, dn) * 0.4)
        p1 = (cx + (px - cx) * r / dp, cy + (py - cy) * r / dp)
        p2 = (cx + (nx - cx) * r / dn, cy + (ny - cy) * r / dn)
        for k in range(steps + 1):
            t = k / steps
            a, b, c = (1 - t) ** 2, 2 * (1 - t) * t, t * t
            pts.append((a * p1[0] + b * cx + c * p2[0], a * p1[1] + b * cy + c * p2[1]))
    return pts


def mix(a, b, t):
    return tuple(round(x + (y - x) * t) for x, y in zip(a, b))


def shapes(theme):
    """[(polygon in lattice units, colour)] back to front."""
    pal, paper = ROLES[theme], PAPER[theme]
    items = []
    for (q, r), (role, fade) in TILES.items():
        cx, cy = axial(q, r)
        items.append((rounded(hex_verts(cx, cy, 1 - GAP), CORNER), mix(pal[role], paper, fade)))
    return items


def bounds(items):
    xs = [x for poly, _ in items for x, _ in poly]
    ys = [y for poly, _ in items for _, y in poly]
    return min(xs), min(ys), max(xs), max(ys)


def render_mark(theme, extent=0.70, size=SIZE, shadow=True):
    """Transparent RGBA mark whose larger side spans `extent` of the canvas."""
    items = shapes(theme)
    x0, y0, x1, y1 = bounds(items)
    S = size * SS
    scale = extent * S / max(x1 - x0, y1 - y0)
    ox, oy = S / 2 - (x0 + x1) / 2 * scale, S / 2 - (y0 + y1) / 2 * scale

    def px(poly):
        return [(ox + x * scale, oy + y * scale) for x, y in poly]

    img = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    if shadow:
        mask = Image.new("L", (S, S), 0)
        md = ImageDraw.Draw(mask)
        dy = 0.06 * scale
        for poly, _ in items:
            md.polygon([(x, y + dy) for x, y in px(poly)], fill=255)
        mask = mask.filter(ImageFilter.GaussianBlur(0.12 * scale))
        alpha = 0.22 if theme == "light" else 0.55
        sh = Image.new("RGBA", (S, S), (0, 0, 0, 0))
        sh.putalpha(mask.point(lambda v: int(v * alpha)))
        img = Image.alpha_composite(img, sh)
    d = ImageDraw.Draw(img)
    for poly, col in items:
        d.polygon(px(poly), fill=col + (255,))
    return img.resize((size, size), Image.LANCZOS)


def on_paper(mark, theme):
    bg = Image.new("RGBA", mark.size, PAPER[theme] + (255,))
    return Image.alpha_composite(bg, mark)


def main():
    for theme, suffix in (("light", ""), ("dark", "_dark")):
        mark = render_mark(theme)
        on_paper(mark, theme).convert("RGB").save(OUT / f"app_icon{suffix}.png")
        render_mark(theme, extent=SPLASH_MARK_DP / FLUTTER_SPLASH_DP).save(OUT / f"splash_mark{suffix}.png")
        render_mark(theme, extent=SPLASH_MARK_DP / ANDROID12_ICON_DP).save(
            OUT / f"splash_mark_android12{suffix}.png"
        )
        # adaptive / tinted foreground: keep inside the 66% safe circle
        render_mark(theme, extent=0.60).save(OUT / f"app_icon_fg{suffix}.png")
    if "--site" in sys.argv:
        dest = Path(sys.argv[sys.argv.index("--site") + 1])
        mark = render_mark("dark", extent=0.96, shadow=False)
        mark.resize((256, 256), Image.LANCZOS).save(dest)
        print("wrote", dest)


if __name__ == "__main__":
    main()
