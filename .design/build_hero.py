"""Regenerate docs/hero.svg, the 1200x400 README banner.

Tokens come from .design/DESIGN.md; keep both in sync. Standard library only.

    python .design/build_hero.py              # embeds font subsets (needs network)
    python .design/build_hero.py --no-fonts   # offline: system fallback fonts

GitHub shows README images through <img>, which cannot load external fonts, so the
script asks Google Fonts for subsets that hold only the glyphs drawn here (the `text=`
parameter of the CSS2 API) and embeds them as base64 WOFF2. Syne and Instrument Sans
are licensed under the SIL Open Font License 1.1, which allows embedding in documents.
"""

from __future__ import annotations

import argparse
import base64
import re
import urllib.parse
import urllib.request
from dataclasses import dataclass
from pathlib import Path
from xml.sax.saxutils import escape

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "docs" / "hero.svg"

# Tokens (.design/DESIGN.md)
BG = "#0b0b0b"
INK = "#f2ede6"
ACCENT = "#d9a441"
LINE_OPACITY = ".14"  # stroke: 1px rgba(242,237,230,.14)
MUTED_OPACITY = ".68"  # secondary text: ink at 68% (about 8:1 on BG)
RADIUS = 18
DISPLAY = "Syne"
TEXT = "Instrument Sans"
FALLBACK = "system-ui,-apple-system,'Segoe UI',Helvetica,Arial,sans-serif"

W, H = 1200, 400
PAD = 64
SEP = "\u00a0 · \u00a0"  # a middle dot with room to breathe (SVG collapses plain spaces)

# Default scoring weights, as in src/jobhunt/scoring.py (DEFAULT_WEIGHTS).
WEIGHTS = [
    ("Role", 20),
    ("Contract", 20),
    ("Location", 20),
    ("Skills", 15),
    ("Sector", 10),
    ("Dates", 10),
    ("Remote", 5),
]

SUBTITLE = [
    "Reads public Greenhouse, Lever and Ashby job boards, scores",
    "every posting 0–100 against your profile and drafts a tailored",
    "CV, cover letter and LinkedIn note for the best matches.",
]

LABEL = (
    "job-hunt-copilot: Python CLI and Telegram bot. Reads public Greenhouse, Lever and Ashby"
    " job boards, scores every posting 0 to 100 against your profile and drafts a tailored CV,"
    " cover letter and LinkedIn note for the best matches. It never applies for you."
)


@dataclass
class Text:
    x: float
    y: float
    family: str
    weight: int
    size: float
    content: str | list[tuple[str, str]]  # plain text, or (text, fill) runs
    fill: str = INK
    opacity: str | None = None
    anchor: str | None = None

    def chars(self) -> str:
        if isinstance(self.content, str):
            return self.content
        return "".join(run for run, _ in self.content)

    def svg(self) -> str:
        attrs = [
            f'x="{self.x:g}"',
            f'y="{self.y:g}"',
            f'font-family="{self.family},{FALLBACK}"',
            f'font-weight="{self.weight}"',
            f'font-size="{self.size:g}"',
            f'fill="{self.fill}"',
        ]
        if self.opacity:
            attrs.append(f'fill-opacity="{self.opacity}"')
        if self.anchor:
            attrs.append(f'text-anchor="{self.anchor}"')
        if isinstance(self.content, str):
            body = escape(self.content)
        else:
            body = "".join(
                f'<tspan fill="{fill}">{escape(run)}</tspan>' for run, fill in self.content
            )
        return f"<text {' '.join(attrs)}>{body}</text>"


