"""
Hebrew ↔ Greek *form* mapping in the Septuagint.

Answers questions such as

* How does the LXX render the Hebrew infinitive absolute, the wayyiqtol, the
  cohortative, the Niphal participle?  (Hebrew form → Greek tense/voice/mood)
* Which Hebrew forms lie behind the Greek aorist subjunctive, the future
  indicative, the perfect participle?  (Greek form → Hebrew conjugation/stem)
* How does the rendering of a particular verb change with its conjugation?

How it works
────────────
MACULA Hebrew gives each Hebrew token the LXX Greek *surface form* that
translates it, but not that form's parse.  This module finds the parse by
locating the same form in the mapped LXX verse (``core/verse_map.py``), and
when the verse lookup fails, by the most common parse of that form within the
same LXX book, then corpus-wide.  (Only ~8 % of Greek verb tokens have forms
that can be parsed more than one way, so the fallback is rarely wrong.)  The
joined table is cached once as ``data/processed/lxx_morph_align.parquet``.

Public API
──────────
load_morph_alignment(force_rebuild=False)             → DataFrame, one row per aligned Hebrew token
hebrew_to_greek_forms(conjugation=None, stem=None, strong_h=None, book=None, book_group=None,
                      min_count=1)                     → Greek form distribution for the Hebrew selection
greek_to_hebrew_forms(tense=None, voice=None, mood=None, strongs=None, book=None, book_group=None,
                      min_count=1)                     → Hebrew form distribution for the Greek selection
morph_matrix(rows='heb_form', cols='grk_form', book=None, book_group=None, pct=True,
             min_row=20)                               → crosstab (row %)
examples(conjugation=None, stem=None, grk_tense=None, grk_mood=None, n=10) → sample tokens with references
print_hebrew_to_greek(...), print_greek_to_hebrew(...), print_morph_matrix(...)
morph_heatmap(book=None, output_path=None)            → Path | None

Form labels
───────────
heb_form : MACULA ``type_`` (qatal, yiqtol, wayyiqtol, weqatal, imperative, jussive,
           cohortative, participle active/passive, infinitive construct/absolute),
           prefixed by stem when ``stem=True`` is requested in morph_matrix.
grk_form : for verbs ``"aorist active indicative"``; for participles
           ``"aorist passive participle"``; for non-verbs ``"noun (dative)"`` etc.,
           which is how a Hebrew infinitive absolute rendered by a cognate dative
           noun (θανάτῳ ἀποθανεῖσθε) shows up.

Caveats: a form that occurs several times in a verse is matched to its first
unconsumed occurrence; MACULA's alignment is incomplete, so absolute counts are
lower bounds; forms shared across parses (e.g. 2nd-person aorist middle vs.
imperfect) follow whichever parse the LXX verse actually carries.
"""

from __future__ import annotations

from collections import defaultdict
from pathlib import Path

import pandas as pd

from ..core import db as _db
from ..core import verse_map as _vm
from ..core._utils import load_ot_data, ensure_chart_dir
from ..core.reference import book_ids_for_group

_REPO_ROOT = Path(__file__).resolve().parents[3]
_PARQUET = _REPO_ROOT / "data" / "processed" / "lxx_morph_align.parquet"
_CHART_DIR = Path("output") / "charts" / "both" / "lxx"

_GRK_COLS = ["word", "lemma", "strongs", "part_of_speech", "tense", "voice", "mood",
             "case_", "number", "gender", "person"]

_cache: pd.DataFrame | None = None


# ── Build ─────────────────────────────────────────────────────────────────────

def _grk_form(pos: str, tense: str, voice: str, mood: str, case_: str) -> str:
    pos = (pos or "").strip()
    if pos == "Verb":
        parts = [p.lower() for p in (tense, voice, mood) if p]
        return " ".join(parts) if parts else "verb"
    if pos in ("Noun", "Adjective", "Article", "Pronoun", "Numeral"):
        return f"{pos.lower()} ({case_.lower()})" if case_ else pos.lower()
    return pos.lower() if pos else "unknown"


