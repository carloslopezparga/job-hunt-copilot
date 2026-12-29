"""Render a tailored one-page CV to PDF with reportlab.

Layout: header, summary, education, experience, projects, skills, languages,
achievements. Job-relevant keywords found in the candidate's own bullets are
set in bold; skills that the job mentions are listed first and bolded.

One page is a promise: when everything does not fit, the spacing gets a little
tighter first, and then the bullets that matter least for the job stay out.

The font travels inside the PDF (``fonts/``, made by ``scripts/cv_fonts.py``), so
that a CV looks the same in every reader and nobody's name loses a letter.
"""

from __future__ import annotations

import re
import unicodedata
from collections.abc import Iterator, Mapping
from copy import copy
from dataclasses import asdict, dataclass, field
from functools import cache
from io import BytesIO
from pathlib import Path
from xml.sax.saxutils import escape, quoteattr

from reportlab.lib import colors
from reportlab.lib.enums import TA_RIGHT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import cm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import (
    HRFlowable,
    KeepTogether,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

from jobhunt.generator.tailoring import (
    TailoredItem,
    TailoredProfile,
    date_range,
    grade_in,
    language_name,
)
from jobhunt.profile import localize
from jobhunt.textutils import title_to_say

FONTS = Path(__file__).with_name("fonts")
ACCENT = colors.HexColor("#1F3A5F")
MUTED = colors.HexColor("#4A5A70")  # contact details and dates: 7:1 on white, they have to be read

_HEADINGS = {
    "en": {
        "summary": "Profile",
        "education": "Education",
        "experience": "Experience",
        "projects": "Projects",
        "skills": "Skills",
        "languages": "Languages",
        "achievements": "Achievements",
        "expected": "expected",
        "grade": "Grade",
        "native": "Native",
    },
    "es": {
        "summary": "Perfil",
        "education": "Formación",
        "experience": "Experiencia",
        "projects": "Proyectos",
        "skills": "Habilidades",
        "languages": "Idiomas",
        "achievements": "Logros",
        "expected": "prevista",
        "grade": "Nota media",
        "native": "Nativo",
    },
}


@cache
def _font() -> Mapping[int, int]:
    """Hand the font to reportlab, once. Returns the characters it can draw."""
    faces = [f"Arimo-{style}" for style in ("Regular", "Bold", "Italic", "BoldItalic")]
    for face in faces:
        pdfmetrics.registerFont(TTFont(face, FONTS / f"{face}.ttf"))
    pdfmetrics.registerFontFamily("Arimo", *faces)
    return pdfmetrics.getFont("Arimo-Regular").face.charToGlyph


def _drawable(text: str) -> tuple[str, list[str]]:
    """The text as the font can write it, and the characters that have to stay out."""
    known, out, lost = _font(), [], []
    for char in unicodedata.normalize("NFC", text or ""):
        plain = unicodedata.normalize("NFKD", char)  # ① is a 1, 𝗣 is a P
        if ord(char) in known:
            out.append(char)
        elif char.isspace():
            out.append(" ")
        elif all(ord(c) in known for c in plain):
            out.append(plain)
        elif unicodedata.category(char) not in ("Mn", "Me", "Cc", "Cf", "Sk"):
            lost.append(char)  # something to see, not a mark, a joiner or the skin of an emoji
    fitted = "".join(out)
    return (re.sub(r" {2,}", " ", fitted).strip() if lost else fitted), lost


def _safe(text: str) -> str:
    """Escape for reportlab mini-HTML, without what the font cannot draw."""
    return escape(_drawable(text)[0])


def left_out_characters(tp: TailoredProfile) -> list[str]:
    """Characters of the profile that the CV cannot write, such as an emoji."""

    def texts(value: object) -> Iterator[str]:
        if isinstance(value, str):
            yield value
        elif isinstance(value, Mapping):
            for inner in value.values():
                yield from texts(inner)
        elif isinstance(value, list | tuple):
            for inner in value:
                yield from texts(inner)

    shown = asdict(tp)
    for key in ("job", "window", "keywords", "warnings", "motivation"):
        shown.pop(key, None)
    return list(dict.fromkeys(c for text in texts(shown) for c in _drawable(text)[1]))


def _link(url: str) -> str:
    """An address as people say it, github.com/ana, that opens when it is pressed."""
    url = url.strip()
    shown = re.sub(r"^https?://(www\.)?", "", url).rstrip("/")
    if not re.fullmatch(r"[\w-]+(\.[\w-]+)+(/\S*)?", shown):
        return _safe(url)  # not an address: a user name, a note
    return f"<a href={quoteattr(url if '://' in url else f'https://{url}')}>{_safe(shown)}</a>"


def highlight(text: str, keywords: list[str]) -> str:
    """Escape ``text`` and wrap whole-word keyword matches in <b>…</b>."""
    safe = _safe(text)
    terms = sorted({k for k in keywords if k}, key=len, reverse=True)
    if not terms:
        return safe
    pattern = re.compile(
        r"(?<![\w])(" + "|".join(re.escape(_safe(t)) for t in terms) + r")(?![\w])",
        re.IGNORECASE,
    )
    return pattern.sub(r"<b>\1</b>", safe)


def _styles(tight: bool = False) -> dict[str, ParagraphStyle]:
    _font()
    base = getSampleStyleSheet()["Normal"]
    size, leading = (9.0, 11.0) if tight else (9.3, 12.0)
    body = ParagraphStyle(
        "body", parent=base, fontName="Arimo-Regular", fontSize=size, leading=leading
    )
    return {
        "name": ParagraphStyle(
            "name", parent=body, fontName="Arimo-Bold", fontSize=18, leading=22,
            textColor=ACCENT, spaceAfter=4,  # with less, some readers glue the e-mail to the name
        ),
        "contact": ParagraphStyle("contact", parent=body, fontSize=8.8, textColor=MUTED),
        "heading": ParagraphStyle(
            "heading", parent=body, fontName="Arimo-Bold", fontSize=10.5, leading=13,
            textColor=ACCENT, spaceBefore=5 if tight else 7, spaceAfter=1,
        ),
        "body": body,
        "item": ParagraphStyle("item", parent=body, fontName="Arimo-Bold"),
        "date": ParagraphStyle("date", parent=body, alignment=TA_RIGHT, textColor=MUTED),
        "bullet": ParagraphStyle(
            "bullet", parent=body, leftIndent=11, bulletIndent=2,
            bulletFontName="Arimo-Regular", bulletFontSize=size,
        ),
    }  # fmt: skip


def _contact(tp: TailoredProfile, style: ParagraphStyle, width: float) -> list[Paragraph]:
    """How to reach the candidate: one line, or two with the links in the second."""
    mail = f"<a href={quoteattr(f'mailto:{tp.email}')}>{_safe(tp.email)}</a>" if tp.email else ""
    person = [part for part in (mail, _safe(tp.phone), _safe(tp.location)) if part]
    links = [_link(url) for url in tp.links]
    one = " · ".join(person + links)
    plain = re.sub(r"<[^>]+>", "", one).replace("&amp;", "&")
    fits = pdfmetrics.stringWidth(plain, style.fontName, style.fontSize) <= width
    lines = [one] if fits else [" · ".join(person), " · ".join(links)]
    return [Paragraph(line, style) for line in lines if line]


def _heading(title: str, s: dict[str, ParagraphStyle]) -> list:
    return [
        Paragraph(_safe(title.upper()), s["heading"]),
        HRFlowable(width="100%", thickness=0.6, color=ACCENT, spaceAfter=3),
    ]


def _row(left: str, right: str, s: dict[str, ParagraphStyle], width: float) -> Table:
    table = Table(
        [[Paragraph(left, s["item"]), Paragraph(_safe(right), s["date"])]],
        colWidths=[width * 0.64, width * 0.36],
        hAlign="LEFT",
    )
    table.setStyle(
        TableStyle(
            [
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("LEFTPADDING", (0, 0), (-1, -1), 0),
                ("RIGHTPADDING", (0, 0), (-1, -1), 0),
                ("TOPPADDING", (0, 0), (-1, -1), 1),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 0),
            ]
        )
    )
    return table


