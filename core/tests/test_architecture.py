"""The architecture's shape, where a linter cannot see it. The import rules themselves are import-linter's contracts
(`[tool.importlinter]` in core/pyproject.toml, `uv run lint-imports`); this test holds that every brick is whole and under them.

A brick lives in four places (ADR 0014): `domain/debussy/<brick>/` (its package exports `wire`, which `build.py` calls, and its
tables, which `schema.py` lists), `cli/…/<brick>.py`, `gateway/…/<brick>.py`, `console/layers/<brick>/`."""

from __future__ import annotations

import ast
import copy
import functools
import importlib
import importlib.util
import inspect
import os
import re
import sys
import tomllib
import typing
from collections import defaultdict
from collections.abc import Callable, Collection, Iterator, Mapping
from dataclasses import dataclass
from pathlib import Path
from types import MappingProxyType, ModuleType
from typing import Any

import pytest
import typer.main
from pydantic import BaseModel

from debussy.kernel.views import View
from debussy.session.places import PlaceKey

CORE = Path(__file__).resolve().parents[1]
DOMAIN = CORE / "domain" / "debussy"
CLI = CORE / "cli" / "debussy_cli"
GATEWAY = CORE / "gateway" / "debussy_gateway"
CONTRACTS = tomllib.loads((CORE / "pyproject.toml").read_text())["tool"]["importlinter"]["contracts"]


# what every brick shares; modules, not bricks (the instance, ADR 0015; Artefact, ADR 0060; Journal, ADR 0062; Git, ADR 0063; the runtime,
# ADR 0064; Cycle, ADR 0065; Ids, ADR 0076; Chantier, ADR 0083)
NOT_BRICKS = {
    "kernel",
    "instance",
    "artifact",
    "journal",
    "git",
    "runtime",
    "cycle",
    "ids",
    "worksite",
    "library",
    "documents",
    "runners",
    "timing",
}  # timing: the relevé, neither brick nor module, imported by the edges alone (ADR 0100)
MODULES = ["instance", "artifact", "journal", "git", "runtime", "cycle", "ids", "worksite", "library", "documents", "runners"]
NOUNS = {"queue": "run"}  # a brick's CLI noun, when it is not the brick's name: `debussy run` is the Queue brick's (ADR 0052)


def bricks() -> list[str]:
    return sorted(p.name for p in DOMAIN.iterdir() if p.is_dir() and (p / "__init__.py").is_file() and p.name not in NOT_BRICKS)


def interfaces() -> list[str]:
    """Every package of the domain that has an interface, held as one: the bricks, the modules and the relevé. The kernel has none: it
    is what every brick shares, imported file by file."""
    return [*bricks(), *MODULES, "timing"]


def contract(name_starts: str) -> dict[str, Any]:
    [c] = [c for c in CONTRACTS if c["name"].startswith(name_starts)]
    return dict(c)


# What the guards read. Most read every file of production, each by a rule of its own: a file is read once for a worker, and parsed once for all of RULES, but no tree is kept for the next guard. Those of production
# and of the tests, three million objects, held 420 MB of the worker, and each full garbage collection walked them again. So every rule reads the nodes while they are there, and what it found stays.


@functools.cache
def production() -> Mapping[str, str]:
    """The Python of the core that runs in production (the domain, the CLI, the gateway), each file by its path from `core/`."""
    files = [p for root in (DOMAIN, CLI, GATEWAY) for p in sorted(root.rglob("*.py"))]
    return MappingProxyType({p.relative_to(CORE).as_posix(): p.read_text(encoding="utf-8") for p in files})


def code_of(module: str) -> dict[str, str]:
    """The files of a brick or a module, among those of `production`."""
    return {path: text for path, text in production().items() if path.startswith(f"domain/debussy/{module}/")}


def code_outside(module: str) -> dict[str, str]:
    """The files of `production` but those of a brick or a module."""
    return {path: text for path, text in production().items() if not path.startswith(f"domain/debussy/{module}/")}


type Nodes = Mapping[type[ast.AST], list[Any]]  # the nodes of a source by their class, each list in the order of `ast.walk`
RULES: dict[str, Callable[[Nodes], Any]] = {}


def rule[T](read: Callable[[Nodes], T]) -> Callable[[str], T]:
    """Turns `read`, what a guard looks for among the nodes of a source, into a function of that source (`found_in`), which gives each guard a
    copy: what one does with it, no other sees."""
    RULES[read.__name__] = read

    @functools.wraps(read)
    def found(source: str) -> T:
        answer: T = copy.copy(found_in(source)[read.__name__])
        return answer

    return found


def nodes_of(source: str) -> Nodes:
    """The nodes of a Python `source`, by class. It parses at each call: what a guard asks of every file goes through `rule`, which parses once."""
    nodes: dict[type[ast.AST], list[Any]] = defaultdict(list)
    for n in ast.walk(ast.parse(source)):
        nodes[type(n)].append(n)
    return nodes


@functools.cache
def found_in(source: str) -> dict[str, Any]:
    """What each of RULES finds in a Python `source`, parsed and walked once for a worker."""
    nodes = nodes_of(source)
    return {name: read(nodes) for name, read in RULES.items()}


def docstrings(nodes: Nodes, *kinds: type[ast.AST]) -> set[int]:
    """The nodes that are the docstring of one of `kinds`, by `id`."""
    return {id(n.body[0].value) for kind in kinds for n in nodes[kind] if n.body and isinstance(n.body[0], ast.Expr)}


def test_what_the_guards_share_is_read_and_never_changed():
    source = "from debussy.host import Host\nx == DIRECTOR"
    director_compared_in(source).append(9)
    names_used_of_each(source).clear()
    assert director_compared_in(source) == [2] and names_used("host", source) == {"Host"}
    assert isinstance(names_used("host", source), frozenset)  # the copy of a dict shares what the dict holds
    shared: Any = production()
    with pytest.raises(TypeError):
        shared["domain/debussy/kernel/caller.py"] = ""


def test_there_is_at_least_the_session_brick():
    assert "session" in bricks()


def test_every_brick_is_wired_served_spoken_and_shown():
    build, schema = (DOMAIN / "build.py").read_text(), (DOMAIN / "schema.py").read_text()
    for brick in bricks():
        assert callable(getattr(importlib.import_module(f"debussy.{brick}"), "wire", None)), f"debussy.{brick} exports no wire()"
        assert f"{brick}.wire(" in build, f"build.py does not wire {brick}"
        assert f"{brick}.SCHEMA_V1" in schema, f"schema.py has no migration of {brick}"
        assert (GATEWAY / f"{brick}.py").is_file(), f"no gateway router for {brick}"
        assert (CLI / f"{NOUNS.get(brick, brick)}.py").is_file(), f"no CLI noun for {brick}"
        assert (CORE / "console" / "layers" / brick).is_dir(), f"no console layer for {brick}"


def test_every_brick_is_a_layer_between_the_schema_and_the_kernel():
    layers = contract("Layers of the domain")["layers"]
    assert layers[:2] == ["debussy.build", "debussy.schema"] and layers[-1] == "debussy.kernel"
    named = {m.strip() for layer in layers[2:-1] for m in layer.split("|")}
    assert named == {f"debussy.{b}" for b in [*bricks(), *MODULES]}


def test_outside_a_brick_nothing_reaches_its_files():
    # One `protected` contract per brick and module, by wildcard: its files are imported from inside it only, whoever imports it from
    # outside (an edge, the composition root, the schema, another brick, a module); a file added to it is held by itself.
    protected = {(tuple(c["protected_modules"]), tuple(c["allowed_importers"])) for c in CONTRACTS if c["type"] == "protected"}
    for brick in interfaces():
        assert ((f"debussy.{brick}.*",), (f"debussy.{brick}",)) in protected, f"{brick}: no contract keeps its files inside it"


# What touches the outside (the ledger, a file, a process, the network) or wires it, in each brick and module: its adapters. Every
# other file of it is pure, under one of the two purity contracts (core/pyproject.toml), so that it stays so.
ADAPTERS = {
    "session": {"service", "store", "runner", "claude", "vibe", "harnesses", "remote", "performer", "local", "_supervise", "fake"},
    "agent": {
        "service",
        "store",
        "templates",
        "folder",
        "installed",
        "context",
        "connectors",
        "catalogue",
        "hooks",
        "harnesses",
        "declarations",
        "reading",
        "connections",
        "chains",
        "trace",
        "launches",
        "edits",
        "merges",
        "pages",
    },  # harnesses: what each harness says of itself, by Session, and library.toml; declarations, edits: the agents' files, by Folder; reading, chains, trace: the AssignmentStore, the lock and Session; connections: mcp.toml and the runs, by Session; launches: the store and the files a kit is made of; merges: the store and the file of the agent it deletes; pages: the store, the lock, Session, and whether the file of a face is there
    "board": {
        "service",
        "store",
        "files",
        "reading",
        "journal",
        "definitions",
        "templates",
        "handover",
        "stewards",
        "routines",
        "recruits",
        "lots",
        "pace",
        "issue_groups",
    },  # reading: what the brick reads of one board, by the BoardStore, the ledger's lock and a clone's folder; journal: the board's lines, by both; definitions: the boards' files and the ledger; templates: the library's copies and the board's file; handover, stewards: the BoardStore and the lock, for the posts' reliefs and the stewards' passes; routines: both, for the switches and what holds a routine; recruits: the lock, the boards' files and the agents'; lots, pace, issue_groups: the BoardStore and the lock
    "plan": {"files", "service", "store"},  # files reads the plan's file (plans/plan.toml); model, cut, definition and views are pure
    "card": {
        "service",
        "store",
        "pass_",
        "servers",
        "reading",
        "reads",
        "merges",
        "deposits",
        "arming",
        "workplace",
        "clones",
        "homes",
        "trace",
        "diffs",
        "record",
        "writing",
        "creation",
        "placing",
        "activity",
        "journal_reader",
        "page",
    },  # arming: the CardStore and GitHub; workplace, homes, placing, trace, activity, page: the store and the lock, and Session or Agent; journal_reader: both, by Reading; clones, diffs: git and GitHub, by Worksites; record, writing, creation: the store and the journal, and the cards' media for the last two
    "host": {"service", "store", "probe"},
    "queue": {"service", "store", "runner", "_supervise", "fake"},
    "account": {"service", "store", "claude", "provider", "vibe", "quota"},  # provider: the port, as session's runner
    "instance": {
        "service",
        "scaffold",
        "shortcuts",
        "upkeep",
        "icon",
        "copied",
        "align",
        "draft",
        "repository",
        "equip",
        "updating",
    },  # updating: the update request, a runtime file read and written beside the draft's; equip: the default library's copy, by files and the network; icon: by pathlib; align: the root's git, a lock file; draft: the worktree's lock and its publication; repository: the module Git's reading
    "runtime": {"service", "store", "cycle", "update", "backup", "lock", "notes"},  # notes: reads the package's notes.toml
    "artifact": {"service", "store"},
    "journal": {"service", "store"},
    "ids": {"service", "store"},
    "git": {"github", "branch", "repository", "tree", "_process", "align", "draft"},
    "cycle": set(),
    "worksite": {
        "service",
        "copies",
        "performer",
    },  # performer: the atelier's half, a folder; copies: the seat's copies of the repositories it reads, a folder, a lock, a thread
    "library": {
        "service",
        "avatars",
        "personas",
        "skills",
        "plugin",
    },  # plugin reads the manifest and the folders of a pinned plugin; model, persona and skill are pure; avatars reads and writes the instance's `avatars/`, personas its `personas/` and `cast.toml`, skills its `skills/` and the copies of the libraries
    "documents": {"service"},  # the files it reads and writes, and its trace; model is pure
    "runners": {"service", "store", "hub", "http", "serve"},
}
PURITY = ("A brick's pure rules touch", "A brick's pure rules that read a brick below")


def unguarded(files: dict[str, set[str]], adapters: dict[str, set[str]], pure: set[str], forbidden: set[str]) -> list[str]:
    """What breaks the purity rule, for the `files` of each brick or module (`bricks()` and `MODULES`, by name, without `__init__`):
    a file neither declared an adapter nor `pure` (under a purity contract), an adapter declared that is no file, and an adapter of a
    brick that a pure file is not `forbidden` to import (the module's are not: its pure file reads their views)."""
    missing = []
    for name, found in sorted(files.items()):
        declared = adapters.get(name)
        if declared is None:
            missing.append(f"{name}: its adapters are not declared (ADAPTERS)")
            continue
        missing += [
            f"debussy.{name}.{f}: neither an adapter nor under a purity contract"
            for f in sorted(found - declared)
            if f"debussy.{name}.{f}" not in pure
        ]
        missing += [f"debussy.{name}.{f}: declared an adapter, but there is no such file" for f in sorted(declared - found)]
        if name not in MODULES:
            missing += [
                f"debussy.{name}.{f}: an adapter a pure file may import"
                for f in sorted(declared & found)
                if f"debussy.{name}.{f}" not in forbidden
            ]
    return missing


def test_every_file_of_a_brick_is_an_adapter_or_pure():
    files = {b: {p.stem for p in (DOMAIN / b).glob("*.py")} - {"__init__"} for b in [*bricks(), *MODULES]}
    contracts = [contract(name) for name in PURITY]
    pure = {m for c in contracts for m in c["source_modules"]}
    forbidden = set.intersection(*(set(c["forbidden_modules"]) for c in contracts))
    assert not unguarded(files, ADAPTERS, pure, forbidden), "\n".join(unguarded(files, ADAPTERS, pure, forbidden))
    assert contracts[1].get("allow_indirect_imports") is True  # the second reads a brick below through its package: direct imports only


def test_the_purity_guard_bites():
    files, adapters = {"host": {"model", "probe", "views"}}, {"host": {"probe"}}
    pure, forbidden = {"debussy.host.model", "debussy.host.views"}, {"debussy.host.probe"}
    assert unguarded(files, adapters, pure, forbidden) == []
    assert unguarded(files, adapters, pure - {"debussy.host.views"}, forbidden) == [
        "debussy.host.views: neither an adapter nor under a purity contract"
    ]
    assert unguarded(files, {"host": {"probe", "cache"}}, pure, forbidden) == [
        "debussy.host.cache: declared an adapter, but there is no such file"
    ]
    assert unguarded(files, adapters, pure, set()) == ["debussy.host.probe: an adapter a pure file may import"]
    assert unguarded(files, {}, pure, forbidden) == ["host: its adapters are not declared (ADAPTERS)"]


def outside_the_standard_library(source: str) -> list[str]:
    """The modules `source` imports that are neither the standard library nor the relevé's own."""
    return sorted(
        m
        for m in imported_by(source)
        if m.split(".")[0] not in sys.stdlib_module_names and m != "debussy.timing" and not m.startswith("debussy.timing.")
    )


def test_timing_imports_the_standard_library_alone():
    files = sorted((DOMAIN / "timing").rglob("*.py"))
    assert files
    found = {f.name: outside_the_standard_library(f.read_text()) for f in files}
    assert not any(found.values()), found


def test_the_timing_guard_bites():
    assert outside_the_standard_library("import json\nfrom pathlib import Path\nfrom debussy.timing.record import Recorder") == []
    assert outside_the_standard_library("import httpx") == ["httpx"]
    assert outside_the_standard_library("from debussy.kernel import clock") == ["debussy.kernel"]


@rule
def imported_as_written(nodes: Nodes) -> set[str]:
    """The modules a source imports, as written (`from debussy import git` gives `debussy.git`)."""
    found = {a.name for n in nodes[ast.Import] for a in n.names}
    for n in nodes[ast.ImportFrom]:
        found |= {n.module, *(f"{n.module}.{a.name}" for a in n.names)} if n.module else set()
    return found


def test_the_library_leaves_git_and_the_copies_to_the_upstream():
    # ADR 0088, ADR 0093: what is pulled from a repository (git, the copies in the runtime, the lockfile) is the module library's; the
    # skills' library only reads skills from what it hands back, and no file of Agent runs git.
    assert "debussy.library" in imported_as_written(production()["domain/debussy/agent/installed.py"])
    for path, text in code_of("agent").items():
        assert not {m for m in imported_as_written(text) if m == "debussy.git" or m.startswith("debussy.git.")}, path


# A party (an owner, a requester, a message's sender, a journal line's actor) crosses every view the same way (AGENTS.md, "One rendering
# per thing"): `x`, its key, what a link follows and a filter matches, and `x_name`, what a person reads (`kernel.caller.key`, `shown`).
PARTIES = {"owner", "requester", "sender", "actor"}


def views() -> list[type[BaseModel]]:
    """Every view of every brick and module: the subclasses of `kernel.views.View`, at any depth."""
    for b in [*bricks(), *MODULES]:
        importlib.import_module(f"debussy.{b}")
    found: list[type[BaseModel]] = []
    todo: list[type[BaseModel]] = [View]
    while todo:
        for sub in todo.pop().__subclasses__():
            if sub not in found:
                found.append(sub)
                todo.append(sub)
    return found


def unnamed(models: list[type[BaseModel]]) -> list[str]:
    return sorted(
        f"{m.__module__}.{m.__name__}.{f}" for m in models for f in m.model_fields if f in PARTIES and f"{f}_name" not in m.model_fields
    )


def test_a_party_is_shown_by_its_key_and_its_name_in_every_view():
    assert not (missing := unnamed(views())), "a party without its name (add `<field>_name`, from `shown`):\n" + "\n".join(missing)


def test_the_party_guard_bites():
    class Bare(BaseModel):
        requester: str

    class Named(BaseModel):
        actor: str
        actor_name: str

    assert [x.rsplit(".", 2)[-2:] for x in unnamed([Bare, Named])] == [["Bare", "requester"]]


# A brick above Session reads it through the reads made for it (`find`, `capacity`, `names`, `get`), never through `list`: that is the
# console's page, which counts every session, reads the capacity and sums the spending at each call (AGENTS.md, "What the console
# polls is cheap"), a cost a brick above pays for nothing, on every poll of its own page.


@rule
def pages_read(nodes: Nodes) -> list[int]:
    """The lines of a source that call `list` on the Session brick (`self._sessions.list(…)`, `sessions.list(…)`)."""
    return [
        n.lineno
        for n in nodes[ast.Call]
        if isinstance(n.func, ast.Attribute)
        and n.func.attr == "list"
        and (getattr(n.func.value, "attr", None) or getattr(n.func.value, "id", None)) in ("_sessions", "sessions")
    ]


def test_a_brick_above_session_never_reads_the_consoles_page_of_sessions():
    above = [file for b in [*bricks(), *MODULES] if b != "session" for file in code_of(b).items()]
    found = [f"{path}:{n}" for path, text in above for n in pages_read(text)]
    assert not found, "Sessions.list read by a brick above (use find, capacity or names):\n" + "\n".join(found)


def test_the_page_guard_bites():
    assert pages_read("x = self._sessions.list(owner='card:1').sessions\ny = sessions.list(limit=1).capacity\n") == [1, 2]
    assert pages_read("self._sessions.find(owner='card:1')\nfound = list(x)\nself._store.list()\n") == []


# A brick names only the bricks below it (ADR 0016), in what its code tells a session too: a brick's prompts never name a command of a
# brick or a module above it (`debussy card …` in the Board brick): the brick above writes those words, the composition root hands them
# down, so they change with the commands they name (ADR 0017 A9; since A12 no prompt carries a command to act on at all).


def above(brick: str) -> list[str]:
    """The bricks and modules above `brick` in the layers of the domain."""
    layers = [[m.strip().removeprefix("debussy.") for m in layer.split("|")] for layer in contract("Layers of the domain")["layers"][2:-1]]
    at = next(i for i, layer in enumerate(layers) if brick in layer)
    return [m for layer in layers[:at] for m in layer]


def commands_named(brick: str, source: str) -> list[str]:
    nouns = above(brick)
    found = re.finditer(rf"\bdebussy ({'|'.join(nouns)})\b", source) if nouns else iter(())
    return [m.group(0) for m in found]


