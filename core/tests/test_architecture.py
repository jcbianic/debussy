"""The architecture's shape, where a linter cannot see it. The import rules themselves are import-linter's contracts
(`[tool.importlinter]` in core/pyproject.toml, `uv run lint-imports`); this test holds that every brick is whole and under them.

A brick lives in four places (ADR 0014): `domain/debussy/<brick>/` (its package exports `wire`, which `build.py` calls, and its
tables, which `schema.py` lists), `cli/…/<brick>.py`, `gateway/…/<brick>.py`, `console/layers/<brick>/`."""

from __future__ import annotations

import ast
import functools
import importlib
import importlib.util
import inspect
import os
import re
import sys
import textwrap
import tomllib
import typing
from collections.abc import Iterator
from dataclasses import dataclass
from pathlib import Path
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
    "agent": {"service", "store", "templates", "folder", "installed", "context", "connectors", "catalogue", "hooks"},
    "board": {
        "service",
        "store",
        "files",
        "stewards",
    },  # stewards: holds the BoardStore and the ledger's lock of the stewards' passes (card 410)
    "plan": {"files", "service", "store"},  # files reads the plan's file (plans/plan.toml); model, cut, definition and views are pure
    "card": {"service", "store", "pass_", "servers", "reading", "reads", "merges", "deposits"},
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
    },  # updating: the request of an update, a file of the runtime (UPDATING), read and written beside the draft's (card 567, T5); equip: the default library's copy, agent and persona, files and the network through the Library and Agent (card 421, T2); icon: by pathlib; align: the root's git, a lock file (card 331); draft: the worktree's lock file and its publication (card 331); repository: the module Git's reading, by a call (card 343)
    "runtime": {"service", "store", "cycle", "update", "backup", "lock", "notes"},  # notes: reads the package's notes.toml
    "artifact": {"service", "store"},
    "journal": {"service", "store"},
    "ids": {"service", "store"},
    "git": {"github", "branch", "repository", "tree", "_process", "align", "draft"},
    "cycle": set(),  # pure, all of it
    "worksite": {
        "service",
        "copies",
        "performer",
    },  # performer: the atelier's half, a folder (card 300); copies: the seat's copies of the repositories it reads, a folder, a lock, a thread (card 226)
    "library": {
        "service",
        "avatars",
        "personas",
        "skills",
        "plugin",
    },  # plugin reads the manifest and the folders of a pinned plugin (card 427); model, persona and skill are pure; avatars reads and writes the instance's `avatars/` (card 385, T1), personas its `personas/` and `cast.toml` (T2), skills its `skills/` and the copies of the libraries (T3)
    "documents": {"service"},  # the files it reads and writes, and its trace (card 385, T6); model is pure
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
    found: set[str] = set()
    for n in imports_of(source):
        if isinstance(n, ast.Import):
            found |= {a.name for a in n.names}
        elif n.module and not n.level:
            found.add(n.module)
    return sorted(
        m for m in found if m.split(".")[0] not in sys.stdlib_module_names and m != "debussy.timing" and not m.startswith("debussy.timing.")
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


def _imports(path: Path) -> set[str]:
    """The modules a file imports, as written (`from debussy import git` gives `debussy.git`)."""
    found: set[str] = set()
    for node in ast.walk(ast.parse(path.read_text())):
        if isinstance(node, ast.Import):
            found |= {a.name for a in node.names}
        elif isinstance(node, ast.ImportFrom) and node.module:
            found |= {node.module, *(f"{node.module}.{a.name}" for a in node.names)}
    return found


def test_the_library_leaves_git_and_the_copies_to_the_upstream():
    # ADR 0088, ADR 0093: what is pulled from a repository (git, the copies in the runtime, the lockfile) is the module library's; the
    # skills' library only reads skills from what it hands back, and no file of Agent runs git.
    imported = _imports(DOMAIN / "agent" / "installed.py")
    assert not {m for m in imported if m == "debussy.git" or m.startswith("debussy.git.")}
    assert "debussy.library" in imported
    for path in (DOMAIN / "agent").glob("*.py"):
        assert not {m for m in _imports(path) if m == "debussy.git" or m.startswith("debussy.git.")}, path.name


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


@functools.cache
def walked(source: str) -> tuple[ast.AST, ...]:
    """Every node of a Python `source`, its module first: parsed and walked once for a worker, since the guards read every file of
    production, each by its own rule."""
    return tuple(ast.walk(ast.parse(source)))


def pages_read(source: str) -> list[int]:
    """The lines of `source` that call `list` on the Session brick (`self._sessions.list(…)`, `sessions.list(…)`)."""
    return [
        n.lineno
        for n in walked(source)
        if isinstance(n, ast.Call)
        and isinstance(n.func, ast.Attribute)
        and n.func.attr == "list"
        and (getattr(n.func.value, "attr", None) or getattr(n.func.value, "id", None)) in ("_sessions", "sessions")
    ]


def test_a_brick_above_session_never_reads_the_consoles_page_of_sessions():
    above = [p for b in [*bricks(), *MODULES] if b != "session" for p in sorted((DOMAIN / b).rglob("*.py"))]
    found = [f"{p.relative_to(CORE)}:{n}" for p in above for n in pages_read(p.read_text(encoding="utf-8"))]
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


# What Card still reads of the stewards that worked on a card (its relations and its receipts, ADR 0065 amended, card 410 D5): a read of the card's own, by the
# post Board's `post_of` cuts from a thread. Nothing else of a steward is Card's.
CARD_READS_STEWARDS = {"steward_runs"}


@pytest.mark.proves("410:C1")
def test_card_has_no_steward_verb_view_or_naming_rule():
    found = []
    for path in sorted((DOMAIN / "card").glob("*.py")):
        for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
            if not isinstance(node, (ast.FunctionDef, ast.ClassDef)):
                continue
            named = node.name.lower()
            if (not node.name.startswith("_") and "steward" in named and node.name not in CARD_READS_STEWARDS) or node.name in {
                "post_of",
                "relief_rank",
                "reliefs",
                "Keeper",
                "Relief",
                "WatchedCard",
            }:
                found.append(f"card/{path.name}: {node.name}")
    assert not found, "\n".join(found)


@pytest.mark.proves("410:C2")
def test_the_port_of_card_asks_board_no_steward_verb_of_the_past():
    from debussy.card import board

    assert not {"relieve", "end_rotation", "tell", "steward_name", "post_of"} & {*dir(board.Board), *dir(board)}


def test_a_brick_names_no_command_of_a_brick_above_it():
    found = [
        f"{p.relative_to(CORE)}: {c}"
        for b in [*bricks(), *MODULES]
        for p in sorted((DOMAIN / b).rglob("*.py"))
        for c in commands_named(b, p.read_text(encoding="utf-8"))
    ]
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
    # The refusal of a `[persona]` block cites `debussy update notes --from 0.2.0`, the command that gives the note (card 455): without `--from`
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
        for p in sorted((DOMAIN / b).rglob("*.py")):
            found |= {(str(p.relative_to(CORE)), o) for o in options_named(p.read_text(encoding="utf-8"), theirs)}
    assert found - NAMED_ABOVE == set(), "a brick names an option of a brick above it (let the brick above write it)"
    assert NAMED_ABOVE - found == set(), "no longer named: remove it from NAMED_ABOVE"


def test_the_option_guard_bites():
    assert {"--to", "--url"} <= cli_options("card") and "--to" not in cli_options("board")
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
    },  # an agent a test declares or reads (Board no longer reads the grammar: ADR 0067)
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
}  # the runner's half before its CLI (card 300): HubHttp (300-3.1, which `runner serve` uses from 300-3.2), HubInMemory, Performer, Serve and serve, which PR 3 retires; the Hub's id and the protocol number, which T4.2a's tests read; Joined, RunnerView and Taken left it with the door, which answers with them (300-2.1)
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
        "refs",
        "unplug",
    },  # card 385 (T3): the upstream's own, read by the catalogue of skills (`library/skills.py`) beside it, which Agent's library used from outside; a test plugs a source by them
    "board": {
        "watch",
    },  # card 410 (T3): `Posts.watch` is read by Board's own task pass now, Card no longer reads it; the tests read a board's watch post by it
    "cycle": {
        "staged"
    },  # card 410 (T4): the artifacts of a type filed by stage, read by the cycle's own views alone; it passed for used while Card's journal had a reader of a `staged` line of the same name, which Board has now
    "runners": set(),  # the orders (card 300): Session writes, reads and proves them (300-1.3, 300-1.4), and its performer pushes them (300-1.5)
}  # `deposit` is the CLI's verb since it deposits a set


def exported(module: str) -> list[str]:
    tree = ast.parse((DOMAIN / module / "__init__.py").read_text(encoding="utf-8"))
    [names] = [n.value for n in tree.body if isinstance(n, ast.Assign) and any(getattr(t, "id", None) == "__all__" for t in n.targets)]
    return [e.value for e in ast.walk(names) if isinstance(e, ast.Constant) and isinstance(e.value, str)]


@functools.cache
def imports_and_reads(source: str) -> tuple[list[ast.ImportFrom], list[tuple[str, str]]]:
    """What `source` imports from a module, and the names it reads on something (`account.wire`: `("account", "wire")`), walked once:
    every module's guard reads every file of production."""
    nodes = walked(source)
    reads = [(ast.unparse(n.value), n.attr) for n in nodes if isinstance(n, ast.Attribute)]
    return [n for n in nodes if isinstance(n, ast.ImportFrom)], reads


def names_used(module: str, source: str) -> set[str]:
    """The names of `debussy.<module>` that `source` uses: imported from its package, or read on it (`account.wire`)."""
    imports, reads = imports_and_reads(source)
    used, bound = set(), {f"debussy.{module}"}
    for n in imports:
        if n.module == f"debussy.{module}":
            used |= {a.name for a in n.names}
        if n.module == "debussy":
            bound |= {a.asname or a.name for a in n.names if a.name == module}
    return used | {name for on, name in reads if on in bound}


def production_outside(module: str) -> list[str]:
    files = [*DOMAIN.rglob("*.py"), *CLI.rglob("*.py"), *GATEWAY.rglob("*.py")]
    return [p.read_text(encoding="utf-8") for p in files if (DOMAIN / module) not in p.parents and "__pycache__" not in p.parts]


def interface_unused(
    exports: list[str],
    used: set[str],
    verbs: list[str],
    called: str,
    kept: set[str],
    kept_verbs: set[str],
    properties: frozenset[str] = frozenset(),
) -> list[str]:
    """What an interface offers that nothing outside uses (`exports` against `used`, `verbs` against what `called` does with them: a
    method is called, `.verb(`, a property is read, `.verb`), but what is `kept` for the tests; and what is kept but used, or no longer offered."""
    names = [x for x in exports if not x.startswith("SCHEMA_") and x != "wire"]
    found = [f"{x}: exported, used by nothing outside" for x in names if x not in used and x not in kept]
    found += [f"{x}: kept for the tests, but used outside or not exported" for x in sorted(kept) if x in used or x not in names]
    calls, reads = set(re.findall(r"\.(\w+)\(", called)), set(re.findall(r"\.(\w+)", called))  # `\.v\(` and `\.v\b`, each once
    idle = {v for v in verbs if v not in (reads if v in properties else calls)}
    found += [f"{v}(): a verb nothing outside calls" for v in sorted(idle - kept_verbs)]
    return found + [f"{v}(): kept for the tests, but called outside or gone" for v in sorted(kept_verbs - idle)]


def test_every_name_and_verb_of_an_interface_has_a_user_outside():
    found = []
    for module in interfaces():
        sources = production_outside(module)
        used = set().union(*(names_used(module, s) for s in sources))
        unused = interface_unused(
            exported(module),
            used,
            sorted({v.partition(".")[2] for v in verbs(module)}),
            "\n".join(sources),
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
            exported("library"), set(exported("library")), [v.partition(".")[2] for v in verbs("library")], "", set(), set()
        )
        assert "invented(): a verb nothing outside calls" in unused
    finally:
        monkeypatch.undo()
        verbs.cache_clear()


def test_the_interface_guard_bites():
    assert names_used("host", "from debussy.host import Host, wire\nfrom debussy import account\naccount.wire(x)") == {"Host", "wire"}
    assert names_used("account", "from debussy import account as a\na.wire(x)\nb.quota") == {"wire"}
    assert interface_unused(["Host", "Probe", "SCHEMA_V1", "wire"], {"Host"}, ["now"], "h.now()", set(), set()) == [
        "Probe: exported, used by nothing outside"
    ]
    assert interface_unused(["Host", "Reading"], {"Host"}, ["now", "sample"], "h.now()", {"Reading"}, set()) == [
        "sample(): a verb nothing outside calls"
    ]
    # a property is used by its read, a method by its call; a verb nobody touches fails, `Personas` is not exempt
    assert interface_unused(["Host"], {"Host"}, ["now", "weighed"], "h.now()\nx = h.weighed", set(), set(), frozenset({"weighed"})) == []
    assert interface_unused(["Host"], {"Host"}, ["now", "weighed"], "h.now()", set(), set(), frozenset({"weighed"})) == [
        "weighed(): a verb nothing outside calls"
    ]
    assert interface_unused(["Host"], {"Host"}, ["now"], "h.now()", {"Gone"}, {"now"}) == [
        "Gone: kept for the tests, but used outside or not exported",
        "now(): kept for the tests, but called outside or gone",
    ]


