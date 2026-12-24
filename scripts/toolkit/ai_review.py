"""AI code review for a GitHub PR using the Anthropic API.

Posts a review comment and commit status via bbb-reviewer-01[bot].
The commit status context is "claude-review" — required by branch protection
as a hard merge gate.

Usage:
    python scripts/toolkit/ai_review.py --pr N [--model claude-opus-5]

Credentials: reads a metered-API key from the BBB_REVIEW_KEY environment
variable (set it in your shell profile). Deliberately NOT the standard
ANTHROPIC_API_KEY name: Claude Code itself treats that variable specially —
per its docs, "When set, this key is used instead of your Claude Pro, Max,
Team, or Enterprise subscription even if you are logged in" — so setting it
anywhere in the ambient environment (a shell profile, a settings.json env
block) risks silently switching your *interactive* Claude Code sessions in
this project from subscription-billed to metered-API-billed too. Passing
api_key= explicitly to the SDK client (below) also sidesteps its OAuth
auto-discovery chain entirely, so this script's behavior no longer depends
on any ambient credential state (env vars, ~/.config/anthropic/ profiles).

Requires:
    ~/.config/berean-bots/github-apps.json with reviewer credentials
"""

import argparse
import json
import os
import re as _re
import subprocess
import sys
import time
from pathlib import Path
from typing import Any, Callable, TypeVar

import anthropic
import requests

REPO = "beztechconsulting/berean-bible-bots"
STATUS_CONTEXT = "claude-review"
MAX_DIFF_CHARS = 500_000
GITHUB_API = "https://api.github.com"
_REPO_ROOT = Path(__file__).resolve().parents[2]
REVIEWER_LOGIN = "bbb-reviewer-01[bot]"

# Deliberately not ANTHROPIC_API_KEY — see module docstring: that name is
# special-cased by Claude Code itself and can override subscription billing
# for the whole interactive session if it's present in the environment.
API_KEY_ENV_VAR = "BBB_REVIEW_KEY"

# Circuit breaker for repeated content rejections: if bbb-reviewer-01 has already
# posted this many CHANGES_REQUESTED reviews on the PR, further rejections are very
# unlikely to be resolved by another automated pass — stop spending API calls and
# require a human to look at it directly instead of looping indefinitely.
MAX_CONTENT_REJECTIONS = 3

# Retry only genuinely transient failures (rate limits, momentary overload/connection
# issues) — never retry errors that won't fix themselves on their own (bad auth,
# billing lockout, malformed request), since that just burns time on a guaranteed
# repeat failure.
MAX_TRANSIENT_RETRIES = 3
_RETRYABLE_ERRORS = (
    anthropic.RateLimitError,
    anthropic.APIConnectionError,
    anthropic.InternalServerError,
)

# Haiku is cheap but has a smaller context window (200K tokens) than Opus/Sonnet, and
# fails hard (400 error) rather than degrading if a prompt exceeds it. Reviewer is
# deliberately a different model from whichever model authored the PR (usually Claude
# Code running as Sonnet), so Haiku here is independent either way. Escalate to Opus
# pre-flight (via a free token count, not a failed generate call) for oversized diffs.
DEFAULT_MODEL = "claude-haiku-5-5"
ESCALATION_MODEL = "claude-opus-5-5"
HAIKU_CONTEXT_LIMIT = 200_000
HAIKU_SAFETY_MARGIN = 10_000  # headroom below the hard limit: max_tokens + counting slop