def build_morph_alignment() -> pd.DataFrame:
    """Join every MACULA Hebrew token that has a Greek link to that Greek form's LXX parse."""
    ot = load_ot_data()
    lxx = _db.load_lxx()
    keep = (~lxx["is_deuterocanon"]) | (lxx["lxx_book"] == "DanTh")
    lxx = lxx[keep].copy()
    lxx["key"] = lxx["word"].map(_vm.norm_greek)
    lxx = lxx[lxx["key"] != ""]

    # Per-verse token lists for exact placement
    verse_tokens: dict[tuple[str, int, int], list[tuple]] = defaultdict(list)
    for r in lxx[["book_id", "chapter", "verse", "key"] + _GRK_COLS].itertuples(index=False):
        verse_tokens[(r.book_id, int(r.chapter), int(r.verse))].append(r)

    # Fallback parse tables: (book, key) → most common parse; key → most common parse
    def _mode_table(cols: list[str]) -> dict:
        grp = lxx.groupby(cols + _GRK_COLS[1:], dropna=False).size().reset_index(name="n")
        grp = grp.sort_values("n", ascending=False).drop_duplicates(cols)
        return {tuple(r[c] for c in cols) if len(cols) > 1 else r[cols[0]]: r for _, r in grp.iterrows()}

    by_book = _mode_table(["book_id", "key"])
    by_corpus = _mode_table(["key"])

    heb = ot[ot["greek"].notna() & (ot["greek"] != "")].copy()
    heb["key"] = heb["greek"].map(_vm.norm_greek)
    heb = heb[heb["key"] != ""]

    rows: list[dict] = []
    for (book, hch, hv), g in heb.groupby(["book", "chapter", "verse"], sort=False):
        hch, hv = int(hch), int(hv)
        targets = _vm.heb_to_lxx(book, hch, hv, "OG")
        pool: list = []
        for t in targets:
            pool.extend(verse_tokens.get(t, []))
        used = [False] * len(pool)
        lid = _vm._daniel_id(book, "OG")
        for r in g.itertuples(index=False):
            hit = None
            level = "none"
            for i, tok in enumerate(pool):
                if not used[i] and tok.key == r.key:
                    used[i] = True
                    hit, level = tok, "verse"
                    break
            if hit is None:
                hit = by_book.get((lid, r.key))
                level = "book" if hit is not None else "none"
            if hit is None:
                hit = by_corpus.get(r.key)
                level = "corpus" if hit is not None else "none"
            rec = {
                "xml_id": r.xml_id, "book": book, "heb_ch": hch, "heb_v": hv,
                "heb_text": r.text, "heb_lemma": r.lemma, "strong_h": r.strong_h,
                "heb_class": r.class_, "heb_form": str(r.type_ or "").strip() or str(r.class_ or ""),
                "heb_stem": r.stem or "", "heb_person": r.person or "", "heb_gender": r.gender or "",
                "heb_number": r.number or "", "heb_state": r.state or "",
                "greek": r.greek, "match_level": level,
            }
            if hit is not None:
                found = hit

                def get(c: str) -> str:
                    return str(getattr(found, c) if hasattr(found, "_fields") else found[c] or "")

                rec.update({
                    "grk_word": get("word") if level == "verse" else r.greek,
                    "grk_lemma": get("lemma"), "grk_strongs": get("strongs"),
                    "grk_pos": get("part_of_speech"), "grk_tense": get("tense"), "grk_voice": get("voice"),
                    "grk_mood": get("mood"), "grk_case": get("case_"), "grk_number": get("number"),
                    "grk_gender": get("gender"), "grk_person": get("person"),
                })
                rec["grk_form"] = _grk_form(rec["grk_pos"], rec["grk_tense"], rec["grk_voice"],
                                            rec["grk_mood"], rec["grk_case"])
            else:
                rec.update({c: "" for c in ("grk_word", "grk_lemma", "grk_strongs", "grk_pos", "grk_tense",
                                            "grk_voice", "grk_mood", "grk_case", "grk_number", "grk_gender",
                                            "grk_person")})
                rec["grk_form"] = "unknown"
            rows.append(rec)
    return pd.DataFrame(rows)


def load_morph_alignment(force_rebuild: bool = False) -> pd.DataFrame:
    """Return the Hebrew-token ↔ Greek-parse table, building it on first use (a few minutes)."""
    global _cache
    if _cache is not None and not force_rebuild:
        return _cache
    if _PARQUET.exists() and not force_rebuild:
        _cache = pd.read_parquet(_PARQUET)
        return _cache
    print("Building Hebrew ↔ Greek form alignment from MACULA + LXX (first run only)…")
    df = build_morph_alignment()
    _PARQUET.parent.mkdir(parents=True, exist_ok=True)
    df.to_parquet(_PARQUET, index=False)
    _cache = df
    return df


# ── Selection helpers ─────────────────────────────────────────────────────────

def _scope(df: pd.DataFrame, book: str | None, book_group: str | None) -> pd.DataFrame:
    if book:
        df = df[df["book"] == book]
    if book_group:
        df = df[df["book"].isin(book_ids_for_group(book_group))]
    return df


def _ci(df: pd.DataFrame, col: str, val: str | None) -> pd.DataFrame:
    if val is None:
        return df
    return df[df[col].astype(str).str.lower() == val.lower()]


def _dist(df: pd.DataFrame, col: str, min_count: int) -> pd.DataFrame:
    counts = df[col].value_counts()
    total = int(counts.sum())
    out = counts[counts >= min_count].reset_index()
    out.columns = [col, "count"]
    out["pct"] = (100.0 * out["count"] / total).round(1) if total else 0.0
    return out


