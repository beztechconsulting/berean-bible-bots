#!/usr/bin/env python3
"""Generate a reading-and-translation page for a course session from the OT corpus.

The page shows the Hebrew text of a passage verse by verse (pointed, with the
accents switchable off), a per-word parsing layer that students can reveal
after attempting the verse themselves, and a translation workspace for each
verse.  It is the standing "Reading" agenda item of the syntax course (bhs-*),
and works for any Hebrew passage in data/processed/words.parquet (TAHOT).

Usage:
    python scripts/site/build_reading_page.py <course-id> <session-number> "<Book C:V[-V]>" \\
        [--title "Heading"] [--instructions "..."] [--out reading-xyz.html]

Examples:
    python scripts/site/build_reading_page.py bhs-2027.1 1 "Ruth 1:1-5"
    python scripts/site/build_reading_page.py bhs-2027.1 3 "Genesis 22:1-8" --title "The Akedah"

The file is written into data/courses/<group>/<course-id>/session-NN/ and its
name is printed; reference it from session.yml as

    reading:
      - name: "Ruth 1:1–5"
        description: "..."
        passage: "Ruth 1:1–5"
        file: "reading-ruth-1-1-5.html"

Standards: docs/policies/session-content-pages.md (self-contained, responsive,
light/dark tokens, Noto Serif Hebrew); mkdocs_src/standards/language.md (no
transliteration — the TAHOT transliteration column is never emitted).
"""

from __future__ import annotations

import argparse
import html
import re
import sys
import unicodedata
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import pandas as pd

_REPO = Path(__file__).resolve().parents[2]
_WORDS_PARQUET = _REPO / "data" / "processed" / "words.parquet"
_COURSES_DIR = _REPO / "data" / "courses"

# Book name / abbreviation → TAHOT book_id.  Keys are lower-case, no dots.
_BOOK_IDS: dict[str, str] = {}
_BOOK_TABLE: list[tuple[str, tuple[str, ...]]] = [
    ("Gen", ("genesis", "gen", "ge", "gn")),
    ("Exo", ("exodus", "exo", "exod", "ex")),
    ("Lev", ("leviticus", "lev", "le", "lv")),
    ("Num", ("numbers", "num", "nu", "nm", "nb")),
    ("Deu", ("deuteronomy", "deu", "deut", "dt")),
    ("Jos", ("joshua", "jos", "josh", "jsh")),
    ("Jdg", ("judges", "jdg", "judg", "jg", "jgs")),
    ("Rut", ("ruth", "rut", "ru", "rth")),
    ("1Sa", ("1samuel", "1sam", "1sa", "1sm", "isamuel")),
    ("2Sa", ("2samuel", "2sam", "2sa", "2sm", "iisamuel")),
    ("1Ki", ("1kings", "1kgs", "1ki", "1kg", "ikings")),
    ("2Ki", ("2kings", "2kgs", "2ki", "2kg", "iikings")),
    ("1Ch", ("1chronicles", "1chr", "1ch", "ichronicles")),
    ("2Ch", ("2chronicles", "2chr", "2ch", "iichronicles")),
    ("Ezr", ("ezra", "ezr")),
    ("Neh", ("nehemiah", "neh", "ne")),
    ("Est", ("esther", "est", "esth")),
    ("Job", ("job", "jb")),
    ("Psa", ("psalms", "psalm", "psa", "ps", "pss")),
    ("Pro", ("proverbs", "pro", "prov", "pr", "prv")),
    ("Ecc", ("ecclesiastes", "ecc", "eccl", "qoheleth", "qoh")),
    ("Sng", ("songofsongs", "song", "sng", "songofsolomon", "canticles", "cant", "ss")),
    ("Isa", ("isaiah", "isa", "is")),
    ("Jer", ("jeremiah", "jer", "je")),
    ("Lam", ("lamentations", "lam", "la")),
    ("Ezk", ("ezekiel", "ezk", "ezek", "eze")),
    ("Dan", ("daniel", "dan", "dn")),
    ("Hos", ("hosea", "hos", "ho")),
    ("Jol", ("joel", "jol", "jl")),
    ("Amo", ("amos", "amo", "am")),
    ("Oba", ("obadiah", "oba", "obad", "ob")),
    ("Jon", ("jonah", "jon", "jnh")),
    ("Mic", ("micah", "mic", "mi")),
    ("Nam", ("nahum", "nam", "nah", "na")),
    ("Hab", ("habakkuk", "hab", "hb")),
    ("Zep", ("zephaniah", "zep", "zeph", "zp")),
    ("Hag", ("haggai", "hag", "hg")),
    ("Zec", ("zechariah", "zec", "zech", "zc")),
    ("Mal", ("malachi", "mal", "ml")),
]
for _bid, _aliases in _BOOK_TABLE:
    for _a in _aliases:
        _BOOK_IDS[_a] = _bid
    _BOOK_IDS[_bid.lower()] = _bid

