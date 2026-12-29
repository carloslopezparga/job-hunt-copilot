from __future__ import annotations

import copy
import dataclasses
import datetime as dt
from pathlib import Path
from types import SimpleNamespace

import pytest
from pypdf import PdfReader

from jobhunt.generator import (
    IncompleteProfileError,
    choose_language,
    letters,
    prepare_application,
    slugify,
    tailoring,
)
from jobhunt.generator.cv_pdf import highlight, render_cv_pdf
from jobhunt.generator.letters import (
    LETTER_MAX_WORDS,
    LETTER_MIN_WORDS,
    NOTE_MAX_CHARS,
    render_letter,
    render_linkedin_note,
)
from jobhunt.generator.llm import AnthropicPolisher, NullPolisher, fact_guard, get_polisher
from jobhunt.generator.tailoring import format_month, lower_first, tailor
from jobhunt.profile import load_profile
from jobhunt.scoring import rank
from jobhunt.sources import FixtureFetcher, discover, load_companies
from jobhunt.textutils import title_to_say

TODAY = dt.date(2026, 10, 7)
TEMPLATES = Path(__file__).resolve().parent.parent / "src/jobhunt/generator/templates"


@pytest.fixture
def ranked(profile, fixtures_dir):
    companies = load_companies(fixtures_dir / "companies.sample.yaml")
    jobs = discover(companies, FixtureFetcher(fixtures_dir)).jobs
    return rank(jobs, profile, TODAY)


@pytest.fixture
def quant_job(ranked):
    return next(j for j, _ in ranked if j.title.startswith("Quantitative Research Intern"))


@pytest.fixture
def ds_job(ranked):
    return next(j for j, _ in ranked if j.title == "Data Science Intern (Remote)")


@pytest.fixture
def spanish_job(ranked):
    return next(j for j, _ in ranked if j.title.startswith("Prácticas"))


def allowed_sources(root: Path, job) -> str:
    """Everything a letter may legitimately draw from: profile, job, fixed boilerplate."""
    templates = "\n".join(p.read_text(encoding="utf-8") for p in TEMPLATES.glob("*.j2"))
    templates += f"\n{letters._GREETING} {letters._SIGNOFF} {tailoring._MONTHS_LONG}"
    profile_text = (root / "profile.example.yaml").read_text(encoding="utf-8")
    return f"{profile_text}\n{job.title}\n{job.company}\n{job.description}\n{templates}"


# ------------------------------------------------------------------ tailoring


def test_tailor_ranks_relevant_content(profile, quant_job):
    tp = tailor(profile, quant_job, "en", today=TODAY)
    assert "Python" in tp.keywords and "C++" in tp.keywords
    assert tp.projects[0].title == "Momentum backtester"
    assert tp.skills_highlighted[:2] == ["Python", "C++"]
    assert not set(tp.skills_highlighted) & set(tp.skills_other)
    assert tp.summary.startswith("Third-year Industrial Engineering student")  # sector summary
    assert tp.window and tp.window.label.startswith("Summer")
    assert tp.experience_to_tell[0].organization.startswith("UPM Motorsport")


def test_tailor_only_uses_profile_bullets(profile, quant_job):
    tp = tailor(profile, quant_job, "en", today=TODAY)
    profile_bullets = {
        b["en"] if isinstance(b, dict) else b
        for item in profile.raw["experience"] + profile.raw["projects"]
        for b in item.get("bullets", [])
    }
    for item in tp.experience + tp.projects:
        assert set(item.bullets) <= profile_bullets


def test_tailor_reports_missing_translations(profile, ds_job):
    tp = tailor(profile, ds_job, "es", today=TODAY)
    assert any("motivations.fintech" in w for w in tp.warnings)
    assert tp.motivation_translated is False


# -------------------------------------------------------------------- letters