# What Card still reads of the stewards that worked on a card (its relations and its receipts, ADR 0065 amended D5): a read of the card's own, by the
# post Board's `post_of` cuts from a thread. Nothing else of a steward is Card's.
CARD_READS_STEWARDS = {"steward_runs"}


THE_STEWARDS = {"post_of", "relief_rank", "reliefs", "Keeper", "Relief", "WatchedCard"}  # what stewards are made of, Board's since ADR 0065


@rule
def defined_in(nodes: Nodes) -> list[str]:
    """The names of the functions and of the classes a source defines."""
    return [n.name for n in [*nodes[ast.FunctionDef], *nodes[ast.ClassDef]]]


@pytest.mark.proves("410:C1")
def test_card_has_no_steward_verb_view_or_naming_rule():
    found = [
        f"{path}: {name}"
        for path, text in code_of("card").items()
        for name in defined_in(text)
        if (not name.startswith("_") and "steward" in name.lower() and name not in CARD_READS_STEWARDS) or name in THE_STEWARDS
    ]
    assert not found, "\n".join(found)


def test_the_guard_of_card_s_stewards_reads_every_function_and_class():
    source = "class Relief: ...\nclass Cards:\n    def relieve_steward(self):\n        def post_of(): ...\n"
    assert sorted(defined_in(source)) == ["Cards", "Relief", "post_of", "relieve_steward"]


@pytest.mark.proves("410:C2")
def test_the_port_of_card_asks_board_no_steward_verb_of_the_past():
    from debussy.card import board

    assert not {"relieve", "end_rotation", "tell", "steward_name", "post_of"} & {*dir(board.Board), *dir(board)}


def test_a_brick_names_no_command_of_a_brick_above_it():
    found = [f"{path}: {c}" for b in [*bricks(), *MODULES] for path, text in code_of(b).items() for c in commands_named(b, text)]
    assert not found, "a brick names a command of a brick above it (let the brick above write it):\n" + "\n".join(found)


def test_the_command_guard_bites():
    assert above("card") == ["instance", "plan", "board"] and "card" in above("session")
    assert above("board") == ["instance", "plan"]
    assert commands_named("card", "`debussy board show --id x` ; `debussy card show`") == ["debussy board"]
    assert commands_named("board", "`debussy card show` ; `debussy board show`") == []
    assert commands_named("board", "`debussy instance about` ; `debussy board show`") == ["debussy instance"]


# Nor does a brick name an option that only the commands of a brick above it take (`--to` of `debussy card write`, in Board's prompts
# and refusals): the console shows those refusals too, where no option means anything. The options are read from the CLI's own apps.
# What a brick names today is listed below, with why: the list only shrinks.
NAMED_ABOVE = {
    # The refusal of a `[persona]` block cites `debussy update notes --from 0.2.0`, the command that gives the note: without `--from`
    # the range starts at the running version and is empty. The agent's file is read by the Agent brick, which words its refusal.
    ("domain/debussy/agent/identity.py", "--from"),
    # The refusals of a journal line (`INVALID TO`) are Card's words, still written by the module Cycle (ADR 0065, D10), and the
    # Director reads them in the console: they cannot name a card command less than they name its option.
    ("domain/debussy/cycle/judge.py", "--to"),
    # The filters `gh issue list` takes, the same words as `debussy board group`'s: the module Git asks GitHub with them, not Board.
    ("domain/debussy/git/github.py", "--assignee"),
    (
        "domain/debussy/git/github.py",
        "--label",
    ),  # the same, for `gh pr list --label` (a pull group's labels): `debussy board group --label` is the group's own name
    ("domain/debussy/git/github.py", "--milestone"),
    ("domain/debussy/git/github.py", "--state"),
    # Git's own flag, `git checkout --detach`, which the module Git passes to git: the word is the same as `debussy run --detach`'s.
    ("domain/debussy/git/repository.py", "--detach"),
    # Claude Code's own flag, `--agent <id>`, which its adapter passes to `claude`: the word is the same as `debussy board recruit`'s.
    ("domain/debussy/session/claude.py", "--agent"),
    # Mistral Vibe's own flag, `--agent <name>`, which its adapter passes to `vibe` (the profile of the agent's instructions and skills).
    ("domain/debussy/session/vibe.py", "--agent"),
}


def cli_options(module: str) -> set[str]:
    """The long options the commands of `debussy <module>` take, read from its typer app."""
    if not (CLI / f"{NOUNS.get(module, module)}.py").is_file():
        return set()  # a module with no command of its own (Artefact: deposited on a card, by `debussy card artifact`)
    command = typer.main.get_command(importlib.import_module(f"debussy_cli.{NOUNS.get(module, module)}").app)
    return {o for c in getattr(command, "commands", {}).values() for p in c.params for o in p.opts if o.startswith("--")}


def options_named(source: str, options: set[str]) -> list[str]:
    return sorted({o for o in options if o in source and re.search(rf"(?<![\w-]){re.escape(o)}(?![\w-])", source)})


def test_a_brick_names_no_option_that_only_a_brick_above_it_takes():
    every = [*bricks(), *MODULES]
    taken = {b: cli_options(b) for b in every}
    found = set()
    for b in every:
        theirs = set().union(*(taken[a] for a in above(b))) - set().union(*(taken[x] for x in every if x not in above(b)))
        found |= {(path, o) for path, text in code_of(b).items() for o in options_named(text, theirs)}
    assert found - NAMED_ABOVE == set(), "a brick names an option of a brick above it (let the brick above write it)"
    assert NAMED_ABOVE - found == set(), "no longer named: remove it from NAMED_ABOVE"


def test_the_option_guard_bites():
    assert {"--anytime", "--url"} <= cli_options("card") and "--anytime" not in cli_options("board")
    assert options_named("répond à `x` (`--to` : la place) ; un lien : `--url`, pas `--file`", {"--to", "--url"}) == ["--to", "--url"]
    assert options_named("--top, x--to, --to-do", {"--to"}) == []


# The words one brick says for another, below it, stay the same: Board knows in advance the kinds of line a card's journal is written
# with (`CORE_KINDS`, which a card type may not declare again), and Agent names its agents and their efforts as Session names sessions.


def test_the_words_a_brick_below_knows_in_advance_are_the_brick_aboves():
    import debussy.agent.identity as agent_roles
    import debussy.agent.model as agent_model
    import debussy.session.model as session_model
    from debussy.board import CORE_KINDS
    from debussy.card import ENTRY_KINDS
    from debussy.session import Effort

    assert set(CORE_KINDS) == set(ENTRY_KINDS)
    assert agent_model.NAME.pattern == session_model.NAME.pattern  # a kind's word is the kernel's, once (`kernel.caller.KIND`)
    assert {"", *agent_roles.EFFORTS} == set(typing.get_args(Effort.__value__))


# A brick's interface is what its callers use, no more (a deep module): every name a brick or a module exports (`__all__`), and every
# public verb of its service, has a user in production code outside it (another brick, the composition root, an edge). What only the
# tests use is listed below, with why: the lists only shrink.
FOR_TESTS = {
    "session": {
        "FakeAgent",
        "RateWindowView",
    },  # the runner the World runs sessions with; a rate window a test builds
    "agent": {
        "Agent",
        "parse_agent",
    },  # an agent a test declares or reads (the grammar is not Board's: ADR 0067)
    # the World's board files; what a test asserts against (roles, look, limits, the kinds Card writes)
    "board": {
        "BoardFiles",
        "STEWARD_ROLE",
        "HANDLER_ROLE",
        "ICONS",
        "COLORS",
        "CAPACITY_MAX",
        "CORE_KINDS",
    },
    "card": {"ENTRY_KINDS"},  # pinned to Board's CORE_KINDS
    "host": {"Reading", "Sensor"},  # what the World's machine says, and the temperatures it gives
    "queue": {"FakeExecutor"},  # the executor of tests: nothing runs, a test plays the jobs
    "account": set(),
    "instance": set(),
    "runtime": {"UPSTREAM"},  # Debussy's repository, played
}
FOR_TESTS["artifact"] = set()
FOR_TESTS["journal"] = set()
FOR_TESTS["ids"] = set()
FOR_TESTS["worksite"] = set()
FOR_TESTS["library"] = set()
FOR_TESTS["documents"] = set()
FOR_TESTS["plan"] = set()
FOR_TESTS["runners"] = {
    "PROTOCOL",
    "HubInMemory",
    "Serve",
}  # the runner's half before its CLI: HubHttp, HubInMemory, Performer, Serve and serve; the Hub's id and the protocol number; Joined, RunnerView and Taken left it with the door, which answers with them
FOR_TESTS["cycle"] = {"Doing"}  # what a card is doing, which a test asserts against
FOR_TESTS["timing"] = {"Recorder"}  # what `wire` gives, which a test names to pass it on; the edges keep it unnamed
FOR_TESTS["git"] = {
    "IssueProject",
}  # an issue's place on a project, which the World's GitHub plays
VERBS_FOR_TESTS: dict[str, set[str]] = {
    "library": {
        "head",
        "offers",
        "plug",
        "unplug",
    },  # the upstream's own, read by the catalogue of skills (`library/skills.py`) beside it, which Agent's library used from outside; a test plugs a source by them
    "board": {
        "watch",
    },  # `Posts.watch` is read by Board's own task pass; the tests read a board's watch post by it
    "cycle": {
        "staged"
    },  # the artifacts of a type filed by stage, read by the cycle's own views alone; it passed for used while Card's journal had a reader of a `staged` line of the same name, which Board has now
    "runners": set(),  # the orders: Session writes, reads and proves them, and its performer pushes them
}  # `deposit` is the CLI's verb since it deposits a set


def exported(module: str) -> list[str]:
    tree = ast.parse((DOMAIN / module / "__init__.py").read_text(encoding="utf-8"))
    [names] = [n.value for n in tree.body if isinstance(n, ast.Assign) and any(getattr(t, "id", None) == "__all__" for t in n.targets)]
    return [e.value for e in ast.walk(names) if isinstance(e, ast.Constant) and isinstance(e.value, str)]


@rule
def names_used_of_each(nodes: Nodes) -> dict[str, frozenset[str]]:
    """The names a source uses of each `debussy.<module>`: imported from its package, or read on it (`account.wire`)."""
    used, read = defaultdict[str, set[str]](set), defaultdict[str, set[str]](set)
    for n in nodes[ast.Attribute]:
        if isinstance(n.value, ast.Name):
            read[n.value.id].add(n.attr)
        elif isinstance(n.value, ast.Attribute) and isinstance(n.value.value, ast.Name) and n.value.value.id == "debussy":
            used[n.value.attr].add(n.attr)
    for n in nodes[ast.ImportFrom]:
        for a in n.names:
            if n.module == "debussy":
                used[a.name] |= read[a.asname or a.name]
            elif n.module and n.module.startswith("debussy."):
                used[n.module.removeprefix("debussy.")].add(a.name)
    return {module: frozenset(names) for module, names in used.items()}


def names_used(module: str, source: str) -> frozenset[str]:
    return names_used_of_each(source).get(module, frozenset())


def done_in(source: str) -> set[str]:
    """What `source` does with anything, each once: `.verb(` what it calls, `.verb` what it reads; and the same through what holds it
    (`.lots.talk(` for `h.lots.talk(…)`, `h._lots.talk(…)` or `lots.talk(…)`), so that a verb is told from its homonyms,
    but those of a holder of the same name in another brick (`cards.merges.merge`, `assignments.merges.merge`): it compares words."""
    return {*re.findall(r"\.\w+\(?", source), *(f".{x}" for x in re.findall(r"\b_?(?=([a-z]\w*\.\w+\(?))", source))}


def held_as(module: str) -> dict[str, str]:
    """The public attribute a class of `module` holds each interface of its own in, by its class: `self.lots = BoardLots(…)`."""
    return {c: a for text in code_of(module).values() for a, c in re.findall(r"\bself\.([a-z]\w*) = ([A-Z]\w*)\(", text)}


# A name a module binds is read by production, or it is dead code, whether a package exports it or not.
NAMED_BY_TESTS = {
    "cli/debussy_cli/stack.py:listeners": "the listeners of the ports, which a test reads to see the stack came down",
    "cli/debussy_cli/stack.py:LINT_TOOLS": "the tools of the lint step, pinned by a test against the console's package.json",
    "domain/debussy/board/grammar.py:CORE_KEYS": "the keys the grammar knows of itself, pinned by a test against the templates",
    "domain/debussy/queue/model.py:STATES": "the states of a job, which a test pins against the ledger's",
}


@rule
def names_bound_and_read(nodes: Nodes) -> tuple[frozenset[str], frozenset[str], frozenset[str], frozenset[str], frozenset[str]]:
    """The names a source reads (as a name or an attribute), those it imports, those it imports under another name, those it binds at its
    head (function, class, constant, type alias; a decorated function aside) and those of its `__all__`."""
    read = {n.id for n in nodes[ast.Name] if not isinstance(n.ctx, ast.Store)} | {n.attr for n in nodes[ast.Attribute]}
    imported = {n.name.rpartition(".")[2] for n in nodes[ast.alias]}
    renamed = {n.name.rpartition(".")[2] for n in nodes[ast.alias] if n.asname not in (None, n.name)}
    bound, listed = set[str](), set[str]()
    for n in nodes[ast.Module][0].body:
        if isinstance(n, ast.ClassDef) or (isinstance(n, ast.FunctionDef | ast.AsyncFunctionDef) and not n.decorator_list):
            bound.add(n.name)
        elif isinstance(n, ast.TypeAlias):
            bound.add(n.name.id)
        elif isinstance(n, ast.Assign | ast.AnnAssign):
            targets = [t.id for t in (n.targets if isinstance(n, ast.Assign) else [n.target]) if isinstance(t, ast.Name)]
            bound.update(targets)
            if "__all__" in targets and n.value:
                listed |= {e.value for e in ast.walk(n.value) if isinstance(e, ast.Constant) and isinstance(e.value, str)}
    return frozenset(read), frozenset(imported), frozenset(renamed), frozenset(bound), frozenset(listed)


def nameless(sources: dict[str, str], offered: set[str]) -> set[str]:
    """`path:name` of each name a module of `sources` binds at its head (function, class, constant, type alias) that no source reads: not
    as a name, an attribute or an import (a package's plain re-export is none). Aside: the names `offered` to the extensions, those of an
    `__all__`, the `__x__`, the decorated functions. It compares words: a homonym read elsewhere hides a dead name."""
    read, bound, kept = set[str](), list[tuple[str, str]](), set(offered)
    for path, source in sources.items():
        reads, imported, renamed, head, listed = names_bound_and_read(source)
        read |= reads | (renamed if path.endswith("__init__.py") else imported)
        bound += [(path, name) for name in head]
        kept |= listed
    return {f"{path}:{name}" for path, name in bound if name not in read | kept and not name.startswith("__")}


def test_every_name_of_a_module_has_a_user():
    files = [*DOMAIN.rglob("*.py"), *CLI.rglob("*.py"), *GATEWAY.rglob("*.py")]
    sources = {p.relative_to(CORE).as_posix(): p.read_text(encoding="utf-8") for p in files if "__pycache__" not in p.parts}
    found = nameless(sources, {x.rpartition(".")[2] for x in offered_part()})
    dead, stale = sorted(found - NAMED_BY_TESTS.keys()), sorted(NAMED_BY_TESTS.keys() - found)
    assert not dead, "named by nothing in production (delete it, or list it in NAMED_BY_TESTS with why):\n" + "\n".join(dead)
    assert not stale, "in NAMED_BY_TESTS, but read by production or gone:\n" + "\n".join(stale)


@pytest.mark.proves("654:C4")
def test_the_module_name_guard_bites():
    lone = {"a/__init__.py": "from a.m import gone", "a/m.py": "def gone(): ...\nGONE = 1\ntype Gone = int\nclass Lost: ..."}
    assert nameless(lone, set()) == {"a/m.py:gone", "a/m.py:GONE", "a/m.py:Gone", "a/m.py:Lost"}
    assert nameless(lone | {"b.py": "from a.m import Lost\ngone(a.GONE, Gone)"}, set()) == set()
    assert nameless({"a.py": "__all__ = ['x']\ndef x(): ...\ndef y(): ...\n@route\ndef z(): ..."}, {"y"}) == set()


def interface_unused(
    exports: list[str],
    used: set[str],
    verbs: list[str],
    done: Collection[str],
    kept: set[str],
    kept_verbs: set[str],
    properties: frozenset[str] = frozenset(),
) -> list[str]:
    """What an interface offers that nothing outside uses (`exports` against `used`, `verbs` against what is `done` outside: a method is
    called, `.verb(`, a property is read, `.verb`; one of an interface held in an attribute is said with it, `lots.talk`), but what is `kept`
    for the tests; and what is kept but used, or no longer offered."""
    names = [x for x in exports if not x.startswith("SCHEMA_")]
    found = [f"{x}: exported, used by nothing outside" for x in names if x not in used and x not in kept]
    found += [f"{x}: kept for the tests, but used outside or not exported" for x in sorted(kept) if x in used or x not in names]
    idle = {v for v in verbs if f".{v}(" not in done and not (v.rpartition(".")[2] in properties and f".{v}" in done)}
    found += [f"{v}(): a verb nothing outside calls" for v in sorted(idle - kept_verbs)]
    return found + [f"{v}(): kept for the tests, but called outside or gone" for v in sorted(kept_verbs - idle)]


def test_every_name_and_verb_of_an_interface_has_a_user_outside():
    done = {path: done_in(text) for path, text in production().items()}
    found = []
    for module in interfaces():
        outside, at = code_outside(module), held_as(module)
        unused = interface_unused(
            exported(module),
            set().union(*(names_used(module, text) for text in outside.values())),
            sorted({f"{at[c]}.{verb}" if c in at else verb for c, _, verb in (v.partition(".") for v in verbs(module))}),
            set().union(*(done[path] for path in outside)),
            FOR_TESTS[module],
            VERBS_FOR_TESTS.get(module, set()),
            properties(module),
        )
        found += [f"debussy.{module}: {x}" for x in unused]
    assert not found, "\n".join(found)


def test_the_usage_guard_reads_every_verb_the_pin_counts(monkeypatch):
    """A public verb added to `Personas`, which the fonds holds and no production code outside the library calls, fails the guard."""
    from debussy.library.personas import Personas

    monkeypatch.setattr(Personas, "invented", lambda self: None, raising=False)
    verbs.cache_clear()
    try:
        assert "Personas.invented" in verbs("library")
        unused = interface_unused(
            exported("library"), set(exported("library")), [v.partition(".")[2] for v in verbs("library")], set(), set(), set()
        )
        assert "invented(): a verb nothing outside calls" in unused
    finally:
        monkeypatch.undo()
        verbs.cache_clear()


def test_the_interface_guard_bites():
    assert names_used("host", "from debussy.host import Host, wire\nfrom debussy import account\naccount.wire(x)") == {"Host", "wire"}
    assert names_used("account", "from debussy import account as a\na.wire(x)\nb.quota") == {"wire"}
    done = done_in("h.now()")
    assert interface_unused(["Host", "Probe", "SCHEMA_V1", "wire"], {"Host"}, ["now"], done, set(), set()) == [
        "Probe: exported, used by nothing outside",
        "wire: exported, used by nothing outside",
    ]
    assert interface_unused(["Host", "Reading"], {"Host"}, ["now", "sample"], done, {"Reading"}, set()) == [
        "sample(): a verb nothing outside calls"
    ]
    # a property is used by its read, a method by its call; a verb nobody touches fails, `Personas` is not exempt
    read = done_in("h.now()\nx = h.weighed")
    assert interface_unused(["Host"], {"Host"}, ["now", "weighed"], read, set(), set(), frozenset({"weighed"})) == []
    assert interface_unused(["Host"], {"Host"}, ["now", "weighed"], read, set(), set()) == ["weighed(): a verb nothing outside calls"]
    assert interface_unused(["Host"], {"Host"}, ["now", "weighed"], done, set(), set(), frozenset({"weighed"})) == [
        "weighed(): a verb nothing outside calls"
    ]
    # a verb of an interface held in an attribute is used through it: another's homonym is not its use
    held = held_as("board")
    assert (held["BoardLots"], held["BoardPace"], held["BoardIssueGroups"]) == ("lots", "pace", "issue_groups")
    assert interface_unused(["Host"], {"Host"}, ["lots.talk"], done_in("h().lots.talk()"), set(), set()) == []
    assert interface_unused(["Host"], {"Host"}, ["lots.talk"], done_in("h._lots.talk()"), set(), set()) == []
    assert interface_unused(["Host"], {"Host"}, ["lots.talk"], done_in("h.recruits.talk()"), set(), set()) == [
        "lots.talk(): a verb nothing outside calls"
    ]
    assert interface_unused(["Host"], {"Host"}, ["now"], done, {"Gone"}, {"now"}) == [
        "Gone: kept for the tests, but used outside or not exported",
        "now(): kept for the tests, but called outside or gone",
    ]