def layout() -> tuple[list[str], list[Text]]:
    shapes: list[str] = []
    texts: list[Text] = []

    # Frame: 18px radius, 1px hairline. Inset by half a pixel so the stroke stays crisp.
    shapes.append(
        f'<rect x=".5" y=".5" width="{W - 1}" height="{H - 1}" rx="{RADIUS - 0.5:g}" '
        f'fill="{BG}" stroke="{INK}" stroke-opacity="{LINE_OPACITY}"/>'
    )

    # Left column: what it is.
    shapes.append(f'<circle cx="{PAD + 4}" cy="83" r="4" fill="{ACCENT}"/>')
    texts.append(
        Text(PAD + 18, 88, TEXT, 600, 15, f"Python CLI{SEP}Telegram bot", opacity=MUTED_OPACITY)
    )
    hyphen = ("-", ACCENT)
    texts.append(
        Text(
            PAD - 3,
            168,
            DISPLAY,
            700,
            66,
            [("job", INK), hyphen, ("hunt", INK), hyphen, ("copilot", INK)],
        )
    )
    for i, line in enumerate(SUBTITLE):
        texts.append(Text(PAD, 222 + i * 31, TEXT, 400, 21, line))
    texts.append(
        Text(
            PAD,
            336,
            TEXT,
            600,
            17,
            "It never applies for you: you review every draft and send it yourself.",
            fill=ACCENT,
        )
    )

    # Right panel: the score and its default weights (real values from scoring.py).
    px, py, pw, ph = 784, 56, 352, 288
    shapes.append(
        f'<rect x="{px + 0.5:g}" y="{py + 0.5:g}" width="{pw - 1}" height="{ph - 1}" '
        f'rx="{RADIUS - 0.5:g}" fill="{INK}" fill-opacity=".025" '
        f'stroke="{INK}" stroke-opacity="{LINE_OPACITY}"/>'
    )
    ix, right = px + 28, px + pw - 28
    texts.append(Text(ix, py + 48, DISPLAY, 700, 26, [("Score ", INK), ("0–100", ACCENT)]))
    texts.append(
        Text(
            ix,
            py + 74,
            TEXT,
            400,
            14,
            f"Default weights{SEP}tune them in profile.yaml",
            opacity=MUTED_OPACITY,
        )
    )
    shapes.append(
        f'<line x1="{ix}" y1="{py + 94.5:g}" x2="{right}" y2="{py + 94.5:g}" '
        f'stroke="{INK}" stroke-opacity="{LINE_OPACITY}"/>'
    )
    bar_x, bar_w, bar_h = ix + 96, 160, 6
    for i, (name, weight) in enumerate(WEIGHTS):
        y = py + 124 + i * 25
        texts.append(Text(ix, y, TEXT, 400, 15, name))
        shapes.append(
            f'<rect x="{bar_x}" y="{y - 8}" width="{bar_w}" height="{bar_h}" rx="3" '
            f'fill="{INK}" fill-opacity="{LINE_OPACITY}"/>'
        )
        shapes.append(
            f'<rect x="{bar_x}" y="{y - 8}" width="{bar_w * weight / 20:g}" height="{bar_h}" '
            f'rx="3" fill="{ACCENT}"/>'
        )
        texts.append(Text(right, y, TEXT, 600, 15, str(weight), anchor="end"))
    return shapes, texts


def fetch_font(family: str, weight: int, chars: str) -> bytes:
    """WOFF2 subset of `family` at `weight` holding only `chars` (Google Fonts CSS2 API)."""
    query = urllib.parse.urlencode(
        {"family": f"{family}:wght@{weight}", "text": "".join(sorted(set(chars)))}
    )
    # A current browser user agent makes the API answer with WOFF2.
    headers = {"User-Agent": "Mozilla/5.0 (X11; Linux x86_64) Chrome/120 Safari/537.36"}
    request = urllib.request.Request(f"https://fonts.googleapis.com/css2?{query}", headers=headers)
    with urllib.request.urlopen(request, timeout=30) as response:
        css = response.read().decode()
    urls = re.findall(r"src:\s*url\((https://fonts\.gstatic\.com/[^)]+)\)", css)
    if len(urls) != 1:
        raise RuntimeError(f"expected one font file for {family} {weight}, got {len(urls)}")
    with urllib.request.urlopen(urllib.request.Request(urls[0], headers=headers), timeout=30) as r:
        return r.read()


def font_faces(texts: list[Text]) -> str:
    needed: dict[tuple[str, int], set[str]] = {}
    for t in texts:
        needed.setdefault((t.family, t.weight), set()).update(t.chars())
    faces = []
    for (family, weight), chars in sorted(needed.items()):
        data = base64.b64encode(fetch_font(family, weight, "".join(chars))).decode()
        faces.append(
            f"@font-face{{font-family:'{family}';font-weight:{weight};font-display:swap;"
            f"src:url(data:font/woff2;base64,{data}) format('woff2')}}"
        )
    return "".join(faces)


def build(embed_fonts: bool) -> str:
    shapes, texts = layout()
    style = f"<style>{font_faces(texts)}</style>" if embed_fonts else ""
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" '
        f'viewBox="0 0 {W} {H}" role="img" aria-labelledby="t d">'
        f'<title id="t">job-hunt-copilot</title><desc id="d">{escape(LABEL)}</desc>'
        f"{style}\n" + "\n".join(shapes + [t.svg() for t in texts]) + "\n</svg>\n"
    )


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--no-fonts", action="store_true", help="do not embed font subsets")
    parser.add_argument("--out", type=Path, default=OUT)
    args = parser.parse_args()
    svg = build(embed_fonts=not args.no_fonts)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(svg, encoding="utf-8")
    print(f"wrote {args.out} ({len(svg.encode()) / 1024:.1f} KiB)")


if __name__ == "__main__":
    main()
