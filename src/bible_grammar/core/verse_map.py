"""
Empirically validated verse map between MACULA Hebrew (MT numbering) and the
``lxx`` table (CenterBLC Rahlfs).

Why a second layer on top of ``versification.py``
──────────────────────────────────────────────────
TVTMS records the *Greek tradition* numbering, but the CenterBLC edition of
Rahlfs does not follow it uniformly: Psalms and Jeremiah use Greek numbering,
while Exodus 8, Nehemiah 9–10 and others keep Hebrew numbering, and Proverbs
25–29 are renumbered 32–36 to reflect their position in the LXX order.  No
table predicts that mix, so this module *tests* every candidate against the
text: MACULA attaches the LXX Greek word to each Hebrew token, so the LXX
verse that contains the most of those Greek forms is the one the Hebrew verse
corresponds to.

For each MACULA verse the candidates are, in order of preference:
  1. the TVTMS Greek-tradition target(s)        (source = 'tvtms')
  2. the same chapter:verse in the LXX table    (source = 'identity')
  3. the best-overlapping verse anywhere in the same LXX book, if the overlap
     is strong enough                           (source = 'search')
A verse whose aligned Greek forms are found nowhere is a candidate minus
(source = 'none'); LXX verses never chosen by any Hebrew verse are pluses.

Public API
──────────
load_verse_map(force_rebuild=False) → DataFrame (cached as data/processed/lxx_verse_map.parquet)
heb_to_lxx(book, ch, v, daniel='OG')   → [(lxx_book_id, ch, v), ...]
lxx_to_heb(lxx_book_id, ch, v)         → [(book, ch, v), ...]
eng_to_lxx(book, ch, v, daniel='OG')   → English (``words`` table) numbering → LXX
lxx_to_eng(lxx_book_id, ch, v)         → LXX → English numbering
mt_only_verses(book) / lxx_only_verses(book, daniel='OG')
numbering_profile(book)                → which numbering the LXX edition follows, per chapter
norm_greek(form)                       → accent-insensitive key used for matching

Greek Daniel is present twice in Rahlfs (Old Greek as ``Dan``, Theodotion as
``DanTh``); both are mapped, and the ``daniel`` argument selects one.
"""

from __future__ import annotations

import re
import unicodedata
from collections import Counter, defaultdict
from functools import lru_cache
from pathlib import Path

import pandas as pd

from . import db as _db
from . import versification as _vers

_REPO_ROOT = Path(__file__).resolve().parents[3]
_PARQUET = _REPO_ROOT / "data" / "processed" / "lxx_verse_map.parquet"

# A 'search' hit needs at least this many shared forms and this share of the
# Hebrew verse's aligned forms before it is believed.
_MIN_SEARCH_HITS = 3
_MIN_SEARCH_SHARE = 0.4

_GREEK_LETTER = re.compile(r"[Ͱ-Ͽἀ-῿]")

_cache: pd.DataFrame | None = None


def norm_greek(form: str) -> str:
    """Accent-, breathing- and case-insensitive key for a Greek surface form."""
    if not isinstance(form, str):
        return ""
    s = unicodedata.normalize("NFD", form)
    s = "".join(c for c in s if unicodedata.category(c).startswith("L"))   # letters only
    s = s.replace("ς", "σ").lower()
    # MACULA uses placeholders such as ’’ for tokens with no Greek counterpart
    return s if _GREEK_LETTER.search(s) else ""


def _lxx_book_frames() -> dict[str, pd.DataFrame]:
    """LXX tokens per book_id (canonical books plus Theodotion Daniel)."""
    lxx = _db.load_lxx()
    keep = (~lxx["is_deuterocanon"]) | (lxx["lxx_book"] == "DanTh")
    lxx = lxx[keep].copy()
    lxx["key"] = lxx["word"].map(norm_greek)
    return {b: g for b, g in lxx.groupby("book_id")}


_CONTENT_CLASSES = {"verb", "noun", "adj", "adv"}