# An interface grows by decision, never by drift: a deep module keeps a small one. Each brick's and module's interface is counted, the
# names its package exports (`__all__`) and its verbs, and pinned here. A count that moves fails: lower the pin when the interface
# shrinks; raise it only in a commit that says why the interface must grow, which the review weighs.
# A verb is a public method (a property too) of a class a caller outside can get hold of: a class the package exports (FOR_TESTS aside),
# and any class of the package that such a class holds in a public attribute or returns from a verb, and so on. A view (pydantic: data
# handed over, its methods build it) and a Protocol (a port: what the package asks, not what it offers) are walked through, not
# counted; a function the package exports is a name, not a verb. So a service cut in two, or moved out of `service.py`, counts the same.
# (`verbs`, below; `test_the_size_guard_bites` proves it. Until the pins were made honest, only the largest class of `service.py` was
# counted: where a comment says "counted since the honest pins", the number rose by measurement, the interface did not grow.)
INTERFACE = {
    # counted since the honest pins, a measurement corrected, not growth: + 2, SessionState's `live` and `of`, the value `states` returns
    "session": (
        65,
        36,
    ),  # card 577 (T2): + trees, the trees of many sessions in one read, which Card's stays use instead of a `tree` per session (21 240 reads for one board); card 466 (T1): + SCHEMA_V27, the migration of runs.sleep_cut (64 -> 65 names); card 428 (T1, ADR 0118): + Hook, the hook a Kit gives an agent (event, matcher, the key of a script), which Agent builds from the instance's hooks.toml and Claude's adapter writes in `--settings`; # card 341 (T2): + verbatim, Verbatim: the whole of what a run said and did, read again from its stream on demand, which the console unfolds and `session transcript` prints; # card 300 (300-1.5): + performer, the runner's half of the orders (`runners.serve` is given it as the family `run`), no verb; # card 225 (T5a, ADR 0106, D5): + SCHEMA_V25, the migration `schema.py` imports for session_ceilings per runner (the verbs stay: capacity, ceilings and set_ceilings take a runner); + busy, on SessionView and SessionState: whether a session is at work (going or held, or its tree works), the one rule Board and Card each wrote, five times in all; card 248 (T4.2a, ADR 0106): + SCHEMA_V24, the migration `schema.py` imports for sessions.runner, the runner a session is born at (the verbs stay: Start and SessionView carry the field, `Sessions` and `wire` take the register); card 221 (221-4): + bearer, the one verb that checks a run's token, by its hash and under the lock, for the gateway (`POST /cli`), the only verifier of a token; the `Bearer` it answers is nested, no name exported; card 221 (221-2): + SCHEMA_V23, the migration `schema.py` imports for runs.token_hash, the SHA-256 of the token a run is born with (the verbs and the views stay); card 227 (T7a-1): + SCHEMA_V22, the migration `schema.py` imports for sessions.hold_code, hold_why and hold_at, the last verdict of the gates over a message that waits, which Card reads (through SessionState and SessionView) to say why a card is queued; card 196 (T3): + HarnessView, harnesses: each harness a session may run on with the model it gets when none is named, which Agent reads to say what an agent's sessions run on (the instance's for Claude Code, none for Vibe: that default is never given to another CLI); card 199 (199-5): + SCHEMA_V21, the migration `schema.py` imports for runs.instructions, runs.resumed and instructions (the verbs and the views stay: InForceView is nested in Detail); + ServerSeen, SCHEMA_V20 and servers_seen: what the ended runs of a role said of each MCP server, kept at the end of each run in run_servers, which Agent reads to say the state of an agent's connectors (ADR 0098, card 185, T2); + McpServer: the local MCP server a Kit gives an agent, by name (ADR 0098, card 185), which Agent builds from the instance's mcp.toml and Claude's adapter writes in a config file; + runs_of: the runs of each root's whole tree in one read, which Card's board stats use instead of a `tree` per root, a read that took the ledger's lock thousands of times and read messages and labels it threw away (card 149); + SessionState and states: what works and what waits among many sessions, by id, in one read, which Agent's `reach` reads below a card instead of the full views of `find` (card 150, T2); + recast: every session of a role takes another, in its caller's transaction, which Agent uses to merge two agents (card 121); + SCHEMA_V19 and skill_calls: the skills the runs of all sessions or of a role called, each ended run's stream read once and kept in the table run_skills, which Agent reads for an agent's skill usage instead of reading every stream again (card 113); + SCHEMA_V18: sessions.harness and native, the harness a session runs on and the id it gave the session, which the Session tables keep (card 101, ADR 0090); + Kit, SCHEMA_V17: what a session is given to run on, in no harness's words, which Agent works out and hands to Start and LaunchTerms, and which each harness's adapter translates, so that Agent composes no command line any more (card 101, ADR 0090);; + SCHEMA_V16 and sent: the messages some sessions sent, each with the session it went to, which Card reads to show a card's contacts outside it (card 97); + check_files, with_files: the bounds and the wording of attached files, which Card applies to the files of a card's brief (card 94, ADR 0080); + SCHEMA_V15: the indexes of the live runs, a period's spend and a session's messages, which scanned tables that only grow; + SCHEMA_V14: runs.debussy, the Debussy that launched a run (card 77); + SCHEMA_V13: runs.expects and runs.missing, so a run fails for a tool its owner expected and Card says why (card 41)
    # + names, last_said, SessionView, Told, Attachment: what Board reads of Session, through Agent (ADR 0065, D5);
    # + Library, SkillUsage, skill_usage, SkillSource, LibrarySkill, SkillDetail, Installed: the libraries of skills an agent installs from,
    # their catalogue, and what it did with them, which the gateway answers (ADR 0066); + retire: the same down the line of an owner's
    # assignments and delegations (card 15); + free_conversation, is_conversation_of, pick_conversation (live_conversation: card 118, T1, no longer exported): how a thread is
    # found, which the bricks above share (card 34); + fiche: what the instance's steward is told about an agent (card 34)
    # ADR 0067: - functions (an agent has none); + declared (the agents a post may name) and kinds (the kind of post each holds, for [priority])
    # + DocumentList, DocumentRead: the documents an agent keeps, which the gateway answers (card 28, ADR 0068)
    # ADR 0076, H6: - is_conversation_of: a thread is found by what it was born with, not by its name
    # card 118, T2: - free_conversation, pick_conversation: Agent alone finds a conversation, the Instance Steward's included
    # ADR 0076 (card 58): + resolve: the agent a reference names (an id with a file, else the agent from that template, else the generic
    # one), which the bricks above ask for the agents they name by a word of a template, rather than each keeping its own reading of the files
    # ADR 0076 (card 58, PR 4b): + create, NewAgent, AgentCreated: an agent is born by its name and the system emits its id, as a board is
    # (`debussy agent create --name`; `pull` emits one too, through `templates`, which is no new name)
    # ADR 0076 (card 58, PR 6b): + agent_names: the name of each agent by id (its persona's, else its id), which Board and Card ask for to show
    # the agents of a post beside their ids; the file is read, and the CLI and the console read the name from the view
    # card 249 (T2): - rekey (Assignments, Templates): the one migration of ADR 0076 is removed; 95 -> 93 verbs
    # + SCHEMA_V10: assignments.read_only, the mark of a read-only birth kept so that each launch is worked out under it (card 42, ADR 0079)
    # card 87 (87b-1): + labels: what a person reads of the sessions of an owner (`<agent> · <what it holds> · <where>`), which Session serves for
    # every party it shows (`names`, `SessionView.label`) and Agent alone can compose, from what its assignments kept
    # ADR 0081 (card 94): + Rewording, Reworded (the request and the proposal of a draft reworded by an agent) and reword, reworded (the verbs
    # that ask it and read it): the surface's one door to an agent, over every field the Director writes in; the console and the gateway use both
    # + library_usage: the libraries with the adopted skills a session called, read from what Session keeps (card 113, ticket 3)
    # card 114 (ticket 1): + AgentRecruit: where a team lists an agent that holds no post there, which Board says and Agent folds into its places
    # card 117 (ticket 1): + archive: an assignment's sessions and its delegations' archived at rest, no run stopped (the end of a steward's rotation)
    # card 121 (ticket 2): + merge, AgentMerge: an agent merged into another, the Director's `agent merge` (its user comes with the CLI, ticket 5)
    # counted since the honest pins, a measurement corrected, not growth: + 66: the verbs of the services Assignments exposes as attributes (skills 21, personas 15, templates 14, avatars 7, documents 4) and of the values its verbs return (Reach 4, Reached 1); Assignments itself still has 48
    # card 235 (T2): + Answers, answers: what the instance has of the words a board asks, one rule for an agent, a skill and a face, which Board
    # translates instead of recomposing it; - resolve (the relay; no caller outside Agent); - Library.installable, Templates.adopted, words, resolve
    # (private: Board was their only caller). 72 -> 73 names, 114 -> 110 verbs
    # card 235 (T3): the usage guard reads `verbs`, and nine verbs of Library and Templates that no production code outside Agent uses are
    # private: - Library.install, installed, isolation, locked, needs, pin; Templates.issue, origins, refusal. 110 -> 101 verbs
    # card 235 (T3, after edit): Library.uninstall and Personas.cast, called by Assignments.edit alone, are private too (97 -> 95 verbs)
    # card 307 (T1): + connectors, connector, ConnectorCatalogue, ConnectorPage: the instance's connectors gathered by server, which the CLI's
    # `agent connectors` prints (the nested views stay inside). 71 -> 73 names, 94 -> 96 verbs
    # card 307 (T2): + StrictPlan, strict_plan: what the passage to strict does with a key naming some servers, drawn by the domain for the
    # CLI's refusal and the console's dialog (GET /agents/{id}/strict). 73 -> 74 names, 96 -> 97 verbs
    "agent": (
        66,
        55,
    ),  # card 586 (T1): + agent_personas: what a person reads of each of these agents by id (name, face, role, description, department), which Board's `recruits` asks instead of `agents()`, all the instance's agents and their assignments (54 -> 55 verbs); card 420 (T1): + TeamDocuments, team_documents: what the agents of an owner's team keep (the rule is Agent's: it knows the `owns`, the names and the chain of a session; the team comes by the port `members`, `debussy agent documents` without --name calls it) (65 -> 66 names, 53 -> 54 verbs); card 352 (T4): + server, the remote server `mcp.toml` defines under a name, which Account (above Agent) logs in to: build.py hands it to `account.wire` (52 -> 53 verbs); card 385 (review): + thread_of: the thread an assignment was born with, one read of the ledger, which `reworded` (read in a loop by the console) asks instead of `get`, a whole view (11 reads); card 385 (T8): - owned, library_usage (2 verbs): `owned` was `owned_by([owner])[owner]`, which its users now say; the usage of the libraries is the fonds' (`Upstream.skills.sources(used=True)`, the port `called` that `build.py` gives from Session's `skill_calls`); card 385 (T7): - relieve, delegate, converse, close (4 verbs); + Relief, Conversation (2 names): `tell` takes an AssignmentTell, a Delegation, a Relief or a Conversation, the one door to act on an agent, each keeping its refusals in its order (the table of `test_agent_tell_refusals`); `archive` takes the `outcome` of a close. `birth` stays a verb: a birth with no session makes no `Told`; card 385 (T6): - DocumentList, DocumentRead, documents (`.listing`, `.read`, `.write`), the `about` of converse: the documents an agent keeps moved to `debussy.documents`; + kept: what an agent keeps, the port the module asks; card 385 (T5): - Rewording, Reworded, reword, reworded: the reformulation of a draft is the instance's, Agent is its client (`tell`; `list` gains the filter `thread=`, a parameter, no verb); card 385 (T4): + FromTemplate, and `templates`, `template_diff`, `cited` (the templates stay in Agent, folded into `create`, which draws a template with `FromTemplate` and answers `apply=False` with `AgentCreated.preview`; the attribute `templates` is private); - pull and preview, the verbs of `templates`, no longer reached from outside: 66 -> 67 names, 66 -> 62 verbs; card 385 (T3): - Library, LibrarySkill, SkillDetail, SkillSource and the 13 verbs of the catalogue (sources, add, remove, update, catalogue, show, pull, upgrade, drop, own, unlock, write, edit), which `Upstream.skills` of the fonds now holds and the gateway and the CLI call there; the installing and the isolation stay, private (`installed.py`), the catalogue read through the port `holders` (ADR 0116); card 385 (T2): - Persona, PersonaView, NewPersona, Miscast, `Personas` and its 13 verbs (of, miscast, list, write, rename, drop, offered, pull, updates, upstream, replace, keep, stamp), + installs (the port the fonds asks: each agent that has a file, with the skills it installs): the personas and `cast.toml` are the fonds', `debussy.library` (ADR 0116, D2); Agent keeps the act of casting (`edit(persona=)`) and reaches the files by `Upstream.personas`; 91 -> 79 verbs, 74 -> 70 names; card 385 (T1): - Avatars, AvatarView, `assignments.avatars` and its 7 verbs (list, pull, updates, image, upstream, replace, keep): the avatars are the fonds', `debussy.library` (ADR 0116, D2); the pull, the faces and the attention reach them by `Upstream.avatars`; card 353 (T1b): + tuning, Tuned: the tuning a card of an agent would have (what is retained, where each value comes from, what is cleared and not held), which Card reads to refuse and to write what the harness does not hold, and the form shows; the harnesses it lists stay nested (TunedHarness); card 353 (T1a): + Tuning: what a card asks of the agent that takes it at its creation (harness, model, effort), which Card reads and Birth carries, laid over the agent where its assignment is born (ADR 0115); card 318 (T3b): - Migrated, - migrate (the former `[persona]` block is no longer read); the polled reads' climbs: + roots, whom each session works for in the end, a level of every climb per read, which Card asks to place the queue's jobs on their cards and a session at its home instead of climbing session by session through `get` (measured on an instance: two thirds of the Card pass and of the sidebar's counts); 300-4.1 (ADR 0106): + SCHEMA_V15, the migration `schema.py` imports for assignments.runner, the runner an agent is born at (the verbs stay: Birth carries the field); the polled reads' CPU: + naming, a scope in which the agents' files are `stat`ed once for a read that names agents many
    # times (Card's reading of every board, Board's listing, the instance's attention): without it, each name `stat`ed every file again;
    # the one write of an agent (`edit`, ADR 0105 D1): - set_title, set_instructions, cast, install_skills, their routes and `agent cast`, `agent skill add|remove` folded into AgentEdit, - Installed and AgentView (nested in AgentEdited); card 206 (T1): + known: whether the instance knows an agent (a file, or an assignment that plays it), which Card asks to check the origin `agent:<id>` of a request, as `learning_brief` judges it (ADR 0101); card 196 (T4): + AgentEdited: what the edit answers, the agent and the keys a switch of harness removed (the nested views AgentKey, AgentHarness and AgentUnheld stay inside); card 196 (T3): + AgentEdit, edit: the Director sets an agent's model and effort in its file (one key each, no version made), which the gateway's PATCH /agents/{id} answers and the page of the agent reads back in `AgentDetail.settings`; card 204 (C3): + install_skills: an install says which skills just installed cannot be called; card 193 (T1): + Instructions, instructions and set_instructions: the text of an agent's instructions with the fingerprint of its file, and the Director's write of that key alone, which the gateway answers (the console's tab, T2); card 194 (T1): + AgentDelegations, SCHEMA_V14 and delegations: an agent's delegations counted by partner, one read of the ledger, which the gateway's GET /agents/{id}/delegations answers, and the index assignments_role it reads by (the partner of a line is a nested view, DelegationPartner); card 185 (T3b): + connector_troubles, ConnectorTroubles, ConnectorTrouble and AgentLink: what is wrong with the connectors of every agent, which the instance's attention says in a line a kind of problem (the views are the attention's own fields, AgentLink names the agents they cite); card 185 (T2): + AgentConnectors, the state of an agent's MCP connectors that the CLI's `agent show` prints and `AgentDetail` carries (a view: its rule is model.connectors); card 168 (T3): - propose, - decide, - AgentProposal, + SCHEMA_V13: the hr path and its proposals go, `agent_proposals` is dropped; card 168 (T2): - learn, + learning_brief: the pin does not move (the request that opens a learning is Card's); card 167 (T4, ADR 0096): + Migrated, what `debussy instance personas migrate` says of each agent it moved to the distribution (a view: `Personas.migrate` is a verb of the attribute `personas`, not of Assignments); card 167 (T3, ADR 0096): + PersonaView, NewPersona (what the gateway answers and takes for /personas) and cast (the Director has a persona play an agent: PUT /agents/{id}/persona, `agent cast`); card 167 (T2, ADR 0096): + Miscast and miscast: what is wrong in the cast (an orphan line, an unknown word, a double, a file that does not read), which the instance's attention says;  # + AgentAssignments and agent_assignments: a page of an agent's assignments or delegations, newest first, which the gateway's route GET /agents/{id}/assignments and the CLI's `agent assignments` answer, so that the agent's page no longer carries every delegation it gave and received (card 152, F5); + session_ids: the ids of the sessions an owner reaches, as reach reads them and nothing of them, which Card's stats read before the runs of all of them instead of every session's state (card 150, T4); + Reach and reach: what works for an owner through its assignments and the delegations below, at any depth, in a constant number of reads, which Card reads for its board's column and its pass instead of `owned_by` level by level (card 150, T2); + SCHEMA_V12: assignments.outcome, the migration of the outcome of a conversation (card 125, ADR 0092); + close: a conversation closed by its outcome, done or dropped, which the gateway answers (card 125, ADR 0092); + AgentView, exported for the gateway's route PUT /agents/{id}/title, which answers it; + set_title: the Director writes an agent's persona title and description in its file, from its fiche (card 124, T3); + TemplateView: a template a source offers, listed for the page Library with `update`, its pill (card 102, T12; the gateway answers it, and a view is no verb); + AgentPreview: what the Director reads of a template of a library before it is pulled, the verb `templates.preview` answering it (card 102, T6; ADR 0088); + AvatarView: an avatar a library changed, which the instance's attention carries (card 102, T5); + Avatars: the avatars a library offers and the instance pulls, `Assignments.avatars` (card 102, T4; ADR 0088); its view stays inside; card 197: - compared, AgentComparisons, PostComparison, ComparedAgent, ComparedVersion, Tallied, PostHolder: a post has one agent; card 185 (T3b): + connector_troubles, ConnectorTroubles, ConnectorTrouble and AgentLink: what is wrong with the connectors of every agent, which the instance's attention says in a line a kind of problem (the views are the attention's own fields, AgentLink names the agents they cite); card 185 (T2): + AgentConnectors, the state of an agent's MCP connectors that the CLI's `agent show` prints and `AgentDetail` carries (a view: its rule is model.connectors); card 168 (T3): - propose, - decide, - AgentProposal, + SCHEMA_V13: the hr path and its proposals go, `agent_proposals` is dropped; card 168 (T2): - learn, + learning_brief: the pin does not move (the request that opens a learning is Card's); card 167 (T4, ADR 0096): + Migrated, what `debussy instance personas migrate` says of each agent it moved to the distribution (a view: `Personas.migrate` is a verb of the attribute `personas`, not of Assignments); card 167 (T3, ADR 0096): + PersonaView, NewPersona (what the gateway answers and takes for /personas) and cast (the Director has a persona play an agent: PUT /agents/{id}/persona, `agent cast`); card 167 (T2, ADR 0096): + Miscast and miscast: what is wrong in the cast (an orphan line, an unknown word, a double, a file that does not read), which the instance's attention says;  # + AgentAssignments and agent_assignments: a page of an agent's assignments or delegations, newest first, which the gateway's route GET /agents/{id}/assignments and the CLI's `agent assignments` answer, so that the agent's page no longer carries every delegation it gave and received (card 152, F5); + session_ids: the ids of the sessions an owner reaches, as reach reads them and nothing of them, which Card's stats read before the runs of all of them instead of every session's state (card 150, T4); + Reach and reach: what works for an owner through its assignments and the delegations below, at any depth, in a constant number of reads, which Card reads for its board's column and its pass instead of `owned_by` level by level (card 150, T2); + SCHEMA_V12: assignments.outcome, the migration of the outcome of a conversation (card 125, ADR 0092); + close: a conversation closed by its outcome, done or dropped, which the gateway answers (card 125, ADR 0092); + AgentView, exported for the gateway's route PUT /agents/{id}/title, which answers it; + set_title: the Director writes an agent's persona title and description in its file, from its fiche (card 124, T3); + TemplateView: a template a source offers, listed for the page Library with `update`, its pill (card 102, T12; the gateway answers it, and a view is no verb); + AgentPreview: what the Director reads of a template of a library before it is pulled, the verb `templates.preview` answering it (card 102, T6; ADR 0088); + AvatarView: an avatar a library changed, which the instance's attention carries (card 102, T5); + Avatars: the avatars a library offers and the instance pulls, `Assignments.avatars` (card 102, T4; ADR 0088); its view stays inside
    # ADR 0065: + cycles (D10); - DIRECTOR_ONLY (D6); - AUTHOR_ROLE (D9); - Issue, IssueGroup, Pull, IssueView, pull, is_pull, issues;
    # + IssueSource, issue_group (D8); and the words of its cycles moved to the module Cycle (D10)
    # card 117 (ticket 2): + end_rotation: a task steward's rotation ended, its assignment archived and a line `rotation` in the board's journal, which Card's pass asks of Board, the owner of the stewards' assignments
    # counted since the honest pins, a measurement corrected, not growth: + 5: `Rules.of`, and the 4 verbs of Posts, which the exported Rules holds as `cards` and Card calls
    "board": (
        81,
        76,
    ),  # card 586 (T2): + steward_conversations, the steward's conversations the board's detail no longer carries (75 -> 76 verbs); card 568 (T2): + lots, the verb of the port Card asks for a card's lot (the open lots of its board, no count; ADR 0123 D5, against the slope of ADR 65); card 568 (T1): + lot, unlot: a board declares its lots, kept by the ledger as its issue groups are (ADR 0123); + SetLot, Lots, LotView, the words of those verbs; + SCHEMA_V22, the migration `schema.py` imports for board_lots; card 577 (T1.1): + surveying: one read of every board asks each of a board's small tables once for all of them, which Card opens around its reads of every board, so that counts, awaiting and lines send no statement a board; card 556 (R2): + artifacts_seen: artifacts_first with the instance's list as last read, no file touched, which Card's page (polled) asks; card 556 (T1): + artifacts_first: the artifact types a board's cards read first in each step (`[artifacts] first`), which Card reads through its port to give a card's page its reading order, a verb of the ledger alone as `rules` and `cycles` are, no gate reads it; card 467 (T1.1): + guidance: the guide of a board then the instructions of one member of its team (ADR 0121), which T1.2 hands to Agent as a port; card 442 (T4): + SCHEMA_V21, the migration `schema.py` imports for the kind and labels of a group (a pull request group; the verbs stay: `group` and `issue_group` take them); card 410 (T4): + Stewards, post_of, stewards, relieve_steward: what watches a board and the Director's relief of a steward are Board's now, with the view and the naming rule of a post (ADR 0065 amended); Card receives `post_of` from build.py; - relieve, public no more (only relieve_steward reached it, from Card; the 67 -> 68 verbs are stewards and relieve_steward less relieve); card 410 (T3): + SCHEMA_V20 (board_watch, a migration has to be exported); - end_rotation: the task pass of Board ends a rotation itself, Card no longer asks it (the port loses it and `tell`); card 410 (T2): + SCHEMA_V19 (board_told, a migration has to be exported), + entered_state, tell_post: the stage stewards are told by Board (ADR 0065 amended; the port gains them, with `holding`, as Card cannot name Board): entered_state is what Card asks when a card moves, so that its stage steward is told at once as before, tell_post what an answer to a question it asked is told by; the port's balance is said in the ADR, T4 brings it back to its lowest; card 410 (T1): + SCHEMA_V18 (board_post_off, a migration has to be exported), + switch_steward, holding: the stewards' switches are Board's, as the routines' are (ADR 0065 amended): Board writes them and says them to Card by `holding`, a read of the ledger alone; card 322 (T3): + Orphan, orphans: the references of the boards' files and of [[groups]] that lead nowhere, which the instance's `orphans` and `debussy instance orphans` say (it says, corrects nothing); card 287 (T1): + SCHEMA_V17, the migration `schema.py` imports for board_hidden (the boards a Director hid from their own sidebar), and the verb hide, which the gateway's PUT and DELETE /boards/{id}/hidden call, one verb with a flag as `switch_routine` has its `on` (ListedBoard, a board of the list with its `hidden`, stays nested in BoardListing); ADR 0065, D5 (the routines are Board's to run): + Routines, RoutineState, Opened, SCHEMA_V16 and the verbs routines, switch_routine and sweep, its pass over its routines, which leave Card (- 2 verbs there); - routined, which only Card's pass asked; ADR 0065, D1 (Board above Card, which names it no more): - 8 names. Card reads its board through a port of its own, by fields (`card.board`), so Rules, Posting and IssueSource are exported to no one; RoutineView is Card's now, and checked_id, checked_state, post_of and steward_name, the words of a board a card keeps, are Card's, read from there; card 205 (T4a): + BoardConversation, conversations: the conversations with the steward and the recruits of every working board, each with its board, from the ledger alone, which the Instance's `conversations` composes with the Director's and the Instance Steward's for the Home's one read (no relief of a stage or a task steward, none for a post's board); card 205 (T2): + working: the boards that do work (no post's board, not the instance's own) with their pause and problem, from the ledger alone, which Card's `lines` reads for the Home's one call (`list` reads files and agents, so it cannot be polled); card 168 (T1): + own: the id of the instance's own board, the one whose file says self, which Upkeep names in a discussion and Card asks to find where a learning is born;  # card 127 (ticket 8): + BoardOffer, BoardPreview, offered, preview, pull: Board declares the kind `board` of the library (ADR 0093, D5): what a source offers, the screen of trust and the pull, which the gateway serves and the console (ticket 9) draws; card 116 (ticket 1): + NewIncident, incident: a session writes a snag of the frame in a board's journal (ADR 0065, D7); card 114 (ticket 1): + recruited: where each team lists an agent that holds no post there, from the ledger alone (Agent reads it, so it never asks Agent for its agents); card 87 (87b-1): + THREADS: what a thread a board gives its agents says, read by Agent for a session's label, which no brick above Agent may compose; + named: the names of the boards among the owners of assignments, read from the ledger alone, which Agent's port `places` asks and the console polls through `/assignments` (card 89); + team: the agents a delegation born under a board is bounded to, for Agent's port (card 42, ADR 0079); + Talks, talk, talks: the Director talks to a recruit of a board, read-only (card 42, ADR 0079); - POSTE_INSTANCE: the transition of the posts' composed ids is over (card 58, PR 5c); + rekey (ADR 0076, card 58, PR 5b): the boards' files under the ids the ledger's migration drew, a verb of that one migration, to remove once every instance has passed it; + SCHEMA_V15: the migration that gives the stewards' roles and composed names their new word, steward (ADR 0074), a migration having to be exported; + BoardCreated: the answer to a board asked for carries the id the system emitted (card 58, ADR 0076); + reader: what the module Journal reads its lines with (ADR 0070); + Recruitable, NewRecruit, recruitable, recruit: a board recruits from the console and the CLI (card 3); + removal, delete, and the view Removal: a board deleted with its cards (card 15); + dismiss: a recruit leaves the team (card 42, ADR 0079); + steward_name, post_of: the names of a steward's assignments, composed and cut by Board alone, so that its pass relieves a task steward as it does a stage steward, Card reading them from Board (card 80, T1); + relieve: a steward relieved now by the Director, whatever its threshold, which Card's relieve_steward asks of Board, the owner of the stewards' assignments (card 80, T4)
    # counted since the honest pins, a measurement corrected, not growth: + 11 on the 54 of Cards: `running` and `since`, the properties of the
    # exported Job; the 4 verbs of Servers, which Cards holds as `servers` (read, switch, live, halt); the 5 constructors of the exported Change
    # (to_state, to_type, titled, archived, aside), which a caller of `set` has to know
    # card 469 (T2b, T3): `on_board` and the eleven other reads of a board pass to `cards.reads`, counted as `servers`, the total does not move
    "card": (
        121,
        75,
    ),  # card 568 (T2, review): + checked_lot, a lot's name as Card writes it, which Board reads (a rule written once, 120 -> 121 names); card 568 (T2): + SCHEMA_V32, the migration `schema.py` imports for cards.lot (a migration has to be exported); + `Change.lotted` and `reads.lotted`, the two verbs a lot adds: the one constructor the CLI's `card lot` and the gateway's POST /cards/{id}/lot build (it passes through `Cards.set`, as the theme does), and the count of the cards each lot carries, which Board asks to count them and to refuse removing a lot that carries one (ADR 0123 D1, D5); card 568 (T1): + fold, the word of a theme as a comparison reads it, which Board reads for the uniqueness of a lot's name (a rule written once, ADR 0123); card 554 (T2): + CloneTidied, tidy: the worktrees of the spent branches a confirmation showed, removed one by one (`Cards.tidy`), which the gateway's POST /cards/board/{board}/clone/tidy calls, CloneTidied being what it answers (one verb, one view; its line view, CloneKept, stays nested); card 545 (T2): + PublishRun, merges.publish: the Director's review published on a pull request (`Cards.merges.publish`), which the CLI's `card publish` and the gateway's POST /cards/{id}/pulls/{artifact}/publish call, PublishRun being what it answers (one verb, one view); card 527 (T0): + Walk, the line the Director validates a walkthrough's step with (`Cards.write`, ADR 0120 D7), no verb; card 531 (T1): + SCHEMA_V31, the migration `schema.py` imports for card_follow (115 names), and `Change.following`, the one verb a subscription adds (71 verbs: it counts as `Change`'s constructors do); card 471 (T2): + MergeRun, merges: the merge of a card's pull request by the Director (`Cards.merges.merge`, merges.py), which the CLI's `card merge` and the gateway's POST /cards/{id}/pulls/{artifact}/merge call, MergeRun being what it answers (one verb, one view; the state of the merge rides on the diff's views, in T3); card 453 (T1): + CardDelegations, delegations: the delegations of a card that work or gave back and wait to be read, the ledger alone, which the gateway's GET /cards/{id}/delegations answers for the block at the end of the card's conversation (its line view, CardDelegation, stays nested); card 442 (T4): + ArmablePull, ArmablePulls, pullable, pullables: the open pull requests of a board's pull group, and one by its address, each with the card that arms or holds it or its refusal (the twins of ArmableIssues and armable); card 442 (T1): + Pulled, SCHEMA_V30: a card armed from a pull request is a birth `create` takes, as `Arm` is (the CLI's `card arm --pull` and the gateway's POST /cards/arm build it), and cards.pull a migration that has to be exported; no verb; card 424 (T4): + handoffs, the number of the last version a green decision closed on each card's handoff, which Plan cites in a brief (T5): the verb grows, no name (the view it returns is not exported); card 424 (T1): NewCard.director and Arm.director, the login a card is born in the name of (a session may not fix it): fields of two exported births, no verb and no name; card 410 (T4): - Stewards, post_of, relief_rank, steward_name (4 names), - stewards, relieve_steward (2 verbs): the view, the relief and the naming rule of the stewards are Board's, the port loses relieve and holding loses off (`handed` says what a card's activity reads); card 410 (T3): + SCHEMA_V29 (the drop of the task stewards' proofs and of card_watch, a migration has to be exported); + stop_told, target_key, TARGET_PROOF: the pure rules of a stop's and of a figure's proof that Card's activity and view still read and that Board's task pass keys its proofs by, shared until T4 moves the view up (R7); signals grows by fields (stops, gaps), no verb; card 410 (T2): + signals, BoardSignals: the one read Board makes of a board's cards to run its stewards, by field not by verb (ADR 0065, D2; its views stay nested); + SCHEMA_V28 (the drop of the stage proofs, a migration has to be exported); + relief_rank, steward_name, the pure rules of a steward's rank and name that Board's pass reads from Card until T4 moves them up (R7); card 410 (T1): - switch_steward, which Board's verb of that name replaced, the switches being Board's; + SCHEMA_V27, the drop of card_off (a migration has to be exported); card 353 (T1b): + tuning: the tuning a new card of a type is offered (ADR 0115), which the gateway's GET /cards/tuning answers when the form opens; card 353 (T1): + SCHEMA_V26, cards.tuning (a migration has to be exported); the tuning rides on NewCard and CardView, no verb (ADR 0115); card 280 (T4): + BoardReleases, releases: the release of each delivered card (the first tag of the board's repository that holds its pull request's merge commit), read outside the ledger and on demand, which the gateway's GET /cards/board/{board}/releases answers (a verb apart from `delivered`, which stays a ledger read); card 280 (T2a): + BoardDelivered, delivered: what a board delivered, in clusters by theme, the ledger alone, which the gateway's GET /cards/board/{board}/delivered answers (its nested views stay inside, ADR 0111); card 280 (T1): + SCHEMA_V25, cards.theme (a migration has to be exported), and + themed, the one constructor `Change` gains, which the CLI's `card theme` and the gateway's POST /cards/{id}/theme build; the theme passes through `Cards.set` (ADR 0111), so no verb; card 260 (T1): + TRACKABLE, the closed vocabulary of the figures a board may track (`[targets.usual]`, ADR 0078 amended), which Board's grammar validates; card 254 (T1b): + CloneWorktree: what is read of a worktree of the clone (its state), which the CLI draws as a glyph, never a verb; card 254 (T1a): + CloneBranch, CloneTree, clone: the tree of a board's clone, read from its refs by the Chantier, which the CLI prints and the gateway will answer; ADR 0065, D5 (the routines are Board's to run): - Routines, RoutineState, RoutineView and the verbs routines and switch; + routined, the one read Board asks of a board's cards for them (the places taken, each routine's newest card); ADR 0065, D1 (Board above Card): + 7 names, what Board, now above, reads of Card instead of Card of Board: BOARD_ID, BOARD_ID_MAX and WORD (the form of a board's id and of a card's word), checked_state, post_of, and the two views a card's own views carry of its board, RoutineView and IssueGroupView; they go back up with the pass (D5); a measure is a line of the journal like any other (65 -> 62 verbs, 91 -> 92 names): - measure; + Measure, a kind `write` takes (`lines.py`: the one line that is no route's body, it carries a tree of the module Git), which `debussy test` builds, so it is exported. It was the write pipeline a ninth time (the caller's own card, a card not archived, one transaction, one line, told to no one); - Job.running, Job.since: a job handed by `build.py` carries data alone, whether it runs and since when being the brick's to say (`model.running`, `model.job_since`), which nothing outside read; the births of a card become one verb (58 -> 54 verbs, 88 -> 90 names): - arm, learn, request, run_routine; `create` now takes a birth of any kind, a type per way of being born (`NewCard`, `Arm`, `NewRequest`, exported already, and + Learn, + RoutineRun: the two births that were said with bare arguments, an agent's id beside Agent's `Learning`, a board's id and a routine's; the CLI's `learning` and `board routine run` and the gateway's two routes build them, so they are exported). They were one tail five times (the card written in one transaction, its files kept, its journal opened, its handler started) behind five heads: `Cards.create(birth, caller)` does the tail once, each birth keeping its own rule, and `births.py` (pure) says who may ask one and the entry each makes of what was read first. `split` stays a verb: it acts on a card that exists, under the ownership rule, and writes on the parent card and each sub-card in one transaction. Counted with `cards.servers` (4 verbs), the brick's verbs are 58, from 62; comments, reviews and answers join the one verb of a card's lines (61 -> 58 verbs, 86 -> 88 names): - comment, review, answer; + Comments, + Review: a send of several comments, a review of several lines of the diff, each a type as `Answers` already is, because a send is what is all or none, what its kind bounds (COMMENT_MAX, REVIEW_MAX) and what an empty one is refused as, in its kind's own words: a bare list could not say its kind. The CLI's --batch and the gateway's list bodies build them. Counted with `cards.servers` (4 verbs), the brick's verbs are 62, from 65; the lines written to a card's journal go through one verb (65 -> 61 verbs, 85 -> 86 names): - decide, demand, progress, branch; `write` now takes a line of any kind, a type per kind (`Write`, `Decide`, `Ask`, `Branch`, exported already, and + Progress, the one kind that had no request model: the CLI's `card progress` builds it). They were one act five times (the caller's own card, one transaction, the files kept, the journal's line, one message to the handler or to whom asked, an answer with what the telling came to): `Cards.write(key, lines, caller)` does it once, each kind keeping its own rule, and `lines.py` (pure) says who may write a kind and the words it is written and told in. Counted with the class a public attribute holds (`cards.servers`, 4 verbs), the brick's verbs are 65, from 69; the changes of a card's record become one verb (71 -> 65 verbs, 84 -> 85 names): - set_state, set_type, rename, archive, unarchive, pause, resume; + set, + Change. They were one act seven times (the caller's own card, one transaction, the change's own rule, one line of the journal, what follows with the lock released): `Cards.set(key, change, caller)` does it once, and `Change` (change.py, pure; five constructors: to_state, to_type, titled, archived, aside) says which field and its value, which the CLI's seven commands and the gateway's six routes each build: the one way to say a change, so it is exported. Counted with the class a public attribute holds (`cards.servers`, 4 verbs), the brick's verbs are 69, from 75; the servers of a card leave `Cards` (76 -> 71 verbs): - serve, server, stop_server, servers, halt. They are Card's rules (a type's declaration, the last deposit, the worktree's folder and its drift, the Director's right, the card a server serves) over the Chantier's process, so they stay in the brick, behind `Cards.servers` (servers.py, `Servers`: read, switch, live, halt), which the gateway alone calls: 4 verbs for 5, launching and stopping being one act. Counted with the class a public attribute holds, the brick's verbs are 75; the duplicates go (78 -> 76 verbs, no new concept): - deposit_set: `deposit` takes the files of one version (a link, a server: none) and answers its artifacts, the one verb of the CLI and the tests; - named, aside, + known: the one light read of the cards among some owners (title, board, state, aside), which `build.py` hands Agent, Session's rank and a delegation's bound instead of two reads and the page (`get`) or the list; its tuple (`model.Known`) is not exported, nobody names it; card 222 (b): + SCHEMA_V24, cards.director: a card's Director, fixed at birth (ADR 0102), a migration having to be exported; card 205 (T2): + BoardLines, lines (its line view, BoardLine, stays nested): every working board on one line (awaiting, running, queued, failed, delivered over 7 days), which the gateway's GET /cards/stats answers in one call for the Home, instead of a read per board; card 206 (T1): + request, NewRequest, Requested, SCHEMA_V23: a request for an evolution, a card of the instance's own board asked from a place that `cards.asked_from` keeps (ADR 0101); card 189 (T2): + Branch, branch: la tête et la base que la carte déclare par dépôt, une ligne `branch` de son journal (ADR 0102); card 182 (T3): + ServersView, servers, halt: the servers that live in the instance, each with its card (what the ceiling counts and the console lists when a launch is refused), and every server stopped when the gateway goes down (ADR 0097); card 182 (T1): + ServerView, serve, server, stop_server: the server of a card (ADR 0097): the Director launches, reads and stops a dev server on the card's worktree, for an artifact of the form `server`; the three verbs are the gateway's and the view is what it answers, the process being the Chantier's; card 168 (T2): + SCHEMA_V22, learn: an agent made to learn is a card of the instance's own board, born by Card (which names Agent's `learning_brief` and Board's `own`) and kept by `cards.learns` (ADR 0042, D8); card 171 (T2): + AgentWork, agent_work: what an agent does on a board (its cards, its sessions, those elsewhere), which the gateway serves on GET /boards/{id}/recruits/{agent}/work and the board's header reads (Board names no Card, so not Board's `served`); card 145: + entered: how many cards entered a state since an instant, which build.py hands to Board so that its pass relieves a stage steward after N cards (steward_relieve_after, ADR 0042 D5 amended); card 129, T3 (ADR 0094, D6): + quota_queued: how many cards wait in line for the closed quota, which build.py hands to the instance's attention; card 129, T2 (ADR 0094, D5): + aside: whether an owner is a card the Director put aside, which build.py hands to Agent so that Session does not re-arm a session of a card put aside after a quota cut; + stays, BoardStays: a board's stays state by state over 30 days, net and raw, read from its journals alone and on demand, which `stats` could not carry (it is polled) and no existing verb said (card 111, ADR 0078 D11); + search, FoundCards: the cards of every board by number, title or brief, one query of the ledger and no activity, for the console's mentions `#` and its palette, which `GET /cards?q=` could not serve at each keystroke (it reads each board's journal) (card 99); + SCHEMA_V21, attachment: the files a card is created with, kept in its media and served by name (card 94, ADR 0080); + named: the title of each card among the owners it is asked, for Agent's port `places`, which build.py hands (card 89); - BoardWatch, watch: absorbed by stewards, which carries each steward and its keepers (card 80, T2); + served: what each agent serves on a board, which build.py hands to Board (card 42); + instruments, CardInstruments: the tools, skills and connectors a party used, read from its sessions' traces, so a read of its own beside `relations`, which the console polls and which reads none (card 53); + relations, CardRelations: who worked on a card and what they said, one read of the registry for the console's new view and the Tree (card 53); + SCHEMA_V20: the migration that gives the card's role `card-orchestrator` its new word, `card-handler` (ADR 0073); + BoardWatch, watch: a board's task masters and the cards each keeps, the try n of N and since when (card 46, T4a; decision Q1: « visualiser les watchers et leurs rondes »); + Job: a live job of the queue, handed by build.py, attached by Card to its card (card 50); + Deposited, deposited: what a card's deposit holds, read back as it was deposited (card 55); + relieve: the Director's one lever to have a card at work adopt a new version of its orchestrator's agent (card 41, Q1 and Q3); + SCHEMA_V18, SCHEMA_V19, switch_master: a master's post switched off on this machine, in the table card_off that took card_routine_off's place (card 56); - JournalPage, journal for reader: the module Journal reads its lines at any scope (ADR 0070); + Masters, masters: the board's masters, read in one view (card 56); + SCHEMA_V15, SCHEMA_V16: the table card_told and the drop of the three it replaces, which a migration has to export (card 4, tranches 3 and 4); + DENIED: the verb no agent runs, a decision being the Director's; + held, purge: a board deleted (card 15); + SCHEMA_V17, Split, SubCard, split: the card cut into 2 to 5 sub-cards, `parent` fixed at birth (card 37, ADR 0069); + CardSplit: the split read from the parent card or from a sub-card (`CardDetail.split`), which `card show` prints; its sub-card view stays inside it; + measure: the card's tree measured, a line `measured` of its journal that a session writes for its own card alone (card 69, ADR 0070); + trend, QualityTrend: the repository's figures over a board's cards, read from the ledger alone (card 69, ADR 0070); + tree: the card's tree, its delegations' sessions grafted under their owner's current session (card 75)  # card 187 (T3): + recipe, produce: a recipe is submitted by the CLI, which alone talks to the queue, then deposited by Card, which alone checks (its job, its tree, its commit); card 265 (ticket 02): + progress, how far many cards have come, read at once by their number or their issue (state, column, activity word, outcome, archived, sub-cards counted), for the Plan brick above Card, which follows its entries with it; its view, CardProgress, is nested and exported by no one
    "host": (
        9,
        3,
    ),  # - PERIODS: the periods of a history are the kernel's (`kernel.period`), written once for Host and Account; + Sensor: a temperature a Reading carries, which a test builds for the thermal family (card 107, T1); + SCHEMA_V2 (T5)
    # card 265 (ticket 03, ADR 0110): the Plan brick born (+ intake_key, how an intake is addressed), three of its seven verbs (`read`, `create`, `set`); `issues`, `arm`, `arming` and `sync`
    # come with the slices that need them, each raising this pin by decision; ticket 04 (PR E): + PlanIssues, TakeIssue and `issues`, `take`, `sync`, the three verbs the issues of the
    # boards' groups and the plan's file need (the console's triage reads them, the engine's pass syncs the file)
    # ticket 05 (PR F): + PlanArming and the verbs `arm` and `arming`: a ready intake is armed as a card through Card's creation, and the load of its board is asked when the Director opens the arming
    # ticket 06 (PR G): + NewFeature, FeatureView and SCHEMA_V2: a feature gathers intakes under a destination (`create` takes a `NewFeature`, `set` a `feature:N` key and `PlanChange.attached`); no verb
    # ticket 08 (PR I): + NewRelease, ReleaseView and SCHEMA_V3: a release gathers features for a delivery, made by `create`, filed and delivered by `set` (`PlanChange.filed`, `delivered`); no verb
    # card 346 (T1a): + talk, talks, named (a conversation with a recruit, held by `plan:plan`; named is handed to Agent's `places` by build.py), + PlanRecruit and recruits, the plan's team (`recruits = [...]` of `plans/plan.toml`), read for the console's team region and the CLI
    # card 424 (T2): + SCHEMA_V4 (plan_intakes.addressee, a migration has to be exported), + PlanAddressee and `addressees`: the active logins an intake may be addressed to, a file outside the ledger that the gateway's GET /plan/addressees and the CLI read when the triage opens (`PlanChange.addressed` is a constructor of the exported PlanChange, no name)
    "plan": (
        22,
        13,
    ),
    "queue": (
        26,
        14,
    ),  # + SCHEMA_V12, of: the jobs of a card's sessions, live or ended, read by an owner index for its timeline (card 108, T3a); + SCHEMA_V11, Named: who a job is for (its name, its agent, card and board), read once at the deposit through a callback of build.py and kept on the job (card 88, T5); + SCHEMA_V10, pause, resume: the Director holds the line, kept in the ledger, what is asked waits with its reason (card 88, T1); + SCHEMA_V9: the jobs by state, so that the line is read without every job that ever ran ; + SCHEMA_V5 : la limite, le pic et la cause d'un job (carte 54) ; + size : `run ceilings --mem 8G` ; + SCHEMA_V6 : le plafond mémoire au grand livre (carte 54) ; + SCHEMA_V7, report: the end of a detached job is told to its owner, once (card 46, T1); + SCHEMA_V8: jobs.label, a nullable column (card 2)
    "account": (
        19,
        21,
    ),  # card 463 (T4): + found, adopt: what this machine already has (Claude Code logged in, a Mistral key by its hint) and the act that uses it (the gateway's /account/found and /account/adopt, the console's « Utiliser cette connexion »); card 463 (T3a): + AccountProvider, providers, add, remove: the harnesses an instance has added (the gateway's /account/providers, the console's header card and Accounts page) and + SCHEMA_V6, the migration `schema.py` imports for account_providers; card 352 (T4): + cancel, the Director stops the login of an MCP server he left (the gateway's DELETE /account/mcp/{name}/login: « Annuler » must not leave `claude mcp login` alive); + connect, the login of an MCP server (`debussy account login --mcp`, the gateway's /account/mcp/{name}/login): Claude Code's `mcp add` then `mcp login`, whose redirect URL `code(…, mcp=)` hands back; card 286 (T2): + SCHEMA_V5, the migration `schema.py` imports for quota_probe and quota_samples per harness (the verbs stay: `quota` and `probe` take a harness); - PERIODS: the periods of a history are the kernel's (`kernel.period`), written once for Host and Account; + Closed: the quota closed by a refused window (`Quota.closed`), which the instance's attention names as the type of its `closed` callback (card 129, T1, ADR 0094); + setup: `debussy account login --harness vibe` hands the terminal to Vibe's own `vibe --setup`, which only the CLI can do (the gateway has no terminal), so it is a verb of its own and the port Provider does not carry it (card 122, T1); + holds: what the quota's pace holds back, the ledger alone, which build.py hands Session as its `pace` callback (card 109, T2); + AccountCheck, check: a harness's account tried by the smallest run of its CLI, kept nowhere; + KeyAccount: the account of a harness whose login is a key (Mistral Vibe's), a subclass so that Claude Code's account keeps its shape; the CLI, the gateway and the console's account page ask for them, the second port of the account (ADR 0020 D12, card 101, T4)
    "instance": (
        26,
        40,
    ),  # card 556 (T2): + Keeper.artifacts_first: the instance's `[artifacts] first` as its file says it now, or why it does not read, which the gateway serves on GET /instance/artifacts for the page Instance; card 421 (T4): + Keeper.start_setup: the steward's proposal, a subject on the thread `setup` told data and the skill's name, which the gateway serves on POST /instance/setup/sessions for the console's region (ADR 0117 D3, D5); card 421 (T2): + DEFAULT_LIBRARY, the library `init` plugs, named by the CLI's confirmation (« Plug jcbianic/debussy-templates… »); + Equipped, Keeper.equip: what the default library gives a new instance (its copy, the steward's agent, its persona, the cast's line), idempotent and never raising when the source does not answer, which `debussy instance init` and `debussy instance setup --equip` ask (ADR 0117 D2); card 421 (T3): + Setup, Keeper.setup: where the instance stands in its setup, seven steps worked out from what exists and stored nowhere, which the CLI (`debussy instance setup`), the gateway (GET /instance/setup) and the console read the same (ADR 0117 D1); card 385 (T5): + Rewording, Reworded, reword, reworded, sweep: the reformulation of a draft moved from Agent (ADR 0081), `sweep` archives the sessions whose run ended, the engine's step `rewordings`; card 343 (T2): + InstanceRepository, Keeper.repository: where the instance's folder stands against its followed branch, which the gateway serves on GET /instance/repository for the console's pill and rail, and the attention reads from memory (21 names, 33 verbs); card 322 (T3): + Keeper.orphans: the references that lead nowhere (the boards', debussy.toml's, the cast's), read from Board and Agent; card 331 (T5): + Waiting, Keeper.publish_asked, Keeper.ask_publication: the Director's gesture asks a publication that the loop of `debussy start` does (the one publisher), and the gateway serves the draft and the Director's ask (19 -> 20 names, 29 -> 31 verbs). card 331 (T4): - Keeper.commit: the Instance Steward is no longer asked to commit, the draft records each gesture (30 -> 29 verbs). card 331 (T3): + drafting, Keeper.draft, Keeper.publish: the draft where the definition's writes wait (a worktree of the instance's repository) and its publication, a pull request merged then `align`, which build.py hands to Board and to the instance (ADR 0063 D3, amended). card 331 (T2): + Aligned, Keeper.align: the root brought up to its remote then the definition taken up (ADR 0064 D5, amended), + Keeper.ensure_aligned: the refusal ROOT_BEHIND that `update` asks first and the CLI's `update apply` asks where nothing runs. card 317 (T2): + CurtainView, curtain: the instance's scene, read at each ask, checked and rewritten (ADR 0114). card 249 (T2): - Keeper.rekey, the one migration of ADR 0076 removed: 26 -> 25 verbs. card 205 (T4a): + Conversations, conversations: the conversations the Director may take up in one read, theirs with any agent, the working boards' and the Instance Steward's subjects and discussions (its commits left out), open or closed for under 7 days, which the gateway serves on GET /instance/conversations for the Home; carte 193 (T3): + commit: the Instance Steward asked to commit a file the Director wrote, which build.py hands to Agent as a port; + styles, preview_style, pull_style, StyleView: the kind `style` of the library, data only, on the mechanism the palettes share (ADR 0093, D12, card 166, T7a); + palettes, preview_palette, pull_palette, PaletteView: the kind `palette` of the library, data only, the Director's pull (ADR 0093, D3, card 127, T4a); + rekey: the step past the ledger of the one migration that emits the ids (ADR 0076, card 58, PR 5b): files, sessions, runtime folders, rekey.md; to remove once every instance has passed it; + discuss: the Director's thread with the instance's steward about an agent (card 34); + start_extensions: a session of the instance on the extensions, which edits debussy.toml (card 20); + set_name: `debussy instance rename`, the name written in debussy.toml (card 11); + Reloaded, reload: `debussy instance reload` (card 16)
    # counted since the honest pins, a measurement corrected, not growth: + 7: the exported Cycle, the half `debussy start` runs (ask, take, advance, pin_failed, fail, settle, phase), a second class the count did not see
    # card 235 (T3): - Cycle.ask: private, the runtime alone asks (restart, update). 16 -> 15 verbs
    "runtime": (
        13,
        17,
    ),  # card 567 (T2): + Runtime.taker: whether the `debussy start` that launched the gateway lives, which the instance asks before it writes an update, a restart or a publication request (NO_TAKER); card 455 (T1): + UpdateNotes and Runtime.notes: what the versions between two ask of the instance, from the package's notes.toml; card 331 (T7): - publish, - Cycle.pin_failed, + locked: the pin is no longer committed or pushed by the runtime, the draft carries it (`repin` writes it there, `locked` makes its lock). card 331 (T2): + pin, follow: the pin read now (`about().pinned` is read once), and an update to the pin a merge moved (the ledger kept, `sync` run, nothing written). - set_dev, runs_from, + SCHEMA_V3: the dev mode is gone (card 190); + repin, publish: an installed Debussy moves its pin (ADR 0064 D4) and publishes it (card 12); + SCHEMA_V2, own, serve: the engine inscribed in the ledger, and a session's CLI refused when it is not that one (card 77); - own: that refusal is gone, a run's Debussy no more finds the instance by its folder (IN_THE_WORK, ADR 0075, card 221, T3)
    # counted since the honest pins, a measurement corrected, not growth: + 4: ArtifactType's `answered` and `reference`, `Deposit.every_question`, `Question.option`
    "artifact": (
        38,
        14,
    ),  # card 546 (T1): + answers_kept, the one rule of an answer that stands on a later version, the dag's and the questionnaire's; card 527 (T0): + Step.print, one more verb: what identifies a walkthrough's step from a deposit to the next, which Card reads to key the Director's validation; + STEPS_MAX, WALKTHROUGH_MAX: the bounds the walkthrough's paragraph in Board cites, so the rule stays written once (cards 55 and 61 before, card 525, T2); + undeclared: the form of a type no declarant gives, which Card's journal asks for a free deposit and a type removed, the one rule behind the table `FORMS` that Card, Board and the gateway ask what a form allows instead of its name (card 518, T1); + video_named: whether the console plays a file of this name as a video, the one list `video` bounds and Card's journal reads to tell a clip from an image (card 507, T1); + version_of: the rank of the version an artifact stands in, the one rule `proposals.earlier` and `proposals.previous` wrote twice and a zone on a prototype says (card 460, T1); + Step: a step of a walkthrough, which Card verifies and marks outdated (an anchor read against the diff) (card 457, T2); + linked: the owners that deposited a link of a type at an address, which Card asks to refuse a pull request an open card holds by its `pr` artifact (card 442, T3); + revised: a text compared line by line with the version before it, which Card's `source` answers beside the lines for the console's « Changements » view (card 415, T2); + ProposalView: where a `[Pn]` proposal of a markdown text stands, which Card's `proposals.standing` builds from the marks of its lines (card 289, T3a); + Zone: un endroit d'une capture en proportions, défini une fois ici comme Mark, que Comment et CommentView de Card utilisent (carte 184); + Mark: the Director's appreciation of a capture, `conform` or `adjust`, defined once here, which Card's `Comment` and the CLI's `--mark` use (card 164); + link_kind: a link's source read from its address, which Card combines with the module Git's `is_pull` (card 133); + address: the normalized address that identifies a link, so another address is another item and the card service reads it (card 110); + purge: the rows of an owner that is deleted (card 15); + BACKGROUND_MAX, the bound QUESTIONNAIRE cites (card 61); + CONTEXT_MAX (card 61); + dag_states, NodeState: the state of each box of a dag; + NODES_MAX, NODE_QUESTIONS_MAX: the bounds its grammar tells (card 55)
    "ids": (
        5,
        4,
    ),  # + admits: whether a file's id is one, adopted at the format when read, which Board and Agent ask of the files they carry (card 322, ADR 0076 D1/D7); + rekeyed, settle: the correspondence the ledger's migration left, read by the step that rewrites the files and emptied by it (card 58, PR 5b); Ids, FORMAT, is_issued, draw, wire, SCHEMA_V1, SCHEMA_V2; a registry of the emitted ids; V2 is the rekey that schema.MIGRATIONS names (card 58, PR 5a)
    "journal": (
        17,
        8,
    ),  # + SCHEMA_V3: journal_kind, the lines of some kinds read by an index, a migration having to be exported (card 116, ticket 2; ADR 0070, D3); + digest, Digest, Wait: what a scope did by UTC day, from its lines and the waits its readers say, one definition of the Director's wait that Card gives (ADR 0070, card 45 T3a); + purge, SCHEMA_V2: the journal of an owner that is deleted goes with it (card 15); + page, Reader, Every, ALL, Line, Page, FileRef, Role, Weight, Tone, End: it reads at any scope, through the readers its owners give (ADR 0070)
    # counted since the honest pins, a measurement corrected, not growth: + 3 (the module has no `service.py`): `Gh.issues`, `Gh.pull`, `BranchChanges.branch`
    "git": (
        54,
        5,
    ),  # card 554 (T2): + retire: the one verb of the module Git that writes into a Product, a worktree removed (never forced) when the caller finds no reason to keep it, `Worksites` alone calling it (ADR 0063 D3 amended); card 545 (T2): + review_payload: the body of a review GitHub takes, `COMMENT`, its comments on their lines, which Card hands the recipe that publishes (the forge's words, `commit_id`, `side`, `start_line`, are the module Git's); card 472 (T1): + claimed: every local branch a ref finds (a prefix finding them all, which `local` does not), so Card can say which branches a card's name owns without reading a branch's name itself (`test_the_core_reads_no_name_it_made`); card 455 (T3): + file_at_tag: a file of a remote repository at one of its tags, through a partial copy, which Runtime reads for the notes of a version above the one that runs (compose clone, fetch, blob); card 442 (T4): + pulls: the open pull requests of a repository that carry labels, which Card reads for a pull group (the twin of issues); card 343 (T1): + Position, position: where the instance's folder stands against the branch it follows, which the gateway keeps for the console and no agent can say in Debussy's place, being there in no run (ADR 0063 amended); card 331 (review): + dirty, removed: the files a verb wrote and has not recorded (a publication refuses rather than erase them), and the deletions that wait in the draft (the sweep reads the root and only these keep a file out of it); card 331 (T7): - publish_pin: the pin goes by the draft's pull request. card 331 (T3): + drafted, record, pending, busy, armed, publish, Published: the instance's draft, a worktree where Debussy's writes of the definition wait, and their publication as a pull request merged (ADR 0063 D3, amended; the writing verbs have one caller, `debussy.instance`). card 331 (T2): + Standing, standing, forward: where the instance's root stands, and its fast-forward alone (ADR 0064 D5, amended; ADR 0063 D3). card 280 (T4): + tagged, Gh.merges: the first tag of each commit, read by ranges (a process a tag), and the merge commit of every merged pull request of a repository in one `gh pr list`, which the Chantier joins for Card to place a card in a release; card 254 (T1b): + WorktreeState: what `status` says of a worktree (gone, modified, conflict, operation), which Card shows beside each drawn branch and no agent can read in Debussy's place at a bounded cost; clone_tree gains `drawn`, no name; card 254 (T1a): + clone_tree, Topology, Branched: the shape of a clone (trunk, branches, ahead and behind, worktrees), a topology that no agent can read in Debussy's place (ADR 0063), which Card reads through the Chantier; card 227 (T7b-1) left the guard `test_the_core_runs_git_only_in_its_module` red on next (a `.git` read in Worksite): + is_repository: whether a folder holds a repository of its own, which Worksite now asks of the module Git instead of reading `.git` itself; card 227 (T7b-1): + unpushed: whether a clone holds work no remote has (a local branch's commit, a stash, a linked worktree), which Worksite reads before it removes a work folder, and no agent can say in Debussy's place; card 226 (T6a-3): + refresh: a whole copy's origin fetched and pruned, which the seat keeps to read a card's branch when its laptop is shut (ADR 0099 D6); `clone` gains `whole` and grows no name; carte 193 (T3): + committed: whether a file is clean and its last commit, which build.py hands to Agent; card 189 (T3): + pulled: le dépôt et le numéro d'une PR lus dans son adresse, que Card rattache à un dépôt du board avant d'interroger GitHub (ADR 0099); card 189 (T1): + Ref: the head and the base asked of a clone, which Card names for each repository (ADR 0099); card 182 (T2): + drift, Drift: how far a worktree is from the commit deposited, a light read that Card shows beside a server (ADR 0097); + READS: the patterns a read-only agent reads Bash as, handed to Agent by build.py (card 42); + blob: a file of a library's copy at a commit, its size read before its content, the avatar pulled and bounded (card 102, T4; ADR 0088); + revision, fetch, export, changes: a skill pulled at a version, downloaded, and the diff of its update, which no agent can make in Debussy's place (ADR 0078); + publish_pin: the instance's pin committed and pushed (card 12, ADR 0064 D4); + clone, update: a library of skills kept (ADR 0066); - branch_diff, parse_diff, + BranchChanges, branch_changes: a card's branch read in one verb (card 31); - run, PULL: the dev mode is gone (card 190); + Tree, tree: the commit, the dirty state, the diff against the base and the lines of each tracked file, a read that an agent cannot make in Debussy's place, its figure would only be its claim (card 69, ADR 0070)
    # counted since the honest pins, a measurement corrected, not growth: + 84 (the module has no `service.py`, so it was pinned at zero): CycleRules 34, which Cycles holds as `cards` and Card calls, the exported Cycle 28, CardType 6, Watch 3, Cycles 2, Gap 2, Waiting 2, and one each for Activity, Decision, Facts, Sort, Targets, Works and Wanted
    # card 235 (T3): - Cycle.owed, Watch.stalls and the properties Facts.children_at_work, Waiting.directors: private, read inside the module alone. 84 -> 80 verbs
    "cycle": (
        58,
        99,
    ),  # card 573 (T2): + CycleRules.clamp: where a mother outside the bounds of her sub-cards at work is brought back, which Card's pass asks to write her state, so that no Child nor bound leaves the module; card 544 (T1): + HeldView, the decision asked and not receivable with its reasons, which Card's page carries (`CardDetail.held`) in place of `ahead`; CycleRules.held replaces CycleRules.ahead (the verb count holds); card 490 (T1): + CycleRules.pending: the types demanded and not served yet, their step still ahead, which Card's activity reads so that a tile shows what the Director asked for; card 461 (T2): + CycleRules.owed: the pieces a card's handler owes (what waits, label, line), which Card asks to tell a handler at rest once, so that no `Condition` nor `Owed` leaves the module; card 418: + Cycle.reunites: whether a type has, from a state, a gate that reads its sub-cards ahead, which Board's grammar asks of `[split] parent` and `parent_type` of the card it cuts, so that a mother is never cut where nothing would wake her; card 311: + CycleRules.validating: whether a card is at its validation, read on the board's closing gate (the decisions asked last before a success), which Card calls to show the contract at the Director's Go and no handler can read in the cycle's place; Cycle.closing and Cycle.validating stay private, read inside the module alone; card 263 (T1b): + Reading, the reading of a value against its range, which Card builds for the stats by type; card 264 (T0): - UsualRange, descended into kernel/usual.py, which Agent reads too (Agent and Cycle are in the same layer); Targets.learn keeps the board's policy; card 262 (review): + USUAL_MIN, the history a usual range asks, which Card's views serve (Trend.range_min, RangeSignal.need) instead of copying the 8; card 262 (T2): + Gap.reading and Reading.status (2 verbs, no exported name): a cost, a lead or a stay is read as any figure against its range, here once (a ceiling, no learned range), so that `Gap` and `GapView` carry the whole contract of a `MeasureRow` (kind, status, low, high, n, side, out, delta, source) and no console deduces `target` from `n == 0` (card 263); card 262 (T1): + Targets.read, and the properties out and delta of the Reading it returns (3 verbs, no exported name): whether a tracked figure is out of its range, on a watched side, and by how much, decided here once because the rule is pure and Card only copies it onto a measure's rows, as the console reads it (ADR 0078 amended); card 261 (T1): + UsualRange, Targets.learn: the usual range of a tracked figure (low, high, n) which Card freezes in a measure's line, computed here because the rule (Hampel over the last 30, none under 8) is pure and Card only chooses the history (ADR 0078 amended, ADR 0072 D9); card 260 (T1): + Usual, SIDES: a tracked figure of a board's targets and the sides that worry, which Board's grammar builds and lists in its refusal (ADR 0078 amended); card 239 (T1): + GateView, gates (on Cycle and on CycleRules), Owed.words: the gate of each state ahead of a card, open or held by whom (ADR 0108, D4), the one reading of `admit` that `card show` and the console draw, so that the handler no longer guesses what holds its card from a flat list of refusals; `Owed.words` is how both `gates` and a card's `waits_on` say what the handler owes, one wording; card 197: - HolderView, Draw, weighted: a post has one agent; + StageShape, DecisionShape, PieceView: the shape of a type's course (cycle/course.py), which `CycleRules.course` answers and Card fills for a card's page, so that no `Condition` leaves the module and Card does not redo the cycle's rule (card 105, T5; ADR 0025, D4 bis); + Gap: a figure read against its target, which Card shows in its views (ADR 0078, card 83, T2; Targets came with 45, Gap had no user before); + Targets: a board's indicative figures, which Board's grammar builds and Card will set a card's against (ADR 0078, card 83); + Wait: what moves for a card outside its orchestrator's run (card 50); + WATCH_TRIES (card 46, T2: `[watch] tries`); its words, its rules and its views, out of Board's (ADR 0065, D10); - AllCards, AllLanes (card 12); card 274 (T2): + Cycle.reunion and CycleRules.reunion: the gates open that read a card's sub-cards, which Card asks to tell a mother once, on the one reading of `gates`, so that no `Condition` leaves the module; card 260 (T1): + Usual, SIDES: a tracked figure of a board's targets and the sides that worry, which Board's grammar builds and lists in its refusal (ADR 0078 amended); card 274 (T1): + ChildrenDecided, the condition `{ children = { decision = "<id>" } }` that Board's grammar reads and builds; + Child, a sub-card as its parent's board reads it (number, outcome, decisions not green), which Card builds through Cycle.children and CycleRules.children (+2 verbs) so that no `Condition` nor the cycle's reading of a sub-card's type leaves the module; card 239 (T1): + GateView, gates (on Cycle and on CycleRules), Owed.words: the gate of each state ahead of a card, open or held by whom (ADR 0108, D4), the one reading of `admit` that `card show` and the console draw, so that the handler no longer guesses what holds its card from a flat list of refusals; `Owed.words` is how both `gates` and a card's `waits_on` say what the handler owes, one wording; card 197: - HolderView, Draw, weighted: a post has one agent; + StageShape, DecisionShape, PieceView: the shape of a type's course (cycle/course.py), which `CycleRules.course` answers and Card fills for a card's page, so that no `Condition` leaves the module and Card does not redo the cycle's rule (card 105, T5; ADR 0025, D4 bis); + Gap: a figure read against its target, which Card shows in its views (ADR 0078, card 83, T2; Targets came with 45, Gap had no user before); + Targets: a board's indicative figures, which Board's grammar builds and Card will set a card's against (ADR 0078, card 83); + Wait: what moves for a card outside its orchestrator's run (card 50); + WATCH_TRIES (card 46, T2: `[watch] tries`); its words, its rules and its views, out of Board's (ADR 0065, D10); - AllCards, AllLanes (card 12); card 277 (A2): + Cycle.entry: what a state's entry takes, read without a card (kind, label, hand), which Board's workflow shows and no card's gate could, since a gate is judged on a card's facts; card 277 (B1): + Cycle.verdicts: where a type's path asks the Director's verdict and which gate only asks again the verdict of an earlier one (read on the graph, not on `course`'s linear opener), which Board's workflow draws as the Director's mark
    # card 187 (T4): + Tested, the condition `{ tested = true }` that Board's grammar reads and builds
    # ADR 0069: + ChildrenEnded, the condition `{ children = "ended" }` that Board's grammar reads and builds
    # card 84: + Sort, a state's sort, which Board's grammar reads and builds
    # card 49: + DIRECTOR_WORDS, one definition of what waits for the Director, used by Card
    # counted since the honest pins, a measurement corrected, not growth: + 2: `declare` and `offers` of Upstream, the class `wire` returns (Declared, the larger, has the 22)
    "timing": (6, 0),  # the relevé under the guards of an interface, as every brick and module: pinned at what it had
    "library": (
        20,
        67,
    ),  # card 427 (T3): + Skills.plugins: those of some names that are pinned plugins, which Agent reads to refuse and to say what Vibe does not hold; card 427 (T1): + Skills.pin_plugin: a folder of a plugged source the Director names, pinned whole as a plugin; card 385 (T8): + bare: a skill's name as the catalogue says it, moved from Agent's `skills.py`; `build.py` gives the port `called` (Session's `skill_calls`, by `bare`) to `Skills.sources(used=True)`, which Agent's `library_usage` read; card 385 (T3): + LibrarySkill, SkillDetail, SkillNeed, SkillSource, inverted, skills_of, Upstream.skills (sources, add, remove, update, catalogue, show, pull, upgrade, drop, own, unlock, write, edit, director, unpulled, installable, needs, pin, locked, folders): the catalogue of the skills, moved from Agent; the views keep their names; - is_folder, walkable: no longer used outside; card 385 (T2): + Persona, PersonaView, NewPersona, Miscast, Upstream.personas: the personas of the instance and the cast (of, miscast, list, write, rename, drop, cast, offered, pull, updates, upstream, replace, keep, stamp), moved from Agent, which wrote `cast.toml` in the same act as the files it indexes (ADR 0116, D2); the ports `names` and `files` come from `build.py`; card 385 (T1): + AvatarView, Upstream.avatars: the avatars the sources offer and the instance pulls (list, pull, updates, image, upstream, replace, keep), moved from Agent, which they never needed (ADR 0116, D2); one pull from a source, once (the pin does not move): + take, read, record, renew: an offer found and read at its source's version, the lines of what was pulled, the line whose source moved taken there, which Agent's kinds, Board and the instance's copied kinds each wrote out; - blob (read, at the kind's limit), - stale and - keep (renew, with or without a write), - Declared.offers (a pass-through to Upstream.offers); Offer says the line `pulled` from it; card 204: + Declared.local, the file of a line read from its kept folder or its source's copy at its version, never downloaded (Agent reads a skill's lock); card 203 (T2): + Declared.stale and Declared.keep: the line of a name whose source moved (REFUSED CURRENT otherwise) and its version taken, which every kind uses instead of its own; (T1): + Offer, Declared.offered: what the plugged sources offer of a kind, in order, which each kind reads instead of walking the sources; + walkable: a step of a path may be walked, which Agent's catalogue reads for hidden folders (card 123, merged with card 127); + Declared (the handle of a kind, which Agent's kinds return from their `declared`; - Source, which Agent no longer names) and Upstream.offers (a source's offers by kind, card 127 T1c); + Upstream, Line, Source, parse_source, is_folder, FILE, SHORT, wire: what an instance pulls from a repository, extracted from Agent without a change of behaviour (ADR 0093, card 127 T1a)
    "documents": (
        6,
        7,
    ),  # card 385 (T6): Documents (listing, read, write, question), DocumentList, DocumentRead, Kept, edits, wire: the documents an agent keeps, moved from Agent
    "runners": (
        17,
        23,
    ),  # card 300 (300-3.2): HubHttp is now reached by `runner join|serve` (the CLI), so its seven verbs count: the port's five (pending, take, report, push, file), already in the Hub, and two that grow the interface, fingerprint_of (what `join` offers a person to pin, nothing sent) and join (the door's login, pinned), which only a machine with no token yet can use, so no Hub method does; card 300 (300-3.1): + HubHttp, the Hub across the network (its verbs are the port's, which Hub already counts); card 300 (300-2.2): + sweep, the pass that notices a runner fallen silent (the beat is kept in a file, so only a change of presence moves the ledger's mark: the console is not woken every 25 s); the engine's pass calls it; card 300 (300-2.1): + proves, the one check of a runner's token, which the gateway's door makes at every `/runners/{id}/…` (the names stay: Joined, RunnerView and Taken now have the door as their user); card 300 (300-1.5): + Hub, HubInMemory, Performer, Serve, serve, the runner's half of the orders, which Session's `performer` is given; push is now called by it, so it leaves VERBS_FOR_TESTS; # card 300 (300-1.2, ADR 0106 D2): + SCHEMA_V2, Order, Report, Taken and the verbs absent, order, cancel, pending, take, taken_with, report, stream, push, orders_of: the orders a runner is given, takes once, reports and streams, which Session writes and reads from 300-1.3; card 248 (T4.2a, ADR 0106): the register: HUB, PROTOCOL, SCHEMA_V1, Joined, RunnerView, Runners, wire; its verbs list, of, join, and usable (T4.2a, 1.2: whether a session may be born at a runner, which Session asks at each start)
    "worksite": (
        5,
        20,
    ),  # card 554 (T2): + retire: the relay of git.retire, its one caller, `Worksites` (ADR 0063 D3 amended), which Card asks to clean the worktrees of its finished cards; card 472 (T1): + home: an owner's folder, resolved and not made, which Card compares with the path git says a worktree is at, to leave to a card the worktrees kept in its folder (Card reads no path of its own making); card 471 (T2): + once, Ran: a command run to its end in a card's bench, ended past its delay, which Card runs to merge a pull request (the recipe a link cites), with the ledger's lock released; card 322 (T2): + keys: the keys that have a folder or a bench here, which Card reads to keep its counter above them, so that a restored ledger never gives a number again (Card reads no path: Chantier keeps its layout); card 296: + bench (a card's own folder, ADR 0083); card 300 (300-4.2): + SitePerformer and its two verbs, perform and pump: the atelier's half of the orders `site.*`, which `runner serve` is given beside the runs'; card 280 (T4): + releases: the release of each merged pull request of a repository (the module Git's two reads joined), which Card asks and no agent can; card 254 (T1a): + clone: Card reads Git by the Chantier, never itself (ADR 0083 D6); card 182 (T3): + servers, sweep: the servers that live under the root, and every record judged by the pass (end of life, pid reused, orphan taken again, address listened on; ADR 0097); card 182 (T2): + drift: a work folder against the commit deposited, through the module Git (ADR 0097); Worksites, Changes: where a card works apart, its folders, its branch, its tree, its pull requests (ADR 0083); card 182 (T1): + Server, serve, server, stop: a process launched on a work folder, in a group of its own, its port the OS's, read and judged on demand, ended by its group (ADR 0097)
}


