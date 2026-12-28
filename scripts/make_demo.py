"""Build docs/demo: what a run leaves behind, with the fictional postings and candidate.

    python scripts/make_demo.py

`tests/test_demo.py` fails if docs/demo is not what the current code writes.
"""

from __future__ import annotations

import os
import shutil
import sys
import tempfile
from pathlib import Path

import reportlab.rl_config
from typer.testing import CliRunner

from jobhunt.cli import app
from jobhunt.tracker import JobRecord, Tracker

ROOT = Path(__file__).resolve().parents[1]
README = """[← README](../../README.md)

# What a run leaves behind

Two commands wrote everything in this folder, with the fictional postings and candidate that the
tests use: `jobhunt run --prepare` and `jobhunt report`.

| Score | Posting | Written for it |
| --- | --- | --- |
{rows}

- [`shortlist.md`](shortlist.md): the postings that reach the score worth preparing, and why.
- [`report.html`](report.html): all of them, in a page to go through. GitHub only shows its code:
  [open it live](https://motionforge-gamma.vercel.app/demo/job-hunt/report.html).

A test checks that this folder is what the code writes today. To write it again:
`python scripts/make_demo.py`.
"""


def _row(record: JobRecord) -> str:
    folder = Path(record.prepared_dir or "")
    labels = {"cv": "CV", "cover": "letter", "linkedin": "note", "job": "sheet"}
    files = {f.stem.split("_")[0]: f"{folder.name}/{f.name}" for f in folder.iterdir()}
    links = " · ".join(f"[{label}]({files[key]})" for key, label in labels.items())
    return f"| {record.score} | {record.job.title}<br>{record.job.company} | {links} |"


def build(target: Path) -> None:
    reportlab.rl_config.invariant = 1  # the same PDF every time: no creation date
    here = Path.cwd()
    with tempfile.TemporaryDirectory() as tmp:
        demo = Path(tmp) / "demo"
        env = {
            "JOBHUNT_PROFILE": str(ROOT / "profile.example.yaml"),
            "JOBHUNT_COMPANIES": str(ROOT / "tests/fixtures/companies.sample.yaml"),
            "JOBHUNT_TODAY": "2026-10-07",
            "JOBHUNT_DB": "demo.db",
            "JOBHUNT_OUTPUT": "demo",  # relative: the page tells where the drafts are
        }
        args = ["run", "--fixtures", str(ROOT / "tests/fixtures"), "--prepare"]
        args += ["--export", "demo/shortlist.md", "--report", "demo/report.html"]
        os.chdir(tmp)
        try:
            result = CliRunner().invoke(app, args, env=env)
            if result.exit_code:
                raise RuntimeError(result.output)
            with Tracker("demo.db") as tracker:
                rows = [_row(record) for record in tracker.jobs(status="prepared")]
        finally:
            os.chdir(here)
        (demo / "README.md").write_text(README.format(rows="\n".join(rows)), "utf-8")
        shutil.rmtree(target, ignore_errors=True)
        shutil.copytree(demo, target)


if __name__ == "__main__":
    folder = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "docs/demo"
    build(folder.resolve())
    print(f"{sum(f.is_file() for f in folder.rglob('*'))} files in {folder}")
