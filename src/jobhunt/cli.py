"""Command-line interface.

    jobhunt demo                     a whole run with made-up postings, to see what it does
    jobhunt init                     create profile.yaml from the template
    jobhunt discover                 fetch public job boards into the tracker
    jobhunt add                      track an offer found elsewhere (e.g. a bank's site)
    jobhunt score                    score tracked jobs against your profile
    jobhunt prepare <id> [<id>...]   generate CV + cover letter + LinkedIn note to review
    jobhunt status [<id> [<state>]]  pipeline overview / job detail / update state
    jobhunt followups                applications due for a follow-up
    jobhunt report                   one HTML page to go through the shortlist
    jobhunt bot                      Telegram bot: commands, buttons, daily search
    jobhunt export                   export the tracker to CSV

The copilot never submits applications and never automates LinkedIn.
"""

from __future__ import annotations

import datetime as dt
import io
import os
import shutil
import sys
import webbrowser
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path
from typing import Annotated

import typer
from rich.console import Console
from rich.table import Table
from rich.text import Text

from jobhunt.bot import Bot, BotConfig, parse_daily_time
from jobhunt.generator import IncompleteProfileError, PreparedApplication
from jobhunt.generator.llm import Polisher, get_polisher
from jobhunt.models import Job
from jobhunt.notify import NotifyError, TelegramApi, TelegramNotifier, UrllibPoster, notify_offers
from jobhunt.pipeline import (
    LocationFilter,
    ScoringRun,
    apply_filter,
    discover_tracked,
    news,
    prepare_record,
    score_tracked,
)
from jobhunt.profile import SECTORS, Profile, ProfileError, load_profile
from jobhunt.report import DEFAULT_LIMIT, write_report
from jobhunt.scoring import assess_location
from jobhunt.shortlist import render_markdown, write_markdown
from jobhunt.sources import (
    FixtureFetcher,
    HttpFetcher,
    follow,
    load_companies,
    own_list,
    read_boards,
)
from jobhunt.sources.check import check_answer, look_elsewhere, qualifies, yaml_line
from jobhunt.sources.check import promote as promote_companies
from jobhunt.tracker import STATUSES, JobRecord, Tracker, TrackerError, normalize_status

app = typer.Typer(
    help="Human-in-the-loop internship search copilot. It prepares; you review and send.",
    no_args_is_help=True,
    add_completion=False,
)
console = Console()
err = Console(stderr=True)

TEMPLATE_NAME = "profile.template.yaml"
EXAMPLE_PROFILE = Path("profile.example.yaml")
FIXTURES = Path("tests/fixtures")
DEMO_DAY = "2026-10-07"  # the made-up postings are from around that day


@dataclass
class Settings:
    profile: Path
    db: Path
    companies: Path
    out: Path


def _today() -> dt.date:
    """Today's date; JOBHUNT_TODAY=YYYY-MM-DD overrides it (demos and tests)."""
    override = os.environ.get("JOBHUNT_TODAY")
    return dt.date.fromisoformat(override) if override else dt.date.today()


def _now() -> dt.datetime:
    """The current time; with JOBHUNT_TODAY, 9:00 on that day."""
    if os.environ.get("JOBHUNT_TODAY"):
        return dt.datetime.combine(_today(), dt.time(9))
    return dt.datetime.now()


def _keep_writing() -> None:
    """On Windows, an output that goes to a file or to another program has an alphabet without ✓
    or →. They come out as "?" there: a run must not stop halfway for a symbol."""
    for stream in (sys.stdout, sys.stderr):
        if isinstance(stream, io.TextIOWrapper):
            stream.reconfigure(errors="replace")


def _settings(ctx: typer.Context) -> Settings:
    return ctx.obj


def _tracker(ctx: typer.Context) -> Tracker:
    return Tracker(_settings(ctx).db, clock=_today)


def _profile(ctx: typer.Context) -> Profile:
    try:
        return load_profile(_settings(ctx).profile)
    except ProfileError as exc:
        err.print(f"[red]Profile error:[/red] {exc}")
        raise typer.Exit(1) from exc


@app.callback()
def main(
    ctx: typer.Context,
    profile: Annotated[
        Path, typer.Option(envvar="JOBHUNT_PROFILE", help="Your profile (git-ignored).")
    ] = Path("profile.yaml"),
    db: Annotated[Path, typer.Option(envvar="JOBHUNT_DB", help="SQLite tracker file.")] = Path(
        "data/jobhunt.db"
    ),
    companies: Annotated[
        Path, typer.Option(envvar="JOBHUNT_COMPANIES", help="Companies to monitor.")
    ] = Path("companies.yaml"),
    out: Annotated[
        Path, typer.Option(envvar="JOBHUNT_OUTPUT", help="Where prepared material is written.")
    ] = Path("output"),
) -> None:
    _keep_writing()
    ctx.obj = Settings(profile=profile, db=db, companies=companies, out=out)


