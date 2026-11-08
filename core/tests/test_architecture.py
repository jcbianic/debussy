"""The architecture, held by a test: who may import whom. Read from the source (ast), nothing is imported.

    core/domain/src/debussy/     the bricks and their kernel: no CLI, no HTTP, nothing of the edges
      kernel/                    names no brick
      <brick>/model.py, gates.py the pure rules: the standard library and the kernel's pure parts (caller, errors), nothing else
      <brick>/…                  its own files; another brick only through its package (`from debussy.card import Cards`)
      build.py                   the composition root: the only file outside a brick that may reach into its files
    core/cli/, core/gateway/     the edges: a brick only through its package, the kernel freely; never each other
    extensions/*/src/            like an edge: a brick only through its package"""
from __future__ import annotations

import ast
import sys
from pathlib import Path

CORE = Path(__file__).resolve().parents[1]
DOMAIN = CORE / "domain" / "src" / "debussy"
EDGES = {"cli": CORE / "cli" / "src" / "debussy_cli", "gateway": CORE / "gateway" / "src" / "debussy_gateway"}
EXTENSIONS = sorted((CORE.parent / "extensions").glob("*/src"))
PURE = ("model.py", "gates.py")
PURE_KERNEL = {"debussy.kernel.caller", "debussy.kernel.errors"}
EDGE_LIBRARIES = {"typer", "click", "fastapi", "starlette", "uvicorn", "httpx", "debussy_cli", "debussy_gateway"}


def bricks() -> list[str]:
    return sorted(p.name for p in DOMAIN.iterdir() if p.is_dir() and (p / "__init__.py").is_file() and p.name != "kernel")


def imports(path: Path) -> list[str]:
    """Every module a file imports, absolute (`from x import y` gives x and x.y, for y may be a module)."""
    out = []
    for node in ast.walk(ast.parse(path.read_text(), str(path))):
        if isinstance(node, ast.Import):
            out += [a.name for a in node.names]
        elif isinstance(node, ast.ImportFrom) and node.module and node.level == 0:
            out.append(node.module)
            out += [f"{node.module}.{a.name}" for a in node.names]
    return out


def sources(root: Path) -> list[Path]:
    return sorted(p for p in root.rglob("*.py") if "__pycache__" not in p.parts)


def reaches_into(module: str, brick: str) -> bool:
    """`module` is one of the brick's own files, not its package (its interface)."""
    return module.startswith(f"debussy.{brick}.") and module.count(".") >= 2 and _is_file(module)


def _is_file(module: str) -> bool:
    parts = module.split(".")
    return (DOMAIN.parent.joinpath(*parts).with_suffix(".py")).is_file() or DOMAIN.parent.joinpath(*parts).is_dir()


def test_there_is_at_least_the_session_brick():
    assert "session" in bricks()


def test_the_domain_knows_nothing_of_the_edges():
    bad = [(p.relative_to(CORE), m) for p in sources(DOMAIN) for m in imports(p) if m.split(".")[0] in EDGE_LIBRARIES]
    assert bad == []


def test_the_kernel_names_no_brick():
    bad = [(p.relative_to(CORE), m) for p in sources(DOMAIN / "kernel") for m in imports(p)
           if m.startswith("debussy.") and not m.startswith("debussy.kernel")]
    assert bad == []


def test_the_pure_rules_touch_no_file_no_process_no_other_layer():
    allowed_std = set(sys.stdlib_module_names) - {"os", "subprocess", "sqlite3", "socket", "shutil", "signal", "pathlib", "io"}
    bad = []
    for brick in bricks():
        for name in PURE:
            p = DOMAIN / brick / name
            if not p.is_file():
                continue
            for m in imports(p):
                top = m.split(".")[0]
                ok = (top == "__future__" or (top in allowed_std and top != "debussy") or m in PURE_KERNEL
                      or any(m == f"debussy.{brick}.{x[:-3]}" or m.startswith(f"debussy.{brick}.{x[:-3]}.") for x in PURE)
                      or (m.startswith("debussy.kernel.") and m.rsplit(".", 1)[0] in PURE_KERNEL))
                if not ok:
                    bad.append((p.relative_to(CORE), m))
    assert bad == []


def test_a_brick_reaches_another_only_through_its_package():
    bad = []
    for brick in bricks():
        for p in sources(DOMAIN / brick):
            bad += [(p.relative_to(CORE), m) for other in bricks() if other != brick for m in imports(p) if reaches_into(m, other)]
    assert bad == []


def test_the_edges_and_the_extensions_reach_a_brick_only_through_its_package():
    roots = [*EDGES.values(), *EXTENSIONS]
    bad = [(p.relative_to(CORE.parent), m) for root in roots for p in sources(root) for m in imports(p)
           for brick in bricks() if reaches_into(m, brick)]
    assert bad == []


def test_the_cli_and_the_gateway_never_import_each_other():
    bad = [(p.relative_to(CORE), m) for name, root in EDGES.items() for p in sources(root) for m in imports(p)
           if m.split(".")[0] == ("debussy_gateway" if name == "cli" else "debussy_cli")]
    assert bad == []


def test_every_brick_is_wired_served_and_spoken():
    """A brick is whole when the composition root builds it, the gateway mounts its router, the CLI has its noun and the console its layer."""
    build = (DOMAIN / "build.py").read_text()
    for brick in bricks():
        assert f"debussy.{brick}" in build, f"build.py does not wire {brick}"
        assert (EDGES["gateway"] / f"{brick}.py").is_file(), f"no gateway router for {brick}"
        assert (EDGES["cli"] / f"{brick}.py").is_file(), f"no CLI noun for {brick}"
        assert (CORE / "console" / "layers" / brick).is_dir(), f"no console layer for {brick}"


def test_the_rule_catches_a_reach(tmp_path):
    """The checks are not vacuous: a file reaching into a brick's store is seen."""
    p = tmp_path / "x.py"
    p.write_text("from debussy.session.store import SqliteSessionStore\nfrom debussy.session import Sessions\n")
    assert [m for m in imports(p) if reaches_into(m, "session")] == ["debussy.session.store"]