_BOOK_NAMES: dict[str, str] = {
    "Gen": "Genesis", "Exo": "Exodus", "Lev": "Leviticus", "Num": "Numbers",
    "Deu": "Deuteronomy", "Jos": "Joshua", "Jdg": "Judges", "Rut": "Ruth",
    "1Sa": "1 Samuel", "2Sa": "2 Samuel", "1Ki": "1 Kings", "2Ki": "2 Kings",
    "1Ch": "1 Chronicles", "2Ch": "2 Chronicles", "Ezr": "Ezra", "Neh": "Nehemiah",
    "Est": "Esther", "Job": "Job", "Psa": "Psalms", "Pro": "Proverbs",
    "Ecc": "Ecclesiastes", "Sng": "Song of Songs", "Isa": "Isaiah", "Jer": "Jeremiah",
    "Lam": "Lamentations", "Ezk": "Ezekiel", "Dan": "Daniel", "Hos": "Hosea",
    "Jol": "Joel", "Amo": "Amos", "Oba": "Obadiah", "Jon": "Jonah", "Mic": "Micah",
    "Nam": "Nahum", "Hab": "Habakkuk", "Zep": "Zephaniah", "Hag": "Haggai",
    "Zec": "Zechariah", "Mal": "Malachi",
}

_PASSAGE_RE = re.compile(
    r"^\s*(?P<book>[1-3]?\s*[A-Za-z][A-Za-z ]*?)\.?\s+(?P<ch>\d+)"
    r"(?::(?P<v1>\d+)(?:\s*[-–—]\s*(?P<v2>\d+))?)?\s*$"
)


@dataclass(frozen=True)
class Passage:
    book_id: str
    chapter: int
    verse_from: int | None  # None → whole chapter
    verse_to: int | None

    @property
    def book_name(self) -> str:
        name = _BOOK_NAMES.get(self.book_id, self.book_id)
        # A single psalm is "Psalm 1", the book is "Psalms".
        return "Psalm" if name == "Psalms" else name

    @property
    def label(self) -> str:
        """Human label, e.g. 'Ruth 1:1–5' (en dash) or 'Ruth 1'."""
        if self.verse_from is None:
            return f"{self.book_name} {self.chapter}"
        if self.verse_to is None or self.verse_to == self.verse_from:
            return f"{self.book_name} {self.chapter}:{self.verse_from}"
        return f"{self.book_name} {self.chapter}:{self.verse_from}–{self.verse_to}"

    @property
    def slug(self) -> str:
        """File-name slug, e.g. 'ruth-1-1-5'."""
        parts = [self.book_name.lower().replace(" ", ""), str(self.chapter)]
        if self.verse_from is not None:
            parts.append(str(self.verse_from))
            if self.verse_to is not None and self.verse_to != self.verse_from:
                parts.append(str(self.verse_to))
        return "-".join(parts)


def parse_passage(ref: str) -> Passage:
    """Parse 'Ruth 1:1-5', 'Gen 22:1–8', '1 Sam 3:1' or 'Ruth 1' into a Passage."""
    m = _PASSAGE_RE.match(ref)
    if not m:
        raise ValueError(f"cannot parse passage reference {ref!r}; expected 'Book C:V-V'")
    key = re.sub(r"[\s.]", "", m.group("book")).lower()
    book_id = _BOOK_IDS.get(key)
    if book_id is None:
        raise ValueError(f"unknown Old Testament book {m.group('book').strip()!r}")
    chapter = int(m.group("ch"))
    v1 = int(m.group("v1")) if m.group("v1") else None
    v2 = int(m.group("v2")) if m.group("v2") else None
    if v1 is not None and v2 is not None and v2 < v1:
        raise ValueError(f"verse range runs backwards in {ref!r}")
    return Passage(book_id, chapter, v1, v2)


