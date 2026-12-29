"""Spot human-language requirements in postings ("Italian Fluent", "Portuguese speaking",
"French Market") and compare them with the languages in the profile.

A language is only a *requirement* when the text asks for it with a proficiency phrase that is
not softened ("a plus", "nice to have", "valorable"...). One sentence can do both: "fluent in
German (French is a plus)" asks for German. Of "French, Spanish or German" one is enough. A
market asks for its language in the title ("Sales Intern, French Market"); in the description it
is mostly where the company sells ("the leader in the German market"). And whoever writes a whole
posting in German wants somebody who can read it.
"""

from __future__ import annotations

import re
from collections import Counter

from jobhunt.profile import Profile
from jobhunt.textutils import fold

# canonical name -> spellings (accent-folded) in English and Spanish
LANGUAGE_NAMES: dict[str, list[str]] = {
    "English": ["english", "ingles"],
    "Spanish": ["spanish", "espanol", "castellano"],
    "French": ["french", "frances"],
    "German": ["german", "aleman"],
    "Italian": ["italian", "italiano"],
    "Portuguese": ["portuguese", "portugues"],
    "Dutch": ["dutch", "neerlandes", "holandes"],
    "Catalan": ["catalan"],
    "Polish": ["polish", "polaco"],
    "Swedish": ["swedish", "sueco"],
    "Danish": ["danish", "danes"],
    "Norwegian": ["norwegian", "noruego"],
    "Finnish": ["finnish", "finlandes"],
    "Russian": ["russian", "ruso"],
    "Czech": ["czech", "checo"],
    "Greek": ["greek", "griego"],
    "Romanian": ["romanian", "rumano"],
    "Turkish": ["turkish", "turco"],
    "Arabic": ["arabic", "arabe"],
    "Chinese": ["chinese", "mandarin", "cantonese", "chino"],
    "Japanese": ["japanese", "japones"],
    "Korean": ["korean", "coreano"],
    "Hindi": ["hindi"],
}
_CANONICAL = {alias: name for name, aliases in LANGUAGE_NAMES.items() for alias in aliases}
_LANG = "(" + "|".join(sorted(map(re.escape, _CANONICAL), key=len, reverse=True)) + ")"

# "German", "German and English", "English as well as French or Dutch"
_AND = r"(?:,|/|&|\band\b|\bor\b|\by\b|\bo\b|\bas well as\b)"
_LIST = (
    rf"((?:\bboth\s+|\beither\s+)?{_LANG}"
    rf"(?:\s*{_AND}+(?:\s*(?:\band\b|\bor\b))?\s*(?:in\s+)?(?:either\s+)?{_LANG})*)"
)
# The language of somebody, and not what is German: "in German with customers", but not
# "in the German public sector", "strong French market presence" or "German work permit required".
_END = (
    r"(?=\W*(?:$|[,;:()]|(?:and|with|to|so|at|for|is|are|on|as|when|while|if|that|because|"
    r"skills?|languages?|communication|proficiency|fluency|level|fluently|both|written|spoken|"
    r"verbal|orally|oral|c1|c2|native|required|mandatory|must|essential|needed|necessary)\b))"
)

