"""When the job happens, among all the dates that a posting has."""

from __future__ import annotations

import datetime as dt

import pytest

from jobhunt.dates import extract_periods, job_periods
from jobhunt.models import Job
from jobhunt.scoring import EXCLUDED_CAP, HARD_CAP, best_window, score_job

TODAY = dt.date(2026, 10, 7)


def said(text: str, **kw) -> list[tuple[str, str, str]]:
    return [
        (p.label, p.start.isoformat(), p.end.isoformat())
        for p in extract_periods(text, TODAY, **kw)
    ]


@pytest.mark.parametrize(
    ("text", "label", "start", "end"),
    [
        ("Summer 2027 internship", "summer 2027", "2027-06-01", "2027-09-30"),
        ("Prácticas verano de 2027", "verano 2027", "2027-06-01", "2027-09-30"),
        ("starting January 2027", "january 2027", "2027-01-01", "2027-01-31"),
        ("incorporación en junio de 2027", "junio 2027", "2027-06-01", "2027-06-30"),
        ("Off-Cycle 2027", "off-cycle 2027", "2027-01-01", "2027-12-31"),
        ("Start date: May 2027", "may 2027", "2027-05-01", "2027-05-31"),
        ("Starts July 1st, 2027", "july 2027", "2027-07-01", "2027-07-31"),
        ("Starting 1 July 2027", "july 2027", "2027-07-01", "2027-07-31"),
        ("Start date: 06/2027", "june 2027", "2027-06-01", "2027-06-30"),
        ("Start: 2027-06-15", "june 2027", "2027-06-01", "2027-06-30"),
        ("Stage à partir de juin 2027", "juin 2027", "2027-06-01", "2027-06-30"),
        ("Praktikum ab März 2027", "marz 2027", "2027-03-01", "2027-03-31"),
        ("The position starts in Q3 2027", "q3 2027", "2027-07-01", "2027-09-30"),
        ("The role is open from H1 2028", "h1 2028", "2028-01-01", "2028-06-30"),
        ("June to August 2027", "june–august 2027", "2027-06-01", "2027-08-31"),
        ("from 1 June to 31 August 2027", "june–august 2027", "2027-06-01", "2027-06-30"),
        ("between June and July 2027", "june–july 2027", "2027-06-01", "2027-07-31"),
        ("de junio a septiembre de 2027", "junio–septiembre 2027", "2027-06-01", "2027-09-30"),
        ("November to March 2027", "november 2026–march 2027", "2026-11-01", "2027-03-31"),
        # with the day, it is when it starts that counts
        ("Dates: June 7th 2027- August 13th 2027", "june–august 2027", "2027-06-01", "2027-06-30"),
        ("March 15 - September 15, 2027", "march–september 2027", "2027-03-01", "2027-03-31"),
        ("June 2027 - July 2027", "june–july 2027", "2027-06-01", "2027-07-31"),
        ("Starting January 2027 (until June 2027)", "january 2027", "2027-01-01", "2027-01-31"),
        ("Our internship programme 2027", "2027", "2027-01-01", "2027-12-31"),
        ("Our 2027 internship programme", "2027", "2027-01-01", "2027-12-31"),
        ("An internship for the course 2026/27", "2026/27", "2026-09-01", "2027-08-31"),
        ("Summer 2026 programme", "summer 2026", "2026-06-01", "2026-09-30"),
    ],
)
def test_the_dates_of_the_job(text, label, start, end):
    assert said(text) == [(label, start, end)]


@pytest.mark.parametrize(
    ("title", "label", "start", "end"),
    [
        ("2027 Summer Internship - Trading", "summer 2027", "2027-06-01", "2027-09-30"),
        ("2027 - Summer Analyst", "summer 2027", "2027-06-01", "2027-09-30"),
        ("Summer Analyst Program 2027", "summer 2027", "2027-06-01", "2027-09-30"),
        ("Data Intern (Summer '27)", "summer 2027", "2027-06-01", "2027-09-30"),
        ("2027 Off-Cycle Internship", "off-cycle 2027", "2027-01-01", "2027-12-31"),
        ("Winter Internship 2026/27", "winter 2026/27", "2026-11-01", "2027-03-31"),
        ("Winter 2027 - 12 weeks", "winter 2027", "2027-01-01", "2027-03-31"),
        ("Quant Intern 2027", "2027", "2027-01-01", "2027-12-31"),
        ("2027 Graduate Software Engineer", "2027", "2027-01-01", "2027-12-31"),
        ("Placement 2027-2028", "2027/28", "2027-09-01", "2028-08-31"),
        ("Machine Learning, June 2026", "june 2026", "2026-06-01", "2026-06-30"),
        ("Data Intern (ASAP)", "ASAP", "2026-10-07", "2026-12-06"),
    ],
)
def test_the_dates_of_a_title(title, label, start, end):
    assert said(title, title=True) == [(label, start, end)]