def _item_block(
    item: TailoredItem, tp: TailoredProfile, s: dict[str, ParagraphStyle], width: float
) -> KeepTogether:
    lang = tp.lang
    if item.organization:
        left = f"{_safe(item.title)} — {_safe(item.organization)}"
        right = date_range(item.start, item.end, lang)
        if item.location:
            right = f"{right} · {item.location}" if right else item.location
    else:
        left = _safe(item.title)
        if item.url:
            look = f'name="Arimo-Regular" size="8" color="#{MUTED.hexval()[2:]}"'
            left += f" <font {look}>{_link(item.url)}</font>"
        right = date_range(item.start, item.end, lang)
    flow: list = [_row(left, right, s, width)]
    if item.description:
        flow.append(Paragraph(f"<i>{highlight(item.description, tp.keywords)}</i>", s["body"]))
    for bullet in item.bullets:
        flow.append(Paragraph(highlight(bullet, tp.keywords), s["bullet"], bulletText="•"))
    flow.append(Spacer(1, 3))
    return KeepTogether(flow)


def build_cv_story(tp: TailoredProfile, width: float, tight: bool = False) -> list:
    s = _styles(tight)
    h = _HEADINGS.get(tp.lang, _HEADINGS["en"])
    story: list = [Paragraph(_safe(tp.full_name), s["name"]), *_contact(tp, s["contact"], width)]

    if tp.summary:
        story += _heading(h["summary"], s)
        story.append(Paragraph(highlight(tp.summary, tp.keywords), s["body"]))

    story += _heading(h["education"], s)
    for edu in tp.education:
        degree = localize(edu.degree, tp.lang)
        right = date_range(edu.start, edu.end, tp.lang)
        if edu.expected and right:
            right += f" ({h['expected']})"
        flow: list = [_row(f"{_safe(degree)} — {_safe(edu.institution)}", right, s, width)]
        if edu.grade:
            flow.append(
                Paragraph(f"{h['grade']}: {_safe(grade_in(edu.grade, tp.lang))}", s["body"])
            )
        for item in edu.highlights:
            flow.append(
                Paragraph(
                    highlight(localize(item, tp.lang), tp.keywords), s["bullet"], bulletText="•"
                )
            )
        story.append(KeepTogether(flow))

    if tp.experience:
        story += _heading(h["experience"], s)
        story += [_item_block(item, tp, s, width) for item in tp.experience]

    if tp.projects:
        story += _heading(h["projects"], s)
        story += [_item_block(item, tp, s, width) for item in tp.projects]

    skills = [f"<b>{_safe(x)}</b>" for x in tp.skills_highlighted]
    skills += [_safe(x) for x in tp.skills_other]
    if skills:
        story += _heading(h["skills"], s)
        story.append(Paragraph(", ".join(skills), s["body"]))

    if tp.languages:
        story += _heading(h["languages"], s)
        parts = []
        for lang in tp.languages:
            level = h["native"] if lang.level.lower() == "native" else lang.level
            name = language_name(lang.language, tp.lang)
            text = f"<b>{_safe(name[:1].upper() + name[1:])}</b>: {_safe(level)}"
            if lang.certificate:
                text += f" ({_safe(lang.certificate)})"
            parts.append(text)
        story.append(Paragraph(" · ".join(parts), s["body"]))

    if tp.achievements:
        story += _heading(h["achievements"], s)
        for a in tp.achievements:
            story.append(Paragraph(highlight(a, tp.keywords), s["bullet"], bulletText="•"))
    return story


