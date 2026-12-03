"""pin: the version of Debussy an instance pins, as its `pyproject.toml` says it (ADR 0015 D3, ADR 0064 D3): the tag of its
`debussy-cli` source, the one truth `uv sync` reads. Pure: a file's text in, its text out.

    pinned(text)          the version the file pins (`0.2.0-nightly.3`), or None: it pins no tag (a checkout's path, or nothing)
    pins(text)            every `debussy-*` source that names Debussy's repository (the one `debussy-cli` names) by a tag: name -> version
    repinned(text, v)     the same file pinning `v` on all of those sources, the rest of it as it was; REFUSED (NO_PIN) when it pins no tag to move"""

from __future__ import annotations

import re

from debussy.kernel.errors import refused

NOT_PINNED = "le pyproject.toml de l'instance n'épingle Debussy sur aucun tag : rien à déplacer"  # why there is no pin to move
CLI = "debussy-cli"
SOURCE = re.compile(r'(?m)^(\s*(debussy-[a-z-]+)\s*=\s*\{[^}\n]*\btag\s*=\s*")v([^"]+)(")')  # a `debussy-*` source, its tag
GIT = re.compile(r'\bgit\s*=\s*"([^"]+)"')


def _url(line: str) -> str | None:
    m = GIT.search(line)
    return m[1] if m else None


def _sources(text: str) -> list[re.Match[str]]:
    """The `debussy-*` sources pinned by a tag that name Debussy's repository, the one `debussy-cli` names: a source of another
    repository (`debussy-fork`, `other-lib`) is not Debussy's to move."""
    found = list(SOURCE.finditer(text))
    cli = next((m for m in found if m[2] == CLI), None)
    if cli is None:
        return []
    url = _url(cli[0])
    return [m for m in found if _url(m[0]) == url]


def pinned(text: str) -> str | None:
    return next((m[3] for m in _sources(text) if m[2] == CLI), None)


def pins(text: str) -> dict[str, str]:
    return {m[2]: m[3] for m in _sources(text)}


def repinned(text: str, version: str) -> str:
    sources = _sources(text)
    if not sources:
        raise refused("NO_PIN", NOT_PINNED)
    out, at = [], 0
    for m in sources:
        out += [text[at : m.start()], f"{m[1]}v{version}{m[4]}"]
        at = m.end()
    return "".join(out) + text[at:]
