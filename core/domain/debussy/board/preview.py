"""preview: the screen of trust of a board a library offers (ADR 0093, D5), pure: what the grammar read of its file, what the instance
answers for each agent its posts take, and the tree of what it depends on, put in one view. Written nowhere.

    screen(word, source, version, text, x, agent, skill, avatar)   `agent(word)` and `skill(word)` give the node the instance answers
                                                    (`Dependency`, `needed_by` left empty), `avatar(grants)` the node of an agent's face
    tree(x, agent, skill, avatar)                   the nodes, one per word: the agents its posts and its team take, then the skills its
                                                    artifacts and its agents to pull name, then those agents' avatars; only an agent to
                                                    pull is developed (one the instance has, or generic, has its dependencies already)"""

from __future__ import annotations

from collections.abc import Callable

from debussy.agent import AgentPreview
from debussy.board import grammar
from debussy.board.definition import Definition
from debussy.board.views import BoardPreview, Dependency, PostAnswer, RecipeView, RepositorySlot, RoutineView, ServerRunView, TestStepView

Ask = Callable[[str], Dependency]
Face = Callable[[AgentPreview], Dependency]


def screen(word: str, source: str, version: str, text: str, x: Definition, agent: Ask, skill: Ask, avatar: Face) -> BoardPreview:
    known: dict[str, Dependency] = {}

    def answered(w: str) -> Dependency:  # a word asked once, however many posts take it
        if w not in known:
            known[w] = agent(w)
        return known[w]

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
        dependencies=tree(x, answered, skill, avatar),
        slots=[RepositorySlot(id=r.id, role=r.role, default=r.default) for r in x.repositories if not r.repository],
    )


def tree(x: Definition, agent: Ask, skill: Ask, avatar: Face) -> list[Dependency]:
    cited: dict[tuple[str, str], list[str]] = {}  # (kind, word): where it is cited, in order
    nodes: dict[tuple[str, str], Dependency] = {}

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
    for kind, w in [k for k in cited if k[0] == "agent"]:
        node = nodes[(kind, w)] = agent(w)
        if node.answer != "à tirer" or node.grants is None:
            continue
        for s in node.grants.skills:
            cite("skill", s, f"agent:{w}")
        if node.grants.face:
            face = avatar(node.grants)
            nodes.setdefault(("avatar", face.word), face)
            cite("avatar", face.word, f"agent:{w}")
    for key in cited:
        if key not in nodes:
            nodes[key] = skill(key[1])
    order = {"agent": 0, "skill": 1, "avatar": 2}
    return [nodes[k].model_copy(update={"needed_by": places}) for k, places in sorted(cited.items(), key=lambda c: order[c[0][0]])]
