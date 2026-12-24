"""Unit tests for bible_grammar.core.versification (TVTMS parser) and
bible_grammar.core.verse_map.norm_greek — pure parsing, no corpus data."""

import sys
from pathlib import Path

import pandas as pd
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "src"))

from bible_grammar.core import versification as V  # noqa: E402
from bible_grammar.core.verse_map import norm_greek  # noqa: E402


# A miniature TVTMS condensed section covering the row shapes the parser must
# handle: one-line block headers, BIBLES headers, Title verses, ranges,
# subdivided verses, Absent and Absent [=Ref], subverses, a non-OT block that
# must be skipped, and the Mal 4:1-35 source typo.
_FIXTURE = """\
Preamble line
#DataStart(Condensed)
$Section (in Eng refs)\tEnglish KJV\tHebrew\tLatin\tGreek\tOthers
'====
$Psa.3:1-3:8
English KJV\t & Psa.3:8=Last
BIBLES\tEnglish KJV\tHebrew\tLatin\tGreek\tEngTitleMerged
OneToOne\tPsa.3:Title\tPsa.3:1\tPsa.3:1\tPsa.3:1\tAbsent [=Psa.3:1]
OneToOne\tPsa.3:1\tPsa.3:2\tPsa.3:2\tPsa.3:2\tPsa.3:1
OneToOne\tPsa.3:2-8\tPsa.3:3-9\tPsa.3:3-9\tPsa.3:3-9\tPsa.3:2-8

$Psa.51:1-51:19
BIBLES\tEnglish KJV\tHebrew\tLatin\tGreek
SubdividedVerse\tPsa.51:Title\tPsa.51:1-2\tPsa.50:1-2\tPsa.50:1-2
OneToOne\tPsa.51:1\tPsa.51:3\tPsa.50:3\tPsa.50:3

$Jer.25:15-38\tEnglish KJV\tHebrew\tLatin\tGreek*\tGreek2 (eg Brenton)*
TEST: If...\tJer.25:38=Last\tJer.25:38=Last\tJer.25:38=Last\tJer.25:19=Last\tJer.25:39=Last
OneToOne\tJer.25:14\tJer.25:14\tJer.25:14\tAbsent\tAbsent
OneToOne\tJer.25:15-38\tJer.25:15-38\tJer.25:15-38\tJer.32:1-24\tJer.32:15-38

$Psa.11:1-11:7\tEnglish KJV\tHebrew\tLatin\tGreek
OneToOne\tPsa.11:Title\tAbsent [=Psa.11:1]\tPsa.10:1\tAbsent [=Psa.10:1]

$1Ki.2:8--7:23\tEnglish KJV\tHebrew\tLatin\tGreek*
LongVerse/LVDuplicated\t1Ki.2:35\t1Ki.2:35\t1Ki.2:35\t1Ki.2:35.0-14 [=1Ki.4:29-30; 3:1]

$Mal.4:1-4:6\tEnglish KJV\tHebrew\tLatin\tGreek*\tGreek2
OneToOne\tMal.4:1-3\tMal.3:19-21\tMal.4:1-3\tMal.4:1-3\tMal.3:19-21
OneToOne\tMal.4:1-3\tMal.3:19-21\tMal.4:1-3\tMal.4:1-35\tMal.3:19-21

$Mat.17:21\tEnglish KJV\tHebrew\tLatin\tGreek
TextMayBeMissing\tMat.17:21\tMat.17:21\tMat.17:21\tMat.17:21
#DataEnd(Condensed)
Ignored expanded section
"""


@pytest.fixture(scope="module")
def table(tmp_path_factory: pytest.TempPathFactory) -> pd.DataFrame:
    p = tmp_path_factory.mktemp("tvtms") / "tvtms.txt"
    p.write_text(_FIXTURE, encoding="utf-8")
    return V.parse_tvtms(p)


