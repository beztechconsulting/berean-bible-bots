"""Build the LXX–MT divergence report: verse-level pluses and minuses, word-level
divergence by book, the Hebrew ↔ Greek verb-form map, and Old Greek vs.
Theodotion Daniel.

Output: output/reports/both/intertextuality/lxx-mt-divergence/
  lxx-mt-divergence.md                 — the report
  lxx-mt-divergence-by-book.csv        — per-book verse and word-level figures
  lxx-mt-only-verses.csv               — every MT verse with no LXX counterpart
  lxx-only-verses.csv                  — every LXX verse with no MT counterpart
  lxx-morph-matrix.csv                 — Hebrew form × Greek form (row %)
  daniel-og-vs-th.csv                  — per-chapter OG/Th comparison
  lxx-mt-divergence-by-book.png, ot-lxx-morph-map.png, daniel-og-vs-theodotion.png
  README.md                            — index

Run from the repo root:  python scripts/both/intertextuality/build_lxx_mt_divergence_report.py
"""
from __future__ import annotations

import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "src"))

from bible_grammar.core.reference import all_book_ids, book_info  # noqa: E402
from bible_grammar.core import verse_map as vm  # noqa: E402
from bible_grammar.intertextuality.lxx_divergence import divergence_summary, most_divergent_verses  # noqa: E402
from bible_grammar.intertextuality.lxx_morph_map import (  # noqa: E402
    hebrew_to_greek_forms, greek_to_hebrew_forms, morph_matrix, morph_heatmap,
)
from bible_grammar.intertextuality.lxx_recensions import daniel_chapter_summary, daniel_similarity_chart  # noqa: E402

OUT = Path("output/reports/both/intertextuality/lxx-mt-divergence")
OUT.mkdir(parents=True, exist_ok=True)

_NOTABLE = ["Jer", "1Sa", "1Ki", "Exo", "Pro", "Dan", "Neh", "Jos", "Psa", "Job"]


def _md(df: pd.DataFrame, index: bool = False) -> str:
    return df.to_markdown(index=index)


def _collapse(refs: list[tuple[int, int]]) -> str:
    """Collapse [(8,11),(8,12),(10,6),(10,7),(10,8)] → '8:11-12, 10:6-8'."""
    out: list[str] = []
    i = 0
    while i < len(refs):
        c, v = refs[i]
        j = i
        while j + 1 < len(refs) and refs[j + 1] == (c, refs[j][1] + 1):
            j += 1
        out.append(f"{c}:{v}" if j == i else f"{c}:{v}-{refs[j][1]}")
        i = j + 1
    return ", ".join(out)


