"""
LXX–MT divergence: pluses and minuses at verse and word level.

Two layers of evidence are combined:

* **Verse level** — the empirically validated verse map
  (``core/verse_map.py``) says which MT verses have no LXX counterpart
  (*minuses*, e.g. Jer 8:11–12, 17:1–4, 1 Sam 17:55–58) and which LXX verses
  no MT verse maps to (*pluses*, e.g. Psalm 151, the additions in Daniel 3).

* **Word level** — MACULA Hebrew attaches the LXX Greek word to each Hebrew
  token.  Within a verse pair, a Hebrew content word whose Greek counterpart is
  missing or not found in the LXX verse is an *unmatched Hebrew word*
  (candidate minus or free rendering); a Greek content word in the LXX verse
  that no Hebrew token points to is an *unmatched Greek word* (candidate plus
  or free rendering).

Content words are verbs, nouns, adjectives and adverbs.  Particles,
prepositions, pronouns and articles are excluded because translators add and
drop them freely.

Public API
──────────
verse_divergence(book, daniel='OG')               → {'mt_only': DataFrame, 'lxx_only': DataFrame}
word_divergence(book, chapter=None, daniel='OG')  → DataFrame, one row per MT verse
divergence_summary(book=None, daniel='OG')        → per-chapter (or per-book) totals and rates
most_divergent_verses(book=None, n=20, min_words=6) → verses with the lowest overlap
verse_detail(book, chapter, verse, src='eng')     → DataFrame: each Hebrew token with its Greek
print_divergence(book, chapter=None)              → formatted report
print_verse_detail(book, chapter, verse, src='eng')
divergence_chart(book, output_path=None)          → Path | None (plus/minus rates per chapter)

All *book* arguments take canonical codes (``'Jer'``); *chapter/verse*
arguments are English (KJV / ``words`` table) numbering unless ``src='heb'``.
Greek Daniel defaults to the Old Greek; pass ``daniel='Th'`` for Theodotion.

Caveats
───────
MACULA's alignment is not exhaustive: a Hebrew token can lack a Greek link even
when the LXX translates it, so word-level counts are upper bounds on true
minuses and pluses.  Use them to rank verses for manual study, not as final
figures.  See ``mt_only_verses`` / ``lxx_only_verses`` for the verse-level
list, which is far more reliable.
"""

from __future__ import annotations

from collections import Counter
from pathlib import Path

import pandas as pd

from ..core import db as _db
from ..core import verse_map as _vm
from ..core import versification as _vers
from ..core._utils import load_ot_data, ensure_chart_dir
from ..core.reference import all_book_ids

_HEB_CONTENT = {"verb", "noun", "adj", "adv"}
_GRK_CONTENT = {"Verb", "Noun", "Adjective", "Adverb"}

_CHART_DIR = Path("output") / "charts" / "both" / "lxx"


# ── Verse level ───────────────────────────────────────────────────────────────

def verse_divergence(book: str, daniel: str = "OG") -> dict[str, pd.DataFrame]:
    """Verse-level minuses (MT only) and pluses (LXX only) for one book."""
    return {
        "mt_only": _vm.mt_only_verses(book, daniel),
        "lxx_only": _vm.lxx_only_verses(book, daniel),
    }


# ── Word level ────────────────────────────────────────────────────────────────

def _lxx_verse_tokens(lxx: pd.DataFrame) -> dict[tuple[str, int, int], pd.DataFrame]:
    out: dict[tuple[str, int, int], pd.DataFrame] = {}
    for key, g in lxx.groupby(["book_id", "chapter", "verse"]):
        out[(str(key[0]), int(key[1]), int(key[2]))] = g
    return out


def _eng_ref(book: str, hch: int, hv: int) -> str:
    refs = _vers.heb_to_eng(book, hch, hv)
    return ", ".join(f"{c}:{v}" for c, v in refs) if refs else "—"


