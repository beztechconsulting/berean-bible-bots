# LXX–MT Divergence (Pluses and Minuses)

Where does the Septuagint diverge from the Masoretic Text? Lists MT verses with no
LXX counterpart (minuses), LXX verses with no MT counterpart (pluses), per-chapter
word-level divergence rates, and the least-matching verses. Verse numbering between
the Hebrew, English and Greek traditions is reconciled automatically.

**Usage:** `/lxx-divergence <book> [chapter] [verse] [Th]`

- `book`      — canonical code (`Jer`, `1Sa`, `Psa`, `Dan`, …)
- `chapter`   — optional, English (KJV) numbering; report for one chapter
- `verse`     — optional, with chapter: token-by-token view of one verse
- `Th`        — for Daniel, use Theodotion instead of the Old Greek

**Examples:**
- `/lxx-divergence Jer`          — the famous MT pluses (8:11–12, 10:6–8, 17:1–4, 33:14–26, 39:4–13, 51:44–49, 52:28–30)
- `/lxx-divergence 1Sa 17`       — the shorter LXX David and Goliath (17:12–31, 41, 50, 55–58)
- `/lxx-divergence Psa 51 1`     — one verse, every Hebrew word with its Greek
- `/lxx-divergence Dan 3 Th`     — Daniel 3 against Theodotion

**Output includes:**
- MT-only verses (English and MT references) and LXX-only verses
- Per-chapter table: content words, unmatched Hebrew words (%), unmatched Greek words (%)
- Lowest-overlap verses with the unmatched words on each side
- Chart PNG saved to `output/charts/both/lxx/`

Word-level figures are upper bounds (MACULA does not align every token); the
verse-level lists are reliable. Use the verse view to confirm before quoting.

---

```python
import sys
sys.path.insert(0, 'src')
from bible_grammar.intertextuality.lxx_divergence import (
    print_divergence, print_verse_detail, divergence_chart,
)

args = "$ARGUMENTS".strip().split()
if not args:
    print("Usage: /lxx-divergence <book> [chapter] [verse] [Th]")
else:
    daniel = 'Th' if any(a.lower() in ('th', 'theodotion') for a in args) else 'OG'
    nums = [a for a in args[1:] if a.isdigit()]
    book = args[0]
    if len(nums) >= 2:
        print_verse_detail(book, int(nums[0]), int(nums[1]), daniel=daniel)
    else:
        chapter = int(nums[0]) if nums else None
        print_divergence(book, chapter, daniel=daniel)
        if chapter is None:
            out = divergence_chart(book, daniel=daniel)
            if out:
                print(f"Chart saved to {out}")
```
