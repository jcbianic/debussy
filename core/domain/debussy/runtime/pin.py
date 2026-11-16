"""pin: the version of Debussy an instance pins, as its `pyproject.toml` says it (ADR 0015 D3, ADR 0064 D3): the tag of its
`debussy-cli` source, the one truth `uv sync` reads. Pure: a file's text in, its text out.

    pinned(text)          the version the file pins (`0.2.0-nightly.3`), or None: it pins no tag (a checkout's path, or nothing)
    repinned(text, v)     the same file pinning `v`, the rest of it as it was; REFUSED (NO_PIN) when it pins no tag to move"""

from __future__ import annotations

import re

from debussy.kernel.errors import refused

NOT_PINNED = "le pyproject.toml de l'instance n'épingle Debussy sur aucun tag : rien à déplacer"  # why there is no pin to move
SOURCE = re.compile(r'(?m)^(\s*debussy-cli\s*=\s*\{[^}\n]*\btag\s*=\s*")v([^"]+)(")')  # the source of `debussy-cli`, its tag


def pinned(text: str) -> str | None:
    m = SOURCE.search(text)
    return m[2] if m else None


def repinned(text: str, version: str) -> str:
    if SOURCE.search(text) is None:
        raise refused("NO_PIN", NOT_PINNED)
    return SOURCE.sub(lambda m: f"{m[1]}v{version}{m[3]}", text, count=1)
