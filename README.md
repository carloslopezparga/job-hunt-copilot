<p align="center">
<img src="docs/hero.svg" width="100%" alt="job-hunt-copilot: Python CLI and Telegram bot. Reads public Greenhouse, Lever and Ashby job boards, scores every posting 0 to 100 against your profile and drafts a tailored CV, cover letter and LinkedIn note for the best matches. It never applies for you.">
</p>

[![tests](https://github.com/carloslopezparga/job-hunt-copilot/actions/workflows/tests.yml/badge.svg)](https://github.com/carloslopezparga/job-hunt-copilot/actions/workflows/tests.yml)
![Python 3.12+](https://img.shields.io/badge/python-3.12%2B-blue)
[![License: MIT](https://img.shields.io/badge/license-MIT-green)](LICENSE)

## What it is

A Python CLI (`jobhunt`) and Telegram bot that reads the public Greenhouse, Lever and Ashby job-board APIs of the employers in `companies.yaml`.\
It scores every posting 0–100 against your `profile.yaml` with a one-line reason, tracks your pipeline in SQLite and reminds you to follow up after 7 days.\
For the best matches it drafts a tailored CV (PDF), cover letter and LinkedIn note from your own facts only; **it never applies for you**.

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
