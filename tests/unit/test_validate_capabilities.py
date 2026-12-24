"""Tests for scripts/toolkit/validate_capabilities.py — the capability registry check.
Known-good / known-bad against a miniature repo in tmp_path; no corpus data needed.
See docs/policies/capability-development.md and issue #721.
"""

import json
import sys
from pathlib import Path
from typing import Any

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts" / "toolkit"))

import validate_capabilities as vc  # noqa: E402


MODULE_SRC = '''
def _helper():
    pass


def wordstudy_profile(term):
    return term


def print_wordstudy(term):
    print(wordstudy_profile(term))
'''

COMMAND_MD = '''# Word Study

**Usage:** `/word-study <term>`

---

```python
from bible_grammar import print_wordstudy
print_wordstudy("$ARGUMENTS")
```
'''

FEATURES_MD = '''# Features

## Contents

- Word Study

## Word Study

Profile a term.

**Slash command:** `/word-study <term>`

Notebook: `notebooks/both/lexicon/word_study.ipynb`

---

## Other Thing

Nothing here.
'''

COMMANDS_MD = '''# Cheat sheet

| Command | What | Usage |
|---|---|---|
| `/word-study` | profile | `/word-study <term>` |
| `/lint` | lint | `/lint` |
'''

TEST_PY = '''
from bible_grammar.lexical.wordstudy import print_wordstudy

def test_it() -> None:
    print_wordstudy("x")
'''


def _notebook(code: str) -> str:
    return json.dumps({
        "cells": [
            {"cell_type": "markdown", "source": ["# nb"]},
            {"cell_type": "code", "source": [code], "outputs": [], "metadata": {}, "execution_count": None},
        ],
        "metadata": {}, "nbformat": 4, "nbformat_minor": 5,
    })


def _registry(**overrides: Any) -> dict[str, Any]:
    cap = {
        "id": "word-study", "kind": "analysis", "title": "Word Study",
        "modules": ["bible_grammar.lexical.wordstudy"],
        "commands": ["/word-study"],
        "features_sections": ["Word Study"],
        "tests": ["tests/unit/test_wordstudy.py"],
        "notebooks": ["notebooks/both/lexicon/word_study.ipynb"],
    }
    cap.update(overrides)
    return {"version": 1, "exempt_modules": [], "capabilities": [
        cap,
        {"id": "lint", "kind": "workflow", "title": "Lint", "commands": ["/lint"]},
    ]}


