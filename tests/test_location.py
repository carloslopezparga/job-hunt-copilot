"""Location parsing and tiers.

The cases are the ways in which real boards write their places: "Hybrid - Madrid",
"Remote - EU", "Spain/España", several of them separated by ';' or ','... In December 2026 the
2,362 different ones of 12,539 postings were read one by one, and the ones that came out wrong are
here. Run `jobhunt locations` on a tracker to see its own.
"""

from __future__ import annotations

import pytest

from jobhunt.location import assess, authorized_countries, matches, parse_places
from jobhunt.models import Job

PREFERRED = ["Madrid"]
ACCEPTABLE = ["Spain", "Remote - Spain", "Remote - EU", "Remote - Europe", "EU"]


def tier(location: str, workplace: str = "unknown", auth=("EU",), locations=()) -> str:
    job = Job("greenhouse", "1", "Co", "co", "Intern", "u", location=location,
              locations=list(locations), workplace_type=workplace)  # fmt: skip
    return assess(job, PREFERRED, ACCEPTABLE, [], list(auth)).tier


@pytest.mark.parametrize(
    "location, expected",
    [
        # 1) Madrid
        ("Madrid", "preferred"),
        ("Madrid, Spain", "preferred"),
        ("Madrid, Comunidad de Madrid, España", "preferred"),
        ("Hybrid - Madrid", "preferred"),
        ("Madrid (Hybrid)", "preferred"),
        ("Madrid Office", "preferred"),
        # 2) rest of Spain, remote from Spain/EU
        ("Barcelona", "acceptable"),
        ("Barcelona, Catalonia, Spain", "acceptable"),
        ("Spain", "acceptable"),
        ("España", "acceptable"),
        ("Spain/España", "acceptable"),
        ("Remote - Spain", "acceptable"),
        ("Remote, Spain", "acceptable"),
        ("Remote - EU", "acceptable"),
        ("Remote (Europe)", "acceptable"),
        ("Remote - Europe", "acceptable"),
        # 3) EU without visa
        ("Amsterdam, Netherlands", "acceptable"),
        ("Paris, France", "acceptable"),
        ("Berlin", "acceptable"),
        ("Dublin, Ireland", "acceptable"),
        ("Lisboa, Portugal", "acceptable"),
        # 4) rest of the world without visa problems
        ("Zurich, Switzerland", "other"),
        ("EMEA", "other"),
        ("Remote", "other"),
        ("Anywhere", "other"),
        # visa needed for an EU-only candidate
        ("London, United Kingdom", "visa"),
        ("London, UK", "visa"),
        ("New York, NY", "visa"),
        ("San Francisco, CA", "visa"),
        ("Cambridge, MA", "visa"),
        ("Remote - US", "visa"),
        ("Remote (United States)", "visa"),
        ("US-Remote", "visa"),
        ("Toronto, ON, CA", "visa"),
        ("Singapore", "visa"),
        ("Tel Aviv, IL", "visa"),
        ("Riyadh, Saudi Arabia", "visa"),
        ("Doha, Qatar", "visa"),
        ("Belgrade", "visa"),
        ("Ontario, CA", "visa"),
        ("Albuquerque, New Mexico", "visa"),
        ("Boston, UK", "visa"),
        # the code of the country
        ("León", "acceptable"),
        ("Wrocław", "acceptable"),
        ("København", "acceptable"),
        ("Pontevedra, ES", "acceptable"),
        ("DE-Walldorf-Campus", "acceptable"),
        ("AU-Dubbo-MSO", "visa"),
        ("Anytown, IN", "unknown"),  # Indiana, and not India
        # nothing usable
        ("", "unknown"),
        ("Springfield", "unknown"),
        ("Hybrid", "unknown"),
        ("Multiple Locations", "unknown"),
    ],
)
def test_tiers(location, expected):
    assert tier(location) == expected


@pytest.mark.parametrize(
    "location, expected",
    [
        ("New York, NY; London, UK; Madrid, Spain", "preferred"),
        ("San Francisco, CA | Barcelona, Spain", "acceptable"),
        ("London, UK; Remote - EU", "acceptable"),
        ("Madrid, London", "preferred"),
        ("Lisbon or Madrid", "preferred"),
        ("New York, NY; London, UK", "visa"),
        ("Spain, Portugal", "acceptable"),
        # a country that is also a city does not hide the rest of the list
        ("Madrid, Singapore", "preferred"),
        ("London, Hong Kong", "visa"),
        ("London, Madrid, Montreal, Bangalore, Singapore, Hong Kong, Warsaw", "acceptable"),
    ],
)
def test_multi_location_strings_use_the_best_place(location, expected):
    assert tier(location) == expected


def test_extra_locations_list_is_considered():
    assert tier("New York, NY", locations=["New York, NY", "Madrid, Spain"]) == "preferred"