def main() -> None:
    books = all_book_ids("OT")

    # ── verse level ──────────────────────────────────────────────────────────
    mt_rows, lxx_rows, per_book = [], [], []
    for b in books:
        mt = vm.mt_only_verses(b)
        lx = vm.lxx_only_verses(b)
        for r in mt.itertuples(index=False):
            mt_rows.append({"book": b, "mt_chapter": r.heb_ch, "mt_verse": r.heb_v,
                            "english_ref": r.english_ref, "content_words_aligned": r.n_forms})
        for r in lx.itertuples(index=False):
            lxx_rows.append({"book": b, "lxx_chapter": r.grk_ch, "lxx_verse": r.grk_v, "lxx_words": r.n_words})
        per_book.append({"book": b, "name": book_info(b)["name"], "mt_only_verses": len(mt), "lxx_only_verses": len(lx)})
    mt_df = pd.DataFrame(mt_rows)
    lxx_df = pd.DataFrame(lxx_rows)
    mt_df.to_csv(OUT / "lxx-mt-only-verses.csv", index=False)
    lxx_df.to_csv(OUT / "lxx-only-verses.csv", index=False)

    # ── word level ───────────────────────────────────────────────────────────
    print("Computing word-level divergence for every book …")
    summ = divergence_summary(None).rename(columns={"unit": "book"})
    by_book = pd.DataFrame(per_book).merge(summ.drop(columns=["mt_only_verses", "lxx_only_verses"]), on="book")
    by_book.to_csv(OUT / "lxx-mt-divergence-by-book.csv", index=False)

    # chart: unmatched % per book
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    fig, ax = plt.subplots(figsize=(13, 4.8))
    x = range(len(by_book))
    ax.bar([i - 0.2 for i in x], by_book["heb_unmatched_pct"], width=0.4, color="#1565C0",
           label="Hebrew content words without LXX match (%)")
    ax.bar([i + 0.2 for i in x], by_book["grk_unmatched_pct"], width=0.4, color="#C62828",
           label="LXX content words without Hebrew link (%)")
    ax.set_xticks(list(x))
    ax.set_xticklabels(by_book["book"], rotation=90, fontsize=8)
    ax.set_ylabel("% of content words")
    ax.set_title("LXX–MT word-level divergence by book (MACULA alignment)")
    ax.legend(fontsize=8)
    fig.tight_layout()
    fig.savefig(OUT / "lxx-mt-divergence-by-book.png", dpi=150)
    plt.close(fig)

    top_verses = most_divergent_verses(None, n=30, min_words=8)

    # ── form map ─────────────────────────────────────────────────────────────
    matrix = morph_matrix(min_row=50, min_col=300)
    matrix.to_csv(OUT / "lxx-morph-matrix.csv")
    morph_heatmap(output_path=OUT / "ot-lxx-morph-map.png")
    h2g = {f: hebrew_to_greek_forms(f, min_count=1).head(6)
           for f in ["wayyiqtol", "qatal", "yiqtol", "weqatal", "imperative", "jussive", "cohortative",
                     "participle active", "infinitive construct", "infinitive absolute"]}
    g2h = {
        "aorist indicative": greek_to_hebrew_forms("Aorist", mood="Indicative").head(6),
        "future indicative": greek_to_hebrew_forms("Future", mood="Indicative").head(6),
        "aorist subjunctive": greek_to_hebrew_forms("Aorist", mood="Subjunctive").head(6),
        "present participle": greek_to_hebrew_forms("Present", mood="Participle").head(6),
        "perfect participle": greek_to_hebrew_forms("Perfect", mood="Participle", with_stem=True).head(6),
        "aorist infinitive": greek_to_hebrew_forms("Aorist", mood="Infinitive").head(6),
    }

    # ── recensions ───────────────────────────────────────────────────────────
    dan = daniel_chapter_summary()
    dan.to_csv(OUT / "daniel-og-vs-th.csv", index=False)
    daniel_similarity_chart(output_path=OUT / "daniel-og-vs-theodotion.png")

    # ── key observations ─────────────────────────────────────────────────────
    total_mt_only = int(by_book["mt_only_verses"].sum())
    total_lxx_only = int(by_book["lxx_only_verses"].sum())
    top_minus = by_book.sort_values("mt_only_verses", ascending=False).head(4)
    top_word = by_book.sort_values("heb_unmatched_pct", ascending=False).head(4)
    low_word = by_book.sort_values("heb_unmatched_pct").head(3)
    way = h2g["wayyiqtol"].iloc[0]
    yiq = hebrew_to_greek_forms("yiqtol").set_index("grk_form")
    fut_share = yiq.loc[[i for i in yiq.index if i.startswith("future")], "pct"].sum()
    inf = hebrew_to_greek_forms("infinitive absolute").set_index("grk_form")

    lines: list[str] = []
    lines.append("# LXX–MT Divergence: Pluses, Minuses and the Verb-Form Map\n")
    lines.append("Where the Septuagint (Rahlfs, CenterBLC edition) diverges from the Masoretic Text "
                 "(WLC via MACULA Hebrew), at verse level and word level, plus how Hebrew verb forms map "
                 "to Greek verb forms and a comparison of the two Greek Daniels.\n")
    lines.append("## Contents\n")
    for h in ["Key Observations", "Method and Caveats", "Verse-Level Pluses and Minuses by Book",
              "MT-Only and LXX-Only Verses in the Most Affected Books", "Word-Level Divergence by Book",
              "Most Divergent Verses", "Hebrew → Greek Verb Forms", "Greek → Hebrew Verb Forms",
              "Hebrew Form × Greek Form Matrix", "Old Greek vs. Theodotion Daniel", "Data Files"]:
        lines.append(f"- [{h}](#{h.lower().replace(' ', '-').replace('→', '').replace('×', '').replace('.', '').replace(',', '').replace('--', '-')})")
    lines.append("")
    lines.append("## Key Observations\n")
    lines.append(f"- **{total_mt_only} MT verses have no LXX counterpart** and **{total_lxx_only} LXX verses have no MT "
                 f"counterpart** (verse level, after reconciling the three numbering traditions). "
                 f"Before reconciliation the raw mismatch was 2,083 and 1,789, almost all of it numbering, not text.")
    lines.append("- The MT-only verses concentrate in " + ", ".join(
        f"**{r.name}** ({r.mt_only_verses})" for r in top_minus.itertuples()) +
        ": Jeremiah's shorter Greek text (8:11–12, 10:6–8, 10, 17:1–4, 29:16–20, 33:14–26, 39:4–13, 51:44–49, 52:28–30), "
        "the shorter LXX David-and-Goliath story (1 Sam 17:12–31, 41, 50, 55–58; 18:1–5, 10–11, 17–19, 30), and the "
        "Kings miscellanies.")
    lines.append("- The LXX-only verses are dominated by the Daniel additions (3:24–90), Psalm 151, and the "
                 "Exodus tabernacle account.")
    lines.append("- Word-level divergence (Hebrew content words whose Greek counterpart is not found in the "
                 "mapped LXX verse) is highest in " + ", ".join(
                     f"**{r.name}** ({r.heb_unmatched_pct:.0f}%)" for r in top_word.itertuples()) +
                 " and lowest in " + ", ".join(f"{r.name} ({r.heb_unmatched_pct:.0f}%)" for r in low_word.itertuples()) +
                 "; the OT-wide figure is "
                 f"{100 * by_book['heb_unmatched'].sum() / by_book['heb_content'].sum():.0f}%. "
                 "Treat these as upper bounds (see caveats).")
    lines.append(f"- **Verb forms:** wayyiqtol → {way['grk_form']} {way['pct']:.0f}%; yiqtol → future indicative "
                 f"{fut_share:.0f}% and aorist subjunctive {yiq.loc['aorist active subjunctive', 'pct']:.0f}%; the "
                 f"infinitive absolute is rendered by a cognate dative noun {inf.loc['noun (dative)', 'pct']:.0f}% of "
                 f"the time (θανάτῳ ἀποθανεῖσθε) and by a participle {inf.loc['present active participle', 'pct']:.0f}%.")
    lines.append(f"- **Daniel:** the Old Greek is {dan.set_index('chapter').loc[4, 'og_th_ratio']:.2f}× the length of "
                 f"Theodotion in chapter 4 and {dan.set_index('chapter').loc[5, 'og_th_ratio']:.2f}× in chapter 5; "
                 "the two agree most closely in chapters 7–12.\n")

    lines.append("## Method and Caveats\n")
    lines.append("- **Verse map.** STEPBible's TVTMS table gives the English ↔ Hebrew ↔ Greek numbering for every "
                 "passage where the traditions differ. Because the CenterBLC edition does not follow the Greek "
                 "tradition uniformly, each MT verse's candidates are tested against the text: the LXX verse that "
                 "contains the most of the Greek words MACULA attaches to that verse's Hebrew tokens wins. A verse "
                 "whose aligned Greek words are found nowhere in the book is a minus; an LXX verse no MT verse maps "
                 "to is a plus.")
    lines.append("- **Word level.** Content words only (verbs, nouns, adjectives, adverbs). MACULA's alignment is not "
                 "exhaustive, so a Hebrew word can lack a Greek link even when the LXX translates it; word-level "
                 "percentages are therefore upper bounds, useful for ranking chapters and verses for manual study.")
    lines.append("- **Form map.** The Greek form MACULA attaches to a Hebrew token is looked up in the mapped LXX verse "
                 "to recover its parse (fallback: the most common parse of that form in the book, then corpus-wide). "
                 "`unknown` means the form could not be found.")
    lines.append("- **Recensions.** Only Rahlfs' Old Greek and Theodotion Daniel are available; Hexaplaric and "
                 "Lucianic readings need the Göttingen apparatus, which is not freely redistributable.")
    lines.append("- References in the tables are MT numbering unless marked English. Use `/verse-map` to convert.\n")

    lines.append("## Verse-Level Pluses and Minuses by Book\n")
    tbl = by_book[["book", "name", "verses", "mt_only_verses", "lxx_only_verses"]].rename(columns={
        "book": "Code", "name": "Book", "verses": "MT verses", "mt_only_verses": "MT-only (LXX minus)",
        "lxx_only_verses": "LXX-only (LXX plus)"})
    tot = pd.DataFrame([{"Code": "", "Book": "**Total**", "MT verses": int(tbl["MT verses"].sum()),
                         "MT-only (LXX minus)": total_mt_only, "LXX-only (LXX plus)": total_lxx_only}])
    lines.append(_md(pd.concat([tbl, tot], ignore_index=True)))
    lines.append("")

    lines.append("## MT-Only and LXX-Only Verses in the Most Affected Books\n")
    lines.append("MT numbering; English numbering differs in Psalms, Joel, Malachi and a few other places.\n")
    for b in _NOTABLE:
        m = mt_df[mt_df["book"] == b]
        x = lxx_df[lxx_df["book"] == b]
        if m.empty and x.empty:
            continue
        lines.append(f"### {book_info(b)['name']}\n")
        if not m.empty:
            lines.append(f"- **MT only ({len(m)}):** " + _collapse(list(zip(m["mt_chapter"], m["mt_verse"]))))
        if not x.empty:
            lines.append(f"- **LXX only ({len(x)}):** " + _collapse(list(zip(x["lxx_chapter"], x["lxx_verse"]))))
        lines.append("")

    lines.append("## Word-Level Divergence by Book\n")
    lines.append("![Word-level divergence by book](lxx-mt-divergence-by-book.png)\n")
    wb = by_book[["book", "heb_content", "heb_unmatched", "heb_unmatched_pct", "grk_content", "grk_unmatched",
                  "grk_unmatched_pct"]].rename(columns={
                      "book": "Book", "heb_content": "Hebrew content words", "heb_unmatched": "unmatched",
                      "heb_unmatched_pct": "unmatched %", "grk_content": "LXX content words",
                      "grk_unmatched": "unmatched (LXX side)", "grk_unmatched_pct": "unmatched % (LXX side)"})
    lines.append(_md(wb))
    lines.append("")

    lines.append("## Most Divergent Verses\n")
    lines.append("Verses with at least 8 Hebrew content words and the lowest share found in the mapped LXX verse "
                 "(MT-only verses excluded; references in English numbering).\n")
    tv = top_verses[top_verses["lxx_ref"] != "—"][["book", "english_ref", "lxx_ref", "heb_content", "overlap_pct",
                                                    "heb_unmatched_words", "grk_unmatched_words"]].head(25)
    tv = tv.rename(columns={"book": "Book", "english_ref": "Ref (Eng)", "lxx_ref": "LXX ref",
                            "heb_content": "Hebrew content words", "overlap_pct": "matched %",
                            "heb_unmatched_words": "Hebrew words not matched", "grk_unmatched_words": "LXX words not linked"})
    lines.append(_md(tv))
    lines.append("")

    lines.append("## Hebrew → Greek Verb Forms\n")
    lines.append("Top Greek renderings of each Hebrew verb form (whole OT; percentages of aligned tokens).\n")
    for form, d in h2g.items():
        lines.append(f"**{form}** — " + "; ".join(f"{r.grk_form} {r.pct:.0f}%" for r in d.itertuples()))
        lines.append("")

    lines.append("## Greek → Hebrew Verb Forms\n")
    lines.append("Which Hebrew forms lie behind each Greek verb form (whole OT).\n")
    for form, d in g2h.items():
        lines.append(f"**{form}** — " + "; ".join(f"{r.heb_form_label} {r.pct:.0f}%" for r in d.itertuples()))
        lines.append("")

    lines.append("## Hebrew Form × Greek Form Matrix\n")
    lines.append("![Hebrew form × Greek form heatmap](ot-lxx-morph-map.png)\n")
    lines.append("Row percentages; Greek forms with fewer than 300 aligned tokens omitted (full table in the CSV).\n")
    lines.append(_md(matrix.reset_index().rename(columns={"heb_form": "Hebrew form"})))
    lines.append("")

    lines.append("## Old Greek vs. Theodotion Daniel\n")
    lines.append("![Daniel OG vs Theodotion](daniel-og-vs-theodotion.png)\n")
    lines.append(_md(dan.rename(columns={
        "chapter": "Chapter", "verses": "MT verses", "og_tokens": "OG tokens", "th_tokens": "Th tokens",
        "og_th_ratio": "OG/Th", "mean_similarity": "mean lemma similarity",
        "no_og_verse": "verses absent in OG", "no_th_verse": "verses absent in Th"})))
    lines.append("")

    lines.append("## Data Files\n")
    lines.append("- [lxx-mt-divergence-by-book.csv](lxx-mt-divergence-by-book.csv) — per-book verse and word-level figures")
    lines.append("- [lxx-mt-only-verses.csv](lxx-mt-only-verses.csv) — every MT verse with no LXX counterpart")
    lines.append("- [lxx-only-verses.csv](lxx-only-verses.csv) — every LXX verse with no MT counterpart")
    lines.append("- [lxx-morph-matrix.csv](lxx-morph-matrix.csv) — Hebrew form × Greek form (row %)")
    lines.append("- [daniel-og-vs-th.csv](daniel-og-vs-th.csv) — per-chapter Old Greek vs. Theodotion")
    lines.append("\nBuilt by `scripts/both/intertextuality/build_lxx_mt_divergence_report.py`.")

    (OUT / "lxx-mt-divergence.md").write_text("\n".join(lines), encoding="utf-8")

    readme = [
        "# LXX–MT Divergence\n",
        "Where the Septuagint diverges from the Masoretic Text: verse-level pluses and minuses, word-level "
        "divergence by book, the Hebrew ↔ Greek verb-form map, and Old Greek vs. Theodotion Daniel.\n",
        "← [Back to intertextuality reports](../README.md)\n",
        "| File | Contents |", "|---|---|",
        "| [lxx-mt-divergence.md](lxx-mt-divergence.md) | The report |",
        "| [lxx-mt-divergence-by-book.csv](lxx-mt-divergence-by-book.csv) | Per-book verse and word-level figures |",
        "| [lxx-mt-only-verses.csv](lxx-mt-only-verses.csv) | MT verses with no LXX counterpart |",
        "| [lxx-only-verses.csv](lxx-only-verses.csv) | LXX verses with no MT counterpart |",
        "| [lxx-morph-matrix.csv](lxx-morph-matrix.csv) | Hebrew form × Greek form matrix |",
        "| [daniel-og-vs-th.csv](daniel-og-vs-th.csv) | Old Greek vs. Theodotion per chapter |",
        "| lxx-mt-divergence-by-book.png · ot-lxx-morph-map.png · daniel-og-vs-theodotion.png | Charts |",
    ]
    (OUT / "README.md").write_text("\n".join(readme) + "\n", encoding="utf-8")
    print(f"Report: {OUT / 'lxx-mt-divergence.md'}")


if __name__ == "__main__":
    main()
