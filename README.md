<picture>
  <source media="(prefers-color-scheme: dark) and (prefers-reduced-motion: reduce)" srcset="docs/readme/banner-dark.webp">
  <source media="(prefers-reduced-motion: reduce)" srcset="docs/readme/banner-light.webp">
  <source type="image/avif" media="(prefers-color-scheme: dark)" srcset="docs/readme/banner-dark.avif">
  <source type="image/avif" srcset="docs/readme/banner-light.avif">
  <source media="(prefers-color-scheme: dark)" srcset="docs/readme/banner-dark.webp">
  <img src="docs/readme/banner-light.webp" width="100%" alt="Job postings leave a cabinet with three drawers, ride a rail through a scanning ring, and only the good match reaches the drafts tray; the others drop into an orange bin.">
</picture>

# Job Hunt Copilot

**Reads public job boards, scores every posting against your profile and drafts the application. You decide, and you send it.**

[![tests](https://github.com/carloslopezparga/job-hunt-copilot/actions/workflows/tests.yml/badge.svg)](https://github.com/carloslopezparga/job-hunt-copilot/actions/workflows/tests.yml)
![Python 3.12+](https://img.shields.io/badge/python-3.12%2B-blue)
[![License: MIT](https://img.shields.io/badge/license-MIT-green)](LICENSE)

## What it does

1. **Finds.** Reads the public Greenhouse, Lever and Ashby job-board APIs of the employers in `companies.yaml`.
2. **Scores.** Rates each posting from 0 to 100 against your `profile.yaml`, with one line that says why.
3. **Drafts.** For the best matches, writes a tailored CV (PDF), a cover letter and a LinkedIn note, using only facts you wrote.
4. **Follows up.** Tracks everything in SQLite and reminds you after 7 days.

It works from the command line (`jobhunt`) or from a Telegram bot.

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

Requires **Python 3.12+**.

```bash
git clone https://github.com/carloslopezparga/job-hunt-copilot.git
cd job-hunt-copilot
python3.12 -m venv .venv && source .venv/bin/activate     # Windows: py -3.12 -m venv .venv; .venv\Scripts\Activate.ps1
pip install -e ".[dev]"          # add ,llm for optional LLM polishing: ".[dev,llm]"
```

Offline demo with the bundled **fictional** fixtures and example profile (no network, no
personal data):

```bash
export JOBHUNT_PROFILE=profile.example.yaml
export JOBHUNT_COMPANIES=tests/fixtures/companies.sample.yaml
export JOBHUNT_TODAY=2026-10-07          # pin "today" so the fixtures' dates make sense

jobhunt run --fixtures tests/fixtures --prepare --export shortlist.md
```

With your own profile:

```bash
jobhunt init             # copies profile.template.yaml -> profile.yaml (git-ignored); fill in every TODO
jobhunt run --prepare    # discover + score + new matches, with CV, letter and note for each
jobhunt bot              # Telegram control panel: docs/telegram-bot.md
```

All commands: `init`, `discover`, `check-boards`, `add`, `score`, `locations`, `prepare`, `run`,
`bot`, `status`, `followups`, `export` (`jobhunt --help`). Every step, with examples:
[docs/usage.md](docs/usage.md).

To run it every day, keep the [Telegram bot](docs/telegram-bot.md) running (it searches once a
day by itself) or schedule `jobhunt run` with the
[Windows Task Scheduler](docs/windows-task-scheduler.md).

### Lint and tests

```bash
pytest                 # connectors (fixtures + local HTTP server), location, scoring, tracker, generator, run/Telegram bot (simulated Telegram client), scoring on real postings, CLI
ruff check src tests && ruff format --check src tests
```

CI (GitHub Actions) runs lint, the test suite on Python 3.12 and 3.13, and the offline
end-to-end demo.

## Architecture

```mermaid
flowchart LR
    C[companies.yaml] --> D
    subgraph sources
      D[discover] --> GH[Greenhouse API]
      D --> LV[Lever API]
      D --> AS[Ashby API]
    end
    M[jobhunt add<br/>manual offers] --> T
    D -->|normalized + deduplicated jobs| T[(SQLite tracker)]
    P[profile.yaml] --> S[score]
    T --> S -->|0-100 + one-line why| T
    T --> R[run: new since last run<br/>+ location filters]
    R --> G[prepare]
    P --> G
    G --> O["output/ID-company-role/<br/>cv.pdf · cover_letter.txt · linkedin_note.txt · job.md"]
    R --> TG[Telegram: your own chat]
    O -.->|you review & apply yourself| U((You))
    TG -.-> U
    U -->|jobhunt status id applied| T
    T --> F[followups after 7 days]
```

| Layer | Code (`src/jobhunt/`) | Built with |
| --- | --- | --- |
| Sources | `sources/` (`greenhouse`, `lever`, `ashby`, `check`) | Public job-board JSON APIs, standard-library HTTP |
| Core | `profile.py`, `models.py`, `pipeline.py` | YAML profile, normalized jobs, discover → score → prepare steps |
| Scoring | `scoring.py`, `location.py`, `languages.py` | Weighted rules and hard caps driven by `profile.yaml` |
| Tracker | `tracker.py` | SQLite: `new → prepared → applied → follow_up → interview / rejected` (or `discarded`), history, CSV export |
| Generation | `generator/` | Jinja2 templates (EN/ES), reportlab PDF, optional `anthropic` polishing behind a fact guard |
| Interfaces | `cli.py`, `bot.py`, `notify.py`, `shortlist.py` | Typer CLI, Telegram Bot API (your own chat), markdown shortlist |

File-by-file layout: [docs/project-layout.md](docs/project-layout.md).

## Configuration

Your settings live in `profile.yaml` (git-ignored) and `companies.yaml`. Environment variables,
by name only; never commit their values:

| Variable | Used for |
| --- | --- |
| `JOBHUNT_PROFILE` | Profile file (same as `--profile`) |
| `JOBHUNT_COMPANIES` | Employer list (same as `--companies`) |
| `JOBHUNT_DB` | SQLite tracker file (same as `--db`) |
| `JOBHUNT_OUTPUT` | Folder for prepared material (same as `--out`) |
| `JOBHUNT_TODAY` | Pins today's date, for demos and tests |
| `JOBHUNT_BOT_DAILY_AT` | Time of the bot's daily search (same as `jobhunt bot --daily-at`) |
| `JOBHUNT_LLM_MODEL` | Model used by the optional LLM polishing |
| `ANTHROPIC_API_KEY` | Secret. Only for `--llm anthropic`; read by the `anthropic` SDK |
| `TELEGRAM_BOT_TOKEN` | Secret. Your own bot, for `jobhunt bot` and `--notify telegram` |
| `TELEGRAM_CHAT_ID` | Your own chat, the only one the bot answers |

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
| [Design assets](.design/README.md) | Design tokens and how to rebuild the banner |

## License

[MIT](LICENSE) © 2026 Carlos López Parga.

---

<sub>By <a href="https://github.com/carloslopezparga">Carlos López Parga</a> · <a href="https://www.linkedin.com/in/carloslopezparga">LinkedIn</a> · the picture is a <a href="https://github.com/carloslopezparga/carloslopezparga/tree/main/scripts/blender">Blender scene written in Python</a></sub>
