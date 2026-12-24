---
type: policy
scope: berean-bible-bots
status: active
created: 2026-12-24
version: "1.0"
---

# Code Quality Policy

What every Python file in this repository must satisfy before it is committed, and what
CI enforces on every pull request. Until this page existed the rules lived only in
`setup.cfg` and a one-line reminder in `CLAUDE.md` (issue #722).

## Type annotations

**Every function and method is fully annotated**: every parameter and the return type,
including `-> None`. This is enforced, not advisory: `setup.cfg` sets
`disallow_untyped_defs = True` and `check_untyped_defs = True` for mypy, so an
unannotated `def` is a type error. It applies equally to `src/`, `scripts/` and `tests/`.

Rules of thumb:

- Prefer precise types over `Any`. Reach for `Any` only at a boundary whose type you
  genuinely cannot know (a parsed JSON blob, a third-party object without stubs) and
  narrow it as soon as you can.
- Use the built-in generics (`list[str]`, `dict[str, int]`, `X | None`); the codebase
  targets Python 3.12+.
- pandas objects are annotated as `pd.DataFrame` / `pd.Series`. Do **not** install
  `pandas-stubs`: CI does not, and it produces spurious errors against this codebase.
- A `# type: ignore[<code>]` needs the error code and a reason in a trailing comment.
  `warn_unused_ignores = True` means a stale ignore is itself an error.

## Linting and type checking

| Tool | Scope | Command |
|---|---|---|
| flake8 | `src/ scripts/ tests/` | `python -m flake8 src/ scripts/ tests/` |
| mypy | `src/ scripts/ tests/` | `python -m mypy src/ scripts/ tests/ --ignore-missing-imports --explicit-package-bases` |

Both run in `.github/workflows/review-pr.yml`; a failure requests changes on the PR.
Run both before every commit. Configuration lives in `setup.cfg` (`[flake8]` and
`[mypy]`); do not add per-tool config files elsewhere.

`--explicit-package-bases` is needed because `scripts/ot/...` and `scripts/nt/...`
legitimately contain same-named modules.

### Accepted per-file ignores

`setup.cfg` `[flake8] per-file-ignores` lists them with reasons. The standing ones:

- `tests/*: E402` — test modules insert `src/` or `scripts/` onto `sys.path` before
  importing the code under test, so imports necessarily follow a statement.
- Report build scripts that embed long Markdown strings may ignore `E501`.

Adding a new ignore is a change to this policy: say why in the PR.

## Tests

- Test functions are annotated `-> None` like any other function.
- A test that needs the corpus data (`data/processed/`) is marked `@pytest.mark.integration`
  and skips cleanly when the data is absent; CI runs only the unit tests. See
  [Test Coverage](test-coverage.md) for the coverage ratchet.

## Dependencies

- Pin a dependency's major version when the code targets a specific API
  (`mcp[cli]>=1.0,<2`, `matplotlib<3.11`); leave the rest as lower bounds.
- `requirements.txt` is the single list; `notebook-setup/requirements.txt` is the
  reduced set a Colab session needs and must stay a subset.

## Review cadence

Revisit when the Python floor moves, when a tool is added or replaced, or when the
two-part reorganization (issue #725) changes the directory layout the scopes refer to.