@pytest.mark.parametrize("lang", ["en", "es"])
def test_letters_are_150_to_200_words_for_all_good_matches(profile, ranked, lang):
    for job, score in ranked:
        if score.score < 65:
            continue
        letter = render_letter(tailor(profile, job, lang, today=TODAY))
        assert LETTER_MIN_WORDS <= letter.words <= LETTER_MAX_WORDS, (job.title, letter.words)
        assert letter.warnings == []
        assert "TODO" not in letter.text and "{{" not in letter.text


@pytest.mark.parametrize("lang", ["en", "es"])
def test_template_letter_invents_nothing(profile, quant_job, root, lang):
    """The no-LLM letter must pass the same fact guard applied to LLM output."""
    letter = render_letter(tailor(profile, quant_job, lang, today=TODAY))
    guard = fact_guard("", letter.text, allowed_sources(root, quant_job))
    assert guard.ok, guard.problems


def test_english_letter_content(profile, quant_job):
    text = render_letter(tailor(profile, quant_job, "en", today=TODAY)).text
    assert text.startswith("Dear Northwind Quant Hiring Team,")
    assert "Quantitative Research Intern - Summer 2027" in text
    assert "As Data & Simulation Engineer at UPM Motorsport" in text
    assert "I built a Python lap-time simulator" in text
    assert "June 2027 to December 2027" in text
    assert text.rstrip().endswith("Alex Example Martín")


def test_spanish_letter_never_mixes_languages(profile, ds_job):
    text = render_letter(tailor(profile, ds_job, "es", today=TODAY)).text
    assert text.startswith("Estimado equipo de selección de Paylane:")
    assert "I am drawn to products" not in text  # untranslated motivation dropped
    assert "inglés (C1, Cambridge C1 Advanced (2022))" in text or "Hablo" not in text
    assert "en remoto y compatible con mis estudios" in text


def test_thin_profile_warns_instead_of_padding(profile, quant_job):
    thin = copy.deepcopy(profile)
    thin.experience = []
    thin.projects = []
    thin.achievements = []
    thin.motivations = {}
    letter = render_letter(tailor(thin, quant_job, "en", today=TODAY))
    assert letter.words < LETTER_MIN_WORDS
    assert "not contain enough relevant material" in letter.warnings[0]


def everything(tp) -> str:
    """The letter with all its optional sentences, whatever its length."""
    template = letters._env.get_template(f"cover_letter.{tp.lang}.j2")
    return letters._clean(template.render(**letters.letter_context(tp)))


def asking_for(job, text: str, **changes):
    return dataclasses.replace(job, title="Analyst Intern", description=text, **changes)


def test_letter_tells_the_latest_experience_unless_another_says_clearly_more(profile, quant_job):
    # Every posting asks for communication: it is no reason to talk about the lessons.
    tp = tailor(profile, asking_for(quant_job, "Python and communication skills"), today=TODAY)
    assert "As Data & Simulation Engineer at UPM Motorsport" in render_letter(tp).body
    tp = tailor(profile, asking_for(quant_job, "Teach mathematics to pupils"), today=TODAY)
    assert "As Mathematics & Physics Tutor (part-time) at Academia Ejemplo" in everything(tp)


@pytest.mark.parametrize("lang", ["en", "es"])
def test_letter_says_previously_only_of_what_came_before(profile, quant_job, lang):
    before = {"en": "Previously, as", "es": "Anteriormente, como"}[lang]
    also = {"en": "And as", "es": "Y como"}[lang]
    latest = tailor(profile, asking_for(quant_job, "Python"), lang, today=TODAY)
    assert f"{before} Mathematics & Physics Tutor" in everything(latest)
    older = tailor(profile, asking_for(quant_job, "Teach mathematics"), lang, today=TODAY)
    assert f"{also} Data & Simulation Engineer" in everything(older)
    assert before not in everything(older)


