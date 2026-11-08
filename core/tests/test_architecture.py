"""The architecture's shape, where a linter cannot see it. The import rules themselves are import-linter's contracts
(`[tool.importlinter]` in core/pyproject.toml, `uv run lint-imports`); this test holds that every brick is whole and under them.

A brick lives in four places (ADR 0014): `domain/src/debussy/<brick>/` wired by `build.py`, its tables in `schema.py`, `cli/…/<brick>.py`, `gateway/…/<brick>.py`,
`console/layers/<brick>/`."""

from __future__ import annotations

import tomllib
from pathlib import Path

CORE = Path(__file__).resolve().parents[1]
DOMAIN = CORE / "domain" / "src" / "debussy"
CLI = CORE / "cli" / "src" / "debussy_cli"
GATEWAY = CORE / "gateway" / "src" / "debussy_gateway"
CONTRACTS = tomllib.loads((CORE / "pyproject.toml").read_text())["tool"]["importlinter"]["contracts"]


def bricks() -> list[str]:
    return sorted(p.name for p in DOMAIN.iterdir() if p.is_dir() and (p / "__init__.py").is_file() and p.name != "kernel")


def files_of(brick: str) -> set[str]:
    return {f"debussy.{brick}.{p.stem}" for p in (DOMAIN / brick).glob("*.py") if p.stem != "__init__"}


def contract(name_starts: str) -> dict:
    [c] = [c for c in CONTRACTS if c["name"].startswith(name_starts)]
    return c


def test_there_is_at_least_the_session_brick():
    assert "session" in bricks()


def test_every_brick_is_wired_served_spoken_and_shown():
    build, schema = (DOMAIN / "build.py").read_text(), (DOMAIN / "schema.py").read_text()
    for brick in bricks():
        assert f"debussy.{brick}" in build, f"build.py does not wire {brick}"
        assert f"debussy.{brick}" in schema, f"schema.py has no migration of {brick}"
        assert (GATEWAY / f"{brick}.py").is_file(), f"no gateway router for {brick}"
        assert (CLI / f"{brick}.py").is_file(), f"no CLI noun for {brick}"
        assert (CORE / "console" / "layers" / brick).is_dir(), f"no console layer for {brick}"


def test_every_brick_is_a_layer_between_the_schema_and_the_kernel():
    layers = contract("Layers of the domain")["layers"]
    assert layers[:2] == ["debussy.build", "debussy.schema"] and layers[-1] == "debussy.kernel"
    named = {m.strip() for layer in layers[2:-1] for m in layer.split("|")}
    assert named == {f"debussy.{b}" for b in bricks()}


def test_the_edges_may_not_reach_any_file_of_any_brick():
    forbidden = set(contract("The edges reach a brick only")["forbidden_modules"])
    for brick in bricks():
        assert files_of(brick) <= forbidden, f"{brick}: {sorted(files_of(brick) - forbidden)} not forbidden to the edges"


def test_every_brick_with_pure_rules_has_them_under_the_purity_contract():
    sources = set(contract("A brick's pure rules")["source_modules"])
    for brick in bricks():
        pure = {f"debussy.{brick}.{n}" for n in ("model", "gates", "tree") if (DOMAIN / brick / f"{n}.py").is_file()}
        assert pure <= sources, f"{brick}: {sorted(pure - sources)} not under the purity contract"