# --------------------------------------------------------------------------- demo


@app.command()
def demo(
    ctx: typer.Context,
    open_: Annotated[
        bool, typer.Option("--open/--no-open", help="Open the page in your browser.")
    ] = True,
) -> None:
    """See what it does before writing your profile: a whole run with made-up postings and a
    made-up candidate, offline. It has a folder of its own, away from your tracker and drafts."""
    companies = FIXTURES / "companies.sample.yaml"
    if not (companies.exists() and EXAMPLE_PROFILE.exists()):
        err.print("[red]The made-up postings are not here: run from the repository root.[/red]")
        raise typer.Exit(1)
    folder = _settings(ctx).out / "demo"
    shutil.rmtree(folder, ignore_errors=True)
    folder.mkdir(parents=True)
    os.environ["JOBHUNT_TODAY"] = DEMO_DAY
    ctx.obj = Settings(EXAMPLE_PROFILE, folder / "demo.db", companies, folder)
    page = folder / "report.html"
    run_cmd(ctx, prepare_=True, report=page, fixtures=FIXTURES)
    if open_:
        webbrowser.open(page.resolve().as_uri())


# --------------------------------------------------------------------------- init


@app.command()
def init(
    ctx: typer.Context,
    force: Annotated[bool, typer.Option(help="Overwrite an existing profile.yaml.")] = False,
) -> None:
    """Create profile.yaml from the commented template and initialise the tracker."""
    settings = _settings(ctx)
    template = Path(TEMPLATE_NAME)
    if not template.exists():
        err.print(f"[red]{TEMPLATE_NAME} not found; run from the repository root.[/red]")
        raise typer.Exit(1)
    if settings.profile.exists() and not force:
        console.print(f"{settings.profile} already exists (use --force to overwrite).")
    else:
        shutil.copyfile(template, settings.profile)
        console.print(f"Created [bold]{settings.profile}[/bold]. Fill in every TODO field.")
    with _tracker(ctx):
        pass
    console.print(f"Tracker ready at {settings.db}.")


# ----------------------------------------------------------------------- discover


@app.command(name="discover")
def discover_cmd(
    ctx: typer.Context,
    company: Annotated[
        list[str] | None, typer.Option("--company", "-c", help="Only these companies.")
    ] = None,
    fixtures: Annotated[
        Path | None,
        typer.Option(help="Read <source>_<slug>.json files from this folder (offline mode)."),
    ] = None,
) -> None:
    """Fetch the public Greenhouse/Lever/Ashby boards listed in companies.yaml, and in
    companies.mine.yaml if you have one."""
    with _tracker(ctx) as tracker:
        _discover_into(ctx, tracker, company, fixtures, verbose=True)
    console.print("Next: [bold]jobhunt score[/bold]")


def _discover_into(
    ctx: typer.Context,
    tracker: Tracker,
    company: list[str] | None,
    fixtures: Path | None,
    verbose: bool,
) -> None:
    settings = _settings(ctx)
    try:
        following = follow(settings.companies)
    except (OSError, ValueError) as exc:
        err.print(f"[red]Cannot load companies:[/red] {exc}")
        raise typer.Exit(1) from exc
    companies = following.companies
    for name in following.nobody:
        console.print(f"  [yellow]![/yellow] {own_list(settings.companies).name} leaves out "
                      f"\"{name}\", and no company is called that.")  # fmt: skip
    if company:
        wanted = {c.lower() for c in company}
        companies = [c for c in companies if c.name.lower() in wanted or c.slug in wanted]
        if not companies:
            err.print("[red]No matching companies.[/red]")
            raise typer.Exit(1)

    fetcher = FixtureFetcher(fixtures) if fixtures else HttpFetcher()
    notes = [
        f"{following.own} of yours" if following.own and not company else "",
        f"{following.left_out} left out" if following.left_out and not company else "",
        "offline" if fixtures else "",
    ]
    said = f" ({', '.join(filter(None, notes))})" if any(notes) else ""
    console.print(f"Fetching {len(companies)} board{'' if len(companies) == 1 else 's'}{said}…")
    with _counting("boards", len(companies)) as tell:
        summary = discover_tracked(
            tracker, companies, fetcher, lambda c: tell(c.name), whole_list=not company
        )

    if verbose:
        for name, count in sorted(summary.boards_ok.items()):
            console.print(f"  [green]✓[/green] {name}: {count} postings")
    for name, error in sorted(summary.errors.items()):
        console.print(f"  [yellow]![/yellow] {name}: {error}")
    console.print(
        f"[bold]{summary.inserted} new[/bold], {summary.updated} refreshed, "
        f"{summary.duplicates} duplicates skipped, {summary.gone} no longer listed "
        f"({len(summary.boards_ok)} boards OK, {len(summary.errors)} failed)."
    )
    if any("not found (404)" in error for error in summary.errors.values()):
        console.print("Companies change provider: [bold]jobhunt check-boards[/bold] looks for "
                      "the boards that are gone.")  # fmt: skip