@pytest.mark.parametrize(
    "text",
    [
        "Start ASAP", "Start date: as soon as possible", "Immediate start", "Available immediately",
        "We are hiring ASAP.", "Incorporación inmediata", "Incorporación: lo antes posible",
    ],
)  # fmt: skip
def test_as_soon_as_possible(text):
    assert said(text) == [("ASAP", "2026-10-07", "2026-12-06")]


@pytest.mark.parametrize(
    "text",
    [
        # nobody starts at once
        "Join us and make an immediate impact from day one", "You will immediately feel at home",
        "Apply as soon as possible: we review on a rolling basis",
        # the deadline and the interviews
        "Applications close on 31 January 2027", "Deadline: 15 January 2027",
        "Interviews take place in January and February 2027",
        "Fecha límite de inscripción: 31 de enero de 2027",
        # the studies
        "You will graduate between December 2027 and June 2028", "Expected graduation: June 2028",
        "For the class of 2028", "Working towards a degree, to be finished in July 2028",
        # the company
        "Founded in June 2015, we have offices in five cities", "Series B closed in March 2026",
        "In March 2026 we opened an office in Madrid", "Desde enero de 2020 trabajamos en remoto",
        "Revenue grew by 40 % in Q2 2026",
        # when it ends
        "It lasts six months, until June 2027", "Contrato hasta el 30 de junio de 2027",
        # not dates
        "We may hire engineers. Founded by 20 people.", "Start on 01/06/2027 or 06/01/2027",
    ],
)  # fmt: skip
def test_dates_about_something_else(text):
    assert said(text) == []


@pytest.mark.parametrize(
    ("text", "labels"),
    [
        ("Apply before January 2027. The internship starts in June 2027.", ["june 2027"]),
        ("It starts in June 2027, for students graduating in 2028", ["june 2027"]),
        ("Students who graduate in May 2028 may join us in June 2027", ["june 2027"]),
        ("Start in January 2027 or in June 2027", ["january 2027", "june 2027"]),
        ("It starts in January or July 2027", ["january 2027", "july 2027"]),
        ("Empieza en noviembre o enero de 2027", ["noviembre 2026", "enero 2027"]),
    ],
)
def test_the_closest_word_decides(text, labels):
    assert [p.label for p in extract_periods(text, TODAY)] == labels


# ------------------------------------------------------------------- what it is for


def posting(title: str, description: str = "Python, statistics and SQL.", **kw) -> Job:
    fields = {
        "location": "Madrid, Spain", "locations": ["Madrid, Spain"], "workplace_type": "onsite",
        "employment_type": "internship", "sector": "fintech", "description": description, **kw,
    }  # fmt: skip
    return Job("greenhouse", "1", "Co", "co", title, "u", **fields)


@pytest.mark.parametrize(
    "extra",
    [
        "Applications close on 31 January 2027.",
        "You will graduate in June 2028.",
        "Founded in June 2015, we work for half of Europe.",
        "You will make an immediate impact.",
        "We are the leader in the German market.",
        "With over 20 years of experience in payments.",
    ],
)
def test_a_sentence_about_something_else_takes_no_points(extra, profile):
    """The deadline of January was read as the start: in January this candidate can only work
    from home, so a good internship in Madrid was left out of the list."""
    plain = score_job(posting("Data Science Intern"), profile, TODAY)
    more = score_job(
        posting("Data Science Intern", f"Python, statistics and SQL. {extra}"), profile, TODAY
    )
    assert plain.score > HARD_CAP and not more.caps
    assert (more.score, more.notes["dates"]) == (plain.score, "dates not stated")


def test_a_past_season_goes_out_whatever_the_order(profile):
    for title in ("Data Intern - Summer 2026", "2026 Summer Data Intern", "Summer Internship 2026"):
        result = score_job(posting(title), profile, TODAY)
        assert result.score <= EXCLUDED_CAP and "summer 2026 already past" in result.explanation


def test_the_window_that_the_letter_talks_about(profile):
    job = posting("2027 Summer Data Intern", "Applications close on 31 January 2027.")
    assert [p.label for p in job_periods(job, TODAY)] == ["summer 2027"]
    window = best_window(job, profile, TODAY)
    assert window.start <= dt.date(2027, 7, 1) <= window.end and not window.remote_only
