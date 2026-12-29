[← README](../README.md)

# Project layout

- [`companies.yaml`](../companies.yaml): employers read on every run (ATS + slug + sector). Yours, in `companies.mine.yaml` (git-ignored)
- [`companies.candidates.yaml`](../companies.candidates.yaml): employers to verify with check-boards before adding
- [`profile.template.yaml`](../profile.template.yaml): commented template → copy to profile.yaml (git-ignored)
- [`profile.example.yaml`](../profile.example.yaml): fictional filled-in example (used by tests and the demo)
- [`scripts/run_daily.ps1`](../scripts/run_daily.ps1): Windows Task Scheduler entry point (one-shot run)
- [`scripts/start_bot.ps1`](../scripts/start_bot.ps1): starts the Telegram bot and keeps it running (Windows)
- [`src/jobhunt/`](../src/jobhunt/): the package
  - [`profile.py`](../src/jobhunt/profile.py): load/validate profile, TODO detection, EN/ES text, fingerprint
  - [`models.py`](../src/jobhunt/models.py): Company and normalized Job
  - [`sources/`](../src/jobhunt/sources/): base.py (interface, fetchers), greenhouse/lever/ashby, check.py
  - [`location.py`](../src/jobhunt/location.py): place parsing, visa checks, location tiers and levels
  - [`gazetteer.py`](../src/jobhunt/gazetteer.py): the places it knows: countries, states, cities and regions
  - [`languages.py`](../src/jobhunt/languages.py): language requirements in postings vs. your profile
  - [`dates.py`](../src/jobhunt/dates.py): when the job happens, among all the dates of a posting
  - [`scoring.py`](../src/jobhunt/scoring.py): 0-100 score, explanation, hard caps, dedup
  - [`pipeline.py`](../src/jobhunt/pipeline.py): discover/score/prepare steps, re-scoring, location filters
  - [`bot.py`](../src/jobhunt/bot.py): Telegram bot: commands, buttons, daily search
  - [`tracker.py`](../src/jobhunt/tracker.py): SQLite states, history, follow-ups, run markers, CSV
  - [`generator/`](../src/jobhunt/generator/): tailoring, letters (Jinja2), cv_pdf (reportlab, with its font in `fonts/`), llm (optional)
  - [`shortlist.py`](../src/jobhunt/shortlist.py), [`notify.py`](../src/jobhunt/notify.py): markdown shortlist, Telegram
  - [`report.py`](../src/jobhunt/report.py), [`templates/`](../src/jobhunt/templates/): the HTML page of `jobhunt report`: template, styles, script and font
  - [`cli.py`](../src/jobhunt/cli.py): Typer commands
- [`scripts/make_demo.py`](../scripts/make_demo.py): writes docs/demo again
- [`scripts/cv_fonts.py`](../scripts/cv_fonts.py): makes the font of the CV again
- [`scripts/web_data.py`](../scripts/web_data.py): the scoring rules as JSON, for the page that scores a posting live
- [`tests/`](../tests/): pytest suite + JSON fixtures in tests/fixtures/
- [`docs/demo/`](../docs/demo/): what a run leaves behind, with fictional postings and candidate
- [`docs/`](.): usage guide, Telegram bot, Windows Task Scheduler, layout, limitations
- [`LICENSE`](../LICENSE): MIT license
- [`.design/`](../.design/DESIGN.md): the colours, the type and the rules of the report
