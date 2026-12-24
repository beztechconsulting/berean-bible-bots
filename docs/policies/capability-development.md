---
type: policy
scope: berean-bible-bots
status: active
created: 2026-09-10
updated: 2026-12-24
version: "1.1"
foundry-ref: "Operating Agreement F-1.7 §5 (Quality Standards) — Documentation as Teaching (Rationale Rule); Verification Honesty"
---

# Capability Development Policy

**Status: active** (promoted 2026-12-24). Version 1.0 adds the notebook requirement and
the single "done" checklist below; both were missing when PR #717 shipped four analysis
tools without a notebook. See issue #719.

This is the implementation/testing/documentation standard for an **analysis capability** —
a Python module under `src/bible_grammar/` paired with its `.claude/commands/*.md` slash
command (the project's 27 existing examples: `/verb-prep`, `/word-study`, `/role-search`, …).
It exists because none of this was previously written down: every convention in the 27
existing commands was followed by reading precedent, not by a stated rule, and testing
coverage was never defined at all — as of this document's creation, **zero of 27
capabilities have a committed test that verifies behavior against real corpus data.**

Scope note, mirroring Foundry's own `documentation-standard.md`: this policy governs
durable capability artifacts (code, docs, tests) — not code comments, commit messages, or
conversational output during a session.

---

## The "Done" Checklist

A capability is done when **all seven** of these exist. Nothing else in this document
adds to the list; the sections below only say what each item must contain.

| # | Artifact | Where | Checked by |
|---|---|---|---|
| 1 | Python module | `src/bible_grammar/<subpackage>/<name>.py`, exported from `__init__.py` | flake8, mypy |
| 2 | Slash command | `.claude/commands/<name>.md` | `scripts/toolkit/validate_capabilities.py` (issue #721) |
| 3 | Feature documentation | a `##` section in `docs/features.md` with a `**Slash command:**` line and a `Notebook:` line | `validate_capabilities.py` |
| 4 | Command cheat-sheet row | `docs/commands.md` | `validate_capabilities.py` |
| 5 | README bullet | `README.md` Feature Summary, only for a new category-level capability | manual |
| 6 | Behavioral test | `tests/unit/` or `tests/integration/`, run against real corpus data | pytest, coverage ratchet |
| 7 | Notebook section | a section in a notebook under `notebooks/`, executed with outputs, registered in `scripts/site/build_mkdocs.py` and `notebooks/README.md` | `validate_capabilities.py` |

The pull request that adds or changes a capability lists these seven items in its
description and says which were touched.

**Registry.** Every capability has a record in `capabilities.yml` at the repo root naming
its modules, commands, features.md sections, tests and notebooks.
`scripts/toolkit/validate_capabilities.py` checks each record against the repo and runs in the
PR review workflow; it also fails when a module with a public `print_*` function or a
`.claude/commands/*.md` file has no record. A known gap may be waived with
`waivers: {notebook: "#<issue>"}` (or `features`, `test`), which turns the failure into
a warning until the issue closes and the waiver is removed. Adding a capability therefore
starts with adding its record.

---

## Implementation Requirements

- Module lives under the matching subpackage (`core/`, `ot/`, `nt/`, `lexical/`, `names/`,
  `discourse/`, `stems/`, `reporting/`, `intertextuality/`, `verbal_syntax/`)
  — create a new subpackage only if the capability doesn't fit an existing one. Course-content
  code (exercise PDFs, site builders) belongs in `src/berean_site/`, not here (issue #725).
- Public functions are exported from `src/bible_grammar/__init__.py`, grouped near related
  existing imports (not appended at the end).
- `flake8` and `mypy --ignore-missing-imports` pass clean (already required by `CLAUDE.md`'s
  lint-before-commit rule; restated here because it's part of what "done" means for a
  capability specifically, not just a general commit hygiene rule).
- A paired `.claude/commands/<name>.md` file, following the shape common to all 27 existing
  commands: H1 title, one-paragraph description, `**Usage:**` line, `**Examples:**` bullets,
  `**Output includes:**` bullets, a `---` separator, then an embedded Python block that parses
  `$ARGUMENTS` and calls the module's `print_*` wrapper.

---

## Documentation Requirements

Per Foundry's Documentation as Teaching principle: docs explain not just *what* a capability
does but *why the result should be trusted* and *how it fits* among related capabilities —
the same standard `docs/features.md`'s existing sections already meet (e.g. Verb Governance's
section explains *why* a tree-walk beats a word-adjacency scan, with a concrete failure case,
not just a function signature).

A capability is not documented until all three of these exist:

1. **`docs/features.md`** — a section with: an explanation paragraph (the methodology/trust
   rationale), a runnable Python code example, and a line reading `**Slash command:**
   \`/name ...\`` with at least one real example invocation.
2. **`docs/commands.md`** — one row in the appropriate category table.
3. **`README.md`'s Feature Summary`** — a bullet, but only when the capability represents a
   new category-level capability, not for every incremental command (bar: does it expand
   what a reader scanning the Feature Summary alone would know exists).

---

## Notebook Requirements

Notebooks are the interactive teaching surface of the project and the way students and
non-programmers meet a capability, so a capability without one is invisible to most of its
audience. A capability is not demonstrated until:

1. It has a **section in a Jupyter notebook** under `notebooks/<corpus>/<topic>/`. A new
   notebook is right when the capability opens a new topic (as `lxx_mt_divergence.ipynb`
   did for LXX–MT divergence); otherwise add a section to the notebook that already covers
   the topic. The section states the question the tool answers, runs the tool on a real
   passage, and shows the result.
2. The notebook is **executed with outputs stored** (`jupyter nbconvert --execute --inplace`),
   because the site renders notebooks statically (`mkdocs-jupyter` with `execute: false`).
   Re-execute when the capability's output changes.
3. The notebook carries the standard **Colab setup cell** (run `scripts/toolkit/inject_colab_setup.py`).
4. It is **registered** in `NOTEBOOK_SECTIONS` in `scripts/site/build_mkdocs.py` and in the table
   in `notebooks/README.md`, and the capability's `docs/features.md` section carries a
   `Notebook:` line naming it.

---

## Testing Requirements

Per Foundry's Behavioral Verification Principle: code review is never sufficient alone — a
capability must be observed producing correct output on real, known cases before it's
considered done. This project does not adopt Foundry's full multi-tier verification taxonomy
(disproportionate for a solo research repo); it adopts the underlying discipline, at one tier:

**A capability requires a pytest file under `tests/unit/` (or `tests/integration/` if it
depends on live external data fetches) containing at least one *behavioral* test** — a test
that runs the capability against real corpus data (not a mock, not a synthetic string) and
asserts a known-correct answer, the same kind of verification already done ad hoc for
`verb_governance` today (validated against Isa 36:9 and 2Ki 18:5's known text) but never
before captured as a committed, repeatable test.

This is a **different, additional tier** from the pure-logic unit tests already in this repo
(`test_phrase.py`, `test_poetry.py`, `test_verbal_syntax.py` — all explicitly scoped "no I/O"
in their own docstrings). Pure-logic tests for isolable helper functions remain good practice
but do not by themselves satisfy this requirement.

A PR introducing or changing a capability states, in its description, what was actually run
and what the evidence was — "should work" or "code review looks correct" is not a testing
claim. (Adapted from Foundry's `issue-closure-evidence-standard.md`: done = the implementing
PR + what was tested + the evidence, not "the code exists.")

---

## Backfill: Existing Capabilities Without Behavioral Tests

Per owner decision (2026-09-10): backfill is required as part of adopting this policy, not
deferred as unscheduled debt. As of this document's creation, **no capability has a committed
behavioral test** — this is a larger gap than a first pass suggested (checking actual test
file contents, not just filenames, showed the 3 commands with *any* related test file
(`phrase-search`, `poetry`, `verbal-syntax`) are pure-logic-only, not behavioral).

Tracked in issue #654. Given the scale (effectively all 27 capabilities), that issue's first
task is a short audit to produce the final authoritative list and priority order — not
committing to exact per-capability line-item work in this document, which would go stale
immediately.

---

## Review Cadence

- **Per-capability:** the "Done" checklist is the acceptance bar for calling a new capability
  done — reference it in the PR description.
- **Mechanical check:** `scripts/toolkit/validate_capabilities.py` (issue #721) cross-checks the
  capability registry against the repo in CI; a failure there is a failure of this policy.
- **Policy review:** revisit when the capability registry or the project ontology (issue #724)
  changes what a capability is, or at the start of each course term.
