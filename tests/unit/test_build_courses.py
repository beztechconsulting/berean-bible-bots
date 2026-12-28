"""Tests for scripts/site/build_courses.py's pure formatting/slug helpers, plus a
real behavioral test of load_all_instances() against the actual
data/courses/ tree. Per docs/policies/test-coverage.md's priority plan
(issue #676, Phase 2).
"""

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts" / "site"))

import build_courses as bc  # noqa: E402

_COURSES_DATA_DIR = Path(__file__).resolve().parents[2] / "data" / "courses"


class TestHeadingAnchor:
    def test_produces_mkdocs_compatible_slug(self) -> None:
        assert bc.heading_anchor("Hophal Strong Verbs (Ch28)") == "hophal-strong-verbs-ch28"

    def test_collapses_repeated_separators(self) -> None:
        assert bc.heading_anchor("Foo   Bar -- Baz") == "foo-bar-baz"


class TestContentSlug:
    def test_uses_file_stem_when_file_given(self) -> None:
        assert bc.content_slug({"file": "readings/ch1.md"}) == "ch1"

    def test_falls_back_to_heading_anchor(self) -> None:
        assert bc.content_slug({"heading": "Session Overview"}) == "session-overview"


class TestFormatDate:
    def test_formats_iso_date_string(self) -> None:
        assert bc.format_date("2026-01-15") == "Jan 15, 2026"

    def test_blank_value_is_empty_string(self) -> None:
        assert bc.format_date("") == ""
        assert bc.format_date(None) == ""

    def test_unparseable_value_passed_through(self) -> None:
        assert bc.format_date("not-a-date") == "not-a-date"


class TestChapterUrlAndLabel:
    # Real textbook key from data/courses/bbh/*/instance.yml — not the
    # short code 'bbh' (that's the derived instance_group() output, not
    # the _TEXTBOOK_META lookup key).
    _TB = "Basics of Biblical Hebrew"

    def test_chapter_url(self) -> None:
        assert bc.chapter_url(self._TB, 28) == "/lessons/hebrew/ch28/"

    def test_chapter_label_includes_topic_title(self) -> None:
        assert bc.chapter_label(self._TB, 28) == "BBH Ch28 — Hophal Strong"

    def test_chapter_link_md_empty_for_falsy_chapter(self) -> None:
        assert bc.chapter_link_md(self._TB, 0) == ""

    def test_instance_group_derives_short_code(self) -> None:
        assert bc.instance_group({"textbook": self._TB}) == "bbh"

    def test_unknown_textbook_group_is_other(self) -> None:
        assert bc.instance_group({"textbook": "Some Unknown Book"}) == "other"


class TestSessionHelpers:
    def test_session_slug_prefers_dir_over_number(self) -> None:
        assert bc.session_slug({"_dir": "session-05", "number": 5}) == "session-05"

    def test_session_slug_falls_back_to_number(self) -> None:
        assert bc.session_slug({"number": 7}) == "session-07"

    def test_session_filename(self) -> None:
        assert bc.session_filename({"_dir": "session-05"}) == "session-05.md"

    def test_session_title(self) -> None:
        assert bc.session_title({"number": 5, "focus": "Hophal Verbs"}) == "Session 5 — Hophal Verbs"


@pytest.mark.integration
class TestLoadAllInstancesBehavioral:
    def test_finds_both_real_bbh_instances(self) -> None:
        # Observed: 2 real course instances under data/courses/bbh/ —
        # bbh-2024.1 (37 sessions) and bbh-2026.1 (46 sessions).
        if not _COURSES_DATA_DIR.exists():
            pytest.skip(f"Data directory not found: {_COURSES_DATA_DIR}")
        courses = bc.load_all_instances()
        by_id = {c["id"]: c for c in courses}
        assert "bbh-2024.1" in by_id
        assert "bbh-2026.1" in by_id
        assert len(by_id["bbh-2024.1"]["sessions"]) >= 35
        assert len(by_id["bbh-2026.1"]["sessions"]) >= 44