@contextmanager
def _counting(what: str, total: int = 0) -> Iterator[Callable[[str], None]]:
    """How far something long has got, on a line that goes when it ends. In a log, nothing."""
    done = 0
    with console.status(f"{what}…") as status:

        def tell(name: str = "") -> None:
            nonlocal done
            done += 1  # from several threads: a board more or less on the screen for an instant
            status.update(f"{done:,} of {total:,} {what}{f' · {name}' if name else ''}")

        yield tell


def _score(tracker: Tracker, profile: Profile, force: bool = False) -> ScoringRun:
    """Score what is new, or everything if the profile or the rules have changed, and say so."""
    with console.status("Scoring…") as status:

        def tell(done: int, total: int) -> None:
            if done % 100 == 0:
                status.update(f"{done:,} of {total:,} postings scored")

        run = score_tracked(tracker, profile, _today(), force, tell)
    if run.reason in ("profile changed", "migrated database"):
        console.print("profile.yaml (or the scoring rules) changed: re-scored every job.")
    return run


@app.command(name="check-boards")
def check_boards(
    ctx: typer.Context,
    file: Annotated[
        Path | None, typer.Option(help="Companies file to check (default: --companies).")
    ] = None,
    promote: Annotated[
        Path | None,
        typer.Option(help="Append boards that pass to this file (e.g. companies.yaml)."),
    ] = None,
    min_eu_jobs: Annotated[
        int, typer.Option(help="Postings in Spain/EU/no-visa places a board needs to pass.")
    ] = 1,
    fixtures: Annotated[Path | None, typer.Option(help="Offline mode (tests/demos).")] = None,
) -> None:
    """Verify boards against the live APIs: 404s, empty boards, and how many postings
    are in Spain or elsewhere in the EU. With --promote, add only boards that pass."""
    path = file or _settings(ctx).companies
    try:
        companies = load_companies(path) if file else follow(path).companies
    except (OSError, ValueError) as exc:
        err.print(f"[red]Cannot load companies:[/red] {exc}")
        raise typer.Exit(1) from exc
    fetcher = FixtureFetcher(fixtures) if fixtures else HttpFetcher()
    console.print(f"Checking {len(companies)} boards from {path}…")
    with _counting("boards", len(companies)) as tell:
        answers = read_boards(companies, fetcher, lambda c: tell(c.name))
    checks = [check_answer(c, answer) for c, answer in zip(companies, answers, strict=True)]

    table = Table()
    for column in ("company", "board", "status", "result"):
        table.add_column(column, overflow="fold")
    style = {"ok": "green", "empty": "yellow", "not_found": "red", "error": "red"}
    for chk in checks:
        c = chk.company
        status = chk.status
        if status == "ok" and not qualifies(chk, min_eu_jobs):
            status = "ok, no EU jobs"
        table.add_row(c.name, f"{c.ats}/{c.slug}", f"[{style[chk.status]}]{status}[/]",
                      chk.summary)  # fmt: skip
    console.print(table)
    passed = [chk for chk in checks if qualifies(chk, min_eu_jobs)]
    console.print(
        f"[bold]{len(passed)} pass[/bold] (>= {min_eu_jobs} posting(s) in Spain/EU), "
        f"{len(checks) - len(passed)} fail: "
        + ", ".join(f"{sum(c.status == s for c in checks)} {s}" for s in style)
    )
    lost = [chk.company for chk in checks if chk.status in ("not_found", "empty")]
    with _counting("lost boards looked for", len(lost)) as tell:
        found = []
        for company in lost:
            tell(company.name)
            found += [chk for chk in [look_elsewhere(company, fetcher)] if chk]
    if found:
        console.print(
            f"\n{len(found)} of the {len(lost)} that are gone or empty have a namesake at another "
            f"provider. If it is the same company, this is its new line in {path}"
            + (f", or in {own_list(path).name} if it is yours:" if own_list(path).exists() else ":")
        )
        for chk in found:
            console.print(yaml_line(chk), markup=False, highlight=False, soft_wrap=True)
    if promote:
        added = promote_companies(passed, promote, _today())
        console.print(
            f"Added {len(added)} compan{'y' if len(added) == 1 else 'ies'} to {promote}; "
            f"discarded {len(checks) - len(passed)}; "
            f"{len(passed) - len(added)} already present."
        )


