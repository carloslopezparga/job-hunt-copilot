"""docs/CASE_STUDY.md says what the rules do: its tables are read and tried, in both languages."""

from __future__ import annotations

import dataclasses
import datetime as dt
import json
import re

import pytest

from jobhunt.dates import Period, extract_periods
from jobhunt.languages import language_groups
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
    "Inglés": "English",
    "Inglés, danés": "English, Danish",
    "Francés": "French",
    "Francés, alemán": "French, German",
    "Francés o español o alemán": "French or Spanish or German",
    "Nada": "Nothing",
    "Sí": "Yes",
    "En remoto": "Remote",
    "Presenciales": "On site",
    "Remoto desde España": "Remote from Spain",
    "Ámsterdam": "Amsterdam",
    "De junio a septiembre de 2027": "June to September 2027",
    "De junio a septiembre de 2026": "June to September 2026",
    "Enero de 2027": "January 2027",
    "Enero de 2027 o julio de 2027": "January 2027 or July 2027",
    "No lo dice": "It does not say",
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


@pytest.mark.parametrize("section", [1, 2, 3, 4, 5, 6])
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
    asked = language_groups(text, title=text.startswith("Sales Intern"))
    assert (", ".join(" or ".join(group) for group in asked) or "Nothing") == answer


@pytest.mark.parametrize(("title", "answer"), table(3))
def test_titles(title, answer):
    assert ("Yes" if find_roles(title, ["software engineer"]) else "No") == answer


def in_words(period: Period) -> str:
    first, last = f"{period.start:%B}", f"{period.end:%B %Y}"
    return last if period.start.month == period.end.month else f"{first} to {last}"


@pytest.mark.parametrize(("text", "answer"), table(4))
def test_dates(text, answer):
    said = " or ".join(in_words(p) for p in extract_periods(text, TODAY))
    assert (said or "It does not say") == answer


@pytest.mark.parametrize("language", ["en", "es"])
def test_the_deadline_takes_no_points(language, profile):
    sentence, score = "Applications close on 31 January 2027", "**89.**"
    assert score in PAGES[language] and f"`{sentence}`," in PAGES[language]
    for more in ("", f" {sentence}.", " You will make an immediate impact."):
        job = Job("greenhouse", "1", "Co", "co", "Data Science Intern", "u", sector="fintech",
                  location="Madrid, Spain", workplace_type="onsite", employment_type="internship",
                  description=f"Python, statistics and SQL.{more}")  # fmt: skip
        assert score_job(job, profile, TODAY).score == 89


@pytest.mark.parametrize(("place", "answer"), table(5))
def test_the_internship_that_starts_in_february(place, answer, offers, profile):
    job = dataclasses.replace(
        offers["datadog_swe_intern_madrid"],
        workplace_type={"Remote": "remote", "On site": "onsite"}[place],
    )
    assert score_job(job, profile, TODAY).score == int(answer)


@pytest.mark.parametrize(("place", "answer"), table(6))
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


@pytest.mark.parametrize("language", ["en", "es"])
def test_the_places_that_looked_possible(language, profile):
    """The table of section 7 has the title or the places first, and all of them need a visa."""
    said = re.search(r"^## 7\. .*?(?=^## )", PAGES[language], re.S | re.M).group()
    cells = [row.split(" | ")[0] for row in re.findall(r"^\| (`.+) \|$", said, re.M)]
    assert len(cells) == 3
    for cell in cells:
        first, *others = re.findall(r"`(.+?)`", cell)
        title, places = "Intern", [first, *others]
        if first.startswith("Intern"):
            title, places = first, ["Montreal", "London", "Singapore", "Warsaw"]
        job = Job("greenhouse", "1", "Co", "co", title, "u", location=places[0], locations=places)
        assert assess_location(job, profile).tier == "visa", cell


def test_the_number_of_real_postings(offers):
    assert "What twelve real postings changed" in PAGES["en"]
    assert "Lo que cambiaron doce ofertas reales" in PAGES["es"]
    assert len(offers) == 12
