# CLAUDE.md

## Project

Berean Bible Bots generates statistics, charts, reports and teaching material for Old
Testament Hebrew/Aramaic and New Testament Greek grammar, with the Septuagint, Peshitta and
Targumim as parallel corpora. The owner (David Novick) teaches Biblical Hebrew, Greek and
Aramaic courses from this material and uses the analysis tools in class. Claude makes
incremental improvements, proposes features, and implements them.

This file is an index. The rules live in the documents it points to; read the relevant one
before working in that area.

## Always-on rules

1. All changes go on a feature branch and reach `main` through a pull request. Never push to `main`.
2. Before every commit run `python -m flake8 src/ scripts/ tests/` and `python -m mypy src/ scripts/ tests/ --ignore-missing-imports --explicit-package-bases` and fix every error. Every function is fully type-annotated.
3. After non-trivial changes, commit and push without asking. When an issue's branch is complete and green, open the PR and run the AI review without asking. Ask before merging (Phase 1).
4. A new analysis capability is done only when all seven artifacts in the Capability Development checklist exist, including a behavioral test and a notebook section, and it has a record in `capabilities.yml` (checked by `scripts/toolkit/validate_capabilities.py`).
5. No transliterations of Hebrew, Aramaic or Greek in any output.
6. Create GitHub issues with `--assignee dnovick`.
7. Use `scripts/site/new_session.py` to scaffold sessions (`--kind syntax` for the syntax course) and `scripts/site/build_reading_page.py` to generate reading pages from the corpus; run `scripts/site/validate_courses.py` before committing course content.
8. Before a substantial PR, run `python scripts/toolkit/check_coverage.py --full` locally.

## Policies (how the project is built and operated)

Index: `docs/policies/index.md`

| Policy | Read it when |
|---|---|
| `docs/policies/autonomous-actions.md` | deciding whether an action needs the owner first (Phase 1/2/3 matrix) |
| `docs/policies/agent-identity.md` | committing, opening, reviewing or merging a PR; bot identities and credentials |
| `docs/policies/capability-development.md` | adding or changing an analysis tool (the seven-artifact "done" checklist) |
| `docs/policies/test-coverage.md` | writing tests, raising or interpreting the coverage baseline |
| `docs/policies/code-quality.md` | annotations, lint and type-check scope, accepted ignores, dependency pins |
| `docs/policies/session-content-pages.md` | adding an HTML content page to a course session |

## Standards (what finished content looks like)

Index: `mkdocs_src/standards/index.md`

| Standard | Read it when |
|---|---|
| `mkdocs_src/standards/lessons.md` | creating or editing a lesson, Anki deck or session |
| `mkdocs_src/standards/exercises.md` | creating or editing an exercise (three formats, dropdowns, answer rows, RTL) |
| `mkdocs_src/standards/reports.md` | producing a report, chart or word study (build script, CSV, indexes, nav) |
| `mkdocs_src/standards/language.md` | displaying Hebrew, Aramaic or Greek; choosing text bases; naming BBH letters |

## Curriculum

Chapter maps for BBH, BBG, BBA and GDBH (the Year 2 syntax textbook, with its two-semester
plan) are in `docs/curriculum/`. Verify every chapter number
against the relevant map before generating a lesson, exercise or deck.

## Where things are

| Area | Location |
|---|---|
| Analysis library | `src/bible_grammar/` (subpackages `core`, `ot`, `nt`, `lexical`, `intertextuality`, `verbal_syntax`, `discourse`, `stems`, `names`, `reporting`) |
| Teaching-site library | `src/berean_site/` (exercise PDFs; site-builder code moves here under #725) |
| Slash commands | `.claude/commands/*.md`, listed in `docs/commands.md` |
| Feature documentation | `docs/features.md` |
| Notebooks | `notebooks/` (index in `notebooks/README.md`) |
| Reports and charts | `output/reports/`, `output/charts/` |
| Course content | `data/lessons/`, `data/courses/` |
| Scripts | `scripts/toolkit/` (data builders, coverage, review, registry validator), `scripts/site/` (site builders, content validators, `new_session.py`), `scripts/archive/` (retired one-offs), `scripts/both|ot|nt/` (report builders); see `scripts/README.md` |
| Site build | `scripts/site/build_mkdocs.py`, `build_courses.py`, `build_studies.py`; nav in `mkdocs_nav.yml` |
| Processed data | `data/processed/` (built by `scripts/toolkit/build_db.py` and the loaders' first run) |
| Tests | `tests/unit/` (no data needed) and `tests/integration/` (need `data/processed/`) |

## Environment notes

- Use `.venv` with Python 3.13; `setup.sh` may pick a newer interpreter where dependencies fail to install.
- Do not install `pandas-stubs`; CI does not, and it produces spurious mypy errors.
- `import bible_grammar.intertextuality.X as Y` fails because the package exports a function named `intertextuality`; use `from bible_grammar.intertextuality import X`.