# ---------------------------------------------------------------------------- add


@app.command()
def add(
    ctx: typer.Context,
    company: Annotated[str, typer.Option(help="Company name.")],
    title: Annotated[str, typer.Option(help="Job title as posted.")],
    url: Annotated[str, typer.Option(help="Link to the official posting.")],
    sector: Annotated[str, typer.Option(help=f"One of: {', '.join(SECTORS)}.")],
    location: Annotated[str, typer.Option(help="City, country.")] = "",
    workplace: Annotated[str, typer.Option(help="remote | hybrid | onsite | unknown")] = "unknown",
    internship: Annotated[bool, typer.Option(help="Is it an internship?")] = True,
    description_file: Annotated[
        Path | None, typer.Option(help="Text file with the job description (copy-paste).")
    ] = None,
) -> None:
    """Track an offer you found yourself (bank portals, LinkedIn, referrals...)."""
    if sector not in SECTORS:
        err.print(f"[red]Unknown sector '{sector}'. Use one of: {', '.join(SECTORS)}[/red]")
        raise typer.Exit(1)
    if workplace not in ("remote", "hybrid", "onsite", "unknown"):
        err.print("[red]--workplace must be remote, hybrid, onsite or unknown[/red]")
        raise typer.Exit(1)
    description = description_file.read_text(encoding="utf-8") if description_file else ""
    slug = "".join(ch for ch in company.lower() if ch.isalnum()) or "manual"
    job = Job(
        source="manual",
        external_id=dt.datetime.now().strftime("%Y%m%d%H%M%S%f"),
        company=company,
        company_slug=slug,
        sector=sector,
        title=title,
        url=url,
        location=location,
        locations=[location] if location else [],
        workplace_type=workplace,
        employment_type="internship" if internship else "unknown",
        description=description,
        posted_at=_today().isoformat(),
    )
    with _tracker(ctx) as tracker:
        stats = tracker.upsert_jobs([job])
        if stats.duplicates:
            console.print("[yellow]Already tracked (same company, title and city).[/yellow]")
            return
        record = next(r for r in tracker.jobs() if r.job.uid == job.uid)
    console.print(f"Added job [bold]#{record.id}[/bold]: {title} — {company}")


# -------------------------------------------------------------------------- score


@app.command()
def score(
    ctx: typer.Context,
    rescore: Annotated[
        bool, typer.Option(help="Re-score every job (done automatically if profile.yaml changed).")
    ] = False,
    min_score: Annotated[int, typer.Option(help="Only list jobs at or above this score.")] = 0,
    location: Annotated[
        str | None,
        typer.Option(
            help="Only jobs with a place matching this, e.g. Madrid, Spain, 'Remote - EU'."
        ),
    ] = None,
    no_visa: Annotated[
        bool, typer.Option("--no-visa", help="Hide jobs that need a visa you do not have.")
    ] = False,
    remote_only: Annotated[
        bool, typer.Option("--remote-only", help="Only jobs that can be done remotely.")
    ] = False,
    limit: Annotated[int, typer.Option(help="Rows to show.")] = 25,
) -> None:
    """Score tracked jobs 0-100 against your profile and list the best matches."""
    profile = _profile(ctx)
    flt = LocationFilter(text=location, no_visa=no_visa, remote_only=remote_only)
    with _tracker(ctx) as tracker:
        run = _score(tracker, profile, force=rescore)
        records = [
            r
            for r in tracker.jobs(status=["new", "prepared"], listed_only=True)
            if r.score is not None and r.score >= min_score
        ]
    records = apply_filter(records, profile, flt)
    console.print(f"Scored {run.scored} job(s). Showing {min(limit, len(records))} of "
                  f"{len(records)} matching job(s).")  # fmt: skip
    threshold = profile.scoring.min_score_to_prepare
    _print_offers(records[:limit], threshold)
    good = [r.id for r in records if r.score is not None and r.score >= threshold and
            r.status == "new"]  # fmt: skip
    if good:
        ids = " ".join(map(str, good[:5]))
        console.print(f"Next: review the top matches, then [bold]jobhunt prepare {ids}[/bold]")