# An interface grows by decision, never by drift: each brick's and module's interface (its `__all__` names and its verbs) is counted and pinned.
# A count that moves fails: lower the pin when it shrinks, raise it only in a commit that says why. A verb is a public method (or property) of a class a caller can reach;
# a view (pydantic) and a Protocol (a port) are walked through, not counted, and a function the package exports is a name, not a verb.
INTERFACE = {
    "session": (
        69,  # card 671: + `SCHEMA_V31`, the flag that says a stopped run's servers were kept; UX 48: + `SCHEMA_V28` (a report's run); card 661: + `SCHEMA_V29`, the request of a session that leaves; + `SCHEMA_V30`, the ledger's entry that lets the lists of sessions be cut and counted on an index
        39,  # card 671: + `Sessions.calls`, what the runs of a day called; card 661: + `leave`, the last run a session is asked for before its relief; `SessionState.said` and `.awaits`, fields until then, are worked out when asked; `SessionState.of` is gone
    ),
    "agent": (
        70,  # card 671: + `AgentCalls`, the day's calls under their agent, which the gateway answers with; card 677: + `Player`, who plays a session; card 661: + `Leave`, that request through the one door `tell`; + `SCHEMA_V16`, the ledger's entry that finds a page of the assignments and a thread by an index
        60,  # card 671: + `AgentTrace.calls`, the skills and MCP servers of a day for the Network page; card 677: + `Chains.players`, the agents a version's signatures name, many sessions in one read; the five verbs of `Assignments.chains` (`Chains`), the five of `Assignments.connectors` (`Connections`), the six of `Assignments.trace` (`AgentTrace`) and the one of `Assignments.merges` (`Merges`) among them, moved from `Assignments`; card 663: `Assignments.rethread`, a lot's conversations follow its name; card 661: + `handover`, what a relief hands over, apart from `last_said` that the console reads; + `filed`: the setup counts the agents the instance declares, without reading what each of them cost
    ),
    "board": (
        87,  # card 677: + `BoardVersions`, what the versions route answers; card 670 (T1): + `SCHEMA_V25`, the signed switch of a routine
        # card 647 (T1): + `SCHEMA_V24`, the ledger's entry that lets a lot be abandoned
        79,  # card 677: + `Boards.versions`, the history of a board's file; the nine verbs of `Boards.pace` (`BoardPace`) and the four of `Boards.issue_groups` (`BoardIssueGroups`) among them, moved from `Boards`; card 663: + `Boards.lots.rename`, the gesture that renames a lot; UX 50: + `Rules.codes`, whether a board's cards move code forward (a card of design has no Diff to show); + `Boards.issue_groups.on_every_board`,
        # every board's groups in one read, for the plan: the list, light, no longer says them
    ),
    "card": (
        123,  # `CardHead`, what a list of many shows of a card (its brief aside), which the CLI prints a line of; card 670: + `SCHEMA_V34`, the card that chose; + `BoardDoing`,
        # the Home's cards of a board in the few words its list draws, read with what `waiting` and `awaiting` read of them
        78,  # card 642: `Cards.split` gone ; card 641: `Change.blocked` ; card 642: `Change.parented`, the one gesture on the mother-daughter link ; card 663: `Cards.relot`, a renamed lot's cards follow it in Board's transaction; + `BoardReads.doing`, the same
    ),
    "host": (
        9,
        3,
    ),
    "plan": (
        23,  # ADR 0126: + `PlanCounts`
        14,  # ADR 0126: + `Plan.counts`, what waits in the plan, which the console says on every page: it read the whole plan for it, 64 KB
    ),
    "queue": (
        26,
        14,
    ),
    "account": (
        20,  # ADR 0126: + `SCHEMA_V7`, what Claude Code last said of its account, which a page is drawn on
        21,
    ),
    "instance": (
        27,  # ADR 0126: + `ConversationCounts`
        42,  # ADR 0126: + `Keeper.conversation_counts`, how many conversations wait for the Director, which the console says on every page: it read them all for it, 41 KB
    ),
    "runtime": (
        13,
        19,
    ),
    "artifact": (
        38,
        14,
    ),
    "ids": (
        4,
        4,
    ),
    "journal": (
        17,
        8,
    ),
    "git": (
        56,  # card 677: + `history`, the commits of one file, which Board shows as its versions
        5,
    ),
    "cycle": (
        61,  # UX 104, 107: + `WaitedOn`, what a card waits for as data, which each edge writes in its reader's language
        105,  # card 642: `CycleRules.parent_type` gone ; UX 77: a post is data, its French sentence (`Cycle.post`, `CycleRules.post`) is gone ; card 642: `CycleRules.sub_card_gates`, what a new sub-card makes news again; `CycleRules.clamp` gone, a mother no longer follows her sub-cards; card 641: `blockers`, what a card's linked cards are to its board, `lost`, those that will not arrive, `blocked`, whether a
        # card waits for them alone, then `waits` and `unblocks`, what the screens say of linked cards (`Cycle`, `CycleRules`), then `arrived`, the cards a page says arrived, which `waits` cannot
        # tell once the gate is passed
    ),
    "timing": (6, 0),
    "library": (
        21,  # UX 64: + `flat`, the one rule of where an avatar is kept, come down from Agent: the persona's view and Agent both need it
        68,  # ADR 0126: + `Skills.refs`, the names of the libraries plugged in: the setup, which the Home waits for, asks no more, where `sources` walks the copy of each and runs git in it
    ),
    "documents": (
        6,
        7,
    ),
    "runners": (
        17,
        23,
    ),
    "worksite": (
        5,
        20,
    ),
}


# The edges' tests grow by decision: what a brick does is proved by its own tests and the contract case of each verb, so an edge's file proves only what the edge does.
# Each file of `core/cli/tests/` and `core/gateway/tests/` has its line count pinned, one pin a file so that two changes rarely meet on a line.
# A count that moves fails: lower the pin when a file shrinks; raise it only in a commit that says why the file must grow.
EDGE_TESTS: dict[str, int] = {
    "cli/tests/cli_harness.py": 211,
    "cli/tests/test_account_cli.py": 170,
    "cli/tests/test_account_vibe_cli.py": 120,
    "cli/tests/test_account_vibe_quota_cli.py": 52,
    "cli/tests/test_agent_cli.py": 757,
    "cli/tests/test_agent_merge_cli.py": 57,
    "cli/tests/test_board_cli.py": 1038,  # card 665: the case of `rename-lot` saying the steward was not told; card 670 (T3): + the case of a routine that arms, said and held by the bound; card 670 (T1): + the case of `routine off --why`, said and refused on two lines; card 661: a relief by the pass takes two syncs, the last run between them; card 663 (T1): `rename-lot` done, and refused to a session; card 664: the case of `board show` saying what a lot means, on one line and on several; card 647 (T1): the three exclusive options and `--abandoned` in the lot's cases
    "cli/tests/test_board_delete_cli.py": 49,
    "cli/tests/test_board_queue_share_cli.py": 28,
    "cli/tests/test_brand.py": 105,
    "cli/tests/test_card_cli.py": 2297,  # card 670: a routine's card arms with `--why`; `issues` says the past card and what is left, `show` who picked and why; card 642: `create --parent`, the sub-card born and whose link it is on `show`; `card parent`, attach, detach and one of `--to`/`--off` ; card 641: `card block`, its refusals by exit code; `create --blocked-by`, both ends and the gate on `show`
    "cli/tests/test_card_clone_cli.py": 166,
    "cli/tests/test_card_recap_cli.py": 49,
    "cli/tests/test_card_recipe_cli.py": 109,
    "cli/tests/test_card_request_cli.py": 38,  # + the case of `--last` (card 669): no text, and its refusal
    "cli/tests/test_card_split_cli.py": 57,  # card 642: the verb gone, what `card show` says of the link
    "cli/tests/test_checkout.py": 685,  # the full track's third lane
    "cli/tests/test_cli.py": 1480,  # + a start keeps the console to itself while it prepares it, and no longer once it serves ; one line more: `start` is loaded before `init_ledger` is patched, or a later test of the worker meets the patch
    "cli/tests/test_cli_root.py": 183,  # a command's tree is built once, the relevé naming it too, kept by what it is built from, its help option by the root's names
    "cli/tests/test_contract_cli.py": 267,  # card 642: `card split` gone; card 663 (T1): + the contract case of `board rename-lot` (exit 1, an unknown lot); card 642: + the contract case of `card parent` ; card 641: + the contract case of `card block` ; card 568 (T2): + the contract case of `card lot` (exit 2, an unknown lot);  # card 568 (T1): the contract cases of `board lot` and `board unlot`  # card 541 (T1): `help` is proved in test_help_cli.py ; card 545: + the case of `card publish`
    "cli/tests/test_director_cli.py": 125,
    "cli/tests/test_help_cli.py": 389,  # card 642: the topic `questions` says a written question holds nothing
    "cli/tests/test_host_cli.py": 67,
    "cli/tests/test_instance_agents_cli.py": 204,
    "cli/tests/test_instance_align_cli.py": 151,
    "cli/tests/test_instance_avatars_cli.py": 85,
    "cli/tests/test_instance_personas_cli.py": 72,
    "cli/tests/test_instance_publish_cli.py": 79,  # card 662: a conflict calls the Instance Steward, from `instance publish` and from `update apply`
    "cli/tests/test_journal_cli.py": 97,
    "cli/tests/test_ledger_floor_cli.py": 32,
    "cli/tests/test_library_cli.py": 31,
    "cli/tests/test_names_cli.py": 58,
    "cli/tests/test_no_id_on_creation.py": 87,
    "cli/tests/test_plan_cli.py": 159,
    "cli/tests/test_relay.py": 117,
    "cli/tests/test_run_cli.py": 305,
    "cli/tests/test_runner_cli.py": 101,
    "cli/tests/test_session_ceilings_cli.py": 76,
    "cli/tests/test_session_transcript_cli.py": 57,
    "cli/tests/test_site_commands.py": 103,
    "cli/tests/test_skill_cli.py": 196,
    "cli/tests/test_start_waiter.py": 352,
    "cli/tests/test_stack.py": 1262,
    "cli/tests/test_timing_cli.py": 214,
    "cli/tests/test_update_installed.py": 248,
    "cli/tests/test_update_notes_cli.py": 25,
    "gateway/tests/gateway_harness.py": 150,  # `Asked`: a gateway without a door is asked in the test's own thread; the contract drawn once a run, a warning an error
    "gateway/tests/test_account_gateway.py": 108,
    "gateway/tests/test_account_vibe_gateway.py": 59,
    "gateway/tests/test_account_vibe_quota_gateway.py": 55,
    "gateway/tests/test_agent_gateway.py": 811,
    "gateway/tests/test_board_delete_gateway.py": 15,
    "gateway/tests/test_board_gateway.py": 607,  # card 670 (T1): + `{on, why}` crosses and a two-line reason is 422; card 663 (T1): + the rename route in the lots contract case (200, 404, 409, 422); card 647 (T1): the lots contract case also says the third state and refuses an unknown one; card 586 (T2): the steward's conversations read at their own route; card 568 (T2): + one contract test for the lots routes (set, land, remove, 422 and 404); the gateway always acts as the Director, so a session's refusal is the domain's test
    "gateway/tests/test_card_gateway.py": 1171,  # card 584 (T2): + one contract test for `?lot=` on GET /cards and GET /cards/board/{board} (it reaches the brick; 422 without a board);  # card 568 (T2): + one contract test for POST /cards/{id}/lot (200, 422 unknown, 409 landed, 404, detach); the role rules are the domain's tests;  # card 554 (T2): + the route that tidies a clone, its 409 (a stand-in verb that refuses, the mapping alone) and its 404 (one test), its row in the contract; card 544 (T1): + 1 line, the answers come before the verdict (not receivable while a questionnaire waits);  # card 536 (T1): + the two tests of the wish on POST /cards/{id}/demand
    "gateway/tests/test_changes_gateway.py": 114,  # ADR 0126: a write says the mark it leaves, none when refused; a GET says the mark it was read at, the one /changes sends, to a caller the door knew alone (ADR 0087, amended); the Watch reads the mark in the loop, but the first, which opens the ledger, in a thread
    "gateway/tests/test_cli_gateway.py": 222,  # the folder of the files a run sent is thrown away once its command is over
    "gateway/tests/test_cli_launcher.py": 372,
    "gateway/tests/test_contract_gateway.py": 408,  # card 671: + the case of GET /assignments/calls; card 677: + the case of GET /boards/{id}/versions; ADR 0126: + the two cases of what the sidebar counts, GET /plan/counts and GET /instance/conversations/counts; + the case of GET /cards?paused=true, the filter « Gelées » of the cards' page, which the console no longer computes; card 663: + the case of POST /boards/{id}/lots/{lot}/rename; card 652 (T2): + the case of POST /instance/align, the route the repository pill takes; card 641: + the case of POST /cards/{id}/block, the route the cross of a card's page takes; + the case of GET /cards/of-boards, the home's one read
    "gateway/tests/test_director_gateway.py": 469,  # the door reads the key and the logins once a request
    "gateway/tests/test_extension_gateway.py": 94,
    "gateway/tests/test_gateway.py": 733,  # the contract is drawn without a warning, its views built on first use; the server wakes once a second at rest, stops at once when asked, quietly on a Ctrl-C (main serves through it), with no access log
    "gateway/tests/test_host_gateway.py": 20,
    "gateway/tests/test_hub_http.py": 151,
    "gateway/tests/test_instance_draft_gateway.py": 82,
    "gateway/tests/test_journal_gateway.py": 70,
    "gateway/tests/test_kept_gateway.py": 451,  # ADR 0126: an answer given again while the ledger stands, and when it is not: its mark moved or unknown, a file's alone, its age, its caller, a run's stream read with it; its one reading for all, of what no mark tells too, its failure with it; what tells it from another; the last one given to a page's render though the ledger moved, and when it is not: a Director's act, a reading begun before it, its age, what a page reads fresh; that of what no mark tells, given to a page's render alone; its reader's alone, and how many are kept; what the last pages were drawn on, read again by the gateway itself once the ledger moved, before it is too old, as its reader; what fails is said and asked no more; how many are kept ready
    "gateway/tests/test_lanes_gateway.py": 306,  # the readers' lane (ADR 0095 D4, amended): its turns, its lease, what goes beside, its guard; what is answered on the loop, and how little each of them reads; a route drawn once, when it is first read, whichever threads read it; one FastAPI refuses to draw says why to each; the ledger's reads answer while the history of the skills is read; a request tries the patterns of the routes that open as its path alone, once each
    "gateway/tests/test_logins_gateway.py": 148,
    "gateway/tests/test_palette_gateway.py": 53,
    "gateway/tests/test_plan_gateway.py": 129,
    "gateway/tests/test_plan_issues_gateway.py": 47,
    "gateway/tests/test_queue_gateway.py": 156,
    "gateway/tests/test_runners_door.py": 105,
    "gateway/tests/test_runners_gateway.py": 157,
    "gateway/tests/test_session_ceilings_gateway.py": 60,
    "gateway/tests/test_style_gateway.py": 46,
    "gateway/tests/test_timing_gateway.py": 111,  # the pure ASGI middlewares: a stream is timed to the start of its answer, as with call_next
}


def size_moved(sizes: dict[str, tuple[int, int]], pinned: dict[str, tuple[int, int]]) -> list[str]:
    found = []
    for module, (names, verbs) in sizes.items():
        if module not in pinned:
            found.append(f"debussy.{module}: its interface's size is not pinned (INTERFACE)")
        elif names > pinned[module][0] or verbs > pinned[module][1]:
            found.append(
                f"debussy.{module}: {names} names and {verbs} verbs, {pinned[module]} pinned: an interface grows by decision, its pin raised "
                "in a commit that says why"
            )
        elif (names, verbs) != pinned[module]:
            found.append(f"debussy.{module}: {names} names and {verbs} verbs, {pinned[module]} pinned: it shrank, lower its pin")
    return found


def edge_test_sizes() -> dict[str, int]:
    return {
        f"{edge}/tests/{path.relative_to(CORE / edge / 'tests').as_posix()}": len(path.read_text().splitlines())
        for edge in ("cli", "gateway")
        for path in sorted((CORE / edge / "tests").rglob("*.py"))
    }


def lines_moved(sizes: dict[str, int], pinned: dict[str, int]) -> list[str]:
    found = []
    for name, lines in sizes.items():
        if name not in pinned:
            found.append(f"{name}: its size is not pinned (EDGE_TESTS)")
        elif lines > pinned[name]:
            found.append(
                f"{name}: {lines} lines, {pinned[name]} pinned: an edge's tests grow by decision, its pin raised in a commit that says why"
            )
        elif lines != pinned[name]:
            found.append(f"{name}: {lines} lines, {pinned[name]} pinned: it shrank, lower its pin")
    found.extend(f"{name}: pinned (EDGE_TESTS) but gone, drop its pin" for name in pinned if name not in sizes)
    return found


@functools.cache
def expression_nodes(text: str) -> tuple[ast.AST, ...]:
    """Every node of the expression `text`, parsed once for a worker: the same annotations come back for every class; none when it is no
    expression."""
    try:
        return tuple(ast.walk(ast.parse(text, mode="eval")))
    except SyntaxError:
        return ()


def classes_named(text: str, scope: dict[str, Any]) -> list[type]:
    """The classes an annotation or an expression names, read in the names of its module (what does not resolve there names none)."""

    def value(node: ast.AST) -> Any:
        if isinstance(node, ast.Attribute):
            return getattr(value(node.value), node.attr, None)
        return scope.get(node.id) if isinstance(node, ast.Name) else None

    nodes = expression_nodes(text.strip())
    quoted = [c for n in nodes if isinstance(n, ast.Constant) and isinstance(n.value, str) for c in classes_named(n.value, scope)]
    return [v for v in map(value, nodes) if isinstance(v, type)] + quoted


def public_methods(cls: type) -> dict[str, Any]:
    """The public methods of a class, properties among them: its own and those it inherits, the standard library's aside."""
    found: dict[str, Any] = {}
    for c in cls.__mro__:
        if c.__module__.partition(".")[0] not in sys.stdlib_module_names:
            for name, v in vars(c).items():
                if name.startswith("_"):
                    continue  # not even looked at: pydantic builds a whole model when one of its own is read
                function = getattr(v, "__func__", None) or getattr(v, "fget", None) or getattr(v, "func", None) or v
                if inspect.isfunction(function):
                    found.setdefault(name, function)
    return found


def attributes_of(cls: ast.ClassDef) -> list[str]:
    """What says the classes a class holds in its public attributes: the annotations of its body, and for each `self.x = …` of its
    methods, the value, the annotations of the parameters it reads, and its own annotation."""
    texts = [ast.unparse(n.annotation) for n in cls.body if isinstance(n, ast.AnnAssign) and not ast.unparse(n.target).startswith("_")]
    for method in (n for n in cls.body if isinstance(n, ast.FunctionDef)):
        given = {a.arg: ast.unparse(a.annotation) for a in [*method.args.args, *method.args.kwonlyargs] if a.annotation}
        for n in ast.walk(method):
            if not isinstance(n, (ast.Assign, ast.AnnAssign)) or n.value is None:
                continue
            for t in n.targets if isinstance(n, ast.Assign) else [n.target]:
                into = t.elts if isinstance(t, ast.Tuple) else [t]
                each = isinstance(n.value, ast.Tuple) and len(n.value.elts) == len(into)  # `self.a, self._b = a, b`: each its own
                values = n.value.elts if isinstance(n.value, ast.Tuple) and each else [n.value] * len(into)
                for target, value in zip(into, values, strict=True):
                    if isinstance(target, ast.Attribute) and ast.unparse(target.value) == "self" and not target.attr.startswith("_"):
                        texts += [ast.unparse(value), *(given[x.id] for x in ast.walk(value) if isinstance(x, ast.Name) and x.id in given)]
                        texts += [ast.unparse(n.annotation)] if isinstance(n, ast.AnnAssign) else []
    return texts


