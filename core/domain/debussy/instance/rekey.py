"""rekey: what the instance rewrites outside the ledger once the ids are emitted (ADR 0076, the one migration; `Upkeep.rekey` runs it): its
`debussy.toml` under the new ids, the folders of the runtime built on an old id, and the report that says what it did and what it did not touch.
Pure but for the files it names; it knows no brick.

    translated(text, boards, agents)     `debussy.toml` with the ids it cites translated (`[instance] steward`, or its former key `master`, `[priority] boards`, `[[groups]] boards`,
                                         `[archive] agent`); comments and every other line as they were
    moved(runtime, agents)               the runtime's folders and files named by an agent's old id renamed (`RUNTIME`): the ones moved
    mentions(folder, boards, agents)     where the instance's own text still says an old id (`path:line: old → new`): `CLAUDE.md`, `README*`, `guides/**`,
                                         the agents' files and the boards' (their briefs): listed, never rewritten
    report(boards, agents, found)        `<runtime>/rekey.md`: the correspondence, then those mentions, for a person to fix by hand"""

from __future__ import annotations

import re
from collections.abc import Iterable, Mapping
from pathlib import Path

from debussy.kernel.tomlids import Place, retranslate

RUNTIME = (
    ("documents", ".jsonl"),
)  # <runtime>/<folder>/<agent><suffix>: the traces of an agent's documents (`agent.documents`); a clone is designated, never moved
TEXTS = ("CLAUDE.md", "README*", "guides/**/*.md", "agents/*.toml", "boards/*.toml")  # where an old id may still be written by hand


def translated(text: str, boards: Mapping[str, str], agents: Mapping[str, str]) -> str:
    return retranslate(
        text,
        [
            Place("[instance]", "steward", "post", agents),
            Place("[instance]", "master", "post", agents),  # the former key, read for a version (ADR 0074)
            Place("[priority]", "boards", "word", boards),
            Place("[[groups]]", "boards", "word", boards),
            Place("[archive]", "agent", "word", agents),
        ],
    )


def moved(runtime: Path, agents: Mapping[str, str]) -> list[str]:
    done = []
    for folder, suffix in RUNTIME:
        for old, new in agents.items():
            source, target = runtime / folder / f"{old}{suffix}", runtime / folder / f"{new}{suffix}"
            if source.is_file() and not target.exists():
                source.rename(target)
                done.append(f"{folder}/{old}{suffix} → {folder}/{new}{suffix}")
    return done


def mentions(folder: Path, boards: Mapping[str, str], agents: Mapping[str, str]) -> list[str]:
    """Each line of the instance's texts that still says an old id as a word, once: the agents' `template = "<word>"` says where a file comes from, not an agent."""
    olds = {**boards, **agents}
    if not olds:
        return []
    word = re.compile(r"(?<![\w-])(" + "|".join(re.escape(o) for o in sorted(olds, key=len, reverse=True)) + r")(?![\w-])")
    found = []
    for path in sorted({p for pattern in TEXTS for p in folder.glob(pattern) if p.is_file()}):
        try:
            lines = path.read_text(encoding="utf-8").splitlines()
        except OSError, UnicodeDecodeError:
            continue
        for n, line in enumerate(lines, 1):
            if line.startswith("template = "):
                continue
            found += [f"{path.relative_to(folder)}:{n}: {m[1]} → {olds[m[1]]}" for m in dict.fromkeys(word.finditer(line))]
    return found


def report(boards: Mapping[str, str], agents: Mapping[str, str], found: Iterable[str], moves: Iterable[str] = ()) -> str:
    """The text of `rekey.md`."""

    def rows(ids: Mapping[str, str]) -> str:
        return "\n".join(f"- `{old}` → `{new}`" for old, new in sorted(ids.items())) or "- aucun"

    listed = "\n".join(f"- {m}" for m in found) or "- aucune"
    done = "\n".join(f"- {m}" for m in moves) or "- aucun"
    return (
        "# Ids émis : la correspondance\n\n"
        "Debussy a donné à chaque board et à chaque agent un id émis (ADR 0076). Les fichiers de `boards/` et `agents/` et `debussy.toml` ont été "
        "réécrits ; le texte libre ne l'a pas été : les mentions ci-dessous sont à corriger à la main.\n\n"
        f"## Boards\n\n{rows(boards)}\n\n## Agents\n\n{rows(agents)}\n\n## Dossiers du runtime renommés\n\n{done}\n\n"
        f"## Mentions d'anciens ids dans le texte (chemin:ligne, ancien → nouveau)\n\n{listed}\n"
    )
