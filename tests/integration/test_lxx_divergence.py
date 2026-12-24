"""Behavioral tests for the LXX–MT divergence toolkit — the verse map
(core/verse_map.py), pluses/minuses (intertextuality/lxx_divergence.py),
the Hebrew ↔ Greek form map (intertextuality/lxx_morph_map.py) and the
Daniel OG/Theodotion comparison (intertextuality/lxx_recensions.py).

These need the processed corpus (words, lxx, MACULA Hebrew) and build their
own caches on first run (lxx_verse_map.parquet ~10 s, lxx_morph_align.parquet
~1 min).  Expected values are well-established facts of LXX scholarship, so a
failure means the data or the mapping regressed, not that the text changed.
"""

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "src"))

_PROCESSED = Path(__file__).resolve().parents[2] / "data" / "processed"

pytestmark = pytest.mark.integration


def _skip_if_missing() -> None:
    for name in ("words.parquet", "lxx.parquet", "macula_syntax_ot.parquet"):
        if not (_PROCESSED / name).exists():
            pytest.skip(f"Data file not found: {_PROCESSED / name}")


# ── verse map ─────────────────────────────────────────────────────────────────

class TestVerseMap:
    def test_psalm_renumbering(self) -> None:
        _skip_if_missing()
        from bible_grammar.core.verse_map import eng_to_lxx, lxx_to_eng, heb_to_lxx
        # English Psa 51:1 = MT 51:3 = LXX 50:3
        assert eng_to_lxx("Psa", 51, 1) == [("Psa", 50, 3)]
        assert heb_to_lxx("Psa", 51, 3) == [("Psa", 50, 3)]
        assert lxx_to_eng("Psa", 50, 3) == [("Psa", 51, 1)]
        # English Psa 10:1 = LXX 9:22 (Psalms 9–10 are one psalm in Greek)
        assert eng_to_lxx("Psa", 10, 1) == [("Psa", 9, 22)]

    def test_jeremiah_reordering(self) -> None:
        _skip_if_missing()
        from bible_grammar.core.verse_map import eng_to_lxx
        from bible_grammar.core.versification import eng_to_grk
        # TVTMS records the Göttingen-style numbering (32:6); Rahlfs/CenterBLC keeps
        # the MT verse numbers inside the relocated chapter (32:20). The text decides.
        assert eng_to_grk("Jer", 25, 20) == [(32, 6)]
        assert eng_to_lxx("Jer", 25, 20) == [("Jer", 32, 20)]
        assert eng_to_lxx("Jer", 46, 2) == [("Jer", 26, 2)]
        # the Edom oracle: MT 49:7 = Rahlfs 30:1 (this edition, not the Göttingen 29:8)
        assert eng_to_lxx("Jer", 49, 7) == [("Jer", 30, 1)]

    def test_proverbs_renumbered_chapters_found_by_text(self) -> None:
        _skip_if_missing()
        from bible_grammar.core.verse_map import heb_to_lxx, numbering_profile
        # CenterBLC numbers LXX Proverbs 25–29 as 32–36; no table says so, the text does
        assert heb_to_lxx("Pro", 25, 1) == [("Pro", 32, 1)]
        prof = numbering_profile("Pro").set_index("chapter")
        assert prof.loc[25, "search"] >= 25

    def test_nehemiah_split_from_2_esdras(self) -> None:
        _skip_if_missing()
        from bible_grammar.core import db
        from bible_grammar.core.verse_map import heb_to_lxx
        lxx = db.load_lxx()
        assert (lxx["book_id"] == "Neh").sum() > 5000
        assert heb_to_lxx("Neh", 10, 1) == [("Neh", 10, 1)]

    def test_nahum_joins(self) -> None:
        _skip_if_missing()
        from bible_grammar.core.verse_map import heb_to_lxx, mt_only_verses
        assert heb_to_lxx("Nam", 1, 2) == [("Nam", 1, 2)]
        assert len(mt_only_verses("Nam")) == 0

    def test_known_minuses_and_pluses(self) -> None:
        _skip_if_missing()
        from bible_grammar.core.verse_map import mt_only_verses, lxx_only_verses
        jer = set(zip(mt_only_verses("Jer")["heb_ch"], mt_only_verses("Jer")["heb_v"]))
        for ref in [(8, 11), (8, 12), (17, 1), (17, 4), (33, 14), (33, 26), (39, 4), (39, 13), (52, 28)]:
            assert ref in jer, f"Jer {ref} should be MT-only"
        sam = set(zip(mt_only_verses("1Sa")["heb_ch"], mt_only_verses("1Sa")["heb_v"]))
        for ref in [(17, 12), (17, 31), (17, 55), (17, 58), (18, 1), (18, 5)]:
            assert ref in sam, f"1Sa {ref} should be MT-only"
        ps = lxx_only_verses("Psa")
        assert (ps["grk_ch"] == 151).sum() == 7          # Psalm 151 is the LXX plus; stray single verses allowed
        dan = lxx_only_verses("Dan")
        assert ((dan["grk_ch"] == 3) & (dan["grk_v"] >= 24) & (dan["grk_v"] <= 90)).sum() >= 60

    def test_overall_mismatch_is_small(self) -> None:
        _skip_if_missing()
        from bible_grammar.core.verse_map import load_verse_map
        df = load_verse_map()
        canon = df[df["lxx_book_id"] != "DanTh"]
        assert len(canon) > 23000
        # before the map: 2,083 MT verses had no LXX verse at the same reference
        assert (canon["source"] == "none").sum() < 300

    def test_daniel_theodotion_mapped_separately(self) -> None:
        _skip_if_missing()
        from bible_grammar.core.verse_map import heb_to_lxx
        # Both Greek Daniels count Nebuchadnezzar's proclamation (MT 3:31-33) as 4:1-3,
        # so MT 4:1 is Greek 4:4 in each; the Old Greek lacks MT 3:31-33 as a separate unit.
        assert heb_to_lxx("Dan", 4, 1, "OG") == [("Dan", 4, 4)]
        assert heb_to_lxx("Dan", 4, 1, "Th") == [("DanTh", 4, 4)]
        assert heb_to_lxx("Dan", 3, 31, "Th") == [("DanTh", 4, 1)]


