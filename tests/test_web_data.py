"""What the page that scores a posting gets from here: repeatable, and with every rule in it."""

import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import web_data  # noqa: E402

CASES = web_data.cases(400)


def test_the_rules_travel_as_json_and_carry_nobody():
    rules = json.loads(json.dumps(web_data.rules()))
    assert sum(rules["weights"].values()) == 100
    assert len(rules["places"]) == len(web_data.PLACES) * len(web_data.WORKPLACES)
    person = web_data.PROFILE.personal
    text = json.dumps(rules)
    assert person.full_name not in text and person.email not in text


def test_the_patterns_are_ones_that_javascript_can_read():
    for name, given in web_data.rules()["patterns"].items():
        for pattern in given if isinstance(given, list) else [given]:
            assert not re.search(r"\(\?P|\(\?\(|\(\?[a-z]|\\[AZ]|[*+?}]\+", pattern), name


def test_the_same_seed_gives_the_same_cases():
    assert web_data.cases(400) == CASES


def test_the_cases_go_through_every_rule():
    limits = [limit for case in CASES for limit in case["limits"]]
    assert {to for to, _ in limits} == {15, 30, 40}
    assert any(not case["limits"] for case in CASES)
    asked = [why.split(" (")[0] for _, why in limits if "at B2+" in why]
    for part in (", ", "requires French or German", "written in German", "written in Italian"):
        assert any(part in why for why in asked), part
    seen = {name: {case["components"][name] for case in CASES} for name in CASES[0]["components"]}
    assert seen["role"] == {0, 0.4, 1}
    assert seen["contract"] == {0, 0.05, 0.2, 0.5, 1}
    assert seen["dates"] == {0, 0.1, 0.5, 1}
    assert {0, 0.2, 1} <= seen["remote"]
    assert max(case["score"] for case in CASES) >= 90
