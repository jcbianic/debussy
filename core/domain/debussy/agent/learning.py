"""learning: an agent learns from its assignments when the Director asks it, and only then (ADR 0042, D8). The agent
that reads them and proposes a new version of its file is `hr` (declared by its template, which the instance pulls; with no function:
it holds no post, it takes only learnings); a learning
is one of its assignments, owned by the agent it studies (`agent:<id>`, a kind Agent gives itself). Pure: the service reads the files
and the ledger.

    HR                                 its id: its declaration is its template's (`hr`), the instance pulls it; with no file it is a generic agent
    owner(id)                          the owner of a learning of the agent `id`
    chosen(held, among, last, now)     the assignments it reads, among the agent's (`held`, newest first), each with its version
    brief(id, name, file, chosen, …)   what it is told first: the agent, its file now, the assignments chosen and what they were
    diff(file, proposed, path)         a proposal against the file now, line by line"""

from __future__ import annotations

import difflib
import json
from collections.abc import Sequence
from typing import Literal

from debussy.agent import model as d
from debussy.agent.identity import AGENTS

HR = "hr"
LEARNING = "agent"  # the kind of a learning's owner: the agent it studies, by id
SHOWN = 100  # the assignments a brief lists at most, newest first: the others are read through `debussy agent show`
type Among = Literal["version", "last", "all"]  # its version now, the last ones, all of them

AMONG = {
    "version": "les affectations nées de sa version d'aujourd'hui",
    "last": "ses {last} dernières affectations",
    "all": "toutes ses affectations",
}


def owner(id: str) -> str:
    return f"{LEARNING}:{id}"


def chosen(held: Sequence[d.Listed], among: Among, last: int, now: str) -> list[tuple[d.Listed, int]]:
    """The assignments a learning reads among the agent's (`held`, newest first), each with the number of its version: those born of
    its version now (`now`, the fingerprint of the agent as declared; empty: none, so none), its `last` newest, or all of them."""
    number = {a.entry.id: v.number for v in d.versions(held) for a in v.assignments}
    if among == "version":
        picked = [a for a in held if now and d.fingerprint(a.entry.agent, a.entry.args) == now]
    else:
        picked = list(held[:last] if among == "last" else held)
    return [(a, number[a.entry.id]) for a in picked]


def brief(
    id: str, name: str, file: str, declared_by: Sequence[str], chosen: Sequence[tuple[d.Listed, int]], among: Among, last: int
) -> str:
    """What a learning is told first: the agent it studies, its file now (`file`, empty when the instance writes none), the assignments the
    Director chose and what each was (its owner, its version, its sessions, its cost), and what each of their versions was."""
    path = f"{AGENTS}/{id}.toml"
    lines = [
        f"L'agent à faire apprendre : « {name} » ({id}). Le Directeur a choisi de relire {AMONG[among].format(last=last)}.",
        "",
        f"## Son fichier aujourd'hui, `{path}`",
        "",
    ]
    if file.strip():
        lines += ["```toml", file.rstrip("\n"), "```"]
    else:
        lines += ["L'instance ne lui écrit pas de fichier : il est tel que le core le déclare. Ton fichier le complétera, champ par champ."]
    if "core" in declared_by:
        lines += [
            "",
            f"Le core le déclare aussi ; ce que dit son fichier remplace, champ par champ, ce que dit le core (`debussy agent show --name {id}`).",
        ]
    lines += ["", f"## Les affectations à relire ({len(chosen)})", ""]
    for a, version in chosen[:SHOWN]:
        e = a.entry
        lines.append(
            f"- assignment:{e.id} {e.name}"
            + (f" « {e.title} »" if e.title else "")
            + f" pour {e.owner.kind}"
            + (f":{e.owner.ref}" if e.owner.ref else "")
            + f", née le {e.born_at}, version {version}, {a.sessions} session(s), ${a.cost_usd:.2f}"
            + (", archivée" if a.archived else "")
        )
    if len(chosen) > SHOWN:
        lines.append(f"- et {len(chosen) - SHOWN} autres, plus anciennes : `debussy agent show --name {id}` les liste")
    lines += ["", "## Ce qu'étaient leurs versions"]
    seen: dict[int, d.Listed] = {}
    for a, version in chosen:
        seen.setdefault(version, a)
    for version, a in sorted(seen.items(), reverse=True):
        lines += ["", f"### Version {version}", "", _what(a.entry)]
    return "\n".join(lines)


def _what(e: d.AssignmentEntry) -> str:
    """What makes the version of the agent an assignment was born of: its instructions and its permissions, as it kept them."""
    if not e.agent:
        return "Née avant que l'affectation garde son agent : ses sessions disent ce qu'il était."
    kept = json.loads(e.agent)
    permissions = [f"- `{k}` : {', '.join(kept[k])}" for k in d.PERMISSIONS if kept.get(k) is not None]
    instructions = (kept.get("instructions") or "").strip()
    brief = (kept.get("brief") or "").strip()
    return "\n".join(
        [*(permissions or ["- toutes les permissions de Claude Code"]), "", instructions or "(aucune instruction)"]
        + (["", "Son brief :", "", brief] if brief else [])
    )


def diff(file: str, proposed: str, path: str, what: str = "proposé") -> list[str]:
    """A proposal (or, `what` saying so, a template) against the file now (`file`, empty when there is none), unified, line by line."""
    return list(difflib.unified_diff(file.splitlines(), proposed.splitlines(), path, f"{path} ({what})", lineterm=""))
