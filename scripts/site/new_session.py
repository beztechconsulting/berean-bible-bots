#!/usr/bin/env python3
"""Scaffold a new session directory with a pre-filled session.yml.

Usage:
    python scripts/site/new_session.py <course-id> \\
        --date YYYY-MM-DD --focus "Session topic" \\
        [--session N] [--chapter N] [--instructor "Name"] [--kind syntax]

Arguments:
    course-id    Course identifier, e.g. bbh-2026.1 or bbh-2024.1.

Options:
    --date       Session date in YYYY-MM-DD format (required).
    --focus      Short description shown in the course session table (required).
    --session    Explicit session number. If omitted, uses the next number
                 after the highest existing session directory.
    --chapter    Textbook chapter number for this session (omit for
                 intro/review sessions with no primary chapter).
    --instructor Lead teacher name (omit to leave blank).
    --kind       Session kind. "lesson" (default) is the BBH/BBG/BBA pattern;
                 "syntax" pre-fills the reading/translation, topics:, tools: and
                 homework: blocks used by the syntax course (bhs-*).

The script creates:
    data/courses/<group>/<course-id>/session-NN/session.yml

and prints the path of the created file.  It refuses to overwrite an
existing session directory.

Examples:
    # Next sequential session, no chapter:
    python scripts/site/new_session.py bbh-2026.1 \\
        --date 2026-09-17 --focus "Review — BBH Ch4–5"

    # Explicit session number with chapter and instructor:
    python scripts/site/new_session.py bbh-2026.1 \\
        --date 2026-10-01 --focus "Hebrew Nouns" --session 7 \\
        --chapter 4 --instructor "Preston Brown"
"""

from __future__ import annotations

import argparse
import sys
from datetime import datetime
from pathlib import Path

_REPO = Path(__file__).resolve().parents[2]
_COURSES_DIR = _REPO / "data" / "courses"

_SESSION_YML_TEMPLATE = """\
# Session schema
#
# date:     YYYY-MM-DD
# focus:    short description shown in the course session table
# chapter:  textbook chapter number (integer), validated against the textbook's
#           chapter count. Omit for review/intro sessions with no primary chapter.
# material: (syntax course) the part of the textbook this session covers, e.g.
#           "§3.1–6" or "Guided Lesson א, §1". Rendered with the chapter as
#           **Textbook:** GDBH Ch3 — The Verbal System, §3.1–6
# vocabulary: (syntax course) e.g. "Word Lists 20–22"; rendered as **Vocabulary:**
#
# agenda:   ordered list of session agenda items
#   - title:    item label (required)
#     url:      optional link (internal path or external URL)
#     duration: optional time allotment rendered as a parenthetical, e.g. "15 min"
#               If present, "(15 min)" is appended to the agenda line.
#               If absent, nothing is added — not even the parentheses.
#
# lesson:   optional lesson linked in the agenda (auto-appended after explicit agenda items,
#           before reading items)
#   name:     display label for the agenda link (required if lesson is set)
#   url:      path or URL to the lesson page (required if lesson is set)
#   duration: optional time allotment, e.g. "45 min" — rendered as "(45 min)" on the agenda line
#
# sections: freeform content blocks, each rendered as ## Heading + markdown body
#   - heading: section title
#     content: inline markdown text (use | for multi-line)
#     file:    .md filename in this session directory (e.g. "background.md")
#
# instructor: name of the lead teacher for this session (optional, omit if blank)
# recording:  URL to the session recording (optional, omit or leave blank if unavailable)
# notes:      plain-text instructor notes (not rendered on the page when blank)
#
# reading:  progressive reading exercise(s) for this session (rendered as ## Reading)
#   Each entry:
#   - name:        short label shown as the subsection heading and in the agenda (required)
#     description: goals or instructions for this reading activity (required)
#     passage:     Scripture reference displayed on the session page (required)
#     file:        HTML filename in this session directory (required)
#     duration:    optional time allotment, e.g. "15 min" — rendered as "(15 min)" on the agenda line
#   NOTE: the agenda entry "Reading: <name>" auto-links to the reading file via section_urls.
#   Write it explicitly in agenda: to control its position; omit it to have it
#   auto-appended at the end of the agenda.
#
# exercises: session exercises (generates exercises.md listing + per-exercise index pages,
#            identical to the lesson exercise pattern at /lessons/hebrew/chN/exercises/).
#   Each entry:
#   - name: display title for the exercise (required)
#     slug: subdirectory name under exercises/ in this session directory (required)
#     desc: one-sentence description shown in the exercises listing table (required)
#   Exercise files (.html, .pdf, .md) are copied from exercises/<slug>/ automatically.
#   Add "Exercises" to agenda: (no url needed) — it auto-links to exercises.md.
#   Do NOT list individual exercises under files: — use exercises: instead.
#
# topics:   syntax topics covered this session (syntax course; rendered as ## Syntax Topics)
#   - name:        topic label (required)
#     description: one line on what is covered (optional)
#     url:         optional link to a reference page (features.md section, lesson, notebook)
#
# tools:    analysis tools used in class (syntax course; rendered as ## Analysis Tools)
#   - name:        tool label, e.g. "/verbal-syntax chains" or "Verbal Syntax notebook" (required)
#     url:         site path or URL to the notebook, command doc or feature section (required)
#     description: what the tool is used for in this session (optional)
#
# homework: optional list of assignments rendered as ## Homework (bulleted list below the Agenda).
#           Each item is free text and may include Markdown links, e.g.:
#             - "Read BBH Chapter 1"
#             - "Review vocabulary at [Quizlet](https://quizlet.com/...)"
#           Omit the key entirely if there is no homework for this session.
#
# files:    non-exercise downloadable resources (rendered as ## Downloads)
#   - name: display label for the link (required)
#     file: filename in this session directory (e.g. "handout.pdf")
#
# NOTE: session_groups is a COURSE-level key defined in course.yml, not in
# session.yml. It divides the session table on the course overview page into
# labeled sub-sections. Each entry has:
#   - heading: section title
#     from:    first session number (inclusive)
#     to:      last session number (inclusive)

date: "{date}"
focus: "{focus}"{chapter_line}{instructor_line}
{body}
notes: ""
"""