def _draw(tp: TailoredProfile, tight: bool = False) -> tuple[bytes, int]:
    """The PDF and how many pages it takes."""
    side, top = (1.3 * cm, 1.0 * cm) if tight else (1.5 * cm, 1.3 * cm)
    file = BytesIO()
    doc = SimpleDocTemplate(
        file,
        pagesize=A4,
        leftMargin=side,
        rightMargin=side,
        topMargin=top,
        bottomMargin=top,
        title=f"CV — {tp.full_name}",
        author=tp.full_name,
        subject=f"{title_to_say(tp.job.title)} at {tp.job.company}",
        lang=tp.lang,
    )
    frame_padding = 12  # SimpleDocTemplate frames have 6pt padding on each side
    doc.build(build_cv_story(tp, doc.width - frame_padding, tight))
    return file.getvalue(), doc.page


def _drop_least(tp: TailoredProfile) -> str | None:
    """Take out what matters least for this job, and say what it was; None if nothing is left.

    From the entry with the most bullets, its last one: they come with the most relevant first.
    Between equals, from the least relevant entry, or the oldest. No job ever disappears.
    """
    entries = [*tp.experience, *tp.projects]
    most = max((len(e.bullets) for e in entries), default=0)
    if most > 1:
        longest = [e for e in reversed(entries) if len(e.bullets) == most]
        entry = min(longest, key=lambda e: e.relevance)
        return f"{entry.title}: {entry.bullets.pop()}"
    if len(tp.projects) > 1:
        return tp.projects.pop().title  # they are in order of relevance
    if len(tp.achievements) > 1:
        return tp.achievements.pop()
    return None


@dataclass
class RenderedCV:
    pages: int
    left_out: list[str] = field(default_factory=list)  # what did not fit in the pages allowed


def render_cv_pdf(tp: TailoredProfile, path: str | Path, max_pages: int = 1) -> RenderedCV:
    """Write the CV in the pages it may take: tighter if it has to, and then shorter."""
    pdf, pages = _draw(tp)
    if pages > max_pages:
        pdf, pages = _draw(tp, tight=True)
    whole, cut, dropped = (pdf, pages), _copy(tp), []
    while pages > max_pages and (least := _drop_least(cut)):
        dropped.append(least)
        pdf, pages = _draw(cut, tight=True)
    if pages > max_pages:  # not even so: better whole than cut to pieces
        (pdf, pages), dropped = whole, []
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(pdf)
    return RenderedCV(pages, dropped)


def _copy(tp: TailoredProfile) -> TailoredProfile:
    """The same candidate, with lists of its own to cut: the letter still needs the whole ones."""
    new = copy(tp)
    for name in ("experience", "projects"):
        entries = [copy(e) for e in getattr(tp, name)]
        for entry in entries:
            entry.bullets = list(entry.bullets)
        setattr(new, name, entries)
    new.achievements = list(tp.achievements)
    return new