def test_letter_never_offers_a_date_that_has_passed(profile, quant_job):
    job = asking_for(quant_job, "Python", workplace_type="remote")
    in_time = everything(tailor(profile, job, today=dt.date(2026, 9, 1)))
    assert "available from October 2026 to May 2027, working remotely" in in_time
    started = everything(tailor(profile, job, today=dt.date(2026, 12, 29)))
    assert "I am available now, until May 2027, working remotely" in started
    spanish = everything(tailor(profile, job, "es", today=dt.date(2026, 12, 29)))
    assert "Estoy disponible desde ahora y hasta mayo de 2027, en remoto" in spanish


def test_letter_of_someone_who_has_finished(profile, quant_job):
    profile = copy.deepcopy(profile)
    profile.education[0].expected = False
    profile.education[0].end = "2026-06"
    english = tailor(profile, quant_job, "en", today=TODAY)
    assert "I hold a BSc in Industrial Technology Engineering from" in everything(english)
    assert "graduate from ETSII-UPM" in render_linkedin_note(english)[0]
    spanish = tailor(profile, quant_job, "es", today=TODAY)
    assert "Tengo el Grado en Ingeniería en Tecnologías Industriales por la Uni" in everything(
        spanish
    )
    assert "studying" not in everything(english) and "curso" not in everything(spanish)


@pytest.mark.parametrize(
    ("line", "lang", "reads"),
    [
        ("Built a simulator", "en", True),
        ("Co-founded a club", "en", True),
        ("Successfully led five people", "en", True),
        ("Re-wrote the parser", "en", True),
        ("Was in charge of the budget", "en", True),
        ("Responsible for the budget", "en", False),
        ("Leading a team of five", "en", False),
        ("Development of a website", "en", False),
        ("Automaticé el informe", "es", True),
        ("Me encargué de los pagos", "es", True),
        ("Hice la web", "es", True),
        ("Coordino un equipo de cinco", "es", True),
        ("Desarrollo de una web", "es", False),
        ("Gestión de proveedores", "es", False),
        ("Apoyo a ventas", "es", False),
        ("3D", "es", False),
    ],
)
def test_a_line_has_to_say_what_you_did(line, lang, reads):
    assert letters._says_what_you_did(line, lang) is reads


def test_letter_warns_of_a_line_that_breaks_its_sentence(profile, quant_job):
    profile = copy.deepcopy(profile)
    profile.experience[0].bullets = [{"en": "Responsible for the Python code of the lap simulator"}]
    letter = render_letter(tailor(profile, quant_job, today=TODAY))
    assert "I responsible for the Python code" in letter.body
    assert any('does not read well at "responsible for the Python' in w for w in letter.warnings)


def test_spanish_letter_and_cv_write_as_in_spanish(profile, spanish_job, tmp_path):
    letter = everything(tailor(profile, spanish_job, "es", today=TODAY))
    assert "en la Universidad Politécnica de Madrid" in letter
    assert "con graduación prevista en 2027 y una nota media de 8,1/10" in letter
    result = prepare_application(spanish_job, profile, tmp_path, today=TODAY)
    assert "Nota media: 8,1/10" in cv_text(result.files["cv"])


@pytest.mark.parametrize(
    ("title", "said"),
    [
        ("Data Science Intern (m/w/d)", "Data Science Intern"),
        ("Working Student (all genders) - Berlin", "Working Student - Berlin"),
        ("Alternance Data Analyst - H/F", "Alternance Data Analyst"),
        ("Strategic Account Executive, m/f/d", "Strategic Account Executive"),
        ("Architect ( Global Customers)", "Architect (Global Customers)"),
        ("Software Engineer Intern (BS/MS), AI/ML", "Software Engineer Intern (BS/MS), AI/ML"),
        ("Quant Researcher (M1/M2 Intern)", "Quant Researcher (M1/M2 Intern)"),
        ("(m/w/d)", "(m/w/d)"),
    ],
)
def test_titles_are_said_as_a_person_says_them(title, said):
    assert title_to_say(title) == said