@pytest.fixture(autouse=True)
def _use_fixture_table(table: pd.DataFrame, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(V, "_cache", table)
    V._index.cache_clear()
    V._mapped_books.cache_clear()


class TestParseCells:
    def test_title_is_verse_zero(self) -> None:
        refs, merged = V._parse_cell("Psa.3:Title")
        assert refs == [("Psa", 3, 0, None)] and merged is False

    def test_range(self) -> None:
        refs, _ = V._parse_cell("Jer.32:1-3")
        assert refs == [("Jer", 32, 1, None), ("Jer", 32, 2, None), ("Jer", 32, 3, None)]

    def test_absent_is_none(self) -> None:
        assert V._parse_cell("Absent") == (None, False)
        assert V._parse_cell("NoVerse") == (None, False)
        assert V._parse_cell("") == (None, False)

    def test_absent_merged_points_to_host_verse(self) -> None:
        refs, merged = V._parse_cell("Absent [=Psa.10:1]")
        assert refs == [("Psa", 10, 1, None)] and merged is True

    def test_subverse_range_and_note_dropped(self) -> None:
        refs, _ = V._parse_cell("1Ki.2:35.0-2 [=1Ki.4:29-30]")
        assert refs == [("1Ki", 2, 35, None), ("1Ki", 2, 35, 1), ("1Ki", 2, 35, 2)]

    def test_semicolon_list_inherits_book(self) -> None:
        refs, _ = V._parse_cell("Exo.37:17; 38:20")
        assert refs == [("Exo", 37, 17, None), ("Exo", 38, 20, None)]


class TestPair:
    def test_equal_lengths_zip(self) -> None:
        assert V._pair([1, 2], ["a", "b"]) == [(1, "a"), (2, "b")]

    def test_one_to_many_and_many_to_one(self) -> None:
        assert V._pair([1], ["a", "b"]) == [(1, "a"), (1, "b")]
        assert V._pair([1, 2], ["a"]) == [(1, "a"), (2, "a")]

    def test_none_target(self) -> None:
        assert V._pair([1, 2], None) == [(1, None), (2, None)]

    def test_unequal_ranges_truncate(self) -> None:
        # Mal 4:1-3 against the source typo 4:1-35 must not fan out
        assert V._pair([1, 2, 3], list(range(1, 36))) == [(1, 1), (2, 2), (3, 3)]


class TestParsedTable:
    def test_skips_nt_blocks(self, table: pd.DataFrame) -> None:
        assert "Mat" not in set(table["book"])

    def test_psalm_title_maps_to_greek_verse_one(self) -> None:
        assert V.convert("Psa", 3, 0, "eng", "grk") == [(3, 1)]
        assert V.convert("Psa", 3, 0, "eng", "heb") == [(3, 1)]
        assert V.convert("Psa", 3, 5, "eng", "grk") == [(3, 6)]

    def test_subdivided_title(self) -> None:
        assert V.convert("Psa", 51, 0, "eng", "grk") == [(50, 1), (50, 2)]
        assert V.convert("Psa", 51, 1, "eng", "heb") == [(51, 3)]

    def test_absent_in_greek_gives_empty(self) -> None:
        assert V.convert("Jer", 25, 14, "eng", "grk") == []

    def test_jeremiah_reordering(self) -> None:
        assert V.convert("Jer", 25, 20, "eng", "grk") == [(32, 6)]
        assert V.convert("Jer", 32, 6, "grk", "eng") == [(25, 20)]

    def test_merged_absent_maps_to_host(self) -> None:
        assert V.convert("Psa", 11, 0, "eng", "grk") == [(10, 1)]

    def test_identity_when_unlisted(self) -> None:
        assert V.convert("Gen", 1, 1, "eng", "grk") == [(1, 1)]
        assert V.convert("Jer", 52, 1, "eng", "heb") == [(52, 1)]

    def test_source_typo_does_not_fan_out(self) -> None:
        assert V.convert("Mal", 4, 3, "eng", "grk") == [(4, 3)]

    def test_hebrew_ref_formatting(self) -> None:
        assert V.hebrew_ref("Psa", 51, 1) == "Psa 51:3"
        assert V.hebrew_ref("Psa", 51, 0) == "Psa 51:1-2"
        assert V.hebrew_ref("Gen", 1, 1) == "Gen 1:1"

    def test_unknown_tradition_raises(self) -> None:
        with pytest.raises(ValueError):
            V.convert("Gen", 1, 1, "eng", "latin")


class TestNormGreek:
    def test_strips_accents_breathings_and_case(self) -> None:
        assert norm_greek("Ἐν") == norm_greek("ἐν") == "εν"
        assert norm_greek("θεὸς") == norm_greek("θεός") == "θεοσ"

    def test_final_sigma_normalised(self) -> None:
        assert norm_greek("λόγος") == "λογοσ"

    def test_placeholders_and_non_greek_are_empty(self) -> None:
        assert norm_greek("’’") == ""
        assert norm_greek("") == ""
        assert norm_greek(None) == ""  # type: ignore[arg-type]
        assert norm_greek("---") == ""
