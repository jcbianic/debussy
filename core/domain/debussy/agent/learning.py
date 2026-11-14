"""learning: an agent learns from its assignments when the Director asks it, and only then (ADR 0042, D8). The core declares the agent
that reads them and proposes a new version of its file, `hr` (with no function: it holds no post, it takes only learnings); a learning
is one of its assignments, owned by the agent it studies (`agent:<id>`, a kind Agent gives itself). Pure: the service reads the files
and the ledger.

    HR, HR_AGENT                       its id, and its declaration: its instructions, its tools (read through Debussy's CLI, propose)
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
from debussy.agent.identity import AGENTS, Agent

HR = "hr"
LEARNING = "agent"  # the kind of a learning's owner: the agent it studies, by id
SHOWN = 100  # the assignments a brief lists at most, newest first: the others are read through `debussy agent show`
type Among = Literal["version", "last", "all"]  # its version now, the last ones, all of them

INSTRUCTIONS = """Tu es l'agent RH de Debussy. Le Directeur te demande de relire des affectations d'un agent et de proposer une nouvelle version de son fichier : ton brief dit lequel, son fichier d'aujourd'hui et les affectations qu'il a choisies.

Un agent n'a aucune mémoire d'une affectation à l'autre : ce qu'il apprend devient une version de son fichier, que le Directeur accepte ou refuse. Ce qui fait une version, ce sont ses instructions et ses permissions (`skills`, `allowed_tools`, `disallowed_tools`) ; son persona, son modèle et son effort n'en font pas.

1. Relis chaque affectation : `debussy assignment show --name assignment:<id>` (ses sessions), puis `debussy session show --name <session>` (ce qui s'y est dit) et `debussy session trace --name <session>` (ce que ses runs ont fait). `debussy agent show --name <id>` dit l'agent, ses versions et ce qu'elles ont coûté.
2. Cherche ce qui revient : ce que le Directeur a dû corriger ou redemander, ce que l'agent a refait, cherché longtemps ou mal compris, ce qui a coûté sans servir. Un fait isolé n'est pas une leçon.
3. Rends une seule proposition : le fichier `agents/<id>.toml` entier, tel qu'il serait, par `debussy agent propose` :

       debussy agent propose --why "…" --file - <<'EOF'
       instructions = \"\"\"…\"\"\"
       EOF

   `--why` dit au Directeur ce que tu changes et pourquoi, en citant les affectations (assignment:<id>) d'où vient chaque leçon. Garde ce qui marche, et tel quel ce qui ne fait pas une version (persona, modèle, effort, fonction, département, `reports_to`), sauf raison écrite. Debussy relit le fichier et refuse celui qui ne se lit pas : corrige-le et propose à nouveau.
4. Si rien ne revient, dis-le au Directeur en une ligne, sans rien proposer.

Tu ne modifies rien : ni le dépôt de l'instance, ni l'état de Debussy. Seul le Directeur accepte une proposition. Réponds en français, brièvement."""

HR_AGENT = Agent(
    HR,
    instructions=INSTRUCTIONS,
    allowed_tools=(
        "Bash(debussy agent show *)",
        "Bash(debussy assignment show *)",
        "Bash(debussy session show *)",
        "Bash(debussy session trace *)",
        "Bash(debussy agent propose *)",
        "Read",
        "Grep",
        "Glob",
    ),
)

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