@pytest.mark.parametrize("lang", ["en", "es"])
def test_linkedin_note_fits_300_chars(profile, ranked, lang):
    for job, _ in ranked:
        note, warnings = render_linkedin_note(tailor(profile, job, lang, today=TODAY))
        assert len(note) <= NOTE_MAX_CHARS, note
        assert warnings == []
        assert ("[Name]" if lang == "en" else "[Nombre]") in note
        assert job.company in note


# ------------------------------------------------------------------------ PDF


def test_highlight_escapes_and_bolds():
    assert highlight("Used C++ & Python <fast>", ["Python", "C++"]) == (
        "Used <b>C++</b> &amp; <b>Python</b> &lt;fast&gt;"
    )
    assert highlight("Pythonic code", ["Python"]) == "Pythonic code"


def test_prepare_application_writes_reviewable_files(profile, quant_job, tmp_path):
    result = prepare_application(
        quant_job, profile, tmp_path, record_id=7, score=99, explanation="great", today=TODAY
    )
    assert result.directory.name == "0007-northwind-quant-quantitative-research-intern-summer-2027"
    assert result.lang == "en"
    for key in ("cv", "cover_letter", "linkedin_note", "job"):
        assert result.files[key].exists(), key
    reader = PdfReader(result.files["cv"])
    assert len(reader.pages) == 1
    pdf_text = reader.pages[0].extract_text()
    assert "Alex Example Martín" in pdf_text
    assert "Momentum backtester" in pdf_text
    assert "Cambridge C1 Advanced" in pdf_text
    job_md = result.files["job"].read_text(encoding="utf-8")
    assert quant_job.url in job_md
    assert "jobhunt status 7 applied" in job_md
    assert "warnings" not in result.files


def cv_text(path: Path) -> str:
    return "\n".join(page.extract_text() for page in PdfReader(path).pages)


def fuller(profile, jobs: int, bullets: int):
    """The example's candidate with a longer life: bullets of two lines, each with its number."""
    profile = copy.deepcopy(profile)
    line = (
        "Automated the report number {} of the team, which took a person half a day every week and "
    )
    line += "now takes two minutes of review, with a note to the five people who read it on Mondays"
    first = profile.experience[0]
    profile.experience = [
        dataclasses.replace(
            first,
            role=f"Analyst {n}",
            start=f"{2026 - n}-01",
            end=f"{2026 - n}-12",
            bullets=[{"en": line.format(f"{n}.{b}")} for b in range(bullets)],
        )
        for n in range(jobs)
    ]
    return profile


def test_cv_keeps_every_letter_of_a_name_and_the_signs(profile, quant_job, tmp_path):
    profile = copy.deepcopy(profile)
    profile.personal.full_name = "Paweł Đorđević Yıldız"
    profile.experience[0].bullets = [
        {"en": "Went from 3 h → 10 min, ≥ 95 % right, −12 % of CO₂ in Αθήνα"}
    ]
    result = prepare_application(quant_job, profile, tmp_path, today=TODAY)
    text = cv_text(result.files["cv"])
    assert "Paweł Đorđević Yıldız" in text
    assert "Went from 3 h → 10 min, ≥ 95 % right, −12 % of CO₂ in Αθήνα" in text
    assert "warnings" not in result.files


def test_cv_leaves_out_what_its_font_cannot_draw_and_says_so(profile, quant_job, tmp_path):
    profile = copy.deepcopy(profile)
    profile.experience[0].bullets = [{"en": "Launched 🚀 the 𝗯𝗲𝘁𝗮 to ① team 👍🏽"}]
    result = prepare_application(quant_job, profile, tmp_path, today=TODAY)
    assert "Launched the beta to 1 team" in cv_text(result.files["cv"])
    assert result.warnings == ["left out of the CV, because its font has no 🚀 👍"]


