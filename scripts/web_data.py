"""The scoring rules and the made-up candidate as JSON, for the page that scores a posting live.

    python scripts/web_data.py rules > rules.json
    python scripts/web_data.py cases 400 > cases.json

The page (https://motionforge-gamma.vercel.app/workshop/job-hunt-copilot#puntua) has the algorithm
in TypeScript. The lists of words, the weights and the places come from here, and the cases are
postings with the score this code gives them: its tests fail if it scores one differently.
"""

from __future__ import annotations

import datetime as dt
import json
import random
import sys
from dataclasses import asdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from jobhunt import dates, languages, scoring, textutils  # noqa: E402
from jobhunt.models import Job  # noqa: E402
from jobhunt.profile import load_profile  # noqa: E402

TODAY = dt.date(2026, 10, 7)  # the same day as in docs/demo
PROFILE = load_profile(str(ROOT / "profile.example.yaml"))
PLACES = {
    "madrid": "Madrid, Spain",
    "barcelona": "Barcelona, Spain",
    "berlin": "Berlin, Germany",
    "zurich": "Zurich, Switzerland",
    "london": "London, UK",
    "newyork": "New York, NY",
    "none": "",
}
WORKPLACES = ("onsite", "hybrid", "remote")
CONTRACTS = ("internship", "full_time", "unknown")
SECTORS = (*PROFILE.preferences.sectors, "retail")


def posting(**fields) -> Job:
    return Job(source="web", external_id="1", company="", company_slug="", url="", **fields)


def skills() -> list[str]:
    """Every skill in the profile, as `_skills` puts them together."""
    found = PROFILE.skills.all()
    for item in [*PROFILE.experience, *PROFILE.projects]:
        found += [s for s in item.skills if s.lower() not in {x.lower() for x in found}]
    return found


def rules() -> dict:
    prefs = PROFILE.preferences
    places = {}
    for key, name in PLACES.items():
        for workplace in WORKPLACES:
            found = scoring.assess_location(
                posting(title="", location=name, workplace_type=workplace), PROFILE
            )
            value, multiplier = scoring._location_scores(found)
            places[f"{key}/{workplace}"] = {
                "value": value,
                "multiplier": multiplier,
                "remote": found.remote,
                "tier": found.tier,
                "level": found.level,
            }
    return {
        "today": TODAY.isoformat(),
        "candidate": {
            "roles": prefs.roles,
            "sectors": prefs.sectors,
            "contracts": prefs.contract_types,
            "excluded": prefs.exclude_title_keywords,
            "skills": skills(),
            "languages": sorted(languages.spoken_languages(PROFILE)),
            "windows": [
                {**asdict(w), "start": w.start.isoformat(), "end": w.end.isoformat()}
                for w in prefs.availability
            ],
        },
        "weights": scoring.effective_weights(PROFILE),
        "limits": {
            "excluded": scoring.EXCLUDED_CAP,
            "visa": scoring.VISA_CAP,
            "hard": scoring.HARD_CAP,
        },
        "enough": PROFILE.scoring.min_score_to_prepare,
        "fullSkills": scoring.SKILLS_FOR_FULL_MARKS,
        "mostYears": scoring.MOST_YEARS_ASKED,
        "places": places,
        "words": {
            "internship": textutils.INTERNSHIP_TERMS,
            "newGrad": scoring.NEW_GRAD_TERMS,
            "agreements": scoring.AGREEMENTS,
            "variants": textutils._ROLE_VARIANTS,
            "languages": languages.LANGUAGE_NAMES,
            "filler": sorted(languages._FILLER),
            "months": dates._MONTHS,
            "seasons": dates._SEASONS,
        },
    }