@pytest.mark.parametrize(
    "locations, expected",
    [
        # how the work is done is not where
        (["Hybrid", "Austin, TX"], "visa"),
        (["In-Office", "London, United Kingdom"], "visa"),
        (["N/A", "US"], "visa"),
        (["Hybrid", "Lisbon, Portugal", "London, United Kingdom"], "acceptable"),
        (["Hybrid", "Madrid"], "preferred"),
        # a "Remote" on its own is about the places that come with it
        (["Remote", "New York, NY", "Seattle, WA"], "visa"),
        (["São Paulo, Brazil", "Remote"], "visa"),
        (["Remote", "United States", "Spain"], "acceptable"),
        (["Distributed", "EMEA"], "acceptable"),
        (["LATAM - Remote", "Remote Non-EU"], "visa"),
        # a name that we do not know, next to places that need a visa, is no way in
        (["Oaktown", "Atlanta, Georgia - USA"], "visa"),
        (["Oaktown", "Lisbon"], "acceptable"),
    ],
)
def test_places_are_read_together(locations, expected):
    assert tier(locations[0], locations=locations) == expected


def test_the_city_of_the_title_is_the_one_of_the_job():
    """A posting for each city, and in each of them the list of all the offices."""

    def where(title: str, *offices: str) -> str:
        job = Job("greenhouse", "1", "Co", "co", title, "u",
                  location=offices[0], locations=list(offices))  # fmt: skip
        return assess(job, PREFERRED, ACCEPTABLE, [], ["EU"]).tier

    offices = ("London", "Montreal", "Singapore", "Warsaw")
    assert where("Intern Software Developer - London - 2027", *offices) == "visa"
    assert where("Intern Software Developer - Warsaw 2027", *offices) == "acceptable"
    assert where("Intern Software Developer - 2027", *offices) == "acceptable"
    assert where("Growth Associate (based in Madrid)", "Tokyo", "Madrid") == "preferred"
    assert where("On-site Coordinator (Boston area)", "Boston, UK") == "visa"


def test_a_bare_remote_is_remote_from_the_places_around():
    job = Job("ashby", "1", "Co", "co", "Intern", "u",
              location="Remote", locations=["Remote", "Spain", "Canada"])  # fmt: skip
    result = assess(job, PREFERRED, ["Remote - EU"], [], ["EU"])
    assert result.tier == "acceptable" and result.remote and result.place.raw == "Remote"
    assert assess(job, PREFERRED, ["Remote - Spain"], [], ["EU"]).tier == "acceptable"
    assert assess(job, PREFERRED, ["Remote - Portugal"], [], ["EU"]).tier == "other"


def test_hybrid_said_on_its_own_is_about_every_place():
    assert [p.hybrid for p in parse_places(["Hybrid", "Madrid", "Paris"])] == [True, True]
    assert matches(parse_places(["Madrid; Hybrid"])[0], "Hybrid - Madrid")
    assert not matches(parse_places(["Madrid"])[0], "Hybrid - Madrid")


def test_remote_flag_from_ats_applies_to_the_place():
    job = Job("ashby", "1", "Co", "co", "Intern", "u", location="Spain", workplace_type="remote")
    result = assess(job, PREFERRED, ACCEPTABLE, [], ["EU"])
    assert result.tier == "acceptable" and result.remote


def test_authorization_changes_visa_outcome():
    assert tier("London, UK", auth=("EU", "UK")) == "other"
    assert tier("New York, NY", auth=("EU", "US")) == "other"
    assert authorized_countries(["EU"]) >= {"ES", "FR", "NL", "CH", "NO"}
    assert "GB" not in authorized_countries(["EU"])


def test_avoid_list():
    job = Job("x", "1", "Co", "co", "T", "u", location="Barcelona, Spain")
    assert assess(job, PREFERRED, ACCEPTABLE, ["Barcelona"], ["EU"]).tier == "avoided"


@pytest.mark.parametrize(
    "place, pattern, expected",
    [
        ("Hybrid - Madrid", "Madrid", True),
        ("Remote - Spain", "Madrid", False),
        ("Remote - Spain", "Spain", True),
        ("Remote - Spain", "Remote - EU", True),
        ("Barcelona", "Remote - Spain", False),
        ("Amsterdam", "EU", True),
        ("Zurich", "EU", False),
        ("Zurich", "Europe", True),
        ("Remote", "Remote", True),
        ("Remote - US", "Remote", False),
        ("Sant Cugat del Vallès", "Barcelona", False),
        ("Tres Cantos", "Spain", True),
        ("Somewhere Odd", "somewhere odd", True),  # unknown names fall back to text match
    ],
)
def test_matches(place, pattern, expected):
    assert matches(parse_places([place])[0], pattern) is expected


def test_parse_places_dedupes_and_flags():
    places = parse_places(["Madrid, Spain", "Madrid, Spain; Remote - EU", ""])
    assert len(places) == 2
    assert places[0].country == "ES" and "madrid" in places[0].cities
    assert places[1].remote and places[1].region == "eu"
