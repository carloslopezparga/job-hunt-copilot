"""One HTML page to go through the shortlist: `jobhunt report`.

Every posting can be opened: how its score adds up, the drafts ready to copy, a checklist and
the next command. The page is a single file that loads nothing from anywhere, and a content
security policy enforces it. Postings come from the internet, so everything is escaped.
"""

from __future__ import annotations

import base64
import datetime as dt
import hashlib
import os
from collections.abc import Iterable, Sequence
from dataclasses import dataclass, field
from pathlib import Path

from jinja2 import Environment, PackageLoader, StrictUndefined
from markupsafe import Markup

from jobhunt.generator.letters import NOTE_MAX_CHARS
from jobhunt.models import Job
from jobhunt.pipeline import FINGERPRINT_KEY
from jobhunt.profile import Profile
from jobhunt.scoring import ScoreResult, effective_weights, score_job, scoring_fingerprint
from jobhunt.textutils import word_count
from jobhunt.tracker import Event, JobRecord, Tracker

CRITERIA = {
    "role": "Role",
    "contract": "Contract",
    "location": "Place",
    "skills": "Skills",
    "sector": "Sector",
    "dates": "Dates",
    "remote": "Remote or on site",
}
STATES = {
    "new": "New",
    "prepared": "Drafts ready",
    "applied": "Applied",
    "follow_up": "Followed up",
    "interview": "Interview",
    "rejected": "Rejected",
    "discarded": "Discarded",
}
CLOSED = ("rejected", "discarded")
DEFAULT_LIMIT = 200

_env = Environment(
    loader=PackageLoader("jobhunt", "templates"),
    undefined=StrictUndefined,
    autoescape=True,
    trim_blocks=True,
    lstrip_blocks=True,
)


@dataclass
class Criterion:
    """One of the seven things that are scored: what it earned out of what it could."""

    label: str
    points: float
    possible: float
    note: str

    @property
    def share(self) -> float:
        return self.points / self.possible if self.possible else 0.0


@dataclass
class Drafts:
    directory: Path
    cv: str | None = None  # link, relative to the report
    letter: str = ""
    note: str = ""
    warnings: list[str] = field(default_factory=list)

    @property
    def letter_words(self) -> int:
        """Of its body, like the limits of the generator: no greeting, no signature."""
        return word_count("\n".join(self.letter.split("\n\n")[1:-1]))


@dataclass
class Offer:
    record: JobRecord
    result: ScoreResult
    criteria: list[Criterion]
    drafts: Drafts | None
    history: list[Event]

    @property
    def job(self) -> Job:
        return self.record.job

    @property
    def score(self) -> int:
        return self.result.score

    @property
    def url(self) -> str | None:
        """Only web addresses become links: the text comes from the internet."""
        return self.job.url if self.job.url.startswith(("https://", "http://")) else None

    @property
    def limit(self) -> tuple[int, str] | None:
        """The limit that decides the score, if one does."""
        lowest = min(self.result.limits, default=None)
        before = round(self.result.raw * self.result.multiplier)
        return lowest if lowest and lowest[0] < before else None


def _criteria(result: ScoreResult, weights: dict[str, float]) -> list[Criterion]:
    total = sum(weights.values()) or 1.0
    return [
        Criterion(
            label=CRITERIA[key],
            points=result.components[key] * weight / total * 100,
            possible=weight / total * 100,
            note=result.notes.get(key, "").removeprefix(f"{key}: "),
        )
        for key, weight in sorted(weights.items(), key=lambda kv: -kv[1])
        if weight > 0
    ]


def _read(path: Path) -> str:
    return path.read_text(encoding="utf-8").strip() if path.exists() else ""


def _drafts(record: JobRecord, page: Path) -> Drafts | None:
    if not record.prepared_dir or not Path(record.prepared_dir).is_dir():
        return None
    directory = Path(record.prepared_dir)
    drafts = Drafts(directory)
    for lang in ("en", "es"):
        cv = directory / f"cv_{lang}.pdf"
        if cv.exists():
            try:
                drafts.cv = Path(os.path.relpath(cv, page.parent)).as_posix()
            except ValueError:  # another drive, on Windows
                drafts.cv = cv.resolve().as_uri()
        drafts.letter = _read(directory / f"cover_letter_{lang}.txt") or drafts.letter
        drafts.note = _read(directory / f"linkedin_note_{lang}.txt") or drafts.note
    drafts.warnings = _read(directory / "warnings.txt").splitlines()
    return drafts