def _macula_verses(book: str) -> dict[tuple[int, int], tuple[list[str], int]]:
    """
    {(heb_ch, heb_v): ([normalized aligned Greek forms], n_content_words)}
    for one MACULA book.  ``n_content_words`` counts verbs, nouns, adjectives
    and adverbs, so a verse with many content words but no Greek links can be
    recognised as a genuine minus rather than a verse of bare function words.
    """
    from ._utils import load_ot_data
    ot = load_ot_data()
    book_df = ot[ot["book"] == book]
    forms: dict[tuple[int, int], list[str]] = defaultdict(list)
    content: Counter = Counter()
    for ch, v, g, cls in zip(book_df["chapter"], book_df["verse"], book_df["greek"], book_df["class_"]):
        key = (int(ch), int(v))
        forms.setdefault(key, [])
        if cls in _CONTENT_CLASSES:
            content[key] += 1
        k = norm_greek(g) if isinstance(g, str) else ""
        if k:
            forms[key].append(k)
    return {key: (forms[key], content[key]) for key in forms}


def _score(forms: list[str], lxx_forms: Counter) -> int:
    """How many of the Hebrew verse's aligned Greek forms occur in the LXX verse."""
    if not forms or not lxx_forms:
        return 0
    need = Counter(forms)
    return sum(min(n, lxx_forms.get(k, 0)) for k, n in need.items())


def _map_book(book: str, lxx_book_id: str, lxx: pd.DataFrame) -> list[dict]:
    verses_lxx: dict[tuple[int, int], Counter] = {}
    for (ch, v), g in lxx.groupby(["chapter", "verse"]):
        verses_lxx[(int(ch), int(v))] = Counter(g["key"].tolist())
    # inverted index for the fallback search
    index: dict[str, list[tuple[int, int]]] = defaultdict(list)
    for key, cnt in verses_lxx.items():
        for form in cnt:
            index[form].append(key)

    rows: list[dict] = []
    for (hch, hv), (forms, n_content) in sorted(_macula_verses(book).items()):
        tv = _vers.heb_to_grk(book, hch, hv)
        cands: list[tuple[tuple[int, int], str]] = [(t, "tvtms") for t in tv]
        if (hch, hv) not in tv:
            cands.append(((hch, hv), "identity"))
        scored = [(c, src, _score(forms, verses_lxx.get(c, Counter())))
                  for c, src in cands if c in verses_lxx]
        hits = [(c, src, s) for c, src, s in scored if s > 0]
        best = max((s for _, _, s in hits), default=0)
        n_forms = len(forms)
        share = best / n_forms if n_forms else 0.0

        # Whole-book search: which LXX verse holds the most of this verse's forms?
        # MACULA's Greek column follows the Old Greek, so against Theodotion the
        # overlap evidence is weaker and the search must clear a higher bar.
        min_hits, min_share = (5, 0.6) if lxx_book_id == "DanTh" else (_MIN_SEARCH_HITS, _MIN_SEARCH_SHARE)
        search: tuple[tuple[int, int], int] | None = None
        if forms and share < 0.5:
            votes: Counter = Counter()
            for form in set(forms):
                for key in index.get(form, []):
                    votes[key] += min(forms.count(form), verses_lxx[key][form])
            if votes:
                key, n = votes.most_common(1)[0]
                if n >= min_hits and n / n_forms >= min_share:
                    search = (key, n)

        chosen: list[tuple[tuple[int, int], str, int]] = []
        if hits and (search is None or best >= search[1]):
            top = [h for h in hits if h[2] == best]
            if share >= 0.15 or best >= 3 or any(src == "tvtms" for _, src, _ in top):
                # Take the best-scoring candidate. When that is a TVTMS target, keep
                # every TVTMS target that shares text (subdivided verses). A weak hit
                # is still trusted when TVTMS vouches for it; a weak hit on merely
                # identical numbering (no TVTMS entry) is not.
                if top[0][1] == "tvtms":
                    chosen = [h for h in hits if h[1] == "tvtms"]
                else:
                    chosen = top[:1]
        if not chosen and search is not None and search[1] > best:
            chosen = [(search[0], "search", search[1])]
        if not chosen and not forms:
            # No aligned Greek at all. If TVTMS names a target, trust it. If the
            # verse is only a few function words, trust identical numbering. A
            # verse with real content and no Greek links is a genuine minus
            # (e.g. Jer 33:14-24, 39:4-13).
            exist = [(c, src, 0) for c, src, _ in scored]
            tv_exist = [e for e in exist if e[1] == "tvtms"]
            if tv_exist:
                chosen = tv_exist[:1]
            elif exist and n_content <= 3:
                chosen = exist[:1]
        if not chosen:
            rows.append({"book": book, "lxx_book_id": lxx_book_id, "heb_ch": hch, "heb_v": hv,
                         "grk_ch": None, "grk_v": None, "score": 0, "n_forms": len(forms),
                         "source": "none"})
            continue
        for (gch, gv), src, s in chosen:
            rows.append({"book": book, "lxx_book_id": lxx_book_id, "heb_ch": hch, "heb_v": hv,
                         "grk_ch": gch, "grk_v": gv, "score": s, "n_forms": len(forms),
                         "source": src})
    return rows


