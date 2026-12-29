"""Cover letters (150-200 words) and LinkedIn notes (<= 300 chars) from Jinja2 templates.

Length is controlled by *removing or adding sentences built from profile.yaml*,
never by padding with invented content. If the profile is too thin to reach the
minimum length, the shorter letter is kept and a warning asks the user to add
real material to their profile.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field

from jinja2 import Environment, PackageLoader, StrictUndefined, select_autoescape

from jobhunt.generator.tailoring import (
    TailoredItem,
    TailoredProfile,
    format_long_month,
    grade_in,
    human_join,
    language_name,
    lower_first,
    place_in,
)
from jobhunt.profile import localize
from jobhunt.textutils import title_to_say, word_count

LETTER_MIN_WORDS = 150
LETTER_MAX_WORDS = 200
NOTE_MAX_CHARS = 300
MAX_LEVEL = 5

_env = Environment(
    loader=PackageLoader("jobhunt.generator", "templates"),
    undefined=StrictUndefined,
    keep_trailing_newline=False,
    autoescape=select_autoescape(["html"]),  # letters and notes are plain text
)

_GREETING = {
    "en": "Dear {company} Hiring Team,",
    "es": "Estimado equipo de selección de {company}:",
}
_SIGNOFF = {"en": "Kind regards,", "es": "Atentamente,"}


@dataclass
class Letter:
    body: str
    text: str  # greeting + body + sign-off
    words: int
    level: int
    warnings: list[str] = field(default_factory=list)


def _clean(text: str) -> str:
    text = re.sub(r"[ \t]+", " ", text)
    text = re.sub(r" +([.,;:])", r"\1", text)
    text = re.sub(r"\.\.+", ".", text)
    paragraphs = [p.strip() for p in re.split(r"\n\s*\n", text) if p.strip()]
    return "\n\n".join(paragraphs)


def _sentence(bullet: str, protected: set[str]) -> str:
    """Turn a CV bullet into a clause: strip trailing period, lower first letter safely."""
    bullet = bullet.strip().rstrip(".")
    first = re.split(r"[\s\-/]", bullet, maxsplit=1)[0].lower()
    return bullet if first in protected else lower_first(bullet)


# Past forms that do not end like the rest: "Built a simulator", «Hice un simulador».
_IRREGULAR_EN = """
    became began bought broke brought built came caught chose cut dealt did drew drove fed felt
    fought found gave got grew had held hit kept knew laid led left lent let lost made meant met
    oversaw overcame paid put ran read rebuilt redid rewrote rode rose said sat saw sent set shot
    shut sold sought spent split spoke spread stood struck swept taught thought threw told took
    understood undertook upheld was went were won wrote
"""
_IRREGULAR_ES = """
    anduve atraje compuse conduje deduje di dije dispuse doy estuve estoy expuse fui he hice
    impuse induje intervine introduje mantuve obtuve produje propuse pude puse quise reduje
    retuve sostuve soy supe supuse traduje traje tuve vi vine voy
