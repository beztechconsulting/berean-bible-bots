---
type: policy
scope: berean-bible-bots
status: active
created: 2026-12-24
version: "1.0"
---

# Agent Identity and PR Workflow

Moved out of `CLAUDE.md` on 2026-12-24 (issue #720) so that CLAUDE.md can be a short
index. Nothing here changed in the move.

## Agent commit identity

Commits made by Claude or another agent use the author bot identity so they appear as
`bbb-author-01[bot]` on GitHub rather than David Novick:

```bash
# Get the --author string:
BOT_AUTHOR=$(python scripts/toolkit/github_app_token.py --role author --git-author)

# Use it when committing:
git commit --author="$BOT_AUTHOR" -m "$(cat <<'MSG'
Commit message here.
MSG
)"
```

This works because GitHub maps the noreply email
(`<installation-id>+<slug>[bot]@users.noreply.github.com`) to the App installation.
Owner-made commits (outside agent sessions) use the default git config and correctly show
as David Novick.

If the local bot configuration (below) is missing, the token script fails and commits fall
back to the owner's identity. Say so in the PR description rather than silently proceeding.

## Opening a PR

PRs are created by `bbb-author-01[bot]` and reviewed by `bbb-reviewer-01[bot]`.

```bash
GH_TOKEN=$(python scripts/toolkit/github_app_token.py --role author) \
  gh pr create --title "..." --body "..."
```

## Automated review

`.github/workflows/review-pr.yml` runs on every PR: `flake8`, `mypy`,
`scripts/toolkit/check_coverage.py` (fast unit tests only, via `pytest tests/ -m "not integration"`,
plus the coverage-must-not-decrease ratchet against `coverage-baseline.json`),
`validate_courses`, `validate_lessons`, `validate_exercises`, `validate_nav`, and
`validate_links --strict` (`validate_tables` is informational). Integration and behavioral
tests need `data/processed/*.parquet`, which the workflow does not build, so run
`pytest` or `check_coverage.py --full` locally before a substantial PR
(see [Test Coverage](test-coverage.md)).

If all pass, `bbb-reviewer-01[bot]` approves the PR; if any fail, it requests changes with
details. The reviewer bot's approval is informational. The actual merge gate is the
**`review` required status check**, because GitHub Apps on personal repos cannot be granted
collaborator status and their reviews do not count toward required-approval counts.

## AI code review (manual)

Run `scripts/toolkit/ai_review.py` against the PR before merging. It sends the diff to Claude Haiku
(default) and escalates to Claude Opus 5 only for diffs over 190K tokens. It checks ten
project-specific rules, posts a review comment via `bbb-reviewer-01[bot]`, and posts a
`claude-review` commit status. Branch protection requires this status to be green.

```bash
source .venv/bin/activate
python scripts/toolkit/ai_review.py --pr <n>                         # claude-haiku by default
python scripts/toolkit/ai_review.py --pr <n> --model claude-opus-5   # rare; large diffs only
```

**Credentials.** The script reads a metered-API key from the `BBB_REVIEW_KEY` environment
variable (a workspace-scoped key, since an org-scoped key breaks once an account has more
than one workspace). **Deliberately not `ANTHROPIC_API_KEY`**: Claude Code treats that name
specially and will use it instead of a Pro/Max subscription for the whole interactive session
if it is present anywhere in the environment. `BBB_REVIEW_KEY` has no special handling, so it
can never affect subscription billing.

**Billing note (settled, do not re-investigate).** `ai_review.py` always bills against
metered API or workspace credits, never against a Claude Pro/Max subscription, under any auth
method. The Claude API is metered-only for every auth path, the Agent SDK prohibits
third-party subscription billing, and headless Claude Code bills separately from interactive
use. See issue #649 (closed).

## Merging

After both `review` and `claude-review` status checks pass:

```bash
# When merging as an agent (squash commit shows as bbb-author-01[bot]):
GH_TOKEN=$(python scripts/toolkit/github_app_token.py --role author) \
  gh pr merge <n> --squash
git checkout main && git pull
```

Do not use `--admin`; branch protection enforces `enforce_admins: true`. Owner-initiated
merges (GitHub UI or personal token) show as David Novick, which is correct.

## Repo secrets

Set in GitHub → Settings → Secrets → Actions:

- `AUTHOR_01_APP_ID`, `AUTHOR_01_PRIVATE_KEY`, `AUTHOR_01_INSTALLATION_ID`
- `REVIEWER_01_APP_ID`, `REVIEWER_01_PRIVATE_KEY`, `REVIEWER_01_INSTALLATION_ID`

## Local setup (one-time, outside the repo)

- `~/.config/berean-bots/github-apps.json` — app IDs and installation IDs
- `~/.config/berean-bots/author-01-app.pem` — author app private key
- `~/.config/berean-bots/reviewer-01-app.pem` — reviewer app private key

See `scripts/toolkit/github_app_token.py` for the config file format. These files must be present on
every machine agent sessions run from; they are not synced with the repository.
