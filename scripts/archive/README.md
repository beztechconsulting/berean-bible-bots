# scripts/archive/

One-off scripts that were run once against the repository and are kept only as a
record of what was done (issue #725). They are excluded from coverage in `setup.cfg`,
still linted and type-checked, and not expected to run again: the content they
transformed has since moved on.

| Script | What it did |
|---|---|
| `convert_inputs_to_selects.py` | converted free-text exercise inputs to `<select>` dropdowns |
| `fix_bbh_spelling.py` | normalised BBH letter and vowel names to Pratico & Van Pelt spellings |
| `fix_collapsed_html_answers.py` | repaired answer rows whose cells had been bunched with colspan |
| `fix_rtl_wrappers.py` | wrapped Hebrew cells with RTL direction attributes |
| `migrate_lessons_phase2.py`, `migrate_lessons_phase5.py` | lesson layout migrations |
| `remove_readme_files_sections.py` | removed the "Files" sections from lesson READMEs |
| `generate_ch29_morphology_deck.py` | generated the BBH chapter 29 morphology deck |
| `build_session05_review_pdfs.py`, `build_session136_review_pdfs.py` | review PDFs for two specific sessions |

If one of these is needed again, move it back to `site/` or `toolkit/` and give it a test.
