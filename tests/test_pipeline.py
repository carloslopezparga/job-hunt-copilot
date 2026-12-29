from __future__ import annotations

import copy
import datetime as dt
import json

import yaml

from jobhunt.models import Company, Job
from jobhunt.pipeline import (
    FINGERPRINT_KEY,
    LocationFilter,
    apply_filter,
    discover_tracked,
    news,
    score_tracked,
)
from jobhunt.profile import parse_profile
from jobhunt.sources import FixtureFetcher, SourceError, discover, load_companies
from jobhunt.tracker import Tracker

TODAY = dt.date(2026, 10, 7)


def load_fixture_jobs(fixtures_dir):
    companies = load_companies(fixtures_dir / "companies.sample.yaml")
    return discover(companies, FixtureFetcher(fixtures_dir)).jobs


def edited_profile(root, mutate):
    data = yaml.safe_load((root / "profile.example.yaml").read_text(encoding="utf-8"))
    data = copy.deepcopy(data)
    mutate(data)
    return parse_profile(data)


def test_scores_only_new_jobs_until_profile_changes(tmp_path, root, profile, fixtures_dir):
    with Tracker(tmp_path / "t.db") as tracker:
        tracker.upsert_jobs(load_fixture_jobs(fixtures_dir)[:4])
        first = score_tracked(tracker, profile, TODAY)
        assert (first.scored, first.reason) == (4, "new jobs")
        assert tracker.get_meta(FINGERPRINT_KEY).startswith("v")

        assert score_tracked(tracker, profile, TODAY).scored == 0  # nothing new, same profile

        madrid_lover = edited_profile(
            root, lambda d: d["preferences"]["locations"].update(preferred=["London"])
        )
        changed = score_tracked(tracker, madrid_lover, TODAY)
        assert (changed.scored, changed.reason) == (4, "profile changed")
        assert score_tracked(tracker, madrid_lover, TODAY).scored == 0

        forced = score_tracked(tracker, madrid_lover, TODAY, force=True)
        assert (forced.scored, forced.reason) == (4, "forced")


def test_profile_change_updates_stored_scores(tmp_path, root, profile, fixtures_dir):
    with Tracker(tmp_path / "t.db") as tracker:
        tracker.upsert_jobs(load_fixture_jobs(fixtures_dir))
        score_tracked(tracker, profile, TODAY)
        london = next(r for r in tracker.jobs() if r.job.title.startswith("Quantitative Res"))
        assert london.score <= 30
        uk_ok = edited_profile(
            root, lambda d: d["personal"].update(work_authorization=["EU", "UK"])
        )
        score_tracked(tracker, uk_ok, TODAY)
        assert tracker.get(london.id).score > 30


def test_fingerprint_ignores_comments_and_key_order(root):
    a = edited_profile(root, lambda d: None)
    b = edited_profile(root, lambda d: d.update(dict(reversed(list(d.items())))))
    assert a.fingerprint() == b.fingerprint()
    c = edited_profile(root, lambda d: d["skills"]["technical"].append("Rust"))
    assert c.fingerprint() != a.fingerprint()


def job(location, workplace="unknown"):
    return Job("lever", location, "Co", "co", "Data Intern", "u", location=location,
               workplace_type=workplace)  # fmt: skip


def test_location_filter(profile):
    jobs = [job("Madrid, Spain"), job("Remote - EU"), job("London, UK"), job("Zurich")]
    names = lambda flt: [j.location for j in jobs if flt.accepts(j, profile)]  # noqa: E731
    assert names(LocationFilter()) == ["Madrid, Spain", "Remote - EU", "London, UK", "Zurich"]
    assert names(LocationFilter(no_visa=True)) == ["Madrid, Spain", "Remote - EU", "Zurich"]
    assert names(LocationFilter(remote_only=True)) == ["Remote - EU"]
    assert names(LocationFilter(text="Spain")) == ["Madrid, Spain"]
    assert names(LocationFilter(text="Remote - EU")) == ["Remote - EU"]
    assert names(LocationFilter(tiers=["preferred", "acceptable"])) == [
        "Madrid, Spain",
        "Remote - EU",
    ]


def test_location_filter_from_profile(profile):
    flt = LocationFilter.from_profile(profile)
    assert flt.no_visa and not flt.remote_only
    assert flt.tiers == ["preferred", "acceptable", "other"]


