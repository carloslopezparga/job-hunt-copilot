<a href="https://motionforge-gamma.vercel.app/workshop/job-hunt-copilot">
<picture>
  <source media="(prefers-color-scheme: dark) and (prefers-reduced-motion: reduce)" srcset="docs/readme/banner-dark.webp">
  <source media="(prefers-reduced-motion: reduce)" srcset="docs/readme/banner-light.webp">
  <source type="image/avif" media="(prefers-color-scheme: dark)" srcset="docs/readme/banner-dark.avif">
  <source type="image/avif" srcset="docs/readme/banner-light.avif">
  <source media="(prefers-color-scheme: dark)" srcset="docs/readme/banner-dark.webp">
  <img src="docs/readme/banner-light.webp" width="100%" alt="Job postings leave a cabinet with three drawers, ride a rail through a scanning ring, and only the good match reaches the drafts tray; the others drop into an orange bin.">
</picture>
</a>

# Job Hunt Copilot

**Reads public job boards, scores every posting against your profile and drafts the application. You decide, and you send it.**

[![tests](https://github.com/carloslopezparga/job-hunt-copilot/actions/workflows/tests.yml/badge.svg)](https://github.com/carloslopezparga/job-hunt-copilot/actions/workflows/tests.yml)
![Python 3.12+](https://img.shields.io/badge/python-3.12%2B-blue)
[![License: MIT](https://img.shields.io/badge/license-MIT-green)](LICENSE)

[En español](README.es.md) &nbsp;·&nbsp; [Open the machine in 3D](https://motionforge-gamma.vercel.app/workshop/job-hunt-copilot): turn it, stop it and look into [the three public boards](https://motionforge-gamma.vercel.app/workshop/job-hunt-copilot#1), [the score](https://motionforge-gamma.vercel.app/workshop/job-hunt-copilot#2), [the reason](https://motionforge-gamma.vercel.app/workshop/job-hunt-copilot#3), [the ones that do not fit](https://motionforge-gamma.vercel.app/workshop/job-hunt-copilot#4) and [the drafts](https://motionforge-gamma.vercel.app/workshop/job-hunt-copilot#5).

## What it does

1. **Finds.** Reads the public Greenhouse, Lever and Ashby job-board APIs of the employers in `companies.yaml`.
2. **Scores.** Rates each posting from 0 to 100 against your `profile.yaml`, with one line that says why. What it had to learn for that, the last of it from 12,539 real postings: [what a posting says and what it means](docs/CASE_STUDY.md).
3. **Drafts.** For the best matches, writes a tailored CV (PDF), a cover letter and a LinkedIn note, using only facts you wrote.
4. **Follows up.** Tracks everything in SQLite and reminds you after 7 days.

It works from the command line (`jobhunt`) or from a Telegram bot.

<a href="https://motionforge-gamma.vercel.app/demo/job-hunt/report.html">
<picture>
  <source media="(max-width: 600px) and (prefers-color-scheme: dark) and (prefers-reduced-motion: reduce)" srcset="docs/readme/report-tall-dark.webp">
  <source media="(max-width: 600px) and (prefers-reduced-motion: reduce)" srcset="docs/readme/report-tall-light.webp">
  <source media="(prefers-color-scheme: dark) and (prefers-reduced-motion: reduce)" srcset="docs/readme/report-wide-dark.webp">
  <source media="(prefers-reduced-motion: reduce)" srcset="docs/readme/report-wide-light.webp">
  <source type="image/avif" media="(max-width: 600px) and (prefers-color-scheme: dark)" srcset="docs/readme/report-tall-dark.avif">
  <source type="image/avif" media="(max-width: 600px)" srcset="docs/readme/report-tall-light.avif">
  <source type="image/avif" media="(prefers-color-scheme: dark)" srcset="docs/readme/report-wide-dark.avif">
  <source type="image/avif" srcset="docs/readme/report-wide-light.avif">
  <source media="(prefers-color-scheme: dark)" srcset="docs/readme/report-wide-dark.webp">
  <img src="docs/readme/report-wide-light.webp" width="100%" alt="The page of jobhunt report: eleven postings by score; one opens, its seven criteria add up to 93 and the place takes it to 82; its cover letter is copied and three things are ticked off before sending it.">
</picture>
</a>

That is `jobhunt report`, one page to go through the shortlist: **[open it](https://motionforge-gamma.vercel.app/demo/job-hunt/report.html)**. Everything in it was written by the [offline demo](#run-it), with fictional companies and a fictional candidate. The files are here too: [the five best postings](docs/demo), each with its [CV](docs/demo/0006-paylane-data-science-intern-remote/cv_en.pdf), [letter](docs/demo/0006-paylane-data-science-intern-remote/cover_letter_en.txt), [LinkedIn note](docs/demo/0006-paylane-data-science-intern-remote/linkedin_note_en.txt) and [checklist](docs/demo/0006-paylane-data-science-intern-remote/job.md).

To see the rules at work, **[score a posting yourself](https://motionforge-gamma.vercel.app/workshop/job-hunt-copilot#puntua)**: change the place, the dates or the languages it asks for, and see which one brings it down.

> [!IMPORTANT]
> **The copilot never applies for you.** It does not submit forms, send emails or messages to
> employers, or automate LinkedIn in any way (no scraping, no clicks, no bots). It only reads
> **public, documented job-board APIs**, writes files to your disk and (optionally) messages
> **your own** Telegram chat. **You** review every document, decide whether to apply, and send
> it yourself.
>
> **It never invents or embellishes anything about you.** Every sentence in your CV, letters
> and messages is assembled from facts you wrote in `profile.yaml`. If your profile is too
> thin for a 150-word letter, you get a warning, not filler. An optional LLM can rephrase
> text, but a fact guard throws away any output that adds numbers, names or links.

## Run it

Requires **Python 3.12+**. Clone the repository and, inside it:

```bash
python3.12 -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"
```

On Windows, the first two lines are `py -3.12 -m venv .venv` and `.venv\Scripts\Activate.ps1`. For the optional LLM polishing, install `".[dev,llm]"`.

To see what it does before writing anything about you:

```bash
jobhunt demo
```

It is a whole run, offline, with **fictional** postings and a fictional candidate, and it ends with a page in your browser. It has a folder of its own, `output/demo`, away from your tracker.

With your own profile:

```bash
# makes profile.yaml: fill it in
jobhunt init

# find, score and draft
jobhunt run --prepare

# go through them in one page
jobhunt report --open
```

`profile.yaml` is git-ignored, so it does not end up in a commit.

All commands: `demo`, `init`, `discover`, `check-boards`, `add`, `score`, `locations`, `prepare`, `run`,
`report`, `bot`, `status`, `followups`, `export` (`jobhunt --help`). Every step, with examples:
[docs/usage.md](docs/usage.md).

To run it every day, keep the [Telegram bot](docs/telegram-bot.md) running (it searches once a
day by itself) or schedule `jobhunt run` with the
[Windows Task Scheduler](docs/windows-task-scheduler.md).

### Lint and tests

```bash
pytest
ruff check .
ruff format --check .
```

The tests cover the connectors (against fixtures and a local HTTP server), location, scoring (also on real postings), tracker, generator, CLI and the Telegram bot (with a simulated client).

CI (GitHub Actions) runs lint, the test suite on Linux and on Windows, the offline demo and,
on Windows, the script of the daily run.

## Architecture

<picture>
  <source media="(max-width: 600px) and (prefers-color-scheme: dark)" srcset="docs/readme/flow-tall-dark.svg">
  <source media="(max-width: 600px)" srcset="docs/readme/flow-tall-light.svg">
  <source media="(prefers-color-scheme: dark)" srcset="docs/readme/flow-wide-dark.svg">
  <img src="docs/readme/flow-wide-light.svg" width="100%" alt="Flow: job boards (Greenhouse, Lever, Ashby) feed a tracker in SQLite; each posting gets a score from 0 to 100; the best ones become drafts of CV, letter and note; you review, decide and apply; status and follow-ups go back to the tracker.">
</picture>

New matches can also reach your own Telegram chat, and `jobhunt add` records the offers you find by hand.

- **Sources**: `sources/` (`greenhouse`, `lever`, `ashby`, `check`). Public job-board JSON APIs, standard-library HTTP.
- **Core**: `profile.py`, `models.py`, `pipeline.py`. YAML profile, normalized jobs, discover → score → prepare steps.
- **Scoring**: `scoring.py`, `dates.py`, `location.py`, `gazetteer.py`, `languages.py`. Weighted rules and hard caps driven by `profile.yaml`.
- **Tracker**: `tracker.py`. SQLite: `new → prepared → applied → follow_up → interview / rejected` (or `discarded`), history, CSV export. It notices the postings that are edited or taken down.
- **Generation**: `generator/`. Jinja2 templates (EN/ES), reportlab PDF, optional `anthropic` polishing behind a fact guard.
- **Interfaces**: `cli.py`, `bot.py`, `notify.py`, `shortlist.py`, `report.py`. Typer CLI, Telegram Bot API (your own chat), markdown shortlist, one HTML page.

File-by-file layout: [docs/project-layout.md](docs/project-layout.md).

## Configuration

Your settings live in `profile.yaml` and `companies.mine.yaml`, the
[companies you add or leave out](docs/usage.md#2-discover-offers-and-keep-the-company-list-healthy). Git ignores both, so an update never touches them.
Environment variables, by name only; never commit their values:

- `JOBHUNT_PROFILE`: profile file (same as `--profile`).
- `JOBHUNT_COMPANIES`: employer list (same as `--companies`).
- `JOBHUNT_DB`: SQLite tracker file (same as `--db`).
- `JOBHUNT_OUTPUT`: folder for prepared material (same as `--out`).
- `JOBHUNT_TODAY`: pins today's date, for demos and tests.
- `JOBHUNT_BOT_DAILY_AT`: time of the bot's daily search (same as `jobhunt bot --daily-at`).
- `JOBHUNT_LLM_MODEL`: model used by the optional LLM polishing.
- `ANTHROPIC_API_KEY`: secret. Only for `--llm anthropic`; read by the `anthropic` SDK.
- `TELEGRAM_BOT_TOKEN`: secret. Your own bot, for `jobhunt bot` and `--notify telegram`.
- `TELEGRAM_CHAT_ID`: your own chat, the only one the bot answers.

Default scoring weights (`DEFAULT_WEIGHTS` in `src/jobhunt/scoring.py`; tune them in
`profile.yaml → scoring.weights`): role 20, contract 20, location 20, skills 15, sector 10,
dates 10, remote 5. How each one is judged, the location levels and the hard caps:
[docs/usage.md → Score](docs/usage.md#3-score). Profile rules:
[docs/usage.md → Create your profile](docs/usage.md#1-create-your-profile). Telegram token and
chat id: [docs/telegram-bot.md → Set it up](docs/telegram-bot.md#set-it-up).

## Documentation

| Page | What is in it |
| --- | --- |
| [Usage](docs/usage.md) | Profile, discover and the company list, scoring (weights, location levels, hard caps), prepare and LLM polishing, `jobhunt run`, tracking |
| [Telegram bot](docs/telegram-bot.md) | Commands and buttons, daily search, setup, start at log-on, one-off notifications |
| [Windows Task Scheduler](docs/windows-task-scheduler.md) | Daily `jobhunt run` without the bot (*Programador de tareas*), step by step and in PowerShell |
| [Project layout](docs/project-layout.md) | What every file and module does |
| [Limitations and ethics](docs/limitations-and-ethics.md) | Known limits of the heuristics, and how to use the tool fairly |
| [Design](.design/DESIGN.md) | The colours, the type and the rules of the report, and why the CV stays plain |

## License

[MIT](LICENSE) © 2026 Carlos López Parga. The fonts inside the CV and the report, Arimo and Chakra Petch, are under the SIL Open Font License 1.1, which goes next to each one.

---

<sub>By <a href="https://github.com/carloslopezparga">Carlos López Parga</a> · <a href="https://www.linkedin.com/in/carloslopezparga">LinkedIn</a> · the picture is a <a href="https://github.com/carloslopezparga/carloslopezparga/tree/main/scripts/blender">Blender scene written in Python</a></sub>
