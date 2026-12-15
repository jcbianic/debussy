"""help: `debussy help`, what an agent reads to learn the CLI by intent (card 541).

`help_command` is the verb; `topics()` reads `help.toml` (its topics, each a few gestures with a template to copy), `fill` renders a
template on a card and a board. Imported only when `help` is called (the root is lazy)."""

from __future__ import annotations

import difflib
import json
import re
import sys
import textwrap
import tomllib
from pathlib import Path
from typing import Annotated, Any, NamedTuple

import typer
import typer.main
from typer import _click
from typer.core import TyperGroup

from debussy.kernel.errors import DomainError, invalid, not_found
from debussy_cli import wiring
from debussy_cli.common import declared, guarded

WIDTH = 80
SHIPPED = Path(__file__).with_name("GLOSSARY.md")  # the wheel's copy (`force-include`)
CHECKOUT = Path(__file__).resolve().parents[3] / "docs" / "GLOSSARY.md"
ENTRY_HEAD = re.compile(r"^\*\*([^*]+)\*\*.*:$")
INLINE_AVOID = re.compile(r"\s*_Avoid_:(.*)$")
FIRST_SENTENCE = re.compile(r"(?:`[^`]*`|[^.!?`]|[.!?](?!\s|$))+[.!?]?")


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


class Entry(NamedTuple):
    """A word of the glossary: the line of its head, the word, its definition as written (bold and French clause kept), its avoid list."""

    line: int
    word: str
    definition: str
    avoid: tuple[str, ...]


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


def entries(text: str) -> list[Entry]:
    """Every entry of the glossary: its head is a bold word ending in a colon, after a blank line; its body runs to the next blank line."""
    lines = text.splitlines()
    found: list[Entry] = []
    for number, line in enumerate(lines):
        head = ENTRY_HEAD.match(line)
        if head is None or (number > 0 and lines[number - 1].strip()):
            continue
        body: list[str] = []
        avoid = ""
        for following in lines[number + 1 :]:
            if not following.strip():
                break
            if following.startswith("_Avoid_:"):
                avoid += following[len("_Avoid_:") :]
            elif inline := INLINE_AVOID.search(following):
                avoid += inline.group(1)
                body.append(following[: inline.start()].strip())
            else:
                body.append(following.strip())
        words = tuple(w.strip().rstrip(".") for w in avoid.split(",") if w.strip())
        found.append(Entry(number + 1, head.group(1), " ".join(body).strip(), words))
    return found


def glossary_path() -> Path:
    """The glossary this CLI reads: the wheel's copy, else the checkout's; GLOSSARY (1) when neither exists."""
    for p in (SHIPPED, CHECKOUT):
        if p.is_file():
            return p
    raise not_found(
        "GLOSSARY",
        "debussy help: the glossary is not here (neither the wheel's copy nor the checkout's); topics and commands still answer.",
    )


def plain(text: str) -> str:
    return text.replace("**", "")


def first_sentence(text: str) -> str:
    m = FIRST_SENTENCE.match(plain(text))
    return m.group(0) if m else plain(text)


def confused_with(entry: Entry, glossary: list[Entry]) -> list[Entry]:
    """The words the glossary tells to avoid for this one that are words of the glossary themselves, in its order."""
    by_word = {e.word.lower(): e for e in glossary}
    named = (by_word.get(re.sub(r"\s*\(.*", "", a).lower()) for a in entry.avoid)
    return [e for e in named if e is not None]


def is_terminal() -> bool:
    return sys.stdout.isatty()


def command_at(words: list[str]) -> tuple[_click.Command, _click.Context] | None:
    """The command a path of words names, with its context, as `-h` finds it (the lazy root loads only the nouns walked); None when a word
    is none of its group's, or the path goes on past a command."""
    from debussy_cli.app import app

    command = typer.main.get_command(app)
    ctx = _click.Context(command, info_name="debussy", **command.context_settings)
    for word in words:
        get = getattr(command, "get_command", None)  # only a group has one
        if get is None or (sub := get(ctx, word)) is None:
            return None
        command = sub
        ctx = _click.Context(command, info_name=word, parent=ctx, **command.context_settings)
    return command, ctx


def root_commands() -> list[str]:
    """The commands the root lists, as `-h` lists them (its own, whoami and help among them)."""
    from debussy_cli.app import app

    command = typer.main.get_command(app)
    return command.list_commands(_click.Context(command, info_name="debussy")) if isinstance(command, TyperGroup) else []


def plain_help(command: _click.Command, ctx: _click.Context) -> str:
    """What `-h` says, in the click formatter, with no frame: the same usage, description, options and commands as text."""
    formatter = ctx.make_formatter()
    _click.Command.format_help(command, ctx, formatter)
    return formatter.getvalue().rstrip()


def command_json(command: _click.Command, ctx: _click.Context) -> dict[str, Any]:
    options = [
        {"names": [*p.opts, *p.secondary_opts], "help": getattr(p, "help", None) or ""}
        for p in command.params
        if p.param_type_name == "option"
    ]
    return {"kind": "command", "command": ctx.command_path, "options": options, "help": plain_help(command, ctx)}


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


def word_text(e: Entry, glossary: list[Entry], all_topics: dict[str, Topic], root: list[str]) -> str:
    out = [f"{e.word.upper()}  (glossary)", _wrap(plain(e.definition))]
    if e.avoid:
        out.append(_wrap("Avoid: " + ", ".join(e.avoid)))
    if confused := confused_with(e, glossary):
        out += ["", "NOT TO BE CONFUSED WITH"]
        out += [_wrap(f"{c.word}: {first_sentence(c.definition)}") for c in confused]
    if cited := [t.name for t in all_topics.values() if e.word.lower() in t.words]:
        out += ["", "TOPICS  " + " · ".join(cited)]
    if also := also_lines(e.word.lower(), None, root, word=False):
        out += ["", *also]
    return "\n".join(out)


