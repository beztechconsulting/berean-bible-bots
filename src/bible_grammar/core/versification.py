"""
Versification map between the three numbering traditions used in this project.

The corpora in ``data/processed/`` follow three different verse-numbering
traditions, and until this module existed nothing reconciled them:

======================  ==================  ===========================================
Layer                   Tradition           Example
======================  ==================  ===========================================
``words`` (TAHOT)       English (KJV)       Psalm titles are verse 0; Joel has 3 chapters
MACULA Hebrew           Hebrew (MT)         Psalm titles are verse 1; Joel has 4 chapters
``lxx`` (Rahlfs)        Greek (LXX)         Psalms 10–147 renumbered; Jer 25–51 reordered
======================  ==================  ===========================================

The mapping data comes from STEPBible's TVTMS table
(``stepbible-data/Versification/TVTMS … .txt``, CC BY 4.0), which records,
for every passage where the traditions differ, the equivalent reference in
each tradition.  Everywhere else the traditions agree, so a reference that
does not appear in the table maps to itself.

Only the *condensed* section of TVTMS is parsed, and only the canonical OT
books (the LXX deuterocanon has no MT counterpart to map to).

Public API
──────────
load_versification(force_rebuild=False)  → DataFrame of differing verses (cached as Parquet)
convert(book, ch, v, src, dst)           → list[(ch, v)] in the target tradition
eng_to_grk / eng_to_heb / heb_to_grk / grk_to_eng / grk_to_heb / heb_to_eng
    thin wrappers around convert() for the six directions
hebrew_ref(book, ch, v)                  → "Psa 51:3" style string in MT numbering (for Logos/Accordance)
lxx_only_verses(book)                    → Greek verses with no English counterpart (LXX pluses, verse level)
mt_only_verses(book)                     → English verses with no Greek counterpart (LXX minuses, verse level)

Traditions are named ``'eng'``, ``'heb'`` and ``'grk'``.

Notes
─────
* A verse can map to several verses (one English verse subdivided in Greek)
  or to none (``Absent``).  ``convert`` therefore returns a list, possibly empty.
* TVTMS marks text that is merged into a neighbouring verse as
  ``Absent [=Ref]``; that is mapped to ``Ref`` so the material is not reported
  as missing.  Plain ``Absent`` means the tradition really lacks the text.
* Subverses (``1Ki.2:35.3``, LXX pluses inserted inside a verse) are kept in
  the table (``*_sub`` columns) but ``convert`` works at whole-verse level.
* Greek Daniel: Rahlfs prints Old Greek and Theodotion with the same
  numbering, so one map serves both.
* Greek Ezra–Nehemiah: Rahlfs' 2 Esdras is split into ``Ezr`` (ch. 1–10) and
  ``Neh`` (ch. 11–23 → 1–13) by ``core/lxx.py`` so that book codes line up.
"""

from __future__ import annotations

import re
from functools import lru_cache
from pathlib import Path

import pandas as pd

from .reference import all_book_ids

_REPO_ROOT = Path(__file__).resolve().parents[3]
_TVTMS_PATH = (
    _REPO_ROOT / "stepbible-data" / "Versification"
    / "TVTMS - Translators Versification Traditions with Methodology for "
      "Standardisation for Eng+Heb+Lat+Grk+Others - STEPBible.org CC BY.txt"
)
_PARQUET = _REPO_ROOT / "data" / "processed" / "versification.parquet"

TRADITIONS = ("eng", "heb", "grk")

# Row types that carry verse mappings (anything else in a block is a test or header)
_ROW_TYPES = {
    "OneToOne", "SubdividedVerse", "MergedVerse", "MergedPrevVerse", "MergedFollVerse",
    "LongVerse", "LongVerseElsewhere", "LongVerseElsewhereJoin", "LongVerse/LVElsewhere",
    "LongVerseDuplicated", "LongVerse/LVDuplicated", "LongVerse/LVExtra",
    "TextMayBeMissing", "StartDifferent", "DuplicateTarget",
}

_OT_BOOKS = set(all_book_ids("OT"))

_REF_RE = re.compile(r"^([1-4]?[A-Za-z]+)\.(.+)$")
_CHV_RE = re.compile(r"^(\d+):(.+)$")

_cache: pd.DataFrame | None = None


# ── Reference-cell parsing ────────────────────────────────────────────────────

