"""graph: the plan's dependencies as a pure graph over intake numbers. An edge `(a, b)` says `a` is blocked by `b`.

A merged intake stands for the one it was merged into (`merged`: number → number it joined, a chain followed to its end): its edges, and
those that point at it, are read between survivors. Pure."""

from __future__ import annotations

from collections.abc import Iterable


def survivor(n: int, merged: dict[int, int]) -> int:
    """The intake `n` stands for: itself, or the end of the chain of merges it started."""
    seen = {n}
    while n in merged and merged[n] not in seen:
        n = merged[n]
        seen.add(n)
    return n


def standing(edges: Iterable[tuple[int, int]], merged: dict[int, int]) -> set[tuple[int, int]]:
    """The edges read between survivors."""
    return {(survivor(a, merged), survivor(b, merged)) for a, b in edges}


def cyclic(edges: Iterable[tuple[int, int]], merged: dict[int, int]) -> bool:
    """Whether the edges, read between survivors, loop back on themselves (an edge from an intake to itself included)."""
    out: dict[int, list[int]] = {}
    for a, b in standing(edges, merged):
        out.setdefault(a, []).append(b)
    done: set[int] = set()
    for start in out:
        if start in done:
            continue
        path = {start}
        stack = [(start, iter(out.get(start, [])))]
        while stack:
            n, it = stack[-1]
            nxt = next(it, None)
            if nxt is None:
                stack.pop()
                path.discard(n)
                done.add(n)
            elif nxt in path:
                return True
            elif nxt not in done:
                path.add(nxt)
                stack.append((nxt, iter(out.get(nxt, []))))
    return False


def blockers_of(edges: Iterable[tuple[int, int]], merged: dict[int, int]) -> dict[int, set[int]]:
    """Who blocks each survivor: the blockers of every intake that stands for it, themselves read as survivors. Never itself."""
    by: dict[int, set[int]] = {}
    for a, b in standing(edges, merged):
        if a != b:
            by.setdefault(a, set()).add(b)
    return by