@functools.cache
def attributes(module: ModuleType) -> dict[int, list[str]]:
    """The `attributes_of` each class of `module`, wherever it is defined, by its first line, a decorator's when it has one. No `rule`: the
    report's step asks this of each tree, and none of the rules."""
    classes = [n for n in ast.walk(ast.parse(inspect.getsource(module))) if isinstance(n, ast.ClassDef)]
    return {min([n.lineno, *(d.lineno for d in n.decorator_list)]): attributes_of(n) for n in classes}


@functools.cache
def held(cls: type) -> list[type]:
    """The classes a class holds in its public attributes: those its `attributes` name, among the names of its module."""
    module = sys.modules[cls.__module__]
    return [c for text in attributes(module)[vars(cls)["__firstlineno__"]] for c in classes_named(text, vars(module))]


def counted_classes(start: list[Any], package: str) -> list[type]:
    """The classes whose verbs a caller reaches from `start`: those of `package` among `start`, those they hold in a public attribute or
    return from a verb, and so on; a view and a Protocol are walked through, never counted."""
    todo, seen = list(start), dict[type, None]()
    while todo:
        c = todo.pop(0)
        if isinstance(c, type) and c not in seen and f"{c.__module__}.".startswith(f"{package}."):
            seen[c] = None
            returned = [(f.__annotations__.get("return"), vars(sys.modules[f.__module__])) for f in public_methods(c).values()]
            todo += [*held(c), *(x for text, scope in returned if isinstance(text, str) for x in classes_named(text, scope))]
    return [c for c in seen if not issubclass(c, BaseModel) and not getattr(c, "_is_protocol", False)]


def verbs_from(start: list[Any], package: str) -> list[str]:
    """Every verb a caller reaches from `start`, as `Class.verb`: the public methods of `counted_classes`."""
    return [f"{c.__name__}.{verb}" for c in counted_classes(start, package) for verb in public_methods(c)]


@functools.cache
def verbs(module: str) -> list[str]:
    package = importlib.import_module(f"debussy.{module}")
    return verbs_from([getattr(package, name) for name in exported(module) if name not in FOR_TESTS[module]], package.__name__)


def properties(module: str) -> frozenset[str]:
    """The verbs of `module`'s interface that are properties: the usage guard looks for their read, not their call."""
    package = importlib.import_module(f"debussy.{module}")
    classes = counted_classes([getattr(package, name) for name in exported(module) if name not in FOR_TESTS[module]], package.__name__)
    return frozenset(name for c in classes for name in public_methods(c) if any(isinstance(vars(k).get(name), property) for k in c.__mro__))


def test_an_interface_grows_only_by_decision():
    found = size_moved({m: (len(exported(m)), len(verbs(m))) for m in interfaces()}, INTERFACE)
    assert not found, "\n".join(found)


def test_the_size_guard_bites():
    assert size_moved({"host": (8, 3)}, {"host": (8, 3)}) == []
    assert size_moved({"host": (9, 3)}, {"host": (8, 3)}) == [
        "debussy.host: 9 names and 3 verbs, (8, 3) pinned: an interface grows by decision, its pin raised in a commit that says why"
    ]
    assert size_moved({"host": (8, 2)}, {"host": (8, 3)}) == ["debussy.host: 8 names and 2 verbs, (8, 3) pinned: it shrank, lower its pin"]
    assert size_moved({"new": (1, 1)}, {}) == ["debussy.new: its interface's size is not pinned (INTERFACE)"]
    # a verb counts wherever it lives: on what a service holds, on what a verb returns, a class inside another too; not on a view, a port or a private attribute
    assert verbs_from([_Service, _Port, len], __name__) == ["_Service.find", "_Sub.read", "_Sub.size", "_Handle.close", "Grip.turn"]


def test_the_edges_tests_grow_only_by_decision():
    found = lines_moved(edge_test_sizes(), EDGE_TESTS)
    assert not found, "\n".join(found)


@pytest.mark.proves("437:C7")
def test_the_lines_guard_bites():
    assert lines_moved({"cli/tests/a.py": 10}, {"cli/tests/a.py": 10}) == []
    assert lines_moved({"cli/tests/a.py": 11}, {"cli/tests/a.py": 10}) == [
        "cli/tests/a.py: 11 lines, 10 pinned: an edge's tests grow by decision, its pin raised in a commit that says why"
    ]
    assert lines_moved({"cli/tests/a.py": 9}, {"cli/tests/a.py": 10}) == ["cli/tests/a.py: 9 lines, 10 pinned: it shrank, lower its pin"]
    assert lines_moved({"gateway/tests/b.py": 1}, {}) == ["gateway/tests/b.py: its size is not pinned (EDGE_TESTS)"]
    assert lines_moved({}, {"cli/tests/a.py": 10}) == ["cli/tests/a.py: pinned (EDGE_TESTS) but gone, drop its pin"]


class _Sub:
    def read(self) -> None: ...

    @property
    def size(self) -> int:
        return 0

    def _inside(self) -> None: ...


class _Handle:
    class Grip:
        def turn(self) -> None: ...

    def close(self) -> _Handle.Grip | None:
        return None


class _Shown(BaseModel):
    def handle(self) -> _Handle | None:  # a view is walked through: what it gives is reached, its own methods are not counted
        return None


class _Port(typing.Protocol):
    def ask(self) -> None: ...


class _Private:
    def never(self) -> None: ...


class _Service:
    def __init__(self, sub: _Sub | None = None) -> None:
        self.sub, self._kept = sub or _Sub(), _Private()

    def find(self) -> _Shown | None:
        return None


# A rule is written once: two functions with the same body, statement for statement, are one rule kept in two places; the day one is fixed the other is not.
# What two bricks both need lives below both; what two files of a package both need lives in one of them. Names do not tell two bodies
# apart. Bodies under `TWICE_FROM` nodes and docstrings are not counted.
# What is still written twice is listed here, each with why: a list that only shrinks, and that fails when a copy it names is gone.
TWICE_FROM = 20
WRITTEN_TWICE: dict[tuple[str, ...], str] = {
    # what is skipped when a folder of skills is walked: Agent (above Session) and Session's runner each say it; Session's to export, once
    # Agent reads its skills through it
    (
        "domain/debussy/library/skills.py:_hidden",
        "domain/debussy/session/local.py:_hidden",
    ): "what is skipped when a folder of skills is walked",
    (
        "domain/debussy/agent/declarations.py:_stat",
        "domain/debussy/library/personas.py:_stat",
    ): "a file's stamp for a cache, in the fonds' personas and in Agent's declarations",
    ("domain/debussy/agent/views.py:current", "domain/debussy/agent/views.py:current"): "two views of Agent with the same property",
    ("domain/debussy/card/model.py:rank", "domain/debussy/card/model.py:rank"): "two orders of Card's model with the same key",
    (
        "gateway/debussy_gateway/card.py:comment_card",
        "gateway/debussy_gateway/card.py:review_card",
    ): "two routes, each with its model",
}


# The names a body binds or reads in `ast.dump`: `Name(id=…)`, `arg(arg=…)` and `except … as x` (the one `name=` a `body=` follows).
LOCAL_NAME = re.compile(r"(Name\(id=|arg\(arg=|name=(?=\'\w+\', body=))\'(\w+)\'")


def ranked(body: list[ast.stmt]) -> str:
    """`body` as `ast.dump` writes it, each name by its rank of appearance: two copies that differ by their names alone read the same."""
    ranks: dict[str, int] = {}
    return LOCAL_NAME.sub(lambda m: f"{m[1]}{ranks.setdefault(m[2], len(ranks))}", "\n".join(map(ast.dump, body)))


@rule
def bodies(nodes: Nodes) -> list[tuple[str, tuple[int, int]]]:
    """The functions of a source, by name, each with the number of nodes of its body and the hash of what it says, its docstring and its names aside."""
    functions = [*nodes[ast.FunctionDef], *nodes[ast.AsyncFunctionDef]]
    texts = [(n.name, n.body[1:] if ast.get_docstring(n) is not None else n.body) for n in functions]
    return [(name, (sum(1 for s in body for _ in ast.walk(s)), hash(ranked(body)))) for name, body in texts]


def written_twice(sources: Mapping[str, str], floor: int = TWICE_FROM) -> list[tuple[str, ...]]:
    """The functions of `sources` (path: text) that share a body of `floor` nodes or more, names apart, each group as its sorted `path:name`s."""
    seen: dict[tuple[int, int], list[str]] = {}
    for path, source in sources.items():
        for name, said in bodies(source):
            if said[0] >= floor:
                seen.setdefault(said, []).append(f"{path}:{name}")
    return sorted(tuple(sorted(group)) for group in seen.values() if len(group) > 1)


def test_no_rule_is_written_twice():
    found = written_twice(production())
    new = [" = ".join(group) for group in found if group not in WRITTEN_TWICE]
    assert not new, "one rule in two places: keep one, below both (AGENTS.md, a rule is written once):\n" + "\n".join(new)
    gone = [" = ".join(group) for group in WRITTEN_TWICE if group not in found]
    assert not gone, "no longer written twice: remove it from WRITTEN_TWICE:\n" + "\n".join(gone)


def test_the_guard_of_a_rule_written_twice_bites():
    rule = "    for p in periods:\n        if p == period:\n            return p\n    raise ValueError(f'{period}: one of {periods}')\n"
    one, other = f'def checked(period, periods):\n    """One."""\n{rule}', f"def known(period, periods):\n{rule}"
    assert written_twice({"a.py": one, "b.py": other}, floor=10) == [("a.py:checked", "b.py:known")]
    assert written_twice({"a.py": one, "b.py": other.replace("==", "!=")}, floor=10) == []
    assert written_twice({"a.py": "def a(x):\n    return x.y()\n", "b.py": "def b(x):\n    return x.y()\n"}) == []


@pytest.mark.proves("654:C4")
def test_a_copy_whose_names_alone_differ_is_written_twice():
    rule = (
        "def {0}({1}):\n    {2} = []\n    for {3} in {1}:\n        try:\n            {2}.append(int({3}))\n"
        "        except ValueError as {4}:\n            raise KeyError(str({4})) from None\n    return {2}\n"
    )
    one, other = rule.format("a", "rows", "out", "row", "e"), rule.format("b", "lines", "kept", "line", "err")
    assert written_twice({"a.py": one, "b.py": other}, floor=10) == [("a.py:a", "b.py:b")]
    for changed in (other.replace(".append", ".add"), other.replace("= []", "= [0]")):
        assert written_twice({"a.py": one, "b.py": changed}, floor=10) == []


# A brick or a module is tested through its package, as its callers use it: a test that reaches a file behind it breaks with the implementation, not the behaviour.
# What the tests still reach behind a package is listed here, by file, with why: a list that only shrinks. An adapter tested alone at a seam its `wire` does not open is a fair entry;
# a pure rule or a store reached directly is a test to move to the interface. `core/tests` reads the shape of the code, not its behaviour: it is not counted.
REACHED_BY_TESTS: dict[str, set[str]] = {
    "plan": {"graph"},  # the pure graph of dependencies, its cycles tabled over bare numbers
    "host": {
        "probe"
    },  # the probe on a made-up /proc and a made-up /sys and a made-up Mac: its seams (`proc`, `sys`, `run`), which `wire` does not open
    # the runners and the fake tested alone against their contract; the pure rules, the views and the store reached past the package
    # + claude (the adapter, its kit translation, its plugin), vibe, vibe_stream, harnesses (adapter on a stand-in `vibe`, reader on recorded streams, router on two fakes): each tested alone
    # + places: the keys of a place, a type the runner's seam speaks and the package does not export
    "session": {
        "places",
        "_supervise",
        "fake",
        "runner",
        "claude",
        "vibe",
        "vibe_stream",
        "harnesses",
        "remote",  # `Remote`, the adapter that writes orders, tested alone with the runner played by hand
        "barriers",
        "model",
        "store",
        "stream",
        "trace",
        "tree",
    },
    "agent": {"templates", "model"},  # the templates' folder played; the costs' computations reached past the package
    # the grammar, the rules, the prompts and the store reached past the package (Board reads GitHub no more, ADR 0065 D8)
    # notices, reliefs: the pure rules of what a steward is told and how it is relieved, each tested on bare values beside the pass that uses them
    "board": {"definition", "grammar", "model", "notices", "poste", "prompts", "reliefs", "store"},
    "card": {
        "journal",
        "marks",
        "measure",
        "model",
        "prune",
        "recap",
        "relations",
        "stats",
        "store",
        "timeline",
    },  # its pure rules and its store, past the package
    "queue": {"runner", "model"},  # the real executor tested alone; the admission reached past the package
    "account": {
        "claude",
        "model",
        "provider",
        "quota",
        "store",
        "vibe",
    },  # `claude auth` and `vibe -p` played; the port and the quota's rules reached past the package; quota, store: a harness's quota on a meter made up, and its tables
    # the instance's files reached one by one, until the module is thought again (ADR 0064)
    "instance": {"attention", "icon", "palette", "rename", "scaffold", "setup", "shortcuts", "style", "upkeep"},
    "runtime": {"update"},  # the versions of Debussy's repository, played by tags (`releases`)
    # the forms' rules and what a deposit holds, internal behind `prepare` since ADR 0060 D8: reached past the package, as Card's model
    "artifact": {"model"},
    "worksite": {
        "model"
    },  # a server's rule, `judge`, tested pure beside the real processes (ADR 0097); the folders and the tree reach it by the package
    "timing": {"store"},  # a day compacted on demand, which the recorder does by itself once the day is over
    "cycle": {"model"},  # the cycle's words and rules, reached past the package as Board's model was before they left it (ADR 0065, D10)
}
TESTS = [
    CORE / "domain" / "tests",
    CORE / "cli" / "tests",
    CORE / "gateway" / "tests",
    CORE.parent / "extensions",
]


def test_sources() -> dict[str, str]:
    files = [CORE / "conftest.py", *(p for root in TESTS for p in root.rglob("*.py") if "tests" in p.parts or p.name == "conftest.py")]
    return {str(p.relative_to(CORE.parent)): p.read_text(encoding="utf-8") for p in files if "node_modules" not in p.parts}


@functools.cache
def imports_of(source: str) -> tuple[ast.Import | ast.ImportFrom, ...]:
    """The imports of `source`, read once for every module the guard asks about. An import is a statement: only the blocks are walked."""
    found: list[Any] = [ast.parse(source)]
    for n in found:
        found += [s for block in ("body", "orelse", "finalbody", "handlers", "cases") for s in getattr(n, block, ())]
    return tuple(n for n in found if isinstance(n, ast.Import | ast.ImportFrom))


def reached(module: str, source: str, files: set[str]) -> set[str]:
    """The files of `module` (among `files`) that `source` imports past its package."""
    found = set()
    for n in imports_of(source):
        if isinstance(n, ast.ImportFrom) and n.module and n.module.startswith(f"debussy.{module}."):
            found.add(n.module.split(".")[2])
        elif isinstance(n, ast.ImportFrom) and n.module == f"debussy.{module}":
            found |= {a.name for a in n.names if a.name in files}
        elif isinstance(n, ast.Import):
            found |= {a.name.split(".")[2] for a in n.names if a.name.startswith(f"debussy.{module}.")}
    return found


def reached_past(module: str, sources: dict[str, str], allowed: set[str]) -> list[str]:
    files = {p.stem for p in (DOMAIN / module).glob("*.py")} - {"__init__"} - set(exported(module))
    by: dict[str, set[str]] = {}
    for path, source in sources.items():
        for f in reached(module, source, files):
            by.setdefault(f, set()).add(Path(path).name)
    return [
        *(f"debussy.{module}.{f}: reached past its package by {', '.join(sorted(by[f]))}" for f in sorted(by.keys() - allowed)),
        *(f"debussy.{module}.{f}: listed in REACHED_BY_TESTS, reached by no test any more: drop it" for f in sorted(allowed - by.keys())),
    ]


def test_a_test_reaches_a_brick_through_its_package():
    sources = test_sources()
    found = [x for m in interfaces() for x in reached_past(m, sources, REACHED_BY_TESTS.get(m, set()))]
    assert not found, "\n".join(found)


def test_the_reach_guard_bites():
    files = {"model", "probe", "store"}
    source = (
        "from debussy.host.model import x\nfrom debussy.host import Host, probe\nimport debussy.host.store\nfrom debussy.hostile import y"
    )
    assert reached("host", source, files) == {"model", "probe", "store"}
    assert reached_past("host", {"core/domain/tests/test_x.py": "from debussy.host.model import worst"}, {"probe"}) == [
        "debussy.host.model: reached past its package by test_x.py",
        "debussy.host.probe: listed in REACHED_BY_TESTS, reached by no test any more: drop it",
    ]
    assert any("test_host.py" in p for p in test_sources()) and any("conftest.py" in p for p in test_sources())


# ADR 0090: the Agent brick hands a session a Kit, in the words of no harness, and composes no command line: the flags of a CLI are its adapter's (`session/claude.py`).
# The one place of `agent/` that still says two of them reads the fingerprint of an assignment born before the kit from the words its starter gave then
# (`_from_claude_code`, `model.fingerprint`): history read, never composed, which no conversion would make lossless.
COMMAND_LINE = ("--agents", "--append-system-prompt", "--plugin-dir", "--settings", "--setting-sources", "--disallowedTools")
READS_OLD_ROWS = {("domain/debussy/agent/model.py", "--agents"), ("domain/debussy/agent/model.py", "--append-system-prompt")}


def command_line_words(source: str) -> list[str]:
    """The flags of a harness's command line that `source` spells."""
    return [w for w in COMMAND_LINE if w in source]


def command_line_in(files: dict[str, str]) -> set[tuple[str, str]]:
    return {(path, w) for path, source in files.items() for w in command_line_words(source)}


def test_agent_composes_no_command_line():
    found = command_line_in(code_of("agent"))
    assert found - READS_OLD_ROWS == set(), "Agent composes a command line (ADR 0090): hand the kit, let the adapter write the flags"
    assert READS_OLD_ROWS - found == set(), "no longer spelled: remove it from READS_OLD_ROWS"


def test_the_command_line_guard_bites():
    assert command_line_words('args += ["--agents", x, "--agent", id]') == ["--agents"]
    assert command_line_words('"--append-system-prompt-file"') == ["--append-system-prompt"]
    assert command_line_words("--setting-sources and --plugin-dir and --disallowedTools=") == [
        "--plugin-dir",
        "--setting-sources",
        "--disallowedTools",
    ]
    assert command_line_words("the kit's instructions, its tools and what it denies") == []
    assert command_line_in({"a.py": "--agents", "b.py": "nothing"}) == {("a.py", "--agents")}


# Session is the brick every other one stands on (ADR 0016), and Agent the one right above it (ADR 0028): neither names a brick above
# it, in its code, its SQL, its help, its routes, its screens or its tests. An owner from another brick is an opaque `<kind>:<ref>`;
# the tests use made-up kinds (`ticket:12`).
ABOVE_SESSION = re.compile(r"\b(cards?|cartes?|boards?)\b", re.IGNORECASE)
BELOW_THE_BOARD = ["session", "agent"]
# The one line that says it, in the reader's words and no code: the search finds a session by what a person reads of its owner (`Called`), and its
# field says what one may type there (UX 80).
READ_ABOVE = {'"placeholder": "Nom, agent, carte, fil…",', '"placeholder": "Name, agent, card, thread…",'}