# ── Hebrew text helpers ───────────────────────────────────────────────────────

_CANTILLATION = {chr(c) for c in range(0x0591, 0x05B0)}  # accents only; vowels start at 05B0
_CANTILLATION.update({"ֽ", "ֿ"})  # meteg, rafe — reading aids, not vowels
_MAQAF = "־"
_SOF_PASUQ = "׃"


def clean_word(raw: str) -> str:
    """Remove TAHOT morpheme separators ('/') and escape characters ('\\')."""
    return str(raw).replace("/", "").replace("\\", "")


def strip_cantillation(text: str) -> str:
    """Remove accents (and meteg/rafe) but keep vowels, dagesh and shin/sin dots."""
    nfd = unicodedata.normalize("NFD", text)
    return unicodedata.normalize("NFC", "".join(c for c in nfd if c not in _CANTILLATION))


def clean_gloss(raw: Any) -> str:
    """Turn TAHOT 'and/ it was' into 'and it was'; '[the] days of' is kept as is."""
    if raw is None or (isinstance(raw, float) and pd.isna(raw)):
        return ""
    return re.sub(r"\s+", " ", str(raw).replace("/", " ")).strip()


# ── Morphology code decoding (OSHB/TAHOT codes, Hebrew only) ──────────────────

_STEMS: dict[str, str] = {
    "q": "Qal", "N": "Niphal", "p": "Piel", "P": "Pual", "h": "Hiphil", "H": "Hophal",
    "t": "Hithpael", "o": "Polel", "O": "Polal", "r": "Hithpolel", "m": "Poel", "M": "Poal",
    "k": "Palel", "K": "Pulal", "Q": "Qal passive", "l": "Pilpel", "L": "Polpal",
    "f": "Hithpalpel", "D": "Nithpael", "j": "Pealal", "i": "Pilel", "u": "Hothpaal",
    "c": "Tiphil", "v": "Hishtaphel", "w": "Nithpalel", "y": "Nithpoel", "z": "Hithpoel",
}
_CONJUGATIONS: dict[str, str] = {
    "p": "qatal (perfect)", "q": "weqatal", "i": "yiqtol (imperfect)", "w": "wayyiqtol",
    "h": "cohortative", "j": "jussive", "v": "imperative", "r": "participle active",
    "s": "participle passive", "a": "infinitive absolute", "c": "infinitive construct",
    # TAHOT extension (not in OSHB): ו + yiqtol continuing a volitive or purpose
    # sequence, e.g. וְיִקְחוּ "so that they may bring" (Num 19:2).
    "u": "weyiqtol",
}
_GENDER = {"m": "m", "f": "f", "c": "c", "b": "c"}
_NUMBER = {"s": "s", "p": "p", "d": "du"}
_STATE = {"a": "abs", "c": "cstr", "d": "det"}
_NOUN_TYPE = {"c": "noun", "p": "proper noun", "g": "gentilic"}
_PRON_TYPE = {
    "p": "personal pronoun", "d": "demonstrative", "i": "interrogative pronoun",
    "f": "indefinite pronoun", "r": "relative pronoun",
}
_ADJ_TYPE = {"a": "adjective", "c": "cardinal number", "o": "ordinal number", "g": "gentilic adjective"}
# TAHOT tags a handful of closed-class words with the cardinal-number code "Ac"
# (אַחַר, בֵּין, מְאֹד …). They are not numerals; label them by lexeme instead.
# Keys are consonantal skeletons (vowels, accents and maqaf removed).
_AC_LEXEMES: dict[str, str] = {
    "אחר": "preposition/adverb (after, behind)", "אחרי": "preposition (after, behind)",
    "בינ": "preposition (between)", "מאד": "adverb (very)", "עוד": "adverb (still, again)",
    "נכח": "preposition (in front of)", "מעל": "adverb (above)",
    "טרמ": "adverb (before, not yet)", "בלתי": "negative particle (except, not)",
    "בלעדי": "preposition (apart from)", "זולתי": "preposition (except)",
    "יחד": "adverb (together)", "יחדו": "adverb (together)",
}
_POINTING_RE = re.compile(r"[\u0591-\u05C7\u05BE]")
_FINAL_LETTERS = str.maketrans("ךםןףץ", "כמנפצ")