# Static across every call — cached (prompt caching) so repeated runs (retries, or
# reviewing multiple PRs in a session) don't repay the token cost of the rules text.
REVIEW_PROMPT_RULES = """\
You are a code reviewer for the berean-bible-bots project — a Biblical Hebrew/Greek/Aramaic \
grammar statistics and lesson generation tool.

Review the pull request diff below and check for violations of the project rules.
Be specific about file paths when flagging issues.

## Rules

1. **Three-format rule**: Scope is `data/lessons/<course>/ch<N>/exercises/<name>/` directories
   ONLY — book-content exercises tied to a lesson chapter. A NEW exercise directory must ship
   all three files from the start: `<name>.md`, `<name>.html`, and `<name>.pdf` — flag that as
   blocking. For an EXISTING exercise directory whose `.html`/`.md` is modified without a
   corresponding `.pdf` change: this is NOT blocking on its own — PDF generation for existing
   exercises is driven by an independent Python data structure (`src/berean_site/exercise_pdf/*.py`),
   not derived from the `.html`/`.md`, so content-only fixes legitimately don't require a same-PR
   PDF regen. Only flag it (as a warning, not blocking) if the PR description does not already
   name a tracking issue for the resulting drift. This rule does NOT apply to course reading
   resources under `data/courses/<course>/<instance>/common/` or `.../session-<N>/` (e.g. Psalm
   119 acrostic readings, sight-reading passages) — those are HTML-only by established project
   convention and must never be flagged under this rule.

2. **No transliterations**: Tables, lesson pages, and flashcard decks must never include
   a transliteration column or inline transliteration for Hebrew, Aramaic, or Greek text.

3. **RTL display**: In HTML exercises, a verse reference (e.g. "Gen 1:1") and Hebrew text
   must never share a text node (a run of text with no tag between them) — RTL bidi reordering
   renders the two in the wrong order in that case. Hebrew must have `direction:rtl;
   unicode-bidi:embed` on itself or an ancestor. This is NOT about visual/table layout: a verse
   number and Hebrew text in separate `<td>` cells of the same `<tr>` is the established,
   correct pattern used throughout this project (e.g. the Psalm 119 reading pages) — do not
   flag two cells in one row as "the same line." `scripts/site/validate_exercises.py`'s
   `verse-ref-hebrew-same-node` and `hebrew-no-rtl-wrapper` checks already verify both concerns
   precisely by parsing the actual DOM — their output is included below. Trust it completely;
   if a file has zero warnings from either check, do NOT flag an RTL/display issue for it
   yourself, regardless of how the markup looks in the raw diff text.

4. **Dropdown fields**: In HTML exercises, Stem, Conjugation, PGN (Person/Gender/Number),
   Yes/No, and Function fields must use `<select>` elements, not `<input type="text">`.
   `scripts/site/validate_exercises.py`'s `dropdown-required-fields` check already verifies this
   precisely (exact header-keyword matching) — its output is included below. Trust that
   output over your own reading of the diff: if a file has zero `dropdown-required-fields`
   warnings there, do NOT flag a dropdown-fields issue for it yourself, even if a column name
   (e.g. "Translation", "Weakness Effect", "Root") looks superficially Function-adjacent —
   the validator already excludes free-text-appropriate columns like Root/Translation/Notes.

5. **Answer row alignment**: Every `.answer-row td` must align cell-for-cell with table
   columns — no colspan shortcuts, no bunching all content into the first cell.
   `scripts/site/validate_exercises.py`'s `answer-row-alignment` and `answer-row-empty` checks
   already verify this precisely by parsing the actual DOM and counting `<td>` cells — its
   output is included below. Counting table cells by reading a large text diff is unreliable;
   trust the validator's output over your own cell-count reasoning. If a file has zero
   `answer-row-alignment` / `answer-row-empty` warnings in the validator output, do NOT flag
   an alignment issue for it yourself.

6. **Lesson structure**: New lesson directories must contain a `README.md` as the lesson.
   A separate `<topic>.md` lesson file alongside a `README.md` is not allowed.

7. **BBH name conventions**: Must use BBH spellings — Alef (not Aleph), Bet (not Beth),
   Het (not Chet), Tet (not Teth), Kaf (not Kaph), Samek (not Samekh), Qof (not Qoph),
   Taw (not Tav), Shewa (not Sheva), Pathach (not Patah), Hateph (not Hatef),
   Holem Waw (not Holem Vav). `scripts/site/validate_exercises.py`'s `bbh-spelling` check already
   scans `.html`/`.md` files for every wrong spelling listed above (plus case variants like
   lowercase "patach") — its output is included below. Trust it: if a file has zero
   `bbh-spelling` warnings, do NOT flag a naming-convention issue for it yourself. This check
   only covers Hebrew letter/vowel names specifically (not general prose or other languages),
   so still use your own judgment for anything outside that scope.

8. **No lint directives in output strings**: Never place `# noqa` or `# type: ignore`
   inside a string literal that gets written to a file or printed as output.

9. **Chapter accuracy (BBH Ch28+)**: If the diff adds or modifies a BBH lesson for
   chapters 28 and above, verify the chapter number matches its topic:
   Ch28=Hophal Strong, Ch29=Hophal Weak, Ch30=Piel Strong, Ch31=Piel Weak,
   Ch32=Pual Strong, Ch33=Pual Weak, Ch34=Hithpael Strong, Ch35=Hithpael Weak.

10. **Fabricated grammatical content**: Watch for invented terminology that has no basis in
    standard Hebrew/Aramaic/Greek grammar — e.g. a named semantic sub-category, function label,
    or morphological class that isn't attested in standard reference grammars (Pratico & Van
    Pelt for BBH, Mounce for BBG, the standard BBA text) and reads as plausible-sounding but
    made up. This is inherently a judgment call, not a mechanical check like rules 1-9 — you
    have no ground-truth reference to consult, only your own knowledge of the language, so
    false positives and false negatives are both expected. Flag anything you're genuinely
    unsure about at `"severity": "warning"` (never `"blocking"`) so a human reviews it rather
    than the PR being auto-rejected on a guess.
"""