"""
_IRREGULAR = {"en": set(_IRREGULAR_EN.split()), "es": set(_IRREGULAR_ES.split())}


def _says_what_you_did(line: str, lang: str) -> bool:
    """Whether a line of the CV can follow an "I": "Built…" can, "Responsible for…" cannot."""
    words = re.findall(r"[^\W\d_]+", line.lower())
    while words and (words[0].endswith("ly") if lang == "en" else words[0] in ("me", "les", "lo")):
        words = words[1:]  # "Successfully led", «Me encargué»
    if not words:
        return False
    first, second = words[0], words[1] if len(words) > 1 else ""
    if first in _IRREGULAR[lang]:
        return True
    if lang == "en":
        return first.endswith("ed") or (first in ("co", "re") and _says_what_you_did(second, lang))
    if first.endswith(("é", "í")):
        return True
    # «Coordino el equipo» is what somebody does; «Desarrollo de una web» is not
    return first.endswith("o") and second not in ("de", "del", "a", "al", "en", "y")


def _language_phrase(tp: TailoredProfile) -> str:
    parts = []
    for lang in tp.languages:
        level = lang.level
        if level.lower() == "native":
            level = "nativo" if tp.lang == "es" else "native"
        detail = f"{level}, {lang.certificate}" if lang.certificate else level
        parts.append(f"{language_name(lang.language, tp.lang)} ({detail})")
    return human_join(parts, tp.lang)


def _came_before(other: TailoredItem, told: TailoredItem) -> bool:
    """Whether a letter that has told one experience can say that the other was "previously"."""
    return bool(other.start and told.start) and other.start < told.start


def letter_context(tp: TailoredProfile) -> dict:
    lang = tp.lang
    protected = {s.lower() for s in [*tp.skills_highlighted, *tp.skills_other, *tp.keywords]}
    edu = tp.education[0]
    grad = ""
    if edu.end and re.fullmatch(r"\d{4}-\d{2}", edu.end):
        grad = edu.end[:4]
    # Letters never mix languages: sentences without a translation are left out.
    usable_exp = [e for e in tp.experience_to_tell if e.translated_bullets()]
    exp = usable_exp[0] if usable_exp else None
    others = usable_exp[1:]
    usable_projects = [p for p in tp.projects if p.translated_bullets()]
    project = usable_projects[0] if usable_projects else None
    skills = tp.skills_highlighted[:5]
    return {
        "level": MAX_LEVEL,
        "job": tp.job,
        "title": title_to_say(tp.job.title),
        "degree": localize(edu.degree, lang),
        "institution": edu.institution,
        "place": lambda name: place_in(name, lang),
        "graduated": tp.graduated,
        "grad": grad,
        "grade": grade_in(edu.grade, lang),
        "exp": exp,
        "exp_bullets": [_sentence(b, protected) for b in (exp.translated_bullets() if exp else [])],
        "other_exp": others[0] if others else None,
        "previously": bool(others) and _came_before(others[0], exp),
        "other_exp_bullet": (
            _sentence(others[0].translated_bullets()[0], protected) if others else ""
        ),
        "project": project,
        "project_bullets": [
            _sentence(b, protected) for b in (project.translated_bullets() if project else [])
        ],
        "skills": human_join(skills, lang),
        "languages": _language_phrase(tp),
        "achievement": (
            tp.achievements_translated[0].rstrip(".") if tp.achievements_translated else ""
        ),
        "motivation": tp.motivation if tp.motivation_translated else "",
        "window": tp.window,
        "window_open": bool(tp.window) and tp.window.start <= tp.today,
        "window_start": format_long_month(tp.window.start, lang) if tp.window else "",
        "window_end": format_long_month(tp.window.end, lang) if tp.window else "",
    }


def render_letter(tp: TailoredProfile) -> Letter:
    template = _env.get_template(f"cover_letter.{tp.lang}.j2")
    context = letter_context(tp)
    candidates: list[tuple[int, str, int]] = []
    for level in range(1, MAX_LEVEL + 1):
        body = _clean(template.render(**{**context, "level": level}))
        candidates.append((level, body, word_count(body)))

    within = [c for c in candidates if LETTER_MIN_WORDS <= c[2] <= LETTER_MAX_WORDS]
    warnings: list[str] = []
    if within:
        level, body, words = within[-1]  # richest letter that fits
    else:
        short_enough = [c for c in candidates if c[2] <= LETTER_MAX_WORDS]
        level, body, words = short_enough[-1] if short_enough else candidates[0]
        if words < LETTER_MIN_WORDS:
            warnings.append(
                f"cover letter has {words} words (< {LETTER_MIN_WORDS}): the profile does not "
                "contain enough relevant material. Add real bullets/projects/motivations to "
                "profile.yaml rather than padding the letter."
            )
        else:
            warnings.append(
                f"cover letter has {words} words (> {LETTER_MAX_WORDS}): shorten long bullets "
                "or motivations in profile.yaml, or trim it by hand."
            )
    told = [
        *context["exp_bullets"][:2],
        context["other_exp_bullet"],
        *context["project_bullets"][:2],
    ]
    for line in dict.fromkeys(told):
        if line and line in body and not _says_what_you_did(line, tp.lang):
            example = "Built…, Led…" if tp.lang == "en" else "Desarrollé…, Coordiné…"
            warnings.append(
                f'the cover letter does not read well at "{line[:60]}": in profile.yaml, start '
                f"that line with what you did ({example})"
            )
    greeting = _GREETING[tp.lang].format(company=tp.job.company)
    text = f"{greeting}\n\n{body}\n\n{_SIGNOFF[tp.lang]}\n{tp.full_name}\n"
    return Letter(body=body, text=text, words=words, level=level, warnings=warnings)


def render_linkedin_note(tp: TailoredProfile) -> tuple[str, list[str]]:
    lang = tp.lang
    edu = tp.education[0]
    field_name = localize(edu.field_of_study, lang) or localize(edu.degree, lang)
    exp = next(iter(tp.experience_to_tell), None)
    if exp:
        highlight = (
            f"experiencia relevante: {exp.title} en {place_in(exp.organization, lang)}"
            if lang == "es"
            else f"relevant experience: {exp.title} at {exp.organization}"
        )
    else:
        highlight = ""
    context = {
        "job": tp.job,
        "title": title_to_say(tp.job.title),
        "graduated": tp.graduated,
        "first_name": tp.first_name,
        "field": field_name,
        "field_article": "an" if field_name[:1].lower() in "aeiou" else "a",
        "school": place_in(edu.short_name or edu.institution, lang),
        "highlight": highlight,
    }
    template = _env.get_template(f"linkedin_note.{lang}.j2")
    notes = [_clean(template.render(**context, level=lvl)) for lvl in (3, 2, 1)]
    for note in notes:
        if len(note) <= NOTE_MAX_CHARS:
            return note, []
    return notes[-1], [
        f"LinkedIn note is {len(notes[-1])} characters (limit {NOTE_MAX_CHARS}); shorten it by hand"
    ]
