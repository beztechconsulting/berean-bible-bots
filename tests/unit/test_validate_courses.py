"""Tests for scripts/site/validate_courses.py — course instance.yml structure
checks. Known-good/known-bad, per docs/policies/test-coverage.md's priority
plan (issue #662).
"""

import pytest
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts" / "site"))

import validate_courses  # noqa: E402


class TestCheckInstanceYml:
    def test_all_required_fields_present_has_no_errors(self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
        monkeypatch.setattr(validate_courses, "_REPO", tmp_path)
        instance_dir = tmp_path / "bbh-2026.1"
        instance_dir.mkdir()
        instance_yml = instance_dir / "instance.yml"
        instance_yml.write_text(
            "id: bbh-2026.1\nname: BBH Fall 2026\ntextbook: bbh\n"
        )

        errors: list[str] = []
        warnings: list[str] = []
        validate_courses._check_instance_yml(instance_yml, errors, warnings)
        assert errors == []

    def test_missing_required_field_is_an_error(self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
        monkeypatch.setattr(validate_courses, "_REPO", tmp_path)
        instance_dir = tmp_path / "bbh-2026.1"
        instance_dir.mkdir()
        instance_yml = instance_dir / "instance.yml"
        # 'textbook' omitted.
        instance_yml.write_text("id: bbh-2026.1\nname: BBH Fall 2026\n")

        errors: list[str] = []
        warnings: list[str] = []
        validate_courses._check_instance_yml(instance_yml, errors, warnings)
        assert len(errors) == 1
        assert "textbook" in errors[0]

    def test_malformed_yaml_is_an_error(self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
        monkeypatch.setattr(validate_courses, "_REPO", tmp_path)
        instance_dir = tmp_path / "bbh-2026.1"
        instance_dir.mkdir()
        instance_yml = instance_dir / "instance.yml"
        instance_yml.write_text("id: [unclosed\n")

        errors: list[str] = []
        warnings: list[str] = []
        validate_courses._check_instance_yml(instance_yml, errors, warnings)
        assert len(errors) == 1
        assert "YAML parse error" in errors[0]

    def test_group_key_stands_in_for_textbook(self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
        monkeypatch.setattr(validate_courses, "_REPO", tmp_path)
        instance_dir = tmp_path / "bhs" / "bhs-2027.1"
        instance_dir.mkdir(parents=True)
        instance_yml = instance_dir / "instance.yml"
        instance_yml.write_text("id: bhs-2027.1\nname: Biblical Hebrew Syntax\ngroup: bhs\n")

        errors: list[str] = []
        warnings: list[str] = []
        validate_courses._check_instance_yml(instance_yml, errors, warnings)
        assert errors == []


class TestCheckSessionYmlSyntaxKeys:
    def _check(self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, body: str, textbook: str = "") -> list[str]:
        monkeypatch.setattr(validate_courses, "_REPO", tmp_path)
        instance_dir = tmp_path / "bhs" / "bhs-2027.1"
        session_dir = instance_dir / "session-03"
        session_dir.mkdir(parents=True)
        session_yml = session_dir / "session.yml"
        session_yml.write_text('date: "2027-01-25"\nfocus: "Clauses"\n' + body)
        errors: list[str] = []
        warnings: list[str] = []
        validate_courses._check_session_yml(session_yml, textbook, instance_dir, errors, warnings)
        return errors

    def test_valid_topics_and_tools(self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
        body = (
            "topics:\n  - name: Verbless clauses\n    description: x\n"
            "tools:\n  - name: /verbal-syntax clauses Ruth\n    url: /reference/features/\n"
        )
        assert self._check(tmp_path, monkeypatch, body) == []

    def test_topic_without_name_is_an_error(self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
        errors = self._check(tmp_path, monkeypatch, "topics:\n  - description: no name here\n")
        assert len(errors) == 1 and "topics entry missing required field: 'name'" in errors[0]

    def test_tool_without_url_is_an_error(self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
        errors = self._check(tmp_path, monkeypatch, "tools:\n  - name: Some tool\n")
        assert len(errors) == 1 and "tools entry missing required field: 'url'" in errors[0]

    def test_tool_that_is_not_a_mapping_is_an_error(self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
        errors = self._check(tmp_path, monkeypatch, "tools:\n  - just a string\n")
        assert len(errors) == 1 and "must be a mapping" in errors[0]

    def test_chapter_without_textbook_is_an_error(self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
        errors = self._check(tmp_path, monkeypatch, "chapter: 3\n")
        assert len(errors) == 1 and "no textbook" in errors[0]
