# Design system

The visual system for job-hunt-copilot's public-facing assets. Today that is one file:
`docs/hero.svg`, the README banner. The tokens below are the source of truth; the generator
`.design/build_hero.py` repeats them as constants, so change both together.

## Tokens

### Color

| Token | Value | Use |
| --- | --- | --- |
| `bg` | `#0b0b0b` | Every background |
| `ink` | `#f2ede6` | Headings and body text |
| `ink-muted` | `#f2ede6` at 68% opacity | Secondary text only (meta line, captions) |
| `accent` | `#d9a441` | One idea per surface: the key claim, a figure, a marker |
| `line` | `rgba(242,237,230,.14)` | Every border, divider and empty track, always 1px |

In SVG, write `rgba` colors as a hex color plus an opacity attribute
(`stroke="#f2ede6" stroke-opacity=".14"`): same result, and older renderers understand it.

Contrast on `bg` (WCAG 2.x): `ink` 16.9:1, `ink-muted` 8.0:1, `accent` 8.7:1. All pass
AA for normal text.

### Type

| Token | Family | Weights | Use |
| --- | --- | --- | --- |
| `display` | Syne | 700 | Title and panel headings |
| `text` | Instrument Sans | 400, 600 | Everything else |
| fallback | `system-ui, -apple-system, 'Segoe UI', Helvetica, Arial, sans-serif` | | When the fonts are missing |

Scale used in the hero (px): title 66, panel heading 26, subtitle 21, claim 17, labels 15,
caption 14. Line height for multi-line text: about 1.5 × size.

Both families are under the SIL Open Font License 1.1. They are embedded as subsets in the
SVG (see `.design/README.md`), never committed as font files.

### Shape and space

| Token | Value |
| --- | --- |
| `radius` | `18px` for frames and panels; small bars use half their height |
| `stroke` | `1px`, color `line`; inset by 0.5px in SVG so it stays sharp |
| `pad` | `64px` outer margin on the 1200 × 400 banner; `28px` inside panels |

## Rules

- **One accent per idea.** Amber marks the key claim, a figure or a marker. Never a whole
  paragraph, a background fill or a gradient.
- **Hierarchy by size and weight**, not by color. Body text stays in `ink`; `ink-muted` is
  only for secondary lines.
- **Sentence case everywhere.** No uppercase labels with wide letter-spacing.
- **No effects**: no glows, shadows, blur, gradients or gradient text. Depth comes from the
  1px `line` and a panel fill of `ink` at 2.5% at most.
- **Static.** The banner has no animation. If motion is ever added, it must stop under
  `prefers-reduced-motion: reduce`.
- **Truthful content.** Every claim and number in an asset must come from the code (the
  hero's weights are `DEFAULT_WEIGHTS` in `src/jobhunt/scoring.py`). No invented metrics, no
  screenshots with personal data, no real names in examples.
- **Accessible SVG.** `role="img"` with `<title>` and `<desc>`, and the README `<img>` keeps
  an `alt` that says the same as the banner. All of it is repeated as text in the README, so
  nothing is lost when the banner is scaled down on a phone.

## Scope

- **README assets** follow this system.
- **The page of `jobhunt report`** has its own tokens, at the top of
  `src/jobhunt/templates/report.css.j2`: it is read in light and in dark, and its colours are the
  ones of the README pictures. Cyan is what a posting earns; orange, what limits it. Chakra Petch
  (SIL Open Font License 1.1, next to the file) for headings and figures; the system font for the rest.
- **Out of scope on purpose:** the generated CV PDF, cover letters and LinkedIn notes. They
  go to recruiters, so they stay neutral, print-safe black on white.
- `docs/readme/hero.svg` is the previous banner and no longer follows this system; the README
  no longer uses it.
