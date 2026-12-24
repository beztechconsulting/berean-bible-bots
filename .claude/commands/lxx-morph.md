# LXX Form Map (Hebrew ↔ Greek Verb Morphology)

How do Hebrew verb forms map to Greek verb forms in the Septuagint, and back?
Built from MACULA's word alignment joined to the LXX parse of each Greek form.

**Usage:**
- `/lxx-morph <hebrew-form> [stem] [book|group]` — Hebrew → Greek
- `/lxx-morph greek <tense> [voice] [mood] [book|group]` — Greek → Hebrew
- `/lxx-morph matrix [book|group]` — full Hebrew-form × Greek-form table (row %) + heatmap
- `/lxx-morph verb <Strong's or lemma> [hebrew-form]` — one verb's renderings

Hebrew forms: `qatal`, `yiqtol`, `wayyiqtol`, `weqatal`, `imperative`, `jussive`,
`cohortative`, `participle active`, `participle passive`, `infinitive construct`,
`infinitive absolute`. Stems: `qal`, `niphal`, `piel`, `pual`, `hiphil`, `hophal`, `hithpael`.
Greek: `aorist`/`present`/`future`/`imperfect`/`perfect`/`pluperfect`;
`active`/`middle`/`passive`; `indicative`/`subjunctive`/`optative`/`imperative`/`infinitive`/`participle`.
Groups: `torah`, `prophets`, `writings`.

**Examples:**
- `/lxx-morph infinitive absolute` — cognate dative noun 20%, present participle 16%, finite verb …
- `/lxx-morph yiqtol torah` — future 46%, aorist subjunctive 11%, present …
- `/lxx-morph participle active niphal` — adjectives and perfect middle participles
- `/lxx-morph greek aorist active subjunctive` — yiqtol 58%, weqatal 11%, jussive 9% …
- `/lxx-morph greek perfect participle` — which Hebrew forms become Greek perfect participles
- `/lxx-morph verb ידע yiqtol` — how the LXX renders the yiqtol of יָדַע
- `/lxx-morph matrix prophets`

---

```python
import sys
sys.path.insert(0, 'src')
from bible_grammar.intertextuality.lxx_morph_map import (
    print_hebrew_to_greek, print_greek_to_hebrew, print_morph_matrix, morph_heatmap, examples,
)
from bible_grammar import resolve_strongs
from bible_grammar.core.reference import all_book_ids

_FORMS = ['qatal', 'yiqtol', 'wayyiqtol', 'weqatal', 'imperative', 'jussive', 'cohortative',
          'participle active', 'participle passive', 'infinitive construct', 'infinitive absolute']
_STEMS = {'qal', 'niphal', 'piel', 'pual', 'hiphil', 'hophal', 'hithpael'}
_GROUPS = {'torah', 'pentateuch', 'prophets', 'writings'}
_TENSES = {'aorist', 'present', 'future', 'imperfect', 'perfect', 'pluperfect'}
_VOICES = {'active', 'middle', 'passive'}
_MOODS = {'indicative', 'subjunctive', 'optative', 'imperative', 'infinitive', 'participle'}
_BOOKS = set(all_book_ids('OT'))

raw = "$ARGUMENTS".strip()
low = raw.lower()


def _scope(tokens):
    book = next((t for t in tokens if t in _BOOKS), None)
    group = next((t for t in tokens if t.lower() in _GROUPS), None)
    return book, group


if not raw:
    print("Usage: /lxx-morph <hebrew-form> [stem] [book|group] | greek <tense> [voice] [mood] | matrix | verb <lemma>")
elif low.startswith('matrix'):
    book, group = _scope(raw.split()[1:])
    print_morph_matrix(book=book, book_group=group)
    out = morph_heatmap(book=book, book_group=group)
    if out:
        print(f"Heatmap saved to {out}")
elif low.startswith('greek'):
    toks = raw.split()[1:]
    tense = next((t.capitalize() for t in toks if t.lower() in _TENSES), None)
    voice = next((t.capitalize() for t in toks if t.lower() in _VOICES), None)
    mood = next((t.capitalize() for t in toks if t.lower() in _MOODS), None)
    book, group = _scope(toks)
    print_greek_to_hebrew(tense, voice, mood, book=book, book_group=group, with_stem=True)
elif low.startswith('verb'):
    toks = raw.split()[1:]
    term = toks[0] if toks else ''
    strongs = resolve_strongs(term) or term
    form = next((f for f in _FORMS if f in ' '.join(toks[1:]).lower()), None)
    print_hebrew_to_greek(form, strong_h=strongs)
    print(examples(form, strong_h=strongs, n=12).to_string(index=False))
else:
    form = next((f for f in _FORMS if f in low), None)
    stem = next((t for t in low.split() if t in _STEMS), None)
    book, group = _scope(raw.split())
    print_hebrew_to_greek(form, stem, book=book, book_group=group)
```