# Varies per PR/commit, but is byte-identical across retries of the same commit (e.g. a
# billing-error retry, or re-running after fixing an unrelated script bug) — cached too, so
# same-commit retries are cheap even though cross-commit runs are always a fresh cache write.
REVIEW_PROMPT_PR = """\
## PR: {title}

{description}

## Diff

```
{diff}
```

## Automated validator output (ground truth for rules 3, 4, 5, and 7)

This is the actual output of `scripts/site/validate_exercises.py` run against this PR's checked-out
tree, filtered to files touched by this diff. It parses the real DOM and file text — trust it
completely for answer-row-alignment, answer-row-empty, dropdown-required-fields,
verse-ref-hebrew-same-node, hebrew-no-rtl-wrapper, and bbh-spelling. Do not re-derive any of
these six checks' conclusions yourself by reading the raw diff (counting cells, judging bidi
layout, or spot-checking spellings) — a file with zero warnings from the relevant check is
clean for that rule, full stop.

```
{validator_output}
```

## Response

Return ONLY valid JSON with this exact structure (no markdown fences, no other text):

{{
  "approved": true,
  "summary": "one-sentence overall verdict",
  "findings": [
    {{
      "rule": "name of the rule from the list above",
      "severity": "blocking",
      "file": "repo-relative path or null",
      "description": "specific description of the issue"
    }}
  ]
}}

Approve (`approved: true`) if there are zero blocking findings. Severity `warning` never
blocks approval. If the diff does not touch lesson or exercise content and has no violations,
approve it with an empty findings list.
"""


def _get_reviewer_token() -> str:
    script = Path(__file__).parent / "github_app_token.py"
    result = subprocess.run(
        [sys.executable, str(script), "--role", "reviewer"],
        capture_output=True, text=True, check=True,
    )
    return result.stdout.strip()


def _gh_headers(token: str, accept: str = "application/vnd.github+json") -> dict[str, str]:
    return {
        "Authorization": f"Bearer {token}",
        "Accept": accept,
        "X-GitHub-Api-Version": "2022-11-28",
    }


def _get_pr(pr_number: int, token: str) -> dict[str, Any]:
    resp = requests.get(
        f"{GITHUB_API}/repos/{REPO}/pulls/{pr_number}",
        headers=_gh_headers(token),
    )
    resp.raise_for_status()
    return resp.json()


