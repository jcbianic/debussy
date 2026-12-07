"""skills: what an agent's skills were used for (pure). The catalogue's words are the library's (`debussy.library.skill`).

bare(name); tally(installed, calls)         a skill's name as the catalogue says it; what an agent's skills were used for"""

from __future__ import annotations


def bare(name: str) -> str:
    """A skill's name as the catalogue says it: Claude Code calls an installed one `debussy:<name>`, after the plugin that holds it."""
    return name.removeprefix("debussy:")


def tally(installed: list[str], calls: list[tuple[str, int, str]]) -> list[tuple[str, int, str]]:
    """What an agent's skills were used for: `(name, calls, last use)`, from `calls`, each a skill, how many times a session called it and
    when it last did (the start of its run).
    The installed ones first, in their order, with zero for the one never called (`last` empty); then those called without being
    installed (a skill of an older version of the agent, or of Claude Code), the most called first."""
    count: dict[str, int] = {}
    last: dict[str, str] = {}
    for name, n, at in calls:
        name = bare(name)
        count[name] = count.get(name, 0) + n
        last[name] = max(last.get(name, ""), at)
    others = sorted((n for n in count if n not in installed), key=lambda n: (-count[n], n))
    return [(n, count.get(n, 0), last.get(n, "")) for n in [*installed, *others]]
