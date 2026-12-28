"""Tests for scripts/site/build_reading_page.py — passage parsing, morphology
decoding, text assembly and the rendered page. Pure unit tests on a tiny
in-memory frame; no data/processed/ needed.
"""

from __future__ import annotations

import sys
from pathlib import Path

import pandas as pd
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts" / "site"))

import build_reading_page as rp  # noqa: E402


def _frame() -> pd.DataFrame:
    """Ruth 1:1a and 1:2a in TAHOT shape (word, translation, morph_code …)."""
    rows = [
        # verse, word_num, word, translation, morph_code, transliteration
        (1, 1, "וַ/יְהִ֗י", "and/ it was", "HC/Vqw3ms", "vay.Hi"),
        (1, 2, "בִּ/ימֵי֙", "in/ [the] days of", "HR/Ncmpc", "bi.mei"),
        (1, 3, "שְׁפֹ֣ט", "[the] judging of", "HVqcc", "she.Fot"),
        (1, 4, "הַ/שֹּׁפְטִ֔ים", "the/ judges", "HTd/Vqrmpa", "ha.sho.fe.Tim"),
        (2, 1, "וְ/שֵׁ֣ם", "and/ [the] name of", "HC/Ncmsc", "ve.Shem"),
        (2, 2, "הָ/אִ֣ישׁ", "the/ man", "HTd/Ncmsa", "ha.'Ish"),
        (2, 3, "אֱֽלִימֶ֡לֶךְ", "[was] Elimelech", "HNpm", "'e.li.Me.lech"),
        (2, 4, "שְׁנֵֽי\\־", "two of", "HAcmdc", "she.nei"),
        (2, 5, "בָנָ֣יו\\׀", "sons his", "HNcmpc/Sp3ms", "va.Nav"),
    ]
    return pd.DataFrame(
        [
            {
                "source": "TAHOT", "book_id": "Rut", "chapter": 1, "verse": v, "word_num": n,
                "word": w, "translation": t, "morph_code": m, "transliteration": tr,
            }
            for v, n, w, t, m, tr in rows
        ]
    )


class TestParsePassage:
    def test_book_chapter_verse_range(self) -> None:
        p = rp.parse_passage("Ruth 1:1-5")
        assert (p.book_id, p.chapter, p.verse_from, p.verse_to) == ("Rut", 1, 1, 5)
        assert p.label == "Ruth 1:1–5"
        assert p.slug == "ruth-1-1-5"

    def test_en_dash_and_full_name_and_numbered_book(self) -> None:
        p = rp.parse_passage("1 Samuel 3:1–10")
        assert p.book_id == "1Sa"
        assert p.label == "1 Samuel 3:1–10"
        assert p.slug == "1samuel-3-1-10"

    def test_whole_chapter_and_single_psalm_label(self) -> None:
        p = rp.parse_passage("Psalm 1")
        assert (p.book_id, p.chapter, p.verse_from, p.verse_to) == ("Psa", 1, None, None)
        assert p.label == "Psalm 1"
        assert p.slug == "psalm-1"

    def test_single_verse(self) -> None:
        assert rp.parse_passage("Gen 22:1").label == "Genesis 22:1"

    def test_abbreviation_with_period(self) -> None:
        assert rp.parse_passage("Deut. 6:4").book_id == "Deu"

    def test_unknown_book_raises(self) -> None:
        with pytest.raises(ValueError, match="unknown Old Testament book"):
            rp.parse_passage("Matthew 5:1")

    def test_backwards_range_raises(self) -> None:
        with pytest.raises(ValueError, match="backwards"):
            rp.parse_passage("Ruth 1:5-1")

    def test_garbage_raises(self) -> None:
        with pytest.raises(ValueError, match="cannot parse"):
            rp.parse_passage("Ruth")


