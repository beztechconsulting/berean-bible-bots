# Verse Map (English ↔ Hebrew ↔ Greek numbering)

Convert a reference between the three verse-numbering traditions used by the
data: English/KJV (the `words` table, Logos default), Hebrew/MT (MACULA,
Accordance HMT) and Greek/LXX (Rahlfs). Also shows what numbering the LXX
edition follows in a book, and the verses present in only one text.

**Usage:**
- `/verse-map <book> <chapter>:<verse> [eng|heb|grk]` — convert from the given tradition (default `eng`)
- `/verse-map <book> profile` — per chapter: how the LXX verses were matched (TVTMS table / same numbering / text search / none)
- `/verse-map <book> only` — MT-only and LXX-only verses of the book

**Examples:**
- `/verse-map Psa 51:1`        → MT 51:3, LXX 50:3
- `/verse-map Jer 25:20`       → LXX 32:6
- `/verse-map Jol 3:1`         → MT 4:1
- `/verse-map Psa 9:22 grk`    → English 10:1
- `/verse-map Pro profile`     — shows LXX Proverbs 25–29 renumbered 32–36
- `/verse-map 1Sa only`

---

```python
import sys
sys.path.insert(0, 'src')
from bible_grammar.core import versification as V
from bible_grammar.core import verse_map as M

args = "$ARGUMENTS".strip().split()
if len(args) < 2:
    print("Usage: /verse-map <book> <ch>:<v> [eng|heb|grk] | <book> profile | <book> only")
else:
    book, what = args[0], args[1]
    if what.lower() == 'profile':
        print(M.numbering_profile(book).to_string(index=False))
    elif what.lower() == 'only':
        print(f"MT verses with no LXX counterpart in {book}:")
        print(M.mt_only_verses(book).to_string(index=False))
        print(f"\nLXX verses with no MT counterpart in {book}:")
        print(M.lxx_only_verses(book).to_string(index=False))
    else:
        src = args[2].lower() if len(args) > 2 else 'eng'
        ch, v = (int(x) for x in what.split(':'))
        names = {'eng': 'English/KJV', 'heb': 'Hebrew/MT', 'grk': 'Greek/LXX'}
        print(f"{book} {ch}:{v} ({names[src]})")
        for dst in ('eng', 'heb', 'grk'):
            if dst == src:
                continue
            refs = V.convert(book, ch, v, src, dst)
            print(f"  {names[dst]:<11}: " + (", ".join(f"{c}:{x}" for c, x in refs) or "— (no verse)"))
        if src != 'grk':
            heb = V.convert(book, ch, v, src, 'heb')
            lxx = [t for c, x in heb for t in M.heb_to_lxx(book, c, x)]
            print("  LXX table  : " + (", ".join(f"{b} {c}:{x}" for b, c, x in lxx) or "— (no verse)"))
```
