#!/usr/bin/env python3
"""Validate capabilities.yml — the registry of analysis capabilities — against the repo.

The registry (repo root, ``capabilities.yml``) is the machine-readable form of the
"done" checklist in docs/policies/capability-development.md.  For every entry of
``kind: analysis`` this script checks that:

- each listed module exists under src/bible_grammar/;
- each listed slash command exists in .claude/commands/, references the module, and
  has a row in docs/commands.md;
- each listed docs/features.md section exists, mentions every listed command, and
  carries a ``Notebook:`` line;
- each listed test file exists and references the module;
- each listed notebook exists, references the module, and is registered in
  scripts/site/build_mkdocs.py and notebooks/README.md;
- tests, notebooks and features sections are non-empty unless a waiver names an
  issue (``waivers: {notebook: "#726"}``), in which case a warning is printed.

Entries of ``kind: workflow`` (``/lesson``, ``/lint``, …) need only their command
files and cheat-sheet rows.

It also checks coverage the other way: every module under src/bible_grammar/ that
defines a public ``print_*`` function must appear in some entry (or in
``exempt_modules``), and every .claude/commands/*.md file must appear in some entry.

Exit 0 if no errors (warnings allowed), exit 1 on errors.

Usage:
    python scripts/toolkit/validate_capabilities.py
    python scripts/toolkit/validate_capabilities.py --strict   # warnings also fail
"""

from __future__ import annotations

import argparse
import ast
import json
import re
import sys
from pathlib import Path
from typing import Any

import yaml

_REPO = Path(__file__).resolve().parents[2]
_REGISTRY = _REPO / "capabilities.yml"
_SRC = _REPO / "src"
_FEATURES = _REPO / "docs" / "features.md"
_COMMANDS_MD = _REPO / "docs" / "commands.md"
_COMMANDS_DIR = _REPO / ".claude" / "commands"
_NOTEBOOKS = _REPO / "notebooks"
_BUILD_MKDOCS = _REPO / "scripts" / "site" / "build_mkdocs.py"
_NB_README = _REPO / "notebooks" / "README.md"

_PACKAGE = "bible_grammar"
# Subpackages of bible_grammar that are not analysis capabilities. Empty since the
# course-content code moved to src/berean_site/ (issue #725); kept for the next exception.
_NON_CAPABILITY_SUBPACKAGES: set[str] = set()
# Public names too generic to count as a reference to a specific module.
_GENERIC_NAMES = {"main", "load", "query", "search", "report", "chart", "summary",
                  "profile", "compare", "analyze", "build", "export", "examples"}

_REQUIRED_ANALYSIS_KEYS = ("id", "kind", "title", "modules", "features_sections", "tests", "notebooks")
_WAIVABLE = ("features", "test", "notebook")


# ── helpers ───────────────────────────────────────────────────────────────────

def load_registry(path: Path = _REGISTRY) -> dict[str, Any]:
    with open(path, encoding="utf-8") as f:
        data = yaml.safe_load(f) or {}
    if not isinstance(data, dict) or "capabilities" not in data:
        raise ValueError("capabilities.yml must be a mapping with a 'capabilities' list")
    return data


def module_path(modname: str) -> Path:
    """'bible_grammar.lexical.wordstudy' → src/bible_grammar/lexical/wordstudy.py"""
    return (_SRC / Path(*modname.split("."))).with_suffix(".py")


def public_names(path: Path) -> set[str]:
    """Top-level public function and class names defined in a module."""
    try:
        tree = ast.parse(path.read_text(encoding="utf-8"))
    except (OSError, SyntaxError):
        return set()
    return {
        n.name for n in tree.body
        if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef))
        and not n.name.startswith("_")
    }


def has_printer(path: Path) -> bool:
    return bool(re.search(r"^def print_\w+", path.read_text(encoding="utf-8"), flags=re.M))


def references(text: str, modname: str, names: set[str]) -> bool:
    """True if *text* names the module or any of its specific public names."""
    short = modname.rsplit(".", 1)[-1]
    if re.search(r"\b%s\b" % re.escape(short), text):
        return True
    return any(
        re.search(r"\b%s\b" % re.escape(n), text)
        for n in names if len(n) >= 6 and n not in _GENERIC_NAMES
    )


def features_sections(text: str) -> dict[str, str]:
    """Split docs/features.md into {heading: body} by '## ' headings."""
    out: dict[str, str] = {}
    for chunk in re.split(r"^## ", text, flags=re.M)[1:]:
        title, _, body = chunk.partition("\n")
        out[title.strip()] = body
    return out