def _get_diff(pr_number: int, token: str, pr: dict[str, Any] | None = None) -> str:
    """The PR's unified diff.

    GitHub answers 406 Not Acceptable for the diff media type once a PR exceeds
    its size limits (roughly 300 files or 20,000 lines; a notebook re-serialization
    gets there easily). In that case fall back to a local ``git diff`` between the
    PR's base and head commits, fetching them first so the result does not depend
    on what happens to be checked out.
    """
    resp = requests.get(
        f"{GITHUB_API}/repos/{REPO}/pulls/{pr_number}",
        headers=_gh_headers(token, accept="application/vnd.github.diff"),
    )
    if resp.status_code == 406 and pr is not None:
        base, head = pr["base"]["sha"], pr["head"]["sha"]
        print(f"  GitHub refused the diff (406: too large); using local git diff {base[:8]}...{head[:8]}")
        subprocess.run(["git", "fetch", "-q", "origin", base, head], check=True, cwd=_REPO_ROOT)
        result = subprocess.run(
            ["git", "diff", f"{base}...{head}"], capture_output=True, text=True, check=True, cwd=_REPO_ROOT,
        )
        return result.stdout
    resp.raise_for_status()
    return resp.text


def _post_status(sha: str, state: str, description: str,
                 pr_number: int, token: str) -> None:
    resp = requests.post(
        f"{GITHUB_API}/repos/{REPO}/statuses/{sha}",
        headers=_gh_headers(token),
        json={
            "state": state,
            "context": STATUS_CONTEXT,
            "description": description[:140],
            "target_url": f"https://github.com/{REPO}/pull/{pr_number}",
        },
    )
    resp.raise_for_status()


def _post_review(pr_number: int, body: str, event: str, token: str) -> None:
    resp = requests.post(
        f"{GITHUB_API}/repos/{REPO}/pulls/{pr_number}/reviews",
        headers=_gh_headers(token),
        json={"body": body, "event": event},
    )
    resp.raise_for_status()


def _count_prior_rejections(pr_number: int, token: str) -> int:
    """How many times bbb-reviewer-01 has already posted CHANGES_REQUESTED on this
    PR. GitHub is the source of truth — no separate counter to keep in sync.
    """
    resp = requests.get(
        f"{GITHUB_API}/repos/{REPO}/pulls/{pr_number}/reviews",
        headers=_gh_headers(token),
    )
    resp.raise_for_status()
    return sum(
        1 for r in resp.json()
        if r.get("user", {}).get("login") == REVIEWER_LOGIN
        and r.get("state") == "CHANGES_REQUESTED"
    )


def _post_issue_comment(pr_number: int, body: str, token: str) -> None:
    resp = requests.post(
        f"{GITHUB_API}/repos/{REPO}/issues/{pr_number}/comments",
        headers=_gh_headers(token),
        json={"body": body},
    )
    resp.raise_for_status()


_DIFF_PATH_RE = _re.compile(r"^diff --git a/(\S+) b/\S+", _re.MULTILINE)
_DIFF_FILE_BLOCK_RE = _re.compile(
    r"^diff --git a/(\S+) b/\S+.*?(?=^diff --git |\Z)", _re.MULTILINE | _re.DOTALL
)

# Paths that are tracked in git but are mechanically generated mirrors of source
# files already elsewhere in the same diff (see .gitignore's comment above the
# mkdocs_src/ block) — reviewing them adds no signal, only token cost.
_GENERATED_PATH_PREFIXES = ("mkdocs_src/courses/",)
_GENERATED_EXACT_PATHS = {"mkdocs_nav.yml"}
# Notebooks are JSON with embedded outputs (base64 images, serialized tables); their
# code is reviewable only through the module it calls, which is in src/ already.
_GENERATED_SUFFIXES = (".ipynb",)


def _is_generated_path(path: str) -> bool:
    return (path in _GENERATED_EXACT_PATHS or path.startswith(_GENERATED_PATH_PREFIXES)
            or path.endswith(_GENERATED_SUFFIXES))