def _skeleton(segment: str) -> str:
    """Consonants only, final letters normalized: 'בֵּינְ' → 'בינ', 'בֵּין' → 'בינ'."""
    return _POINTING_RE.sub("", segment).translate(_FINAL_LETTERS)


_PARTICLE_TYPE = {
    "a": "affirmation particle", "d": "definite article", "e": "exhortation particle",
    "i": "interrogative particle", "j": "interjection", "m": "demonstrative", "c": "conjunction",
    "n": "negative particle", "o": "object marker", "r": "relative particle",
}
_SUFFIX_TYPE = {"d": "directional ה", "h": "paragogic ה", "n": "paragogic נ", "p": "pronominal suffix"}


def _pgn(code: str) -> str:
    """'3ms' → '3ms'; 'msa' → 'ms abs'; tolerate missing pieces."""
    if not code:
        return ""
    if code[0].isdigit():
        person = code[0]
        gender = _GENDER.get(code[1], code[1]) if len(code) > 1 else ""
        number = _NUMBER.get(code[2], code[2]) if len(code) > 2 else ""
        return f"{person}{gender}{number}"
    gender = _GENDER.get(code[0], code[0])
    number = _NUMBER.get(code[1], code[1]) if len(code) > 1 else ""
    state = _STATE.get(code[2], "") if len(code) > 2 else ""
    return f"{gender}{number} {state}".strip()


def _describe_segment(seg: str, next_seg: str = "", word_seg: str = "") -> str:
    if not seg:
        return ""
    kind, rest = seg[0], seg[1:]
    if kind == "A" and rest[:1] == "c" and word_seg:
        lexeme = _AC_LEXEMES.get(_skeleton(word_seg))
        if lexeme:
            return lexeme
    if kind == "V":
        stem = _STEMS.get(rest[:1], rest[:1]) if rest else ""
        conj = _CONJUGATIONS.get(rest[1:2], rest[1:2]) if len(rest) > 1 else ""
        return " ".join(p for p in (stem, conj, _pgn(rest[2:])) if p)
    if kind == "N":
        ntype = _NOUN_TYPE.get(rest[:1], "noun") if rest else "noun"
        if rest[:1] == "p":
            return ntype
        return " ".join(p for p in (ntype, _pgn(rest[1:])) if p)
    if kind == "A":
        atype = _ADJ_TYPE.get(rest[:1], "adjective") if rest else "adjective"
        return " ".join(p for p in (atype, _pgn(rest[1:])) if p)
    if kind == "P":
        ptype = _PRON_TYPE.get(rest[:1], "pronoun") if rest else "pronoun"
        return " ".join(p for p in (ptype, _pgn(rest[1:])) if p)
    if kind == "R":
        # TAHOT marks a preposition carrying a pronominal suffix (אֵלָיו) as "Rd"
        # too; only call it an article when a noun or adjective follows.
        if rest[:1] == "d" and next_seg[:1] in ("N", "A"):
            return "preposition + article"
        return "preposition"
    if kind in ("C", "c"):
        return "conjunction"
    if kind == "D":
        return "adverb"
    if kind == "T":
        return _PARTICLE_TYPE.get(rest[:1], "particle") if rest else "particle"
    if kind == "S":
        stype = _SUFFIX_TYPE.get(rest[:1], "suffix") if rest else "suffix"
        return " ".join(p for p in (stype, _pgn(rest[1:])) if p)
    return seg