def test_cv_addresses_are_short_and_open(profile, quant_job, tmp_path):
    result = prepare_application(quant_job, profile, tmp_path, today=TODAY)
    text = cv_text(result.files["cv"])
    assert "github.com/alex-example" in text and "https://" not in text
    page = PdfReader(result.files["cv"]).pages[0]
    links = [note.get_object()["/A"]["/URI"] for note in page["/Annots"]]
    assert "mailto:alex.example@alumnos.upm.es" in links
    assert "https://www.linkedin.com/in/alex-example" in links


def test_cv_contact_details_never_end_a_line_with_a_dot(profile, quant_job, tmp_path):
    profile = copy.deepcopy(profile)
    profile.personal.website = "https://www.a-rather-long-address-of-a-portfolio.example.org/work/"
    profile.personal.github = "alex-example"  # a user name is not an address: it stays as it is
    text = cv_text(prepare_application(quant_job, profile, tmp_path, today=TODAY).files["cv"])
    lines = [line.strip() for line in text.splitlines()]
    assert lines[:3] == [
        "Alex Example Martín",
        "alex.example@alumnos.upm.es · +34 600 000 000 · Madrid, Spain",
        "linkedin.com/in/alex-example · alex-example · "
        "a-rather-long-address-of-a-portfolio.example.org/work",
    ]


@pytest.mark.parametrize(("jobs", "bullets"), [(2, 4), (4, 4), (6, 3)])
def test_a_full_life_still_fits_one_page(profile, quant_job, tmp_path, jobs, bullets):
    profile = fuller(profile, jobs, bullets)
    result = prepare_application(quant_job, profile, tmp_path, today=TODAY)
    text = " ".join(cv_text(result.files["cv"]).split())
    assert len(PdfReader(result.files["cv"]).pages) == 1
    assert all(f"Analyst {n}" in text for n in range(jobs))  # no job disappears
    gone = [w for w in result.warnings if w.startswith("left out of the CV, to fit one page: ")]
    for n in range(jobs):
        for b in range(bullets):  # each bullet is in the CV or in the warnings, never lost
            said = any(f"report number {n}.{b} " in w for w in gone)
            assert (f"report number {n}.{b} " in text) != said


def test_cutting_the_cv_leaves_the_letter_alone(profile, quant_job, tmp_path):
    tp = tailor(fuller(profile, 5, 4), quant_job, "en", today=TODAY)
    cv = render_cv_pdf(tp, tmp_path / "cv.pdf")
    assert cv.pages == 1 and cv.left_out
    assert [len(e.bullets) for e in tp.experience] == [4] * 5


def test_cv_can_take_two_pages_if_you_say_so(profile, quant_job, tmp_path):
    profile = fuller(profile, 5, 4)
    profile.preferences.cv_pages = 2
    result = prepare_application(quant_job, profile, tmp_path, today=TODAY)
    assert len(PdfReader(result.files["cv"]).pages) == 2
    assert "warnings" not in result.files


def test_cv_that_cannot_fit_stays_whole_and_says_so(profile, quant_job, tmp_path):
    result = prepare_application(quant_job, fuller(profile, 25, 2), tmp_path, today=TODAY)
    pages = len(PdfReader(result.files["cv"]).pages)
    assert pages > 1
    assert result.warnings == [f"the CV takes {pages} pages: there is no way to fit one page"]
    assert "report number 24.1 " in " ".join(cv_text(result.files["cv"]).split())


def test_prepare_spanish_posting_defaults_to_spanish(profile, spanish_job, tmp_path):
    result = prepare_application(spanish_job, profile, tmp_path, today=TODAY)
    assert result.lang == "es"
    assert result.files["cv"].name == "cv_es.pdf"
    text = PdfReader(result.files["cv"]).pages[0].extract_text()
    assert "FORMACIÓN" in text and "EXPERIENCIA" in text
    assert "warnings" in result.files  # missing translations are reported


def test_prepare_refuses_profile_with_placeholders(root, quant_job, tmp_path):
    template = load_profile(root / "profile.template.yaml")
    with pytest.raises(IncompleteProfileError, match="TODO"):
        prepare_application(quant_job, template, tmp_path)


