"""Shared steps used by several CLI commands: scoring the tracker and location filters."""

from __future__ import annotations

import datetime as dt
from collections.abc import Callable, Iterable
from dataclasses import dataclass, field
from pathlib import Path

from jobhunt.generator import PreparedApplication, prepare_application
from jobhunt.generator.llm import Polisher
from jobhunt.location import matches
from jobhunt.models import Company, Job
from jobhunt.profile import Profile
from jobhunt.scoring import assess_location, deduplicate, score_job, scoring_fingerprint
from jobhunt.sources import Fetcher, discover
from jobhunt.tracker import JobRecord, Tracker

FINGERPRINT_KEY = "scoring_fingerprint"
BATCH = 500  # scores that are written at a time


@dataclass
class DiscoverySummary:
    inserted: int
    updated: int
    duplicates: int  # already tracked under another id, or repeated within this fetch
    gone: int  # no longer on their board
    boards_ok: dict[str, int]  # company name -> postings found
    errors: dict[str, str]  # company name -> error


# A board that fails, or comes back empty, is more often a hiccup than a company that hires nobody:
# it proves nothing. After more than these days without seeing an offer, it does.
PATIENCE_DAYS = 7


def discover_tracked(
    tracker: Tracker,
    companies: list[Company],
    fetcher: Fetcher,
    on_board: Callable[[Company], None] = lambda company: None,
    *,
    whole_list: bool = True,
) -> DiscoverySummary:
    """Fetch the boards and store the postings in the tracker. One failing board never
    aborts the run. With ``whole_list``, the boards that are not here are no longer followed."""
    result = discover(companies, fetcher, on_board)
    jobs = deduplicate(result.jobs)
    stats = tracker.upsert_jobs(jobs)
    gone = sum(
        tracker.mark_gone(c.ats, c.slug, 0 if result.counts.get(c.name) else PATIENCE_DAYS)
        for c in companies
    )
    if whole_list:
        gone += tracker.mark_unread((c.ats, c.slug) for c in companies)
    tracker.forget()
    return DiscoverySummary(
        inserted=stats.inserted,
        updated=stats.updated,
        duplicates=stats.duplicates + len(result.jobs) - len(jobs),
        gone=gone,
        boards_ok=result.counts,
        errors=result.errors,
    )


def prepare_record(
    tracker: Tracker,
    profile: Profile,
    record: JobRecord,
    out_dir: Path,
    today: dt.date,
    *,
    lang: str | None = None,
    polisher: Polisher | None = None,
    allow_placeholders: bool = False,
) -> PreparedApplication:
    """Write CV, letter and LinkedIn note for ``record`` and mark it prepared. Sends nothing."""
    result = prepare_application(
        record.job,
        profile,
        out_dir,
        lang=lang,
        polisher=polisher,
        record_id=record.id,
        score=record.score,
        explanation=record.score_explanation,
        today=today,
        allow_placeholders=allow_placeholders,
    )
    tracker.set_prepared_dir(record.id, str(result.directory))
    if record.status == "new":
        tracker.set_status(record.id, "prepared", note=f"material in {result.directory}")
    return result


@dataclass
class ScoringRun:
    scored: int
    reason: str  # "new jobs", "profile changed", "migrated database" or "forced"
    # Offers seen before that were not good enough and now are: the posting was edited, or the
    # profile or the rules changed. They are news as much as the ones published today.
    risen: list[int] = field(default_factory=list)

    @property
    def rescored_all(self) -> bool:
        return self.reason != "new jobs"


def score_tracked(
    tracker: Tracker,
    profile: Profile,
    today: dt.date,
    force: bool = False,
    on_job: Callable[[int, int], None] = lambda done, total: None,
) -> ScoringRun:
    """Score the jobs that are new or have been edited; re-score everything if forced or if the
    profile (or the scoring logic) changed since the last scoring. The ones that their board has
    taken down wait: they are scored if they come back."""
    fingerprint = scoring_fingerprint(profile)
    stored = tracker.get_meta(FINGERPRINT_KEY)
    if force:
        reason = "forced"
    elif stored is not None and stored != fingerprint:
        reason = "profile changed"
    elif stored is None and tracker.has_scores():
        # A database scored by a version that never stored a fingerprint: its scores come
        # from unknown rules, so recompute them all instead of trusting them.
        reason = "migrated database"
    else:
        reason = "new jobs"
    if reason != "new jobs":
        tracker.score_when_back()
    records = tracker.jobs(unscored_only=reason == "new jobs", listed_only=True)
    enough, risen = profile.scoring.min_score_to_prepare, []
    for start in range(0, len(records), BATCH):
        scores = []
        for n, record in enumerate(records[start : start + BATCH], start):
            on_job(n, len(records))
            result = score_job(record.job, profile, today)
            scores.append((record.id, result.score, result.explanation))
            if record.score is not None and record.score < enough <= result.score:
                risen.append(record.id)
        tracker.set_scores(scores)
    tracker.set_meta(FINGERPRINT_KEY, fingerprint)
    return ScoringRun(scored=len(records), reason=reason, risen=risen)


def news(
    tracker: Tracker, profile: Profile, since: str | None, scoring: ScoringRun
) -> tuple[list[JobRecord], int]:
    """What deserves a look, best first: offers first seen after ``since`` and, except in the first
    run (``since`` is None), offers that have risen. All of them still new, still listed, good
    enough and in a place that passes the filters of the profile. And how many had been seen."""
    first_seen = {r.id for r in tracker.first_seen_after(since)}
    risen = set(scoring.risen) if since is not None else set()
    good = tracker.jobs(
        status="new", min_score=profile.scoring.min_score_to_prepare, listed_only=True
    )
    chosen = apply_filter(
        (r for r in good if r.id in first_seen or r.id in risen),
        profile,
        LocationFilter.from_profile(profile),
    )
    return chosen, sum(r.id not in first_seen for r in chosen)


@dataclass
class LocationFilter:
    text: str | None = None  # keep jobs with a place matching this ("Madrid", "Remote - EU")
    no_visa: bool = False  # drop jobs whose every place needs a visa
    remote_only: bool = False  # keep jobs that can be done remotely from a workable place
    tiers: list[str] = field(default_factory=list)  # empty = any tier

    @classmethod
    def from_profile(cls, profile: Profile) -> LocationFilter:
        rf = profile.preferences.locations.run_filter
        return cls(no_visa=rf.no_visa, remote_only=rf.remote_only, tiers=list(rf.tiers))

    def accepts(self, job: Job, profile: Profile) -> bool:
        assessment = assess_location(job, profile)
        if self.no_visa and assessment.needs_visa:
            return False
        if self.tiers and assessment.tier not in self.tiers:
            return False
        if self.remote_only and not assessment.remote:
            return False
        return not self.text or any(matches(p, self.text) for p in assessment.places)


def apply_filter(
    records: Iterable[JobRecord], profile: Profile, flt: LocationFilter
) -> list[JobRecord]:
    return [r for r in records if flt.accepts(r.job, profile)]
