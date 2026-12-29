from __future__ import annotations

import pytest

from jobhunt.languages import missing_languages, required_languages, spoken_languages, written_in
from jobhunt.textutils import find_roles


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("Anti Financial Crime Analyst – Italian Fluent", ["Italian"]),
        ("Solutions Architect (Portuguese speaking)", ["Portuguese"]),
        ("Event Producer (Turkish speaker)", ["Turkish"]),
        ("You are fluent in German and English", ["German", "English"]),
        ("Bilingual French/German", ["French", "German"]),
        ("- Native Spanish and fluent English is a must", ["Spanish", "English"]),
        ("Se requiere nivel alto de francés", ["French"]),
        ("Dominio del italiano.", ["Italian"]),
        ("Italian-speaking clients", ["Italian"]),
        # sentences of real postings
        ("French is mandatory at a fluent level", ["French"]),
        ("A high level of English and Korean is required", ["English", "Korean"]),
        ("Excellent written communication skills in English and German", ["English", "German"]),
        ("You will manage stakeholder interactions in German", ["German"]),
        ("Communicate confidently in both English and Italian", ["English", "Italian"]),
        ("You speak both French and English very fluently", ["French", "English"]),
        ("German and English at work proficiency level", ["German", "English"]),
        ("French: full professional proficiency", ["French"]),
        ("French (spoken and written) must be flawless", ["French"]),
        ("Flawless English and Portuguese, with executive presence", ["English", "Portuguese"]),
        ("Native or C2 level of Polish", ["Polish"]),
        ("Written and verbal in Danish", ["Danish"]),
        # and how the ones in Spanish ask for it
        ("Imprescindible francés", ["French"]),
        ("Se requiere alemán", ["German"]),
        ("Hablas con soltura italiano", ["Italian"]),
        ("Puedes comunicarte en alemán y colaborar con distintos equipos", ["German"]),
        ("Habilidades de comunicación, tanto escritas como verbales, en francés", ["French"]),
        ("Buen conocimiento del francés para trabajar con los equipos", ["French"]),
        ("Dominio hablado y escrito del portugués", ["Portuguese"]),
        ("Francés B2", ["French"]),
    ],
)
def test_requirements_are_detected(text, expected):
    assert required_languages(text) == expected


def test_a_market_asks_for_its_language_only_in_the_title(profile):
    assert required_languages("Sales Intern, French Market (6 months)", title=True) == ["French"]
    assert required_languages("Account Executive - German speaking Market", title=True) == [
        "German"
    ]
    company = "We are the leader in the German market. You will research the Italian energy market."
    assert required_languages(company) == []
    assert missing_languages("Data Intern", company, profile) == []
    assert missing_languages("Data Intern", f"{company} Fluent German.", profile) == ["German"]


@pytest.mark.parametrize(
    "text",
    [
        "Italian is a plus",
        "Knowledge of Portuguese would be a nice to have",
        "Native speakers of French are preferred. German a bonus.",
        "Se valora el francés",
        "We are a cloud native company based in the French Quarter of the story",
        "Our team speaks many languages",
        "No French required",
        "You don't need to speak German: we work in English",
        "Free language lessons in English, Spanish and Catalan",
        "Lead the German public sector business with a strong French market presence",
        "Valid German work rights are required",
        "You add the polish required in front of a customer",
        "Conocimiento del mercado francés de reparación",
        "Imprescindible experiencia en el mercado alemán",
        "",
    ],
)
def test_nice_to_haves_and_noise_are_not_requirements(text):
    assert required_languages(text) == []


@pytest.mark.parametrize(
    ("text", "expected"),
    [  # as real postings say it
        ("Fluent English and Dutch, other languages are a plus", ["English", "Dutch"]),
        ("You are fluent in English and Dutch (French is a plus)", ["English", "Dutch"]),
        ("Native fluency in Korean is required and fluent English is preferred", ["Korean"]),
        ("Being an advanced English and Arabic speaker is a must, and if you speak Spanish, "
         "Italian or Portuguese, it will be a plus", ["English", "Arabic"]),
        ("Native level of Italian, plus fluent English", ["Italian", "English"]),
        ("Fluent Japanese (must) and business English (preferred)", ["Japanese"]),
        ("Fluent German (C2/native preferred, with credibility) is mandatory", ["German"]),
        ("Fluent English and Korean required, any additional Asian language(s) would be an "
         "advantage", ["English", "Korean"]),
        ("Imprescindible francés, valorable alemán", ["French"]),
        # all of it is about what is liked
        ("Fluent English and French or additional European languages is an advantage", []),
        ("Fluency in German, French and/or Italian considered a plus", []),
        ("Professional French strongly preferred (much of our base is French-speaking)", []),
        ("Full fluency in Arabic (preferred), with the ability to engage with the region", []),
        ("Proficiency in Arabic (spoken and written) is beneficial", []),
        ("Helpful, not required: cross-border experience or proficiency in German", []),
    ],
)  # fmt: skip
def test_a_sentence_asks_for_one_and_likes_another(text, expected):
    assert required_languages(text) == expected


def test_of_several_languages_one_is_enough(profile):
    """The profile has Spanish and English."""
    for text in ("Fluent in French, Spanish, or German", "Fluency in one of: French, Spanish",
                 "Spanish or French speaker"):  # fmt: skip
        assert missing_languages("Intern", text, profile) == [], text
    assert missing_languages(
        "Intern", "Fluent in English and either French or Italian", profile
    ) == ["French or Italian"]
    assert missing_languages("Intern", "Fluent in French and Spanish", profile) == ["French"]


GERMAN = (
    "Wir suchen eine Person mit Leidenschaft für Daten. Du arbeitest mit dem Team an der Analyse "
    "und unterstützt uns bei den Projekten für die Kunden. Das bringst du mit: ein Studium der "
    "Mathematik oder der Informatik, Freude an der Arbeit mit Zahlen und den Willen, zu lernen. "
    "Wir bieten dir ein junges Team, flexible Zeiten und ein Büro im Zentrum von München. "
)
ENGLISH = (
    "We are looking for a person with a passion for data. You will work with the team and help us "
    "with the projects for our customers. You bring a degree in mathematics and the will to learn, "
    "and we offer you a young team, flexible hours and an office in the centre of the city. "
)


def test_the_language_of_the_posting():
    assert written_in(GERMAN) == "German"
    assert written_in(ENGLISH) == "English"
    assert written_in(GERMAN + ENGLISH) == "English"  # there is a version in English
    assert written_in("Praktikum in München") == "English"  # too short to say
    assert written_in("") == "English"


def test_profile_languages_need_b2_or_better(profile):
    assert spoken_languages(profile) == {"Spanish", "English"}  # French is only B1
    assert missing_languages("Intern - French Market", "", profile) == ["French"]
    assert missing_languages("Intern", "Fluent English required. Spanish native.", profile) == []


@pytest.mark.parametrize(
    ("title", "role", "match"),
    [
        ("Software Engineering Intern", "software engineer", True),
        ("Software Engineers wanted", "software engineer", True),
        ("Data Science Intern", "data scientist", True),
        ("Quantitative Researcher", "quant", True),
        ("Trading Intern", "trader", True),
        ("Investment Banker Summer Analyst", "investment banking", True),
        ("Machine Learning Engineer", "machine learning", True),
        ("Marketing Intern", "analyst", False),
        ("Hardware Engineer Intern", "software engineer", False),
        ("Engine Room Technician", "software engineer", False),
    ],
)
def test_roles_match_by_root_and_variants(title, role, match):
    assert bool(find_roles(title, [role])) is match