# The edges' tests grow by decision, never by drift: what a brick does is proved once, by its own tests and the contract case of each verb
# (`cli/tests/test_contract_cli.py`, `gateway/tests/test_contract_gateway.py`); an edge's test file proves what the edge does itself. Each
# file of `core/cli/tests/` and `core/gateway/tests/` has its line count pinned here, one pin a file so that two cards rarely meet on a
# line. A count that moves fails: lower the pin when a file shrinks; raise it only in a commit that says why the file must grow.
EDGE_TESTS: dict[str, int] = {
    "cli/tests/cli_harness.py": 200,
    "cli/tests/test_account_cli.py": 170,  # card 463 (T1): the CLI path of the bug: login then quota probes again (C2)
    "cli/tests/test_account_vibe_cli.py": 120,
    "cli/tests/test_account_vibe_quota_cli.py": 52,
    "cli/tests/test_agent_cli.py": 775,
    "cli/tests/test_agent_merge_cli.py": 57,
    "cli/tests/test_board_cli.py": 935,  # card 568 (T1): the contract of `board lot` and `board unlot` (C1 to C3), the edge of the lots
    "cli/tests/test_board_delete_cli.py": 49,
    "cli/tests/test_board_queue_share_cli.py": 28,
    "cli/tests/test_brand.py": 111,
    "cli/tests/test_card_cli.py": 2231,  # card 568 (T2): + the contract of `card lot` (C7, C8): show, list --json, the board's count, exit 2 and 3; card 544 (T1): + the refusal of a verdict sent back until it is deposited again (3 lines), the state a decision is asked at (3 lines); card 536 (T1): + the three tests of `card demand --anytime --note` (the wish) and of its line in `card show`
    "cli/tests/test_card_clone_cli.py": 166,  # card 554 (T1): + the line of the worktrees to clean, its json keys; card 472 (T1): + the group off circuit: its block, its json key, its action line, the words of a GitHub that does not answer
    "cli/tests/test_card_recap_cli.py": 49,
    "cli/tests/test_card_recipe_cli.py": 109,
    "cli/tests/test_card_request_cli.py": 27,
    "cli/tests/test_card_split_cli.py": 88,
    "cli/tests/test_checkout.py": 696,
    "cli/tests/test_cli.py": 1505,  # card 455: `update apply` ends on `update notes`, direct and with a start running
    "cli/tests/test_cli_root.py": 129,
    "cli/tests/test_contract_cli.py": 265,  # card 568 (T2): + the contract case of `card lot` (exit 2, an unknown lot);  # card 568 (T1): the contract cases of `board lot` and `board unlot`  # card 541 (T1): `help` is proved in test_help_cli.py ; card 545: + the case of `card publish`
    "cli/tests/test_director_cli.py": 125,
    "cli/tests/test_help_cli.py": 398,  # card 541 (fingerprints: a topic follows the glossary); (review 1): per-entry reasons, the root read from the group, the three gestures; (T4) the page of a command, framed on a terminal and plain redirected, its JSON, the also lines; a name that is topic and command is suggested once
    "cli/tests/test_host_cli.py": 67,
    "cli/tests/test_instance_agents_cli.py": 207,
    "cli/tests/test_instance_align_cli.py": 151,
    "cli/tests/test_instance_avatars_cli.py": 85,
    "cli/tests/test_instance_personas_cli.py": 72,
    "cli/tests/test_instance_publish_cli.py": 57,
    "cli/tests/test_journal_cli.py": 97,
    "cli/tests/test_ledger_floor_cli.py": 32,
    "cli/tests/test_library_cli.py": 31,
    "cli/tests/test_names_cli.py": 58,
    "cli/tests/test_no_id_on_creation.py": 87,
    "cli/tests/test_plan_cli.py": 159,
    "cli/tests/test_relay.py": 117,
    "cli/tests/test_run_cli.py": 307,
    "cli/tests/test_runner_cli.py": 101,
    "cli/tests/test_session_ceilings_cli.py": 76,
    "cli/tests/test_session_transcript_cli.py": 57,
    "cli/tests/test_site_commands.py": 105,  # card 528 (T1): + the Artifacts page, whose command is checked
    "cli/tests/test_skill_cli.py": 196,
    "cli/tests/test_stack.py": 1211,  # card 567 (T2): the gateway's env carries DEBUSSY_START_PID
    "cli/tests/test_timing_cli.py": 220,
    "cli/tests/test_update_installed.py": 249,
    "cli/tests/test_update_notes_cli.py": 25,  # card 455: `debussy update notes`, and the end of `update apply` (the hint only when something moved)
    "gateway/tests/gateway_harness.py": 118,
    "gateway/tests/test_account_gateway.py": 108,
    "gateway/tests/test_account_vibe_gateway.py": 59,
    "gateway/tests/test_account_vibe_quota_gateway.py": 56,
    "gateway/tests/test_agent_gateway.py": 814,  # card 586 (T1): + the department field of the two persona answers
    "gateway/tests/test_board_delete_gateway.py": 15,
    "gateway/tests/test_board_gateway.py": 566,  # card 586 (T2): the steward's conversations read at their own route; card 568 (T2): + one contract test for the lots routes (set, land, remove, 422 and 404); the gateway always acts as the Director, so a session's refusal is the domain's test
    "gateway/tests/test_card_gateway.py": 1172,  # card 584 (T2): + one contract test for `?lot=` on GET /cards and GET /cards/board/{board} (it reaches the brick; 422 without a board);  # card 568 (T2): + one contract test for POST /cards/{id}/lot (200, 422 unknown, 409 landed, 404, detach); the role rules are the domain's tests;  # card 554 (T2): + the route that tidies a clone, its 409 (a stand-in verb that refuses, the mapping alone) and its 404 (one test), its row in the contract; card 544 (T1): + 1 line, the answers come before the verdict (not receivable while a questionnaire waits);  # card 536 (T1): + the two tests of the wish on POST /cards/{id}/demand
    "gateway/tests/test_changes_gateway.py": 62,
    "gateway/tests/test_cli_gateway.py": 222,
    "gateway/tests/test_cli_launcher.py": 372,
    "gateway/tests/test_contract_gateway.py": 397,  # card 586 (T2): + the case of GET /boards/{id}/steward; card 568 (T2): + the route of a card's lot (one case), and the two routes of the lots in the contract (one case each) and the path word `lot`; card 554 (T2): + the route that tidies a clone, its 409 and its 404 (one test), its row in the contract; card 556 (T2): + the case of GET /instance/artifacts; card 527 (T0): + the case of /cards/{id}/walk; card 463 (T4): + the two cases of /account/found and /account/adopt; (T3a): + the three of /account/providers ; card 545: + the case of /cards/{id}/pulls/{artifact}/publish
    "gateway/tests/test_director_gateway.py": 452,
    "gateway/tests/test_extension_gateway.py": 94,
    "gateway/tests/test_gateway.py": 655,
    "gateway/tests/test_host_gateway.py": 20,
    "gateway/tests/test_hub_http.py": 151,
    "gateway/tests/test_instance_draft_gateway.py": 82,  # card 567 (T2): the three routes refused NO_TAKER when the start is dead (C1)
    "gateway/tests/test_journal_gateway.py": 70,
    "gateway/tests/test_logins_gateway.py": 148,
    "gateway/tests/test_palette_gateway.py": 53,
    "gateway/tests/test_plan_gateway.py": 129,
    "gateway/tests/test_plan_issues_gateway.py": 47,
    "gateway/tests/test_queue_gateway.py": 159,
    "gateway/tests/test_runners_door.py": 107,
    "gateway/tests/test_runners_gateway.py": 157,
    "gateway/tests/test_session_ceilings_gateway.py": 60,
    "gateway/tests/test_style_gateway.py": 48,
    "gateway/tests/test_timing_gateway.py": 93,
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
            for name, v in list(vars(c).items()):
                function = getattr(v, "__func__", None) or getattr(v, "fget", None) or getattr(v, "func", None) or v
                if not name.startswith("_") and inspect.isfunction(function):
                    found.setdefault(name, function)
    return found


@functools.cache
def held(cls: type) -> list[type]:
    """The classes a class holds in its public attributes: those its body annotates, and for each `self.x = …` of its methods, those the
    value names, those the annotations of the parameters it reads name, and those its own annotation names."""
    [body] = ast.parse(textwrap.dedent(inspect.getsource(cls))).body
    assert isinstance(body, ast.ClassDef)
    texts = [ast.unparse(n.annotation) for n in body.body if isinstance(n, ast.AnnAssign) and not ast.unparse(n.target).startswith("_")]
    for method in (n for n in body.body if isinstance(n, ast.FunctionDef)):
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
    return [c for text in texts for c in classes_named(text, vars(sys.modules[cls.__module__]))]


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
    # a verb counts wherever it lives: on what a service holds, on what a verb returns; not on a view, a port or a private attribute
    assert verbs_from([_Service, _Port, len], __name__) == ["_Service.find", "_Sub.read", "_Sub.size", "_Handle.close"]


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
    def close(self) -> None: ...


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


# A rule is written once. Two functions whose bodies are the same, statement for statement, are one rule kept in two places: the day
# one is fixed the other is not, and nobody knows there were two. What two bricks both need lives below both (the kernel, or the lower of
# the two), and what two files of one package both need lives in one of them. Bodies under `TWICE_FROM` nodes are not counted (two
# passthroughs alike are no rule); the docstring is not part of a body. What is still written twice is listed here, each with why: a
# list that only shrinks, and that fails when a copy it names is gone.
TWICE_FROM = 20
WRITTEN_TWICE: dict[tuple[str, ...], str] = {
    # what is skipped when a folder of skills is walked: Agent (above Session) and Session's runner each say it; Session's to export, once
    # Agent reads its skills through it
    (
        "domain/debussy/library/skills.py:_hidden",
        "domain/debussy/session/local.py:_hidden",
    ): "what is skipped when a folder of skills is walked",
    (
        "domain/debussy/agent/service.py:_stat",
        "domain/debussy/library/personas.py:_stat",
    ): "a file's stamp for a cache, in the fonds' personas and in Agent's service",
    ("domain/debussy/agent/views.py:current", "domain/debussy/agent/views.py:current"): "two views of Agent with the same property",
    ("domain/debussy/card/model.py:rank", "domain/debussy/card/model.py:rank"): "two orders of Card's model with the same key",
}


def written_twice(sources: dict[str, str], floor: int = TWICE_FROM) -> list[tuple[str, ...]]:
    """The functions of `sources` (path: text) that share a body of `floor` nodes or more, each group as its sorted `path:name`s."""
    seen: dict[str, list[str]] = {}
    for path, source in sources.items():
        for n in walked(source):
            if not isinstance(n, ast.FunctionDef | ast.AsyncFunctionDef):
                continue
            body = n.body[1:] if ast.get_docstring(n) is not None else n.body
            if sum(1 for statement in body for _ in ast.walk(statement)) >= floor:
                seen.setdefault("\n".join(ast.dump(statement) for statement in body), []).append(f"{path}:{n.name}")
    return sorted(tuple(sorted(group)) for group in seen.values() if len(group) > 1)


def test_no_rule_is_written_twice():
    files = [p for root in (DOMAIN, CLI, GATEWAY) for p in root.rglob("*.py") if "__pycache__" not in p.parts]
    found = written_twice({str(p.relative_to(CORE)): p.read_text(encoding="utf-8") for p in files})
    new = [" = ".join(group) for group in found if group not in WRITTEN_TWICE]
    assert not new, "one rule in two places: keep one, below both (AGENTS.md, a rule is written once):\n" + "\n".join(new)
    gone = [" = ".join(group) for group in WRITTEN_TWICE if group not in found]
    assert not gone, "no longer written twice: remove it from WRITTEN_TWICE:\n" + "\n".join(gone)


def test_the_guard_of_a_rule_written_twice_bites():
    rule = "    for p in periods:\n        if p == period:\n            return p\n    raise ValueError(f'{period}: one of {periods}')\n"
    one, other = f'def checked(period, periods):\n    """One."""\n{rule}', f"def known(period, periods):\n{rule}"
    assert written_twice({"a.py": one, "b.py": other}, floor=10) == [("a.py:checked", "b.py:known")]
    assert written_twice({"a.py": one, "b.py": other.replace("==", "!=")}, floor=10) == []
    assert written_twice({"a.py": "def a(x):\n    return x.y()\n", "b.py": "def b(x):\n    return x.y()\n"}) == []  # under the floor


# A brick or a module is tested through its package, as its callers use it: a test that reaches a file behind it breaks with the
# implementation, not with the behaviour. What the tests still reach behind a package is listed here, by file, with why: a list that only
# shrinks. An adapter tested alone at a seam its `wire` does not open is a fair entry; a pure rule or a store reached directly is a test
# to move to the interface. `core/tests` reads the shape of the code, not its behaviour: it is not counted.
REACHED_BY_TESTS: dict[str, set[str]] = {
    "plan": {"graph"},  # the pure graph of dependencies, its cycles tabled over bare numbers (card 265, T07)
    "host": {
        "probe"
    },  # the probe on a made-up /proc and a made-up /sys and a made-up Mac: its seams (`proc`, `sys`, `run`), which `wire` does not open
    # the runners and the fake tested alone against their contract; the pure rules, the views and the store reached past the package
    # + claude: the adapter of Claude Code, its kit translation and its plugin tested alone (card 101)
    # + vibe, vibe_stream, harnesses: the adapter of Mistral Vibe on a stand-in `vibe`, its pure reader on the recorded streams, and the router
    # of the runners on two fakes: each tested alone against its contract (card 101, T3)
    # + places: the keys of a place, a type the runner's seam speaks and the package does not export (card 224, T4.1)
    "session": {
        "places",
        "_supervise",
        "fake",
        "runner",
        "claude",
        "vibe",
        "vibe_stream",
        "harnesses",
        "remote",  # `Remote`, the adapter that writes orders, tested alone with the runner played by hand (card 300, 300-1.3)
        "barriers",
        "model",
        "store",
        "stream",
        "trace",
        "tree",
    },
    "agent": {"templates", "model"},  # the templates' folder played; the costs' computations reached past the package
    # the grammar, the rules, the prompts and the store reached past the package (Board reads GitHub no more, ADR 0065 D8)
    # notices, reliefs (card 410): the pure rules of what a steward is told and how it is relieved, each tested on bare values beside the pass that uses them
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
    },  # `claude auth` and `vibe -p` played; the port and the quota's rules reached past the package; quota, store: a harness's quota on a meter made up, and its tables (card 286)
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
]  # core/tests reads the shape