@app.command()
def locations(
    ctx: typer.Context,
    limit: Annotated[int, typer.Option(help="Rows to show.")] = 60,
    tier: Annotated[
        str | None, typer.Option(help="Only this tier: preferred, acceptable, other, visa...")
    ] = None,
) -> None:
    """List the location strings in your tracker and how they are classified.

    Use it to spot misclassified places (and to copy real examples into tests).
    """
    profile = _profile(ctx)
    counts: dict[str, list] = {}
    with _tracker(ctx) as tracker:
        for record in tracker.jobs():
            key = " | ".join(dict.fromkeys([record.job.location, *record.job.locations]))
            entry = counts.setdefault(key, [0, record.job])
            entry[0] += 1
    rows = []
    for key, (count, job) in counts.items():
        assessment = assess_location(job, profile)
        if tier and assessment.tier != tier:
            continue
        rows.append((count, key or "(none)", assessment.tier, assessment.label()))
    rows.sort(key=lambda r: (-r[0], r[1]))
    table = Table()
    for column in ("jobs", "location as posted", "tier", "interpretation"):
        table.add_column(column, overflow="fold")
    for count, key, t, label in rows[:limit]:
        table.add_row(str(count), key, t, label)
    console.print(table)
    console.print(f"{len(rows)} distinct location strings.")


# ------------------------------------------------------------------------ prepare


@app.command()
def prepare(
    ctx: typer.Context,
    ids: Annotated[list[int] | None, typer.Argument(help="Tracker ids to prepare.")] = None,
    top: Annotated[
        int, typer.Option(help="Also prepare the N best 'new' jobs above min_score_to_prepare.")
    ] = 0,
    lang: Annotated[
        str | None, typer.Option(help="en | es (default: auto from the posting/profile).")
    ] = None,
    llm: Annotated[
        str, typer.Option(help="Optional polishing backend: none | anthropic.")
    ] = "none",
    allow_placeholders: Annotated[
        bool, typer.Option(help="Generate even if profile.yaml has TODOs (drafts only).")
    ] = False,
) -> None:
    """Generate CV (PDF), cover letter and LinkedIn note for review. Sends nothing."""
    profile = _profile(ctx)
    if lang and lang not in ("en", "es"):
        err.print("[red]--lang must be 'en' or 'es'[/red]")
        raise typer.Exit(1)
    try:
        polisher = get_polisher(llm)
    except (ValueError, RuntimeError) as exc:
        err.print(f"[red]{exc}[/red]")
        raise typer.Exit(1) from exc

    with _tracker(ctx) as tracker:
        targets = list(ids or [])
        if top:
            threshold = profile.scoring.min_score_to_prepare
            best = [r.id for r in tracker.jobs(status="new", min_score=threshold, listed_only=True)]
            targets += [i for i in best if i not in targets][:top]
        if not targets:
            err.print("Nothing to prepare: pass job ids or --top N (run `jobhunt score` first).")
            raise typer.Exit(1)
        for job_id in targets:
            try:
                record = tracker.get(job_id)
                _prepare_one(ctx, tracker, profile, record, lang, polisher, allow_placeholders)
            except (TrackerError, IncompleteProfileError) as exc:
                err.print(f"[red]#{job_id}: {exc}[/red]")
                raise typer.Exit(1) from exc
    console.print(
        "Review every file, apply yourself on the company site, then run "
        "[bold]jobhunt status <id> applied[/bold]."
    )


def _prepare_one(
    ctx: typer.Context,
    tracker: Tracker,
    profile: Profile,
    record: JobRecord,
    lang: str | None,
    polisher: Polisher,
    allow_placeholders: bool = False,
) -> PreparedApplication:
    result = prepare_record(
        tracker,
        profile,
        record,
        _settings(ctx).out,
        _today(),
        lang=lang,
        polisher=polisher,
        allow_placeholders=allow_placeholders,
    )
    console.print(
        f"[green]✓[/green] #{record.id} {record.job.title} — {record.job.company} "
        f"\\[{result.lang}] → {result.directory}  "
        f"(letter {result.letter_words} words, note {result.note_chars} chars)"
    )
    for warning in result.warnings:
        console.print(f"    [yellow]![/yellow] {warning}")
    return result


# ---------------------------------------------------------------------------- run

LAST_RUN_KEY = "last_run_cutoff"


