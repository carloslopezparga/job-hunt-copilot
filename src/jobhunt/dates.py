"""When a job happens, as told by its posting: "Summer 2027", "2027 Off-Cycle", "June to August
2027", "1 de julio de 2027", "ASAP"...

A posting is full of dates that are about something else (the deadline, the interviews, the
graduation, the history of the company). Reading one of those as the start date hides a good
offer, so what each date is about is decided by the words around it.
"""

from __future__ import annotations

import calendar
import datetime as dt
import re
from collections.abc import Iterator
from dataclasses import dataclass

from jobhunt.models import Job
from jobhunt.textutils import fold

_MONTHS = {
    **{fold(calendar.month_name[i]): i for i in range(1, 13)},
    **{fold(calendar.month_abbr[i]): i for i in range(1, 13)},
    "enero": 1,
    "febrero": 2,
    "marzo": 3,
    "abril": 4,
    "mayo": 5,
    "junio": 6,
    "julio": 7,
    "agosto": 8,
    "septiembre": 9,
    "setiembre": 9,
    "octubre": 10,
    "noviembre": 11,
    "diciembre": 12,
    # postings in French and in German
    "janvier": 1, "fevrier": 2, "mars": 3, "avril": 4, "mai": 5, "juin": 6, "juillet": 7,
    "aout": 8, "septembre": 9, "octobre": 10, "novembre": 11, "decembre": 12,
    "januar": 1, "februar": 2, "marz": 3, "juni": 6, "juli": 7, "oktober": 10, "dezember": 12,
}  # fmt: skip
_MONTHS.pop("", None)
_MONTHS.pop("may", None)  # avoid matching the verb "may"; "may 2027" is handled below
_MONTH_RE = "|".join(sorted(map(re.escape, [*_MONTHS, "may"]), key=len, reverse=True))

_SEASONS = {
    "spring": (3, 5),
    "primavera": (3, 5),
    "summer": (6, 9),
    "verano": (6, 9),
    "fall": (9, 12),
    "autumn": (9, 12),
    "otono": (9, 12),
    "winter": (1, 3),
    "invierno": (1, 3),
    "printemps": (3, 5), "ete": (6, 9), "automne": (9, 12), "hiver": (1, 3),
    "fruhjahr": (3, 5), "sommer": (6, 9), "herbst": (9, 12),
}  # fmt: skip
_SEASON_RE = "|".join(_SEASONS)


@dataclass(frozen=True)
class Period:
    """When a job can be started: any day of "summer 2027", and June if it is "from 7 June to 27
    August 2027"."""

    start: dt.date
    end: dt.date
    label: str


def _full_year(year: str) -> int:
    return int(year) if len(year) == 4 else 2000 + int(year)


def _month(name: str) -> int:
    return 5 if name == "may" else _MONTHS[name]


def _month_end(year: int, month: int) -> dt.date:
    return dt.date(year, month, calendar.monthrange(year, month)[1])


def _whole_month(name: str, year: int) -> Period:
    month = _month(name)
    return Period(dt.date(year, month, 1), _month_end(year, month), f"{name} {year}")


def _season(name: str, year: int) -> Period:
    first, last = _SEASONS[name]
    return Period(dt.date(year, first, 1), _month_end(year, last), f"{name} {year}")


def _whole_year(year: int, label: str) -> Period:
    return Period(dt.date(year, 1, 1), dt.date(year, 12, 31), label)


def _stretch(first: str, begins: int, last: str, year: int, exact: bool) -> Period:
    """From one month to another. With the day in which it starts, that is when it is: a job from
    15 March to September cannot be started in June."""
    start = dt.date(begins, _month(first), 1)
    end = _month_end(begins, _month(first)) if exact else _month_end(year, _month(last))
    label = f"{first}–{last} {year}" if begins == year else f"{first} {begins}–{last} {year}"
    return Period(start, end, label)


