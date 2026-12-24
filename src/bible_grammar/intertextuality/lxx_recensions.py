"""
Comparing Greek *editions* of the same book: Old Greek vs. Theodotion Daniel.

Scope and limitation
────────────────────
A full study of LXX recensions needs the Göttingen apparatus (Hexaplaric
readings, Lucianic text, Origen's asterisks), which is not freely
redistributable and therefore not in this project.  What *is* freely available
is Rahlfs' double text of Daniel: the Old Greek (``Dan``) and Theodotion
(``DanTh``), both already in the ``lxx`` table.  This module compares them
verse by verse, using the verse map so that the Hebrew/Aramaic text, OG and
Theodotion line up even where their numbering differs.

Adding another edition later (e.g. Swete's Codex Vaticanus text, Brenton's
Greek) means (1) loading it into the ``lxx`` table under its own ``lxx_book``
and ``book_id`` in ``core/lxx.py``, (2) listing it in ``EDITIONS`` below, and
(3) rebuilding the verse map, which maps every edition it finds.

Public API
──────────
EDITIONS                                       → {'OG': 'Dan', 'Th': 'DanTh'}
daniel_verse_comparison(chapter=None, src='eng') → DataFrame, one row per MT verse
daniel_chapter_summary()                       → per-chapter similarity and token counts
most_different_verses(n=20, min_tokens=6)      → verses where OG and Th diverge most
edition_text(edition, chapter, verse)          → the Greek text of one LXX-numbered verse
print_daniel_comparison(chapter=None, n=10)
print_verse_editions(chapter, verse, src='eng') → MT, OG and Th side by side
daniel_similarity_chart(output_path=None)      → Path | None

Similarity is the Jaccard index of accent-insensitive lemma sets, so a verse
rendered with the same vocabulary in a different order still scores high;
the point is to find where the two translators chose different words or
one of them has material the other lacks.
"""

from __future__ import annotations

from pathlib import Path

import pandas as pd

from ..core import db as _db
from ..core import verse_map as _vm
from ..core import versification as _vers
from ..core._utils import load_ot_data, ensure_chart_dir

EDITIONS: dict[str, str] = {"OG": "Dan", "Th": "DanTh"}

_CHART_DIR = Path("output") / "charts" / "both" / "lxx"


def _lemma_set(rows: pd.DataFrame) -> set[str]:
    return {k for k in (_vm.norm_greek(x) for x in rows["lemma"]) if k}


def _rows(lxx: pd.DataFrame, targets: list[tuple[str, int, int]]) -> pd.DataFrame:
    if not targets:
        return lxx.iloc[0:0]
    mask = pd.Series(False, index=lxx.index)
    for lid, c, v in targets:
        mask |= (lxx["book_id"] == lid) & (lxx["chapter"] == c) & (lxx["verse"] == v)
    return lxx[mask].sort_values(["chapter", "verse", "word_num"])


def edition_text(edition: str, chapter: int, verse: int) -> str:
    """Greek text of one verse (LXX numbering) in the given Daniel edition ('OG' or 'Th')."""
    lxx = _db.load_lxx()
    lid = EDITIONS[edition]
    rows = lxx[(lxx["book_id"] == lid) & (lxx["chapter"] == chapter) & (lxx["verse"] == verse)]
    return " ".join(rows.sort_values("word_num")["word"].tolist())


def daniel_verse_comparison(chapter: int | None = None, src: str = "eng") -> pd.DataFrame:
    """
    Old Greek vs. Theodotion for every MT verse of Daniel (optionally one chapter,
    numbered per ``src``: 'eng' or 'heb').

    Columns: heb_ch, heb_v, english_ref, og_ref, th_ref, og_tokens, th_tokens,
             shared_lemmas, og_only, th_only, similarity (0–1), og_only_lemmas, th_only_lemmas
    """
    ot = load_ot_data()
    dan = ot[ot["book"] == "Dan"]
    if chapter is not None:
        chapters = [c for c, _ in _vers.convert("Dan", chapter, 1, src, "heb")] or [chapter]
        dan = dan[dan["chapter"].isin(chapters)]
    lxx = _db.load_lxx()
    lxx = lxx[lxx["book_id"].isin(EDITIONS.values())]
    rows = []
    for (hch, hv), _ in dan.groupby(["chapter", "verse"], sort=True):
        hch, hv = int(hch), int(hv)
        og_t = _vm.heb_to_lxx("Dan", hch, hv, "OG")
        th_t = _vm.heb_to_lxx("Dan", hch, hv, "Th")
        og, th = _rows(lxx, og_t), _rows(lxx, th_t)
        a, b = _lemma_set(og), _lemma_set(th)
        union = a | b
        rows.append({
            "heb_ch": hch, "heb_v": hv,
            "english_ref": ", ".join(f"{c}:{v}" for c, v in _vers.heb_to_eng("Dan", hch, hv)) or "—",
            "og_ref": ", ".join(f"{c}:{v}" for _, c, v in og_t) or "—",
            "th_ref": ", ".join(f"{c}:{v}" for _, c, v in th_t) or "—",
            "og_tokens": len(og), "th_tokens": len(th),
            "shared_lemmas": len(a & b), "og_only": len(a - b), "th_only": len(b - a),
            "similarity": round(len(a & b) / len(union), 3) if union else None,
            "og_only_lemmas": " ".join(sorted(a - b)), "th_only_lemmas": " ".join(sorted(b - a)),
        })
    return pd.DataFrame(rows)