def _parse_verse_part(part: str) -> list[tuple[int, int | None]]:
    """
    Parse the verse portion of a reference into [(verse, subverse)].

    Accepts ``12``, ``12-15``, ``Title``, ``35.3``, ``35.1-14``, ``1.0``.
    Returns [] for anything it cannot read (e.g. chapter letters in Esther).
    """
    part = part.strip()
    if not part:
        return []
    if part.lower() == "title":
        return [(0, None)]
    m = re.match(r"^(\d+)\.(\d+)(?:-(\d+))?$", part)      # subverse (range)
    if m:
        v = int(m.group(1))
        s1 = int(m.group(2))
        s2 = int(m.group(3)) if m.group(3) else s1
        return [(v, s if s else None) for s in range(s1, s2 + 1)]
    m = re.match(r"^(\d+)(?:-(\d+))?$", part)              # verse (range)
    if m:
        v1 = int(m.group(1))
        v2 = int(m.group(2)) if m.group(2) else v1
        if v2 < v1 or v2 - v1 > 200:                       # guard against source typos
            v2 = v1
        return [(v, None) for v in range(v1, v2 + 1)]
    return []


def _parse_cell(cell: str) -> tuple[list[tuple[str, int, int, int | None]] | None, bool]:
    """
    Parse one TVTMS reference cell.

    Returns (refs, merged) where refs is a list of (book, chapter, verse, sub),
    or None when the tradition has no text here (``Absent`` / ``NoVerse`` / empty).
    ``merged`` is True when the cell was ``Absent [=Ref]`` and refs is Ref.
    """
    cell = cell.strip()
    if not cell or cell in ("NoVerse", "-"):
        return None, False
    merged = False
    if cell.startswith("Absent"):
        m = re.match(r"^Absent\s*\[=\+?([^\]]+)\]", cell)
        if not m:
            return None, False
        merged = True
        cell = m.group(1)
    else:
        cell = cell.split("[")[0].strip()                   # drop "[=...]" notes
    refs: list[tuple[str, int, int, int | None]] = []
    book: str | None = None
    chapter: int | None = None
    for seg in cell.split(";"):
        seg = seg.strip()
        if not seg:
            continue
        m = _REF_RE.match(seg)
        if m:
            book = m.group(1)
            rest = m.group(2)
        else:
            rest = seg
        if book is None:
            continue
        m2 = _CHV_RE.match(rest)
        if m2:
            chapter = int(m2.group(1))
            vpart = m2.group(2)
        else:
            vpart = rest                                    # bare verse(s), same chapter
        if chapter is None:
            continue
        for v, s in _parse_verse_part(vpart):
            refs.append((book, chapter, v, s))
    if not refs:
        return None, merged
    return refs, merged


def _pair(src: list, tgt: list | None) -> list[tuple]:
    """Align two reference lists positionally, tolerating unequal lengths."""
    if tgt is None:
        return [(s, None) for s in src]
    if len(src) == len(tgt):
        return list(zip(src, tgt))
    if len(src) == 1:
        return [(src[0], t) for t in tgt]
    if len(tgt) == 1:
        return [(s, tgt[0]) for s in src]
    # Two unequal ranges: pair what lines up and drop the remainder. This only
    # happens on a handful of rows (and one source typo, Mal 4:1-3 → 4:1-35).
    n = min(len(src), len(tgt))
    return list(zip(src[:n], tgt[:n]))


# ── TVTMS parsing ─────────────────────────────────────────────────────────────

def _column_indexes(headers: list[str]) -> dict[str, int]:
    """Locate the English KJV, Hebrew and Greek columns in a block header."""
    idx: dict[str, int] = {}
    for i, h in enumerate(headers):
        name = h.replace("*", "").strip()
        if not name:
            continue
        if "eng" not in idx and name.startswith("English"):
            idx["eng"] = i
        elif "heb" not in idx and name == "Hebrew":
            idx["heb"] = i
        elif "grk" not in idx and re.match(r"^Greek(\s*\(.*\))?$", name):
            idx["grk"] = i
    return idx


def _section_book(section: str) -> str | None:
    m = _REF_RE.match(section)
    return m.group(1) if m else None