def brick_files(brick: str) -> list[Path]:
    """Every file of a brick, in its four places, with its own tests (the edges' test files test every brick and the composition root
    together: they are not one brick's)."""
    found = [*(DOMAIN / brick).rglob("*.py"), CLI / f"{NOUNS.get(brick, brick)}.py", GATEWAY / f"{brick}.py"]
    found += [p for p in (CORE / "console" / "layers" / brick).rglob("*") if p.is_file()]
    found += [*(CORE / "domain" / "tests").glob(f"test_{brick}s.py"), *(CORE / "domain" / "tests").glob(f"test_{brick}_*.py")]
    if brick == "session":
        found.append(CORE / "domain" / "tests" / "test_agent_runner_contract.py")  # Session's runner, whose seam is AgentRunner
    return [p for p in found if "__pycache__" not in p.parts and p.is_file()]


@pytest.mark.parametrize("brick", BELOW_THE_BOARD)
def test_session_and_agent_name_no_brick_above_them(brick):
    # A migration already shipped is history, never edited (AGENTS.md): Session's first one named them, its third undoes it.
    shipped = set(importlib.import_module("debussy.session").SCHEMA_V1.splitlines())
    named = [
        f"{p.relative_to(CORE)}:{n}: {m.group(0)}"
        for p in brick_files(brick)
        for n, line in enumerate(p.read_text(encoding="utf-8").splitlines(), 1)
        if (m := ABOVE_SESSION.search(line)) and line not in shipped and line.strip() not in READ_ABOVE
    ]
    assert not named, f"{brick} names a brick above it (ADR 0016, 0028):\n" + "\n".join(named)


# What stands below the bricks names none of them, nor what they hold, in code, docstrings, messages or its own tests: its owner is an opaque key it is given (tests use made-up kinds, `ticket:12`).
# One guard each, by a table of the words it may not say. Artefact (ADR 0060, D7): a type as its declarant gives it. Journal (ADR 0062): a kind and data as the owner gives them; the kernel's `Caller` kinds stay sayable.
# Chantier (ADR 0083): repositories are ids and paths it is told. Host (ADR 0019): the machine, nothing of what runs on it.
@dataclass(frozen=True)
class Apart:
    words: str
    tests: tuple[str, ...]
    said: tuple[str, ...]
    unsaid: str = "discard, digit, dashboard, cardinal, clipboard"

    def named(self, line: str) -> re.Match[str] | None:
        return re.search(rf"\b({self.words})\b", line, re.IGNORECASE)


APART = {
    "artifact": Apart(
        "cards?|cartes?|boards?|sessions?|agents?|decisions?|demands?|git|handlers?",
        # `test_artifact_description.py` is Card's: a type's description told
        ("test_artifact_model.py", "test_artifact_store.py", "test_artifact_deposit.py", "test_artifact_dag.py"),
        ("la Carte", "its handler", "git"),
    ),
    "journal": Apart(
        "cards?|cartes?|boards?|agents?|artifacts?|artefacts?|decisions?|demands?|deposits?|git|handlers?",
        ("test_journal_store.py", "test_journal_read.py", "test_journal_digest.py"),
        ("une Carte", "an artifact", "decision"),
    ),
    "worksite": Apart(
        "cards?|cartes?|boards?|sessions?|agents?|artifacts?|handlers?", ("test_worksite.py",), ("a card", "its Agent", "the handler")
    ),
    # no `agents?` nor `sessions?`: the views of a document say `agent` (the surface is frozen), and a test plays a caller of the kernel's kind `session`
    "documents": Apart(
        "cards?|cartes?|boards?|artifacts?|artefacts?|handlers?",
        ("test_documents.py",),
        ("la Carte", "the Board", "a handler"),
    ),
    "runners": Apart(
        "sessions?|cards?|boards?|agents?|artifacts?|handlers?|worksites?|chantiers?",
        ("test_runners.py",),
        ("a session", "the handler", "a worksite"),
    ),
    "host": Apart(
        "cards?|cartes?|boards?|sessions?|agents?|artifacts?|artefacts?|handlers?", ("test_host.py",), ("a session", "the Board")
    ),
}


def apart_files(module: str) -> list[Path]:
    found = [*(DOMAIN / module).rglob("*.py"), *(CORE / "domain" / "tests" / t for t in APART[module].tests)]
    return [p for p in found if "__pycache__" not in p.parts]


@pytest.mark.parametrize("module", sorted(APART))
def test_what_stands_below_the_bricks_names_none(module):
    apart, files = APART[module], apart_files(module)
    named = [
        f"{p.relative_to(CORE)}:{n}: {m.group(0)}"
        for p in files
        for n, line in enumerate(p.read_text(encoding="utf-8").splitlines(), 1)
        if (m := apart.named(line))
    ]
    assert {p.name for p in files} >= {"__init__.py", "model.py", "service.py", *apart.tests}
    assert not named, f"{module} names what is outside it:\n" + "\n".join(named)
    assert all(apart.named(x) for x in apart.said) and not apart.named(apart.unsaid)


def test_the_guard_reads_every_file_of_both():
    assert {p.name for p in brick_files("agent")} >= {"model.py", "store.py", "service.py", "test_agents.py", "agent.py"}
    assert {p.name for p in brick_files("session")} >= {"test_sessions.py", "test_session_store.py", "test_agent_runner_contract.py"}


def test_the_guard_bites():
    assert ABOVE_SESSION.search('owner="card:12"') and ABOVE_SESSION.search("une Carte") and ABOVE_SESSION.search("the Board")
    assert not ABOVE_SESSION.search("dashboard, clipboard, cardinal, discard, swimlane, plane")


# What a reader looks for, and finds: every brick and module is named in the package's docstring, on a line of AGENTS.md's map of its own
# (a line that begins with its path: a line fused into another is the defect) and in the glossary, and the glossary's Brick entry
# lists the bricks. A brick added without them fails here, not in a reader's confusion.
ROOT = CORE.parent


def where_a_reader_looks(name: str, *, brick: bool, docstring: str, lines: list[str], glossary: str, brick_entry: str) -> list[str]:
    missing = []
    if f"{name}/" not in docstring:
        missing.append(f"the docstring of debussy/__init__.py does not name `{name}/`")
    if not any(line.startswith(f"core/domain/debussy/{name}/") for line in lines):
        missing.append(f"AGENTS.md has no line that begins with `core/domain/debussy/{name}/`")
    if f"**{name.capitalize()}**:" not in glossary:
        missing.append(f"docs/GLOSSARY.md has no entry **{name.capitalize()}**")
    if brick and f"*{name.capitalize()}*" not in brick_entry:
        missing.append(f"the glossary's entry **Brick** does not name *{name.capitalize()}*")
    return missing


def test_every_brick_and_module_is_named_where_a_reader_looks():
    docstring = importlib.import_module("debussy").__doc__ or ""
    lines = [line.strip() for line in (ROOT / "AGENTS.md").read_text(encoding="utf-8").splitlines()]
    glossary = (ROOT / "docs" / "GLOSSARY.md").read_text(encoding="utf-8")
    [brick_entry] = re.findall(r"^\*\*Brick\*\*:\n(.*?)\n\n", glossary, re.DOTALL | re.MULTILINE)
    missing = [
        line
        for name in [*bricks(), *MODULES]
        for line in where_a_reader_looks(
            name, brick=name in bricks(), docstring=docstring, lines=lines, glossary=glossary, brick_entry=brick_entry
        )
    ]
    assert not missing, "\n".join(missing)


def test_the_reader_guard_bites():
    full: dict[str, Any] = {
        "docstring": "    host/  the Host brick",
        "lines": ["core/domain/debussy/host/        the Host brick"],
        "glossary": "**Host**:",
        "brick_entry": "*Host*",
    }
    assert where_a_reader_looks("host", brick=True, **full) == []
    assert len(where_a_reader_looks("host", brick=True, **{**full, "docstring": ""})) == 1
    assert len(where_a_reader_looks("host", brick=True, **{**full, "lines": []})) == 1
    assert len(where_a_reader_looks("host", brick=True, **{**full, "glossary": ""})) == 1
    assert len(where_a_reader_looks("host", brick=True, **{**full, "brick_entry": "*Session*"})) == 1
    assert where_a_reader_looks("host", brick=False, **{**full, "brick_entry": ""}) == []
    fused = ["core/domain/debussy/agent/        the Agent brick  core/domain/debussy/host/        the Host brick"]
    assert len(where_a_reader_looks("host", brick=True, **{**full, "lines": fused})) == 1


# A line of the map says a path, a role, a layer and a founding ADR, and no more: what does not fit belongs to the docstring of the file it
# describes. The limit is the first thing to give when a line drifts back toward a list of verbs.
MAP_LINE_MAX = 200


def too_long(lines: list[str], *, prefix: str, limit: int) -> list[str]:
    return [
        f"{line.split()[0]} is {len(line)} characters, over {limit}"
        for line in lines
        if line.lstrip().startswith(prefix) and len(line) > limit
    ]


def test_every_line_of_the_map_is_short():
    lines = (ROOT / "AGENTS.md").read_text(encoding="utf-8").splitlines()
    assert not (long := too_long(lines, prefix="core/", limit=MAP_LINE_MAX)), "\n".join(long)


def test_the_length_guard_bites():
    line = "    core/domain/debussy/host/    the Host brick"
    assert too_long([line], prefix="core/domain/", limit=200) == []
    assert too_long([line + " " * 200], prefix="core/domain/", limit=200) == [
        f"core/domain/debussy/host/ is {len(line) + 200} characters, over 200"
    ]
    edge = "    core/cli/debussy_cli/    " + "x" * 300
    assert too_long([edge], prefix="core/", limit=200) == [f"core/cli/debussy_cli/ is {len(edge)} characters, over 200"]
    assert too_long(["    docs/adr/    " + "x" * 300], prefix="core/", limit=200) == []


# Each package's docstring (`__init__.py`, read by `ast`, never imported) names every file of its folder, `__init__` aside: a file added
# without its words fails here, not in a reader's search. The packages come from the disk, so a new one is guarded from its creation.
PACKAGES = [*sorted(p.parent for p in DOMAIN.glob("*/__init__.py")), CLI, GATEWAY]


def not_named(files: list[str], docstring: str) -> list[str]:
    """The `files` (by name) that `docstring` does not name: a name inside another (`_supervise.py`, `kernel/instance.py`) is not it."""
    return [f for f in files if not re.search(rf"(?<![\w./]){re.escape(f)}\b", docstring)]


def docstring_of(folder: Path) -> str:
    return ast.get_docstring(ast.parse((folder / "__init__.py").read_text(encoding="utf-8"))) or ""


def test_every_file_is_named_in_its_package_s_docstring():
    missing = [
        f"{d.relative_to(CORE)}/__init__.py does not name {f}"
        for d in [*PACKAGES, DOMAIN]
        for f in not_named(sorted(p.name for p in d.glob("*.py") if p.name != "__init__.py"), docstring_of(d))
    ]
    assert not missing, "\n".join(missing)


def test_the_docstring_guard_reads_every_package():
    assert {*bricks(), *MODULES, "kernel", "timing", "debussy_cli", "debussy_gateway"} <= {p.name for p in PACKAGES}


def test_the_docstring_name_guard_bites():
    doc = "host/ model.py (pure) · probe.py, store.py · _supervise.py"
    assert not_named(["model.py", "probe.py", "store.py", "_supervise.py"], doc) == []
    assert not_named(["views.py", "supervise.py"], doc) == ["views.py", "supervise.py"]
    assert not_named(["instance.py"], "its definition stays in kernel/instance.py") == ["instance.py"]
    assert not_named(["service.py"], "`card/service.py` is the brick's service") == ["service.py"]


# A stamp is read and written by the kernel's clock alone (`kernel/clock.py`: `instant`, `stamp`, `seconds`, `shifted`): its format
# parsed or written anywhere else is a second rule of time, free to drift from the first.
STAMPING = re.compile(r"\b(strptime|strftime|fromisoformat|fromtimestamp)\b|%Y-%m-%d")


def stamped_outside_the_clock(sources: dict[str, str]) -> list[str]:
    """The lines of `sources` (by file) that read or write a stamp themselves."""
    return [
        f"{name}:{n}: a stamp read or written outside kernel/clock.py"
        for name, text in sorted(sources.items())
        for n, line in enumerate(text.splitlines(), 1)
        if STAMPING.search(line)
    ]


def test_a_stamp_is_read_and_written_by_the_clock_alone():
    found = stamped_outside_the_clock({path: text for path, text in production().items() if path != "domain/debussy/kernel/clock.py"})
    assert not found, "\n".join(found)


def test_the_clock_guard_bites():
    sources = {"a.py": "x = 1\nt = datetime.strptime(at, STAMP)", "b.py": 'f"{t:%Y-%m-%dT%H}"', "c.py": "t = instant(at)"}
    assert stamped_outside_the_clock(sources) == [
        "a.py:2: a stamp read or written outside kernel/clock.py",
        "b.py:1: a stamp read or written outside kernel/clock.py",
    ]


# THE DIRECTOR IS RECOGNISED BY ITS PREDICATE (ADR 0102). A Director is anonymous (`DIRECTOR`) or named (`director("alice")`): an equality with `DIRECTOR` or `"director"` stays true for the first and silently false for the second.
# `is_director` is the one way to ask. The guard reads the AST of the domain, the CLI and the gateway and refuses such a comparison, or a tuple, list or set holding either, outside kernel/caller.py.
def _names_the_director(node: ast.AST) -> bool:
    if isinstance(node, ast.Name):
        return node.id == "DIRECTOR"
    if isinstance(node, ast.Constant):
        return node.value == "director"
    if isinstance(node, ast.Tuple | ast.List | ast.Set):
        return any(_names_the_director(x) for x in node.elts)
    return False


@rule
def director_compared_in(nodes: Nodes) -> list[int]:
    """The lines of a source that compare something with the Director: `x == DIRECTOR`, `x.kind != "director"`, `x in ("director", …)`."""
    return sorted(n.lineno for n in nodes[ast.Compare] if any(_names_the_director(x) for x in (n.left, *n.comparators)))


def test_the_director_is_compared_only_through_its_predicate():
    found = {
        path: lines
        for path, text in production().items()
        if path != "domain/debussy/kernel/caller.py" and (lines := director_compared_in(text))
    }
    assert not found, "the Director is compared, not asked (use `is_director`, ADR 0102): " + str(found)


def test_the_director_guard_bites():
    source = (
        "a = who == DIRECTOR\n"
        "b = caller.kind != 'director'\n"
        "c = owner in ('director', 'external')\n"
        "d = x.kind == 'session'\n"
        "e = is_director(who)\n"
        "f = k in {'engine', 'director'}\n"
    )
    assert director_compared_in(source) == [1, 2, 3, 6]


# THE GATEWAY SIGNS WITH ITS CALLER (ADR 0102). A verb that takes a `caller` defaults to the anonymous Director: a route that forgets to hand it over signs "Directeur" in place of the login, with no error.
# So the gateway hands `who` (`director.Who`, read from the session) to every verb that takes one, and never names the anonymous Director itself.
# The guard resolves each call rooted at `bricks()` (or a name bound to one of its attributes) on the live bricks and reads the verb's signature.
def _chain(node: ast.AST, aliases: dict[str, list[str]]) -> list[str] | None:
    """The attributes from `bricks()` (or from a name bound to a chain of them) to `node`, or None when it does not start there."""
    names: list[str] = []
    while isinstance(node, ast.Attribute):
        names.insert(0, node.attr)
        node = node.value
    if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id == "bricks":
        return names
    if isinstance(node, ast.Name) and node.id in ("debussy", "self") and names[:1] == ["debussy"]:
        return names[1:]
    if isinstance(node, ast.Name) and node.id == "debussy":
        return names
    if isinstance(node, ast.Name) and node.id in aliases:
        return [*aliases[node.id], *names]
    return None


def verbs_without_who(source: str, debussy: object) -> list[int]:
    """The lines of a gateway module's `source` that call a verb of the bricks taking a caller and do not pass it `who`."""
    import inspect

    found: list[int] = []
    for fn in (n for n in ast.walk(ast.parse(source)) if isinstance(n, ast.FunctionDef | ast.AsyncFunctionDef)):
        aliases: dict[str, list[str]] = {}
        for n in ast.walk(fn):
            if (
                isinstance(n, ast.Assign)
                and len(n.targets) == 1
                and isinstance(n.targets[0], ast.Name)
                and (chain := _chain(n.value, aliases)) is not None
            ):
                aliases[n.targets[0].id] = chain
        for call in (n for n in ast.walk(fn) if isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute)):
            chain = _chain(call.func, aliases)
            if not chain:
                continue
            target: Any = debussy
            for attr in chain:
                target = getattr(target, attr, None)
            if not callable(target):
                continue
            params = [p for p in inspect.signature(target).parameters.values() if p.name == "caller" or "Caller" in str(p.annotation)]
            for param in params:
                names = list(inspect.signature(target).parameters)
                given: ast.expr | None = next((k.value for k in call.keywords if k.arg == param.name), None)
                if given is None and (at := names.index(param.name)) < len(call.args):
                    given = call.args[at]
                if not (isinstance(given, ast.Name) and given.id in ("who", "caller")):
                    found.append(call.lineno)
    return sorted(set(found))


@pytest.mark.proves("446:C2")
def test_the_gateway_passes_its_caller_to_every_verb_that_takes_one(world):
    found = {
        str(p.relative_to(CORE.parent)): lines
        for p in [*GATEWAY.glob("*.py"), *(f for pkg in extension_packages() for f in pkg.rglob("*.py"))]
        if p.name != "director.py" and (lines := verbs_without_who(p.read_text(encoding="utf-8"), world.debussy))
    }
    assert not found, "a route hands `who` (director.Who) to a verb that takes a caller, else it signs anonymously (ADR 0102): " + str(
        found
    )


def test_the_gateway_caller_guard_bites(world):
    source = (
        "def a(id, who: Who):\n"
        "    return bricks().cards.set(id, 'T', who)\n"
        "def b(id, who: Who):\n"
        "    return bricks().cards.set(id, 'T', caller=who)\n"
        "def c(id):\n"
        "    return bricks().cards.set(id, 'T', DIRECTOR)\n"
        "def d(id):\n"
        "    return bricks().cards.set(id, 'T')\n"
        "def e(id, who: Who):\n"
        "    cards = bricks().cards\n"
        "    return cards.set(id, 'x')\n"
        "def f(id):\n"
        "    return bricks().cards.diffs.diff(id)\n"
    )
    assert verbs_without_who(source, world.debussy) == [6, 8, 11]


@pytest.mark.proves("446:C2")
def test_the_gateway_caller_guard_bites_in_an_extension_service(world):
    source = (
        "class S:\n"
        "    def a(self, x, caller):\n"
        "        return self.debussy.cards.create(x, caller)\n"
        "    def b(self, x):\n"
        "        return self.debussy.cards.create(x)\n"
        "def wire(debussy, x):\n"
        "    return debussy.cards.create(x)\n"
    )
    assert verbs_without_who(source, world.debussy) == [5, 7]


@rule
def anonymous_director_in(nodes: Nodes) -> list[int]:
    """The lines of a source that import or name `DIRECTOR`, the anonymous Director."""
    return sorted([n.lineno for n in nodes[ast.Name] if n.id == "DIRECTOR"] + [n.lineno for n in nodes[ast.alias] if n.name == "DIRECTOR"])


@pytest.mark.proves("446:C2")
def test_the_gateway_names_no_anonymous_director():
    found = {
        str(p.relative_to(CORE.parent)): lines
        for p in [*GATEWAY.glob("*.py"), *(f for pkg in extension_packages() for f in pkg.rglob("*.py"))]
        if p.name != "director.py" and (lines := anonymous_director_in(p.read_text("utf-8")))
    }
    assert not found, "the gateway signs with `who`, never with `DIRECTOR` (ADR 0102; the door, director.py, is where it enters): " + str(
        found
    )