class TestTextHelpers:
    def test_clean_word_removes_separators_and_escapes(self) -> None:
        assert rp.clean_word("וַ/יְהִ֗י") == "וַיְהִ֗י"
        assert rp.clean_word("שְׁנֵֽי\\־") == "שְׁנֵֽי־"

    def test_strip_cantillation_keeps_vowels_and_dagesh(self) -> None:
        word = "הַשֹּׁפְטִ֔ים"  # zaqef qatan on the tet
        plain = rp.strip_cantillation(word)
        assert "֔" not in plain          # zaqef gone
        assert "ַ" in plain              # patach kept
        assert "ּ" in plain              # dagesh kept
        assert "ׁ" in plain              # shin dot kept

    def test_strip_cantillation_removes_meteg(self) -> None:
        assert "ֽ" not in rp.strip_cantillation("אֱֽלִימֶ֡לֶךְ")

    def test_clean_gloss(self) -> None:
        assert rp.clean_gloss("and/ it was") == "and it was"
        assert rp.clean_gloss(None) == ""
        assert rp.clean_gloss(float("nan")) == ""


class TestDescribeMorph:
    @pytest.mark.parametrize(
        "code, expected",
        [
            ("HC/Vqw3ms", "conjunction + Qal wayyiqtol 3ms"),
            ("HVqp3ms", "Qal qatal (perfect) 3ms"),
            ("HVhv2ms/Sp3ms", "Hiphil imperative 2ms + pronominal suffix 3ms"),
            ("HTd/Vqrmpa", "definite article + Qal participle active mp abs"),
            ("HR/Ncmpc", "preposition + noun mp cstr"),
            ("HRd/Ncfsa", "preposition + article + noun fs abs"),
            ("HRd/Sp3ms", "preposition + pronominal suffix 3ms"),
            ("HTj/Sp1bs", "interjection + pronominal suffix 1cs"),
            ("HNpm", "proper noun"),
            ("HAamsc/Sp2ms", "adjective ms cstr + pronominal suffix 2ms"),
            ("HPp3ms", "personal pronoun 3ms"),
            ("HTo", "object marker"),
            ("HTr", "relative particle"),
            ("HD", "adverb"),
        ],
    )
    def test_known_codes(self, code: str, expected: str) -> None:
        assert rp.describe_morph(code) == expected

    def test_tahot_weyiqtol_code_u(self) -> None:
        assert rp.describe_morph("HC/Vqu3mp") == "conjunction + Qal weyiqtol 3mp"
        assert rp.describe_morph("HC/VNu1cp") == "conjunction + Niphal weyiqtol 1cp"

    @pytest.mark.parametrize(
        "code, word, expected",
        [
            ("HAcmsc", "בֵּ֥ין", "preposition (between)"),
            ("HC/Acmsc", "וּ/בֵ֥ין", "conjunction + preposition (between)"),
            ("HAcmsc/Sp2ms", "בֵּינְ/ךָ֙", "preposition (between) + pronominal suffix 2ms"),
            ("HAcmsa", "מְאֹֽד", "adverb (very)"),
            ("HR/Acbsa", "מִ/מַּ֙עַל֙", "preposition + adverb (above)"),
            ("HAcmpc", "אַחֲרֵ֣י", "preposition (after, behind)"),
            ("HAcmsa", "ע֖וֹד", "adverb (still, again)"),
            ("HR/Acbsa", "בְּ/טֶ֣רֶם", "preposition + adverb (before, not yet)"),
            # real numerals keep the numeral label
            ("HAcbsa", "שֶׁ֣בַע", "cardinal number cs abs"),
            ("HAcbdc/Sp3mp", "שְׁנֵי/הֶ֖ם", "cardinal number cdu cstr + pronominal suffix 3mp"),
        ],
    )
    def test_ac_code_closed_class_words_are_not_numerals(self, code: str, word: str, expected: str) -> None:
        assert rp.describe_morph(code, word) == expected

    def test_word_segments_that_do_not_align_are_ignored(self) -> None:
        # one code segment, two word segments: fall back to the plain decode
        assert rp.describe_morph("HAcmsc", "בֵּ/ין") == "cardinal number ms cstr"
        assert rp.describe_morph("HAcmsc") == "cardinal number ms cstr"

    def test_aramaic_and_blank_codes_pass_through(self) -> None:
        assert rp.describe_morph("AVqp3ms") == "AVqp3ms"
        assert rp.describe_morph("") == ""
        assert rp.describe_morph(None) == ""