def describe_morph(code: Any, word: str = "") -> str:
    """Decode a TAHOT/OSHB morphology code into a short parse.

    'HC/Vqw3ms' → 'conjunction + Qal wayyiqtol 3ms'; 'HR/Ncmpc' →
    'preposition + noun mp cstr'.  Non-Hebrew (Aramaic 'A…') or unknown
    codes are returned unchanged so nothing is silently mislabelled.

    ``word`` is the TAHOT surface form with its "/" morpheme separators; its
    segments align with the code's and let the lexeme overrides in
    ``_AC_LEXEMES`` apply (בֵּין is tagged "Ac" but is a preposition).
    """
    if code is None or (isinstance(code, float) and pd.isna(code)):
        return ""
    text = str(code).strip()
    if not text:
        return ""
    if text[0] != "H":
        return text
    segments = [s for s in text[1:].split("/") if s]
    word_segments = [w for w in str(word or "").replace("\\", "").split("/") if w]
    if len(word_segments) != len(segments):
        word_segments = [""] * len(segments)
    return " + ".join(
        _describe_segment(seg, segments[i + 1] if i + 1 < len(segments) else "", word_segments[i])
        for i, seg in enumerate(segments)
    )


# ── Passage loading ───────────────────────────────────────────────────────────

@dataclass
class Word:
    surface: str          # pointed, with accents, separators removed
    gloss: str
    parse: str
    joins_next: bool      # ends in maqaf → no space before the next word


@dataclass
class Verse:
    number: int
    words: list[Word] = field(default_factory=list)

    @property
    def text(self) -> str:
        out: list[str] = []
        for w in self.words:
            out.append(w.surface)
            out.append("" if w.joins_next else " ")
        return "".join(out).strip()


def load_words(path: Path = _WORDS_PARQUET) -> pd.DataFrame:
    """Load the TAHOT rows of words.parquet (the Hebrew/Aramaic OT)."""
    if not path.exists():
        raise SystemExit(
            f"ERROR: {path.relative_to(_REPO)} not found — run scripts/toolkit/build_db.py first."
        )
    df = pd.read_parquet(path)
    return df[df["source"] == "TAHOT"]


def passage_verses(df: pd.DataFrame, passage: Passage) -> list[Verse]:
    """Return the verses of *passage* in order, each with its words in order."""
    sel = df[(df["book_id"] == passage.book_id) & (df["chapter"] == passage.chapter)]
    if passage.verse_from is not None:
        hi = passage.verse_to if passage.verse_to is not None else passage.verse_from
        sel = sel[(sel["verse"] >= passage.verse_from) & (sel["verse"] <= hi)]
    if sel.empty:
        raise ValueError(f"no text found for {passage.label}")
    verses: list[Verse] = []
    for vnum, grp in sel.sort_values(["verse", "word_num"]).groupby("verse", sort=True):
        verse = Verse(int(vnum))
        for row in grp.itertuples(index=False):
            surface = clean_word(row.word)
            verse.words.append(Word(
                surface=surface,
                gloss=clean_gloss(row.translation),
                parse=describe_morph(row.morph_code, str(row.word)),
                joins_next=surface.endswith(_MAQAF),
            ))
        verses.append(verse)
    return verses


# ── HTML rendering ────────────────────────────────────────────────────────────

_DEFAULT_INSTRUCTIONS = (
    "Read the verse aloud. Parse every verb (stem, conjugation, person-gender-number) and "
    "identify each clause and its type before you look at the parsing layer. Then write your "
    "translation in the box; we will compare translations in class."
)