def collect(
    tracker: Tracker,
    profile: Profile,
    today: dt.date,
    page: Path,
    *,
    min_score: int = 0,
    everything: bool = False,
    limit: int = DEFAULT_LIMIT,
) -> list[Offer]:
    """The postings to show, best first: the best ones and every one you have started. Only with
    ``everything``, the rejected and discarded ones, and the ones that were taken down before you
    did anything with them."""
    weights = effective_weights(profile)
    records = [
        record
        for record in tracker.jobs()
        if everything
        or (record.status not in CLOSED and not (record.gone_at and record.status == "new"))
    ]
    if tracker.get_meta(FINGERPRINT_KEY) == scoring_fingerprint(profile):
        # The scores in the tracker are of these rules. Only the day is another one, and it moves
        # few of them: there is no need to work out thousands to show the best.
        close = max(3 * limit, 300)
        records = [r for i, r in enumerate(records)
                   if i < close or r.status != "new" or r.score is None]  # fmt: skip
    found = [(record, score_job(record.job, profile, today)) for record in records]
    found = [pair for pair in found if pair[1].score >= min_score]
    found.sort(key=lambda pair: (-pair[1].score, pair[0].id))
    found = [pair for i, pair in enumerate(found) if i < limit or pair[0].status != "new"]
    return [
        Offer(
            record=record,
            result=result,
            criteria=_criteria(result, weights),
            drafts=_drafts(record, page),
            history=tracker.history(record.id),
        )
        for record, result in found
    ]


def points(value: float) -> str:
    """12.0 -> 12, 7.25 -> 7.3"""
    return f"{round(value, 1):g}"


def day(value: str | dt.date | None) -> str:
    """2026-10-07 -> 7 Oct 2026. Anything else stays as it is."""
    if not value:
        return ""
    try:
        date = value if isinstance(value, dt.date) else dt.date.fromisoformat(value[:10])
    except ValueError:
        return str(value)
    return f"{date.day} {date:%b %Y}"


def _asset(name: str) -> bytes:
    return (Path(__file__).parent / "templates" / name).read_bytes()


def _hash(text: str) -> str:
    return "sha256-" + base64.b64encode(hashlib.sha256(text.encode()).digest()).decode()


def render(
    offers: Sequence[Offer], today: dt.date, threshold: float, *, made_up: bool = False
) -> str:
    """The page. With ``made_up`` postings it says so, and does not send anyone to theirs."""
    font = base64.b64encode(_asset("chakra-petch-700.woff2")).decode()
    style = _env.get_template("report.css.j2").render(font=font)
    # The policy names the script by its hash, and the browser works it out with plain line ends. A
    # checkout on Windows can bring the others, and then the page would refuse its own script.
    script = _asset("report.js").decode().replace("\r\n", "\n")
    bins: list[list[Offer]] = [[] for _ in range(10)]
    for offer in offers:
        bins[min(offer.score // 10, 9)].append(offer)
    return _env.get_template("report.html.j2").render(
        offers=offers,
        bins=bins,
        today=today,
        threshold=threshold,
        made_up=made_up,
        states=STATES,
        used_states=[s for s in STATES if any(o.record.status == s for o in offers)],
        note_limit=NOTE_MAX_CHARS,
        day=day,
        points=points,
        style=Markup(style),
        style_hash=_hash(style),
        script=Markup(script),
        script_hash=_hash(script),
    )


def write_report(
    tracker: Tracker,
    profile: Profile,
    today: dt.date,
    page: str | Path,
    *,
    made_up: bool = False,
    **options: int | bool,
) -> tuple[Path, int]:
    """Write the page and say how many postings it has."""
    page = Path(page)
    offers = collect(tracker, profile, today, page, **options)
    page.parent.mkdir(parents=True, exist_ok=True)
    html = render(offers, today, profile.scoring.min_score_to_prepare, made_up=made_up)
    page.write_text(html, encoding="utf-8", newline="\n")
    return page, len(offers)


__all__: Iterable[str] = ("Offer", "collect", "render", "write_report")