def test_apply_filter_on_records(tmp_path, profile):
    with Tracker(tmp_path / "t.db") as tracker:
        tracker.upsert_jobs([job("Madrid"), job("New York, NY")])
        kept = apply_filter(tracker.jobs(), profile, LocationFilter(no_visa=True))
        assert [r.job.location for r in kept] == ["Madrid"]


def _legacy_database(path, jobs):
    """A tracker file as written by v1: no first_seen_at column, no scoring fingerprint,
    scores computed by older rules."""
    import sqlite3

    from jobhunt.tracker import _SCHEMA

    jobs_table = _SCHEMA.split("CREATE TABLE IF NOT EXISTS meta")[0]  # v1 had no meta table
    jobs_table = "\n".join(x for x in jobs_table.splitlines() if "first_seen_at" not in x)
    with sqlite3.connect(path) as conn:
        conn.executescript(jobs_table)
        for i, job in enumerate(jobs, start=1):
            conn.execute(
                "INSERT INTO jobs (id, uid, dedup_key, source, external_id, company, company_slug,"
                " sector, title, url, location, locations, workplace_type, employment_type,"
                " department, description, first_seen, last_seen, score, score_explanation,"
                " status, status_changed_at) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                (i, job.uid, f"k{i}", job.source, job.external_id, job.company, job.company_slug,
                 job.sector, job.title, job.url, job.location, json.dumps(job.locations),
                 job.workplace_type, job.employment_type, job.department, job.description,
                 "2026-09-01", "2026-09-01", 99, "old rules", "new", "2026-09-01"),
            )  # fmt: skip


def test_migrated_database_is_rescored_automatically(tmp_path, profile, fixtures_dir):
    db = tmp_path / "old.db"
    _legacy_database(db, load_fixture_jobs(fixtures_dir)[:4])
    with Tracker(db) as tracker:  # opening migrates the schema
        assert tracker.get_meta(FINGERPRINT_KEY) is None
        assert {r.score for r in tracker.jobs()} == {99}

        run = score_tracked(tracker, profile, TODAY)  # no --rescore / force
        assert (run.scored, run.reason) == (4, "migrated database") and run.rescored_all
        assert 99 not in {r.score for r in tracker.jobs()}
        assert score_tracked(tracker, profile, TODAY).reason == "new jobs"  # and only once


def test_empty_database_without_fingerprint_is_not_a_migration(tmp_path, profile, fixtures_dir):
    with Tracker(tmp_path / "t.db") as tracker:
        tracker.upsert_jobs(load_fixture_jobs(fixtures_dir)[:2])
        assert score_tracked(tracker, profile, TODAY).reason == "new jobs"


class Boards:
    """A board that says what it is told, day after day."""

    def __init__(self) -> None:
        self.postings: list[dict] = []

    def get_json(self, url, *, key):
        return self.postings

    def put(self, n, title="Data Science Intern", description="Python, SQL and statistics.", **kw):
        self.postings = [p for p in self.postings if p["id"] != str(n)]
        self.postings.append(
            {
                "id": str(n),
                "text": f"{title} {n}",
                "descriptionPlain": description,
                "categories": {"location": "Madrid, Spain", "commitment": "Internship"},
                "hostedUrl": f"https://example.test/{n}",
                "workplaceType": "onsite",
                **kw,
            }
        )


def test_what_the_daily_run_tells(tmp_path, profile, root):
    """Day by day: a new offer, one that was edited, one that goes up with the profile, one that
    is taken down and a board that comes back empty."""
    today = dt.date(2026, 10, 7)
    board, companies = Boards(), [Company("Co", "lever", "co", "fintech")]
    clock = iter(dt.datetime(2026, 10, 7, tzinfo=dt.UTC) + dt.timedelta(hours=h) for h in range(99))
    with Tracker(tmp_path / "t.db", clock=lambda: today, now=lambda: next(clock)) as tracker:
        cutoff = None

        def day(who=profile):
            nonlocal cutoff, today
            summary = discover_tracked(tracker, companies, board)
            since, cutoff = cutoff, tracker.timestamp()
            told, seen_before = news(tracker, who, since, score_tracked(tracker, who, today))
            today += dt.timedelta(days=1)
            return [r.job.external_id for r in told], seen_before, summary.gone

        board.put(1)
        board.put(2, description="Fluent German required.")  # not good enough
        assert day() == (["1"], 0, 0)
        assert day() == ([], 0, 0)  # told once

        board.put(2, description="Python and SQL. German is a plus.")  # edited
        assert day() == (["2"], 1, 0)
        assert day() == ([], 0, 0)

        board.put(3, title="Data Science Intern", description="Fluent Italian required.")
        assert day() == ([], 0, 0)
        learnt = edited_profile(
            root, lambda d: d["languages"].append({"language": "Italian", "level": "C1"})
        )
        assert day(learnt) == (["3"], 1, 0)  # the same offer, for someone who speaks it now

        board.postings = [p for p in board.postings if p["id"] != "1"]
        assert day(learnt) == ([], 0, 1)
        assert "1" not in {r.job.external_id for r in tracker.jobs(listed_only=True)}

        kept, board.postings = board.postings, []
        assert day(learnt) == ([], 0, 0)  # an empty board proves nothing
        board.postings = kept
        assert day(learnt) == ([], 0, 0)
        assert len(tracker.jobs(listed_only=True)) == 2