_CSS = """
:root { --bg:#ffffff; --fg:#1f2430; --muted:#6b7280; --accent:#1a2744; --gold:#c9a94a;
        --panel:#f7f6f1; --border:#d9d6cc; --box:#fffdf7; }
@media (prefers-color-scheme: dark) {
  :root:not([data-theme="light"]) { --bg:#15181f; --fg:#e8e6df; --muted:#9aa0ab; --accent:#9fb3e8;
        --gold:#d8b85c; --panel:#1d222c; --border:#333a47; --box:#1a1f29; }
}
:root[data-theme="dark"] { --bg:#15181f; --fg:#e8e6df; --muted:#9aa0ab; --accent:#9fb3e8;
        --gold:#d8b85c; --panel:#1d222c; --border:#333a47; --box:#1a1f29; }
* { box-sizing: border-box; }
body { margin:0; background:var(--bg); color:var(--fg); font-family: Georgia, 'Times New Roman', serif;
       line-height:1.5; }
main { max-width: 960px; margin: 0 auto; padding: 1.5rem max(16px, 5vw) 3rem; }
header { border-bottom: 3px solid var(--gold); padding-bottom: .75rem; margin-bottom: 1.25rem; }
header h1 { margin:0 0 .25rem; font-size: 1.45rem; color: var(--accent); }
header p { margin:0; color: var(--muted); font-size: .92rem; }
.instr { background: var(--panel); border-left: 4px solid var(--gold); padding: .75rem 1rem;
         margin: 1rem 0 1.5rem; font-size: .95rem; }
.controls { display:flex; flex-wrap:wrap; gap: .75rem 1.5rem; margin-bottom: 1.5rem; font-size:.92rem; }
.controls label { cursor:pointer; user-select:none; }
.verse { margin: 0 0 2rem; padding-bottom: 1.25rem; border-bottom: 1px solid var(--border); }
.vnum { font-variant-numeric: tabular-nums; color: var(--muted); font-size: .85rem; letter-spacing:.05em; }
.heb { direction: rtl; unicode-bidi: isolate; text-align: right;
       font-family: 'Noto Serif Hebrew', 'SBL Hebrew', 'Ezra SIL', serif;
       font-size: 1.9rem; line-height: 2.1; margin: .25rem 0 .75rem; }
.w { white-space: nowrap; }
.parse { display:none; margin: .5rem 0 1rem; border-collapse: collapse; width:100%; font-size:.9rem; }
.show-parse .parse { display: table; }
.parse th, .parse td { text-align: left; padding: .25rem .5rem; border-bottom: 1px solid var(--border);
                       vertical-align: top; }
.parse th { color: var(--muted); font-weight: normal; font-size: .8rem; text-transform: uppercase;
            letter-spacing: .06em; }
.parse td.h { direction: rtl; text-align: right; font-family: 'Noto Serif Hebrew', serif;
              font-size: 1.25rem; white-space: nowrap; }
.tr { width: 100%; min-height: 4.5rem; background: var(--box); color: var(--fg); border: 1px solid var(--border);
      border-radius: .3rem; padding: .5rem .65rem; font: inherit; font-size: .98rem; resize: vertical; }
.tr::placeholder { color: var(--muted); }
footer { color: var(--muted); font-size: .8rem; margin-top: 2rem; }
@media print {
  .controls { display:none; }
  .tr { min-height: 6rem; background: #fff; border: 1px solid #999; }
  .parse { display: none !important; }
}
"""

_JS = """
(function () {
  var root = document.documentElement;
  var cant = document.getElementById('toggle-cant');
  var parse = document.getElementById('toggle-parse');
  function applyCant() {
    var show = cant.checked;
    document.querySelectorAll('.w, .parse td.h').forEach(function (el) {
      el.textContent = show ? el.getAttribute('data-full') : el.getAttribute('data-plain');
    });
  }
  cant.addEventListener('change', applyCant);
  parse.addEventListener('change', function () {
    root.classList.toggle('show-parse', parse.checked);
  });
  applyCant();
})();
"""


def _e(text: str) -> str:
    return html.escape(text, quote=True)


