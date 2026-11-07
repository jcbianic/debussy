#!/usr/bin/env python3
"""layers — the layer of Debussy each file belongs to (proposal 2026-10-07-d4,
slice 1 of the series « Moteur adoptable »; docs/operating/instances.md § 1).

core/etc/layers.json v1 is the map: entries {layer, paths, note?}, layer one of
engine | instance | data, each path exact, a folder ending in « / » or an
fnmatch pattern (`*` crosses « / »); the first matching path wins. A file of
`files` in core/etc/modules.json is module:<id> before any layer.

  bin/lib/layers.py classify <path>   its layer (engine, instance, data, module:<id>),
                                      relative to the tree's root; « unclassified », exit 1
  bin/lib/layers.py report            JSON: the tracked files (git ls-files) per layer and
                                      per module, the unclassified ones, and the neutrality
                                      debt: the engine's tracked files naming the product
                                      (PRODUCT_NAME and PRODUCT_REPO of guildery.conf, case
                                      folded), each with its number of such lines
Exit 2: bad usage, an invalid map or modules.json. Read-only. The tree is the
one this file sits in (tree()); no Path global points into it (tests/support.py
tmp_home refuses those).
"""
import fnmatch
import json
import os
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "src"))   # the guildery package (src/)
from guildery.repository.settings import Settings  # noqa: E402

LAYERS = ("engine", "instance", "data")
MAP = "core/etc/layers.json"
MODULES = "core/etc/modules.json"


def tree() -> Path:
    return next((p for p in Path(__file__).resolve().parents if (p / "guildery.conf").is_file()), Path(__file__).resolve().parents[2])


def check(doc) -> list[str]:
    """What makes `doc` not a v1 map; empty when it is one."""
    if not isinstance(doc, dict) or doc.get("v") != 1:
        return ["v is not 1"]
    errs = [f"unknown key {k}" for k in sorted(set(doc) - {"v", "_doc", "layers"})]
    if not isinstance(doc.get("_doc"), str) or not doc["_doc"]:
        errs.append("_doc missing")
    entries = doc.get("layers")
    if not isinstance(entries, list) or not entries:
        return errs + ["layers is not a non-empty list"]
    seen = set()
    for i, e in enumerate(entries):
        at = f"layers[{i}]"
        if not isinstance(e, dict):
            errs.append(f"{at} is not an object")
            continue
        errs += [f"{at}: unknown key {k}" for k in sorted(set(e) - {"layer", "paths", "note"})]
        if e.get("layer") not in LAYERS:
            errs.append(f"{at}: layer {e.get('layer')!r} is not one of {', '.join(LAYERS)}")
        if "note" in e and (not isinstance(e["note"], str) or not e["note"]):
            errs.append(f"{at}: note is not a non-empty string")
        paths = e.get("paths")
        if not isinstance(paths, list) or not paths:
            errs.append(f"{at}: paths is not a non-empty list")
            continue
        for p in paths:
            if not isinstance(p, str) or not p or p.startswith(("/", "./")) or "//" in p:
                errs.append(f"{at}: bad path {p!r}")
            elif p in seen:
                errs.append(f"{at}: {p} listed twice")
            else:
                seen.add(p)
    return errs


def rules(doc) -> list[tuple[str, str]]:
    """(path, layer) of a valid map, in its order."""
    return [(p, e["layer"]) for e in doc["layers"] for p in e["paths"]]


def flag_rules(mods: list) -> list[tuple[str, str]]:
    """(path, "data") of the flags the extensions declare (`contract.turn` = `flag:<FLAG>` in modules.json): operating/<FLAG>. An extension
    carries its flag, the map does not list it."""
    out = []
    for m in mods:
        contract = m.get("contract") if isinstance(m, dict) else None
        turn = contract.get("turn") if isinstance(contract, dict) else None
        if isinstance(turn, str) and turn.startswith("flag:") and turn[5:].strip():
            out.append((f"operating/{turn[5:].strip()}", "data"))
    return out


def load(root: Path) -> list[tuple[str, str]]:
    doc = json.loads((root / MAP).read_text())
    errs = check(doc)
    if errs:
        raise ValueError(f"{MAP}: " + "; ".join(errs))
    try:
        mods = json.loads((root / MODULES).read_text()).get("modules", [])
    except (OSError, ValueError, AttributeError):
        mods = []
    have = {p for p, _ in rules(doc)}
    return rules(doc) + [r for r in flag_rules(mods) if r[0] not in have]