def notebook_code(path: Path) -> str:
    try:
        nb = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return ""
    return "\n".join(
        "".join(c.get("source", [])) for c in nb.get("cells", [])
        if c.get("cell_type") == "code"
    )


def printer_modules() -> list[str]:
    """Every module under src/bible_grammar/<sub>/ that defines a public print_* function."""
    mods = []
    for p in sorted((_SRC / _PACKAGE).glob("*/*.py")):
        if p.name == "__init__.py" or p.parent.name in _NON_CAPABILITY_SUBPACKAGES:
            continue
        if has_printer(p):
            mods.append(f"{_PACKAGE}.{p.parent.name}.{p.stem}")
    return mods


def command_code(path: Path) -> str:
    text = path.read_text(encoding="utf-8")
    return text.split("```python", 1)[1] if "```python" in text else text


# ── checks ────────────────────────────────────────────────────────────────────

class Report:
    def __init__(self) -> None:
        self.errors: list[str] = []
        self.warnings: list[str] = []

    def error(self, where: str, msg: str) -> None:
        self.errors.append(f"ERROR  {where}  —  {msg}")

    def warn(self, where: str, msg: str) -> None:
        self.warnings.append(f"WARN   {where}  —  {msg}")


def _check_commands(cap: dict[str, Any], where: str, rep: Report, mods: dict[str, set[str]],
                    commands_md: str) -> None:
    for cmd in cap.get("commands", []) or []:
        name = cmd.lstrip("/")
        cmd_file = _COMMANDS_DIR / f"{name}.md"
        if not cmd_file.exists():
            rep.error(where, f"command file not found: .claude/commands/{name}.md")
            continue
        if mods:
            code = command_code(cmd_file)
            if not any(references(code, m, names) for m, names in mods.items()):
                rep.error(where, f"{cmd} does not reference any listed module")
        if not re.search(r"^\|\s*`%s`" % re.escape(cmd), commands_md, flags=re.M):
            rep.error(where, f"{cmd} has no row in docs/commands.md")


def _check_features(cap: dict[str, Any], where: str, rep: Report, sections: dict[str, str]) -> None:
    waivers = cap.get("waivers") or {}
    waived = waivers.get("features")
    titles = cap.get("features_sections") or []
    if not titles:
        if waived:
            rep.warn(where, f"no docs/features.md section (waived: {waived})")
        else:
            rep.error(where, "no docs/features.md section listed")
        return
    bodies: list[str] = []
    for title in titles:
        body = sections.get(title)
        if body is None:
            rep.error(where, f"docs/features.md has no '## {title}' section")
            continue
        bodies.append(body)
        if not re.search(r"^\**Notebook:", body, flags=re.M):
            # A missing Notebook: line is the documentation side of a missing notebook,
            # so either waiver covers it.
            nb_waived = waived or waivers.get("notebook")
            if nb_waived:
                rep.warn(where, f"section '{title}' has no 'Notebook:' line (waived: {nb_waived})")
            else:
                rep.error(where, f"section '{title}' has no 'Notebook:' line")
    # Each command must be mentioned in at least one of the capability's sections
    # (a capability with two commands may document each in its own section).
    for cmd in cap.get("commands", []) or []:
        if bodies and not any(cmd in b for b in bodies):
            rep.error(where, f"none of the sections {titles} mention {cmd}")


def _check_tests(cap: dict[str, Any], where: str, rep: Report, mods: dict[str, set[str]]) -> None:
    waived = (cap.get("waivers") or {}).get("test")
    tests = cap.get("tests") or []
    if not tests:
        if waived:
            rep.warn(where, f"no tests listed (waived: {waived})")
        else:
            rep.error(where, "no tests listed")
        return
    for rel in tests:
        p = _REPO / rel
        if not p.exists():
            rep.error(where, f"test file not found: {rel}")
            continue
        text = p.read_text(encoding="utf-8")
        if not any(references(text, m, names) for m, names in mods.items()):
            rep.error(where, f"{rel} does not reference any listed module")