@app.command(name="run")
def run_cmd(
    ctx: typer.Context,
    prepare_: Annotated[
        bool, typer.Option("--prepare", help="Generate CV, letter and LinkedIn note for each.")
    ] = False,
    notify: Annotated[
        str | None, typer.Option(help="Send the shortlist to: telegram (env vars required).")
    ] = None,
    export: Annotated[
        Path | None, typer.Option(help="Save the shortlist as markdown (e.g. shortlist.md).")
    ] = None,
    report: Annotated[
        Path | None,
        typer.Option(help="Write the HTML page of `jobhunt report` too (e.g. output/report.html)."),
    ] = None,
    lang: Annotated[str | None, typer.Option(help="en | es for --prepare (default: auto).")] = None,
    llm: Annotated[
        str, typer.Option(help="Optional polishing for --prepare: none | anthropic.")
    ] = "none",
    fixtures: Annotated[Path | None, typer.Option(help="Offline mode (tests/demos).")] = None,
) -> None:
    """Daily routine: discover + score, then show only the offers that are NEW since the
    last run, scored >= min_score_to_prepare and passing the profile's location filters.
    Optionally prepare material, export a markdown shortlist and notify you on Telegram.
    Nothing is ever sent to employers."""
    profile = _profile(ctx)
    if notify not in (None, "telegram"):
        err.print("[red]--notify supports only 'telegram'[/red]")
        raise typer.Exit(1)
    if lang and lang not in ("en", "es"):
        err.print("[red]--lang must be 'en' or 'es'[/red]")
        raise typer.Exit(1)
    threshold = profile.scoring.min_score_to_prepare

    with _tracker(ctx) as tracker:
        previous = tracker.get_meta(LAST_RUN_KEY)
        _discover_into(ctx, tracker, None, fixtures, verbose=False)
        cutoff = tracker.timestamp()
        scoring = _score(tracker, profile)
        shortlist, seen_before = news(tracker, profile, previous, scoring)
        if previous is None:
            console.print("First run. From the next one on, what is published in between is new.")
        console.print(
            f"[bold]{len(shortlist)} new offer(s)[/bold] with score >= {threshold:g} "
            f"(of {len(tracker.first_seen_after(previous))} new postings)."
            + (
                f" {seen_before} had been seen before and did not pass: the posting, your profile "
                "or the rules have changed."
                if seen_before
                else ""
            )
        )
        _print_offers(shortlist, threshold)

        prepared: dict[int, PreparedApplication] = {}
        if prepare_ and shortlist:
            holes = profile.placeholders()
            if holes:
                console.print(
                    f"[yellow]profile.yaml still has {len(holes)} TODO field(s) "
                    f"(e.g. {holes[0]}): nothing was generated. Fill them in first.[/yellow]"
                )
            else:
                try:
                    polisher = get_polisher(llm)
                except (ValueError, RuntimeError) as exc:
                    err.print(f"[red]{exc}[/red]")
                    raise typer.Exit(1) from exc
                for record in shortlist:
                    prepared[record.id] = _prepare_one(
                        ctx, tracker, profile, record, lang, polisher
                    )

        if export:
            dirs = {i: p.directory for i, p in prepared.items()}
            content = render_markdown(shortlist, _now(), threshold, dirs, export.parent)
            console.print(f"Shortlist saved to {write_markdown(export, content)}")

        if report:
            made_up = fixtures is not None
            page, count = write_report(tracker, profile, _today(), report, made_up=made_up)
            console.print(f"Report with {count} posting(s): {page}")

        if notify == "telegram":
            _notify_telegram(shortlist, prepared)

        tracker.set_meta(LAST_RUN_KEY, cutoff)


def _notify_telegram(shortlist: list[JobRecord], prepared: dict[int, PreparedApplication]) -> None:
    notifier = TelegramNotifier.from_env()
    if notifier is None:
        console.print(
            "[yellow]TELEGRAM_BOT_TOKEN / TELEGRAM_CHAT_ID not set: no notification sent.[/yellow]"
        )
        return
    if not shortlist:
        console.print("Nothing new to notify.")
        return
    attachments = {
        i: [p.files[k] for k in ("cv", "cover_letter") if k in p.files] for i, p in prepared.items()
    }
    errors = notify_offers(notifier, shortlist, attachments)
    sent = len(shortlist) - len(errors)
    console.print(f"Telegram: notified {sent}/{len(shortlist)} offer(s).")
    for error in errors:
        console.print(f"  [yellow]![/yellow] {error}")


# --------------------------------------------------------------------------- bot