_LEVEL = (
    r"(?:fluent|fluently|fluency|native|mother tongue|bilingual|proficient|proficiency|"
    r"speaking|speaker|speakers|spoken|b2|c1|c2|fluido|fluida|nativo|nativa|avanzado|avanzada|alto|"
    r"bilingue|language skills?|written and spoken|business level)"
)
_BETWEEN = r"(?:(?:at|a|an|is|are|in|full|work|working|professional|business|and|language)\W+){0,4}"
_MARKET = re.compile(rf"(?<![\w]){_LIST}\W+(?:\w+\W+){{0,1}}(?:market|markets)(?![\w])")
_PATTERNS = [
    # "Italian fluent", "Portuguese speaking", "French (native)", "French: full professional
    # proficiency", "German and English at work proficiency level"
    re.compile(rf"(?<![\w]){_LIST}\W+(?:\w+\W+|{_BETWEEN})?{_LEVEL}(?![\w])"),
    # "Italian-speaking", "French speaker"
    re.compile(rf"(?<![\w]){_LIST}[\s-]+(?:speaking|speaker|speakers|hablante)"),
    # "French is mandatory", "business-level Korean required", "German (spoken) must be flawless"
    re.compile(
        rf"(?<![\w]){_LIST}(?:\W+(?:language|skills?|level|fluency))?\s*(?:\([^)]*\))?\W+"
        r"(?:(?:is|are|es|son)\W+)?(?:(?:also|both|absolutely|strictly|strongly)\W+)?"
        r"(?:required|mandatory|a must|must|essential|compulsory|necessary|needed|"
        r"imprescindible|obligatori[oa]|requerid[oa])(?![\w])"
    ),
    # "communication skills in English and French", "communicate confidently in both English and
    # German", "manage stakeholder interactions in German", "both written and verbal in Italian"
    re.compile(
        r"(?<![\w])(?:skills?|communicat\w+|confidently|fluently|interactions?|workshops?|"
        r"presentations?|conversations?|discussions?|negotiations?|negotiate|agreements|"
        r"written|spoken|verbal|verbally|oral|orally)\W+"
        rf"(?:\([^)]*\)\W+)?in\s+{_LIST}{_END}"
    ),
    # "flawless English and German", "you speak both French and English"
    re.compile(
        r"(?<![\w])(?:flawless|excellent|perfect|impeccable|outstanding|strong|advanced|"
        rf"speak|speaks)\s+(?:fluent\s+)?{_LIST}{_END}"
    ),
    # "imprescindible francés", "se requiere alemán", "hablas con soltura italiano", "puedes
    # comunicarte en holandés"
    re.compile(
        r"(?<![\w])(?:imprescindible|obligatorio|necesario|requisito|requerimos|"
        r"se (?:requiere|exige|necesita|pide)|hablas?|hablar|hable|dominas?|domine|dominar|"
        r"(?:comunicar\w*|desenvolver\w*|trabajar|oral|orales|verbal|verbales|escritas?),? en)"
        r"(?:\W+(?:con (?:soltura|fluidez)|perfectamente|bien|fluidamente|el|un|tanto|saber|hablar|"
        rf"de|muy|buen|alto|nivel))*\W+{_LIST}(?![\w])"
    ),
]
# "fluent in Italian", "native Spanish", "bilingual French/German", "dominio del italiano":
# right after the trigger, filler words may link the languages named ("fluent in German and
# English"); any other word ends the list ("cloud native company ... French Quarter").
_TRIGGER = re.compile(
    r"(?<![\w])(?:fluent|fluency|native|proficient|proficiency|bilingual|mother tongue|"
    r"command|knowledge|fluidez|soltura|dominio|conocimientos?|nivel \w+|c[12] level)(?![\w])"
    r"(?=(.{0,80}))"
)  # lookahead: may overlap
_FILLER = {
    "in", "of", "en", "de", "del", "both", "level", "written", "spoken", "verbal", "and", "or",
    "y", "e", "o", "business", "professional", "working", "strong", "good", "excellent", "el",
    "la", "al", "a", "the", "also", "either", "as", "well", "tanto", "como", "hablado", "escrito",
    "oral", "alto", "avanzado", "perfecto", "fluido", "idioma", "lengua",
}  # fmt: skip
_SOFTENERS = re.compile(
    r"\b(plus|bonus|nice to have|nice-to-have|advantage(?:ous)?|desirable|preferred|valued|"
    r"an asset|ideally|ventaja|valorable|valorar|valorara|se valora|deseable|beneficial|"
    r"optional|opcional|not required|isn't required|no \w+ (?:is )?(?:required|needed|necessary)|"
    r"no es necesario|no need|not need|don't need|lessons|classes|clases)\b"
)
# One sentence can ask for a language and like another: "fluent in German (French is a plus)",
# "Dutch is required, German preferred", "English and Danish, other languages are a plus",
# "native Italian, plus fluent English".
_ASKED = "|".join(
    rf"(?<=(?<!not )(?<!n't )\b{word})" for word in ("required", "mandatory", "essential", "a must")
)
_CLAUSES = re.compile(
    rf"\((?!s\))|(?<!\(s)\)|(?:{_ASKED})(?!\s*:)\W+"
    r"|(?<!\bor)(?<!\bany),?\s+(?=(?:(?:with|and|any|an)\s+)*(?:other|additional|further)\s+"
    r"(?:\w+\s+)?languages?\b)"
    r"|\W+plus\W+(?=(?:native|fluent|fluency|bilingual|business|professional|strong|good|excellent|"
    r"familiarity|experience|knowledge)\b)"
    rf"|\W+(?:[ye]\s+)?(?=(?:valorable|deseable|se valorar?a?)\W+(?:\w+\W+){{0,4}}{_LANG})"
)
_SOFT_WORDS = {
    "a", "an", "is", "are", "but", "not", "strong", "strongly", "highly", "very", "big", "huge",
    "major", "great", "real", "also", "would", "be", "considered", "as", "plus", "bonus", "nice",
    "to", "have", "advantage", "desirable", "preferred", "valued", "asset", "optional", "required",
    "essential", "mandatory", "necessary", "ideally", "beneficial", "un", "es", "opcional",
    "valorable", "deseable",
}  # fmt: skip
_ANY_LANGUAGE = re.compile(rf"(?<![\w]){_LANG}")
_ONE_OF = re.compile(r"\b(?:one (?:or more )?of|at least one|any of|another|other|additional)\b")
_SENTENCES = re.compile(r"[.\n;•!?]+|\s-\s|\s\*\s")

