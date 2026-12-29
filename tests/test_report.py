from __future__ import annotations

import base64
import datetime as dt
import hashlib
import re
from dataclasses import replace
from html.parser import HTMLParser
from pathlib import Path

import pytest
from typer.testing import CliRunner

from jobhunt import report
from jobhunt.cli import app
from jobhunt.models import Job
from jobhunt.pipeline import discover_tracked, prepare_record, score_tracked
from jobhunt.report import collect, render, write_report
from jobhunt.scoring import score_job
from jobhunt.sources import FixtureFetcher, load_companies
from jobhunt.tracker import Tracker

TODAY = dt.date(2026, 10, 7)


class Page(HTMLParser):
    """Every tag with its attributes, and the text of the page."""

    def __init__(self, html: str) -> None:
        super().__init__()
        self.tags: list[tuple[str, dict[str, str | None]]] = []
        self.words: list[str] = []
        self.feed(html)

    def handle_starttag(self, tag, attrs):
        self.tags.append((tag, dict(attrs)))

    def handle_data(self, data):
        self.words.append(data)

    @property
    def text(self) -> str:
        return re.sub(r"\s+", " ", "".join(self.words))


@pytest.fixture
def tracker(tmp_path, root, fixtures_dir):
    with Tracker(tmp_path / "t.db", clock=lambda: TODAY) as t:
        companies = load_companies(root / "tests/fixtures/companies.sample.yaml")
        discover_tracked(t, companies, FixtureFetcher(fixtures_dir))
        yield t


def _hostile(**changes) -> Job:
    fields = {
        "source": "lever",
        "external_id": "x",
        "company": '<img src=x onerror="alert(1)">',
        "company_slug": "x",
        "title": "Data Intern</script><script>alert(2)</script>",
        "url": "javascript:alert(3)",
        "location": "Madrid, Spain",
        "description": "</div><iframe src='https://evil.example'></iframe> Python",
    }
    return Job(**{**fields, **changes})


def test_every_score_adds_up(tracker, profile, tmp_path):
    offers = collect(tracker, profile, TODAY, tmp_path / "r.html")
    assert len(offers) == len(tracker.jobs())
    assert [o.score for o in offers] == sorted((o.score for o in offers), reverse=True)
    for offer in offers:
        assert sum(c.points for c in offer.criteria) == pytest.approx(offer.result.raw)
        assert sum(c.possible for c in offer.criteria) == pytest.approx(100)
        reached = round(offer.result.raw * offer.result.multiplier)
        assert offer.score == (offer.limit[0] if offer.limit else reached)
        assert offer.score == score_job(offer.job, profile, TODAY).score
    assert any(o.limit for o in offers) and any(o.result.multiplier < 1 for o in offers)


def test_the_page_loads_nothing(tracker, profile, tmp_path):
    page, count = write_report(tracker, profile, TODAY, tmp_path / "r.html")
    html = page.read_text(encoding="utf-8")
    tags = Page(html).tags
    assert count == len(tracker.jobs())
    assert not {t for t, _ in tags} & {"img", "iframe", "object", "embed", "base"}
    # The picture of the tab is written in the page: without one, a browser asks the site for its own.
    (icon,) = [a for t, a in tags if t == "link"]
    assert icon["rel"] == "icon" and icon["href"].startswith("data:image/svg+xml,")
    assert all("src" not in a and "style" not in a for _, a in tags)
    assert not [a for _, a in tags if any(name.startswith("on") for name in a)]
    policy = next(a["content"] for t, a in tags if a.get("http-equiv"))
    assert policy.startswith("default-src 'none'") and "unsafe" not in policy
    for tag in ("style", "script"):
        code = re.search(rf"<{tag}>(.*?)</{tag}>", html, flags=re.S)[1]
        digest = base64.b64encode(hashlib.sha256(code.encode()).digest()).decode()
        assert f"{tag}-src 'sha256-{digest}'" in policy


def test_the_script_runs_with_a_windows_checkout(tracker, profile, tmp_path, monkeypatch):
    plain = report._asset

    def windows(name: str) -> bytes:
        raw = plain(name)
        return raw.replace(b"\n", b"\r\n") if name.endswith(".js") else raw

    monkeypatch.setattr(report, "_asset", windows)
    page, _ = write_report(tracker, profile, TODAY, tmp_path / "r.html")
    html = page.read_bytes().decode()
    assert "\r" not in html
    code = html.split("<script>")[1].split("</script>")[0]
    digest = base64.b64encode(hashlib.sha256(code.encode()).digest()).decode()
    assert f"script-src 'sha256-{digest}'" in html


def test_postings_cannot_inject_anything(profile, tmp_path):
    with Tracker(tmp_path / "t.db", clock=lambda: TODAY) as t:
        t.upsert_jobs([_hostile()])
        html = render(collect(t, profile, TODAY, tmp_path / "r.html"), TODAY, 65)
    page = Page(html)
    assert "alert(2)" in page.text and "evil.example" in page.text  # shown, as text
    assert sum(t == "script" for t, _ in page.tags) == 1
    assert not {t for t, _ in page.tags} & {"img", "iframe"}
    assert not [a for t, a in page.tags if t == "a" and "javascript" in (a.get("href") or "")]
    assert "Open the posting" not in page.text


