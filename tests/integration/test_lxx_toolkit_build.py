"""Build, print, chart and report-script tests for the LXX–MT divergence toolkit.

Complements test_lxx_divergence.py (which tests the *results*) by exercising
the cache builders, the formatted printers, the chart writers and the report
build script, so that every public path runs against real data at least once.
"""

import sys
from pathlib import Path

import pandas as pd
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "src"))

_REPO = Path(__file__).resolve().parents[2]
_PROCESSED = _REPO / "data" / "processed"

pytestmark = pytest.mark.integration


def _skip_if_missing() -> None:
    for name in ("words.parquet", "lxx.parquet", "macula_syntax_ot.parquet"):
        if not (_PROCESSED / name).exists():
            pytest.skip(f"Data file not found: {_PROCESSED / name}")


# ── versification ─────────────────────────────────────────────────────────────

class TestVersificationOnRealTable:
    def test_parse_and_reload(self) -> None:
        _skip_if_missing()
        from bible_grammar.core import versification as V
        df = V.load_versification(force_rebuild=True)
        assert len(df) > 5000
        assert set(df["book"]) >= {"Psa", "Jer", "Neh", "Exo", "1Ki", "Dan"}
        assert V.hebrew_ref("Jol", 3, 1) == "Jol 4:1"
        assert V.hebrew_ref("Psa", 51, 0) == "Psa 51:1-2"
        assert V.hebrew_ref("Jer", 25, 14, src="eng") == "Jer 25:14"

    def test_table_level_minus_and_plus_lists(self) -> None:
        _skip_if_missing()
        from bible_grammar.core import versification as V
        # the pure-table view (before text validation) still finds the famous ones
        assert (17, 1) in V.mt_only_verses("Jer")
        assert all(c == 151 for c, _ in V.lxx_only_verses("Psa") if c == 151)
        assert len(V.lxx_only_verses("Psa")) >= 7


# ── verse map build and helpers ───────────────────────────────────────────────

class TestVerseMapBuild:
    def test_build_from_scratch_matches_cache(self) -> None:
        _skip_if_missing()
        from bible_grammar.core import verse_map as M
        fresh = M.build_verse_map()
        cached = M.load_verse_map()
        assert len(fresh) == len(cached)
        assert fresh["source"].value_counts().to_dict() == cached["source"].value_counts().to_dict()

    def test_helpers(self) -> None:
        _skip_if_missing()
        from bible_grammar.core import db
        from bible_grammar.core import verse_map as M
        lxx = db.load_lxx()
        rows = M.lxx_rows_for_eng(lxx, "Psa", 51, 1)
        assert list(rows["chapter"].unique()) == [50] and list(rows["verse"].unique()) == [3]
        assert M.lxx_rows_for_eng(lxx, "Jer", 17, 1).empty
        frame = M.eng_lxx_verse_frame()
        assert len(frame) > 22000
        assert set(frame.columns) == {"book_id", "chapter", "verse", "lxx_book_id", "lxx_chapter", "lxx_verse"}
        prof = M.numbering_profile("Jer")
        assert {"tvtms", "identity", "search", "none"} <= set(prof.columns)
        assert ("Dan", 4, 1) in M.lxx_to_heb("DanTh", 4, 4)
        assert M.lxx_to_eng("Psa", 9, 22) == [("Psa", 10, 1)]
        assert M.norm_greek("Θεός") == "θεοσ"


# ── divergence printers and chart ─────────────────────────────────────────────

class TestDivergenceOutputs:
    def test_print_chapter_report_and_heb_numbering(self, capsys: pytest.CaptureFixture[str]) -> None:
        _skip_if_missing()
        from bible_grammar.intertextuality.lxx_divergence import print_divergence, print_verse_detail, word_divergence
        print_divergence("Jer", 17, top=3)
        out = capsys.readouterr().out
        assert "Jer 17:1" in out and "Per chapter" in out
        print_verse_detail("Psa", 51, 3, src="heb")
        out = capsys.readouterr().out
        assert "MT numbering" in out and "MT Psa 51:3" in out
        print_verse_detail("Jer", 99, 1)
        assert "No data" in capsys.readouterr().out
        wd = word_divergence("Psa", 51, src="heb")
        assert len(wd) == 21

    def test_chart_and_theodotion(self, tmp_path: Path) -> None:
        _skip_if_missing()
        from bible_grammar.intertextuality.lxx_divergence import divergence_chart, verse_divergence, word_divergence
        out = divergence_chart("Jon", output_path=tmp_path / "jon.png")
        assert out is not None and out.exists() and out.stat().st_size > 1000
        th = verse_divergence("Dan", daniel="Th")
        assert len(th["lxx_only"]) >= 60
        wd = word_divergence("Dan", 1, daniel="Th")
        assert wd["lxx_ref"].str.startswith("1:").all()