_ORDER = ["a1", "a2", "b1", "b2", "c1", "c2", "native"]
MIN_LEVEL = "b2"  # below this a language does not cover a requirement


def _groups(names: str) -> list[tuple[str, ...]]:
    """'english as well as french or dutch' -> [(English,), (French, Dutch)]: one of each."""
    found: list[tuple[str, ...]] = []
    for part in re.split(r"\band\b|&|\by\b|\bas well as\b", names):
        langs = tuple(dict.fromkeys(_CANONICAL[m] for m in re.findall(_LANG, part)))
        if len(langs) > 1 and re.search(r"\b(?:or|o|either)\b", part):
            found.append(langs)
        else:
            found += [(lang,) for lang in langs]
    return found


def _clauses(sentence: str) -> list[str]:
    """The parts of a sentence that ask for something, without the ones about what is liked."""
    if not _SOFTENERS.search(sentence):
        return [sentence]
    parts, start, inside = [], 0, False  # inside brackets
    for m in _CLAUSES.finditer(sentence):
        parts.append((sentence[start : m.start()], inside))
        start, inside = m.end(), m.group() == "(" or (inside and m.group() != ")")
    parts.append((sentence[start:], inside))
    liked: list[bool] = []
    for i, (part, inside) in enumerate(parts):
        liked.append(bool(_SOFTENERS.search(part)) or (inside and liked[i - 1]))
        if liked[i] and not set(re.findall(r"[a-z]+", part)) - _SOFT_WORDS:
            # "French (preferred)", "Arabic (spoken and written) is a plus": it is about that one
            before = next((k for k in range(i)[::-1] if _ANY_LANGUAGE.search(parts[k][0])), i)
            liked[before] = True
    return [part for (part, _), it_is in zip(parts, liked, strict=True) if not it_is]