def build_verse_map() -> pd.DataFrame:
    """Build the MACULA ↔ LXX verse map for every canonical book (plus Theodotion Daniel)."""
    frames = _lxx_book_frames()
    rows: list[dict] = []
    for book, lxx in frames.items():
        heb_book = "Dan" if book == "DanTh" else book
        rows.extend(_map_book(heb_book, book, lxx))
    df = pd.DataFrame(rows)
    for c in ("grk_ch", "grk_v"):
        df[c] = df[c].astype("Int64")
    return df


def load_verse_map(force_rebuild: bool = False) -> pd.DataFrame:
    """Return the verse map, building and caching it on first use (~1 minute)."""
    global _cache
    if _cache is not None and not force_rebuild:
        return _cache
    if _PARQUET.exists() and not force_rebuild:
        _cache = pd.read_parquet(_PARQUET)
        return _cache
    print("Building MACULA ↔ LXX verse map (first run only)…")
    df = build_verse_map()
    _PARQUET.parent.mkdir(parents=True, exist_ok=True)
    df.to_parquet(_PARQUET, index=False)
    _cache = df
    return df


def _daniel_id(book: str, daniel: str) -> str:
    if book == "Dan" and daniel.upper() in ("TH", "THEODOTION"):
        return "DanTh"
    return book


@lru_cache(maxsize=None)
def _forward() -> dict[tuple[str, int, int], list[tuple[int, int]]]:
    df = load_verse_map()
    out: dict[tuple[str, int, int], list[tuple[int, int]]] = defaultdict(list)
    for r in df[df["grk_ch"].notna()].itertuples(index=False):
        out[(r.lxx_book_id, int(r.heb_ch), int(r.heb_v))].append((int(r.grk_ch), int(r.grk_v)))
    return out


@lru_cache(maxsize=None)
def _reverse() -> dict[tuple[str, int, int], list[tuple[int, int]]]:
    df = load_verse_map()
    out: dict[tuple[str, int, int], list[tuple[int, int]]] = defaultdict(list)
    for r in df[df["grk_ch"].notna()].itertuples(index=False):
        out[(r.lxx_book_id, int(r.grk_ch), int(r.grk_v))].append((int(r.heb_ch), int(r.heb_v)))
    return out


def heb_to_lxx(book: str, chapter: int, verse: int, daniel: str = "OG") -> list[tuple[str, int, int]]:
    """MACULA (MT) reference → LXX-table references ``(lxx_book_id, ch, v)``; [] if the LXX lacks it."""
    lid = _daniel_id(book, daniel)
    return [(lid, c, v) for c, v in _forward().get((lid, chapter, verse), [])]


def lxx_to_heb(lxx_book_id: str, chapter: int, verse: int) -> list[tuple[str, int, int]]:
    """LXX-table reference → MACULA (MT) references; [] for an LXX plus."""
    book = "Dan" if lxx_book_id == "DanTh" else lxx_book_id
    return [(book, c, v) for c, v in _reverse().get((lxx_book_id, chapter, verse), [])]


def eng_to_lxx(book: str, chapter: int, verse: int, daniel: str = "OG") -> list[tuple[str, int, int]]:
    """English (``words`` table) reference → LXX-table references, via MT numbering."""
    out: list[tuple[str, int, int]] = []
    for hc, hv in _vers.eng_to_heb(book, chapter, verse):
        for t in heb_to_lxx(book, hc, hv, daniel):
            if t not in out:
                out.append(t)
    return out