def parse_tvtms(path: Path = _TVTMS_PATH) -> pd.DataFrame:
    """
    Parse the condensed section of TVTMS into a long DataFrame.

    One row per aligned verse position with columns:
      book, row_type,
      eng_ch, eng_v, eng_sub, heb_ch, heb_v, heb_sub, grk_ch, grk_v, grk_sub,
      heb_merged, grk_merged
    Missing traditions are NaN.  Only canonical OT books are included.
    """
    if not path.exists():
        raise FileNotFoundError(
            f"TVTMS versification file not found at {path}.\n"
            "Run: git submodule update --init stepbible-data"
        )
    records: list[dict] = []
    in_data = False
    headers: list[str] | None = None
    cols: dict[str, int] = {}
    book: str | None = None
    with open(path, encoding="utf-8-sig") as f:
        for raw in f:
            line = raw.rstrip("\n")
            if line.startswith("#DataStart(Condensed)"):
                in_data = True
                continue
            if line.startswith("#DataEnd(Condensed)"):
                break
            if not in_data:
                continue
            fields = line.split("\t")
            head = fields[0].strip()
            if head.startswith("$"):
                book = _section_book(head[1:])
                if book not in _OT_BOOKS:
                    book = None
                headers = fields[1:] if any(x.strip() for x in fields[1:]) else None
                cols = _column_indexes(headers) if headers else {}
                continue
            if book is None:
                continue
            if head == "BIBLES":
                headers = fields[1:]
                cols = _column_indexes(headers)
                continue
            if head not in _ROW_TYPES or "eng" not in cols:
                continue
            cells = fields[1:]

            def cell(key: str) -> str:
                i = cols.get(key)
                return cells[i] if i is not None and i < len(cells) else ""

            eng, _ = _parse_cell(cell("eng"))
            heb, heb_merged = _parse_cell(cell("heb"))
            grk, grk_merged = _parse_cell(cell("grk"))
            if eng is None and grk is None:
                continue
            src = eng if eng is not None else [None]
            eh = _pair(src, heb)
            eg = _pair(src, grk)
            for e in src:
                hs = [h for ee, h in eh if ee == e] or [None]
                gs = [g for ee, g in eg if ee == e] or [None]
                n = max(len(hs), len(gs))
                hs += [hs[-1]] * (n - len(hs))
                gs += [gs[-1]] * (n - len(gs))
                for h, g in zip(hs, gs):
                    records.append(_record(book, head, e, h, g, heb_merged, grk_merged))
            # Hebrew positions beyond the English list (rare) are dropped by design.
    df = pd.DataFrame.from_records(records)
    for c in ("eng_ch", "eng_v", "eng_sub", "heb_ch", "heb_v", "heb_sub",
              "grk_ch", "grk_v", "grk_sub"):
        df[c] = df[c].astype("Int64")
    df = df.drop_duplicates().reset_index(drop=True)
    return df


def _record(book: str, row_type: str, e: tuple | None, h: tuple | None, g: tuple | None,
            heb_merged: bool, grk_merged: bool) -> dict:
    return {
        "book": book, "row_type": row_type,
        "eng_ch": e[1] if e else None, "eng_v": e[2] if e else None,
        "eng_sub": e[3] if e else None,
        "heb_ch": h[1] if h else None, "heb_v": h[2] if h else None,
        "heb_sub": h[3] if h else None,
        "grk_ch": g[1] if g else None, "grk_v": g[2] if g else None,
        "grk_sub": g[3] if g else None,
        "heb_merged": bool(heb_merged and h), "grk_merged": bool(grk_merged and g),
    }


# ── Load / cache ──────────────────────────────────────────────────────────────

def load_versification(force_rebuild: bool = False) -> pd.DataFrame:
    """Return the parsed TVTMS table, building and caching it as Parquet on first use."""
    global _cache
    if _cache is not None and not force_rebuild:
        return _cache
    if _PARQUET.exists() and not force_rebuild:
        _cache = pd.read_parquet(_PARQUET)
        return _cache
    df = parse_tvtms()
    _PARQUET.parent.mkdir(parents=True, exist_ok=True)
    df.to_parquet(_PARQUET, index=False)
    _cache = df
    return df


def _check(tradition: str) -> None:
    if tradition not in TRADITIONS:
        raise ValueError(f"Unknown tradition {tradition!r}; expected one of {TRADITIONS}")


@lru_cache(maxsize=None)
def _index(src: str, dst: str) -> dict[tuple[str, int, int], list[tuple[int, int]]]:
    """
    Build {(book, src_ch, src_v): [(dst_ch, dst_v), ...]} for verses that differ.

    A source verse that exists in the table but has no destination (Absent)
    maps to an empty list, which is how callers detect a genuine minus.
    """
    df = load_versification()
    sc, sv, dc, dv = f"{src}_ch", f"{src}_v", f"{dst}_ch", f"{dst}_v"
    sub = df[df[sc].notna()]
    out: dict[tuple[str, int, int], list[tuple[int, int]]] = {}
    for row in sub.itertuples(index=False):
        key = (row.book, int(getattr(row, sc)), int(getattr(row, sv)))
        tgt = out.setdefault(key, [])
        c, v = getattr(row, dc), getattr(row, dv)
        if pd.notna(c) and pd.notna(v):
            pair = (int(c), int(v))
            if pair not in tgt:
                tgt.append(pair)
    return out


@lru_cache(maxsize=None)
def _mapped_books(src: str) -> set[str]:
    df = load_versification()
    return set(df.loc[df[f"{src}_ch"].notna(), "book"].unique())