# ── Public queries ────────────────────────────────────────────────────────────

def hebrew_to_greek_forms(conjugation: str | None = None, stem: str | None = None,
                          strong_h: str | None = None, book: str | None = None,
                          book_group: str | None = None, min_count: int = 1,
                          verbs_only: bool = True) -> pd.DataFrame:
    """
    Distribution of Greek forms rendering a Hebrew selection.

    conjugation : MACULA type_ — 'qatal', 'yiqtol', 'wayyiqtol', 'weqatal', 'imperative',
                  'jussive', 'cohortative', 'participle active', 'participle passive',
                  'infinitive construct', 'infinitive absolute'
    stem        : 'qal', 'niphal', 'piel', 'pual', 'hiphil', 'hophal', 'hithpael', …
    strong_h    : e.g. 'H3045' to restrict to one verb (יָדַע)
    """
    df = _scope(load_morph_alignment(), book, book_group)
    if verbs_only:
        df = df[df["heb_class"] == "verb"]
    df = _ci(df, "heb_form", conjugation)
    df = _ci(df, "heb_stem", stem)
    if strong_h:
        df = df[df["strong_h"] == _norm_h(strong_h)]
    return _dist(df, "grk_form", min_count)


def greek_to_hebrew_forms(tense: str | None = None, voice: str | None = None, mood: str | None = None,
                          strongs: str | None = None, book: str | None = None,
                          book_group: str | None = None, min_count: int = 1,
                          with_stem: bool = False) -> pd.DataFrame:
    """
    Distribution of Hebrew forms behind a Greek selection.

    tense/voice/mood : LXX labels — 'Aorist', 'Present', 'Future', 'Imperfect', 'Perfect',
                       'Pluperfect' / 'Active', 'Middle', 'Passive' / 'Indicative',
                       'Subjunctive', 'Optative', 'Imperative', 'Infinitive', 'Participle'
    strongs          : e.g. 'G4160' to restrict to one Greek verb (ποιέω)
    with_stem        : label Hebrew forms as 'stem form' (e.g. 'hiphil yiqtol')
    """
    df = _scope(load_morph_alignment(), book, book_group)
    df = df[df["grk_pos"] == "Verb"]
    df = _ci(df, "grk_tense", tense)
    df = _ci(df, "grk_voice", voice)
    df = _ci(df, "grk_mood", mood)
    if strongs:
        df = df[df["grk_strongs"].astype(str).str.upper().str.lstrip("G").str.lstrip("0")
                == strongs.upper().lstrip("G").lstrip("0")]
    df = df.copy()
    df["heb_form_label"] = (df["heb_stem"].where(df["heb_stem"] != "", "") + " " + df["heb_form"]).str.strip() \
        if with_stem else df["heb_form"]
    return _dist(df, "heb_form_label", min_count)


def morph_matrix(rows: str = "heb_form", cols: str = "grk_form", book: str | None = None,
                 book_group: str | None = None, pct: bool = True, min_row: int = 20,
                 min_col: int = 20, stem: bool = False) -> pd.DataFrame:
    """
    Cross-tabulation of Hebrew verb forms (rows) against Greek forms (columns).

    With ``pct=True`` each row sums to 100.  Rows and columns with fewer than
    ``min_row`` / ``min_col`` tokens overall are dropped to keep the table readable.
    """
    df = _scope(load_morph_alignment(), book, book_group)
    df = df[(df["heb_class"] == "verb") & (df["grk_form"] != "unknown")].copy()
    if stem and rows == "heb_form":
        df["heb_form"] = (df["heb_stem"] + " " + df["heb_form"]).str.strip()
    tab = pd.crosstab(df[rows], df[cols])
    tab = tab.loc[tab.sum(axis=1) >= min_row, tab.sum(axis=0) >= min_col]
    tab = tab.loc[tab.sum(axis=1).sort_values(ascending=False).index,
                  tab.sum(axis=0).sort_values(ascending=False).index]
    if pct:
        tab = (100.0 * tab.div(tab.sum(axis=1), axis=0)).round(1)
    return tab


def examples(conjugation: str | None = None, stem: str | None = None, strong_h: str | None = None,
             grk_tense: str | None = None, grk_voice: str | None = None, grk_mood: str | None = None,
             grk_pos: str | None = None, book: str | None = None, n: int = 10) -> pd.DataFrame:
    """Sample aligned tokens (with MT references) matching a Hebrew and/or Greek selection."""
    df = _scope(load_morph_alignment(), book, None)
    df = _ci(df, "heb_form", conjugation)
    df = _ci(df, "heb_stem", stem)
    if strong_h:
        df = df[df["strong_h"] == _norm_h(strong_h)]
    df = _ci(df, "grk_tense", grk_tense)
    df = _ci(df, "grk_voice", grk_voice)
    df = _ci(df, "grk_mood", grk_mood)
    df = _ci(df, "grk_pos", grk_pos)
    cols = ["book", "heb_ch", "heb_v", "heb_text", "heb_lemma", "heb_stem", "heb_form",
            "greek", "grk_lemma", "grk_form", "match_level"]
    return df[cols].head(n).reset_index(drop=True)