def test_the_anonymous_director_guard_bites():
    assert anonymous_director_in("from debussy.kernel.caller import DIRECTOR\nx = f(DIRECTOR)\ny = f(who)\n") == [1, 2]
    assert anonymous_director_in("from debussy.kernel.caller import director\nx = f(who)\n") == []


# THE CORE READS NO NAME IT MADE. An id is issued and opaque; a name is composed (`steward-<board>.2`) for an address and never read back: what it was made of is recorded where it is born.
# The guard reads the domain's AST and refuses a split or a prefix test called on a `.name`, and a `.name` compared with an f-string.
# No list of exceptions: a legitimate use that trips it is rewritten, or the pattern tightened.
NAME_SPLITTERS = {"startswith", "endswith", "removeprefix", "removesuffix", "split", "rsplit", "partition", "rpartition"}


def _is_a_name(node: ast.AST) -> bool:
    return isinstance(node, ast.Attribute) and node.attr == "name"


@rule
def names_read_in(nodes: Nodes) -> list[int]:
    """The lines of a source that split or prefix-test a `.name`, or compare one with an f-string."""
    found = [
        n.lineno
        for n in nodes[ast.Call]
        if isinstance(n.func, ast.Attribute) and n.func.attr in NAME_SPLITTERS and _is_a_name(n.func.value)
    ]
    for n in nodes[ast.Compare]:
        sides = (n.left, *n.comparators)
        if any(_is_a_name(x) for x in sides) and any(isinstance(x, ast.JoinedStr) for x in sides):
            found.append(n.lineno)
    return sorted(found)


def test_the_core_reads_no_name_it_made():
    read = {path: lines for path, text in production().items() if (lines := names_read_in(text))}
    assert not read, "the core reads a name back (card 58: record what a name is made of where it is born, and read that): " + str(read)


def test_the_name_guard_bites():
    source = (
        'ok = a.name.startswith(f"steward-{b}")\n'
        'at = a.name.rsplit("-", 1)[1]\n'
        'same = a.name == f"talk-{x}"\n'
        'also = f"stage-{x}" != a.name\n'
        'fine = a.name == name and a.name in names and f"{a.name}.2"\n'
        'path = "x".startswith("y") and p.stem.split("-")\n'
    )
    assert names_read_in(source) == [1, 2, 3, 4]


def adr_numbers(names: list[str]) -> list[str]:
    """The numbers carried by more than one ADR file."""
    numbers = [n[:4] for n in names]
    return sorted({n for n in numbers if numbers.count(n) > 1})


# THE CORE DOES NOT KNOW GIT (ADR 0063). Agents know git and GitHub and do the clone, branch, commit, push and pull request; Debussy tells an agent no git command: that lives in the agent's file (ADR 0017 A12).
# What Debussy cannot hand to an agent (a pull request's state, a card's branch diff, its own versions) is the module Git's, `debussy.git`, alone. Two guards, no list of exceptions: a hit is git leaking back.
#   (1) git runs in its module alone, nowhere else in the domain, CLI or gateway, and the console starts no process and imports no git library; (2) no string of the domain, CLI or gateway names a git command.
GIT = re.compile(
    r"""["'](?:git|gh)["']|["']\.git["']|["'](?:git|gh) """
    r"""|^\s*(?:import|from)\s+(?:git|pygit2|dulwich)\b"""
)
CONSOLE_GIT = re.compile(r"""["'](?:node:)?child_process["']|["'](?:simple-git|isomorphic-git|nodegit)["']""")
GIT_TOLD = re.compile(
    r"\b(?:git (?:-C|add|am|apply|bisect|blame|branch|checkout|cherry-pick|clean|clone|commit|config|diff|fetch|init|log|ls-remote"
    r"|merge|mv|pull|push|rebase|remote|reset|restore|rev-parse|rm|show|stash|status|switch|tag|worktree)"
    r"|gh (?:api|auth|issue|pr|repo|release|run|workflow))\b"
)
# The arguments of the verbs the module has taken, composed by a caller: a commit's short id (`head`) and a remote's tags (`tags`). Narrow
# on purpose; a later change widens it, and the guard takes no exception meanwhile.
GIT_ARGS = re.compile(
    r"""["']rev-parse["']\s*,\s*["']--short["']|["']ls-remote["']|["']merge-base["']|["']ls-files["']|["']--numstat["']"""
)
CONSOLE = CORE / "console"


def runs_git(sources: dict[str, str], pattern: re.Pattern[str] = GIT) -> list[str]:
    """The lines of `sources` (by file) that run git: `git`, `gh` or `.git` as a word of their own (a command, a tree's root), a shell
    command that starts with one, or a git library imported (in the console: a process started, a git library imported)."""
    return [
        f"{name}:{n}: {line.strip()}"
        for name, text in sorted(sources.items())
        for n, line in enumerate(text.splitlines(), 1)
        if pattern.search(line)
    ]


@rule
def git_told_in(nodes: Nodes) -> set[str]:
    """The git and gh commands the strings of a source name, but its docstrings (a refusal's words included: they are read)."""
    docs = docstrings(nodes, ast.Module, ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)
    told = [n.value for n in nodes[ast.Constant] if isinstance(n.value, str) and id(n) not in docs]
    return {m.group(0) for text in told for m in GIT_TOLD.finditer(text)}


def test_the_core_runs_git_only_in_its_module():
    console = {
        str(p.relative_to(CORE)): p.read_text(encoding="utf-8")
        for root in (CONSOLE / "app", CONSOLE / "layers", CONSOLE / "lint")
        for p in root.rglob("*")
        if p.suffix in {".ts", ".vue", ".mjs"} and not p.name.endswith(".gen.ts") and "node_modules" not in p.parts
    }
    assert console, "the console's sources are read"
    leaks = runs_git(code_outside("git")) + runs_git(console, CONSOLE_GIT)
    assert not leaks, "git or gh run outside the module Git (ADR 0063: the core does not know git):\n" + "\n".join(leaks)
    assert runs_git(code_of("git"))


GIT_WRITES = {
    "forward",
    "record",
    "publish",
    "drafted",
    "retire",
}  # the verbs of the module Git that write: the instance's repository, a Product's worktrees
RETIRERS = {
    "retire": {"domain/debussy/worksite/service.py"}
}  # a verb that has callers beyond the instance's module, named: `Worksites` alone retires a worktree


def writes_git_outside(sources: dict[str, str]) -> list[str]:
    """The files of `sources` (by path) that use a verb of the module Git that writes, the callers `RETIRERS` names left out."""
    return sorted(
        name for name, text in sources.items() if {v for v in names_used("git", text) & GIT_WRITES if name not in RETIRERS.get(v, ())}
    )


def test_debussy_writes_git_in_the_instance_repository_alone():
    """ADR 0063 D3, amended (card 331): the verbs of Git that write (the root's fast-forward, the draft's commits and its publication) have one
    caller, the instance's module; Debussy writes nowhere else, and in the Product only the retirement of a worktree (card 554), by `Worksites`."""
    writers = code_of("git") | code_of("instance")
    found = writes_git_outside({path: text for path, text in production().items() if path not in writers})
    assert not found, "Debussy writes git outside the instance's module:\n" + "\n".join(found)


def test_the_instance_write_guard_bites():
    assert writes_git_outside({"a.py": "from debussy.git import publish\n", "b.py": "from debussy import git\ngit.record(f, p, m)\n"}) == [
        "a.py",
        "b.py",
    ]
    assert writes_git_outside({"c.py": "from debussy.git import Gh, standing\n"}) == []


def test_the_retirement_of_a_worktree_has_one_verb_and_one_caller():
    """ADR 0063 D3, amended (card 554): `retire` writes into the Product, and `Worksites` alone calls it; the other verbs have no such caller."""
    retiring = "from debussy import git\ngit.retire(r, f, k)\n"
    assert writes_git_outside({"domain/debussy/worksite/service.py": retiring}) == []
    assert writes_git_outside({"domain/debussy/card/service.py": retiring, "domain/debussy/worksite/other.py": retiring}) == [
        "domain/debussy/card/service.py",
        "domain/debussy/worksite/other.py",
    ]
    assert writes_git_outside({"domain/debussy/worksite/service.py": "from debussy.git import publish\n"}) == [
        "domain/debussy/worksite/service.py"
    ]


def test_the_core_composes_no_argument_of_a_verb_the_module_git_has():
    leaks = runs_git(code_outside("git"), GIT_ARGS)
    assert not leaks, "a git argument composed outside the module Git, which has a verb for it (`head`, `tags`):\n" + "\n".join(leaks)


@pytest.mark.proves("343:C8")
def test_the_instance_s_repository_is_read_by_the_module_git_alone():
    """The files of card 343 outside the module Git receive the position and the fetch as functions: they run no git and compose none."""
    files = {
        "instance/repository.py": DOMAIN / "instance" / "repository.py",
        "instance/attention.py": DOMAIN / "instance" / "attention.py",
        "gateway/instance.py": CORE / "gateway" / "debussy_gateway" / "instance.py",
        "gateway/app.py": CORE / "gateway" / "debussy_gateway" / "app.py",
        "cli/instance.py": CORE / "cli" / "debussy_cli" / "instance.py",
    }
    sources = {n: p.read_text(encoding="utf-8") for n, p in files.items()}
    assert not runs_git(sources), "the instance's repository runs git outside the module Git"
    assert not runs_git(sources, GIT_ARGS), "the instance's repository composes a git argument outside the module Git"


def test_the_git_arguments_guard_bites():
    composed = {
        "a.py": 'git(checkout, "rev-parse", "--short", "HEAD")\nsubprocess.run(["git", "ls-remote", "--tags", url])\n'
        'x = ("rev-parse",  "--short", ref)\ny = "ls-remote"\ngit(c, "merge-base", "HEAD", "origin/HEAD")\ngit(c, "ls-files", "-z")\n'
        'git(c, "diff", "--numstat", base)',
    }
    assert runs_git(composed, GIT_ARGS) == [
        'a.py:1: git(checkout, "rev-parse", "--short", "HEAD")',
        'a.py:2: subprocess.run(["git", "ls-remote", "--tags", url])',
        'a.py:3: x = ("rev-parse",  "--short", ref)',
        'a.py:4: y = "ls-remote"',
        'a.py:5: git(c, "merge-base", "HEAD", "origin/HEAD")',
        'a.py:6: git(c, "ls-files", "-z")',
        'a.py:7: git(c, "diff", "--numstat", base)',
    ]
    assert runs_git({"a.py": 'git(c, "fetch", "--quiet")\n# a rev-parse, an ls-remote in a comment\nhead(checkout)'}, GIT_ARGS) == []
    assert runs_git(code_of("git"), GIT_ARGS)


def told_by_data() -> dict[str, str]:
    """The texts the CLI tells an agent that are data, not Python (`help.toml`, card 541): the guard reads them as it reads strings."""
    return {str(p.relative_to(CORE)): p.read_text(encoding="utf-8") for p in CLI.glob("*.toml")}


def test_the_core_tells_no_agent_a_git_command():
    told = {f: sorted(c) for f, text in code_outside("git").items() if (c := git_told_in(text))}
    told |= {f: sorted(c) for f, text in told_by_data().items() if (c := set(GIT_TOLD.findall(text)))}
    assert not told, "the core names a git command (ADR 0063: git is the agents', who know it; an instruction goes in a template): " + str(
        told
    )


def test_the_git_guard_reads_the_help_topics():
    assert told_by_data(), "help.toml is read by the guard"
    assert GIT_TOLD.findall('run = "git worktree add x"') == ["git worktree"]


def test_the_git_guard_bites():
    assert runs_git(
        {
            "a.py": 'subprocess.run(["git", "clone", url])\nsubprocess.run(["gh", "pr"])\n(p / ".git").exists()\n'
            'subprocess.run(f"git -C {repo} log", shell=True)\nimport pygit2\nfrom git import Repo',
        }
    ) == [
        'a.py:1: subprocess.run(["git", "clone", url])',
        'a.py:2: subprocess.run(["gh", "pr"])',
        'a.py:3: (p / ".git").exists()',
        'a.py:4: subprocess.run(f"git -C {repo} log", shell=True)',
        "a.py:5: import pygit2",
        "a.py:6: from git import Repo",
    ]
    console = {
        "b.ts": 'import git from "isomorphic-git";\nimport { execFile } from "node:child_process";\nconst x = "i-lucide-git-branch";'
    }
    assert runs_git(console, CONSOLE_GIT) == [
        'b.ts:1: import git from "isomorphic-git";',
        'b.ts:2: import { execFile } from "node:child_process";',
    ]
    assert runs_git({"a.py": "# a git clone, the `gh` of this machine, a .gitignore, 'github', \"digit\"\nfrom debussy import git"}) == []
    source = (
        '"""`git pull` in a docstring"""\nx = f"3. Commite : `git add {p} && git commit -m x`, puis `gh pr create`"\n'
        'raise refused("X", "lance git worktree add")\ny = "git ne répond pas ; le digit, github"\n'
    )
    assert git_told_in(source) == {"git add", "git commit", "gh pr", "git worktree"}


def test_adr_numbers_are_unique():
    assert not adr_numbers([p.name for p in (ROOT / "docs" / "adr").glob("*.md")]), "two ADRs carry the same number"


def test_the_number_guard_bites():
    assert adr_numbers(["0015-instance.md", "0015-sub-session.md", "0016-x.md"]) == ["0015"]
    assert adr_numbers(["0015-instance.md", "0016-x.md"]) == []


SKIPPED_FOLDERS = {"node_modules", ".venv", ".nuxt", ".output", "dist", "__pycache__", ".pytest_cache", ".ruff_cache", ".mypy_cache"}
SKIPPED_FILES = {"uv.lock", "pnpm-lock.yaml"}


def names_of_instances_in(text: str, names: list[str]) -> list[str]:
    """The instances' names that `text` says, as words, in any case."""
    low = text.lower()
    return [n for n in names if n.lower() in low and re.search(rf"\b{re.escape(n)}\b", text, re.IGNORECASE)]


@functools.cache
def files_under(root: Path) -> tuple[Path, ...]:
    """Every file under `root` but SKIPPED_FILES, those of SKIPPED_FOLDERS never entered (node_modules and .venv hold tens of thousands)."""
    found = []
    for folder, folders, files in root.walk():
        folders[:] = [f for f in folders if f not in SKIPPED_FOLDERS]
        found += [folder / f for f in files if f not in SKIPPED_FILES and (folder / f).is_file()]
    return tuple(found)


def test_the_core_names_no_instance():
    # ADR 0015: an instance is a repository of its own; Debussy knows it only through its `debussy.toml`.
    instances = sorted(p.name for p in (ROOT / "instance").iterdir() if p.is_dir())
    assert instances, "instance/ holds no instance: the guard would hold nothing"
    found = []
    for path in files_under(CORE):
        try:
            text = path.read_text(encoding="utf-8")
        except UnicodeDecodeError:
            continue
        found += [f"{path.relative_to(CORE)}: {n}" for n in names_of_instances_in(text, instances)]
    assert not found, "the core names an instance:\n" + "\n".join(found)


def test_the_instance_guard_bites():
    assert names_of_instances_in("the Acme's brief, GLOBEX", ["acme", "globex"]) == ["acme", "globex"]
    assert names_of_instances_in("acmeish, aglobex", ["acme", "globex"]) == []


# ADR 0090, D2: a harness is an adapter of each port that concerns it, and what the rules need of it is what its adapter says (`Traits`, `About`). So its key is written by its adapters and the `wire` that builds them,
# and nowhere else: a rule that compares a name (`harness == "vibe"`) is a rule another harness cannot have, and a new harness would be an edit of every such place.
HARNESS_NAMED = {
    "domain/debussy/session/claude.py": "the adapter of Claude Code on the runner's port",
    "domain/debussy/session/vibe.py": "the adapter of Mistral Vibe on the runner's port",
    "domain/debussy/session/__init__.py": "`wire`: the default name of each adapter's executable",
    "domain/debussy/account/claude.py": "the adapter of Claude Code on the account's port",
    "domain/debussy/account/vibe.py": "the adapter of Mistral Vibe on the account's port",
    "domain/debussy/account/__init__.py": "`wire`: the default name of each adapter's executable",
    "domain/debussy/artifact/model.py": "not a harness: the kind of a link to a conversation on claude.ai",
    "cli/debussy_cli/preflight.py": "a debt: `debussy start` checks the CLI of Claude Code by its name, where it should ask each harness the instance uses whether it is ready",
}


def harness_keys() -> set[str]:
    from debussy.session import FakeAgent

    return {t.harness for t in FakeAgent().traits()}


def may_write(source: str, keys: set[str]) -> bool:
    """Whether a text of `source` may be one of `keys`: between quotes, or alone in a part of an f-string, on lines a backslash carries over
    or not. What cannot is not parsed. Not seen: a key written in two texts side by side (`"vi" "be"`), or with an escape."""
    return re.search(rf"""["'}}:](?:{"|".join(map(re.escape, keys))})["'{{}}]""", source.replace("\\\n", "")) is not None


def harnesses_named_in(source: str, keys: set[str]) -> list[int]:
    """The lines of `source` that write a harness's key as a text of its own (a docstring aside)."""
    if not may_write(source, keys):
        return []
    nodes = nodes_of(source)
    docs = {id(n.value) for n in nodes[ast.Expr]}
    return sorted(n.lineno for n in nodes[ast.Constant] if n.value in keys and id(n) not in docs)


def test_a_harness_is_named_by_its_adapters_alone():
    keys = harness_keys()
    assert len(keys) >= 2, "one harness or none: the guard would hold nothing"
    found = {path: lines for path, text in production().items() if (lines := harnesses_named_in(text, keys))}
    named = {f: lines for f, lines in found.items() if f not in HARNESS_NAMED}
    assert not named, f"a harness is named outside its adapters (ask its traits, `Sessions.harnesses`, instead of its name): {named}"
    assert set(HARNESS_NAMED) <= set(found), (
        f"no longer names a harness, to remove from HARNESS_NAMED: {sorted(set(HARNESS_NAMED) - set(found))}"
    )


def test_the_harness_guard_bites():
    assert harnesses_named_in('"""vibe"""\nif harness == "vibe":\n    x = {"claude": 1}\ny = "claude code"\n', {"claude", "vibe"}) == [2, 3]
    for text in ('r"vibe"', '"""\\\nvibe"""', '"vi\\\nbe"', 'f"{y}vibe"', 'f"vibe{y}"', 'f"{y:vibe}"'):
        assert harnesses_named_in(f"x = {text}\n", {"claude", "vibe"}) == [1], text


# What a form allows is what its entry of `artifact.FORMS` says, and a rule outside Artefact asks that, never the form's name: a rule that compares a name is one another form cannot have.
# The guard reads three ways of naming a form: an operand of a comparison, the value of `form=`, and the keys of a literal dict, tuple, list or set holding two forms or more. A docstring and a lone constant are left.
FORM_NAMED = {
    "domain/debussy/board/prompts.py": "what Board tells its agent of each form is about the card around it, which Artefact may not say (`APART`)",
}


def forms_named_in(source: str, keys: set[str]) -> list[int]:
    """The lines of `source` that name a form as a text of its own, by a comparison, `form=`, a dict of forms or a tuple, list or set of them (a docstring aside)."""
    if not may_write(source, keys):
        return []
    named = lambda n: isinstance(n, ast.Constant) and n.value in keys  # noqa: E731

    def operands(n: ast.expr) -> Iterator[ast.expr]:
        if isinstance(n, (ast.Tuple, ast.List, ast.Set)):
            for e in n.elts:
                yield from operands(e)
        elif isinstance(n, ast.IfExp):
            yield from operands(n.body)
            yield from operands(n.orelse)
        else:
            yield n

    nodes = nodes_of(source)
    alone = [x for n in nodes[ast.Compare] for x in (n.left, *n.comparators)] + [n.value for n in nodes[ast.keyword] if n.arg == "form"]
    listed = [n.keys for n in nodes[ast.Dict]] + [n.elts for kind in (ast.Tuple, ast.List, ast.Set) for n in nodes[kind]]
    found = {o.lineno for x in alone for o in operands(x) if named(o)}
    for these in ([x for x in group if named(x)] for group in listed):
        found |= {x.lineno for x in these} if len(these) >= 2 else set()
    return sorted(found)