def test_sources() -> dict[str, str]:
    files = [CORE / "conftest.py", *(p for root in TESTS for p in root.rglob("*.py") if "tests" in p.parts or p.name == "conftest.py")]
    return {str(p.relative_to(CORE.parent)): p.read_text(encoding="utf-8") for p in files if "node_modules" not in p.parts}


@functools.cache
def imports_of(source: str) -> tuple[ast.Import | ast.ImportFrom, ...]:
    """The imports of `source`, parsed once for every module the guard asks about."""
    return tuple(n for n in walked(source) if isinstance(n, ast.Import | ast.ImportFrom))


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


# ADR 0090: the Agent brick hands a session a Kit, in the words of no harness, and composes no command line: the flags of a CLI are its
# adapter's, in the Session brick (`session/claude.py`). The one place of `agent/` that still says two of them reads the fingerprint of an
# assignment born before the kit from the words its starter gave then (`_from_claude_code`, `model.fingerprint`): history read, never
# composed, which no conversion would make lossless.
COMMAND_LINE = ("--agents", "--append-system-prompt", "--plugin-dir", "--settings", "--setting-sources", "--disallowedTools")
READS_OLD_ROWS = {("domain/debussy/agent/model.py", "--agents"), ("domain/debussy/agent/model.py", "--append-system-prompt")}