def convert(book: str, chapter: int, verse: int, src: str, dst: str) -> list[tuple[int, int]]:
    """
    Convert a verse reference from one tradition to another.

    Returns a list of (chapter, verse) tuples in ``dst`` numbering: usually one,
    several when the verse is subdivided, or none when the target tradition
    lacks the text.  A reference not in the TVTMS table maps to itself.

    >>> convert('Psa', 51, 1, 'eng', 'grk')
    [(50, 3)]
    >>> convert('Jer', 25, 20, 'eng', 'grk')
    [(32, 6)]
    >>> convert('Jol', 3, 1, 'eng', 'heb')
    [(4, 1)]
    """
    _check(src)
    _check(dst)
    if src == dst:
        return [(chapter, verse)]
    hit = _index(src, dst).get((book, chapter, verse))
    if hit is not None:
        return list(hit)
    return [(chapter, verse)]


def eng_to_grk(book: str, chapter: int, verse: int) -> list[tuple[int, int]]:
    """English (``words`` table) → Greek (``lxx`` table) numbering."""
    return convert(book, chapter, verse, "eng", "grk")


def eng_to_heb(book: str, chapter: int, verse: int) -> list[tuple[int, int]]:
    """English (``words`` table) → Hebrew (MACULA) numbering."""
    return convert(book, chapter, verse, "eng", "heb")


def heb_to_grk(book: str, chapter: int, verse: int) -> list[tuple[int, int]]:
    """Hebrew (MACULA) → Greek (``lxx`` table) numbering."""
    return convert(book, chapter, verse, "heb", "grk")


def heb_to_eng(book: str, chapter: int, verse: int) -> list[tuple[int, int]]:
    """Hebrew (MACULA) → English (``words`` table) numbering."""
    return convert(book, chapter, verse, "heb", "eng")


def grk_to_eng(book: str, chapter: int, verse: int) -> list[tuple[int, int]]:
    """Greek (``lxx`` table) → English (``words`` table) numbering."""
    return convert(book, chapter, verse, "grk", "eng")


def grk_to_heb(book: str, chapter: int, verse: int) -> list[tuple[int, int]]:
    """Greek (``lxx`` table) → Hebrew (MACULA) numbering."""
    return convert(book, chapter, verse, "grk", "heb")


def hebrew_ref(book: str, chapter: int, verse: int, src: str = "eng") -> str:
    """
    Format a reference in MT (Hebrew) numbering, e.g. ``'Psa 51:3'`` for English Psa 51:1.

    Useful when quoting a result to be checked in Accordance or a Hebrew Bible,
    which follow MT numbering rather than the English numbering of ``words``.
    """
    targets = convert(book, chapter, verse, src, "heb")
    if not targets:
        return f"{book} —"
    if len(targets) == 1:
        c, v = targets[0]
        return f"{book} {c}:{v}"
    c1, v1 = targets[0]
    c2, v2 = targets[-1]
    if c1 == c2:
        return f"{book} {c1}:{v1}-{v2}"
    return f"{book} {c1}:{v1}-{c2}:{v2}"


# ── Verse-level pluses and minuses ────────────────────────────────────────────

def _verses(df: pd.DataFrame, book: str, ch_col: str = "chapter",
            v_col: str = "verse") -> set[tuple[int, int]]:
    sub = df[df["book_id"] == book]
    return set(zip(sub[ch_col].astype(int), sub[v_col].astype(int)))


def mt_only_verses(book: str) -> list[tuple[int, int]]:
    """
    English-numbered verses of ``book`` (``words`` table) whose text has no
    counterpart in the LXX: minuses at verse granularity.

    Checks the versification map first, then verifies against the ``lxx``
    table so that verses missing from the LXX data (not just renumbered) are
    also caught.
    """
    from . import db as _db
    words = _db.load()
    lxx = _db.load_lxx()
    eng = _verses(words[words["source"] == "TAHOT"], book)
    grk = _verses(lxx[~lxx["is_deuterocanon"]], book)
    missing = []
    for ch, v in sorted(eng):
        targets = eng_to_grk(book, ch, v)
        if not any(t in grk for t in targets):
            missing.append((ch, v))
    return missing


def lxx_only_verses(book: str) -> list[tuple[int, int]]:
    """
    Greek-numbered verses of ``book`` (``lxx`` table) whose text has no
    counterpart in the Hebrew: pluses at verse granularity.
    """
    from . import db as _db
    words = _db.load()
    lxx = _db.load_lxx()
    eng = _verses(words[words["source"] == "TAHOT"], book)
    grk = _verses(lxx[~lxx["is_deuterocanon"]], book)
    extra = []
    for ch, v in sorted(grk):
        targets = grk_to_eng(book, ch, v)
        if not any(t in eng for t in targets):
            extra.append((ch, v))
    return extra