@pytest.mark.proves("518:C1")
def test_no_form_is_named_outside_artifact():
    from debussy.artifact import FORMS

    keys = set(FORMS)
    assert len(keys) >= 2, "one form or none: the guard would hold nothing"
    found = {path: lines for path, text in code_outside("artifact").items() if (lines := forms_named_in(text, keys))}
    named = {f: lines for f, lines in found.items() if f not in FORM_NAMED}
    assert not named, f"a form is named outside Artefact (ask its entry of `FORMS`, a trait, instead of its name): {named}"
    assert set(FORM_NAMED) <= set(found), f"no longer names a form, to remove from FORM_NAMED: {sorted(set(FORM_NAMED) - set(found))}"


@pytest.mark.proves("518:C1")
def test_the_form_guard_bites():
    source = '"""file"""\nif a.form == "link" or b in ("dag", "x"):\n    t = {"captures": 1, "server": 2}\nv = V(form="file" if u else "link")\nw = {"file": kept}\nkind = "server"\n'
    assert forms_named_in(source, {"file", "link", "dag", "captures", "server"}) == [2, 3, 4]
    listed = 'RECIPE_FORMS = ("server", "captures")\nok = form in RECIPE_FORMS\nP = {"file", "link"}\nQ = ["dag"]\n'
    assert forms_named_in(listed, {"file", "link", "dag", "captures", "server"}) == [1, 3]


# ADR 0057: an extension names the core, the core never names an extension nor holds its code: it finds them by entry point (the folders of `extensions/`, but the template, and the intents its README gives).
# A bare word such as « schedule » is also an everyday word, so the guard names an extension through what only it would say: its package (`debussy_<name>`, `debussy-<name>`) or its table or folder; its engine's name is held as a word.
ENGINES: tuple[str, ...] = ()  # what an extension runs on, which the core knows no more than the extension


def extension_names() -> list[str]:
    intents = re.findall(r"^\*\*(\w+)\.\*\*", (ROOT / "extensions" / "README.md").read_text(), re.M)
    folders = [p.name for p in (ROOT / "extensions").iterdir() if p.is_dir() and p.name != "template"]
    return sorted({n.lower() for n in [*intents, *folders]})


def names_of_extensions_in(text: str, names: list[str]) -> list[str]:
    """What `text` says of the extensions `names`: their package, their table or folder, and their engines' names."""
    low = text.lower()
    said = [
        n
        for n in names
        if n.lower() in low and re.search(rf"debussy[_-]{re.escape(n)}\b|\bextensions[./]{re.escape(n)}\b", text, re.IGNORECASE)
    ]
    return said + [e for e in ENGINES if re.search(rf"\b{e}\b", text, re.IGNORECASE)]


def test_the_core_names_no_extension_and_holds_none_of_their_code():
    names = extension_names()
    assert {"vpn", "schedule"} <= set(names), "the intents of extensions/README.md are not read: the guard would hold nothing"
    found = []
    for path in files_under(CORE):
        if path == Path(__file__).resolve():
            continue
        try:
            text = path.read_text(encoding="utf-8")
        except UnicodeDecodeError:
            continue
        found += [f"{path.relative_to(CORE)}: {n}" for n in names_of_extensions_in(text, names)]
    assert not found, "the core names an extension (it is discovered by entry point, ADR 0057):\n" + "\n".join(found)


def test_the_core_ships_three_packages_and_no_extension_package():
    packages = {p.parent.name for edge in ("domain", "cli", "gateway") for p in (CORE / edge).glob("*/__init__.py")}
    assert packages == {"debussy", "debussy_cli", "debussy_gateway"}, "a package of the core that is not Debussy's: " + str(packages)


def test_the_core_provides_no_extension_through_its_own_entry_points():
    for edge in ("domain", "cli", "gateway"):
        declared = tomllib.loads((CORE / edge / "pyproject.toml").read_text()).get("project", {}).get("entry-points", {})
        assert "debussy.extensions" not in declared, f"core/{edge} provides an extension: only an extension's package does"


def test_the_extension_guard_bites():
    names = ["vpn", "schedule"]
    assert names_of_extensions_in("from debussy_vpn import wire; [extensions.schedule]", names) == ["vpn", "schedule"]
    assert names_of_extensions_in("a schedule for the vpn, a debussy_scheduler", names) == []
    assert names_of_extensions_in("`extensions/vpn/` and debussy-vpn", names) == ["vpn"]


# The ledger's lock guards its connection (conftest: `Watched`, `outside`): production code uses the connection only with the lock held,
# and what is slow and outside the ledger only with it released. The whole suite holds both; these prove the guard bites.


def _written_in(module: str, source: str) -> Any:
    """The function `f` of `source`, as if written in `module`: the guard reads the modules of the frames that use the ledger."""
    namespace: dict[str, Any] = {"__name__": module}
    exec(compile(source, f"<{module}>", "exec"), namespace)
    return namespace["f"]


def test_the_lock_guard_bites(world):
    from conftest import FAULTS, outside

    read = "def f(db): return db.execute('SELECT 1').fetchone()"
    store, service = _written_in("debussy.board.store", read), _written_in("debussy.board.service", read)
    store(world.ledger.db)
    world.ledger.db.execute("SELECT 1")
    with world.ledger.lock:
        service(world.ledger.db)
        outside(world.ledger, "nothing", lambda: None)
    outside(world.ledger, "a process", lambda: None)()
    assert FAULTS == []
    service(world.ledger.db)
    _written_in("debussy.board.service", "def f(store, db): return store(db)")(store, world.ledger.db)
    with world.ledger.lock:
        outside(world.ledger, "a process", lambda: None)()
    breaches, FAULTS[:] = list(FAULTS), []
    assert len(breaches) == 3
    assert all("debussy.board.service.f (line 1)" in b for b in breaches[:2])
    assert breaches[2] == "a process called with the ledger's lock held"


# ADR 0057, D7: the import rules of an extension's package. import-linter reads packages it can import by name and the core names no
# extension, so the contracts cannot list them: this walks `extensions/*/debussy_*` (a pattern, never a name) and holds the same three rules.
EXTENSIONS = CORE.parent / "extensions"
HTTP = {"fastapi", "starlette", "uvicorn", "httpx"}
CLIS = {"debussy_cli", "typer", "click"}
EDGE = "gateway"  # the module of an extension that may speak HTTP: `debussy_<name>/gateway.py` or `gateway/`


def imported_by(source: str) -> set[str]:
    """The modules `source` imports, whole dotted names."""
    found: set[str] = set()
    for node in imports_of(source):
        if isinstance(node, ast.Import):
            found |= {a.name for a in node.names}
        elif node.module and not node.level:
            found.add(node.module)
    return found


def extension_faults(relative: str, source: str) -> list[str]:
    """What the file `relative` (from its package: `gateway.py`, `engine/run.py`) imports against the rules: no HTTP outside its gateway
    module, no CLI anywhere (a gateway never imports the CLI), and of the core's bricks their package alone (ADR 0014, D1)."""
    edge = relative.split("/")[0].removesuffix(".py") == EDGE
    faults = []
    for module in sorted(imported_by(source)):
        top = module.split(".")[0]
        parts = module.split(".")
        if top in CLIS:
            faults.append(f"{relative}: {module} (an extension is no edge of the CLI)")
        elif top in HTTP and not edge:
            faults.append(f"{relative}: {module} (HTTP is the gateway module's alone)")
        elif top == "debussy_gateway" and (len(parts) > 1 or not edge):
            faults.append(f"{relative}: {module} (the gateway is reached as `from debussy_gateway import Who`, from the gateway module)")
        elif top == "debussy" and len(parts) > 2 and parts[1] != "kernel":
            faults.append(f"{relative}: {module} (a brick is reached through its package)")
    return faults


def extension_packages() -> list[Path]:
    return sorted(EXTENSIONS.glob("*/debussy_*"))


def test_an_extension_s_package_holds_the_import_rules_of_the_core():
    assert extension_packages(), "extensions/*/debussy_* finds nothing: the guard would hold nothing"
    faults = [
        fault
        for package in extension_packages()
        for file in package.rglob("*.py")
        for fault in extension_faults(str(file.relative_to(package)), file.read_text(encoding="utf-8"))
    ]
    assert not faults, "an extension's package breaks a rule of the core (ADR 0057, D7):\n" + "\n".join(faults)


def test_the_extension_import_guard_bites():
    bad = "import fastapi\nfrom debussy_cli import app\nfrom debussy.session.store import Store\nfrom debussy.kernel.caller import engine\n"
    assert len(extension_faults("engine.py", bad)) == 3
    assert [f for f in extension_faults("gateway/routes.py", bad) if "fastapi" in f] == []
    assert not extension_faults("engine.py", "from debussy.session import Sessions\nfrom debussy.kernel.extension import config\n")
    assert len(extension_faults("gateway.py", bad)) == 2  # an edge may speak HTTP, never the CLI


@pytest.mark.proves("446:C2")
def test_the_extension_import_guard_bites_on_the_gateway_package():
    # `Who` is the extension's one door to the gateway: `from debussy_gateway import Who`, in its `gateway` module, never a file of the package.
    assert extension_faults("gateway.py", "from debussy_gateway import Who\n") == []
    assert len(extension_faults("gateway.py", "from debussy_gateway.director import Who\n")) == 1
    assert len(extension_faults("service.py", "from debussy_gateway import Who\n")) == 1


# AN EXTENSION TAKES OF THE CORE ONLY ITS PART (ADR 0057). An extension is handed the whole `Debussy`, so nothing but a list kept it from depending on all of the core.
# `domain/debussy/interface.json` is that list, as `console/app/interface.json` is the console's: the names an extension's package imports of the core and the members of the `Debussy` it is handed, down to the verb.
# The file is the one pin: its diff is the decision.
OFFERED_FILE = DOMAIN / "interface.json"
HANDED = "debussy.build.Debussy"


def offered_part() -> list[str]:
    import json

    return list(json.loads(OFFERED_FILE.read_text(encoding="utf-8")))


def taken_by(source: str) -> set[str]:
    """What the `source` of an extension takes of the core: the names it imports from `debussy` or `debussy_gateway` (under
    `TYPE_CHECKING` too: a type is part of the contract), and, for each outermost chain of attributes from the `Debussy` it is handed,
    that member and its verb.

    shortcut: a verb called on an imported class (`Sessions`, offered whole) or through a local alias is not traced: what is pinned is the
    class, or the member reached. To refine when a second extension takes the class of a whole brick."""
    taken: set[str] = set()
    nodes = tuple(ast.walk(ast.parse(source)))
    inner = {id(n.value) for n in nodes if isinstance(n, ast.Attribute)}
    for n in nodes:
        if isinstance(n, ast.ImportFrom) and n.level == 0 and n.module and n.module.split(".")[0] in ("debussy", "debussy_gateway"):
            taken |= {f"{n.module}.{a.name}" for a in n.names}
        elif isinstance(n, ast.Import):
            taken |= {a.name for a in n.names if a.name.split(".")[0] in ("debussy", "debussy_gateway") and "." in a.name}
        elif isinstance(n, ast.Attribute) and id(n) not in inner and (chain := _chain(n, {})):
            taken.add(".".join([HANDED, *chain[:2]]))
    return taken


def test_the_offered_part_is_sorted_and_without_doubles():
    part = offered_part()
    assert part == sorted(set(part))


@pytest.mark.proves("515:C2")
def test_an_extension_takes_of_the_core_only_its_part():
    assert extension_packages(), "extensions/*/debussy_* finds nothing: the guard would hold nothing"
    offered = set(offered_part())
    faults = [
        f"{file.relative_to(EXTENSIONS)}: {name}"
        for package in extension_packages()
        for file in sorted(package.rglob("*.py"))
        for name in sorted(taken_by(file.read_text(encoding="utf-8")) - offered)
    ]
    assert not faults, (
        "an extension takes of the core what its part does not offer (ADR 0057): add the name to core/domain/debussy/interface.json in a "
        "commit that says why, or do not take it:\n" + "\n".join(faults)
    )


@pytest.mark.proves("515:C2")
def test_every_name_the_core_offers_exists(world):
    missing: list[str] = []
    for name in offered_part():
        if name.startswith(HANDED + "."):
            target: Any = world.debussy
            for step in name.removeprefix(HANDED + ".").split("."):
                if not hasattr(target, step):
                    missing.append(name)
                    break
                target = getattr(target, step)
            continue
        module, _, attr = name.rpartition(".")
        try:
            found = hasattr(importlib.import_module(module), attr) or importlib.util.find_spec(name) is not None
        except ImportError:
            found = False
        if not found:
            missing.append(name)
    assert not missing, "the core no longer offers what its part promises (a rename breaks the published extensions):\n" + "\n".join(
        missing
    )


@pytest.mark.proves("515:C2")
def test_the_offered_part_guard_bites():
    outside = "from debussy.card import Cards\nimport debussy.kernel.work as w\n\ndebussy.cards.archive(1)\n"
    inside = "from debussy.session import Tell\ndebussy.cards.create(1)\nself.debussy.boards.get(1).board.name\nbricks().settings.runtime\n"
    offered = {
        "debussy.session.Tell",
        f"{HANDED}.cards.create",
        f"{HANDED}.boards.get",
        f"{HANDED}.settings.runtime",
    }
    assert taken_by(outside) - offered == {
        "debussy.card.Cards",
        "debussy.kernel.work",
        f"{HANDED}.cards.archive",
    }
    assert taken_by(inside) == offered


# The core declares no agent (ADR 0017 A12, ADR 0032): an agent is the instance's file, which it pulls from a template of the package. In
# the code of the core, an `Agent(...)` is only ever its id (a bare one, Claude Code's defaults), and the names of the declarations that
# were there are gone.

AGENT_NAMES = re.compile(r"\b(CORE_AGENTS|HR_AGENT|core_agent)\b")


def code_of_the_core() -> list[Path]:
    """The Python of the core that runs in production: no tests, no conftest."""
    return [
        p
        for p in files_under(CORE)
        if p.suffix == ".py" and "tests" not in p.relative_to(CORE).parts and not p.name.startswith(("test_", "conftest"))
    ]


@rule
def agents_declared_in(nodes: Nodes) -> list[int]:
    """The lines of a source that call `Agent(...)` with anything but its id."""
    return [n.lineno for n in nodes[ast.Call] if getattr(n.func, "id", "") == "Agent" and (n.keywords or len(n.args) > 1)]


def test_the_core_declares_no_agent():
    found = []
    for p in code_of_the_core():
        text = p.read_text(encoding="utf-8")
        if p != DOMAIN / "agent" / "identity.py":
            found += [f"{p.relative_to(CORE)}:{n}: Agent(…)" for n in agents_declared_in(text)]
        found += [f"{p.relative_to(CORE)}: {m.group(0)}" for m in AGENT_NAMES.finditer(text)]
    assert not found, "the core declares an agent (the instance's file does, pulled from a template):\n" + "\n".join(found)


def test_the_agent_guard_bites():
    assert agents_declared_in("Agent('lead', model='opus')\nAgent('lead', 'x')\nAgent('lead')\nAgent(id).over(x)") == [1, 2]
    assert AGENT_NAMES.search("x = core_agent('hr')") and not AGENT_NAMES.search("the core agents")


# Nor does the core migrate the instance's files (ADR 0096): a change to the form of `agents/`, `boards/`,
# `cast.toml` or `debussy.toml` is a card of the steward, which applies the diff and validates it; the core reads the current form and
# refuses the old one, saying where. The only migrations are the ledger's (`schema.MIGRATIONS`). MIGRATES only shrinks.

MIGRATION = re.compile(r"_?migrate(_\w+)?")
MIGRATES = {
    "domain/debussy/kernel/sqlite.py": "Ledger._migrate, the ledger's migrations (schema.MIGRATIONS)",
}


@rule
def migrations_in(nodes: Nodes) -> list[int]:
    """The lines of a source that define a `migrate*` function or declare a `migrate*` command."""
    functions = [n for n in [*nodes[ast.FunctionDef], *nodes[ast.AsyncFunctionDef]] if MIGRATION.fullmatch(n.name)]
    commands = [
        n
        for n in nodes[ast.Call]
        if getattr(n.func, "attr", "") == "command"
        and any(
            isinstance(a, ast.Constant) and isinstance(a.value, str) and a.value.startswith("migrate")
            for a in [*n.args[:1], *(k.value for k in n.keywords if k.arg == "name")]
        )
    ]
    return sorted(n.lineno for n in [*functions, *commands])


@pytest.mark.proves("456:C4")
def test_the_core_has_no_migration_verb_but_the_ledgers():
    found = [
        f"{p.relative_to(CORE)}:{n}"
        for p in code_of_the_core()
        if p.relative_to(CORE).as_posix() not in MIGRATES
        for n in migrations_in(p.read_text(encoding="utf-8"))
    ]
    assert not found, "the core migrates a file of the instance (a card of the steward does, ADR 0096):\n" + "\n".join(found)
    assert all((CORE / p).is_file() for p in MIGRATES), "a migration of MIGRATES is gone: remove it from the list"


@pytest.mark.proves("456:C4")
def test_the_migration_guard_bites():
    assert migrations_in("def migrate_x(): ...\nclass A:\n    def _migrate(self): ...\n    async def migrate(self): ...") == [1, 3, 4]
    assert migrations_in("app.command('migrate-personas')(f)\napp.command('list')(g)") == [1]
    assert migrations_in("@app.command(name='migrate-personas')\ndef f(): ...\n@app.command(name='list')\ndef g(): ...") == [1]
    assert migrations_in("def migrated(self): ...\ndef migration(self): ...\nx = 'migrate'") == []
    assert all("sqlite.py" in p for p in MIGRATES)


# Nor does the core tell an agent what to do (ADR 0017 A12, glossary « Pointer »): no string of a brick names a `debussy <noun> <verb>` but where it points to read.
# IN_RUN is the closed list of those the core keeps, by file, and it only shrinks: an instruction is the template's, never the core's.
# What a refusal says (read by whoever was refused) and a docstring are not told to an agent: they are not read.

COMMAND = re.compile(r"\bdebussy (?:assignment|session|agent|board|plan|card|run|instance|test|help)\b(?: [a-z][a-z-]*)?")
REFUSALS = {"refused", "invalid", "not_found", "DomainError"}

IN_RUN = {
    "board/definitions.py": {
        "debussy board create"
    },  # why a file at the form of an id is left aside, read by the Director in `board list` (ADR 0076)
    "agent/conversation.py": {"debussy session annotate"},  # a conversation's brief points to how a session retitles itself
    "agent/fiche.py": {"debussy agent show"},  # the fiche ends on the pointer to the rest of the agent
    "agent/learning.py": {"debussy agent show"},  # the learning's brief points to the agent it studies
    "agent/model.py": {"debussy session show"},  # the ending of a delegation points to its session
    "agent/identity.py": {
        "debussy agent documents",
        "debussy help",
    },  # the first message points to the documents the team keeps, one line instead of the list, and to `debussy help`
    "board/grammar.py": {"debussy board preset", "debussy run"},  # the grammar of a board's file, pushed: a format, drawn from the code
    "board/prompts.py": {
        "debussy board show",  # where a steward reads its board
        "debussy card list",  # where the steward of a lot reads its cards, in `lot` (card 598: a pointer, no instruction)
        "debussy board lot",  # how the steward of a lot writes its goal, in `lot` (card 635)
        "debussy card create",  # how it creates a card, in `lot` (card 635)
        "debussy card lot",  # how it attaches that card to its lot, in `lot` (card 635)
        "debussy board check",  # the oracle of the grammar: where a board's file is checked, in `unreadable`
        "debussy test",  # where a handler reads the board's test steps (`TESTING`)
    },
    "instance/extensions.py": {"debussy instance show"},  # where one reads the state of the extensions
    "instance/shortcuts.py": {"debussy instance show"},  # where one reads what the shortcut tables choose
    "instance/upkeep.py": {"debussy instance show"},  # where one reads the instance's definition, as Debussy reads it
    "board/notices.py": {"debussy card show"},  # the notice a stage steward or the archivist is told points to the card
    "board/reliefs.py": {"debussy card show"},  # the handover a relieved steward is told points to the cards it kept
    "build.py": {"debussy run output"},  # the end of a detached job points to where its output is read
    "plan/prompts.py": {
        "debussy plan show",
        "debussy card show",
        "debussy card artifact",
    },  # where a plan's recruit reads the plan; the handoffs a card receives, as pointers
    "card/model.py": {"debussy card show"},
    "card/service.py": {"debussy card show"},
    "card/record.py": {"debussy card show"},  # the handler told of a link posed or taken off is pointed to its card
    "session/model.py": {"debussy session show"},
}
# A permission is not a message: the verbs no agent runs, handed to Claude Code as tools its agent never has, and never told to it.
PERMISSIONS = {
    "card/model.py": {"debussy card decide"},  # a decision is the Director's (ADR 0065, D6): the whole verb, its options in any order
}