def command_line_words(source: str) -> list[str]:
    """The flags of a harness's command line that `source` spells."""
    return [w for w in COMMAND_LINE if w in source]


def command_line_in(files: dict[str, str]) -> set[tuple[str, str]]:
    return {(path, w) for path, source in files.items() for w in command_line_words(source)}


def test_agent_composes_no_command_line():
    files = {str(p.relative_to(CORE)): p.read_text(encoding="utf-8") for p in sorted((DOMAIN / "agent").rglob("*.py"))}
    found = command_line_in(files)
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
        if (m := ABOVE_SESSION.search(line)) and line not in shipped
    ]
    assert not named, f"{brick} names a brick above it (ADR 0016, 0028):\n" + "\n".join(named)


# What stands below the bricks names none of them, nor what they hold, in its code, its docstrings, its messages or its own tests: its
# owner is an opaque key it is given (the tests use made-up kinds, `ticket:12`). One guard for each of them, by a table: the words it
# may not say, and its own tests, read with every file of its package.
#   Artefact (ADR 0060, D7): a type as its declarant gives it; no brick, no decision, no demand, no git.
#   Journal (ADR 0062): a line's kind and data as the owner gives them. An actor's kinds are the kernel's (`Caller`: director, session,
#     engine), which its table's CHECK spells: a session is not a word it may not say.
#   Chantier (ADR 0083): its repositories are ids and paths it is told.
#   Host (ADR 0019): the machine, and nothing of what runs on it.
@dataclass(frozen=True)
class Apart:
    words: str  # what the module may not name, as the alternatives of a pattern
    tests: tuple[str, ...]  # its own tests, in core/domain/tests
    said: tuple[str, ...]  # what the pattern must find: the guard bites
    unsaid: str = "discard, digit, dashboard, cardinal, clipboard"  # what it must not find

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
    # no `agents?` nor `sessions?`: the views of a document say `agent` (the surface is frozen, card 385), and a test plays a caller of the kernel's kind `session`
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
# (a line that begins with its path: a line fused into another is the defect of #1008) and in the glossary, and the glossary's Brick entry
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
    assert where_a_reader_looks("host", brick=False, **{**full, "brick_entry": ""}) == []  # a module is not listed among the bricks
    fused = [
        "core/domain/debussy/agent/        the Agent brick  core/domain/debussy/host/        the Host brick"
    ]  # #1008: a line in another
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
    assert too_long([edge], prefix="core/", limit=200) == [
        f"core/cli/debussy_cli/ is {len(edge)} characters, over 200"
    ]  # the edges' and the console's too
    assert too_long(["    docs/adr/    " + "x" * 300], prefix="core/", limit=200) == []  # a line that is not the map's is not this guard's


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
    clock = DOMAIN / "kernel" / "clock.py"
    sources = {str(p.relative_to(CORE)): p.read_text() for root in (DOMAIN, CLI, GATEWAY) for p in root.rglob("*.py") if p != clock}
    found = stamped_outside_the_clock(sources)
    assert not found, "\n".join(found)