def render_page(
    passage: Passage,
    verses: list[Verse],
    *,
    course_id: str,
    session_number: int,
    title: str | None = None,
    instructions: str | None = None,
) -> str:
    """Render the self-contained reading page."""
    heading = title or f"Reading: {passage.label}"
    instr = instructions or _DEFAULT_INSTRUCTIONS
    out: list[str] = [
        "<!DOCTYPE html>",
        '<html lang="en">',
        "<head>",
        '<meta charset="UTF-8">',
        '<meta name="viewport" content="width=device-width, initial-scale=1.0">',
        f"<title>{_e(heading)} — Session {session_number}</title>",
        '<link rel="preconnect" href="https://fonts.googleapis.com">',
        '<link href="https://fonts.googleapis.com/css2?family=Noto+Serif+Hebrew:wght@400;600&display=swap" '
        'rel="stylesheet">',
        f"<style>{_CSS}</style>",
        "</head>",
        "<body>",
        "<main>",
        "<header>",
        f"<h1>{_e(heading)}</h1>",
        f"<p>{_e(course_id)} &nbsp;·&nbsp; Session {session_number} &nbsp;·&nbsp; {_e(passage.label)}</p>",
        "</header>",
        f'<div class="instr"><strong>Instructions:</strong> {_e(instr)}</div>',
        '<div class="controls">',
        '<label><input type="checkbox" id="toggle-cant" checked> Show accents (cantillation)</label>',
        '<label><input type="checkbox" id="toggle-parse"> Show parsing and glosses</label>',
        "</div>",
    ]
    for verse in verses:
        out.append('<section class="verse">')
        out.append(f'<div class="vnum">{_e(passage.book_name)} {passage.chapter}:{verse.number}</div>')
        pieces: list[str] = []
        for w in verse.words:
            full, plain = w.surface, strip_cantillation(w.surface)
            pieces.append(
                f'<span class="w" data-full="{_e(full)}" data-plain="{_e(plain)}" '
                f'title="{_e(w.parse)}">{_e(full)}</span>'
            )
            pieces.append("" if w.joins_next else " ")
        out.append(f'<p class="heb">{"".join(pieces).rstrip()}</p>')
        out.append('<table class="parse"><thead><tr><th>Word</th><th>Parsing</th><th>Gloss</th></tr></thead>'
                   "<tbody>")
        for w in verse.words:
            full, plain = w.surface, strip_cantillation(w.surface)
            out.append(
                f'<tr><td class="h" data-full="{_e(full)}" data-plain="{_e(plain)}">{_e(full)}</td>'
                f"<td>{_e(w.parse)}</td><td>{_e(w.gloss)}</td></tr>"
            )
        out.append("</tbody></table>")
        out.append(
            f'<textarea class="tr" aria-label="Translation of verse {verse.number}" '
            f'placeholder="Your translation of verse {verse.number}"></textarea>'
        )
        out.append("</section>")
    out += [
        "<footer>Text: Tyndale House Amalgamated Hebrew OT (TAHOT), CC BY 4.0. "
        "Parsing decoded from the TAHOT morphology codes.</footer>",
        "</main>",
        f"<script>{_JS}</script>",
        "</body>",
        "</html>",
        "",
    ]
    return "\n".join(out)


# ── CLI ───────────────────────────────────────────────────────────────────────

def _find_session_dir(course_id: str, session_number: int) -> Path:
    for group_dir in sorted(_COURSES_DIR.iterdir()):
        if not group_dir.is_dir():
            continue
        for candidate in (group_dir, group_dir / course_id):
            if candidate.name == course_id and (candidate / "instance.yml").exists():
                sess = candidate / f"session-{session_number:02d}"
                if not sess.is_dir():
                    raise SystemExit(f"ERROR: {sess.relative_to(_REPO)} does not exist; "
                                     "create it with scripts/site/new_session.py first.")
                return sess
    raise SystemExit(f"ERROR: course {course_id!r} not found under {_COURSES_DIR.relative_to(_REPO)}")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("course_id", metavar="course-id")
    parser.add_argument("session", type=int, metavar="session-number")
    parser.add_argument("passage", metavar="passage", help='e.g. "Ruth 1:1-5"')
    parser.add_argument("--title", default=None, help="page heading (default: 'Reading: <passage>')")
    parser.add_argument("--instructions", default=None, help="replace the default instructions paragraph")
    parser.add_argument("--out", default=None, help="file name inside the session directory")
    args = parser.parse_args(argv)

    passage = parse_passage(args.passage)
    session_dir = _find_session_dir(args.course_id, args.session)
    verses = passage_verses(load_words(), passage)
    page = render_page(
        passage, verses,
        course_id=args.course_id, session_number=args.session,
        title=args.title, instructions=args.instructions,
    )
    out_path = session_dir / (args.out or f"reading-{passage.slug}.html")
    out_path.write_text(page, encoding="utf-8")
    print(f"Wrote {out_path.relative_to(_REPO)}  ({len(verses)} verses, "
          f"{sum(len(v.words) for v in verses)} words)")
    print(f"  file: \"{out_path.name}\"   passage: \"{passage.label}\"")
    return 0


if __name__ == "__main__":
    sys.exit(main())
