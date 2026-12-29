# Design

What people look at in this project is one page: the report of `jobhunt report` ([a finished one](../docs/demo/report.html)).
Its colours are also the ones of the pictures in the README, so that a colour means the same in both.

The values live at the top of [`src/jobhunt/templates/report.css.j2`](../src/jobhunt/templates/report.css.j2).
If this page and that file disagree, the file is right: correct it here.

## Colour

Two colours, and each has one meaning. **Cyan is what a posting earns; orange, what limits it.** Everything else is ink and paper.

| Token | Light | Dark | Use |
| --- | --- | --- | --- |
| `--paper` | `#ffffff` | `#0d1520` | The page |
| `--raise` | `#f1f4f8` | `#152234` | What is chosen or under the pointer, and the letters |
| `--ink` | `#101b2b` | `#eef3f8` | Text, and the main button |
| `--soft` | `#4a5a70` | `#a9b7c8` | Secondary text, and the edges of fields |
| `--line` | `#d3dbe5` | `#2a3c54` | Lines between things: decoration only |
| `--track` | `#dfe6ee` | `#24354c` | The empty part of a bar |
| `--out` | `#1598a8` | `#2fb9ca` | Dots, bars and the focus ring: never text |
| `--out-ink` | `#0a6573` | `#6cdbe8` | The same cyan, as text |
| `--in-ink` | `#a83608` | `#ff9f70` | The reason a score is limited |

Contrast (WCAG 2), on the page and on `--raise`, whichever is lower:

| | Light | Dark | Needed |
| --- | --- | --- | --- |
| `--ink` | 15.7 : 1 | 14.4 : 1 | 4.5 |
| `--soft` | 6.4 : 1 | 7.9 : 1 | 4.5 |
| `--out-ink` | 6.1 : 1 | 9.9 : 1 | 4.5 |
| `--in-ink` | 6.0 : 1 | 8.0 : 1 | 4.5 |
| `--out` | 3.1 : 1 | 6.8 : 1 | 3 (graphics) |

## Type

- **Chakra Petch 700** for headings and figures. It travels inside the page (SIL Open Font License 1.1, next to the styles),
  because the report has to open with no connection.
- **The system's own font** for everything else: nothing to download, and postings are long.
- Figures use tabular numerals, so that a column of scores lines up.

## Rules

- **Colour never works alone.** A posting that is ready has a filled dot and says so; one that is limited says why.
- **One page, one file.** No requests to anywhere: it holds personal data.
- **It works without JavaScript.** Without it there are no filters and no copy buttons; the postings and the reasons are there.
- Targets of 44 px (34 for the copy buttons inside a line), a visible focus ring, no movement with
  `prefers-reduced-motion`, and nothing scrolls sideways at 375 px.
- **Only true content.** The demo is made with fictional companies and a fictional candidate, and [its page](../docs/demo/README.md) says so.

## The CV, the letters and the notes

They stay plain on purpose: a recruiter prints them, or a machine reads them. The letters and the LinkedIn notes are text files.
The CV is one column, black on white, with one dark blue (`#1f3a5f`) for the name and the headings, and a grey that reads well
(`#4a5a70`, 7 : 1) for dates and contact details. Its font is Arimo (SIL Open Font License 1.1), which has the measures of
Helvetica and the letters of all of Europe, and it travels inside the PDF: the CV looks the same everywhere.
