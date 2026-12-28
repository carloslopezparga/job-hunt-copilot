"""docs/CASE_STUDY.md says what the rules do: every line of its tables is read and tried."""

from __future__ import annotations

import dataclasses
import datetime as dt
import json
import re

import pytest

from jobhunt.languages import required_languages
from jobhunt.models import Job
from jobhunt.scoring import assess_location, score_job
from jobhunt.textutils import find_roles
from tests.conftest import FIXTURES, ROOT

PAGE = (ROOT / "docs" / "CASE_STUDY.md").read_text(encoding="utf-8")
TODAY = dt.date(2026, 10, 8)
PLACES = {"preferred": "Madrid", "acceptable": "Possible", "visa": "Needs a visa"}


def table(section: int) -> list[tuple[str, str]]:
    """First cell and the bold part of the second one, without its full stop or comma."""
    text = re.search(rf"^## {section}\. .*?(?=^## )", PAGE, re.S | re.M).group()
    rows = re.findall(r"^\| (.+?) \| \*\*(.+?)[.,]?\*\*.*\|$", text, re.M)
    assert rows
    return [(first.strip("`"), answer) for first, answer in rows]


@pytest.fixture(scope="module")
def offers() -> dict[str, Job]:
    raw = json.loads((FIXTURES / "real_offers.json").read_text(encoding="utf-8"))["offers"]
    return {name: Job.from_dict(data) for name, data in raw.items()}


@pytest.mark.parametrize(("place", "answer"), table(1))
def test_places(place, answer, profile):
    job = Job("greenhouse", "1", "Co", "co", "Intern", "u", location=place, locations=[place])
    assert PLACES[assess_location(job, profile).tier] == answer


@pytest.mark.parametrize(("text", "answer"), table(2))
def test_languages(text, answer):
    assert (", ".join(required_languages(text)) or "Nothing") == answer


@pytest.mark.parametrize(("title", "answer"), table(3))
def test_titles(title, answer):
    assert ("Yes" if find_roles(title, ["software engineer"]) else "No") == answer


@pytest.mark.parametrize(("place", "answer"), table(4))
def test_the_internship_that_starts_in_february(place, answer, offers, profile):
    job = dataclasses.replace(
        offers["datadog_swe_intern_madrid"],
        workplace_type={"Remote": "remote", "On site": "onsite"}[place],
    )
    assert score_job(job, profile, TODAY).score == int(answer)


@pytest.mark.parametrize(("place", "answer"), table(5))
def test_the_same_internship_in_four_places(place, answer, offers, profile):
    where = {
        "Madrid": "Madrid, Spain",
        "Barcelona": "Barcelona, Spain",
        "Remote from Spain": "Remote - Spain",
        "Amsterdam": "Amsterdam, Netherlands",
    }[place]
    job = dataclasses.replace(
        offers["imc_macro_analyst_intern_amsterdam"], location=where, locations=[where]
    )
    assert score_job(job, profile, TODAY).score == int(answer)


def test_the_number_of_real_postings(offers):
    assert "What twelve real postings changed" in PAGE
    assert len(offers) == 12