def daniel_chapter_summary() -> pd.DataFrame:
    """Per MT chapter: verses, OG and Th token totals, mean similarity, verses missing in either edition."""
    df = daniel_verse_comparison()
    out = []
    for ch, g in df.groupby("heb_ch"):
        out.append({
            "chapter": int(ch), "verses": len(g),
            "og_tokens": int(g["og_tokens"].sum()), "th_tokens": int(g["th_tokens"].sum()),
            "og_th_ratio": round(g["og_tokens"].sum() / g["th_tokens"].sum(), 2) if g["th_tokens"].sum() else None,
            "mean_similarity": (round(float(g["similarity"].dropna().mean()), 3)
                                if g["similarity"].notna().any() else None),
            "no_og_verse": int((g["og_tokens"] == 0).sum()), "no_th_verse": int((g["th_tokens"] == 0).sum()),
        })
    return pd.DataFrame(out)


def most_different_verses(n: int = 20, min_tokens: int = 6) -> pd.DataFrame:
    """Verses present in both editions where the shared vocabulary is smallest."""
    df = daniel_verse_comparison()
    df = df[(df["og_tokens"] >= min_tokens) & (df["th_tokens"] >= min_tokens) & df["similarity"].notna()]
    return df.sort_values("similarity").head(n).reset_index(drop=True)


def print_daniel_comparison(chapter: int | None = None, n: int = 10) -> None:
    """Formatted Old Greek vs. Theodotion report."""
    print("\n=== Daniel: Old Greek (OG) vs. Theodotion (Th), Rahlfs ===")
    summ = daniel_chapter_summary()
    if chapter is not None:
        summ = summ[summ["chapter"] == chapter]
    print(summ.to_string(index=False))
    df = daniel_verse_comparison(chapter)
    df = df[(df["og_tokens"] >= 6) & (df["th_tokens"] >= 6) & df["similarity"].notna()]
    print(f"\nVerses with the least shared vocabulary (top {n}):")
    cols = ["english_ref", "og_ref", "th_ref", "og_tokens", "th_tokens", "similarity",
            "og_only_lemmas", "th_only_lemmas"]
    print(df.sort_values("similarity").head(n)[cols].to_string(index=False))
    print("\nSimilarity = Jaccard index of lemma sets (1.0 = identical vocabulary). "
          "OG/Th ratio > 1 means the Old Greek is the longer text.")


def print_verse_editions(chapter: int, verse: int, src: str = "eng") -> None:
    """Print one Daniel verse in the MT (Hebrew/Aramaic), the Old Greek and Theodotion."""
    ot = load_ot_data()
    for hch, hv in _vers.convert("Dan", chapter, verse, src, "heb"):
        heb = ot[(ot["book"] == "Dan") & (ot["chapter"] == hch) & (ot["verse"] == hv)]
        print(f"\n=== Dan {chapter}:{verse} ({'English' if src == 'eng' else 'MT'} numbering) → MT {hch}:{hv} ===")
        print("MT : " + " ".join(heb["text"].tolist()))
        for ed in EDITIONS:
            t = _vm.heb_to_lxx("Dan", hch, hv, ed)
            ref = ", ".join(f"{c}:{v}" for _, c, v in t) or "—"
            text = " ".join(edition_text(ed, c, v) for _, c, v in t) if t else "(no verse)"
            print(f"{ed:<3}: [{ref}] {text}")


def daniel_similarity_chart(output_path: str | Path | None = None) -> Path | None:
    """Bar chart of mean OG–Th lemma similarity per chapter, with token-length ratio."""
    try:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
    except ImportError:
        return None
    summ = daniel_chapter_summary()
    fig, ax1 = plt.subplots(figsize=(9, 4.5))
    ax1.bar(summ["chapter"], summ["mean_similarity"].fillna(0), color="#1565C0",
            label="mean lemma similarity (OG vs Th)")
    ax1.set_ylim(0, 1)
    ax1.set_xlabel("Daniel chapter (MT numbering)")
    ax1.set_ylabel("Jaccard similarity")
    ax2 = ax1.twinx()
    ax2.plot(summ["chapter"], summ["og_th_ratio"], color="#C62828", marker="o", label="OG/Th token ratio")
    ax2.axhline(1.0, color="#C62828", linewidth=0.6, linestyle="--")
    ax2.set_ylabel("OG tokens / Th tokens")
    ax1.set_title("Daniel: Old Greek vs. Theodotion by chapter")
    h1, l1 = ax1.get_legend_handles_labels()
    h2, l2 = ax2.get_legend_handles_labels()
    ax1.legend(h1 + h2, l1 + l2, fontsize=8, loc="lower left")
    fig.tight_layout()
    out = Path(output_path) if output_path else ensure_chart_dir(_CHART_DIR) / "daniel-og-vs-theodotion.png"
    out.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(out, dpi=150)
    plt.close(fig)
    return out
