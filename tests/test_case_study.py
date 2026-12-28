"""docs/CASE_STUDY.md says what the rules do: its tables are read and tried, in both languages."""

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

PAGES = {
    language: (ROOT / "docs" / name).read_text(encoding="utf-8")
    for language, name in {"en": "CASE_STUDY.md", "es": "CASE_STUDY.es.md"}.items()
}
# What the Spanish page answers. The postings are the same ones in both, word for word.
SPANISH = {
    "Posible": "Possible",
    "Pide visado": "Needs a visa",
    "Francés": "French",
    "Francés, alemán": "French, German",
    "Nada": "Nothing",
    "Sí": "Yes",
    "En remoto": "Remote",
    "Presenciales": "On site",
    "Remoto desde España": "Remote from Spain",
    "Ámsterdam": "Amsterdam",
}
TODAY = dt.date(2026, 10, 8)
PLACES = {"preferred": "Madrid", "acceptable": "Possible", "visa": "Needs a visa"}


def english(cell: str) -> str:
    return SPANISH.get(cell, cell)


def rows(section: int, language: str) -> list[tuple[str, str]]:
    """First cell and the bold part of the second one, in English and without its last mark."""
    text = re.search(rf"^## {section}\. .*?(?=^## )", PAGES[language], re.S | re.M).group()
    found = re.findall(r"^\| (.+?) \| \*\*(.+?)[.,]?\*\*.*\|$", text, re.M)
    assert found
    return [(english(first.strip("`")), english(answer)) for first, answer in found]


def table(section: int) -> list[tuple[str, str]]:
    """The rows of both pages. They are the same ones, so each is tried once."""
    return list(dict.fromkeys(rows(section, "en") + rows(section, "es")))


@pytest.mark.parametrize("section", [1, 2, 3, 4, 5])
def test_both_languages_say_the_same(section):
    assert rows(section, "es") == rows(section, "en")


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
    assert "What twelve real postings changed" in PAGES["en"]
    assert "Lo que cambiaron doce ofertas reales" in PAGES["es"]
    assert len(offers) == 12