def word_divergence(book: str, chapter: int | None = None, daniel: str = "OG",
                    src: str = "eng") -> pd.DataFrame:
    """
    Word-level divergence for every MT verse of ``book`` (optionally one chapter).

    Returns one row per MT verse with:
      heb_ch, heb_v, english_ref, lxx_ref,
      heb_content, heb_unmatched, grk_content, grk_unmatched,
      overlap_pct (matched Hebrew content words / Hebrew content words),
      heb_unmatched_words (Hebrew surface forms), grk_unmatched_words (Greek surface forms)
    Verses with no LXX counterpart have lxx_ref '—' and every Hebrew word unmatched.
    """
    ot = load_ot_data()
    sub = ot[ot["book"] == book]
    if chapter is not None:
        chapters = [c for c, _ in _vers.convert(book, chapter, 1, src, "heb")] or [chapter]
        sub = sub[sub["chapter"].isin(chapters)]
    lxx = _db.load_lxx()
    lid = _vm._daniel_id(book, daniel)
    lxx_tokens = _lxx_verse_tokens(lxx[lxx["book_id"] == lid])

    rows = []
    for (hch, hv), g in sub.groupby(["chapter", "verse"], sort=True):
        hch, hv = int(hch), int(hv)
        content = g[g["class_"].isin(_HEB_CONTENT)]
        targets = _vm.heb_to_lxx(book, hch, hv, daniel)
        frames = [lxx_tokens[t] for t in targets if t in lxx_tokens]
        if frames:
            lv = pd.concat(frames)
            grk_content = lv[lv["part_of_speech"].isin(_GRK_CONTENT)]
            pool: Counter = Counter(_vm.norm_greek(w) for w in lv["word"])
        else:
            grk_content = lxx.iloc[0:0]
            pool = Counter()
        unmatched_heb: list[str] = []
        matched = 0
        for text, greek in zip(content["text"], content["greek"]):
            key = _vm.norm_greek(greek)
            if key and pool.get(key, 0) > 0:
                pool[key] -= 1
                matched += 1
            else:
                unmatched_heb.append(str(text))
        # Greek content words never pointed to by any Hebrew token (content or not)
        claimed: Counter = Counter(_vm.norm_greek(x) for x in g["greek"] if _vm.norm_greek(x))
        unmatched_grk: list[str] = []
        for w in grk_content["word"]:
            k = _vm.norm_greek(w)
            if claimed.get(k, 0) > 0:
                claimed[k] -= 1
            else:
                unmatched_grk.append(str(w))
        n_c = len(content)
        rows.append({
            "book": book, "heb_ch": hch, "heb_v": hv,
            "english_ref": _eng_ref(book, hch, hv),
            "lxx_ref": ", ".join(f"{c}:{v}" for _, c, v in targets) if targets else "—",
            "heb_content": n_c, "heb_unmatched": len(unmatched_heb),
            "grk_content": len(grk_content), "grk_unmatched": len(unmatched_grk),
            "overlap_pct": round(100.0 * matched / n_c, 1) if n_c else None,
            "heb_unmatched_words": " ".join(unmatched_heb),
            "grk_unmatched_words": " ".join(unmatched_grk),
        })
    return pd.DataFrame(rows)


def divergence_summary(book: str | None = None, daniel: str = "OG") -> pd.DataFrame:
    """
    Aggregate divergence per chapter of ``book``, or per book across the OT
    when ``book`` is None.

    Columns: unit, verses, mt_only_verses, lxx_only_verses, heb_content,
    heb_unmatched, heb_unmatched_pct, grk_content, grk_unmatched, grk_unmatched_pct
    """
    books = [book] if book else all_book_ids("OT")
    rows = []
    for b in books:
        wd = word_divergence(b, daniel=daniel)
        vd = verse_divergence(b, daniel)
        groups: list[tuple[int | str, pd.DataFrame]]
        if book:
            groups = [(int(c), g) for c, g in wd.groupby("heb_ch")]
            mt_by = vd["mt_only"].groupby("heb_ch").size() if len(vd["mt_only"]) else pd.Series(dtype=int)
            lx_by = vd["lxx_only"].groupby("grk_ch").size() if len(vd["lxx_only"]) else pd.Series(dtype=int)
        else:
            groups = [(b, wd)]
            mt_by = pd.Series({b: len(vd["mt_only"])})
            lx_by = pd.Series({b: len(vd["lxx_only"])})
        for unit, g in groups:
            hc, hu = int(g["heb_content"].sum()), int(g["heb_unmatched"].sum())
            gc, gu = int(g["grk_content"].sum()), int(g["grk_unmatched"].sum())
            rows.append({
                "unit": unit, "verses": len(g),
                "mt_only_verses": int(mt_by.get(unit, 0)),
                "lxx_only_verses": int(lx_by.get(unit, 0)),
                "heb_content": hc, "heb_unmatched": hu,
                "heb_unmatched_pct": round(100.0 * hu / hc, 1) if hc else None,
                "grk_content": gc, "grk_unmatched": gu,
                "grk_unmatched_pct": round(100.0 * gu / gc, 1) if gc else None,
            })
    return pd.DataFrame(rows)