@app.command(name="bot")
def bot_cmd(
    ctx: typer.Context,
    daily_at: Annotated[
        str,
        typer.Option(
            envvar="JOBHUNT_BOT_DAILY_AT", help="Local time (HH:MM) of the automatic daily search."
        ),
    ] = "09:00",
    no_daily: Annotated[
        bool, typer.Option("--no-daily", help="Do not run the automatic daily search.")
    ] = False,
    max_offers: Annotated[int, typer.Option(help="Offers sent per command.")] = 10,
    fixtures: Annotated[Path | None, typer.Option(help="Offline mode (tests/demos).")] = None,
) -> None:
    """Run the Telegram bot (long polling): /hoy /madrid /espana /pendientes /stats /buscar.
    It answers only TELEGRAM_CHAT_ID, searches once a day by itself and never sends anything
    to employers. Stop it with Ctrl+C."""
    settings = _settings(ctx)
    token = (os.environ.get("TELEGRAM_BOT_TOKEN") or "").strip()
    chat_id = (os.environ.get("TELEGRAM_CHAT_ID") or "").strip()
    if not token or not chat_id:
        err.print(
            "[red]Set TELEGRAM_BOT_TOKEN and TELEGRAM_CHAT_ID first[/red] (see "
            "docs/telegram-bot.md)."
        )
        raise typer.Exit(1)
    try:
        at = None if no_daily else parse_daily_time(daily_at)
    except ValueError as exc:
        err.print(f"[red]{exc}[/red]")
        raise typer.Exit(1) from exc
    _profile(ctx)  # fail early if profile.yaml is broken
    config = BotConfig(
        chat_id=chat_id,
        profile=settings.profile,
        db=settings.db,
        companies=settings.companies,
        out=settings.out,
        daily_at=at,
        max_offers=max_offers,
    )
    api = TelegramApi(token, UrllibPoster(timeout=config.poll_timeout + 15))
    try:
        me = api.get_me()
    except NotifyError as exc:
        err.print(f"[red]{exc}[/red] Check TELEGRAM_BOT_TOKEN.")
        raise typer.Exit(1) from exc
    bot = Bot(
        api,
        config,
        today=_today,
        fetcher=(lambda: FixtureFetcher(fixtures)) if fixtures else HttpFetcher,
        log=lambda line: console.print(
            f"[{dt.datetime.now():%Y-%m-%d %H:%M:%S}] {line}", markup=False
        ),
    )
    console.print(
        f"Bot @{me.get('username', '?')} running for chat {chat_id}. "
        f"Daily search: {at.strftime('%H:%M') if at else 'off'}. Ctrl+C to stop."
    )
    bot.announce()
    try:
        bot.run_forever()
    except KeyboardInterrupt:
        console.print("Bot stopped.")


# ------------------------------------------------------------------------- status


@app.command()
def status(
    ctx: typer.Context,
    job_id: Annotated[int | None, typer.Argument(help="Job id.")] = None,
    new_status: Annotated[
        str | None,
        typer.Argument(help=f"New state: {', '.join(STATUSES)} (Spanish names accepted)."),
    ] = None,
    note: Annotated[str, typer.Option(help="Note stored with the change.")] = "",
    date: Annotated[
        str | None, typer.Option(help="When it happened (YYYY-MM-DD), default today.")
    ] = None,
    filter_status: Annotated[
        str | None, typer.Option("--filter", help="List only jobs in this state.")
    ] = None,
    limit: Annotated[int, typer.Option(help="Rows to show.")] = 40,
) -> None:
    """Pipeline overview, one job's detail, or record a state change you made."""
    with _tracker(ctx) as tracker:
        try:
            if job_id is None:
                counts = tracker.counts()
                console.print(" · ".join(f"{s}: [bold]{n}[/bold]" for s, n in counts.items()))
                statuses = (
                    [normalize_status(filter_status)]
                    if filter_status  # the new ones are thousands, and `score` has the best
                    else [s for s in STATUSES if s not in ("new", "rejected", "discarded")]
                )
                records = tracker.jobs(status=statuses)
                if not records and not filter_status:
                    console.print("Nothing prepared or sent yet. The best of the new ones: "
                                  "[bold]jobhunt score[/bold]")  # fmt: skip
                    return
                _print_jobs(records[:limit])
                if len(records) > limit:
                    console.print(f"{limit} of {len(records):,}: --limit shows more.")
                return
            if new_status is None:
                _print_detail(tracker, job_id)
                return
            when = dt.date.fromisoformat(date) if date else None
            record = tracker.set_status(job_id, new_status, note=note, when=when)
            if note:
                tracker.add_note(job_id, note)
        except (TrackerError, ValueError) as exc:
            err.print(f"[red]{exc}[/red]")
            raise typer.Exit(1) from exc
    message = (
        f"#{record.id} {record.job.title} — {record.job.company}: [bold]{record.status}[/bold]"
    )
    if record.next_followup_at:
        message += f" (follow up on {record.next_followup_at})"
    console.print(message)


# ---------------------------------------------------------------------- followups


@app.command()
def followups(
    ctx: typer.Context,
    days_ahead: Annotated[int, typer.Option(help="Also show follow-ups due in N days.")] = 0,
) -> None:
    """Applications whose 7-day follow-up reminder is due."""
    day = _today() + dt.timedelta(days=days_ahead)
    with _tracker(ctx) as tracker:
        due = tracker.due_followups(day)
    if not due:
        console.print("No follow-ups due.")
        return
    table = Table(title=f"Follow-ups due by {day.isoformat()}")
    for column in ("id", "company", "title", "status", "applied", "due", "url"):
        table.add_column(column)
    for r in due:
        table.add_row(
            str(r.id), r.job.company, r.job.title, r.status, r.applied_at or "-",
            r.next_followup_at or "-", r.job.url,
        )  # fmt: skip
    console.print(table)
    console.print(
        "Write a short, polite follow-up yourself, then record it with "
        "[bold]jobhunt status <id> follow-up[/bold] (next reminder in 7 days)."
    )


