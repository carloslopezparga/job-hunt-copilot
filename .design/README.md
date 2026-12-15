# Rebuilding the design assets

Tokens and rules: [`DESIGN.md`](DESIGN.md).

| Asset | Source | Command |
| --- | --- | --- |
| `docs/hero.svg` (1200 × 400) | `.design/build_hero.py` | `python .design/build_hero.py` |

## Hero banner

From the repository root, with Python 3.12+ (standard library only, no install needed):

```bash
python .design/build_hero.py
```

It writes `docs/hero.svg` (about 34 KiB). It needs network access to
`fonts.googleapis.com` and `fonts.gstatic.com`: for each font and weight it asks the Google
Fonts CSS2 API for a subset holding only the glyphs the banner draws (the `text=` parameter)
and embeds it as base64 WOFF2. GitHub shows README images through `<img>`, which cannot load
external fonts, so embedding is what makes Syne and Instrument Sans appear on GitHub.

Offline, or to preview a layout change quickly:

```bash
python .design/build_hero.py --no-fonts --out /tmp/hero-preview.svg
```

That version uses the system fallback fonts and is not meant to be committed.

### Changing it

- **Text**: edit `SUBTITLE`, the strings in `layout()` and `LABEL` (the accessible
  description). Then update the `alt` of the banner `<img>` at the top of `README.md` so it
  says the same.
- **Weights panel**: `WEIGHTS` mirrors `DEFAULT_WEIGHTS` in `src/jobhunt/scoring.py`. If the
  defaults change, change them here too.
- **Tokens**: the constants at the top of the script (`BG`, `INK`, `ACCENT`, …) mirror
  `DESIGN.md`. Change both.
- SVG text does not wrap: keep each subtitle line within the left column (it ends at about
  x = 660) and check the result.

### Checking it

Check that the file is valid XML, then open it in a browser and look at it next to
`DESIGN.md`: the title must be in Syne and the rest in Instrument Sans, not a fallback font.

```bash
python -c "import xml.dom.minidom as m; m.parse('docs/hero.svg'); print('valid XML')"
```

Running the script twice gives byte-identical output as long as Google Fonts serves the
same font version, so an unchanged rebuild shows no diff.