def test_choose_language(profile, quant_job, spanish_job):
    assert choose_language(quant_job, profile) == "en"
    assert choose_language(spanish_job, profile) == "es"
    assert choose_language(spanish_job, profile, "en") == "en"


# ------------------------------------------------------------------------ LLM


class FakePolisher:
    name = "fake"

    def __init__(self, transform):
        self.transform = transform

    def polish(self, text, *, kind, lang, facts, limits):
        return self.transform(text)


def test_fact_guard_detects_inventions():
    original = "As Data Engineer at UPM Motorsport, I built a simulator."
    sources = "Python pandas"
    assert fact_guard(original, original.replace("built", "created"), sources).ok
    bad = fact_guard(original, original + " It improved speed by 40%.", sources)
    assert not bad.ok and "40" in bad.problems[0]
    bad = fact_guard(
        original, original.replace("a simulator", "a simulator at Goldman Sachs"), sources
    )
    assert not bad.ok and "goldman" in bad.problems[0]


def test_rejected_polish_keeps_template(profile, quant_job, tmp_path):
    baseline = prepare_application(quant_job, profile, tmp_path / "a", today=TODAY)
    liar = FakePolisher(lambda t: t.replace("I built", "I single-handedly built at Google"))
    result = prepare_application(quant_job, profile, tmp_path / "b", polisher=liar, today=TODAY)
    assert any("fact guard" in w for w in result.warnings)
    assert result.files["cover_letter"].read_text() == baseline.files["cover_letter"].read_text()


def test_accepted_polish_is_used(profile, quant_job, tmp_path):
    honest = FakePolisher(lambda t: t.replace("I am writing to apply", "I would like to apply"))
    result = prepare_application(quant_job, profile, tmp_path, polisher=honest, today=TODAY)
    assert "I would like to apply" in result.files["cover_letter"].read_text()
    assert not any("fact guard" in w for w in result.warnings)


def test_failing_backend_falls_back(profile, quant_job, tmp_path):
    def boom(_):
        raise TimeoutError("network down")

    result = prepare_application(
        quant_job, profile, tmp_path, polisher=FakePolisher(boom), today=TODAY
    )
    assert any("failed" in w for w in result.warnings)
    assert result.files["cover_letter"].exists()


def test_anthropic_polisher_request_and_refusal():
    calls = []

    def create(**kwargs):
        calls.append(kwargs)
        stop = "refusal" if "REFUSE" in kwargs["messages"][0]["content"] else "end_turn"
        return SimpleNamespace(
            stop_reason=stop, content=[SimpleNamespace(type="text", text="Polished.")]
        )

    client = SimpleNamespace(beta=SimpleNamespace(messages=SimpleNamespace(create=create)))
    polisher = AnthropicPolisher(model="claude-opus-5-5", client=client)
    assert polisher.polish("Draft.", kind="letter", lang="en", facts="f", limits="") == (
        "Polished."
    )
    assert calls[0]["model"] == "claude-opus-5-5"
    assert calls[0]["fallbacks"] == "default"
    assert "<candidate_facts>" in calls[0]["messages"][0]["content"]
    assert polisher.polish("REFUSE", kind="letter", lang="en", facts="", limits="") == "REFUSE"


def test_get_polisher():
    assert isinstance(get_polisher(None), NullPolisher)
    assert isinstance(get_polisher("none"), NullPolisher)
    with pytest.raises(ValueError):
        get_polisher("gpt")


# ---------------------------------------------------------------------- utils


def test_small_helpers():
    assert slugify("Prácticas Strategy & Operations") == "practicas-strategy-operations"
    assert format_month("2024-10", "en") == "Oct 2024"
    assert format_month("2024-10", "es") == "oct 2024"
    assert format_month("present", "es") == "Actualidad"
    assert lower_first("Built a model") == "built a model"
    assert lower_first("SQL pipelines") == "SQL pipelines"