# ------------------------------------------------------------------------- report


@app.command(name="report")
def report_cmd(
    ctx: typer.Context,
    path: Annotated[
        Path | None, typer.Argument(help="HTML file to write (default: report.html in --out).")
    ] = None,
    min_score: Annotated[int, typer.Option(help="Only postings at or above this score.")] = 0,
    limit: Annotated[int, typer.Option(help="Only the best N postings.")] = DEFAULT_LIMIT,
    everything: Annotated[
        bool, typer.Option("--all", help="Also the rejected and discarded ones.")
    ] = False,
    open_: Annotated[bool, typer.Option("--open", help="Open it in your browser.")] = False,
) -> None:
    """One HTML page to go through the shortlist: how each score adds up, the drafts ready to
    copy, a checklist and the next command. It is a file on your disk: nothing is uploaded."""
    profile = _profile(ctx)
    page = path or _settings(ctx).out / "report.html"
    with _tracker(ctx) as tracker:
        _score(tracker, profile)
        page, count = write_report(
            tracker,
            profile,
            _today(),
            page,
            min_score=min_score,
            limit=limit,
            everything=everything,
        )
    console.print(f"Report with {count} posting(s): {page}")
    if open_:
        webbrowser.open(page.resolve().as_uri())


# ------------------------------------------------------------------------- export


@app.command()
def export(
    ctx: typer.Context,
    path: Annotated[Path, typer.Argument(help="CSV file to write.")] = Path(
        "output/applications.csv"
    ),
    filter_status: Annotated[str | None, typer.Option("--filter", help="Only this state.")] = None,
) -> None:
    """Export the tracker to CSV (opens in Excel / Google Sheets)."""
    with _tracker(ctx) as tracker:
        try:
            count = tracker.export_csv(path, status=filter_status)
        except TrackerError as exc:
            err.print(f"[red]{exc}[/red]")
            raise typer.Exit(1) from exc
    console.print(f"Exported {count} job(s) to {path}")


# ------------------------------------------------------------------------ helpers


def _print_jobs(records: list[JobRecord]) -> None:
    if not records:
        console.print("No jobs to show.")
        return
    table = Table(show_lines=False)
    table.add_column("id", justify="right")
    table.add_column("score", justify="right")
    for column in ("status", "company", "title", "location"):
        table.add_column(column)
    for r in records:
        where = r.job.location or r.job.workplace_type
        score = "-" if r.score is None else str(r.score)
        table.add_row(str(r.id), score, r.status, r.job.company, r.job.title, where)
    console.print(table)


def _print_offers(records: list[JobRecord], enough: float) -> None:
    """The best postings, each with its reason below: a column for it would be a very thin one."""
    if not records:
        console.print("No jobs to show.")
        return
    table = Table(box=None, padding=(0, 2, 1, 0), header_style="dim")
    table.add_column("score", justify="right")
    table.add_column("posting", overflow="fold")
    table.add_column("id", justify="right")
    for r in records:
        about = [r.job.company, r.job.location or r.job.workplace_type]
        about += [r.status] if r.status != "new" else []
        posting = Text.assemble((r.job.title, "bold"), f"\n{' · '.join(about)}\n",
                                (r.score_explanation or "", "dim"))  # fmt: skip
        style = "bold green" if (r.score or 0) >= enough else "bold"
        table.add_row(Text(str(r.score), style), posting, str(r.id))
    console.print(table)


def _print_detail(tracker: Tracker, job_id: int) -> None:
    r = tracker.get(job_id)
    console.print(f"[bold]#{r.id} {r.job.title} — {r.job.company}[/bold]")
    console.print(f"  {r.job.url}")
    console.print(
        f"  location: {r.job.location or '-'} · {r.job.workplace_type} · {r.job.employment_type}"
    )
    console.print(
        f"  score: {r.score if r.score is not None else '-'}  {r.score_explanation or ''}"
    )
    console.print(f"  status: [bold]{r.status}[/bold] since {r.status_changed_at}")
    if r.applied_at:
        console.print(f"  applied: {r.applied_at} · next follow-up: {r.next_followup_at or '-'}")
    if r.gone_at:
        console.print(f"  [yellow]no longer listed on its board since {r.gone_at}[/yellow]")
    if r.prepared_dir:
        console.print(f"  material: {r.prepared_dir}")
    if r.notes:
        console.print("  notes:\n    " + r.notes.replace("\n", "\n    "))
    console.print("  history:")
    for event in tracker.history(job_id):
        arrow = f"{event.from_status or '∅'} → {event.to_status}"
        console.print(f"    {event.at}  {arrow}  {event.note}")


if __name__ == "__main__":  # pragma: no cover
    app()
