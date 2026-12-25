# scripts/

Entry points for the two halves of the project (issue #725). Run everything from the
repo root with the virtualenv active.

| Directory | Belongs to | What lives here |
|---|---|---|
| `toolkit/` | analysis toolkit | data builders (`build_db.py`, `build_word_alignment.py`, `fetch_targum_data.py`), the research library indexer and watcher, `check_coverage.py`, `ai_review.py`, `github_app_token.py`, `validate_capabilities.py`, `inject_colab_setup.py`, `build_cantillation_diagram.py` |
| `site/` | teaching website | site builders (`build_mkdocs.py`, `build_courses.py`, `build_lessons.py`, `build_studies.py`, `build_research_page.py`), content generators (decks, exercises, Psalm 119, vowel chart, student packs), `new_session.py`, `build_reading_page.py` (reading-and-translation pages from the corpus), and the six content validators |
| `archive/` | historical | one-off migration and fix-up scripts that have already been run; kept for the record, excluded from coverage, not maintained |
| `both/`, `ot/`, `nt/` | analysis toolkit | report build scripts grouped by corpus. They stay here because hundreds of committed reports link back to them by path (`*Build script: scripts/ot/verbs/...*`) |
| `hooks/` | both | the git pre-commit hook (`cp scripts/hooks/pre-commit .git/hooks/`) |

Tests import a script by adding its directory to `sys.path`
(`sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts" / "site"))`).
`mypy` runs with `--explicit-package-bases` because `ot/` and `nt/` contain same-named modules.
