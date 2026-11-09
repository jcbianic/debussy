"""The architecture's shape, where a linter cannot see it. The import rules themselves are import-linter's contracts
(`[tool.importlinter]` in core/pyproject.toml, `uv run lint-imports`); this test holds that every brick is whole and under them.

A brick lives in four places (ADR 0014): `domain/debussy/<brick>/` (its package exports `wire`, which `build.py` calls, and its
tables, which `schema.py` lists), `cli/…/<brick>.py`, `gateway/…/<brick>.py`, `console/layers/<brick>/`."""

from __future__ import annotations

import ast
import importlib
import re
import tomllib
from pathlib import Path
from typing import Any

import pytest
from pydantic import BaseModel

from debussy.kernel.views import View

CORE = Path(__file__).resolve().parents[1]
DOMAIN = CORE / "domain" / "debussy"
CLI = CORE / "cli" / "debussy_cli"
GATEWAY = CORE / "gateway" / "debussy_gateway"
CONTRACTS = tomllib.loads((CORE / "pyproject.toml").read_text())["tool"]["importlinter"]["contracts"]


NOT_BRICKS = {"kernel", "instance"}  # what every brick shares; a module, not a brick: no table (the instance, ADR 0015)
MODULES = ["instance"]


def bricks() -> list[str]:
    return sorted(p.name for p in DOMAIN.iterdir() if p.is_dir() and (p / "__init__.py").is_file() and p.name not in NOT_BRICKS)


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
        assert (CLI / f"{brick}.py").is_file(), f"no CLI noun for {brick}"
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
    for brick in [*bricks(), *MODULES]:
        assert ((f"debussy.{brick}.*",), (f"debussy.{brick}",)) in protected, f"{brick}: no contract keeps its files inside it"


def test_every_brick_with_pure_rules_has_them_under_the_purity_contract():
    sources = set(contract("A brick's pure rules")["source_modules"])
    for brick in bricks():
        pure = {f"debussy.{brick}.{n}" for n in ("model", "gates", "tree", "stream") if (DOMAIN / brick / f"{n}.py").is_file()}
        assert pure <= sources, f"{brick}: {sorted(pure - sources)} not under the purity contract"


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


def pages_read(source: str) -> list[int]:
    """The lines of `source` that call `list` on the Session brick (`self._sessions.list(…)`, `sessions.list(…)`)."""
    return [
        n.lineno
        for n in ast.walk(ast.parse(source))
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


# Session is the brick every other one stands on (ADR 0016), and Agent the one right above it (ADR 0025): neither names a brick above
# it, in its code, its SQL, its help, its routes, its screens or its tests. An owner from another brick is an opaque `<kind>:<ref>`;
# the tests use made-up kinds (`ticket:12`).
ABOVE_SESSION = re.compile(r"\b(cards?|cartes?|boards?)\b", re.IGNORECASE)
BELOW_THE_BOARD = ["session", "agent"]


def brick_files(brick: str) -> list[Path]:
    """Every file of a brick, in its four places, with its own tests (the edges' test files test every brick and the composition root
    together: they are not one brick's)."""
    found = [*(DOMAIN / brick).rglob("*.py"), CLI / f"{brick}.py", GATEWAY / f"{brick}.py"]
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
    assert not named, f"{brick} names a brick above it (ADR 0016, 0025):\n" + "\n".join(named)


def test_the_guard_reads_every_file_of_both():
    assert {p.name for p in brick_files("agent")} >= {"model.py", "store.py", "service.py", "test_agents.py", "agent.py"}
    assert {p.name for p in brick_files("session")} >= {"test_sessions.py", "test_session_store.py", "test_agent_runner_contract.py"}


def test_the_guard_bites():
    assert ABOVE_SESSION.search('owner="card:12"') and ABOVE_SESSION.search("une Carte") and ABOVE_SESSION.search("the Board")
    assert not ABOVE_SESSION.search("dashboard, clipboard, cardinal, discard")