def test_offers_that_nobody_looks_after_any_more_leave_the_list(tmp_path, fixtures_dir):
    """A company that is no longer in the list, or that has moved to another provider: its postings
    were there for ever, because only the board that is read tells what has been taken down."""
    companies = load_companies(fixtures_dir / "companies.sample.yaml")
    without = [c for c in companies if c.name != "Paylane"]
    board, clock = FixtureFetcher(fixtures_dir), [TODAY]

    def listed(t):
        return {name: sum(r.job.company == name for r in t.jobs(listed_only=True))
                for name in ("Paylane", "Helix AI", "By hand")}  # fmt: skip

    with Tracker(tmp_path / "t.db", clock=lambda: clock[0]) as t:
        discover_tracked(t, companies, board)
        t.upsert_jobs([Job("manual", "1", "By hand", "by-hand", "Intern", "https://e.test/1")])
        assert listed(t) == {"Paylane": 3, "Helix AI": 3, "By hand": 1}
        t.set_status(next(r.id for r in t.jobs() if r.job.company == "Paylane"), "applied")
        clock[0] += dt.timedelta(days=1)

        # only some companies this time: it says nothing of the others
        assert discover_tracked(t, without, board, whole_list=False).gone == 0
        assert listed(t)["Paylane"] == 3

        assert discover_tracked(t, without, board).gone == 3
        assert listed(t) == {"Paylane": 0, "Helix AI": 3, "By hand": 1}
        assert [r.job.company for r in t.jobs("applied")] == ["Paylane"]  # what you did stays
        assert discover_tracked(t, without, board).gone == 0  # told once

        discover_tracked(t, companies, board)  # and back in the list
        assert listed(t)["Paylane"] == 3


def test_what_is_gone_is_not_scored_until_it_comes_back(tmp_path, root, profile):
    board, companies = Boards(), [Company("Co", "lever", "co", "fintech")]
    clock = [TODAY]
    board.put(1)
    board.put(2, description="Fluent Italian required.")
    speaks = edited_profile(
        root, lambda d: d["languages"].append({"language": "Italian", "level": "C1"})
    )
    with Tracker(tmp_path / "t.db", clock=lambda: clock[0]) as t:

        def day(who):
            clock[0] += dt.timedelta(days=1)
            discover_tracked(t, companies, board)
            run = score_tracked(t, who, clock[0])
            return run.scored, {r.job.external_id: r.score for r in t.jobs()}

        scored, first = day(profile)
        assert scored == 2 and first["2"] <= 40
        away = board.postings.pop()
        assert day(profile) == (0, first)
        scored, scores = day(speaks)  # another profile: only the one that is there
        assert scored == 1 and scores["2"] == first["2"]
        assert day(speaks)[0] == 0
        board.postings.append(away)
        scored, scores = day(speaks)
        assert scored == 1 and scores["2"] > 60  # back, and with the languages of now


def test_a_board_that_fails_is_believed_after_a_week(tmp_path):
    class Down(Boards):
        def get_json(self, url, *, key):
            raise SourceError("not found (404)", not_found=True)

    up, companies, clock = Boards(), [Company("Co", "lever", "co", "fintech")], [TODAY]
    up.put(1)
    with Tracker(tmp_path / "t.db", clock=lambda: clock[0]) as t:
        discover_tracked(t, companies, up)
        gone = []
        for _ in range(10):
            clock[0] += dt.timedelta(days=1)
            gone.append(discover_tracked(t, companies, Down()).gone)
        assert gone == [0, 0, 0, 0, 0, 0, 0, 1, 0, 0]
        discover_tracked(t, companies, up)  # it was only out of order
        assert len(t.jobs(listed_only=True)) == 1
