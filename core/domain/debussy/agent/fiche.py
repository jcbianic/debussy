"""fiche: what the instance's steward is told about an agent when the Director opens a discussion about it (pure). Built by the Agent
brick, which knows the agent: its file whole, its model, effort and tools, its place, its versions and what they cost, its latest assignments,
and what waits (the proposals and learnings open). Bounded; `debussy agent show` gives the rest."""

from __future__ import annotations

from collections.abc import Sequence

from debussy.agent.identity import AGENTS
from debussy.agent.views import AgentAssignment, AgentDetail

SHOWN = 10  # the assignments a fiche lists at most, newest first


def brief(detail: AgentDetail, latest: Sequence[AgentAssignment] = ()) -> str:
    """The fiche of the agent `detail` shows, its file (`detail.file`, empty when the instance writes none) among it, and its `latest`
    assignments, newest first (`Assignments.agent_assignments`: the page carries none), of the `detail.counts.missions` it has."""
    total = detail.counts.missions
    a, file = detail.agent, detail.file
    lines = [f"## L'agent « {a.name or a.id} » ({a.id})", "", f"Son fichier, `{AGENTS}/{a.id}.toml` :", ""]
    if file.strip():
        lines += ["```toml", file.rstrip("\n"), "```"]
    else:
        lines += ["L'instance ne lui écrit pas de fichier (pas de fichier) : il est générique, sans instructions."]
    lines += [
        "",
        f"- modèle {a.model or 'par défaut'}, effort {a.effort or 'par défaut'}",
        f"- outils permis : {', '.join(a.allowed_tools) or 'tous'} ; interdits : {', '.join(a.disallowed_tools) or 'aucun'}",
    ]
    lines.append(f"- service {a.department}" if a.department else "- rattachement : aucun")
    if detail.posts:
        lines.append("- postes : " + ", ".join(f"{p.post} ({p.scope_name or p.scope})" for p in detail.posts))
    cost = sum(v.cost_usd for v in detail.versions)
    lines.append(f"- {len(detail.versions)} version(s), {total} affectation(s), ${cost:.2f} en tout")
    lines += ["", f"## Ses dernières affectations ({min(SHOWN, len(latest))} sur {total})", ""]
    for x in latest[:SHOWN]:
        lines.append(
            f"- {x.name}"
            + (f" « {x.title} »" if x.title else "")
            + f" pour {x.owner_name}, version {x.version}, ${x.cost_usd:.2f}"
            + (", archivée" if x.archived else "")
        )
    if total > SHOWN:
        lines.append(f"- et {total - SHOWN} autres, plus anciennes")
    open_proposals = [p for p in detail.proposals if not p.decision]
    learning = [x for x in detail.learnings if not x.archived]
    lines += ["", "## Ce qui attend", ""]
    lines.append(
        "- propositions ouvertes : "
        + ", ".join(f"n°{p.id} ({p.why.splitlines()[0][:80] if p.why else 'sans raison'})" for p in open_proposals[:SHOWN])
        if open_proposals
        else "- aucune proposition ouverte"
    )
    lines.append(
        "- apprentissages en cours : " + ", ".join(x.name for x in learning[:SHOWN]) if learning else "- aucun apprentissage en cours"
    )
    lines += ["", f"Le reste (versions, coûts, délégations) : `debussy agent show --id {a.id}`."]
    return "\n".join(lines)