class TestPassageVerses:
    def test_verses_in_order_with_words_and_maqaf_join(self) -> None:
        verses = rp.passage_verses(_frame(), rp.parse_passage("Ruth 1:1-2"))
        assert [v.number for v in verses] == [1, 2]
        assert verses[0].text == "וַיְהִ֗י בִּימֵי֙ שְׁפֹ֣ט הַשֹּׁפְטִ֔ים"
        # maqaf joins "שְׁנֵי־" to the following word without a space
        assert "שְׁנֵֽי־בָנָ֣יו" in verses[1].text
        assert verses[1].words[3].joins_next is True

    def test_verse_filter(self) -> None:
        verses = rp.passage_verses(_frame(), rp.parse_passage("Ruth 1:2"))
        assert [v.number for v in verses] == [2]

    def test_missing_passage_raises(self) -> None:
        with pytest.raises(ValueError, match="no text found"):
            rp.passage_verses(_frame(), rp.parse_passage("Ruth 2:1"))

    def test_word_carries_parse_and_gloss(self) -> None:
        verse = rp.passage_verses(_frame(), rp.parse_passage("Ruth 1:1"))[0]
        assert verse.words[0].parse == "conjunction + Qal wayyiqtol 3ms"
        assert verse.words[0].gloss == "and it was"


class TestRenderPage:
    def _page(self) -> str:
        verses = rp.passage_verses(_frame(), rp.parse_passage("Ruth 1:1-2"))
        return rp.render_page(
            rp.parse_passage("Ruth 1:1-2"), verses, course_id="bhs-2027.1", session_number=3,
        )

    def test_page_structure(self) -> None:
        page = self._page()
        assert page.startswith("<!DOCTYPE html>")
        assert "<title>Reading: Ruth 1:1–2 — Session 3</title>" in page
        assert page.count('<section class="verse">') == 2
        assert "Ruth 1:1</div>" in page and "Ruth 1:2</div>" in page
        assert page.count('<textarea class="tr"') == 2
        assert 'id="toggle-cant"' in page and 'id="toggle-parse"' in page

    def test_hebrew_words_with_plain_variant_and_parse_tooltip(self) -> None:
        page = self._page()
        assert 'data-plain="וַיְהִי"' in page
        assert 'title="conjunction + Qal wayyiqtol 3ms"' in page
        assert "<td>and it was</td>" in page

    def test_no_transliteration_is_emitted(self) -> None:
        page = self._page()
        for translit in ("vay.Hi", "bi.mei", "ha.'Ish", "va.Nav"):
            assert translit not in page

    def test_custom_title_and_instructions(self) -> None:
        verses = rp.passage_verses(_frame(), rp.parse_passage("Ruth 1:1"))
        page = rp.render_page(
            rp.parse_passage("Ruth 1:1"), verses, course_id="bhs-2027.1", session_number=1,
            title="Opening of Ruth", instructions="Read it twice.",
        )
        assert "<h1>Opening of Ruth</h1>" in page
        assert "Read it twice." in page
        assert rp._DEFAULT_INSTRUCTIONS not in page

    def test_policy_requirements(self) -> None:
        """docs/policies/session-content-pages.md: tokens, dark mode, explicit body background, Hebrew font."""
        page = self._page()
        assert ":root {" in page and "prefers-color-scheme: dark" in page
        assert ':root[data-theme="dark"]' in page
        assert "body { margin:0; background:var(--bg)" in page
        assert "Noto Serif Hebrew" in page
        assert "max-width: 960px" in page and "max(16px, 5vw)" in page