_DAY = r"\d{1,2}(?:st|nd|rd|th|er)?"
_OF = r"(?:de\s+|del\s+|of\s+)?"
_YEAR = r"(?:(20\d\d)|['’](\d\d))"
_TO = r"(?:-|–|—|to|through|until|till|a|al|hasta|bis|au)"  # from one month to another
_OR = r"(?:/|,|&|and|or|y|o|und|oder|et|ou)"  # one or the other
_GAP = r"[\s,:|/–—-]{1,3}"  # after a year that goes first: "2027 Summer", "2027 - Off-cycle"
_NAME = (  # what goes between a season and its year: "Summer Analyst Program 2027"
    r"(?:\W+(?:intern\w*|analysts?|associates?|trainee\w*|program\w*|placements?|students?|"
    r"school|insight|week|work|jobs?|practicas|beca\w*)){1,3}\W+"
)
_SEASON_YEAR = re.compile(
    rf"\b({_SEASON_RE})(?:\s*{_OF}|{_NAME}){_YEAR}(?:\s*[/–-]\s*(?:20)?(\d\d))?\b"
)
_YEAR_SEASON = re.compile(rf"\b(20\d\d){_GAP}({_SEASON_RE})\b")
# "7 June", "June 7th" or "June"
_DATE = rf"(?:({_DAY})\s+{_OF})?({_MONTH_RE})\.?\s*(?:({_DAY}),?\s*)?"
# "June to August 2027", "15 March - 15 September 2027", "May or June 2027"
_MONTHS_YEAR = re.compile(
    rf"\b(?:(between|entre)\s+)?{_DATE}(?:({_TO})|{_OR})\s*{_DATE}{_OF}(20\d\d)\b"
)
# "June 7th, 2027 - August 13th, 2027", "de noviembre de 2026 a mayo de 2027"
_YEAR_TO_YEAR = re.compile(rf"\b{_DATE}{_OF}(20\d\d)\s*{_TO}\s*{_DATE}{_OF}(20\d\d)\b")
_MONTH_YEAR = re.compile(  # "June 2027", "June 1st, 2027", "1 de junio de 2027"
    rf"\b({_MONTH_RE})\.?\s*(?:{_DAY},?\s+)?{_OF}{_YEAR}\b"
)
_MONTH_NUMBER = (
    re.compile(  # "06/2027", "2027-06", "2027-06-01"; 01/06/2027 is one month or another
        r"(?<![\d/])(?:(0?[1-9]|1[0-2])/(20\d\d)|(20\d\d)-(0[1-9]|1[0-2])(?:-\d\d)?)(?![\d/])"
    )
)
_QUARTER = re.compile(r"\b(?:q([1-4])|h([12]))\s*[/-]?\s*(20\d\d)\b")
_OFF_CYCLE = re.compile(
    rf"\boff[\s-]?cycle\s*(?:internship\s*)?(?:\(?\s*)?(20\d\d)\b|\b(20\d\d){_GAP}off[\s-]?cycle\b"
)
_COURSE = re.compile(r"\b(20\d\d)\s*[/–-]\s*(?:20)?(\d\d)\b")
_ANY_YEAR = re.compile(r"\b(20\d\d)\b")
_INTERN_YEAR = re.compile(
    r"\b(?:intern\w*|placement)\D{0,20}(20\d\d)\b|\b(20\d\d)\D{0,12}\b(?:intern\w*|placement)"
)

_START = (
    r"(?:start\w*|begin\w*|join\w*|availab\w*|commenc\w*|hir(?:e|ing)|"
    r"incorpora\w*|comienzo|inicio|empe\w+|empie\w+)"
)
_SOON = re.compile(  # and not "an immediate impact" or "apply as soon as possible"
    rf"\b{_START}\b[^.\n]{{0,30}}\b(?:asap|as soon as possible|lo antes posible)\b"
    rf"|\basap\s+{_START}|\b{_START}\s+immediately\b|\bimmediate(?:ly)?\s+{_START}"
    r"|\b(?:incorporacion|disponibilidad)\s+inmediata\b"
)

# What a date is about is told by the closest of these words in its sentence: the last one before
# it or, if there is none, the first one just after it.
_ABOUT = re.compile(
    r"\b(?:(?P<other>appl(?:y|ications?|ying)|deadlines?|clos(?:e|es|ed|ing)|interviews?|"
    r"assessments?|graduat\w*|graduacion|degrees?|class of|founded|since|launched|raised|funding|"
    r"series [a-h]|posted|updated|fecha limite|plazo|inscripci\w*|solicitud\w*|entrevistas?|"
    rf"titulacion|fundad\w*)|(?P<job>{_START}|intern\w*|placement|program\w*|positions?|roles?|"
    r"contract\w*|duration|duracion|practicas|beca\w*))\b"
)
# "Starts in January, six months (until June 2027)": when it ends does not say when it starts.
_UNTIL = re.compile(
    r"\b(?:until|till|through|hasta|bis|jusqu'(?:au|a|en)|ends?|ending|end date|finaliza|fin)\W+"
    rf"(?:(?:in|on|at|en|el|the|end|of|late|early|mid|finales|de)\W+)*(?:{_DAY}\W+)?{_OF}$"
)
_ABOUT_IN_TITLE = re.compile(r"\b(?P<other>class of|graduating|graduation)\b")
_SENTENCE_END = re.compile(r"[.\n;•!?](?:\s|$)|\n")


def _about(text: str, start: int, end: int, words: re.Pattern[str]) -> str:
    """What the date at start:end is about: 'job', 'other', or '' if nothing tells."""
    first = max((m.end() for m in _SENTENCE_END.finditer(text, 0, start)), default=0)
    before = [m.lastgroup for m in words.finditer(text[first:start])]
    if before:
        return before[-1] or ""
    stop = _SENTENCE_END.search(text, end)
    after = words.search(text[end : min(end + 25, stop.start() if stop else len(text))])
    return (after.lastgroup or "") if after else ""


