"""Job-board connectors and discovery orchestration."""

from __future__ import annotations

import threading
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit

import yaml

from jobhunt.models import Company, Job
from jobhunt.profile import SECTORS
from jobhunt.sources.ashby import AshbySource
from jobhunt.sources.base import (
    Fetcher,
    FixtureFetcher,
    HttpFetcher,
    JobSource,
    SourceError,
)
from jobhunt.sources.greenhouse import GreenhouseSource
from jobhunt.sources.lever import LeverSource

SOURCES: dict[str, type[JobSource]] = {
    cls.name: cls for cls in (GreenhouseSource, LeverSource, AshbySource)
}

__all__ = [
    "SOURCES",
    "AshbySource",
    "DiscoveryResult",
    "Fetcher",
    "FixtureFetcher",
    "Following",
    "GreenhouseSource",
    "HttpFetcher",
    "JobSource",
    "LeverSource",
    "SourceError",
    "discover",
    "follow",
    "load_companies",
    "own_list",
    "read_boards",
]


def _read(path: Path) -> Any:
    try:
        return yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    except yaml.YAMLError as exc:
        raise ValueError(f"{path} is not valid YAML: {exc}") from exc
    except UnicodeDecodeError as exc:
        raise ValueError(
            f"{path} is not in UTF-8. Save it again with that encoding "
            "(in Notepad: Save as, Encoding)."
        ) from exc


def load_companies(path: str | Path) -> list[Company]:
    """The companies of one file."""
    data = _read(Path(path))
    return _companies(data.get("companies", data) if isinstance(data, dict) else data, path)


def _companies(entries: Any, path: str | Path) -> list[Company]:
    if not isinstance(entries, list):
        raise ValueError(f"{path}: expected a 'companies' list")
    companies: list[Company] = []
    for i, raw in enumerate(entries):
        try:
            company = Company(
                name=str(raw["name"]),
                ats=str(raw["ats"]).lower(),
                slug=str(raw["slug"]),
                sector=str(raw["sector"]),
                region=str(raw.get("region") or ""),
                notes=str(raw.get("notes") or ""),
            )
        except (KeyError, TypeError) as exc:
            raise ValueError(f"{path}: entry {i} needs name, ats, slug and sector") from exc
        if company.ats not in SOURCES:
            raise ValueError(f"{path}: {company.name}: unknown ats '{company.ats}'")
        if company.sector not in SECTORS:
            raise ValueError(f"{path}: {company.name}: unknown sector '{company.sector}'")
        companies.append(company)
    return companies


@dataclass
class Following:
    """The companies that are read: the shared list, plus yours, minus the ones you leave out."""

    companies: list[Company]
    own: int = 0
    left_out: int = 0
    nobody: list[str] = field(default_factory=list)  # left out by a name that no company has


def own_list(path: str | Path) -> Path:
    """Your companies, next to the shared list. Git ignores it, so updating never touches it."""
    path = Path(path)
    return path.with_name(f"{path.stem}.mine{path.suffix}")


def follow(path: str | Path) -> Following:
    """The shared list with your own over it: ``companies`` of yours, and ``skip``, with the names
    or slugs of the shared ones that you do not want."""
    shared, mine = load_companies(path), own_list(path)
    if not mine.exists():
        return Following(shared)
    data = _read(mine)
    if not isinstance(data, dict) or not isinstance(data.get("skip") or [], list):
        raise ValueError(f"{mine}: expected a 'companies' list, a 'skip' list or both")
    own = _companies(data.get("companies") or [], mine)
    skip = [str(name) for name in data.get("skip") or []]
    out = {name.lower() for name in skip}
    kept = [c for c in shared if not out & {c.name.lower(), c.slug.lower()}]
    known = {name.lower() for c in shared for name in (c.name, c.slug)}
    boards = {(c.ats, c.slug.lower()): c for c in [*kept, *own]}  # yours wins: another sector, say
    return Following(
        list(boards.values()),
        own=len(own),
        left_out=len(shared) - len(kept),
        nobody=[name for name in skip if name.lower() not in known],
    )


@dataclass
class DiscoveryResult:
    jobs: list[Job] = field(default_factory=list)
    errors: dict[str, str] = field(default_factory=dict)  # company name -> error
    counts: dict[str, int] = field(default_factory=dict)  # company name -> jobs found


def read_boards(
    companies: list[Company],
    fetcher: Fetcher,
    on_board: Callable[[Company], None] = lambda company: None,
) -> list[list[Job] | SourceError]:
    """What each board answers: its postings, or why they could not be read.

    Each provider has its own queue, so that none gets two requests at a time and nobody waits
    for the others. ``on_board`` is told of every board that is done.
    """
    answers: dict[int, list[Job] | SourceError] = {}
    queues: dict[str, list[tuple[int, Company]]] = {}
    for i, company in enumerate(companies):
        host = urlsplit(SOURCES[company.ats](fetcher).board_url(company)).netloc
        queues.setdefault(host, []).append((i, company))
    stop = threading.Event()

    def read(queue: list[tuple[int, Company]]) -> None:
        for i, company in queue:
            if stop.is_set():
                return
            try:
                answers[i] = SOURCES[company.ats](fetcher).fetch(company)
            except SourceError as exc:
                answers[i] = exc
            on_board(company)

    with ThreadPoolExecutor(max_workers=max(1, len(queues))) as pool:
        try:
            for done in [pool.submit(read, queue) for queue in queues.values()]:
                done.result()
        except BaseException:  # Ctrl+C: what is being read ends, and no more
            stop.set()
            raise
    return [answers[i] for i in range(len(companies))]


def discover(
    companies: list[Company],
    fetcher: Fetcher,
    on_board: Callable[[Company], None] = lambda company: None,
) -> DiscoveryResult:
    """Fetch every company's board. One failing board never aborts the run."""
    result = DiscoveryResult()
    for company, answer in zip(companies, read_boards(companies, fetcher, on_board), strict=True):
        if isinstance(answer, SourceError):
            result.errors[company.name] = str(answer)
        else:
            result.counts[company.name] = len(answer)
            result.jobs.extend(answer)
    return result