# ── pluses / minuses ──────────────────────────────────────────────────────────

class TestDivergence:
    def test_verse_divergence_jeremiah(self) -> None:
        _skip_if_missing()
        from bible_grammar.intertextuality.lxx_divergence import verse_divergence
        vd = verse_divergence("Jer")
        assert "Jer 17:1" in set(vd["mt_only"]["english_ref"])
        assert 25 <= len(vd["mt_only"]) <= 120

    def test_word_divergence_shape_and_values(self) -> None:
        _skip_if_missing()
        from bible_grammar.intertextuality.lxx_divergence import word_divergence
        wd = word_divergence("Gen", 1)
        assert len(wd) == 31
        row = wd[(wd["heb_ch"] == 1) & (wd["heb_v"] == 1)].iloc[0]
        assert row["lxx_ref"] == "1:1"
        assert row["overlap_pct"] >= 60
        # a genuine minus has every content word unmatched and no LXX reference
        jer = word_divergence("Jer", 17)
        minus = jer[jer["heb_v"] == 1].iloc[0]
        assert minus["lxx_ref"] == "—" and minus["overlap_pct"] == 0.0

    def test_summary_and_ranking(self) -> None:
        _skip_if_missing()
        from bible_grammar.intertextuality.lxx_divergence import divergence_summary, most_divergent_verses
        summ = divergence_summary("Jer").set_index("unit")
        assert summ.loc[17, "mt_only_verses"] == 4
        assert summ.loc[39, "heb_unmatched_pct"] > summ.loc[1, "heb_unmatched_pct"]
        top = most_divergent_verses("Jer", n=5)
        assert len(top) == 5 and top["overlap_pct"].iloc[0] <= top["overlap_pct"].iloc[-1]

    def test_verse_detail_gen_1_1(self) -> None:
        _skip_if_missing()
        from bible_grammar.intertextuality.lxx_divergence import verse_detail
        from bible_grammar.core.verse_map import norm_greek
        d = verse_detail("Gen", 1, 1)
        heb = d[d["hebrew"] != ""]
        assert heb["in_lxx_verse"].sum() >= 7
        assert norm_greek("ἐποίησεν") in {norm_greek(g) for g in heb["greek"]}

    def test_print_functions_run(self, capsys: pytest.CaptureFixture[str]) -> None:
        _skip_if_missing()
        from bible_grammar.intertextuality.lxx_divergence import print_divergence, print_verse_detail
        print_divergence("Jon")
        print_verse_detail("Psa", 51, 1)
        out = capsys.readouterr().out
        assert "LXX–MT divergence: Jon" in out and "MT Psa 51:3" in out