@rule
def commands_told_in(nodes: Nodes) -> set[str]:
    """The `debussy <noun> <verb>` the strings of a source name, but its docstrings and what its refusals say."""
    refusals = [n for n in nodes[ast.Call] if getattr(n.func, "id", getattr(n.func, "attr", "")) in REFUSALS]
    aside = docstrings(nodes, ast.Module, ast.FunctionDef, ast.ClassDef) | {id(x) for n in refusals for x in ast.walk(n)}
    told = [n.value for n in nodes[ast.Constant] if isinstance(n.value, str) and id(n) not in aside]
    return {m.group(0) for text in told for m in COMMAND.finditer(text)}


@pytest.mark.proves("456:C5")
def test_the_core_names_no_command_to_an_agent():
    domain = {path.removeprefix("domain/debussy/"): text for path, text in production().items() if path.startswith("domain/debussy/")}
    told = {path: found for path, text in domain.items() if (found := commands_told_in(text))}
    kept = {f: IN_RUN.get(f, set()) | PERMISSIONS.get(f, set()) for f in {*IN_RUN, *PERMISSIONS}}
    new = {f: sorted(c - kept.get(f, set())) for f, c in told.items() if c - kept.get(f, set())}
    gone = {f: sorted(c - told.get(f, set())) for f, c in kept.items() if c - told.get(f, set())}
    assert not new, f"the core names a command to an agent (a pointer goes in IN_RUN, an instruction in a template): {new}"
    assert not gone, f"no longer named: remove it from IN_RUN: {gone}"


@pytest.mark.proves("456:C5")
def test_the_command_to_an_agent_guard_bites():
    source = '"""debussy card show in a docstring"""\nx = f"Lance `debussy card state --id 3` puis debussy run"\nraise refused("X", "debussy board show")\n'
    assert commands_told_in(source) == {"debussy card state", "debussy run"}


# The core says handler (ADR 0073): the former word, `orchestrat…`, is kept only where a file proves it is refused, a migration or a removed route says it, or in its ordinary sense (SAYS_ORCHESTRATOR, with its reason).
# The guard reads core/, docs/ and the READMEs of the instances, leaving out the ADRs, the dated notes (what was written then stays) and the glossary's _Avoid_ line.
# Anything else fails: the renaming holds against the branches still in flight.
FORMER_WORD = re.compile(r"orchestrat", re.IGNORECASE)
TOLD_ELSEWHERE = ("docs/adr/", "docs/research/", "docs/operating/")
SKIPPED_DIRS = {"node_modules", ".nuxt", ".output", ".data", ".venv", "__pycache__", "dist", ".pytest_cache"}
SAID_SUFFIXES = {".py", ".ts", ".vue", ".mjs", ".toml", ".md", ".json"}
AVOID_LINE = "_Avoid_: Orchestrator (the former word, ADR 0073), card session, worker, taskmaster"
# A page orchestrates and a component presents (the console's rule, AGENTS.md): the word in its ordinary sense, in the console only,
# on a line that also says page or presenter, or with the verb alone (a card's post is a noun: its orchestrator, in the console, is the
# former word and fails).
PAGE_SENSE = re.compile(r"\bpages?\b|presenters?|\borchestrates?\b", re.IGNORECASE)
SAYS_ORCHESTRATOR: dict[str, str] = {
    # the migration rewrites the role the core composed, and the schema lists it
    "core/domain/debussy/card/store.py": "SCHEMA_V20: `card-orchestrator` becomes `card-handler`",
    "core/domain/debussy/schema.py": "the line of SCHEMA_V20 in MIGRATIONS",
    # the tests that feed the former forms to the code that reads them
    "core/domain/tests/test_board_model.py": "proves the former key of a card type, and the board-wide one, are refused",
    "core/domain/tests/test_card_handler_role.py": "seeds a ledger with the former role and migrates it",
    "core/gateway/tests/test_card_gateway.py": "the route `/cards/{id}/orchestrator` is gone, with no alias",
    "core/domain/debussy/runtime/notes.toml": "the note of card 318 says what the former key becomes: the former words are its subject (card 455)",
    # this file: the migration's comment above, and this guard
    "core/tests/test_architecture.py": "SCHEMA_V20 in the pins, and the guard itself",
}


def the_former_word_in(path: str, text: str) -> list[str]:
    """The lines of `path` (relative to the repository root) that say the former word where nothing allows it."""
    if path.startswith(TOLD_ELSEWHERE) or path in SAYS_ORCHESTRATOR or "orchestrat" not in text.lower():
        return []
    return [
        f"{path}:{n}: {line.strip()[:120]}"
        for n, line in enumerate(text.splitlines(), 1)
        if FORMER_WORD.search(line) and line != AVOID_LINE and not (path.startswith("core/console/") and PAGE_SENSE.search(line))
    ]


# The core says steward (ADR 0074): the four posts that were the "masters" are stewards. The former word stays where a test proves it is refused or a migration and a removed route say it (SAYS_MASTER, each with its reason),
# and as the stored id of a post's board, `poste-master-<board>`: a board's id names its file, its owner and its rows, so it keeps the word it was born with (`poste.STORED`). The ADRs, the dated notes and the glossary's _Avoid_ lines are left out.
# Anything else fails: the renaming holds against the branches still in flight. The pattern takes `the_master_x` and `\nmaster = ` too, not `taskmaster`; a foreign use of `master` is named here with its reason.
MASTER_WORD = re.compile(r"(?<![a-z0-9])masters?(?![a-z0-9])", re.IGNORECASE)
# Said anywhere, and named: the stored id of a post's board and the function that composes it (`poste.master_of`, kept by the Director's
# decision), and SQLite's own table, which the migrations' tests read.
STORED_ID = re.compile(r"poste-master\b|\bmaster_of\b|\bsqlite_master\b")
SAYS_MASTER: dict[str, str] = {
    # the migration and the stored id
    "core/domain/debussy/board/store.py": "SCHEMA_V15 renames the roles and the names the core composed: the old ones are its subject",
    # the tests that feed the former forms to the code that reads them
    "core/domain/tests/test_steward_names_migration.py": "seeds a ledger with the former roles and names and migrates it",
    "core/domain/tests/test_agents.py": "a former ledger of the Session tests, whose agent is named `master`: the schema of its time",
    "core/domain/tests/test_board_model.py": "proves the former keys of a board are refused",
    "core/domain/tests/test_instance.py": "proves `[instance] master` is refused",
    "core/cli/tests/test_board_cli.py": "the helps say the former word nowhere",
    "core/gateway/tests/test_gateway.py": "the former name `instance-master` no longer answers as an assignment: the route says nothing of it",
    "core/gateway/tests/test_board_gateway.py": "the route `/boards/{id}/master` is gone, with no alias",
    "core/domain/debussy/runtime/notes.toml": "the note of card 318 says what the former keys become: the former words are its subject (card 455)",
    # this file: the migration's pin, and this guard
    "core/tests/test_architecture.py": "SCHEMA_V15 in the pins, and the guard itself",
}


def the_master_word_in(path: str, text: str) -> list[str]:
    """The lines of `path` that say `master` where nothing allows it: the stored id of a post's board is not the word."""
    if path.startswith(TOLD_ELSEWHERE) or path in SAYS_MASTER or "master" not in text.lower():
        return []  # the stored id says the word itself: a file that says it is read line by line
    return [
        f"{path}:{n}: {line.strip()[:120]}"
        for n, line in enumerate(text.splitlines(), 1)
        if MASTER_WORD.search(STORED_ID.sub("", line).replace("\\n", " "))
        and not (path == "docs/GLOSSARY.md" and line.startswith("_Avoid_:"))
    ]


@functools.cache
def files_that_say_handler() -> tuple[Path, ...]:
    """The files the words of the core are read in, found once for a worker: the folders of SKIPPED_DIRS are not walked (the
    console's `node_modules` alone holds some 45 000 entries)."""
    kept = []
    for top in (CORE, ROOT / "docs", ROOT / "instance"):
        for folder, dirs, names in os.walk(top):
            dirs[:] = [d for d in dirs if d not in SKIPPED_DIRS]
            kept += [p for n in names if (p := Path(folder, n)).suffix in SAID_SUFFIXES and not n.endswith(".gen.ts") and p.is_file()]
    return tuple(
        p
        for p in kept
        if p.is_relative_to(CORE) or p.is_relative_to(ROOT / "docs") or (p.name == "README.md" and p.parent.parent.name == "instance")
    )


def test_the_core_says_handler():
    files = files_that_say_handler()
    names = {p.relative_to(ROOT).as_posix() for p in files}
    assert {
        "core/domain/debussy/card/model.py",
        "docs/GLOSSARY.md",
        *(p.relative_to(ROOT).as_posix() for p in (ROOT / "instance").glob("*/README.md")),
    } <= names
    said = [line for p in files for line in the_former_word_in(p.relative_to(ROOT).as_posix(), p.read_text(encoding="utf-8"))]
    assert not said, (
        "the core says handler, not the former word (ADR 0073; a place that must say it goes in SAYS_ORCHESTRATOR):\n" + "\n".join(said)
    )
    assert not [f for f in SAYS_ORCHESTRATOR if f not in names], "a place of SAYS_ORCHESTRATOR no longer exists"
    assert not [f for f in SAYS_ORCHESTRATOR if not FORMER_WORD.search((ROOT / f).read_text(encoding="utf-8"))], (
        "a place of SAYS_ORCHESTRATOR no longer says the former word: remove it from the list"
    )


def test_the_handler_guard_bites():
    seeded = "def test_x():\n    assert card.orchestrator is None\n"
    assert the_former_word_in("core/domain/tests/test_seeded.py", seeded) == [
        "core/domain/tests/test_seeded.py:2: assert card.orchestrator is None"
    ]
    assert the_former_word_in("docs/GLOSSARY.md", "A card's Orchestrator tells it.\n") != []
    assert the_former_word_in("instance/x/README.md", "the Card orchestrator\n") != []
    assert (
        the_former_word_in("core/console/layers/card/app/pages/x.vue", "// a card's orchestrator\n") != []
    )  # the console's card, not its page
    assert the_former_word_in("core/console/layers/card/app/pages/x.vue", "// the page orchestrates, its components present\n") == []
    assert the_former_word_in("docs/GLOSSARY.md", AVOID_LINE + "\n") == []
    assert the_former_word_in("docs/adr/0021-x.md", "the card's orchestrator\n") == []
    assert the_former_word_in("docs/research/x.md", "the card's orchestrator\n") == []
    assert the_former_word_in("docs/operating/x.md", "the card's orchestrator\n") == []
    assert the_former_word_in("core/domain/debussy/card/store.py", "the card orchestrator\n") == []
    assert the_former_word_in("core/domain/debussy/card/model.py", "the card orchestrator\n") != []


def test_the_core_says_steward():
    files = [*files_that_say_handler(), ROOT / "AGENTS.md"]
    names = {p.relative_to(ROOT).as_posix() for p in files}
    assert {"AGENTS.md", "core/domain/debussy/board/grammar.py", "docs/GLOSSARY.md"} <= names
    said = [line for p in files for line in the_master_word_in(p.relative_to(ROOT).as_posix(), p.read_text(encoding="utf-8"))]
    assert not said, (
        "the core says steward, not master (ADR 0074; a place that must say the former word goes in SAYS_MASTER):\n" + "\n".join(said)
    )
    assert not [f for f in SAYS_MASTER if f not in names], "a place of SAYS_MASTER no longer exists"
    assert not [f for f in SAYS_MASTER if not MASTER_WORD.search((ROOT / f).read_text(encoding="utf-8"))], (
        "a place of SAYS_MASTER no longer says the former word: remove it from the list"
    )


def test_the_steward_guard_bites():
    seeded = "def test_x():\n    assert board.master is None  # the Board Master's file\n"
    assert the_master_word_in("core/domain/tests/test_seeded.py", seeded) == [
        "core/domain/tests/test_seeded.py:2: assert board.master is None  # the Board Master's file"
    ]
    for line in ("the Instance Master\n", "stage-master\n", "master-b.2\n", "Master du board b\n", "its masters\n", "MASTER\n"):
        assert the_master_word_in("core/domain/debussy/card/model.py", line) != [], line
    assert the_master_word_in("AGENTS.md", "the Task Master watches\n") != []
    assert the_master_word_in("docs/GLOSSARY.md", "A board's master tells it.\n") != []
    assert the_master_word_in("instance/x/README.md", "the Board Master\n") != []
    assert the_master_word_in("core/domain/tests/test_x.py", 'board="poste-master-flux"; query="poste-master"; poste.master_of(b)\n') == []
    assert the_master_word_in("core/domain/tests/test_x.py", "SELECT name FROM sqlite_master\n") == []
    assert the_master_word_in("core/domain/tests/test_x.py", "def test_a_master_that_wrote():\n") != []
    assert the_master_word_in("core/domain/tests/test_x.py", '"[board]\\nmaster = \\"a\\""\n') != []
    assert the_master_word_in("core/domain/tests/test_x.py", 'board="poste-master-flux", then master\n') != []
    assert the_master_word_in("docs/GLOSSARY.md", "_Avoid_: Master (the former word, ADR 0074), supervisor\n") == []
    assert the_master_word_in("core/domain/tests/test_x.py", "_Avoid_: Master\n") != []
    assert the_master_word_in("docs/adr/0042-x.md", "its master\n") == []
    assert the_master_word_in("docs/research/x.md", "its master\n") == []
    assert the_master_word_in("docs/operating/x.md", "its master\n") == []
    assert the_master_word_in("core/domain/debussy/board/store.py", 'the_master = "master"\n') == []
    assert the_master_word_in("core/domain/debussy/card/model.py", "mastery, a grandmaster\n") == []


# What crosses the runner's seam names a place by a key, never by a path, so that the machine that runs a session may be another than the one that decided it.
# `summary`, `steps` and `trace` are read at the seat in the stream, not models that cross, so they are not walked.
CROSSES = {"Launch": True, "Ref": False, "Events": False}  # name: walked deep (the types reached from it) or by its own fields only
PATH_WORDS = ("cwd", "path", "file", "folder", "transcript")


def _leaves(tp: Any) -> list[Any]:
    """The types a field is made of: containers opened (a dict by its values), unions split."""
    args = typing.get_args(tp)
    origin = typing.get_origin(tp)
    if origin is dict:
        return _leaves(args[1])
    if origin in (tuple, list, set, frozenset, typing.Union) or str(origin) == "<class 'types.UnionType'>":
        return [leaf for a in args if a is not type(None) and a is not Ellipsis for leaf in _leaves(a)]
    return [tp]


def _fields(model: Any) -> dict[str, Any]:
    if isinstance(model, type) and issubclass(model, BaseModel):
        return {n: f.annotation for n, f in model.model_fields.items()}
    return typing.get_type_hints(model)


def path_leaks(model: Any, deep: bool, seen: set[Any] | None = None) -> list[str]:
    """The fields of `model` (and of the models it reaches, when `deep`) that hold a path: a `Path`, or a field called like one that is
    not a `PlaceKey` (or a container of them)."""
    seen = seen if seen is not None else set()
    if model in seen:
        return []
    seen.add(model)
    found: list[str] = []
    for name, tp in _fields(model).items():
        leaves = _leaves(tp)
        where = f"{model.__name__}.{name}"
        if any(leaf is Path for leaf in leaves):
            found.append(f"{where}: a Path crosses the seam, make it a PlaceKey")
        elif any(w in name for w in PATH_WORDS) and any(leaf is not PlaceKey for leaf in leaves):
            found.append(f"{where}: named like a path, it is not a PlaceKey")
        if deep:
            for leaf in leaves:
                if isinstance(leaf, type) and (issubclass(leaf, BaseModel) or hasattr(leaf, "__dataclass_fields__")):
                    found += path_leaks(leaf, deep, seen)
    return found


def test_no_absolute_path_crosses_the_runner_protocol():
    from debussy.session import runner

    found = [leak for name, deep in CROSSES.items() for leak in path_leaks(getattr(runner, name), deep)]
    assert not found, "\n".join(found)


@dataclass
class _Inner:
    folder: str


@dataclass
class _Made:
    where: Path
    cwd: str
    keys: tuple[PlaceKey, ...]
    inner: _Inner | None = None
    note: str = ""


def test_the_runner_path_guard_bites():
    assert path_leaks(_Made, True) == [
        "_Made.where: a Path crosses the seam, make it a PlaceKey",
        "_Made.cwd: named like a path, it is not a PlaceKey",
        "_Inner.folder: named like a path, it is not a PlaceKey",
    ]
    assert path_leaks(_Made, False) == path_leaks(_Made, True)[:2]


def test_the_barriers_speak_no_gate():
    """ADR 0108: « gate » is a board's entry; what holds a run is a barrier. The word stays out of Session, Queue and the kernel's words."""
    files = [
        *sorted((DOMAIN / "session").glob("*.py")),
        *sorted((DOMAIN / "queue").glob("*.py")),
        DOMAIN / "kernel" / "errors.py",
        DOMAIN / "kernel" / "settings.py",
        CORE / "cli" / "debussy_cli" / "session.py",
    ]
    word = re.compile(r"\bgates?\b", re.IGNORECASE)
    found = [f"{f.relative_to(CORE)}:{n}" for f in files for n, line in enumerate(f.read_text().splitlines(), 1) if word.search(line)]
    assert not found, f"say barrier, not gate: {found}"


HAMPEL_CONSTANT = "1.4826"  # the scale of a MAD: the mark of a Hampel computed by hand


def hampel_copies(sources: dict[str, str]) -> list[str]:
    """The files that write the constant of the scaled MAD, `kernel/usual.py` aside."""
    return [name for name, text in sources.items() if HAMPEL_CONSTANT in text and name != "domain/debussy/kernel/usual.py"]


def test_the_usual_range_is_computed_in_the_kernel_alone():
    sources = {
        p.relative_to(ROOT if root == EXTENSIONS else CORE).as_posix(): p.read_text(encoding="utf-8")
        for root in (DOMAIN, CONSOLE, EXTENSIONS)
        for p in files_under(root)
        if p.suffix in {".py", ".ts", ".vue", ".mjs"}
    }
    assert "domain/debussy/kernel/usual.py" in sources and HAMPEL_CONSTANT in sources["domain/debussy/kernel/usual.py"]
    assert not hampel_copies(sources), "a Hampel computed outside kernel/usual.py (ADR 0078, D12): call `usual_range`"


def test_the_usual_range_guard_bites():
    assert hampel_copies({"domain/debussy/agent/x.py": "spread = 3 * 1.4826 * mad", "domain/debussy/kernel/usual.py": "1.4826"}) == [
        "domain/debussy/agent/x.py"
    ]
    assert hampel_copies({"app/utils/y.ts": "const k = 2"}) == []


@pytest.mark.proves("385:C2")
def test_agent_s_wire_takes_seventeen_parameters():
    import inspect

    from debussy import agent

    assert len(inspect.signature(agent.wire).parameters) == 17