TITLES = [
    "Machine Learning Intern",
    "Quantitative Trading Intern",
    "Software Engineering Intern",
    "Data Scientist",
    "Investment Banking Summer Analyst",
    "Prácticas Strategy & Operations",
    "Senior Data Scientist",
    "Quant Researcher",
    "Trader",
    "Marketing Intern",
    "Junior Analyst",
    "Trading Assistant",
    "Off-Cycle Analyst",
    "Head of Data",
    "New Grad Software Developer",
    "ML Engineer",
    "Consultant",
    "Graduate Programme",
    "2027 Summer Data Analyst",
    "2026 Summer Internship",
    "Summer Analyst Program 2027",
    "Beca de ciencia de datos",
    "Stage - Data Analyst (H/F)",
    "Early Stage Investor",
    "Sales Intern, French Market",
    "Analyst, German Market",
]
TAILS = [
    "",
    "",
    "",
    " - Summer 2027",
    " (June 2027)",
    " 2027",
    " 2025",
    " - Verano 2027",
    ", off-cycle 2027",
    " - Summer 2028",
    " - 2027 Off-Cycle",
    " (June to August 2027)",
    " (January or July 2027)",
    " - Winter 2026/27",
    " 2026/2027",
    " (ASAP)",
    ", Class of 2028",
    " (Summer '27)",
]
SENTENCES = [
    "You will build machine learning models in Python and PyTorch.",
    "Strong statistics, probability and time series.",
    "Experience with SQL, pandas and Git is welcome.",
    "We need 3+ years of experience in a similar role.",
    "2 to 4 years' experience required.",
    "Fluent German is required.",
    "French is a plus.",
    "You are fluent in English and Italian.",
    "Dominio del inglés y del español.",
    "Portuguese speaking market.",
    "The internship starts in January 2027.",
    "Starts September 2027, six months.",
    "Summer 2026 programme.",
    "Empieza en junio de 2027.",
    "We are hiring ASAP.",
    "This is a full-time, permanent position.",
    "A 6-month internship in our quant team.",
    "Knowledge of Excel and Power BI.",
    "C++ and MATLAB are nice to have.",
    "Buscamos a alguien con ganas de aprender optimisation y operations research.",
    "You may work with consulting teams.",
    "Placement year students are welcome.",
    "Native Spanish speaker; Catalan valorable.",
    "Our cloud native platform serves the whole of Europe.",
    "Applications close on 31 January 2027.",
    "Apply as soon as possible: we review on a rolling basis.",
    "Interviews take place in January and February 2027.",
    "You will graduate between December 2027 and June 2028.",
    "It starts in June 2027, for students graduating in 2028.",
    "Founded in June 2015, we have offices in five cities.",
    "In March 2026 we opened an office in Madrid.",
    "Revenue grew by 40 % in Q2 2027.",
    "The position starts in Q3 2027.",
    "You will make an immediate impact.",
    "Immediate start.",
    "Incorporación inmediata.",
    "It starts in January or July 2027.",
    "From 1 June to 31 August 2027.",
    "Prácticas de noviembre a marzo de 2027.",
    "Start date: 06/2027.",
    "Starts July 1st, 2027.",
    "Stage à partir de juin 2027.",
    "Our 2027 internship programme is open.",
    "An internship for the course 2026/27.",
    "We are the leader in the German market.",
    "With over 20 years of experience in payments.",
    "Convenio de prácticas con la universidad.",
]


def cases(count: int, seed: int = 7) -> list[dict]:
    rnd = random.Random(seed)
    found = []
    for _ in range(count):
        place, workplace = rnd.choice(list(PLACES)), rnd.choice(WORKPLACES)
        asked = {
            "title": rnd.choice(TITLES) + rnd.choice(TAILS),
            "description": " ".join(rnd.sample(SENTENCES, rnd.randint(0, 6))),
            "place": place,
            "workplace": workplace,
            "contract": rnd.choice(CONTRACTS),
            "sector": rnd.choice(SECTORS),
        }
        job = posting(
            title=asked["title"],
            description=asked["description"],
            location=PLACES[place],
            workplace_type=workplace,
            employment_type=asked["contract"],
            sector=asked["sector"],
        )
        got = scoring.score_job(job, PROFILE, TODAY)
        found.append(
            {
                "posting": asked,
                "score": got.score,
                "raw": round(got.raw, 6),
                "components": {k: round(v, 6) for k, v in got.components.items()},
                "notes": {k: v for k, v in got.notes.items() if k != "location"},
                "limits": [limit for limit, _ in got.limits],
            }
        )
    return found


if __name__ == "__main__":
    data = cases(int(sys.argv[2])) if sys.argv[1] == "cases" else rules()
    json.dump(data, sys.stdout, ensure_ascii=False, separators=(",", ":"))
    print()
