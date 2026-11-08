"""speakable: a message as it is read aloud (the Voix extension), no I/O.

    speakable(md, lexicon)   the message's markdown as sentences Piper can read
    pronounce(text, lexicon) the words Piper misreads, said as the lexicon says
    lexicon_of(text)         the lexicon file (`word<TAB>what to say`, `#` a comment) as a dict
"""
from __future__ import annotations

import re
import unicodedata
from typing import Mapping


def lexicon_of(text: str) -> dict[str, str]:
    """`word<TAB>what to say` per line, `#` a comment; a line without a tab or a word is skipped."""
    lex = {}
    for line in text.splitlines():
        word, tab, say = line.partition("\t")
        if tab and word.strip() and not word.startswith("#"):
            lex[word.strip()] = say.strip()
    return lex


def speakable(md: str, lexicon: Mapping[str, str] | None = None) -> str:
    """Code blocks, images, URLs, HTML tags, emoji and markup dropped, links read as their text; each heading, list item or
    table row a sentence of its own, so Piper pauses; the words Piper misreads said as the lexicon says (pronounce)."""
    t = re.sub(r"\n*📎 Pièces jointes[^\n]*(\n- .*)*$", "", md)   # the attachments' list, hidden by the page too
    t = re.sub(r"```.*?(```|\Z)", "\n", t, flags=re.S)
    t = re.sub(r"!\[[^\]]*\]\([^)]*\)", "", t)
    t = re.sub(r"\[([^\]]+)\]\([^)]*\)", r"\1", t)
    t = re.sub(r"<https?://[^>]*>|https?://\S+|</?[a-zA-Z][^>]*>", "", t)
    out = []
    for line in t.splitlines():
        s = line.strip()
        if re.fullmatch(r"[-*_=|:\s]*", s):   # blank, rule, table separator
            continue
        s = re.sub(r"^(#{1,6}\s+|>\s*|[-*+]\s+(\[[ xX]\]\s+)?|\d+[.)]\s+)+", "", s)   # heading, quote, list item
        if s.startswith("|"):
            s = ", ".join(c.strip() for c in s.strip("|").split("|") if c.strip())
        s = re.sub(r"`([^`]*)`", r"\1", s).replace("**", "").replace("__", "").replace("~~", "").replace("*", "")
        s = re.sub(r"(?<!\w)_([^_]+)_(?!\w)", r"\1", s)
        s = " ".join("".join(c for c in s if unicodedata.category(c) != "So" and c not in "️‍").split())
        if s:
            out.append(s if s[-1] in ".!?…:;," else s + ".")
    return pronounce(" ".join(out), lexicon or {})


def pronounce(text: str, lexicon: Mapping[str, str]) -> str:
    """Each word of the lexicon (whole word, case-sensitive) replaced by what to say, then any other acronym of 2 to 3 capitals
    spelled letter by letter, its plural s silent, a number stuck to it kept (PR2, GA4): espeak-ng expands « PR » to
    « professeur », « P R » is « pé ère ». Only the text read aloud: never the message shown or logged."""
    words = "".join(re.escape(w) + "|" for w in sorted(lexicon, key=len, reverse=True))
    return re.sub(rf"(?<!\w)(?:{words}([A-Z]{{2,3}})(?:s|(\d+))?)(?!\w)",
                  lambda m: lexicon[m[0]] if m[0] in lexicon else " ".join(m[1]) + (" " + m[2] if m[2] else ""), text)
