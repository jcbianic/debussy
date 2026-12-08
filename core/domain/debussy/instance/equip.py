"""equip: what the default library gives a new instance, in four steps, each skipped when it is done (ADR 0117 D2).

    equip(library, agents, caller, source, word)   `Equipped`: the steps done and the first left, with why

        source    the library's copy made here (plugged first when `library.toml` does not declare it)
        agent     the agent of the library that holds the steward's post (`word`), pulled as its screen shows it
        persona   the persona the library's `cast.toml` gives that template, pulled with its avatar
        cast      the line of the instance's `cast.toml` that has the agent play it

A step that fails (the source does not answer) stops there and says why: nothing is raised, so that `init` goes to its end and
`debussy instance setup --equip` does the rest. The Director's act (REFUSED `DIRECTOR` otherwise)."""

from __future__ import annotations

import tomllib
from pathlib import Path

from debussy.agent import AgentEdit, Assignments, FromTemplate
from debussy.kernel.caller import Caller, is_director
from debussy.kernel.errors import DomainError, invalid, not_found, refused
from debussy.kernel.views import View
from debussy.library import Upstream

STEPS = ("source", "agent", "persona", "cast")


class Equipped(View):
    done: list[str]  # the steps done, in order
    left: str  # the first step not done, "" when all are
    why: str = ""  # why it stopped there


def equip(library: Upstream, agents: Assignments, caller: Caller, source: str, word: str) -> Equipped:
    """The four steps, from where the instance stands; the first failure stops them and is said, never raised."""
    if not is_director(caller):
        raise refused("DIRECTOR", "seul le Directeur équipe l'instance")
    done: list[str] = []
    try:
        _source(library, caller, source)
        done.append("source")
        agent = _agent(agents, caller, source, word)
        done.append("agent")
        persona = _persona(library, source, word)
        if not persona:
            raise not_found("NO_PERSONA", f"{source} ne donne aucune persona à {word}")
        _pulled(library, caller, persona)
        done.append("persona")
        if agents.agent(agent).agent.persona != persona:
            agents.edit(agent, AgentEdit(persona=persona), caller)
        done.append("cast")
    except DomainError as e:
        return Equipped(done=done, left=STEPS[len(done)], why=e.why)
    return Equipped(done=done, left="")


def _source(library: Upstream, caller: Caller, source: str) -> None:
    """The source declared and copied."""
    have = {s.source: s for s in library.skills.sources()}
    if source not in have:
        library.skills.add(source, caller)
    elif not have[source].commit:
        library.skills.update(source, caller)


def _agent(agents: Assignments, caller: Caller, source: str, word: str) -> str:
    """The id of the agent drawn from the source's template `word`, pulled now when none is."""
    offered = next((t for t in agents.templates() if t.id == word and t.source == source), None)
    if offered is None:
        raise not_found("NO_TEMPLATE", f"{source} n'offre pas d'agent {word}")
    if offered.state == "pulled":
        return offered.agent
    shown = agents.create(FromTemplate(word=word, source=source), caller, apply=False).preview
    assert shown is not None
    pins = {n.name: n.version for n in shown.skills_needed if n.state == "to_pin"}
    return agents.create(FromTemplate(word=word, source=source, version=shown.version, pins=pins), caller).id


def _persona(library: Upstream, source: str, word: str) -> str:
    """The persona the source's `cast.toml` gives the template `word` ("" when it gives none); INVALID `BAD_CAST` when that file does not read."""
    held = next((s for s in library.skills.sources() if s.source == source and s.commit), None)
    cast = Path(held.path) / "cast.toml" if held is not None else None
    if cast is None or not cast.is_file():
        return ""
    try:
        return str(tomllib.loads(cast.read_text()).get(word, ""))
    except (OSError, tomllib.TOMLDecodeError) as e:
        raise invalid("BAD_CAST", f"le cast.toml de {source} ne se lit pas : {e}") from e


def _pulled(library: Upstream, caller: Caller, persona: str) -> None:
    """The persona pulled with its avatar, unless the instance has it."""
    if not any(p.word == persona for p in library.personas.list()):
        library.personas.pull([persona], caller)
