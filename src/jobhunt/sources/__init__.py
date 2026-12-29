"""Job-board connectors and discovery orchestration."""

from __future__ import annotations

import threading
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from pathlib import Path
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
    "GreenhouseSource",
    "HttpFetcher",
    "JobSource",
    "LeverSource",
    "SourceError",
    "discover",
    "load_companies",
    "read_boards",
]


def load_companies(path: str | Path) -> list[Company]:
    data = yaml.safe_load(Path(path).read_text(encoding="utf-8")) or {}
    entries = data.get("companies", data) if isinstance(data, dict) else data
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