def language_groups(text: str, *, title: bool = False) -> list[tuple[str, ...]]:
    """What the text requires, in order of appearance: one language of each group."""
    patterns = [*_PATTERNS, _MARKET] if title else _PATTERNS
    found: dict[tuple[str, ...], None] = {}
    # "with professional polish": in lower case it is not the one of Poland
    sentences = _SENTENCES.split(fold(re.sub(r"\bpolish\b", " ", text or "")))
    for part in (p for s in sentences if _ANY_LANGUAGE.search(s) for p in _clauses(s)):
        groups = [g for pattern in patterns for m in pattern.finditer(part)
                  for g in _groups(m.group(1))]  # fmt: skip
        for m in _TRIGGER.finditer(part):
            named = []
            for word in re.findall(r"[a-z]+|[,/&]", m.group(1)):
                if word not in _CANONICAL and word not in _FILLER and word not in ",/&":
                    break
                named.append(word)
            groups += _groups(" ".join(named))
        if _ONE_OF.search(part) and len({lang for g in groups for lang in g}) > 1:
            groups = [tuple(dict.fromkeys(lang for g in groups for lang in g))]
        # "English or German" and "German" in one sentence: the same request, told twice
        for g in groups:
            if not any(set(g) < set(other) for other in groups):
                found.setdefault(g, None)
    return list(found)


def required_languages(text: str, *, title: bool = False) -> list[str]:
    """Canonical names of the languages the text requires (in order of appearance)."""
    return list(dict.fromkeys(lang for g in language_groups(text, title=title) for lang in g))


# The most common words of each language that are not words of the others.
_COMMON_WORDS = {
    "English": "the and to for with you our your are this",
    "Spanish": "de la el los las y en para con una que del",
    "French": "de la le les et des en pour vous une dans nous",
    "German": "und der die das mit fur du wir ein eine den von zu im",
    "Italian": "di e il la per con che un una del della nel",
    "Portuguese": "de e o a para com que uma do da em os",
    "Dutch": "de het en van een je voor met wij op zijn bij",
}
_COMMON = {name: words.split() for name, words in _COMMON_WORDS.items()}
_ENOUGH_WORDS = 60
_ENGLISH_PART = 0.05  # with this share of English words, part of the posting is in English
_CLEAR = 0.12  # and with this one of another language, that is the one


def written_in(text: str) -> str:
    """The language of a posting; English if there is a doubt, or a version in English."""
    words = Counter(re.findall(r"[a-z]+", fold(text or "")))
    total = words.total()
    if total < _ENOUGH_WORDS:
        return "English"
    share = {name: sum(words[w] for w in common) / total for name, common in _COMMON.items()}
    best = max(share, key=lambda name: share[name])
    return best if share["English"] < _ENGLISH_PART and share[best] > _CLEAR else "English"


_WORD_LEVELS = {
    "native": "native", "nativo": "native", "mother tongue": "native", "bilingual": "native",
    "fluent": "c1", "advanced": "c1", "avanzado": "c1", "proficient": "c1", "upper": "b2",
    "intermediate": "b1", "intermedio": "b1", "basic": "a2", "basico": "a2",
}  # fmt: skip


def _level_rank(level: str) -> int:
    key = fold(level).strip()
    if "todo" in key:  # not filled in yet: do not penalise the offer for it
        return len(_ORDER)
    for word, mapped in _WORD_LEVELS.items():
        if key.startswith(word):
            return _ORDER.index(mapped)
    for i, name in enumerate(_ORDER):
        if key.startswith(name):
            return i
    return -1


def spoken_languages(profile: Profile) -> set[str]:
    """Canonical names of the languages the profile covers at B2 or better."""
    spoken = set()
    for item in profile.languages:
        name = _CANONICAL.get(fold(item.language).strip())
        if name and _level_rank(item.level) >= _ORDER.index(MIN_LEVEL):
            spoken.add(name)
    return spoken


def missing_languages(title: str, description: str, profile: Profile) -> list[str]:
    """Languages the posting requires that the profile does not cover; of "French or German",
    neither."""
    have = spoken_languages(profile)
    asked = dict.fromkeys([*language_groups(title, title=True), *language_groups(description)])
    alone = {g[0] for g in asked if len(g) == 1}  # with German, "French or German" is told
    return [
        " or ".join(g) for g in asked if not have & set(g) and (len(g) == 1 or not alone & set(g))
    ]
