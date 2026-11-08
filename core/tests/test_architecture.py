"""The architecture's shape, where a linter cannot see it. The import rules themselves are import-linter's contracts
(`[tool.importlinter]` in core/pyproject.toml, `uv run lint-imports`); this test holds that every brick is whole and under them.

A brick lives in four places (ADR 0014): `domain/debussy/<brick>/` (its package exports `wire`, which `build.py` calls, and its
tables, which `schema.py` lists), `cli/…/<brick>.py`, `gateway/…/<brick>.py`, `console/layers/<brick>/`."""

from __future__ import annotations

import importlib
import tomllib
from pathlib import Path
from typing import Any

CORE = Path(__file__).resolve().parents[1]
DOMAIN = CORE / "domain" / "debussy"
CLI = CORE / "cli" / "debussy_cli"
GATEWAY = CORE / "gateway" / "debussy_gateway"
CONTRACTS = tomllib.loads((CORE / "pyproject.toml").read_text())["tool"]["importlinter"]["contracts"]


NOT_BRICKS = {"kernel", "instance"}  # what every brick shares; what Debussy does for the instance (ADR 0015): a module, not a brick


def bricks() -> list[str]:
    return sorted(p.name for p in DOMAIN.iterdir() if p.is_dir() and (p / "__init__.py").is_file() and p.name not in NOT_BRICKS)


def files_of(brick: str) -> set[str]:
    return {f"debussy.{brick}.{p.stem}" for p in (DOMAIN / brick).glob("*.py") if p.stem != "__init__"}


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
    assert named == {f"debussy.{b}" for b in bricks()}


def test_outside_a_brick_nothing_reaches_its_files():
    c = contract("Outside a brick (or the instance's module), only its package")
    assert set(c["source_modules"]) == {"debussy_cli", "debussy_gateway", "debussy.build", "debussy.schema"}
    forbidden = set(c["forbidden_modules"])
    for brick in [*bricks(), "instance"]:
        assert files_of(brick) <= forbidden, f"{brick}: {sorted(files_of(brick) - forbidden)} not forbidden outside the brick"


def test_every_brick_with_pure_rules_has_them_under_the_purity_contract():
    sources = set(contract("A brick's pure rules")["source_modules"])
    for brick in bricks():
        pure = {f"debussy.{brick}.{n}" for n in ("model", "gates", "tree") if (DOMAIN / brick / f"{n}.py").is_file()}
        assert pure <= sources, f"{brick}: {sorted(pure - sources)} not under the purity contract"
