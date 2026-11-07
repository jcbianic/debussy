#!/usr/bin/env python3
"""copy_lexicon — the strict lexicon outside the app (grill 1.4.0 q8 A): words
that never describe the relevé in release notes, landings or ads.

The list is core/etc/copy-lexicon.json (Marketing's; its "_doc" says each
field). scan(text) gives every hit as (line, matched word), a pattern only
counting between letter boundaries: no letter right before nor after, so a
hyphen is a boundary (« text-authenticity » hits) and « vérifié » never
matches « vérifie » nor « vérifier ». in_scope(path) is the part of the
product's tree the Livraison check reads (guildery.service._gh_facts).

    python3 bin/lib/copy_lexicon.py <file>…
prints file:line:word for each hit, for drafts no repository holds (ads).
Exit: 0 none, 1 a hit, 2 usage or an unreadable file.
"""
import json
import re
import sys
import unicodedata
from pathlib import Path

LEXICON = "core/etc/copy-lexicon.json"   # from the home; a string, not a Path (tests/support.py tmp_home)
LETTER = r"[^\W\d_]"


def load(path: Path | None = None) -> dict:
    """The lexicon as written, read at each call: Marketing edits it live."""
    return json.loads((path or next((p for p in Path(__file__).resolve().parents if (p / "guildery.conf").is_file()), Path(__file__).resolve().parents[2]) / LEXICON).read_text(encoding="utf-8"))


def compiled(lex: dict) -> re.Pattern:
    """One alternation of every term's pattern, between letter boundaries."""
    alts = "|".join(f"(?:{t['pattern']})" for t in lex["terms"])
    return re.compile(f"(?<!{LETTER})(?:{alts})(?!{LETTER})", re.IGNORECASE)


def scan(text: str, lex: dict | None = None) -> list[tuple[int, str]]:
    """Every hit of the lexicon in `text`: (1-based line, the word as written)."""
    rx = compiled(lex or load())
    return [(n, m[0]) for n, line in enumerate(unicodedata.normalize("NFC", text).splitlines(), 1)
            for m in rx.finditer(line)]


def _glob(prefix: str) -> re.Pattern:
    return re.compile(re.escape(prefix).replace(r"\*", "[^/]*"))


def in_scope(path: str, lex: dict | None = None) -> bool:
    """`path` (from the product's root) is copy the Livraison check reads."""
    scope = (lex or load())["scope"]
    hit = lambda key: any(_glob(p).match(path) for p in scope.get(key) or [])   # noqa: E731
    return hit("paths") and not hit("exclude")


def main(argv: list[str]) -> int:
    if not argv or argv[0] in ("-h", "--help"):
        print("usage: python3 bin/lib/copy_lexicon.py <file>…  (file:line:word per hit; exit 1 on a hit)", file=sys.stderr)
        return 2
    lex, found, code = load(), False, 0
    for f in argv:
        try:
            text = Path(f).read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError) as e:
            print(f"{f}: {e}", file=sys.stderr)
            code = 2
            continue
        for line, word in scan(text, lex):
            print(f"{f}:{line}:{word}")
            found = True
    return code or (1 if found else 0)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