_YEAR_SIGN = re.compile(r"20\d\d|['’]\d\d")


def _around_years(text: str) -> list[tuple[int, int]]:
    """The stretches of a text that can hold a date: a posting is long, and its years are few."""
    spans: list[tuple[int, int]] = []
    for m in _YEAR_SIGN.finditer(text):
        start, end = max(0, m.start() - 120), min(len(text), m.end() + 60)
        if spans and start <= spans[-1][1]:
            spans[-1] = (spans[-1][0], end)
        else:
            spans.append((start, end))
    return spans


def extract_periods(text: str, today: dt.date, *, title: bool = False) -> list[Period]:
    """The periods in which the job can be started, in the order in which the text gives them.

    Dates about something else are left out, and a past one counts only if it is plainly the one
    of the job. In a ``title`` every date is the one of the job, and a year alone is enough.
    """
    t = fold(text)
    found: list[tuple[int, Period]] = []
    used: list[tuple[int, int]] = []
    near = _around_years(t)

    def each(pattern: re.Pattern[str]) -> Iterator[re.Match[str]]:
        return (m for start, end in near for m in pattern.finditer(t, start, end))

    def add(m: re.Match[str], *periods: Period, sure: bool = True) -> None:
        if any(m.start() < b and a < m.end() for a, b in used):
            return  # these words have already given a period
        used.append(m.span())
        about = _about(t, *m.span(), _ABOUT_IN_TITLE if title else _ABOUT)
        if about == "other" or not (sure or title or about == "job"):
            return
        if _UNTIL.search(t, max(0, m.start() - 40), m.start()):
            return
        found.extend((m.start(), p) for p in periods if p.end >= today or title or about == "job")

    for m in each(_SEASON_YEAR):
        name, year = m.group(1), _full_year(m.group(2) or m.group(3))
        if _SEASONS[name][0] == 1 and m.group(4) == f"{(year + 1) % 100:02}":  # "Winter 2026/27"
            start, end = dt.date(year, 11, 1), _month_end(year + 1, _SEASONS[name][1])
            add(m, Period(start, end, f"{name} {year}/{m.group(4)}"))
        else:
            add(m, _season(name, year))
    for m in each(_YEAR_SEASON):
        add(m, _season(m.group(2), int(m.group(1))))
    for m in each(_YEAR_TO_YEAR):
        day, first, day_after, begins, _, last, _, year = m.groups()
        add(m, _stretch(first, int(begins), last, int(year), bool(day or day_after)))
    for m in each(_MONTHS_YEAR):
        between, day, first, day_after, to, _, last, _, year = m.groups()
        begins = int(year) - (_month(first) > _month(last))  # "November to March 2027"
        if between or to:
            add(m, _stretch(first, begins, last, int(year), bool(day or day_after)))
        else:
            add(m, _whole_month(first, begins), _whole_month(last, int(year)))
    for m in each(_MONTH_YEAR):
        add(m, _whole_month(m.group(1), _full_year(m.group(2) or m.group(3))))
    for m in each(_MONTH_NUMBER):
        name = calendar.month_name[int(m.group(1) or m.group(4))].lower()
        add(m, _whole_month(name, int(m.group(2) or m.group(3))))
    for m in each(_QUARTER):  # not sure: it could be the one of some results
        size, n = (3, int(m.group(1))) if m.group(1) else (6, int(m.group(2)))
        start, year = size * (n - 1) + 1, int(m.group(3))
        label = f"{m.group(0)[:2]} {year}"
        add(m, Period(dt.date(year, start, 1), _month_end(year, size * n), label), sure=False)
    for m in each(_OFF_CYCLE):
        year = int(m.group(1) or m.group(2))
        add(m, _whole_year(year, f"off-cycle {year}"))
    if _SOON.search(t) or (title and re.search(r"\basap\b", t)):
        found.append((len(t), Period(today, today + dt.timedelta(days=60), "ASAP")))

    if not found:  # a year alone: "Quant Intern 2027", "Internship Programme 2026/27"
        for m in each(_COURSE):
            year = int(m.group(1))
            if int(m.group(2)) == (year + 1) % 100:
                start, end = dt.date(year, 9, 1), dt.date(year + 1, 8, 31)
                add(m, Period(start, end, f"{year}/{m.group(2)}"), sure=False)
        for m in each(_ANY_YEAR if title else _INTERN_YEAR):
            year = int(next(g for g in m.groups() if g))
            add(m, _whole_year(year, str(year)))
    return [period for _, period in sorted(found, key=lambda pair: pair[0])]


def job_periods(job: Job, today: dt.date) -> list[Period]:
    """The periods of a posting: every one in its title, and the ones of the job in the rest."""
    return [
        *extract_periods(job.title, today, title=True),
        *extract_periods(job.description, today),
    ]
