"""Make the four fonts of the CV again (src/jobhunt/generator/fonts), from Arimo's own repository.

    pip install fonttools        # only for this script
    python scripts/cv_fonts.py

Arimo has the measures of Helvetica and Arial, so a CV looks as it always did, and it knows what
the fonts every PDF reader brings do not: the letters of all of Europe, arrows, ≥, −, ₂. Each file
keeps those characters and leaves the rest out: 125 kB instead of 500. It is under the SIL Open
Font License, with no reserved names.
"""

from __future__ import annotations

import io
import urllib.request
from pathlib import Path

from fontTools import subset
from fontTools.ttLib import TTFont
from fontTools.varLib import instancer

OUT = Path(__file__).resolve().parents[1] / "src/jobhunt/generator/fonts"
SOURCE = (
    "https://raw.githubusercontent.com/googlefonts/arimo/"
    "4a6255f269916ae7ad3fc2706b0935e7621396b8/fonts/variable/"
)
UPRIGHT, SLANTED = "Arimo%5Bwght%5D.ttf", "Arimo-Italic%5Bwght%5D.ttf"
STYLES = {  # style: file, weight, its bits in OS/2.fsSelection and in head.macStyle
    "Regular": (UPRIGHT, 400, 1 << 6, 0),
    "Bold": (UPRIGHT, 700, 1 << 5, 1),
    "Italic": (SLANTED, 400, 1, 2),
    "BoldItalic": (SLANTED, 700, 1 | 1 << 5, 3),
}
BLOCKS = [
    (0x20, 0x7E), (0xA0, 0x24F),  # Latin, with every accent of Europe
    (0x2B0, 0x36F), (0x1E00, 0x1EFF), (0x370, 0x4FF),  # loose accents, Vietnamese, Greek, Cyrillic
    (0x2000, 0x209F), (0x20A0, 0x20BF), (0x2100, 0x218F),  # punctuation, ₂, currencies, ™ and №
    (0x2190, 0x21FF), (0x2200, 0x22FF), (0x25A0, 0x25FF), (0xFB00, 0xFB06),  # →, ≥, ▪, ﬁ
]  # fmt: skip


def make(style: str, source: bytes) -> TTFont:
    _, weight, selection, mac = STYLES[style]
    font = TTFont(io.BytesIO(source), recalcTimestamp=False)  # the same file every time
    font = instancer.instantiateVariableFont(font, {"wght": weight})
    for record in [n for n in font["name"].names if n.nameID > 14 or n.nameID in (3,)]:
        font["name"].names.remove(record)
    plain = "Bold Italic" if style == "BoldItalic" else style
    for name_id, text in ((1, "Arimo"), (2, plain), (4, f"Arimo {plain}"), (6, f"Arimo-{style}")):
        font["name"].setName(text, name_id, 3, 1, 0x409)
    font["OS/2"].fsSelection = font["OS/2"].fsSelection & ~0b1100001 | selection
    font["head"].macStyle = mac
    options = subset.Options(hinting=False, layout_features=[], notdef_outline=True)
    options.name_IDs = ["*"]
    options.drop_tables += ["GSUB", "GPOS", "GDEF", "STAT", "MVAR", "HVAR", "gasp"]
    cut = subset.Subsetter(options)
    cut.populate(unicodes={c for a, b in BLOCKS for c in range(a, b + 1)} & set(font.getBestCmap()))
    cut.subset(font)
    return font


if __name__ == "__main__":
    OUT.mkdir(parents=True, exist_ok=True)
    files = {f: urllib.request.urlopen(SOURCE + f, timeout=60).read() for f in (UPRIGHT, SLANTED)}
    for style, (file, *_) in STYLES.items():
        path = OUT / f"Arimo-{style}.ttf"
        make(style, files[file]).save(path, reorderTables=False)
        print(f"{path.name}: {path.stat().st_size // 1000} kB")
