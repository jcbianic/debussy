"""help: `debussy help`, what an agent reads to learn the CLI by intent (card 541).

`help_command` is the verb; `topics()` reads `help.toml` (its topics, each a few gestures with a template to copy), `fill` renders a
template on a card and a board. Imported only when `help` is called (the root is lazy)."""

from __future__ import annotations

import difflib
import json
import textwrap
import tomllib
from pathlib import Path
from typing import Annotated, Any, NamedTuple

import typer

from debussy.kernel.errors import DomainError, invalid
from debussy_cli import wiring
from debussy_cli.common import declared, guarded

WIDTH = 80


class Gesture(NamedTuple):
    name: str
    does: str  # one sentence, never citing the command
    run: str  # the template: `{card}` and `{board}` are filled by `fill`


class Topic(NamedTuple):
    name: str
    title: str
    summary: str
    words: tuple[str, ...]
    see: tuple[str, ...]
    gestures: tuple[Gesture, ...]


class You(NamedTuple):
    """Who asks, as the ledger holds it; `card` 0 and an empty `board` when the session is of neither."""

    session: str
    name: str
    owner: str
    card: int = 0
    card_title: str = ""
    board: str = ""
    board_name: str = ""
    known: bool = True


def topics() -> dict[str, Topic]:
    """The topics of `help.toml`, by name, in its order."""
    data = tomllib.loads((Path(__file__).with_name("help.toml")).read_text(encoding="utf-8"))
    return {
        t["name"]: Topic(
            t["name"],
            t["title"],
            t["summary"],
            tuple(t["words"]),
            tuple(t["see"]),
            tuple(Gesture(g["name"], g["does"], g["run"]) for g in t["gesture"]),
        )
        for t in data["topic"]
    }


def fill(run: str, card: str, board: str) -> str:
    """A template on a card and a board (`str.replace`, so that no brace of a command is read)."""
    return run.replace("{card}", card).replace("{board}", board)


def who() -> You | None:
    """The declared session and where it belongs; None outside one (nothing is built then)."""
    if not (sid := declared()):
        return None
    d = wiring.debussy()
    try:
        s = d.sessions.get(sid).session
    except DomainError:
        return You(sid, "", "", known=False)
    home = d.cards.home(s.id)
    return You(s.id, s.name, s.owner_name, home.card, home.card_title, home.board, home.board_name)


def _ids(you: You | None) -> tuple[str, str]:
    return (str(you.card) if you and you.card else "<n>", you.board if you and you.board else "<board>")


def _wrap(text: str, indent: str = "") -> str:
    return textwrap.fill(text, WIDTH, initial_indent=indent, subsequent_indent=indent)


def index_text(you: You | None, all_topics: dict[str, Topic]) -> str:
    out = [
        "Debussy gets work done by agents for a Director, without losing control of it.",
        "Work is a card on a board; agents move it in sessions; the Director decides.",
        "",
        "YOU",
    ]
    if you is None:
        out.append("  No session declared (DEBUSSY_SESSION_ID is empty): a shell, not an agent.")
    elif not you.known:
        out.append(f"  Session {you.session} is declared but not in the ledger.")
    else:
        out.append(f"  session   {you.name}, of {you.owner}")
        if you.card:
            out.append(f"  card      {you.card} « {you.card_title} »")
        if you.board:
            out.append(f"  board     {you.board} « {you.board_name} »")
    out += ["", "TOPICS                                                    debussy help <topic>"]
    out += [f"  {t.name:<11} {t.title}" for t in all_topics.values()]
    out += ["", "  debussy help <topic> --json   any page as JSON", "  debussy -h                    every command at the root"]
    return "\n".join(out)


def topic_text(t: Topic, you: You | None) -> str:
    card, board = _ids(you)
    out = [f"{t.name.upper()}  {t.title}", _wrap(t.summary)]
    for g in t.gestures:
        out += ["", _wrap(f"{g.name}: {g.does}"), f"  {fill(g.run, card, board)}"]
    if t.words:
        out += ["", _wrap("WORDS  " + " · ".join(t.words))]
    return "\n".join(out)


def closest(asked: str, all_topics: dict[str, Topic], root: list[str]) -> list[str]:
    return difflib.get_close_matches(asked, [*all_topics, *root], n=3, cutoff=0.4)


def refusal(asked: str, all_topics: dict[str, Topic], root: list[str]) -> DomainError:
    lines = [f"debussy help: '{asked}' is no topic."]
    if near := closest(asked, all_topics, root):
        lines += ["Closest:", *(f"  {n}" for n in near)]
    lines.append("Topics: " + " · ".join(all_topics))
    return invalid("NO_HELP", "\n".join(lines))


def as_json(you: You | None, all_topics: dict[str, Topic], asked: Topic | None) -> dict[str, Any]:
    card, board = _ids(you)
    who_ = None if you is None else {"session": you.session, "name": you.name, "owner": you.owner, "card": you.card, "board": you.board}
    if asked is None:
        return {"kind": "index", "you": who_, "topics": [{"name": t.name, "title": t.title} for t in all_topics.values()]}
    return {
        "kind": "topic",
        "topic": asked.name,
        "title": asked.title,
        "summary": asked.summary,
        "gestures": [
            {"name": g.name, "what": g.does, "command": fill(g.run, "<n>", "<board>"), "example": fill(g.run, card, board)}
            for g in asked.gestures
        ],
        "words": list(asked.words),
        "see_also": list(asked.see),
    }


@guarded
def help_command(
    words: Annotated[list[str] | None, typer.Argument(help="A topic: card. None: the index.")] = None,
    json_: Annotated[bool, typer.Option("--json", help="The page as JSON.")] = False,
) -> None:
    """What to run, by intent: the index, or the page of a topic (`debussy help card`): each gesture in a sentence and a command to copy, on the card and the board of your session when you are in one. Exit 2 when the words are no topic, with the closest."""
    from debussy_cli.app import TABLE

    all_topics = topics()
    you = who()
    asked: Topic | None = None
    if words:
        if len(words) > 1 or words[0] not in all_topics:
            raise refusal(" ".join(words), all_topics, [*TABLE, "whoami", "help"])
        asked = all_topics[words[0]]
    if json_:
        typer.echo(json.dumps(as_json(you, all_topics, asked), indent=2))
    else:
        typer.echo(index_text(you, all_topics) if asked is None else topic_text(asked, you))