class TestInstanceGroupResolution:
    def test_explicit_group_key_wins(self, tmp_path: Path) -> None:
        course = {"group": "bhs", "textbook": "Basics of Biblical Hebrew", "_instance_dir": tmp_path / "x" / "y"}
        assert bc.instance_group(course) == "bhs"

    def test_group_directory_name_when_no_textbook(self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
        monkeypatch.setattr(bc, "_COURSES_DATA_DIR", tmp_path)
        inst = tmp_path / "bhs" / "bhs-2027.1"
        inst.mkdir(parents=True)
        assert bc.instance_group({"_instance_dir": inst}) == "bhs"

    def test_ungrouped_instance_falls_back_to_textbook(self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
        monkeypatch.setattr(bc, "_COURSES_DATA_DIR", tmp_path)
        inst = tmp_path / "bbh-2024.1"
        inst.mkdir()
        assert bc.instance_group({"_instance_dir": inst, "textbook": "Basics of Biblical Hebrew"}) == "bbh"


class TestSyntaxCourseRendering:
    _COURSE = {"id": "bhs-2027.1", "name": "Biblical Hebrew Syntax", "group": "bhs",
               "instructors": ["David Novick"], "schedule": "Mondays at 7:00 pm", "sessions": []}

    def test_instance_page_omits_textbook_and_shows_schedule(self) -> None:
        page = bc.render_instance_page(self._COURSE)
        assert "**Textbook:**" not in page
        assert "**Meets:** Mondays at 7:00 pm" in page
        assert "**Instructor(s):** David Novick" in page

    def test_instance_page_keeps_textbook_when_present(self) -> None:
        course = dict(self._COURSE, textbook="Basics of Biblical Hebrew", edition="3rd")
        assert "**Textbook:** Basics of Biblical Hebrew, 3rd ed." in bc.render_instance_page(course)

    def test_courses_index_prefers_group_course_yml_name(self) -> None:
        courses = [dict(self._COURSE)]
        page = bc.render_courses_index(courses, {"bhs": {"name": "Biblical Hebrew - Year 2 (Syntax)"}})
        assert "- [Biblical Hebrew - Year 2 (Syntax)](bhs/index.md)" in page
        # without group data the built-in label is used
        assert "- [Biblical Hebrew - Year 2 (Syntax)](bhs/index.md)" in bc.render_courses_index(courses)

    def test_session_page_renders_topics_and_tools(self, tmp_path: Path) -> None:
        session = {
            "number": 3, "focus": "Clauses", "date": "2027-01-25",
            "agenda": [{"title": "Q&A", "duration": "5 min"}],
            "topics": [
                {"name": "Verbless clauses", "description": "Predication by juxtaposition.",
                 "url": "/reference/features/#clause-type-profile"},
                {"name": "Clause boundaries"},
            ],
            "tools": [
                {"name": "/verbal-syntax clauses Ruth", "url": "/reference/features/#x",
                 "description": "Clause type profile."},
            ],
        }
        page, subpages = bc.render_session_page(self._COURSE, session, tmp_path)
        assert "## Syntax Topics" in page
        assert "- [Verbless clauses](/reference/features/#clause-type-profile) — Predication by juxtaposition." in page
        assert "- **Clause boundaries**" in page
        assert "## Analysis Tools" in page
        assert "| [/verbal-syntax clauses Ruth](/reference/features/#x) | Clause type profile. |" in page
        # order: agenda first, then topics, then tools
        assert page.index("## Agenda") < page.index("## Syntax Topics") < page.index("## Analysis Tools")
        assert subpages == {}

    def test_session_page_without_topics_or_tools_has_no_headings(self, tmp_path: Path) -> None:
        session = {"number": 1, "focus": "Review", "date": "2027-01-11", "agenda": [{"title": "Q&A"}]}
        page, _ = bc.render_session_page(self._COURSE, session, tmp_path)
        assert "## Syntax Topics" not in page and "## Analysis Tools" not in page


class TestTextbookLine:
    """material:/vocabulary: rendering for a textbook with no lesson pages (GDBH)."""

    def test_gdbh_chapter_renders_as_plain_text_with_material(self) -> None:
        line = bc.textbook_line_md("Going Deeper with Biblical Hebrew", 3, "§3.1–6")
        assert line == "**Textbook:** GDBH Ch3 — The Verbal System, §3.1–6  "
        assert "](" not in line  # no lesson pages → no link

    def test_bbh_chapter_still_links_to_lesson(self) -> None:
        line = bc.textbook_line_md("Basics of Biblical Hebrew", 15, "pp. 1–3")
        assert line.startswith("**Textbook:** [BBH Ch15 — Qal Imperfect Strong Verbs](/lessons/hebrew/ch15/), pp. 1–3")

    def test_material_without_chapter_uses_short_name(self) -> None:
        line = bc.textbook_line_md("Going Deeper with Biblical Hebrew", None, "Guided Lesson א, §1")
        assert line == "**Textbook:** GDBH, Guided Lesson א, §1  "

    def test_nothing_without_material_or_textbook(self) -> None:
        assert bc.textbook_line_md("Going Deeper with Biblical Hebrew", 3, "") == ""
        assert bc.textbook_line_md("", 3, "§3.1–6") == ""

    def test_chapter_link_md_plain_for_textbook_without_lessons(self) -> None:
        assert bc.chapter_link_md("Going Deeper with Biblical Hebrew", 11) == "GDBH Ch11 — Prepositions"
        assert bc.chapter_link_md("Basics of Biblical Hebrew", 1).startswith("[BBH Ch1")

    def test_session_page_shows_textbook_and_vocabulary_lines(self, tmp_path: Path) -> None:
        course = {"id": "bhs-2027.1", "name": "Biblical Hebrew Syntax", "group": "bhs",
                  "textbook": "Going Deeper with Biblical Hebrew", "sessions": []}
        session = {"number": 9, "focus": "The Verbal System", "date": "2027-03-08",
                   "chapter": 3, "material": "§3.1–6", "vocabulary": "Word Lists 20–22",
                   "agenda": [{"title": "Q&A"}]}
        page, _ = bc.render_session_page(course, session, tmp_path)
        assert "**Textbook:** GDBH Ch3 — The Verbal System, §3.1–6  " in page
        assert "**Vocabulary:** Word Lists 20–22  " in page
        assert page.index("**Textbook:**") < page.index("**Vocabulary:**") < page.index("## Agenda")

    def test_session_page_without_material_has_no_textbook_line(self, tmp_path: Path) -> None:
        course = {"id": "bhs-2027.1", "name": "Biblical Hebrew Syntax",
                  "textbook": "Going Deeper with Biblical Hebrew", "sessions": []}
        session = {"number": 1, "focus": "Review", "date": "2027-01-11", "agenda": [{"title": "Q&A"}]}
        page, _ = bc.render_session_page(course, session, tmp_path)
        assert "**Textbook:**" not in page and "**Vocabulary:**" not in page