def lxx_to_eng(lxx_book_id: str, chapter: int, verse: int) -> list[tuple[str, int, int]]:
    """LXX-table reference → English (``words`` table) references."""
    out: list[tuple[str, int, int]] = []
    for b, hc, hv in lxx_to_heb(lxx_book_id, chapter, verse):
        for ec, ev in _vers.heb_to_eng(b, hc, hv):
            if (b, ec, ev) not in out:
                out.append((b, ec, ev))
    return out


def lxx_rows_for_eng(lxx_df: pd.DataFrame, book: str, chapter: int, verse: int,
                     daniel: str = "OG") -> pd.DataFrame:
    """
    Rows of ``lxx_df`` that correspond to an English-numbered (``words`` table)
    verse, in reading order.  Empty when the LXX lacks the verse.  This is the
    drop-in replacement for the old ``book_id == … & chapter == … & verse == …``
    filter, which silently returned the wrong verse wherever numbering differs.
    """
    targets = eng_to_lxx(book, chapter, verse, daniel)
    if not targets:
        return lxx_df.iloc[0:0]
    mask = pd.Series(False, index=lxx_df.index)
    for lid, c, v in targets:
        mask |= (lxx_df["book_id"] == lid) & (lxx_df["chapter"] == c) & (lxx_df["verse"] == v)
    rows = lxx_df[mask]
    return rows.sort_values(["chapter", "verse", "word_num"]) if "word_num" in rows.columns else rows


def eng_lxx_verse_frame(daniel: str = "OG") -> pd.DataFrame:
    """
    One row per (English-numbered MT verse, LXX verse) pair for the whole OT:
    columns book_id, chapter, verse, lxx_book_id, lxx_chapter, lxx_verse.
    For merging whole tables (``alignment.py``, ``ibm_align.py``).
    """
    words = _db.load()
    ot = words[words["source"] == "TAHOT"][["book_id", "chapter", "verse"]].drop_duplicates()
    rows = []
    for b, c, v in zip(ot["book_id"], ot["chapter"], ot["verse"]):
        for lid, lc, lv in eng_to_lxx(b, int(c), int(v), daniel):
            rows.append((b, int(c), int(v), lid, lc, lv))
    return pd.DataFrame(rows, columns=["book_id", "chapter", "verse", "lxx_book_id", "lxx_chapter", "lxx_verse"])


def mt_only_verses(book: str, daniel: str = "OG") -> pd.DataFrame:
    """MT verses (MT numbering) with no LXX counterpart. Columns: heb_ch, heb_v, n_forms, english_ref."""
    df = load_verse_map()
    lid = _daniel_id(book, daniel)
    sub = df[(df["lxx_book_id"] == lid) & (df["source"] == "none")][["heb_ch", "heb_v", "n_forms"]]
    sub = sub.copy()
    sub["english_ref"] = [
        ", ".join(f"{book} {c}:{v}" for c, v in _vers.heb_to_eng(book, int(hc), int(hv))) or "—"
        for hc, hv in zip(sub["heb_ch"], sub["heb_v"])
    ]
    return sub.reset_index(drop=True)


def lxx_only_verses(book: str, daniel: str = "OG") -> pd.DataFrame:
    """LXX verses (LXX numbering) that no MT verse maps to. Columns: grk_ch, grk_v, n_words."""
    lid = _daniel_id(book, daniel)
    lxx = _db.load_lxx()
    sub = lxx[lxx["book_id"] == lid]
    counts = sub.groupby(["chapter", "verse"]).size()
    rev = _reverse()
    rows = [{"grk_ch": int(c), "grk_v": int(v), "n_words": int(n)}
            for (c, v), n in counts.items() if (lid, int(c), int(v)) not in rev]
    return pd.DataFrame(rows, columns=["grk_ch", "grk_v", "n_words"])


def numbering_profile(book: str, daniel: str = "OG") -> pd.DataFrame:
    """
    Per chapter: how many verses were matched via the TVTMS Greek-tradition
    reference, via identical numbering, via text search, or not at all.
    Shows at a glance which numbering convention the LXX edition follows.
    """
    df = load_verse_map()
    lid = _daniel_id(book, daniel)
    sub = df[df["lxx_book_id"] == lid]
    tab = pd.crosstab(sub["heb_ch"], sub["source"])
    for c in ("tvtms", "identity", "search", "none"):
        if c not in tab.columns:
            tab[c] = 0
    return tab[["tvtms", "identity", "search", "none"]].reset_index().rename(columns={"heb_ch": "chapter"})