def _filter_generated_files(diff: str) -> tuple[str, int, int]:
    """Drop diff blocks for generated/mirrored files (mkdocs_src/courses/,
    mkdocs_nav.yml) — they duplicate content already reviewable from their
    data/ source in the same diff. Returns (filtered_diff, files_dropped, chars_dropped).
    """
    kept: list[str] = []
    dropped_files = 0
    dropped_chars = 0
    last_end = 0
    for m in _DIFF_FILE_BLOCK_RE.finditer(diff):
        kept.append(diff[last_end:m.start()])  # anything between blocks (rare)
        block = m.group(0)
        path = m.group(1)
        if _is_generated_path(path):
            dropped_files += 1
            dropped_chars += len(block)
        else:
            kept.append(block)
        last_end = m.end()
    kept.append(diff[last_end:])
    return "".join(kept), dropped_files, dropped_chars


def _get_validator_output(diff: str) -> str:
    """Run validate_exercises.py against the local checked-out tree and filter its
    output to just the files touched by this diff, so the model gets precise,
    DOM-parsed ground truth for the alignment/dropdown checks instead of having to
    (unreliably) count HTML table cells itself in a large text diff.
    """
    paths = _DIFF_PATH_RE.findall(diff)
    if not paths:
        return "(no exercise files in this diff)"
    repo_root = Path(__file__).resolve().parents[2]
    result = subprocess.run(
        [sys.executable, str(repo_root / "scripts" / "site" / "validate_exercises.py")],
        capture_output=True, text=True, cwd=repo_root,
    )
    lines = (result.stdout + result.stderr).splitlines()
    relevant = [ln for ln in lines if any(p in ln for p in paths)]
    if not relevant:
        return "(validate_exercises.py reported no warnings or errors for any file in this diff)"
    return "\n".join(relevant)


_T = TypeVar("_T")


def _call_with_retries(fn: Callable[[], _T], label: str) -> _T:
    """Retry only transient Anthropic API errors (rate limits, momentary overload
    or connection issues), with exponential backoff, up to MAX_TRANSIENT_RETRIES
    attempts. Anything else (bad auth, billing lockout, malformed request) is
    raised immediately — retrying those wastes time on a guaranteed repeat failure.
    """
    for attempt in range(1, MAX_TRANSIENT_RETRIES + 1):
        try:
            return fn()
        except _RETRYABLE_ERRORS as exc:
            if attempt == MAX_TRANSIENT_RETRIES:
                raise SystemExit(
                    f"AI review's {label} call failed after {MAX_TRANSIENT_RETRIES} attempts "
                    f"({type(exc).__name__}: {exc}). This looks transient (rate limit/overload/"
                    "connection), but retries are exhausted — needs human intervention rather "
                    "than a further automated retry."
                ) from exc
            wait = 2 ** attempt
            print(f"  {label} call failed ({type(exc).__name__}), retrying in {wait}s "
                  f"(attempt {attempt}/{MAX_TRANSIENT_RETRIES})...")
            time.sleep(wait)
    raise AssertionError("unreachable")


