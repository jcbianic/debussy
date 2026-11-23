"""preview: the screen of trust of a board a library offers (ADR 0092, D5), pure: what the grammar read of its file and what the instance
answers for each agent its posts take, put in one view. Written nowhere.

    screen(word, source, version, text, x, answer)    `answer(agent)` gives (`instance` | `générique` | `à tirer` | `inconnu`, source)
    missing(view)                                     the posts a pull would leave without an agent: `à tirer` or `inconnu`"""

from __future__ import annotations

from collections.abc import Callable

from debussy.board import grammar
from debussy.board.definition import Definition
from debussy.board.views import BoardPreview, PostAnswer, RoutineView, TestStepView


def screen(
    word: str, source: str, version: str, text: str, x: Definition, answer: Callable[[str], tuple[str, str]]
) -> BoardPreview:
    posts = []
    for place, agent in grammar.named(x):
        kind, where = answer(agent)
        posts.append(PostAnswer(place=place, agent=agent, answer=kind, source=where))  # type: ignore[arg-type]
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
    )


def missing(view: BoardPreview) -> list[PostAnswer]:
    return [p for p in view.posts if p.answer in ("à tirer", "inconnu")]
