"""Small, dependency-free text helpers: HTML to text, keyword matching, heuristics."""

from __future__ import annotations

import html
import re
import unicodedata
from functools import lru_cache
from html.parser import HTMLParser

_BLOCK_TAGS = {"p", "div", "br", "h1", "h2", "h3", "h4", "h5", "h6", "ul", "ol", "tr", "section"}


class _TextExtractor(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.parts: list[str] = []
        self._skip = 0

    def handle_starttag(self, tag: str, attrs) -> None:  # noqa: ANN001
        if tag in ("script", "style"):
            self._skip += 1
        elif tag == "li":
            self.parts.append("\n- ")
        elif tag in _BLOCK_TAGS:
            self.parts.append("\n")

    def handle_endtag(self, tag: str) -> None:
        if tag in ("script", "style") and self._skip:
            self._skip -= 1
        elif tag in _BLOCK_TAGS or tag == "li":
            self.parts.append("\n")

    def handle_data(self, data: str) -> None:
        if not self._skip:
            self.parts.append(data)


def html_to_text(raw: str | None, *, escaped: bool = False) -> str:
    """Convert (optionally HTML-escaped) HTML to readable plain text."""
    if not raw:
        return ""
    if escaped:
        raw = html.unescape(raw)
    parser = _TextExtractor()
    parser.feed(raw)
    parser.close()
    return tidy("".join(parser.parts))


_INVISIBLE = re.compile("[\u200b\u2060\ufeff]")  # they take no space, and are pasted unseen
_LONE_BULLET = re.compile(r"^[-•](?:\n+[-•])*\n+(?:[-•] )?", re.M)
_BULLETS_APART = re.compile(r"(^[-•] .+\n)\n+(?=[-•] )", re.M)


def tidy(text: str) -> str:
    """A posting as somebody would type it: one kind of space, a blank line at most, each bullet
    on the line of its text and a list in one piece."""
    text = _INVISIBLE.sub("", text.replace("\xa0", " ").replace("\r", ""))
    text = re.sub(r"[ \t]+", " ", text)
    text = re.sub(r" *\n *", "\n", text)
    text = _LONE_BULLET.sub("- ", text)  # <li><p>...</p></li>
    text = _BULLETS_APART.sub(r"\1", text)
    return re.sub(r"\n{3,}", "\n\n", text).strip()


_COMBINING = re.compile(r"[\u0300-\u036f]")
# Letters that are not another one with an accent: Wrocław, København, Straße.
_LETTERS = {
    "ł": "l", "Ł": "l", "ø": "o", "Ø": "o", "đ": "d", "Đ": "d", "ð": "d", "ı": "i",
    "ß": "ss", "æ": "ae", "Æ": "ae", "œ": "oe", "Œ": "oe",
}  # fmt: skip
_OTHER_LETTER = re.compile(f"[{''.join(_LETTERS)}]")


@lru_cache(maxsize=512)  # one description is folded once, not once per keyword
def fold(text: str) -> str:
    """Lowercase and strip accents so 'Prácticas' matches 'practicas'."""
    if text.isascii():
        return text.lower()
    plain = _OTHER_LETTER.sub(lambda m: _LETTERS[m.group()], text)
    return _COMBINING.sub("", unicodedata.normalize("NFKD", plain)).lower()


@lru_cache(maxsize=4096)
def _whole_word(term: str) -> re.Pattern[str]:
    return re.compile(r"(?<![\w])" + re.escape(term) + r"(?![\w])")


def contains_term(text: str, term: str) -> bool:
    """Whole-word, accent- and case-insensitive match (handles 'C++', 'A/B', 'M&A')."""
    term_f, text_f = fold(term).strip(), fold(text)
    # most terms are not there at all, and that is much quicker to see
    return bool(term_f) and term_f in text_f and bool(_whole_word(term_f).search(text_f))


def find_terms(text: str, terms: list[str]) -> list[str]:
    """Return the subset of ``terms`` present in ``text`` (original spelling, in order)."""
    return [t for t in terms if contains_term(text, t)]


def normalize_key(text: str) -> str:
    """Aggressive normalization for duplicate detection."""
    text = fold(text)
    text = re.sub(r"[\(\)\[\],/|\-–—:]+", " ", text)
    return re.sub(r"\s+", " ", text).strip()


INTERNSHIP_TERMS = [
    "intern",
    "interns",
    "internship",
    "internships",
    "summer analyst",
    "summer associate",
    "off-cycle",
    "off cycle",
    "industrial placement",
    "placement year",
    "working student",
    "werkstudent",
    "praktikum",
    "stagiaire",
    "praktikant",
    "praktikantin",
    "practicas",
    "practicante",
    "becario",
    "becaria",
    "beca",
    "becas",
    "trainee",
    "co-op",
    "stagiair",
    "stagista",
    "tirocinio",
    "estagio",
    "estagiario",
    "estagiaria",
]
# French and Italian for "internship", and also an English word ("early stage", "stage manager"):
# only as the first word of a title, or with what goes with it in a French one.
_STAGE = re.compile(
    r"^\W*(?:offre de )?stage\b(?! manager| hand| technician)|\bstage\b.*\b(?:h/f|f/h|m/f|m/w)\b"
)

REMOTE_TERMS = ["remote", "remoto", "teletrabajo", "work from home", "fully distributed"]


# "(m/w/d)", "(x/f/m)", "(H/F)", "(all genders)": the notice that anyone can apply
_FOR_ANYONE = re.compile(
    r"\s*[(\[]\s*(?:[mfwvhdxn*](?:\s*[/|,]\s*[mfwvhdxn*]){1,3}|(?:all|alle|any)\s+genders?|gn)\s*[)\]]"
    r"|\s*(?:[-–—|,]\s*)?(?<![\w/])[mfwh]/[mfwh](?:/[dxn*])?(?![\w/])",
    re.I,
)


def title_to_say(title: str) -> str:
    """A job title as a person writes it in a letter, without the notice that anyone can apply."""
    said = re.sub(r"\s+", " ", _FOR_ANYONE.sub("", title))
    said = re.sub(r"([(\[]) | (?=[)\],])", r"\1", said)  # "( Global Customers)", "Analyst , Risk"
    return said.strip(" -–—|,") or title


def looks_like_internship(*texts: str) -> bool:
    return any(contains_term(t, term) for t in texts if t for term in INTERNSHIP_TERMS)


def title_of_internship(title: str) -> bool:
    return looks_like_internship(title) or bool(_STAGE.search(fold(title)))


def looks_remote(*texts: str) -> bool:
    return any(contains_term(t, term) for t in texts if t for term in REMOTE_TERMS)


_SPANISH_HINTS = {"de", "la", "el", "los", "las", "y", "en", "para", "con", "por", "una", "que"}
_ENGLISH_HINTS = {"the", "and", "of", "to", "in", "for", "with", "you", "we", "our", "a", "is"}


def guess_language(text: str) -> str:
    """Very small stopword-based detector: returns 'es' or 'en'."""
    words = re.findall(r"[a-záéíóúñ]+", (text or "").lower())
    es = sum(w in _SPANISH_HINTS for w in words)
    en = sum(w in _ENGLISH_HINTS for w in words)
    return "es" if es > en else "en"


def word_count(text: str) -> int:
    return len(re.findall(r"\b[\w'’-]+\b", text))


# ------------------------------------------------------------------ role matching

_STEM_SUFFIXES = ("ings", "ing", "ers", "er", "ants", "ant", "ancy", "es", "s", "e")
# Spellings a plain stemmer cannot unify, mapped onto the form used in profiles.
_ROLE_VARIANTS = {
    "data science": ["data scientist"],
    "data scientist": ["data science"],
    "machine learning": ["ml engineer", "ml"],
    "quant": ["quantitative"],
    "quantitative": ["quant"],
    "software engineer": ["software developer", "software development"],
    "artificial intelligence": ["ai"],
}


@lru_cache(maxsize=4096)
def _stem(word: str) -> str:
    """Crude suffix stripper so 'engineering', 'engineers' and 'engineer' share a root."""
    while True:  # repeat so 'engineering' and 'engineer' both end at 'engin'
        for suffix in _STEM_SUFFIXES:
            if len(word) - len(suffix) >= 4 and word.endswith(suffix):
                word = word[: -len(suffix)]
                break
        else:
            return word


@lru_cache(maxsize=256)
def _stems(text: str) -> str:
    """' softwar engin intern ': with spaces around, a run of words is a piece of the text."""
    return "".join(f" {_stem(w)}" for w in re.findall(r"[a-z0-9+#]+", fold(text))) + " "


def find_roles(text: str, roles: list[str]) -> list[str]:
    """Roles from the profile present in ``text`` by word root or known variant, so
    'Software Engineering Intern' matches 'software engineer'. Returns the profile spelling."""
    words = _stems(text)
    found = []
    for role in roles:
        variants = [role, *_ROLE_VARIANTS.get(fold(role).strip(), [])]
        if any(_stems(v).strip() and _stems(v) in words for v in variants):
            found.append(role)
    return found
