"""berean_site — the teaching-website half of Berean Bible Bots.

Everything here produces or validates course content for the MkDocs site:
exercise PDFs, lesson and course pages, decks, student packs. It depends on
``bible_grammar`` (the analysis toolkit) only where a page surfaces an analysis
result, never the other way round. See issue #725 for the split and
docs/policies/index.md for where each kind of file lives.
"""