def also_lines(name: str, glossary: list[Entry] | None, root: list[str], *, word: bool = True) -> list[str]:
    """The other forms of a name that a page does not show, after the form that won: its word, with its definition (read in one go),
    then its command at the root, read with `-h`."""
    lines: list[str] = []
    if word and (entry := next((e for e in glossary or [] if e.word.lower() == name), None)):
        lines.append(textwrap.fill(f"also: word {entry.word} — {plain(entry.definition)}", WIDTH, subsequent_indent="      "))
    if name in root:
        lines.append(f"also: command debussy {name} -h")
    return lines


def topic_text(t: Topic, you: You | None, glossary: list[Entry] | None, root: list[str]) -> str:
    card, board = _ids(you)
    out = [f"{t.name.upper()}  {t.title}", _wrap(t.summary)]
    for g in t.gestures:
        out += ["", _wrap(f"{g.name}: {g.does}"), f"  {fill(g.run, card, board)}"]
    if t.words:
        out += ["", _wrap("WORDS  " + " · ".join(t.words))]
    if also := also_lines(t.name, glossary, root):
        out += ["", *also]
    return "\n".join(out)


def closest(asked: str, all_topics: dict[str, Topic], root: list[str], glossary: list[Entry]) -> list[str]:
    return difflib.get_close_matches(asked, list(dict.fromkeys([*all_topics, *(e.word.lower() for e in glossary), *root])), n=3, cutoff=0.4)


def refusal(asked: str, all_topics: dict[str, Topic], root: list[str], glossary: list[Entry]) -> DomainError:
    lines = [f"debussy help: '{asked}' is no topic, word or command."]
    if near := closest(asked, all_topics, root, glossary):
        lines += ["Closest:", *(f"  {n}" for n in near)]
    lines.append("Topics: " + " · ".join(all_topics))
    return invalid("NO_HELP", "\n".join(lines))


def topic_json(you: You | None, t: Topic, glossary: list[Entry] | None, root: list[str]) -> dict[str, Any]:
    card, board = _ids(you)
    return {
        "kind": "topic",
        "topic": t.name,
        "title": t.title,
        "summary": t.summary,
        "gestures": [
            {"name": g.name, "what": g.does, "command": fill(g.run, "<n>", "<board>"), "example": fill(g.run, card, board)}
            for g in t.gestures
        ],
        "words": list(t.words),
        "see_also": list(t.see),
        "also": also_lines(t.name, glossary, root),
    }


def word_json(e: Entry, glossary: list[Entry], all_topics: dict[str, Topic], root: list[str]) -> dict[str, Any]:
    return {
        "kind": "word",
        "word": e.word,
        "definition": plain(e.definition),
        "avoid": list(e.avoid),
        "confused_with": [{"word": c.word, "meaning": first_sentence(c.definition)} for c in confused_with(e, glossary)],
        "topics": [t.name for t in all_topics.values() if e.word.lower() in t.words],
        "also": also_lines(e.word.lower(), None, root, word=False),
    }


def index_json(you: You | None, all_topics: dict[str, Topic]) -> dict[str, Any]:
    who_ = (
        None
        if you is None
        else {"session": you.session, "name": you.name, "owner": you.owner, "card": you.card, "board": you.board, "known": you.known}
    )
    return {"kind": "index", "you": who_, "topics": [{"name": t.name, "title": t.title} for t in all_topics.values()]}


@guarded
def help_command(
    words: Annotated[
        list[str] | None, typer.Argument(help="A topic (card), or a word of the glossary (assignment). None: the index.")
    ] = None,
    json_: Annotated[bool, typer.Option("--json", help="The page as JSON.")] = False,
) -> None:
    """What to run, by intent: the index, a topic's page (`debussy help card`: each gesture in a sentence and a command to copy, on the card and the board of your session), a word of the glossary as written with what it is not to be confused with, or a command's page as `-h` gives it. Exit 2 when the words are none of these, with the closest; 1 when the glossary is missing."""
    all_topics = topics()
    root = root_commands()
    you = who()
    if not words:
        typer.echo(json.dumps(index_json(you, all_topics), indent=2) if json_ else index_text(you, all_topics))
        return
    asked = " ".join(words).lower()
    try:
        glossary: list[Entry] | None = entries(glossary_path().read_text(encoding="utf-8"))
    except DomainError:
        glossary = None
    if len(words) == 1 and asked in all_topics:
        t = all_topics[asked]
        typer.echo(json.dumps(topic_json(you, t, glossary, root), indent=2) if json_ else topic_text(t, you, glossary, root))
        return
    if glossary is not None and (word := next((e for e in glossary if e.word.lower() == asked), None)):
        typer.echo(
            json.dumps(word_json(word, glossary, all_topics, root), indent=2) if json_ else word_text(word, glossary, all_topics, root)
        )
        return
    found = command_at(asked.split())
    if found is None and glossary is None and len(words) == 1:
        glossary_path()  # a word may be asked and the glossary is not here: GLOSSARY, exit 1
    if found:
        command, ctx = found
        if json_:
            typer.echo(json.dumps(command_json(command, ctx), indent=2))
        elif is_terminal():
            command.format_help(ctx, ctx.make_formatter())  # rich draws it, to the terminal, as -h does
            typer.echo()
        else:
            typer.echo(plain_help(command, ctx))
        return
    raise refusal(asked, all_topics, root, glossary or [])