def _norm_h(s: str) -> str:
    s = s.strip().upper()
    if not s.startswith("H"):
        s = "H" + s
    return "H" + s[1:].lstrip("0")


# ── Printing ──────────────────────────────────────────────────────────────────

def print_hebrew_to_greek(conjugation: str | None = None, stem: str | None = None,
                          strong_h: str | None = None, book: str | None = None,
                          book_group: str | None = None, top: int = 15) -> None:
    """Print how a Hebrew form is rendered in the LXX (Greek tense/voice/mood distribution)."""
    sel = " ".join(x for x in (stem, conjugation) if x) or "all verb forms"
    scope = book or book_group or "whole OT"
    dist = hebrew_to_greek_forms(conjugation, stem, strong_h, book, book_group)
    total = int(dist["count"].sum())
    lemma = f" {strong_h}" if strong_h else ""
    print(f"\n=== Hebrew {sel}{lemma} → Greek forms  ({scope}, {total:,} aligned tokens) ===")
    print(dist.head(top).to_string(index=False))


def print_greek_to_hebrew(tense: str | None = None, voice: str | None = None, mood: str | None = None,
                          strongs: str | None = None, book: str | None = None,
                          book_group: str | None = None, top: int = 15, with_stem: bool = False) -> None:
    """Print which Hebrew forms lie behind a Greek form."""
    sel = " ".join(x for x in (tense, voice, mood) if x) or "all Greek verb forms"
    scope = book or book_group or "whole OT"
    dist = greek_to_hebrew_forms(tense, voice, mood, strongs, book, book_group, with_stem=with_stem)
    total = int(dist["count"].sum())
    lemma = f" {strongs}" if strongs else ""
    print(f"\n=== Greek {sel}{lemma} ← Hebrew forms  ({scope}, {total:,} aligned tokens) ===")
    print(dist.head(top).to_string(index=False))


def print_morph_matrix(book: str | None = None, book_group: str | None = None, stem: bool = False,
                       min_row: int = 20, min_col: int = 50) -> None:
    """Print the Hebrew-form × Greek-form matrix (row percentages)."""
    tab = morph_matrix(book=book, book_group=book_group, stem=stem, min_row=min_row, min_col=min_col)
    print(f"\n=== Hebrew verb form → Greek form (row %)  ({book or book_group or 'whole OT'}) ===")
    print(tab.to_string())


def morph_heatmap(book: str | None = None, book_group: str | None = None,
                  output_path: str | Path | None = None, stem: bool = False) -> Path | None:
    """Heatmap PNG of the Hebrew-form × Greek-form matrix."""
    try:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
    except ImportError:
        return None
    tab = morph_matrix(book=book, book_group=book_group, stem=stem, min_col=50)
    if tab.empty:
        return None
    fig, ax = plt.subplots(figsize=(max(8, 0.55 * len(tab.columns)), max(4, 0.45 * len(tab))))
    im = ax.imshow(tab.values, cmap="Blues", aspect="auto")
    ax.set_xticks(range(len(tab.columns)))
    ax.set_xticklabels(tab.columns, rotation=60, ha="right", fontsize=7)
    ax.set_yticks(range(len(tab.index)))
    ax.set_yticklabels(tab.index, fontsize=8)
    for i in range(tab.shape[0]):
        for j in range(tab.shape[1]):
            v = tab.values[i, j]
            if v >= 5:
                ax.text(j, i, f"{v:.0f}", ha="center", va="center", fontsize=6,
                        color="white" if v > 50 else "black")
    fig.colorbar(im, ax=ax, label="% of Hebrew form")
    ax.set_title(f"How the LXX renders Hebrew verb forms ({book or book_group or 'OT'})")
    fig.tight_layout()
    slug = (book or book_group or "ot").lower()
    out = Path(output_path) if output_path else ensure_chart_dir(_CHART_DIR) / f"{slug}-lxx-morph-map.png"
    out.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(out, dpi=150)
    plt.close(fig)
    return out


__all__ = [
    "load_morph_alignment", "build_morph_alignment",
    "hebrew_to_greek_forms", "greek_to_hebrew_forms", "morph_matrix", "examples",
    "print_hebrew_to_greek", "print_greek_to_hebrew", "print_morph_matrix", "morph_heatmap",
]