def _check_notebooks(cap: dict[str, Any], where: str, rep: Report, mods: dict[str, set[str]],
                     build_src: str, readme: str) -> None:
    waived = (cap.get("waivers") or {}).get("notebook")
    nbs = cap.get("notebooks") or []
    if not nbs:
        if waived:
            rep.warn(where, f"no notebook listed (waived: {waived})")
        else:
            rep.error(where, "no notebook listed")
        return
    for rel in nbs:
        p = _REPO / rel
        if not p.exists():
            rep.error(where, f"notebook not found: {rel}")
            continue
        code = notebook_code(p)
        if not any(references(code, m, names) for m, names in mods.items()):
            rep.error(where, f"{rel} does not reference any listed module")
        nb_rel = str(p.relative_to(_NOTEBOOKS)) if _NOTEBOOKS in p.parents else rel
        if nb_rel not in build_src:
            rep.error(where, f"{rel} is not registered in scripts/site/build_mkdocs.py NOTEBOOK_SECTIONS")
        if nb_rel not in readme:
            rep.error(where, f"{rel} is not listed in notebooks/README.md")


def check(registry: dict[str, Any]) -> Report:
    rep = Report()
    caps: list[dict[str, Any]] = registry.get("capabilities") or []
    exempt = set(registry.get("exempt_modules") or [])

    features_text = _FEATURES.read_text(encoding="utf-8") if _FEATURES.exists() else ""
    sections = features_sections(features_text)
    commands_md = _COMMANDS_MD.read_text(encoding="utf-8") if _COMMANDS_MD.exists() else ""
    build_src = _BUILD_MKDOCS.read_text(encoding="utf-8") if _BUILD_MKDOCS.exists() else ""
    readme = _NB_README.read_text(encoding="utf-8") if _NB_README.exists() else ""

    seen_ids: set[str] = set()
    covered_modules: set[str] = set()
    covered_commands: set[str] = set()

    for cap in caps:
        cid = str(cap.get("id", "?"))
        where = f"capabilities.yml:{cid}"
        if cid in seen_ids:
            rep.error(where, "duplicate id")
        seen_ids.add(cid)
        kind = cap.get("kind")
        for cmd in cap.get("commands", []) or []:
            covered_commands.add(cmd.lstrip("/"))
        for key in (cap.get("waivers") or {}):
            if key not in _WAIVABLE:
                rep.error(where, f"unknown waiver '{key}' (allowed: {', '.join(_WAIVABLE)})")

        if kind == "workflow":
            if not cap.get("commands"):
                rep.error(where, "workflow entry lists no commands")
            _check_commands(cap, where, rep, {}, commands_md)
            continue
        if kind != "analysis":
            rep.error(where, f"unknown kind '{kind}' (expected analysis or workflow)")
            continue

        missing = [k for k in _REQUIRED_ANALYSIS_KEYS if k not in cap]
        if missing:
            rep.error(where, f"missing keys: {', '.join(missing)}")
            continue

        mods: dict[str, set[str]] = {}
        for m in cap["modules"] or []:
            p = module_path(m)
            if not p.exists():
                rep.error(where, f"module not found: {m}")
                continue
            mods[m] = public_names(p)
            covered_modules.add(m)
        if not mods:
            rep.error(where, "no existing modules listed")
            continue

        _check_commands(cap, where, rep, mods, commands_md)
        _check_features(cap, where, rep, sections)
        _check_tests(cap, where, rep, mods)
        _check_notebooks(cap, where, rep, mods, build_src, readme)

    # coverage the other way round
    for m in printer_modules():
        if m not in covered_modules and m not in exempt:
            rep.error("capabilities.yml", f"module defines print_* but is not registered: {m}")
    if _COMMANDS_DIR.exists():
        for cmd_file in sorted(_COMMANDS_DIR.glob("*.md")):
            if cmd_file.stem not in covered_commands:
                rep.error("capabilities.yml", f"slash command not registered: /{cmd_file.stem}")
    return rep


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--strict", action="store_true", help="treat warnings as errors")
    args = parser.parse_args()

    if not _REGISTRY.exists():
        print(f"validate_capabilities: ERROR — {_REGISTRY.name} not found")
        return 1
    try:
        registry = load_registry(_REGISTRY)
    except Exception as exc:  # noqa: BLE001 — report any parse problem the same way
        print(f"validate_capabilities: ERROR — {exc}")
        return 1

    rep = check(registry)
    for line in rep.errors + rep.warnings:
        print(line)
    n = len(registry.get("capabilities") or [])
    if rep.errors or (args.strict and rep.warnings):
        print(f"\nvalidate_capabilities: {len(rep.errors)} error(s), {len(rep.warnings)} warning(s) "
              f"across {n} capabilities")
        return 1
    suffix = f" ({len(rep.warnings)} warning(s))" if rep.warnings else ""
    print(f"validate_capabilities: OK — {n} capabilities checked{suffix}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