_LESSON_BODY = """
agenda:
sections:
"""

_SYNTAX_BODY = """
# Textbook coverage for the session (see docs/curriculum/gdbh.md for the plan)
material: ""
vocabulary: ""

agenda:
  - title: "Follow-up Q&A"
    duration: "10 min"

# Generate the reading page with:
#   python scripts/site/build_reading_page.py <course-id> <session N> "<Book C:V-V>"
reading:
  - name: ""
    description: "Read aloud, parse each verb, identify the clauses, then translate."
    passage: ""
    file: ""
    duration: "40 min"

topics:
  - name: ""
    description: ""

tools:
  - name: ""
    url: ""
    description: ""

sections:

homework:
"""


def _is_course_dir(path: Path) -> bool:
    return path.is_dir() and (
        (path / "course.yml").exists() or (path / "instance.yml").exists()
    )


def _find_course_dir(course_id: str) -> Path:
    """Return the course directory for course_id, searching all group dirs."""
    for entry in sorted(_COURSES_DIR.iterdir()):
        if not entry.is_dir():
            continue
        # Direct course dir (ungrouped)
        if entry.name == course_id and _is_course_dir(entry):
            return entry
        # Group dir — search one level deeper
        candidate = entry / course_id
        if _is_course_dir(candidate):
            return candidate
    raise SystemExit(
        f"ERROR: course {course_id!r} not found under {_COURSES_DIR}.\n"
        f"Available courses: {_list_course_ids()}"
    )


def _list_course_ids() -> str:
    ids = []
    for entry in sorted(_COURSES_DIR.iterdir()):
        if not entry.is_dir():
            continue
        if _is_course_dir(entry):
            ids.append(entry.name)
        else:
            for sub in sorted(entry.iterdir()):
                if _is_course_dir(sub):
                    ids.append(sub.name)
    return ", ".join(ids) if ids else "(none found)"


def _next_session_number(course_dir: Path) -> int:
    """Derive the next session number from existing session-NN directories."""
    nums = []
    for d in course_dir.iterdir():
        if d.is_dir() and d.name.startswith("session-"):
            try:
                nums.append(int(d.name.split("-", 1)[1]))
            except (IndexError, ValueError):
                pass
    return max(nums, default=0) + 1


def render_session_yml(
    date: str,
    focus: str,
    chapter: int | None = None,
    instructor: str | None = None,
    kind: str = "lesson",
) -> str:
    """Return the session.yml text for a new session of the given kind."""
    chapter_line = f"\nchapter: {chapter}" if chapter is not None else ""
    instructor_line = f"\ninstructor: \"{instructor}\"" if instructor else ""
    body = _SYNTAX_BODY if kind == "syntax" else _LESSON_BODY
    return _SESSION_YML_TEMPLATE.format(
        date=date,
        focus=focus,
        chapter_line=chapter_line,
        instructor_line=instructor_line,
        body=body,
    )


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Scaffold a new session.yml in the given course.",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=__doc__,
    )
    parser.add_argument("course_id", metavar="course-id",
                        help="Course ID, e.g. bbh-2026.1")
    parser.add_argument("--date", required=True,
                        help="Session date (YYYY-MM-DD)")
    parser.add_argument("--focus", required=True,
                        help="Short session description")
    parser.add_argument("--session", type=int, default=None,
                        help="Explicit session number (default: next sequential)")
    parser.add_argument("--chapter", type=int, default=None,
                        help="Textbook chapter number (omit for review/intro sessions)")
    parser.add_argument("--instructor", default=None,
                        help="Lead teacher name")
    parser.add_argument("--kind", choices=("lesson", "syntax"), default="lesson",
                        help="Session kind: lesson (default) or syntax")
    args = parser.parse_args()

    # Validate date format
    try:
        datetime.strptime(args.date, "%Y-%m-%d")
    except ValueError:
        print(f"ERROR: --date must be YYYY-MM-DD, got {args.date!r}", file=sys.stderr)
        return 1

    course_dir = _find_course_dir(args.course_id)

    session_num = args.session if args.session is not None else _next_session_number(course_dir)
    session_dir_name = f"session-{session_num:02d}"
    session_dir = course_dir / session_dir_name

    if session_dir.exists():
        print(f"ERROR: {session_dir} already exists. "
              f"Use --session N to specify a different number.", file=sys.stderr)
        return 1

    content = render_session_yml(
        date=args.date,
        focus=args.focus,
        chapter=args.chapter,
        instructor=args.instructor,
        kind=args.kind,
    )

    session_dir.mkdir(parents=True)
    yml_path = session_dir / "session.yml"
    yml_path.write_text(content, encoding="utf-8")

    print(f"Created: {yml_path.relative_to(_REPO)}")
    print(f"  Course:  {args.course_id}  ({course_dir.relative_to(_REPO)})")
    print(f"  Session: {session_dir_name}  (number {session_num})")
    print(f"  Date:    {args.date}")
    print(f"  Focus:   {args.focus}")
    if args.chapter:
        print(f"  Chapter: {args.chapter}")
    if args.instructor:
        print(f"  Instructor: {args.instructor}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