@pytest.fixture
def mini_repo(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    (tmp_path / "src/bible_grammar/lexical").mkdir(parents=True)
    (tmp_path / "src/bible_grammar/lexical/wordstudy.py").write_text(MODULE_SRC)
    (tmp_path / ".claude/commands").mkdir(parents=True)
    (tmp_path / ".claude/commands/word-study.md").write_text(COMMAND_MD)
    (tmp_path / ".claude/commands/lint.md").write_text("# Lint\n```python\nprint('lint')\n```\n")
    (tmp_path / "docs").mkdir()
    (tmp_path / "docs/features.md").write_text(FEATURES_MD)
    (tmp_path / "docs/commands.md").write_text(COMMANDS_MD)
    (tmp_path / "tests/unit").mkdir(parents=True)
    (tmp_path / "tests/unit/test_wordstudy.py").write_text(TEST_PY)
    (tmp_path / "notebooks/both/lexicon").mkdir(parents=True)
    (tmp_path / "notebooks/both/lexicon/word_study.ipynb").write_text(
        _notebook("from bible_grammar import print_wordstudy\nprint_wordstudy('x')"))
    (tmp_path / "notebooks/README.md").write_text(
        "| [both/lexicon/word_study.ipynb](both/lexicon/word_study.ipynb) | word study |\n")
    (tmp_path / "scripts/site").mkdir(parents=True)
    (tmp_path / "scripts/site/build_mkdocs.py").write_text(
        'NOTEBOOK_SECTIONS = [("both/lexicon/word_study.ipynb", "Word Study")]\n')

    monkeypatch.setattr(vc, "_REPO", tmp_path)
    monkeypatch.setattr(vc, "_REGISTRY", tmp_path / "capabilities.yml")
    monkeypatch.setattr(vc, "_SRC", tmp_path / "src")
    monkeypatch.setattr(vc, "_FEATURES", tmp_path / "docs/features.md")
    monkeypatch.setattr(vc, "_COMMANDS_MD", tmp_path / "docs/commands.md")
    monkeypatch.setattr(vc, "_COMMANDS_DIR", tmp_path / ".claude/commands")
    monkeypatch.setattr(vc, "_NOTEBOOKS", tmp_path / "notebooks")
    monkeypatch.setattr(vc, "_BUILD_MKDOCS", tmp_path / "scripts/site/build_mkdocs.py")
    monkeypatch.setattr(vc, "_NB_README", tmp_path / "notebooks/README.md")
    return tmp_path


class TestHelpers:
    def test_public_names_skips_private(self, mini_repo: Path) -> None:
        names = vc.public_names(mini_repo / "src/bible_grammar/lexical/wordstudy.py")
        assert names == {"wordstudy_profile", "print_wordstudy"}

    def test_references_by_module_name_or_specific_function(self) -> None:
        names = {"print_wordstudy", "load"}
        assert vc.references("from x.wordstudy import y", "bible_grammar.lexical.wordstudy", names)
        assert vc.references("print_wordstudy('a')", "bible_grammar.lexical.wordstudy", names)
        # 'load' is generic and short: never counts
        assert not vc.references("load('a')", "bible_grammar.lexical.wordstudy", names)

    def test_features_sections_split_on_h2(self) -> None:
        secs = vc.features_sections(FEATURES_MD)
        assert set(secs) == {"Contents", "Word Study", "Other Thing"}
        assert "/word-study" in secs["Word Study"]

    def test_printer_modules_finds_only_modules_with_print_functions(self, mini_repo: Path) -> None:
        (mini_repo / "src/bible_grammar/lexical/helper.py").write_text("def compute():\n    return 1\n")
        assert vc.printer_modules() == ["bible_grammar.lexical.wordstudy"]


class TestCheck:
    def test_complete_registry_passes(self, mini_repo: Path) -> None:
        rep = vc.check(_registry())
        assert rep.errors == []
        assert rep.warnings == []

    def test_missing_notebook_is_an_error(self, mini_repo: Path) -> None:
        rep = vc.check(_registry(notebooks=[]))
        assert any("no notebook listed" in e for e in rep.errors)

    def test_waived_notebook_is_only_a_warning(self, mini_repo: Path) -> None:
        rep = vc.check(_registry(notebooks=[], waivers={"notebook": "#731"}))
        assert rep.errors == []
        assert any("#731" in w for w in rep.warnings)

    def test_unknown_waiver_key_is_an_error(self, mini_repo: Path) -> None:
        rep = vc.check(_registry(waivers={"docs": "#1"}))
        assert any("unknown waiver" in e for e in rep.errors)

    def test_notebook_that_does_not_reference_module_fails(self, mini_repo: Path) -> None:
        (mini_repo / "notebooks/both/lexicon/word_study.ipynb").write_text(_notebook("print('unrelated')"))
        rep = vc.check(_registry())
        assert any("does not reference any listed module" in e for e in rep.errors)

    def test_unregistered_notebook_fails(self, mini_repo: Path) -> None:
        (mini_repo / "scripts/site/build_mkdocs.py").write_text("NOTEBOOK_SECTIONS = []\n")
        rep = vc.check(_registry())
        assert any("NOTEBOOK_SECTIONS" in e for e in rep.errors)

    def test_section_without_command_mention_or_notebook_line_fails(self, mini_repo: Path) -> None:
        (mini_repo / "docs/features.md").write_text("# F\n\n## Word Study\n\nText only.\n\n---\n")
        rep = vc.check(_registry())
        assert any("mention /word-study" in e for e in rep.errors)
        assert any("no 'Notebook:' line" in e for e in rep.errors)

    def test_each_command_may_live_in_its_own_section(self, mini_repo: Path) -> None:
        (mini_repo / "docs/features.md").write_text(
            "# F\n\n## Word Study\n\n`/word-study x`\n\nNotebook: `n`\n\n---\n\n"
            "## Other Thing\n\n`/lint`\n\nNotebook: `n`\n\n---\n")
        (mini_repo / "docs/commands.md").write_text("| `/word-study` | a | b |\n| `/lint` | a | b |\n")
        (mini_repo / ".claude/commands/lint.md").write_text(
            "# L\n```python\nfrom bible_grammar.lexical.wordstudy import print_wordstudy\n```\n")
        reg = _registry(commands=["/word-study", "/lint"], features_sections=["Word Study", "Other Thing"])
        reg["capabilities"].pop()  # /lint now belongs to the analysis entry
        assert vc.check(reg).errors == []
        reg = _registry(commands=["/word-study", "/lint"], features_sections=["Word Study"])
        reg["capabilities"].pop()
        assert any("mention /lint" in e for e in vc.check(reg).errors)

    def test_notebook_waiver_also_covers_missing_notebook_line(self, mini_repo: Path) -> None:
        (mini_repo / "docs/features.md").write_text("# F\n\n## Word Study\n\n`/word-study`\n\n---\n")
        rep = vc.check(_registry(notebooks=[], waivers={"notebook": "#731"}))
        assert rep.errors == []
        assert sum("#731" in w for w in rep.warnings) == 2

    def test_missing_features_section_fails(self, mini_repo: Path) -> None:
        rep = vc.check(_registry(features_sections=["Nope"]))
        assert any("no '## Nope' section" in e for e in rep.errors)

    def test_missing_command_row_and_file(self, mini_repo: Path) -> None:
        (mini_repo / "docs/commands.md").write_text("| `/lint` | lint | `/lint` |\n")
        rep = vc.check(_registry())
        assert any("no row in docs/commands.md" in e for e in rep.errors)
        rep = vc.check(_registry(commands=["/ghost"]))
        assert any("command file not found" in e for e in rep.errors)

    def test_unregistered_printer_module_and_command_are_errors(self, mini_repo: Path) -> None:
        (mini_repo / "src/bible_grammar/lexical/extra.py").write_text("def print_extra():\n    pass\n")
        (mini_repo / ".claude/commands/orphan.md").write_text("# Orphan\n")
        rep = vc.check(_registry())
        assert any("not registered: bible_grammar.lexical.extra" in e for e in rep.errors)
        assert any("slash command not registered: /orphan" in e for e in rep.errors)

    def test_exempt_module_is_not_reported(self, mini_repo: Path) -> None:
        (mini_repo / "src/bible_grammar/lexical/extra.py").write_text("def print_extra():\n    pass\n")
        reg = _registry()
        reg["exempt_modules"] = ["bible_grammar.lexical.extra"]
        assert vc.check(reg).errors == []

    def test_duplicate_id_and_unknown_kind(self, mini_repo: Path) -> None:
        reg = _registry()
        reg["capabilities"].append({"id": "word-study", "kind": "mystery", "title": "dup"})
        rep = vc.check(reg)
        assert any("duplicate id" in e for e in rep.errors)
        assert any("unknown kind 'mystery'" in e for e in rep.errors)

    def test_workflow_without_commands_fails(self, mini_repo: Path) -> None:
        reg = _registry()
        reg["capabilities"][1] = {"id": "lint", "kind": "workflow", "title": "Lint"}
        rep = vc.check(reg)
        assert any("workflow entry lists no commands" in e for e in rep.errors)
        # /lint command file is now unregistered too
        assert any("slash command not registered: /lint" in e for e in rep.errors)


class TestMain:
    def _write_registry(self, repo: Path, reg: dict) -> None:
        import yaml
        (repo / "capabilities.yml").write_text(yaml.safe_dump(reg, sort_keys=False))

    def test_main_ok(
        self, mini_repo: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
    ) -> None:
        self._write_registry(mini_repo, _registry())
        monkeypatch.setattr(sys, "argv", ["validate_capabilities.py"])
        assert vc.main() == 0
        assert "OK" in capsys.readouterr().out

    def test_main_strict_turns_warning_into_failure(
        self, mini_repo: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
    ) -> None:
        self._write_registry(mini_repo, _registry(notebooks=[], waivers={"notebook": "#731"}))
        monkeypatch.setattr(sys, "argv", ["validate_capabilities.py"])
        assert vc.main() == 0
        monkeypatch.setattr(sys, "argv", ["validate_capabilities.py", "--strict"])
        assert vc.main() == 1
        assert "1 warning(s)" in capsys.readouterr().out

    def test_main_missing_registry(
        self, mini_repo: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
    ) -> None:
        monkeypatch.setattr(sys, "argv", ["validate_capabilities.py"])
        assert vc.main() == 1
        assert "not found" in capsys.readouterr().out