def most_divergent_verses(book: str | None = None, n: int = 20, min_words: int = 6,
                          daniel: str = "OG") -> pd.DataFrame:
    """Verses (with at least ``min_words`` Hebrew content words) ranked by lowest overlap."""
    books = [book] if book else all_book_ids("OT")
    wd = pd.concat([word_divergence(b, daniel=daniel) for b in books], ignore_index=True)
    wd = wd[(wd["heb_content"] >= min_words) & wd["overlap_pct"].notna()]
    return wd.sort_values(["overlap_pct", "heb_content"], ascending=[True, False]).head(n).reset_index(drop=True)


def verse_detail(book: str, chapter: int, verse: int, src: str = "eng",
                 daniel: str = "OG") -> pd.DataFrame:
    """
    Token-by-token view of one verse: Hebrew word, gloss, aligned Greek word,
    and whether that Greek word is found in the mapped LXX verse.  Followed by
    the LXX words no Hebrew token points to (``hebrew`` empty).
    """
    ot = load_ot_data()
    hrefs = _vers.convert(book, chapter, verse, src, "heb")
    rows = []
    lxx = _db.load_lxx()
    lid = _vm._daniel_id(book, daniel)
    for hch, hv in hrefs:
        g = ot[(ot["book"] == book) & (ot["chapter"] == hch) & (ot["verse"] == hv)]
        targets = _vm.heb_to_lxx(book, hch, hv, daniel)
        lv = lxx[(lxx["book_id"] == lid) & lxx.apply(
            lambda r: (lid, int(r["chapter"]), int(r["verse"])) in targets, axis=1)] if targets else lxx.iloc[0:0]
        pool: Counter = Counter(_vm.norm_greek(w) for w in lv["word"])
        claimed: Counter = Counter()
        for r in g.itertuples(index=False):
            key = _vm.norm_greek(r.greek)
            found = bool(key) and pool.get(key, 0) > 0
            if found:
                pool[key] -= 1
                claimed[key] += 1
            rows.append({"mt_ref": f"{book} {hch}:{hv}", "hebrew": r.text, "gloss": r.english,
                         "class": r.class_, "greek": r.greek if key else "", "in_lxx_verse": found})
        for r in lv.itertuples(index=False):
            k = _vm.norm_greek(r.word)
            if claimed.get(k, 0) > 0:
                claimed[k] -= 1
                continue
            rows.append({"mt_ref": f"{book} {hch}:{hv}", "hebrew": "", "gloss": r.translation,
                         "class": r.part_of_speech, "greek": r.word, "in_lxx_verse": True})
    return pd.DataFrame(rows)


# ── Printing ──────────────────────────────────────────────────────────────────