# ── form map ──────────────────────────────────────────────────────────────────

class TestMorphMap:
    def test_alignment_table(self) -> None:
        _skip_if_missing()
        from bible_grammar.intertextuality.lxx_morph_map import load_morph_alignment
        df = load_morph_alignment()
        assert len(df) > 300_000
        assert (df["match_level"] == "verse").mean() > 0.9

    def test_wayyiqtol_is_aorist_indicative(self) -> None:
        _skip_if_missing()
        from bible_grammar.intertextuality.lxx_morph_map import hebrew_to_greek_forms
        d = hebrew_to_greek_forms("wayyiqtol")
        assert d.iloc[0]["grk_form"] == "aorist active indicative"
        assert d.iloc[0]["pct"] > 55

    def test_yiqtol_is_mostly_future(self) -> None:
        _skip_if_missing()
        from bible_grammar.intertextuality.lxx_morph_map import hebrew_to_greek_forms
        d = hebrew_to_greek_forms("yiqtol").set_index("grk_form")
        fut = d.loc[[i for i in d.index if i.startswith("future")], "pct"].sum()
        assert fut > 40
        assert d.loc["aorist active subjunctive", "pct"] > 5

    def test_infinitive_absolute_cognate_noun(self) -> None:
        _skip_if_missing()
        from bible_grammar.intertextuality.lxx_morph_map import hebrew_to_greek_forms, examples
        d = hebrew_to_greek_forms("infinitive absolute").set_index("grk_form")
        assert d.loc["noun (dative)", "pct"] > 10          # θανάτῳ ἀποθανεῖσθε
        from bible_grammar.core.verse_map import norm_greek
        ex = examples("infinitive absolute", grk_pos="Noun", book="Gen", n=5)
        assert norm_greek("θανάτῳ") in {norm_greek(g) for g in ex["greek"]}

    def test_greek_to_hebrew(self) -> None:
        _skip_if_missing()
        from bible_grammar.intertextuality.lxx_morph_map import greek_to_hebrew_forms
        d = greek_to_hebrew_forms("Aorist", "Active", "Subjunctive")
        assert d.iloc[0]["heb_form_label"] == "yiqtol" and d.iloc[0]["pct"] > 40
        d2 = greek_to_hebrew_forms("Perfect", mood="Participle", with_stem=True)
        assert d2.iloc[0]["heb_form_label"] == "qal participle passive"

    def test_matrix_rows_sum_to_100(self) -> None:
        _skip_if_missing()
        from bible_grammar.intertextuality.lxx_morph_map import morph_matrix
        tab = morph_matrix(book_group="torah", min_col=1)
        assert "wayyiqtol" in tab.index
        assert abs(tab.loc["wayyiqtol"].sum() - 100.0) < 0.5


# ── recensions ────────────────────────────────────────────────────────────────

class TestRecensions:
    def test_daniel_chapter_summary(self) -> None:
        _skip_if_missing()
        from bible_grammar.intertextuality.lxx_recensions import daniel_chapter_summary
        s = daniel_chapter_summary().set_index("chapter")
        assert len(s) == 12
        # Old Greek Daniel 4 is the famously expanded chapter; OG 5 is shorter than Theodotion
        assert s.loc[4, "og_th_ratio"] > 1.2
        assert s.loc[5, "og_th_ratio"] < 0.8
        # Theodotion and OG agree closely in the Hebrew chapters 7–12
        assert s.loc[10, "mean_similarity"] > s.loc[5, "mean_similarity"]

    def test_verse_comparison_and_text(self) -> None:
        _skip_if_missing()
        from bible_grammar.intertextuality.lxx_recensions import daniel_verse_comparison, edition_text
        df = daniel_verse_comparison(9)
        row = df[(df["heb_ch"] == 9) & (df["heb_v"] == 25)].iloc[0]
        assert row["th_tokens"] > row["og_tokens"]
        assert "ἑβδομάδες" in edition_text("Th", 9, 25)
        assert "χριστοῦ" in set(edition_text("Th", 9, 25).split())