def _run_ai_review(diff: str, title: str, description: str, model: str) -> dict[str, Any]:
    api_key = os.environ.get(API_KEY_ENV_VAR)
    if not api_key:
        raise SystemExit(
            f"{API_KEY_ENV_VAR} is not set. This script needs its own dedicated API key "
            f"(not ANTHROPIC_API_KEY — see module docstring for why) in your shell profile:\n"
            f'  export {API_KEY_ENV_VAR}="sk-ant-..."'
        )
    # Explicit api_key= bypasses the SDK's env-var/OAuth auto-discovery chain
    # entirely — this call's credentials no longer depend on ambient state.
    client = anthropic.Anthropic(api_key=api_key)
    diff, dropped_files, dropped_chars = _filter_generated_files(diff)
    if dropped_files:
        print(f"  Filtered: {dropped_files} generated file(s), {dropped_chars:,} chars"
              " (mkdocs_src/courses/, mkdocs_nav.yml — mirrors of source already in the diff)")
    truncated = diff[:MAX_DIFF_CHARS]
    if len(diff) > MAX_DIFF_CHARS:
        truncated += f"\n\n[Diff truncated — showing first {MAX_DIFF_CHARS:,} chars]"
    validator_output = _get_validator_output(diff)
    pr_block = REVIEW_PROMPT_PR.format(
        title=title,
        description=description or "(no description provided)",
        diff=truncated,
        validator_output=validator_output,
    )
    content: Any = [
        {"type": "text", "text": REVIEW_PROMPT_RULES,
         "cache_control": {"type": "ephemeral", "ttl": "1h"}},
        {"type": "text", "text": pr_block,
         "cache_control": {"type": "ephemeral", "ttl": "1h"}},
    ]
    messages: Any = [{"role": "user", "content": content}]

    # Pre-flight escalation: Haiku's 200K context window is smaller than Opus/Sonnet's,
    # and it fails hard (400 error) rather than truncating gracefully. Rather than try
    # Haiku and pay for a guaranteed failure on a large diff, count tokens first — the
    # count_tokens endpoint doesn't bill like a generate call — and escalate to Opus
    # before spending anything if it won't fit.
    if model.startswith("claude-haiku"):
        predicted = _call_with_retries(
            lambda: client.messages.count_tokens(model=model, messages=messages),
            "count_tokens",
        ).input_tokens
        if predicted + HAIKU_SAFETY_MARGIN > HAIKU_CONTEXT_LIMIT:
            print(f"  Diff too large for {model} ({predicted:,} tokens > "
                  f"{HAIKU_CONTEXT_LIMIT - HAIKU_SAFETY_MARGIN:,} safe limit) — "
                  f"escalating to {ESCALATION_MODEL} before making any billed call.")
            model = ESCALATION_MODEL

    # Two cache breakpoints: the rules block is identical on every call (any PR, any run) so
    # it's always a cache hit after the first; the PR block is only a cache hit when this
    # exact commit's diff is re-reviewed (retries), but still worth marking — a retry after
    # a transient error (billing, a script bug) re-sends the same ~200K-token diff otherwise.
    # 1h TTL (not the 5m default): our own retry cycles this session — waiting on CI, reading
    # findings, fixing and re-pushing — routinely ran longer than 5 minutes, so the default
    # ephemeral cache was expiring before the next retry and silently eating the full cost again.
    message = _call_with_retries(
        lambda: client.messages.create(
            model=model,
            max_tokens=8192,
            output_config={"effort": "low"},
            messages=messages,
        ),
        "messages.create",
    )
    usage = message.usage
    cache_read = getattr(usage, "cache_read_input_tokens", 0) or 0
    cache_created = getattr(usage, "cache_creation_input_tokens", 0) or 0
    print(
        f"  Tokens: {usage.input_tokens:,} input, {usage.output_tokens:,} output"
        f" ({cache_read:,} cache read, {cache_created:,} cache written)"
    )

    text_blocks = [b for b in message.content if b.type == "text"]
    if not text_blocks:
        block_types = [b.type for b in message.content]
        raise SystemExit(
            f"AI review returned no text content (stop_reason={message.stop_reason!r}, "
            f"content block types={block_types!r}, output_tokens={message.usage.output_tokens}). "
            "This previously happened silently (defaulting to an empty {} result, which reads "
            "as a bogus 'REJECTED, 0 findings' review) when the model spent its whole max_tokens "
            "budget on extended thinking with none left for the actual response."
        )
    content = text_blocks[0].text
    # Strip markdown code fences if the model wrapped the JSON
    content = _re.sub(r"^```(?:json)?\s*", "", content.strip())
    content = _re.sub(r"\s*```$", "", content)
    try:
        return json.loads(content)
    except json.JSONDecodeError as exc:
        if message.stop_reason == "max_tokens":
            raise SystemExit(
                f"AI review response was truncated (hit max_tokens={message.usage.output_tokens} "
                "output tokens) before the JSON could be closed. Increase max_tokens in "
                "_run_ai_review() or shrink the diff."
            ) from exc
        raise


