"""Understand job locations: split multi-location strings, detect remote/hybrid,
resolve cities/countries/regions, decide whether a visa is needed, and rank a job
into the candidate's location tiers.

Tiers, best first:
    preferred   matches ``preferences.locations.preferred`` (e.g. Madrid)
    acceptable  matches ``preferences.locations.acceptable`` (e.g. Spain, Remote - EU, EU)
    other       somewhere else the candidate may legally work (or unknown places)
    avoided     only places listed in ``preferences.locations.avoid``
    visa        every listed place needs a work permit the candidate does not hold
    unknown     the posting gives no location at all

A job that lists several places is ranked by the best place it offers, except that a
posting with more than ``MANY_PLACES`` places is not "Madrid" just because Madrid is one of
them: its preferred hit is demoted to the next tier. What does not count as a way in:

    a word that is not a place    "Hybrid; Austin, TX" is Austin
    a bare "Remote"               "Remote; New York; Seattle" is remote from the United States
    the other offices             "Intern - London", in London, Montreal and Warsaw, is London
    a name we do not know         "Oakville; Atlanta, GA" needs a visa as Atlanta does

On top of the tiers, every job gets a *level* that orders the candidate's priorities:
    home      the preferred city (Madrid)
    country   the rest of the home country (Spain), on site
    remote    remote from the home country or anywhere the candidate can work
    abroad    on site elsewhere in the EU/EEA/CH (no visa)
    other     anywhere else the candidate may work
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field, replace

from jobhunt.gazetteer import (
    ABBREVIATIONS,
    CITIES,
    CODES_AT_THE_END,
    CODES_AT_THE_START,
    COUNTRIES,
    FREE_MOVEMENT,
    REGIONS,
    STATES,
)
from jobhunt.models import Job
from jobhunt.textutils import fold

REMOTE_TERMS = [
    "remote", "remoto", "remota", "teletrabajo", "work from home", "wfh",
    "fully distributed", "distributed", "anywhere", "home based", "home-based", "virtual",
]  # fmt: skip
HYBRID_TERMS = ["hybrid", "hibrido", "hibrida", "flexible"]
# What some boards write where the place goes: how the work is done, or nothing at all.
_NOT_A_PLACE = re.compile(
    r"hybrid|hibrid[oa]|flexible|in[\s-]?office|in[\s-]?person|on[\s-]?site|presencial|"
    r"n/?a|none|tb[acd]|locations?|office|"
    r"(?:all|any|multiple|various|several|other)(?: shift)?(?: locations?| offices?)?"
)

_SEGMENT_SPLIT = re.compile(r"\s*(?:;|\||\n|\s/\s|\s+or\s+|\s+o\s+)\s*")


def _alternation(keys) -> re.Pattern[str]:  # noqa: ANN001
    ordered = sorted(keys, key=len, reverse=True)
    return re.compile(r"(?<![\w])(" + "|".join(re.escape(k) for k in ordered) + r")(?![\w])")


_COUNTRY_RE = _alternation(COUNTRIES)
_CITY_RE = _alternation(CITIES)
_REGION_RE = _alternation(REGIONS)
_STATE_RE = _alternation(STATES)
_ABBR_RE = re.compile(
    r"(?<![\w.])(" + "|".join(re.escape(k) for k in sorted(ABBREVIATIONS, key=len, reverse=True))
    + r")(?![\w])"
)  # fmt: skip
_CODE_FIRST = re.compile(r"([A-Z]{2})\s*[-–_]\s*\S")  # "DE-Berlin", "PL-Warsaw-Lixa C"
_CODE_LAST = re.compile(r",\s*([A-Z]{2})\W*$")  # "Pontevedra, ES"
_NOT_THERE = re.compile(r"\bnon[\s-]?(?:eu|europe\w*)\b|\boutside (?:of )?(?:the )?(?:eu|europe)\b")
_REMOTE_RE = _alternation(REMOTE_TERMS)
_HYBRID_RE = _alternation(HYBRID_TERMS)


# ------------------------------------------------------------------------- places


@dataclass(frozen=True)
class Place:
    raw: str
    country: str | None = None  # ISO code
    region: str | None = None  # key of REGIONS
    cities: frozenset[str] = field(default_factory=frozenset)
    remote: bool = False
    hybrid: bool = False
    within: frozenset[str] = field(default_factory=frozenset)  # a bare "Remote": from where

    @property
    def is_known(self) -> bool:
        return bool(self.country or self.region or self.cities)

    def countries(self) -> set[str]:
        if self.country:
            return {self.country}
        if self.region:
            return set(REGIONS[self.region])
        return set(self.within)

    def needs_visa(self, authorized: set[str]) -> bool | None:
        """True if the candidate cannot work here, False if they can, None if unknown."""
        where = self.countries()
        if not where:
            return None
        if "*" in where:
            return False
        return not (where & authorized)


def authorized_countries(work_authorization: list[str]) -> set[str]:
    allowed: set[str] = set()
    for item in work_authorization:
        code = item.strip().upper()
        if code == "EU":
            allowed |= FREE_MOVEMENT
        elif code == "UK":
            allowed.add("GB")
        elif code:
            allowed.add(code)
    return allowed


def _analyze(segment: str) -> list[Place]:
    text = _NOT_THERE.sub(" ", fold(segment))
    remote = bool(_REMOTE_RE.search(text))
    hybrid = not remote and bool(_HYBRID_RE.search(text))
    states = [STATES[m.group(1)] for m in _STATE_RE.finditer(text)]
    names = _STATE_RE.sub(" ", text) if states else text  # there is no Mexico in New Mexico
    cities = [m.group(1) for m in _CITY_RE.finditer(names)]
    countries = [COUNTRIES[m.group(1)] for m in _COUNTRY_RE.finditer(names)] + states
    city_countries = {CITIES[c] for c in cities}
    for m in _ABBR_RE.finditer(segment):
        abbr = m.group(1)
        # "Toronto, ON, CA" / "Tel Aviv, IL" / "Ontario, CA": a 2-letter code that is the ISO code
        # of what comes with it is that country, not a US state.
        if len(abbr) == 2 and abbr in city_countries | set(states):
            continue
        countries.append(ABBREVIATIONS[abbr])
    if not countries:
        first, last = _CODE_FIRST.match(segment), _CODE_LAST.search(segment)
        if last and last.group(1) in CODES_AT_THE_END:
            countries.append(last.group(1))
        elif first and first.group(1) in CODES_AT_THE_START:
            countries.append(first.group(1))
    region = next((m.group(1) for m in _REGION_RE.finditer(text)), None)

    distinct = list(dict.fromkeys(countries))
    if len(city_countries) > 1:
        # Cities of several countries are a list, whatever comes with them: "Madrid, London",
        # "Madrid, Spain, London, UK" and "London, Madrid, Hong Kong", where the last one is a
        # country of its own and not where the others are.
        return [
            Place(c.title(), CITIES[c], None, frozenset({c}), remote, hybrid)
            for c in dict.fromkeys(cities)
        ] + [
            Place(segment, code, None, frozenset(), remote, hybrid)
            for code in distinct
            if code not in city_countries
        ]
    if len(distinct) > 1:  # "Spain, Portugal"
        return [
            Place(segment, code, None, frozenset(c for c in cities if CITIES[c] == code),
                  remote, hybrid)
            for code in distinct
        ]  # fmt: skip
    if distinct:  # the qualifier wins over the city ("Cambridge, MA" -> US)
        return [Place(segment, distinct[0], None, frozenset(cities), remote, hybrid)]
    if cities:
        return [Place(segment, CITIES[cities[0]], None, frozenset(cities), remote, hybrid)]
    if region:
        return [Place(segment, None, region, frozenset(), remote, hybrid)]
    return [Place(segment, None, None, frozenset(), remote, hybrid)]


def parse_places(texts: list[str]) -> list[Place]:
    """Split and resolve location strings such as 'Madrid; Remote - EU' or 'Hybrid - Madrid'."""
    places: list[Place] = []
    seen: set[str] = set()
    hybrid = False
    for text in texts:
        for segment in _SEGMENT_SPLIT.split(text or ""):
            segment = segment.strip(" ,-–—")
            key = fold(segment)
            if not segment or key in seen:
                continue
            seen.add(key)
            if _NOT_A_PLACE.fullmatch(key):
                hybrid = hybrid or bool(_HYBRID_RE.search(key))
                continue
            places.extend(_analyze(segment))
    if hybrid:  # said on its own, it is about all of them
        places = [replace(p, hybrid=not p.remote) for p in places]
    # A generic "Remote" segment next to a qualified one ("Remote; Spain") is redundant.
    unique: dict[tuple, Place] = {}
    for p in places:
        unique.setdefault((p.country, p.region, p.cities, p.remote, p.hybrid), p)
    return list(unique.values())


def job_places(job: Job) -> list[Place]:
    """The places of a posting, read together: see "what does not count" at the top."""
    places = parse_places([job.location, *job.locations])
    in_title = set(_CITY_RE.findall(fold(job.title)))
    told = {p.country for p in places if p.cities & in_title}
    if told:
        places = [p for p in places if not p.country or p.country in told]
    if job.workplace_type == "remote" and places and not any(p.remote for p in places):
        places = [
            Place(p.raw, p.country, p.region, p.cities, True, False) for p in places
        ]  # e.g. Ashby isRemote with location "Madrid": remote from Madrid
    if not places and job.workplace_type == "remote":
        places = [Place("Remote", remote=True)]
    around = frozenset(c for p in places if p.is_known for c in p.countries())
    return [replace(p, within=around) if p.remote and not p.is_known else p for p in places]


# -------------------------------------------------------------------- preferences


def matches(place: Place, pattern: str) -> bool:
    """Does ``place`` satisfy a preference entry such as 'Madrid', 'Spain', 'EU',
    'Remote', 'Remote - Spain' or 'Hybrid - Madrid'?"""
    wanted = _analyze(pattern)[0]
    if wanted.remote and not place.remote:
        return False
    if wanted.hybrid and not (place.hybrid or place.remote):
        return False
    if wanted.cities:
        return bool(place.cities & wanted.cities)
    if wanted.country:
        return place.country == wanted.country or wanted.country in place.within or (
            place.country is None and place.region is not None
            and REGIONS[place.region] == {wanted.country}
        )  # fmt: skip
    if wanted.region:
        allowed = REGIONS[wanted.region]
        if "*" in allowed:
            return True
        if place.country:
            return place.country in allowed
        if place.region:
            return REGIONS[place.region] <= allowed
        return bool(place.within & allowed)
    if wanted.remote:  # plain "Remote": remote jobs with no stated geography
        return place.remote and not (place.country or place.region)
    return fold(pattern).strip() in fold(place.raw)  # unknown names: plain text match


TIER_ORDER = ("preferred", "acceptable", "other", "unknown", "avoided", "visa")
LEVELS = ("home", "country", "remote", "abroad", "other")
MANY_PLACES = 5  # a posting listing more places than this is not specific to any of them


@dataclass
class LocationAssessment:
    tier: str
    place: Place | None
    places: list[Place]
    remote: bool  # the best place can be worked remotely
    visa_places: list[Place]
    level: str | None = None  # one of LEVELS (None for visa/avoided/unknown)
    many: bool = False  # lists more than MANY_PLACES places

    @property
    def needs_visa(self) -> bool:
        return self.tier == "visa"

    def label(self) -> str:
        where = self.place.raw if self.place else "location unknown"
        if self.tier == "visa":
            raw = self.visa_places[0].raw if self.visa_places else where
            codes = sorted({c for p in self.visa_places for c in p.countries()} - {"*"})
            return f"{raw} (visa needed: {'/'.join(codes) or '?'}) ✗"
        extra = f", +{len(self.places) - 1} more" if len(self.places) > 1 else ""
        if self.many:
            extra += f" - {len(self.places)} places, not specific to any"
        return f"{where} ({self.tier}{extra})"


def home_countries(preferred: list[str]) -> set[str]:
    """Countries of the preferred places (Madrid -> {'ES'})."""
    return {c for pattern in preferred for place in _analyze(pattern) for c in place.countries()}


def place_level(
    place: Place, preferred: list[str], home: set[str], authorized: set[str], many: bool = False
) -> str:
    """Priority level of one workable place (see module docstring). With ``many`` places
    listed, a preferred-city hit is not specific enough to count as home."""
    if not many and any(matches(place, p) for p in preferred):
        return "home"
    countries = place.countries()
    if place.remote:
        reachable = not countries or "*" in countries or bool(countries & (home | authorized))
        return "remote" if reachable else "other"
    if place.country in home:
        return "country"
    if place.country in FREE_MOVEMENT & authorized:
        return "abroad"
    return "other"


def assess(
    job: Job,
    preferred: list[str],
    acceptable: list[str],
    avoid: list[str],
    work_authorization: list[str],
    many_places: int = MANY_PLACES,
) -> LocationAssessment:
    places = job_places(job)
    if not places:
        return LocationAssessment("unknown", None, [], job.workplace_type == "remote", [])
    authorized = authorized_countries(work_authorization)
    visa = [p for p in places if p.needs_visa(authorized)]
    workable = [p for p in places if p not in visa]
    if not workable or (visa and not any(p.countries() for p in workable)):
        return LocationAssessment("visa", None, places, False, visa)
    many = len(places) > many_places
    allowed = [p for p in workable if not any(matches(p, a) for a in avoid)]
    if not allowed:
        return LocationAssessment("avoided", workable[0], places, workable[0].remote, visa,
                                  many=many)  # fmt: skip
    home = home_countries(preferred)
    levels = {id(p): place_level(p, preferred, home, authorized, many) for p in allowed}
    best = min(allowed, key=lambda p: LEVELS.index(levels[id(p)]))
    level = levels[id(best)]
    stages = [("preferred", preferred), ("acceptable", acceptable)]
    if many:  # a long list of places is not "Madrid" just because Madrid is one of them
        stages = [("acceptable", [*preferred, *acceptable])]
    for tier, patterns in stages:
        hits = [p for p in allowed if any(matches(p, pat) for pat in patterns)]
        if hits:
            any_remote = any(p.remote for p in hits)
            return LocationAssessment(tier, hits[0], places, any_remote, visa, level, many)
    known = [p for p in allowed if p.is_known or p.remote]
    shown = known[0] if known else allowed[0]
    tier = "other" if known else "unknown"
    any_remote = any(p.remote for p in allowed)
    return LocationAssessment(tier, shown, places, any_remote, visa, level if known else None, many)