def test_the_clock_guard_bites():
    sources = {"a.py": "x = 1\nt = datetime.strptime(at, STAMP)", "b.py": 'f"{t:%Y-%m-%dT%H}"', "c.py": "t = instant(at)"}
    assert stamped_outside_the_clock(sources) == [
        "a.py:2: a stamp read or written outside kernel/clock.py",
        "b.py:1: a stamp read or written outside kernel/clock.py",
    ]


# ═══════════════════════════════════════════════════════════════════════════════════════════════════════════════════════════════
# THE DIRECTOR IS RECOGNISED BY ITS PREDICATE (ADR 0102, card 222). A Director is anonymous (`DIRECTOR`) or named (`director("alice")`,
# key `director:alice`): an equality with `DIRECTOR` or `"director"` goes on being true for the first and silently false for the
# second. `is_director` is the one way to ask. The guard reads the AST of the domain, the CLI and the gateway and refuses a comparison
# against `DIRECTOR`, the word `"director"`, or a tuple, list or set that holds either, outside kernel/caller.py.
# ═══════════════════════════════════════════════════════════════════════════════════════════════════════════════════════════════
def _names_the_director(node: ast.AST) -> bool:
    if isinstance(node, ast.Name):
        return node.id == "DIRECTOR"
    if isinstance(node, ast.Constant):
        return node.value == "director"
    if isinstance(node, ast.Tuple | ast.List | ast.Set):
        return any(_names_the_director(x) for x in node.elts)
    return False