def test_drafts_are_in_the_page(tracker, profile, tmp_path):
    best = collect(tracker, profile, TODAY, tmp_path / "r.html")[0].record
    made = prepare_record(tracker, profile, best, tmp_path / "out", TODAY)
    page, _ = write_report(tracker, profile, TODAY, tmp_path / "pages" / "r.html")
    parsed = Page(page.read_text(encoding="utf-8"))
    letter = made.files["cover_letter"].read_text(encoding="utf-8")
    assert re.sub(r"\s+", " ", letter).strip() in parsed.text
    assert f"{made.letter_words} words" in parsed.text
    assert f"{made.note_chars} of 300 characters" in parsed.text
    cv = next(a["href"] for _, a in parsed.tags if (a.get("href") or "").endswith(".pdf"))
    assert (page.parent / cv).resolve() == made.files["cv"].resolve()
    assert f"jobhunt status {best.id} applied" in parsed.text


def test_what_is_left_out(tracker, profile, tmp_path):
    first, second = tracker.jobs()[:2]
    tracker.set_status(first.id, "discarded")
    page = tmp_path / "r.html"
    shown = {o.record.id for o in collect(tracker, profile, TODAY, page)}
    assert first.id not in shown and second.id in shown
    assert first.id in {
        o.record.id for o in collect(tracker, profile, TODAY, page, everything=True)
    }
    good = collect(tracker, profile, TODAY, page, min_score=65)
    assert good and all(o.score >= 65 for o in good)
    assert len(collect(tracker, profile, TODAY, page, limit=2)) == 2


def test_with_thousands_it_works_out_the_ones_that_can_be_in_it(tracker, profile, tmp_path,
                                                                monkeypatch):  # fmt: skip
    page, best = tmp_path / "r.html", tracker.jobs()[0].job
    tracker.upsert_jobs([replace(best, external_id=f"copy-{n}", title=f"Clerk {n}",
                                 employment_type="full_time") for n in range(400)])  # fmt: skip
    slow = [o.record.id for o in collect(tracker, profile, TODAY, page, limit=5)]
    score_tracked(tracker, profile, TODAY)
    worst = tracker.jobs()[-1]
    seen = []
    monkeypatch.setattr(report, "score_job", lambda *a: seen.append(a[0]) or score_job(*a))
    assert [o.record.id for o in collect(tracker, profile, TODAY, page, limit=5)] == slow
    assert len(seen) == 300
    tracker.set_status(worst.id, "applied")  # the last one of all, but you are in it
    shown = [o.record.id for o in collect(tracker, profile, TODAY, page, limit=5)]
    assert shown == [*slow, worst.id]


def test_many_postings_are_columns_and_not_a_tower_of_dots(tracker, profile, tmp_path):
    few = Page(write_report(tracker, profile, TODAY, tmp_path / "r.html")[0].read_text("utf-8"))
    assert [a["class"] for tag, a in few.tags if tag == "i"].count("good") > 1  # and the key's
    assert not any(a.get("class") == "column" for _, a in few.tags)
    best = tracker.jobs()[0].job
    tracker.upsert_jobs([replace(best, external_id=f"copy-{n}", title=f"Clerk {n}",
                                 employment_type="full_time") for n in range(180)])  # fmt: skip
    many = Page(write_report(tracker, profile, TODAY, tmp_path / "r.html")[0].read_text("utf-8"))
    columns = [int(a["height"]) for _, a in many.tags if a.get("class") == "column"]
    assert max(columns) <= 90 and min(columns) >= 7
    assert len([tag for tag, _ in many.tags if tag == "i"]) == 3  # the three of the key
    labels = [a["aria-label"] for tag, a in many.tags if a.get("class") == "bin"]
    counts = [int(re.search(r"(\d+) posting", label).group(1)) for label in labels]
    assert sum(counts) == 191 and sum(map(bool, counts)) == len(columns)


def test_a_posting_that_was_taken_down(tracker, profile, tmp_path):
    """If you did nothing with it, it goes. If you have its drafts, it stays and says so."""
    first, second = tracker.jobs()[:2]
    tracker.set_status(second.id, "prepared")
    with tracker.conn:
        tracker.conn.execute(
            "UPDATE jobs SET gone_at='2026-10-06' WHERE id IN (?, ?)", (first.id, second.id)
        )
    page, _ = write_report(tracker, profile, TODAY, tmp_path / "r.html")
    text = page.read_text(encoding="utf-8")
    assert f'id="offer-{first.id}"' not in text and f'id="offer-{second.id}"' in text
    assert text.count("No longer listed on its board since 6 Oct 2026.") == 1


def test_an_empty_tracker(profile, tmp_path):
    with Tracker(tmp_path / "t.db", clock=lambda: TODAY) as t:
        page, count = write_report(t, profile, TODAY, tmp_path / "r.html")
    assert count == 0
    assert "Nothing to show yet" in page.read_text(encoding="utf-8")


def test_command(root, tmp_path, monkeypatch):
    monkeypatch.chdir(root)
    opened = []
    monkeypatch.setattr("webbrowser.open", opened.append)
    env = {
        "JOBHUNT_PROFILE": "profile.example.yaml",
        "JOBHUNT_COMPANIES": "tests/fixtures/companies.sample.yaml",
        "JOBHUNT_DB": str(tmp_path / "t.db"),
        "JOBHUNT_OUTPUT": str(tmp_path / "out"),
        "JOBHUNT_TODAY": TODAY.isoformat(),
    }
    runner = CliRunner()
    run = ["run", "--fixtures", "tests/fixtures", "--report", str(tmp_path / "from-run.html")]
    assert runner.invoke(app, run, env=env).exit_code == 0
    demo = (tmp_path / "from-run.html").read_text(encoding="utf-8")
    assert "are made up" in demo and "Open the posting" not in demo  # they have no page to open
    result = runner.invoke(app, ["report", "--open"], env=env)
    assert result.exit_code == 0, result.output
    page = Path(tmp_path / "out" / "report.html")
    assert page.exists() and opened == [page.resolve().as_uri()]
    real = page.read_text(encoding="utf-8")
    assert "are made up" not in real and "Open the posting" in real