def print_divergence(book: str, chapter: int | None = None, daniel: str = "OG", top: int = 10) -> None:
    """Formatted LXX–MT divergence report for a book or one (English-numbered) chapter."""
    label = f"{book} {chapter}" if chapter else book
    print(f"\n=== LXX–MT divergence: {label}  (Greek Daniel: {daniel}) ===")
    vd = verse_divergence(book, daniel)
    mt_only, lxx_only = vd["mt_only"], vd["lxx_only"]
    hchs: set[int] = set()
    if chapter is not None:
        hchs = {c for c, _ in _vers.convert(book, chapter, 1, "eng", "heb")} or {chapter}
        mt_only = mt_only[mt_only["heb_ch"].isin(hchs)]
    print(f"\nMT verses with no LXX counterpart: {len(mt_only)}")
    if len(mt_only):
        print("  " + ", ".join(mt_only["english_ref"].tolist()[:60]) + (" …" if len(mt_only) > 60 else ""))
    if chapter is None:
        print(f"LXX verses with no MT counterpart: {len(lxx_only)}")
        if len(lxx_only):
            print("  " + ", ".join(f"{c}:{v}" for c, v in zip(lxx_only["grk_ch"], lxx_only["grk_v"]))[:400])
    summ = divergence_summary(book, daniel)
    if chapter is not None:
        summ = summ[summ["unit"].isin(hchs)]
    print("\nPer chapter (MT numbering):")
    cols = ["unit", "verses", "mt_only_verses", "heb_content", "heb_unmatched", "heb_unmatched_pct",
            "grk_content", "grk_unmatched", "grk_unmatched_pct"]
    print(summ[cols].to_string(index=False))
    wd = word_divergence(book, chapter, daniel)
    wd = wd[wd["overlap_pct"].notna() & (wd["heb_content"] >= 5)]
    print(f"\nLowest-overlap verses (≥5 Hebrew content words), top {top}:")
    print(wd.sort_values("overlap_pct").head(top)[
        ["english_ref", "lxx_ref", "heb_content", "overlap_pct", "heb_unmatched_words", "grk_unmatched_words"]
    ].to_string(index=False))
    print("\nNote: word-level figures are upper bounds (MACULA does not align every token); "
          "verse-level lists are reliable.")


def print_verse_detail(book: str, chapter: int, verse: int, src: str = "eng", daniel: str = "OG") -> None:
    """Print the token view of one verse; ✓ = aligned Greek found in the mapped LXX verse."""
    df = verse_detail(book, chapter, verse, src, daniel)
    if df.empty:
        print(f"No data for {book} {chapter}:{verse}")
        return
    numbering = "English" if src == "eng" else "MT"
    print(f"\n=== {book} {chapter}:{verse} ({numbering} numbering) → MT {df['mt_ref'].iloc[0]} ===")
    for r in df.itertuples(index=False):
        if r.hebrew:
            mark = "✓" if r.in_lxx_verse else ("·" if not r.greek else "✗")
            print(f"  {mark} {r.hebrew:<14} {r.gloss:<18} {r.greek}")
        else:
            print(f"  + {'':<14} {r.gloss:<18} {r.greek}   (LXX word with no Hebrew link)")
    print("  ✓ aligned and present · no Greek link ✗ Greek link not in this LXX verse + LXX-only word")


# ── Chart ─────────────────────────────────────────────────────────────────────

def divergence_chart(book: str, output_path: str | Path | None = None, daniel: str = "OG") -> Path | None:
    """Bar chart of unmatched-word rates per chapter (Hebrew side and Greek side)."""
    try:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
    except ImportError:
        return None
    summ = divergence_summary(book, daniel)
    if summ.empty:
        return None
    fig, ax = plt.subplots(figsize=(max(8, len(summ) * 0.35), 4.5))
    x = range(len(summ))
    ax.bar([i - 0.2 for i in x], summ["heb_unmatched_pct"].fillna(0), width=0.4,
           label="Hebrew words without LXX match (%)", color="#1565C0")
    ax.bar([i + 0.2 for i in x], summ["grk_unmatched_pct"].fillna(0), width=0.4,
           label="LXX words without Hebrew link (%)", color="#C62828")
    ax.set_xticks(list(x))
    ax.set_xticklabels(summ["unit"].astype(str), rotation=90, fontsize=7)
    ax.set_xlabel("Chapter (MT numbering)")
    ax.set_ylabel("% of content words")
    ax.set_title(f"LXX–MT word-level divergence by chapter: {book}")
    ax.legend(fontsize=8)
    fig.tight_layout()
    out = Path(output_path) if output_path else ensure_chart_dir(_CHART_DIR) / f"{book.lower()}-lxx-divergence.png"
    out.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(out, dpi=150)
    plt.close(fig)
    return out