def modules(root: Path) -> tuple[list[str], dict[str, str]]:
    """The module ids of core/etc/modules.json in order, and file → id; none
    without the file."""
    try:
        doc = json.loads((root / MODULES).read_text())
    except FileNotFoundError:
        return [], {}
    ids = [m["id"] for m in doc["modules"]]
    return ids, {f: m["id"] for m in doc["modules"] for f in m.get("files", [])}


def matches(pattern: str, path: str) -> bool:
    if pattern.endswith("/"):
        return path.startswith(pattern)
    if any(c in pattern for c in "*?["):
        return fnmatch.fnmatchcase(path, pattern)
    return path == pattern


def match(path: str, rs: list[tuple[str, str]]) -> tuple[str, str] | None:
    """The (path, layer) rule that wins for `path`, modules aside."""
    return next((r for r in rs if matches(r[0], path)), None)


def classify(path: str, rs: list[tuple[str, str]], mods: dict[str, str]) -> str | None:
    if path in mods:
        return f"module:{mods[path]}"
    r = match(path, rs)
    return r[1] if r else None


def tracked(root: Path) -> list[str]:
    out = subprocess.run(["git", "-C", str(root), "ls-files", "-z"], capture_output=True, text=True, check=True).stdout
    return [f for f in out.split("\0") if f]


def terms(root: Path) -> list[str]:
    """PRODUCT_NAME and PRODUCT_REPO as guildery.conf (and the instance.conf it
    sources) set them for this tree, case folded, the empty ones left out."""
    try:
        settings = Settings.load(root, {**os.environ, "GUILDERY_HOME": str(root)})
    except (OSError, ValueError):
        return []
    return sorted({v.casefold() for v in (settings.get("PRODUCT_NAME"), settings.get("PRODUCT_REPO")) if v})


def naming_lines(file: Path, ts: list[str]) -> int:
    try:
        text = file.read_bytes().decode("utf-8", errors="replace").casefold()
    except OSError:
        return 0
    return sum(1 for line in text.splitlines() if any(t in line for t in ts))


def report(root: Path) -> dict:
    rs = load(root)
    ids, mods = modules(root)
    files = tracked(root)
    per_layer = dict.fromkeys(LAYERS, 0)
    per_module = dict.fromkeys(ids, 0)
    unclassified, engine = [], []
    for f in files:
        c = classify(f, rs, mods)
        if c is None:
            unclassified.append(f)
        elif c.startswith("module:"):
            per_module[c.removeprefix("module:")] += 1
        else:
            per_layer[c] += 1
            if c == "engine":
                engine.append(f)
    ts = terms(root)
    debt = {f: n for f in engine if ts and (n := naming_lines(root / f, ts))}
    by_file = dict(sorted(debt.items(), key=lambda kv: (-kv[1], kv[0])))
    return {"files": len(files), "layers": per_layer, "modules": per_module, "unclassified": unclassified,
            "debt": {"terms": ts, "files": len(by_file), "lines": sum(by_file.values()), "by_file": by_file}}


def main(argv: list[str]) -> int:
    root = tree()
    usage = "usage: bin/lib/layers.py classify <path> | report"
    if argv[:1] == ["report"] and len(argv) == 1:
        try:
            print(json.dumps(report(root), indent=1, ensure_ascii=False))
        except (ValueError, KeyError, TypeError) as e:
            print(f"layers: {e}", file=sys.stderr)
            return 2
        return 0
    if argv[:1] != ["classify"] or len(argv) != 2:
        print(usage, file=sys.stderr)
        return 2
    path = argv[1]
    if os.path.isabs(path):
        try:
            path = Path(path).resolve().relative_to(root).as_posix() + ("/" if path.endswith("/") else "")
        except ValueError:
            print(f"layers: {argv[1]} is outside {root}", file=sys.stderr)
            return 2
    while path.startswith("./"):
        path = path[2:]
    try:
        c = classify(path, load(root), modules(root)[1])
    except (ValueError, KeyError, TypeError) as e:
        print(f"layers: {e}", file=sys.stderr)
        return 2
    print(c or "unclassified")
    return 0 if c else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
