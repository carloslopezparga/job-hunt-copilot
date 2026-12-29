"""The scoring rules and the made-up candidate as JSON, for the page that scores a posting live.

    python scripts/web_data.py rules > rules.json
    python scripts/web_data.py cases 400 > cases.json

The page (https://motionforge-gamma.vercel.app/workshop/job-hunt-copilot#puntua) has the algorithm
in TypeScript. The lists of words, the patterns, the weights and the places come from here, and the
cases are postings with the score this code gives them: its tests fail if it scores one differently.
"""

from __future__ import annotations

import datetime as dt
import json
import random
import re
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


def js(pattern: re.Pattern[str]) -> str:
    """The same pattern for JavaScript. Of what these use, it only writes a named group its way."""
    return pattern.pattern.replace("(?P<", "(?<")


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
            "soft": sorted(languages._SOFT_WORDS),
            "common": languages._COMMON,
            "months": dates._MONTHS,
            "seasons": dates._SEASONS,
            "letters": textutils._LETTERS,
        },
        "writtenIn": {
            "enough": languages._ENOUGH_WORDS,
            "english": languages._ENGLISH_PART,
            "clear": languages._CLEAR,
        },
        "patterns": {
            "stage": js(textutils._STAGE),
            "years": js(scoring._YEARS_RE),
            "language": languages._LANG,
            "asked": [js(p) for p in languages._PATTERNS],
            "market": js(languages._MARKET),
            "trigger": js(languages._TRIGGER),
            "softened": js(languages._SOFTENERS),
            "clauses": js(languages._CLAUSES),
            "oneOf": js(languages._ONE_OF),
            "sentences": js(languages._SENTENCES),
            "seasonYear": js(dates._SEASON_YEAR),
            "yearSeason": js(dates._YEAR_SEASON),
            "yearToYear": js(dates._YEAR_TO_YEAR),
            "monthsYear": js(dates._MONTHS_YEAR),
            "monthYear": js(dates._MONTH_YEAR),
            "monthNumber": js(dates._MONTH_NUMBER),
            "quarter": js(dates._QUARTER),
            "offCycle": js(dates._OFF_CYCLE),
            "course": js(dates._COURSE),
            "anyYear": js(dates._ANY_YEAR),
            "internYear": js(dates._INTERN_YEAR),
            "soon": js(dates._SOON),
            "about": js(dates._ABOUT),
            "aboutInTitle": js(dates._ABOUT_IN_TITLE),
            "until": js(dates._UNTIL),
            "sentenceEnd": js(dates._SENTENCE_END),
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
    "Fluent in French, Spanish, or German.",
    "Fluent in French or German.",
    "French is mandatory at a fluent level.",
    "You are fluent in English (no French required).",
    "Business-level Korean required.",
    "Excellent written and verbal communication skills in English and Dutch.",
    "You speak both French and English.",
    "We offer Spanish lessons and a gym membership.",
    "Knowledge of one or more of these languages: Italian, German, Swedish.",
    "You present your work with professional polish.",
    "We have a strong French market presence.",
    "Starting January 2027, six months (until June 2027).",
    "The programme runs from September 2026 to June 2027.",
    "Internship from 15 January to 30 June 2027.",
    "Duration: September 2027 - February 2028.",
    "Your contract ends in September 2027.",
    "Prácticas del 1 de febrero de 2027 al 31 de julio de 2027.",
    "Fluent in German (French is a plus).",
    "Fluent English and Danish, other languages are a plus.",
    "Korean is required, and fluent English is preferred.",
    "Fluent in Italian (preferred), with a good eye for numbers.",
    "Native Polish, plus fluent English.",
    "Imprescindible francés, valorable alemán.",
    "Hablas con soltura italiano.",
    "Portuguese B2.",
]
# Whole postings in other languages, and one that says it all again in English.
WHOLE = [
    "Nous cherchons une personne curieuse pour rejoindre notre équipe de données à partir de juin "
    "2027. Vous travaillerez avec les équipes produit et finance, vous construirez des modèles en "
    "Python et vous présenterez les résultats à la direction. Nous proposons un stage de six mois, "
    "des horaires souples et une équipe qui prend le temps d'expliquer. Vous suivez des études "
    "d'ingénieur ou de mathématiques et vous aimez les chiffres.",
    "Wir suchen für unser Team in Berlin eine neugierige Person, die mit uns an Modellen für den "
    "Energiemarkt arbeitet. Du baust Auswertungen in Python und SQL, sprichst mit den Teams aus "
    "Produkt und Finanzen und zeigst die Ergebnisse der Leitung. Das Praktikum beginnt im Juni "
    "2027 und dauert sechs Monate. Du studierst Mathematik, Informatik oder ein ähnliches Fach und "
    "willst verstehen, wie die Dinge zusammenhängen.",
    "Cerchiamo una persona curiosa per il nostro gruppo di dati a Milano. Lavorerai con i gruppi "
    "di prodotto e di finanza, costruirai modelli in Python e presenterai i risultati alla "
    "direzione. Lo stage inizia a giugno 2027 e dura sei mesi, con orari flessibili e un gruppo "
    "che si prende il tempo di spiegare. Studi ingegneria, matematica o una materia simile e ti "
    "piacciono i numeri.",
    "Buscamos a una persona curiosa para nuestro equipo de datos en Madrid. Trabajarás con los "
    "equipos de producto y de finanzas, construirás modelos en Python y presentarás los "
    "resultados a la dirección. Las prácticas empiezan en junio de 2027 y duran seis meses, con un "
    "horario flexible y un equipo que se toma el tiempo de explicar las cosas. Estudias una "
    "ingeniería, matemáticas o algo parecido y te gustan los números.",
]
WHOLE.append(
    f"{WHOLE[0]} In English: we are looking for a curious person to join our data team. You will "
    "work with the product and finance teams, build models in Python and present the results."
)


def cases(count: int, seed: int = 2) -> list[dict]:
    rnd = random.Random(seed)
    found = []
    for _ in range(count):
        place, workplace = rnd.choice(list(PLACES)), rnd.choice(WORKPLACES)
        asked = {
            "title": rnd.choice(TITLES) + rnd.choice(TAILS),
            "description": " ".join(
                [rnd.choice(WHOLE)]
                if rnd.random() < 0.08
                else rnd.sample(SENTENCES, rnd.randint(0, 6))
            ),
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
                "limits": got.limits,
            }
        )
    return found


if __name__ == "__main__":
    data = cases(int(sys.argv[2])) if sys.argv[1] == "cases" else rules()
    json.dump(data, sys.stdout, ensure_ascii=False, separators=(",", ":"))
    print()
