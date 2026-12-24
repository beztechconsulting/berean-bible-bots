"""Behavioral tests for bible_grammar.stems.hithpael (/hithpael), requiring
real corpus data — data/processed/. Distinct from tests/unit/test_stem_analysis.py,
which tests the shared StemConfig/StemAnalysis base classes with synthetic
data — this file tests hithpael.py's own functions against the real OT.
"""

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "src"))

from bible_grammar.stems import hithpael as _mod
from bible_grammar.stems.hithpael import (
    hithpael_data, hithpael_conjugation_profile, hithpael_top_roots,
    hithpael_root_conjugation, hithpael_book_distribution, hithpael_stem_comparison,
    hithpael_dominant_roots, hithpael_semantic_categories, hithpael_report,
    print_hithpael_overview, print_hithpael_conjugation, print_hithpael_top_roots,
    print_hithpael_root_conjugation, print_hithpael_book_distribution,
    print_hithpael_dominant_roots, print_hithpael_semantic_categories,
    hithpael_conjugation_chart, hithpael_book_chart, hithpael_stem_chart,
    hithpael_root_heatmap, hithpael_semantic_chart, hithpael_top_roots_chart,
)

_MACULA_OT_PARQUET = (
    Path(__file__).resolve().parents[2] / "data" / "processed" / "macula_syntax_ot.parquet"
)

pytestmark = pytest.mark.integration


def _skip_if_missing() -> None:
    if not _MACULA_OT_PARQUET.exists():
        pytest.skip(f"Data file not found: {_MACULA_OT_PARQUET}")


class TestHithpaelOverview:
    def test_total_token_count(self) -> None:
        _skip_if_missing()
        assert len(hithpael_data()) >= 850   # observed: 914

    def test_conjugation_profile_wayyiqtol_leads(self) -> None:
        # Observed: wayyiqtol 24.1% is the top conjugation form.
        _skip_if_missing()
        df = hithpael_conjugation_profile()
        top = df.iloc[df['pct'].idxmax()]
        assert top['form'] == 'wayyiqtol'
        assert top['pct'] >= 18.0


class TestHithpaelRoots:
    def test_palal_is_top_root(self) -> None:
        # פלל (pray, reflexive/intensive "pray for oneself") is Hithpael's
        # single most frequent root. Observed: count 80, ~36.2%.
        _skip_if_missing()
        df = hithpael_top_roots(3)
        top = df.iloc[0]
        assert top['root'] == 'פלל'
        assert top['count'] >= 70


class TestHithpaelBooks:
    def test_2chronicles_leads_book_distribution(self) -> None:
        _skip_if_missing()
        df = hithpael_book_distribution()
        top = df.iloc[0]
        assert top['book'] == '2Ch'
        assert top['count'] >= 60


class TestHithpaelRootConjugation:
    def test_palal_appears_in_the_crosstab(self) -> None:
        _skip_if_missing()
        df = hithpael_root_conjugation()
        assert 'פלל' in df.index
        assert df.loc['פלל'].sum() >= 70


class TestHithpaelStemComparison:
    def test_qal_dominates_every_book_over_hithpael(self) -> None:
        # Observed: Genesis qal 76.5% vs. hithpael 1.0% — Hithpael is a
        # small minority stem in every book.
        _skip_if_missing()
        df = hithpael_stem_comparison()
        assert (df['qal'] > df['hithpael']).all()


class TestHithpaelDominantRoots:
    def test_yatsav_is_exclusively_hithpael(self) -> None:
        # Observed: יצב (stand/take a stand) is 100% Hithpael of its total
        # occurrences (count 48).
        _skip_if_missing()
        df = hithpael_dominant_roots()
        row = df[df['root'] == 'יצב'].iloc[0]
        assert row['hif_pct'] >= 95.0


class TestHithpaelSemanticCategories:
    def test_iterative_is_the_largest_named_category(self) -> None:
        # Observed: 'iterative' 33 tokens (3.6%), the largest named
        # semantic category (after the 'other' catch-all).
        _skip_if_missing()
        df = hithpael_semantic_categories()
        named = df[df['category'] != 'other']
        top = named.sort_values('count', ascending=False).iloc[0]
        assert top['category'] == 'iterative'
        assert top['count'] >= 25


class TestHithpaelReport:
    def test_writes_a_real_markdown_report(self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
        # hithpael_report() generates its embedded charts internally via
        # the shared StemAnalysis instance's real _chart_dir — redirect it
        # too, or this silently writes real PNGs into the tracked output/
        # tree.
        _skip_if_missing()
        monkeypatch.setattr(_mod._ANALYSIS, '_chart_dir', tmp_path)
        out = hithpael_report(output_dir=str(tmp_path))
        assert Path(out).exists()
        text = Path(out).read_text(encoding='utf-8')
        assert 'Hithpael' in text
        assert len(text) > 500


class TestPrintFunctions:
    def test_print_functions_produce_real_output(self, capsys: pytest.CaptureFixture[str]) -> None:
        _skip_if_missing()
        fns = (
            print_hithpael_overview,
            print_hithpael_conjugation,
            lambda: print_hithpael_top_roots(10),
            print_hithpael_root_conjugation,
            print_hithpael_book_distribution,
            print_hithpael_dominant_roots,
            print_hithpael_semantic_categories,
        )
        for fn in fns:
            capsys.readouterr()
            fn()
            out = capsys.readouterr().out
            assert len(out.strip()) > 30, f"{fn} produced no real output"


class TestChartFunctions:
    def test_chart_functions_produce_real_pngs(self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
        _skip_if_missing()
        monkeypatch.setattr(_mod._ANALYSIS, '_chart_dir', tmp_path)
        fns = (
            hithpael_conjugation_chart,
            hithpael_book_chart,
            hithpael_stem_chart,
            hithpael_root_heatmap,
            hithpael_semantic_chart,
            hithpael_top_roots_chart,
        )
        for fn in fns:
            out = fn()
            assert out is not None, f"{fn.__name__} returned None"
            assert Path(out).exists(), f"{fn.__name__} did not write a file"
            assert Path(out).stat().st_size > 0