def director_compared_in(source: str) -> list[int]:
    """The lines of a Python `source` that compare something with the Director: `x == DIRECTOR`, `x.kind != "director"`, `x in ("director", …)`."""
    return sorted(
        n.lineno for n in walked(source) if isinstance(n, ast.Compare) and any(_names_the_director(x) for x in (n.left, *n.comparators))
    )


def test_the_director_is_compared_only_through_its_predicate():
    found = {
        str(p.relative_to(CORE)): lines
        for root in (DOMAIN, CLI, GATEWAY)
        for p in root.rglob("*.py")
        if "tests" not in p.relative_to(root).parts
        and p.name != "caller.py"
        and (lines := director_compared_in(p.read_text(encoding="utf-8")))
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


# ═══════════════════════════════════════════════════════════════════════════════════════════════════════════════════════════════
# THE GATEWAY SIGNS WITH ITS CALLER (ADR 0102). A verb of a brick that takes a `caller` defaults to the anonymous Director (104 of them): a
# route that forgets to hand it over signs "Directeur" in place of the login that opened the door, with no error. So the gateway, where
# the caller enters, hands `who` (`director.Who`, read from the session) to every verb that takes one, and never names the anonymous
# Director itself. The guard resolves each call rooted at `bricks()` (or at a name bound to one of its attributes) on the live bricks,
# and reads the verb's signature.
# ═══════════════════════════════════════════════════════════════════════════════════════════════════════════════════════════════
def _chain(node: ast.AST, aliases: dict[str, list[str]]) -> list[str] | None:
    """The attributes from `bricks()` (or from a name bound to a chain of them) to `node`, or None when it does not start there."""
    names: list[str] = []
    while isinstance(node, ast.Attribute):
        names.insert(0, node.attr)
        node = node.value
    if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id == "bricks":
        return names
    if isinstance(node, ast.Name) and node.id in ("debussy", "self") and names[:1] == ["debussy"]:  # an extension's `self.debussy`
        return names[1:]
    if isinstance(node, ast.Name) and node.id == "debussy":  # an extension's `debussy`, handed to `wire`
        return names
    if isinstance(node, ast.Name) and node.id in aliases:
        return [*aliases[node.id], *names]
    return None


def verbs_without_who(source: str, debussy: object) -> list[int]:
    """The lines of a gateway module's `source` that call a verb of the bricks taking a caller and do not pass it `who`."""
    import inspect

    found: list[int] = []
    for fn in (n for n in walked(source) if isinstance(n, ast.FunctionDef | ast.AsyncFunctionDef)):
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
        "    return bricks().cards.set(id, 'T', who)\n"  # passed, by position
        "def b(id, who: Who):\n"
        "    return bricks().cards.set(id, 'T', caller=who)\n"  # passed, by name
        "def c(id):\n"
        "    return bricks().cards.set(id, 'T', DIRECTOR)\n"  # the anonymous one
        "def d(id):\n"
        "    return bricks().cards.set(id, 'T')\n"  # forgotten
        "def e(id, who: Who):\n"
        "    cards = bricks().cards\n"
        "    return cards.set(id, 'x')\n"  # forgotten, through a name
        "def f(id):\n"
        "    return bricks().cards.get(id)\n"  # a read: takes no caller
    )
    assert verbs_without_who(source, world.debussy) == [6, 8, 11]


@pytest.mark.proves("446:C2")
def test_the_gateway_caller_guard_bites_in_an_extension_service(world):
    source = (
        "class S:\n"
        "    def a(self, x, caller):\n"
        "        return self.debussy.cards.create(x, caller)\n"  # passed
        "    def b(self, x):\n"
        "        return self.debussy.cards.create(x)\n"  # forgotten
        "def wire(debussy, x):\n"
        "    return debussy.cards.create(x)\n"  # forgotten, from `wire`
    )
    assert verbs_without_who(source, world.debussy) == [5, 7]


def anonymous_director_in(source: str) -> list[int]:
    """The lines of `source` that import or name `DIRECTOR`, the anonymous Director."""
    return sorted(
        n.lineno
        for n in walked(source)
        if (isinstance(n, ast.Name) and n.id == "DIRECTOR") or (isinstance(n, ast.alias) and n.name == "DIRECTOR")
    )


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


# ═══════════════════════════════════════════════════════════════════════════════════════════════════════════════════════════════
# THE CORE READS NO NAME IT MADE (card 58). An id is issued and opaque; a name is composed (`steward-<board>.2`, `stage-<id>-<state>`)
# for an address and is never read back: what a name was made of is recorded where it is born (an assignment's `thread`, a post
# board's `for`). The guard reads the domain's AST and refuses a split or a prefix test called on a `.name`, and a `.name` compared
# with a composed name (an f-string). No list of exceptions: a legitimate use that trips it is rewritten, or the pattern tightened.
# ═══════════════════════════════════════════════════════════════════════════════════════════════════════════════════════════════
NAME_SPLITTERS = {"startswith", "endswith", "removeprefix", "removesuffix", "split", "rsplit", "partition", "rpartition"}


def _is_a_name(node: ast.AST) -> bool:
    return isinstance(node, ast.Attribute) and node.attr == "name"


def names_read_in(source: str) -> list[int]:
    """The lines of a Python `source` that split or prefix-test a `.name`, or compare one with an f-string."""
    found = []
    for n in walked(source):
        if isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute) and n.func.attr in NAME_SPLITTERS and _is_a_name(n.func.value):
            found.append(n.lineno)
        elif isinstance(n, ast.Compare):
            sides = (n.left, *n.comparators)
            if any(_is_a_name(x) for x in sides) and any(isinstance(x, ast.JoinedStr) for x in sides):
                found.append(n.lineno)
    return sorted(found)


def test_the_core_reads_no_name_it_made():
    read = {
        str(p.relative_to(CORE)): lines
        for root in (DOMAIN, CLI, GATEWAY)
        for p in root.rglob("*.py")
        if (lines := names_read_in(p.read_text(encoding="utf-8")))
    }
    assert not read, "the core reads a name back (card 58: record what a name is made of where it is born, and read that): " + str(read)


def test_the_name_guard_bites():
    source = (
        'ok = a.name.startswith(f"steward-{b}")\n'  # 1
        'at = a.name.rsplit("-", 1)[1]\n'  # 2
        'same = a.name == f"talk-{x}"\n'  # 3
        'also = f"stage-{x}" != a.name\n'  # 4
        'fine = a.name == name and a.name in names and f"{a.name}.2"\n'
        'path = "x".startswith("y") and p.stem.split("-")\n'
    )
    assert names_read_in(source) == [1, 2, 3, 4]


def adr_numbers(names: list[str]) -> list[str]:
    """The numbers carried by more than one ADR file."""
    numbers = [n[:4] for n in names]
    return sorted({n for n in numbers if numbers.count(n) > 1})


# ═══════════════════════════════════════════════════════════════════════════════════════════════════════════════════════════════
# THE CORE DOES NOT KNOW GIT (ADR 0063). The work being built is the agents': they know git and GitHub, and they clone, branch,
# commit, push, open their pull requests, read their issues and declare the commit of a capture. Debussy does none of it, and tells
# an agent no git command: an instruction lives in the agent's file, which the instance pulls from a template (ADR 0017 A12). What
# Debussy cannot hand to an agent (the issues a card is armed from, a pull request's state, a card's branch diff, its own versions)
# is the module Git's, `debussy.git`, alone. Two guards, and no list of exceptions: a hit is git leaking back, not a case to allow.
#   - the core runs git in its module alone: no `"git"`, `"gh"`, `".git"`, shell command `"git …"` nor git library anywhere else in
#     the domain, the CLI or the gateway; and the console, which relays the gateway, starts no process and imports no git library;
#   - the core tells no git command: no string of the domain, the CLI or the gateway (but a docstring, which is not told) names one.
# ═══════════════════════════════════════════════════════════════════════════════════════════════════════════════════════════════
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
# on purpose, and left so by card 190, T2, which removed `run`; a later card widens it, and the guard takes no exception meanwhile.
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


def git_told_in(source: str) -> set[str]:
    """The git and gh commands the strings of a Python `source` name, but its docstrings (a refusal's words included: they are read)."""
    docs = {
        id(n.body[0].value)
        for n in walked(source)
        if isinstance(n, (ast.Module, ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)) and n.body and isinstance(n.body[0], ast.Expr)
    }
    return {
        m.group(0)
        for n in walked(source)
        if isinstance(n, ast.Constant) and isinstance(n.value, str) and id(n) not in docs
        for m in GIT_TOLD.finditer(n.value)
    }


def outside_the_git_module() -> dict[str, str]:
    """The Python sources of the domain, the CLI and the gateway, but the module Git's, by path."""
    module = DOMAIN / "git"
    return {
        str(p.relative_to(CORE)): p.read_text(encoding="utf-8")
        for root in (DOMAIN, CLI, GATEWAY)
        for p in root.rglob("*.py")
        if module not in p.parents
    }


def test_the_core_runs_git_only_in_its_module():
    console = {
        str(p.relative_to(CORE)): p.read_text(encoding="utf-8")
        for root in (CONSOLE / "app", CONSOLE / "layers", CONSOLE / "lint")
        for p in root.rglob("*")
        if p.suffix in {".ts", ".vue", ".mjs"} and not p.name.endswith(".gen.ts") and "node_modules" not in p.parts
    }
    assert console, "the console's sources are read"
    leaks = runs_git(outside_the_git_module()) + runs_git(console, CONSOLE_GIT)
    assert not leaks, "git or gh run outside the module Git (ADR 0063: the core does not know git):\n" + "\n".join(leaks)
    assert runs_git({p.name: p.read_text(encoding="utf-8") for p in (DOMAIN / "git").glob("*.py")})  # the module itself does


GIT_WRITES = {
    "forward",
    "record",
    "publish",
    "drafted",
    "retire",
}  # the verbs of the module Git that write: the instance's repository (card 331), a Product's worktrees (card 554)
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
    module = DOMAIN / "instance"
    sources = {
        str(p.relative_to(CORE)): p.read_text(encoding="utf-8")
        for root in (DOMAIN, CLI, GATEWAY)
        for p in root.rglob("*.py")
        if module not in p.parents and (DOMAIN / "git") not in p.parents and "__pycache__" not in p.parts
    }
    assert not writes_git_outside(sources), "Debussy writes git outside the instance's module:\n" + "\n".join(writes_git_outside(sources))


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
    leaks = runs_git(outside_the_git_module(), GIT_ARGS)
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
    assert runs_git({p.name: p.read_text(encoding="utf-8") for p in (DOMAIN / "git").glob("*.py")}, GIT_ARGS)  # the module itself does


def told_by_data() -> dict[str, str]:
    """The texts the CLI tells an agent that are data, not Python (`help.toml`, card 541): the guard reads them as it reads strings."""
    return {str(p.relative_to(CORE)): p.read_text(encoding="utf-8") for p in CLI.glob("*.toml")}


def test_the_core_tells_no_agent_a_git_command():
    told = {f: sorted(c) for f, text in outside_the_git_module().items() if (c := git_told_in(text))}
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


def files_of_the_core() -> list[Path]:
    """Every file of the core but SKIPPED_FILES, those of SKIPPED_FOLDERS never entered (node_modules and .venv hold tens of thousands)."""
    found = []
    for folder, folders, files in CORE.walk():
        folders[:] = [f for f in folders if f not in SKIPPED_FOLDERS]
        found += [folder / f for f in files if f not in SKIPPED_FILES and (folder / f).is_file()]
    return found


def test_the_core_names_no_instance():
    # ADR 0015: an instance is a repository of its own; Debussy knows it only through its `debussy.toml`.
    instances = sorted(p.name for p in (ROOT / "instance").iterdir() if p.is_dir())
    assert instances, "instance/ holds no instance: the guard would hold nothing"
    found = []
    for path in files_of_the_core():
        try:
            text = path.read_text(encoding="utf-8")
        except UnicodeDecodeError:
            continue  # a binary file
        found += [f"{path.relative_to(CORE)}: {n}" for n in names_of_instances_in(text, instances)]
    assert not found, "the core names an instance:\n" + "\n".join(found)


def test_the_instance_guard_bites():
    assert names_of_instances_in("the Acme's brief, GLOBEX", ["acme", "globex"]) == ["acme", "globex"]
    assert names_of_instances_in("acmeish, aglobex", ["acme", "globex"]) == []


# ADR 0090, D2: a harness is an adapter of each port that has to do with it (`session.runner.AgentRunner`, `account.provider.Provider`),
# and what the rules need to know of it is what its adapter says (`Traits`, `About`). So a harness's key is written by its adapters and by
# the `wire` that builds them, and nowhere else: a rule that compares a name (`harness == "vibe"`) is a rule another harness cannot have,
# and a new harness would be an edit of every such place. The keys are those the brick is wired on.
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


def harnesses_named_in(source: str, keys: set[str]) -> list[int]:
    """The lines of `source` that write a harness's key as a text of its own (a docstring aside)."""
    if not any(k in source for k in keys):
        return []
    nodes = walked(source)
    docs = {id(n.value) for n in nodes if isinstance(n, ast.Expr) and isinstance(n.value, ast.Constant)}
    return sorted(n.lineno for n in nodes if isinstance(n, ast.Constant) and n.value in keys and id(n) not in docs)


def test_a_harness_is_named_by_its_adapters_alone():
    keys = harness_keys()
    assert len(keys) >= 2, "one harness or none: the guard would hold nothing"
    found = {}
    for package in ("domain/debussy", "cli/debussy_cli", "gateway/debussy_gateway"):
        for path in sorted((CORE / package).rglob("*.py")):
            if lines := harnesses_named_in(path.read_text(), keys):
                found[str(path.relative_to(CORE))] = lines
    named = {f: lines for f, lines in found.items() if f not in HARNESS_NAMED}
    assert not named, f"a harness is named outside its adapters (ask its traits, `Sessions.harnesses`, instead of its name): {named}"
    assert set(HARNESS_NAMED) <= set(found), (
        f"no longer names a harness, to remove from HARNESS_NAMED: {sorted(set(HARNESS_NAMED) - set(found))}"
    )


def test_the_harness_guard_bites():
    assert harnesses_named_in('"""vibe"""\nif harness == "vibe":\n    x = {"claude": 1}\ny = "claude code"\n', {"claude", "vibe"}) == [2, 3]


# Card 518: what a form allows is what its entry of `artifact.FORMS` says (`Form`), and a rule outside Artefact asks that, never the
# form's name: a rule that compares a name is a rule another form cannot have, and a new form would be an edit of every such place.
# The guard reads three ways of naming a form as a text of its own: an operand of a comparison, the value given to `form=`, and the keys
# of a literal dict, tuple, list or set that holds two forms or more. A docstring, and a lone constant, are left.
FORM_NAMED = {
    "domain/debussy/board/prompts.py": "what Board tells its agent of each form is about the card around it, which Artefact may not say (`APART`)",
}