def _build_review_body(result: dict[str, Any], model: str) -> str:
    approved = result.get("approved", False)
    summary = result.get("summary", "Review complete.")
    findings = result.get("findings", [])
    blocking = [f for f in findings if f.get("severity") == "blocking"]
    warnings = [f for f in findings if f.get("severity") != "blocking"]

    lines = [
        f"## AI Code Review ({model})\n",
        f"**{summary}**\n",
    ]
    if blocking:
        lines.append("\n### Blocking Issues\n")
        for f in blocking:
            ref = f" (`{f['file']}`)" if f.get("file") else ""
            lines.append(f"- **{f['rule']}**{ref}: {f['description']}")
    if warnings:
        lines.append("\n### Warnings\n")
        for f in warnings:
            ref = f" (`{f['file']}`)" if f.get("file") else ""
            lines.append(f"- **{f['rule']}**{ref}: {f['description']}")
    if not findings:
        lines.append("\nNo issues found.")
    if not approved and not blocking:
        lines.append("\n_Note: review rejected despite no blocking findings — check summary._")
    return "\n".join(lines)


def main() -> None:
    parser = argparse.ArgumentParser(description="AI code review for a GitHub PR.")
    parser.add_argument("--pr", type=int, required=True, help="PR number to review")
    parser.add_argument("--model", default=DEFAULT_MODEL,
                        help=f"Anthropic model (default: {DEFAULT_MODEL})")
    args = parser.parse_args()

    print(f"Fetching PR #{args.pr}...")
    token = _get_reviewer_token()
    pr = _get_pr(args.pr, token)
    head_sha: str = pr["head"]["sha"]
    title: str = pr["title"]
    description: str = pr.get("body") or ""

    print(f"  Title : {title}")
    print(f"  SHA   : {head_sha[:8]}")

    prior_rejections = _count_prior_rejections(args.pr, token)
    if prior_rejections >= MAX_CONTENT_REJECTIONS:
        message = (
            f"AI review has already requested changes {prior_rejections} time(s) on this PR. "
            f"Stopping after {MAX_CONTENT_REJECTIONS} — further automated review attempts are "
            "unlikely to resolve this and just spend API calls. **This PR needs a human to "
            "look at it directly** rather than another automated fix-and-rerun cycle."
        )
        print(f"  {message}")
        print("Posting comment (skipping AI review call)...")
        _post_issue_comment(args.pr, f"## AI Code Review\n\n{message}", token)
        print("Posting commit status...")
        _post_status(head_sha, "failure",
                     f"{prior_rejections} rejections — human review required", args.pr, token)
        print("Done.")
        sys.exit(2)

    diff = _get_diff(args.pr, token, pr)
    print(f"  Diff  : {len(diff):,} chars")

    print(f"Running AI review ({args.model})...")
    try:
        result = _run_ai_review(diff, title, description, args.model)
    except SystemExit as exc:
        # _run_ai_review (or _call_with_retries within it) raises SystemExit for
        # failures the script itself can't resolve — exhausted transient retries,
        # a truncated/unparseable model response, etc. Distinct from a normal
        # content rejection: post an "error" status, not "failure", so it's
        # visibly a different situation (needs a human to check what went wrong,
        # not another automated fix-and-rerun cycle).
        error_msg = str(exc)
        print(f"  AI review could not complete: {error_msg}")
        print("Posting commit status (error)...")
        _post_status(head_sha, "error", error_msg, args.pr, token)
        print("Done.")
        sys.exit(3)

    approved: bool = result.get("approved", False)
    summary: str = result.get("summary", "Review complete.")
    findings: list[dict[str, Any]] = result.get("findings", [])
    blocking_count = sum(1 for f in findings if f.get("severity") == "blocking")

    print(f"  Result   : {'APPROVED' if approved else 'REJECTED'}")
    print(f"  Summary  : {summary}")
    print(f"  Findings : {len(findings)} total, {blocking_count} blocking")

    review_body = _build_review_body(result, args.model)
    event = "APPROVE" if approved else "REQUEST_CHANGES"
    state = "success" if approved else "failure"

    print("Posting PR review...")
    _post_review(args.pr, review_body, event, token)

    print("Posting commit status...")
    _post_status(head_sha, state, summary, args.pr, token)

    print("Done.")
    sys.exit(0 if approved else 1)


if __name__ == "__main__":
    main()
