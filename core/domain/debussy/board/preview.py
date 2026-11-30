"""preview: the screen of trust of a board a library offers (ADR 0093, D5), pure: what the grammar read of its file, what the instance
answers for each agent its posts take, and the tree of what it depends on, put in one view. Written nowhere.

    asked(x)                                        the words a board's file asks of the instance: (its agents, the skills its artifacts name)
    screen(word, source, version, text, x, told, commit)   `told` is what Agent answered for `asked(x)` (`Answers`), translated into the
                                                    nodes (`Dependency`, `needed_by` left empty); `commit(source)` is the short version of a
                                                    source's copy, for an avatar to pull
    tree(x, told, commit)                           the nodes, one per word: the agents its posts and its team take, then the skills its
                                                    artifacts and its agents to pull name, then those agents' avatars; only an agent to
                                                    pull is developed (one the instance has, or generic, has its dependencies already)"""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

from debussy.agent import Answers
from debussy.board import grammar
from debussy.board.definition import Definition
from debussy.board.views import (
    Answer,
    BoardPreview,
    Dependency,
    PostAnswer,
    RecipeView,
    RepositorySlot,
    RoutineView,
    ServerRunView,
    TestStepView,
)

ANSWER: dict[str, Answer] = {"here": "instance", "generic": "générique", "to_pull": "à tirer", "two": "inconnu", "unknown": "inconnu"}
Commit = Callable[[str], str]


def asked(x: Definition) -> tuple[list[str], list[str]]:
    """The agents the posts and the team of `x` take and the skills its artifacts name, each once."""
    agents = dict.fromkeys(w for _, w in grammar.named(x))
    skills = dict.fromkeys(a.skill for t in x.cards.types for a in t.artifacts if a.skill)
    return list(agents), list(skills)


def _agent(a: Any) -> Dependency:
    """The node of an agent: its state is the answer (`two` and `unknown` are `inconnu`, `why` its problem)."""
    return Dependency(kind="agent", word=a.word, answer=ANSWER[a.state], source=a.source, version=a.version, grants=a.grants, problem=a.why)


def _skill(n: Any) -> Dependency:
    """The node of a skill: `here` is `instance`, `to_pin` is `à tirer`, and one that waits for a source (`to_plug`) or has none is
    `inconnu`, the sources to plug in its problem."""
    if n.state == "here":
        return Dependency(kind="skill", word=n.name, answer="instance")
    if n.state == "to_pin":
        return Dependency(kind="skill", word=n.name, answer="à tirer", source=n.source, version=n.version)
    why = f"aucune source branchée n'offre le skill {n.name!r}"
    return Dependency(
        kind="skill", word=n.name, answer="inconnu", problem=f"{why} ; à brancher : {', '.join(n.sources)}" if n.sources else why
    )


def _face(f: Any, commit: Commit) -> Dependency:
    """The node of an avatar: held, offered by a source, or unknown."""
    if f.state == "here":
        return Dependency(kind="avatar", word=f.name, answer="instance")
    if f.state == "to_pull":
        return Dependency(kind="avatar", word=f.name, answer="à tirer", source=f.source, version=commit(f.source))
    return Dependency(
        kind="avatar", word=f.name, answer="inconnu", problem=f"l'instance n'a pas avatars/{f.name} et aucune source branchée ne l'offre"
    )


def screen(word: str, source: str, version: str, text: str, x: Definition, told: Answers, commit: Commit) -> BoardPreview:
    known = {a.word: _agent(a) for a in told.agents}
    answered = known.__getitem__
    posts = [PostAnswer(place=place, agent=w, answer=answered(w).answer, source=answered(w).source) for place, w in grammar.named(x)]
    return BoardPreview(
        word=word,
        source=source,
        version=version,
        text=text,
        name=x.name,
        states=[s.id for s in x.cards.states],
        types=[t.id for t in x.cards.types],
        posts=posts,
        tests=[TestStepView.of(t) for t in x.tests],
        routines=[RoutineView.of(r) for r in x.routines],
        recipes=[RecipeView.of(r, x) for r in x.recipes],
        servers=[
            ServerRunView(type=t.id, artifact=a.id, label=a.label, argv=list(a.run), cwd=a.cwd, repository=a.repository)
            for t in x.cards.types
            for a in t.artifacts
            if a.form == "server" and not a.recipe
        ],
        dependencies=tree(x, told, commit),
        slots=[RepositorySlot(id=r.id, role=r.role, default=r.default) for r in x.repositories if not r.repository],
    )


def tree(x: Definition, told: Answers, commit: Commit) -> list[Dependency]:
    cited: dict[tuple[str, str], list[str]] = {}  # (kind, word): where it is cited, in order
    nodes: dict[tuple[str, str], Dependency] = {}
    skills = {n.name: n for n in told.skills}
    faces = {f.name: f for f in told.faces}

    def cite(kind: str, word: str, where: str) -> None:
        places = cited.setdefault((kind, word), [])
        if where not in places:
            places.append(where)

    for place, w in grammar.named(x):
        cite("agent", w, place)
    for t in x.cards.types:
        for a in t.artifacts:
            if a.skill:
                cite("skill", a.skill, f"artifact:{a.id}")
    for agent in told.agents:
        nodes[("agent", agent.word)] = _agent(agent)
        if agent.state != "to_pull" or agent.grants is None:
            continue
        for s in agent.grants.skills:
            cite("skill", s, f"agent:{agent.word}")
        if agent.grants.face:
            cite("avatar", agent.grants.face.removeprefix("avatars/"), f"agent:{agent.word}")
    for kind, w in cited:
        if kind == "skill":
            nodes[(kind, w)] = _skill(skills[w])
        elif kind == "avatar":
            nodes[(kind, w)] = _face(faces[w], commit)
    order = {"agent": 0, "skill": 1, "avatar": 2}
    return [nodes[k].model_copy(update={"needed_by": places}) for k, places in sorted(cited.items(), key=lambda c: order[c[0][0]])]