def forms_named_in(source: str, keys: set[str]) -> list[int]:
    """The lines of `source` that name a form as a text of its own, by a comparison, `form=`, a dict of forms or a tuple, list or set of them (a docstring aside)."""
    if not any(k in source for k in keys):
        return []
    tree = ast.parse(source)
    named = lambda n: isinstance(n, ast.Constant) and n.value in keys  # noqa: E731
    found: set[int] = set()

    def operands(n: ast.expr) -> Iterator[ast.expr]:
        if isinstance(n, (ast.Tuple, ast.List, ast.Set)):
            for e in n.elts:
                yield from operands(e)
        elif isinstance(n, ast.IfExp):
            yield from operands(n.body)
            yield from operands(n.orelse)
        else:
            yield n

    for n in ast.walk(tree):
        if isinstance(n, ast.Compare):
            found |= {o.lineno for x in (n.left, *n.comparators) for o in operands(x) if named(o)}
        elif isinstance(n, ast.keyword) and n.arg == "form":
            found |= {o.lineno for o in operands(n.value) if named(o)}
        elif isinstance(n, ast.Dict) and sum(named(k) for k in n.keys if k) >= 2:
            found |= {k.lineno for k in n.keys if k and named(k)}
        elif isinstance(n, (ast.Tuple, ast.List, ast.Set)) and sum(named(e) for e in n.elts) >= 2:  # a list of forms, bound then compared
            found |= {e.lineno for e in n.elts if named(e)}
    return sorted(found)


@pytest.mark.proves("518:C1")
def test_no_form_is_named_outside_artifact():
    from debussy.artifact import FORMS

    keys = set(FORMS)
    assert len(keys) >= 2, "one form or none: the guard would hold nothing"
    found = {}
    for package in ("domain/debussy", "cli/debussy_cli", "gateway/debussy_gateway"):
        for path in sorted((CORE / package).rglob("*.py")):
            if "domain/debussy/artifact" in path.as_posix():
                continue
            if lines := forms_named_in(path.read_text(), keys):
                found[str(path.relative_to(CORE))] = lines
    named = {f: lines for f, lines in found.items() if f not in FORM_NAMED}
    assert not named, f"a form is named outside Artefact (ask its entry of `FORMS`, a trait, instead of its name): {named}"
    assert set(FORM_NAMED) <= set(found), f"no longer names a form, to remove from FORM_NAMED: {sorted(set(FORM_NAMED) - set(found))}"


@pytest.mark.proves("518:C1")
def test_the_form_guard_bites():
    source = '"""file"""\nif a.form == "link" or b in ("dag", "x"):\n    t = {"captures": 1, "server": 2}\nv = V(form="file" if u else "link")\nw = {"file": kept}\nkind = "server"\n'
    assert forms_named_in(source, {"file", "link", "dag", "captures", "server"}) == [2, 3, 4]
    listed = 'RECIPE_FORMS = ("server", "captures")\nok = form in RECIPE_FORMS\nP = {"file", "link"}\nQ = ["dag"]\n'
    assert forms_named_in(listed, {"file", "link", "dag", "captures", "server"}) == [1, 3]


# ADR 0057: an extension names the core, the core never names an extension, and holds none of its code: it finds them by entry point.
# The extensions are those of `extensions/` (its folders, but the template) and the intents its README gives. A bare word such as « schedule »
# is also an everyday word, so the guard names an extension through what only it would say: its package (`debussy_<name>`, `debussy-<name>`),
# its table or folder (`extensions.<name>`, `extensions/<name>`); and its engine's name is held as a word.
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
    for path in files_of_the_core():
        if path == Path(__file__).resolve():
            continue  # this guard names the engines it holds out
        try:
            text = path.read_text(encoding="utf-8")
        except UnicodeDecodeError:
            continue  # a binary file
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
    store(world.ledger.db)  # a store a test calls, alone on the ledger
    world.ledger.db.execute("SELECT 1")  # a test's own read
    with world.ledger.lock:
        service(world.ledger.db)
        outside(world.ledger, "nothing", lambda: None)  # watched, not called
    outside(world.ledger, "a process", lambda: None)()  # called with the lock released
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
    for node in walked(source):
        if isinstance(node, ast.Import):
            found |= {a.name for a in node.names}
        elif isinstance(node, ast.ImportFrom) and node.module and not node.level:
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


# ═══════════════════════════════════════════════════════════════════════════════════════════════════════════════════════════════
# AN EXTENSION TAKES OF THE CORE ONLY ITS PART (ADR 0057, card 515). An extension is handed the whole `Debussy`, so nothing but a list
# kept it from depending on all of the core. `domain/debussy/interface.json` is that list, as `console/app/interface.json` is the
# console's: the names an extension's package imports of the core (`debussy.session.Tell`, `debussy_gateway.Who`) and the members of the
# `Debussy` it is handed, down to the verb (`debussy.build.Debussy.cards.create`). The file is the one pin: its diff is the decision.
# ═══════════════════════════════════════════════════════════════════════════════════════════════════════════════════════════════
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
    nodes = walked(source)
    inner = {id(n.value) for n in nodes if isinstance(n, ast.Attribute)}
    for n in nodes:
        if isinstance(n, ast.ImportFrom) and n.level == 0 and n.module and n.module.split(".")[0] in ("debussy", "debussy_gateway"):
            taken |= {f"{n.module}.{a.name}" for a in n.names}
        elif isinstance(n, ast.Import):  # `import debussy.card as c`: the module is taken, whatever the alias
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
        for p in files_of_the_core()
        if p.suffix == ".py" and "tests" not in p.relative_to(CORE).parts and not p.name.startswith(("test_", "conftest"))
    ]


def agents_declared_in(source: str) -> list[int]:
    """The lines of `source` that call `Agent(...)` with anything but its id."""
    return [
        n.lineno
        for n in walked(source)
        if isinstance(n, ast.Call) and getattr(n.func, "id", "") == "Agent" and (n.keywords or len(n.args) > 1)
    ]


def test_the_core_declares_no_agent():
    found = []
    for p in code_of_the_core():
        text = p.read_text(encoding="utf-8")
        if p != DOMAIN / "agent" / "identity.py":  # the grammar: it builds an `Agent` from the table of a file the instance wrote
            found += [f"{p.relative_to(CORE)}:{n}: Agent(…)" for n in agents_declared_in(text)]
        found += [f"{p.relative_to(CORE)}: {m.group(0)}" for m in AGENT_NAMES.finditer(text)]
    assert not found, "the core declares an agent (the instance's file does, pulled from a template):\n" + "\n".join(found)


def test_the_agent_guard_bites():
    assert agents_declared_in("Agent('lead', model='opus')\nAgent('lead', 'x')\nAgent('lead')\nAgent(id).over(x)") == [1, 2]
    assert AGENT_NAMES.search("x = core_agent('hr')") and not AGENT_NAMES.search("the core agents")


# Nor does the core migrate the instance's files (ADR 0096, amended by card 456): a change to the form of `agents/`, `boards/`,
# `cast.toml` or `debussy.toml` is a card of the steward, which applies the diff and validates it; the core reads the current form and
# refuses the old one, saying where. The only migrations are the ledger's (`schema.MIGRATIONS`). MIGRATES only shrinks.

MIGRATION = re.compile(r"_?migrate(_\w+)?")
MIGRATES = {
    "domain/debussy/kernel/sqlite.py": "Ledger._migrate, the ledger's migrations (schema.MIGRATIONS)",
}


def migrations_in(source: str) -> list[int]:
    """The lines of `source` that define a `migrate*` function or declare a `migrate*` command."""
    return [
        n.lineno
        for n in walked(source)
        if (isinstance(n, ast.FunctionDef | ast.AsyncFunctionDef) and MIGRATION.fullmatch(n.name))
        or (
            isinstance(n, ast.Call)
            and getattr(n.func, "attr", "") == "command"
            and any(
                isinstance(a, ast.Constant) and isinstance(a.value, str) and a.value.startswith("migrate")
                for a in [*n.args[:1], *(k.value for k in n.keywords if k.arg == "name")]
            )
        )
    ]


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


# Nor does the core tell an agent what to do (ADR 0017 A12, glossary « Pointer »): no string of a brick names a `debussy <noun> <verb>`
# but where it points to read. IN_RUN is the closed list of those the core keeps, by file, and it only shrinks: an instruction is the
# template's, never the core's (card 456). What a refusal says (read
# by whoever was refused) and a docstring are not told to an agent: they are not read.

COMMAND = re.compile(r"\bdebussy (?:assignment|session|agent|board|plan|card|run|instance|test|help)\b(?: [a-z][a-z-]*)?")
REFUSALS = {"refused", "invalid", "not_found", "DomainError"}

IN_RUN = {
    "board/service.py": {
        "debussy board create"
    },  # why a file at the form of an id is left aside, read by the Director in `board list` (ADR 0076)
    "agent/service.py": {"debussy session annotate"},  # a conversation's brief points to how a session retitles itself
    "agent/fiche.py": {"debussy agent show"},  # the fiche ends on the pointer to the rest of the agent
    "agent/learning.py": {"debussy agent show"},  # the learning's brief points to the agent it studies
    "agent/model.py": {"debussy session show"},  # the ending of a delegation points to its session
    "agent/identity.py": {
        "debussy agent documents",
        "debussy help",
    },  # the first message points to the documents the team keeps, one line instead of the list (ticket 420), and to `debussy help` (card 541)
    "board/grammar.py": {"debussy board preset", "debussy run"},  # the grammar of a board's file, pushed: a format, drawn from the code
    "board/prompts.py": {
        "debussy board show",  # where a steward reads its board
        "debussy board check",  # the oracle of the grammar: where a board's file is checked, in `unreadable`
        "debussy test",  # where a handler reads the board's test steps (`TESTING`)
    },
    "instance/extensions.py": {"debussy instance show"},  # where one reads the state of the extensions
    "instance/shortcuts.py": {"debussy instance show"},  # where one reads what the shortcut tables choose
    "instance/upkeep.py": {"debussy instance show"},  # where one reads the instance's definition, as Debussy reads it
    "board/notices.py": {"debussy card show"},  # the notice a stage steward or the archivist is told points to the card (card 410, T2)
    "board/reliefs.py": {
        "debussy card show"
    },  # the handover a relieved steward is told points to the cards it kept (card 410, T4, moved from Card)
    "build.py": {"debussy run output"},  # the end of a detached job points to where its output is read
    "plan/prompts.py": {
        "debussy plan show",
        "debussy card show",
        "debussy card artifact",
    },  # where a plan's recruit reads the plan (card 346); the handoffs a card receives, as pointers (card 424)
    "card/model.py": {"debussy card show"},
    "card/service.py": {"debussy card show"},
    "session/model.py": {"debussy session show"},
}
# A permission is not a message: the verbs no agent runs, handed to Claude Code as tools its agent never has, and never told to it.
PERMISSIONS = {
    "card/model.py": {"debussy card decide"},  # a decision is the Director's (ADR 0065, D6): the whole verb, its options in any order
}


def commands_told_in(source: str) -> set[str]:
    """The `debussy <noun> <verb>` the strings of `source` name, but its docstrings and what its refusals say."""
    tree, *_ = nodes = walked(source)
    docs = {
        id(n.body[0].value)
        for n in nodes
        if isinstance(n, (ast.Module, ast.FunctionDef, ast.ClassDef)) and n.body and isinstance(n.body[0], ast.Expr)
    }
    found: set[str] = set()

    def walk(node: ast.AST) -> None:
        for n in ast.iter_child_nodes(node):
            if isinstance(n, ast.Call) and getattr(n.func, "id", getattr(n.func, "attr", "")) in REFUSALS:
                continue
            if isinstance(n, ast.Constant) and isinstance(n.value, str) and id(n) not in docs:
                found.update(m.group(0) for m in COMMAND.finditer(n.value))
            walk(n)

    walk(tree)
    return found


@pytest.mark.proves("456:C5")
def test_the_core_names_no_command_to_an_agent():
    told = {
        str(p.relative_to(DOMAIN)): found
        for p in sorted(DOMAIN.rglob("*.py"))
        if (found := commands_told_in(p.read_text(encoding="utf-8")))
    }
    kept = {f: IN_RUN.get(f, set()) | PERMISSIONS.get(f, set()) for f in {*IN_RUN, *PERMISSIONS}}
    new = {f: sorted(c - kept.get(f, set())) for f, c in told.items() if c - kept.get(f, set())}
    gone = {f: sorted(c - told.get(f, set())) for f, c in kept.items() if c - told.get(f, set())}
    assert not new, f"the core names a command to an agent (a pointer goes in IN_RUN, an instruction in a template): {new}"
    assert not gone, f"no longer named: remove it from IN_RUN: {gone}"


@pytest.mark.proves("456:C5")
def test_the_command_to_an_agent_guard_bites():
    source = '"""debussy card show in a docstring"""\nx = f"Lance `debussy card state --id 3` puis debussy run"\nraise refused("X", "debussy board show")\n'
    assert commands_told_in(source) == {"debussy card state", "debussy run"}


# The core says handler (ADR 0073). A card's post is its handler: the former word, `orchestrat…`, is kept only where a file proves it is
# refused, a migration or a removed route says it, or in its ordinary sense; each place is named in SAYS_ORCHESTRATOR with its reason. The guard reads core/ and docs/, and the READMEs of
# the instances; it leaves out the ADRs, the dated notes (docs/research/, docs/operating/: what was written then stays as it was) and the
# glossary's _Avoid_ line. Anything else that says it fails: the renaming holds against the branches still in flight.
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
    if path.startswith(TOLD_ELSEWHERE) or path in SAYS_ORCHESTRATOR or not FORMER_WORD.search(text):
        return []
    return [
        f"{path}:{n}: {line.strip()[:120]}"
        for n, line in enumerate(text.splitlines(), 1)
        if FORMER_WORD.search(line) and line != AVOID_LINE and not (path.startswith("core/console/") and PAGE_SENSE.search(line))
    ]


# The core says steward (ADR 0074): the four posts that were the "masters" are stewards. The former word stays where a test proves it is
# refused or a migration and a removed route say it (SAYS_MASTER, each with its reason), and it is the stored id of a
# post's board, `poste-master-<board>`, everywhere (a board's id names its file, its owner `board:<id>` and its rows: it keeps the word it
# was born with, `poste.STORED`). Anything else that says it fails: the renaming holds against the branches still in flight. The ADRs, the
# dated notes and the glossary's _Avoid_ lines are left out, as for the handler. Nothing in the core says `master` in its other senses (a
# git branch, a recording): a foreign use would be named here with its reason, as the others are.
# `the_master_x` and `\nmaster = ` too, not `taskmaster`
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
    if path.startswith(TOLD_ELSEWHERE) or path in SAYS_MASTER or not MASTER_WORD.search(text.replace("\\n", " ")):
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
    # what is allowed: the page's ordinary sense, the Avoid line, the past, and the places that read the former word
    assert the_former_word_in("core/console/layers/card/app/pages/x.vue", "// the page orchestrates, its components present\n") == []
    assert the_former_word_in("docs/GLOSSARY.md", AVOID_LINE + "\n") == []
    assert the_former_word_in("docs/adr/0021-x.md", "the card's orchestrator\n") == []
    assert the_former_word_in("docs/research/x.md", "the card's orchestrator\n") == []
    assert the_former_word_in("docs/operating/x.md", "the card's orchestrator\n") == []
    assert the_former_word_in("core/domain/debussy/card/store.py", "the card orchestrator\n") == []
    assert the_former_word_in("core/domain/debussy/card/model.py", "the card orchestrator\n") != []


def test_the_core_says_steward():
    files = [*files_that_say_handler(), ROOT / "AGENTS.md"]  # AGENTS.md, the contract, says it too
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
    # what is allowed: the stored id of a post's board anywhere, the Avoid lines, the past, the places that read the former forms
    assert the_master_word_in("core/domain/tests/test_x.py", 'board="poste-master-flux"; query="poste-master"; poste.master_of(b)\n') == []
    assert the_master_word_in("core/domain/tests/test_x.py", "SELECT name FROM sqlite_master\n") == []  # SQLite's, not ours
    assert the_master_word_in("core/domain/tests/test_x.py", "def test_a_master_that_wrote():\n") != []  # an identifier says it too
    assert the_master_word_in("core/domain/tests/test_x.py", '"[board]\\nmaster = \\"a\\""\n') != []  # so does a TOML key in a string
    assert the_master_word_in("core/domain/tests/test_x.py", 'board="poste-master-flux", then master\n') != []  # the id is not the word
    assert the_master_word_in("docs/GLOSSARY.md", "_Avoid_: Master (the former word, ADR 0074), supervisor\n") == []
    assert the_master_word_in("core/domain/tests/test_x.py", "_Avoid_: Master\n") != []  # the glossary's alone
    assert the_master_word_in("docs/adr/0042-x.md", "its master\n") == []
    assert the_master_word_in("docs/research/x.md", "its master\n") == []
    assert the_master_word_in("docs/operating/x.md", "its master\n") == []
    assert the_master_word_in("core/domain/debussy/board/store.py", 'the_master = "master"\n') == []
    assert the_master_word_in("core/domain/debussy/card/model.py", "mastery, a grandmaster\n") == []  # not the word


# T4.1 of the workshop (card 224): what crosses the runner's seam names a place by a key, never by a path, so that the machine that runs
# a session may be another than the one that decided it. `summary`, `steps` and `trace` are read at the seat in the stream, not models
# that cross, so they are not walked.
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
    roots = (DOMAIN, CORE / "console", CORE.parent / "extensions")
    sources = {
        str(p.relative_to(CORE.parent if root.name == "extensions" else CORE)): p.read_text(encoding="utf-8")
        for root in roots
        for p in root.rglob("*")
        if p.suffix in {".py", ".ts", ".vue", ".mjs"}
        and "node_modules" not in p.parts
        and ".nuxt" not in p.parts
        and ".output" not in p.parts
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

    assert (
        len(inspect.signature(agent.wire).parameters) == 17
    )  # 15 + `members` (ticket 420): the whole team of an owner, for the documents it keeps; + `guidance` (card 467, T1.2, ADR 0121): a text, no name exported
