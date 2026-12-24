# Pre-Commit Lint Check

Run flake8 and mypy over `src/`, `scripts/` and `tests/` before committing. Both must
pass clean before a commit is made. Policy: `docs/policies/code-quality.md`.

**Usage:** `/lint`

Run this automatically before every commit and push. If either tool reports
errors, fix them before proceeding.

---

## What to run

```bash
python -m flake8 src/ scripts/ tests/
python -m mypy src/ scripts/ tests/ --ignore-missing-imports --explicit-package-bases --no-error-summary
```

Config is in `setup.cfg`:
- `max-line-length = 120`
- `per-file-ignores` lists the accepted exceptions with reasons (data-heavy modules under
  `src/berean_site/exercise_pdf/` and the stem modules for E221/E501; `tests/*` for E402)
- mypy: `disallow_untyped_defs = True`, `check_untyped_defs = True`, `warn_unused_ignores = True`,
  `ignore_missing_imports = True`; `--explicit-package-bases` because `scripts/ot` and `scripts/nt`
  share module names

---

## Pass criteria

- **flake8**: exit code 0, zero errors
- **mypy**: zero errors across all three trees (reportlab has no stubs; `ignore_missing_imports`
  covers it, so no filtering is needed)

---

## How to fix common issues

| Code | Issue | Fix |
|------|-------|-----|
| F401 | Unused import | Remove the import (unless in `__init__.py`) |
| F541 | f-string without placeholders | Remove the `f` prefix |
| F841 | Assigned but unused variable | Remove the assignment |
| F821 | Undefined name | Add the missing import at the top of the file |
| E501 | Line too long | Wrap string with `(\n  "part1"\n  "part2")` or add `# noqa: E501` for unsplittable strings |
| E231 | Missing whitespace after `,` | Add space after commas |
| E302 | Missing blank lines before function | Add 2 blank lines before top-level functions |
| E741 | Ambiguous variable name `l` | Rename to `ln`, `lem`, or a descriptive name |
| mypy `Name "pd" not defined` | `import pandas as pd` stripped by autoflake | Add `import pandas as pd` to file imports |
| mypy `Colormap has no attribute "colors"` | Use `[plt.get_cmap('tab10')(i) for i in range(10)]` |
| mypy `frozenset`/`set` mismatch | Change signature to `set \| frozenset` |

---

## Type annotation guidelines

- Use `from __future__ import annotations` at top of every file
- Annotate every function signature, public or private, parameters and return type (`-> None` included)
- Use `from typing import Any` for heterogeneous dicts/lists
- Use `dict[str, Any]` for mixed-type metadata dicts (e.g. `sections`)
- Use `list[str] | None` not `Optional[List[str]]`
- Use `# type: ignore[<code>]` only for third-party stub gaps
  (e.g. `ax.pie()` return tuple, matplotlib colormap attributes)

---

## SMS-safe Hebrew formatting (for nugget skill)

- Strip ALL diacritics (cantillation + vowel points) in SMS output
- Never mix Hebrew characters inline with Latin prose
- Hebrew only on its own dedicated lines