# ── form map build, printers, chart ───────────────────────────────────────────

class TestMorphMapBuild:
    def test_build_from_scratch_matches_cache(self) -> None:
        _skip_if_missing()
        from bible_grammar.intertextuality.lxx_morph_map import build_morph_alignment, load_morph_alignment
        fresh = build_morph_alignment()
        cached = load_morph_alignment()
        assert len(fresh) == len(cached)
        assert (fresh["match_level"] == "verse").sum() == (cached["match_level"] == "verse").sum()

    def test_printers_examples_and_heatmap(self, capsys: pytest.CaptureFixture[str], tmp_path: Path) -> None:
        _skip_if_missing()
        from bible_grammar.intertextuality import lxx_morph_map as MM
        MM.print_hebrew_to_greek("yiqtol", stem="hiphil", book="Gen")
        MM.print_hebrew_to_greek("qatal", strong_h="H3045")
        MM.print_greek_to_hebrew("Aorist", "Active", "Imperative", book_group="torah", with_stem=True)
        MM.print_greek_to_hebrew(strongs="G4160")
        MM.print_morph_matrix(book="Gen", stem=True, min_row=5, min_col=20)
        out = capsys.readouterr().out
        assert "Hebrew hiphil yiqtol" in out and "H3045" in out and "G4160" in out and "row %" in out
        ex = MM.examples("wayyiqtol", grk_tense="Aorist", grk_mood="Indicative", grk_voice="Active", book="Rut", n=4)
        assert len(ex) == 4 and set(ex["book"]) == {"Rut"}
        d = MM.hebrew_to_greek_forms(verbs_only=False, book="Oba", min_count=2)
        assert d["count"].min() >= 2
        png = MM.morph_heatmap(book="Gen", output_path=tmp_path / "gen.png")
        assert png is not None and png.exists()


# ── recensions printers and chart ─────────────────────────────────────────────

class TestRecensionOutputs:
    def test_print_and_chart(self, capsys: pytest.CaptureFixture[str], tmp_path: Path) -> None:
        _skip_if_missing()
        from bible_grammar.intertextuality import lxx_recensions as R
        R.print_daniel_comparison(chapter=4, n=3)
        R.print_verse_editions(4, 1, src="heb")
        out = capsys.readouterr().out
        assert "Old Greek (OG) vs. Theodotion" in out and "MT 4:1" in out
        diff = R.most_different_verses(n=5)
        assert len(diff) == 5 and diff["similarity"].is_monotonic_increasing
        png = R.daniel_similarity_chart(output_path=tmp_path / "dan.png")
        assert png is not None and png.exists()
        assert R.edition_text("OG", 1, 1).startswith("ἐπὶ") or len(R.edition_text("OG", 1, 1)) > 10


# ── alignment rebuild through the verse map ───────────────────────────────────

class TestAlignmentThroughVerseMap:
    def test_build_alignment_pairs_psalm_title_verses(self) -> None:
        _skip_if_missing()
        from bible_grammar.core.alignment import build_alignment
        df = build_alignment()
        assert len(df) > 7_000_000
        # English Psa 51:1 is paired with LXX 50:3 (ἐλέησόν με ὁ θεός), not with Greek 51:1
        row = df[(df["book_id"] == "Psa") & (df["chapter"] == 51) & (df["verse"] == 1)]
        assert "ἐλέησόν" in set(row["lxx_word"])
        assert "book_id" in df.columns and "lxx_chapter" not in df.columns


# ── report build script ───────────────────────────────────────────────────────

class TestReportScript:
    def test_main_writes_report_and_data_files(self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
        _skip_if_missing()
        sys.path.insert(0, str(_REPO / "scripts" / "both" / "intertextuality"))
        import build_lxx_mt_divergence_report as script
        monkeypatch.setattr(script, "OUT", tmp_path)
        script.main()
        md = (tmp_path / "lxx-mt-divergence.md").read_text(encoding="utf-8")
        assert md.startswith("# LXX–MT Divergence")
        assert "## Key Observations" in md and "## Contents" in md
        for name in ("lxx-mt-divergence-by-book.csv", "lxx-mt-only-verses.csv", "lxx-only-verses.csv",
                     "lxx-morph-matrix.csv", "daniel-og-vs-th.csv", "README.md",
                     "lxx-mt-divergence-by-book.png", "ot-lxx-morph-map.png", "daniel-og-vs-theodotion.png"):
            assert (tmp_path / name).exists(), name
        by_book = pd.read_csv(tmp_path / "lxx-mt-divergence-by-book.csv")
        assert len(by_book) == 39
        assert int(by_book.set_index("book").loc["Jer", "mt_only_verses"]) >= 25
        assert script._collapse([(8, 11), (8, 12), (10, 6), (10, 7), (10, 8), (12, 1)]) == "8:11-12, 10:6-8, 12:1"
