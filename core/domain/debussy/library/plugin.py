"""plugin: what a Claude Code plugin says of itself and what it brings (card 427; the format is Claude Code's, read here as `SKILL.md` is, ADR 0090 D4).
A plugin is a folder with `.claude-plugin/plugin.json`; the library pins it whole and never copies or translates it. This adapter reads its
manifest and its folders so that the catalogue says what the Director lets run, before any install.

    MANIFEST                    the file that makes a folder a plugin, relative to it
    manifest(text)              the name a manifest gives (a skill's rule for a name); INVALID (BAD_PLUGIN) when it does not read; `debussy` is refused
    brings(folder)              what the folder brings, `{skills, hooks, agents, commands, servers, others}`, only the non-zero ones: the default
                                folders and the paths the manifest gives, each counted once; a hook is counted by handler"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from debussy.kernel.errors import invalid
from debussy.library.skill import SKILL, checked_skill

MANIFEST = ".claude-plugin/plugin.json"
RESERVED = "debussy"  # the plugin Debussy assembles for every session
ORDER = ("skills", "hooks", "agents", "commands", "servers", "others")
OTHERS = ("lspServers", "outputStyles", "monitors")  # components of the manifest this version does not read, counted so that nothing hides


def manifest(text: str) -> str:
    """The name a plugin's manifest gives. INVALID (BAD_PLUGIN) when it is no JSON object with a `name`, or names a plugin of no rule;
    the name `debussy` is the session's own plugin and is refused."""
    try:
        data = json.loads(text)
    except ValueError as e:
        raise invalid("BAD_PLUGIN", f"{MANIFEST} ne se lit pas : {e}") from None
    name = data.get("name") if isinstance(data, dict) else None
    if not isinstance(name, str):
        raise invalid("BAD_PLUGIN", f"{MANIFEST} doit être un objet JSON avec un « name »")
    if name == RESERVED:
        raise invalid(
            "BAD_PLUGIN", f"« {RESERVED} » est le plugin que Debussy assemble pour chaque session : un autre nom, s'il vous plaît"
        )
    return checked_skill(name)


def description(text: str) -> str:
    try:
        data = json.loads(text)
    except ValueError:
        return ""
    value = data.get("description") if isinstance(data, dict) else None
    return value if isinstance(value, str) else ""


def brings(folder: Path) -> dict[str, int]:
    try:
        data = json.loads((folder / MANIFEST).read_text(errors="replace"))
    except OSError, ValueError:
        data = {}
    given = data if isinstance(data, dict) else {}
    found = {
        "skills": _skills(folder, given.get("skills")),
        "hooks": _hooks(folder, given.get("hooks")),
        "agents": len(_files(folder, "agents", given.get("agents"))),
        "commands": len(_files(folder, "commands", given.get("commands"))),
        "servers": _servers(folder, given.get("mcpServers")),
        "others": _others(folder, given),
    }
    return {k: found[k] for k in ORDER if found[k]}


def _paths(value: Any) -> list[str]:
    return [value] if isinstance(value, str) else [v for v in value if isinstance(v, str)] if isinstance(value, list) else []


def _inside(folder: Path, rel: str) -> Path | None:
    """`rel` under `folder`, links followed, when it stays inside it."""
    path = (folder / rel).resolve()
    return path if path.is_relative_to(folder.resolve()) else None


def _skills(folder: Path, given: Any) -> int:
    found: set[Path] = set()
    for rel in ["skills", *_paths(given)]:
        root = _inside(folder, rel)
        if root is None or not root.is_dir():
            continue
        found.update([root] if (root / SKILL).is_file() else [d for d in root.iterdir() if (d / SKILL).is_file()])
    return len(found)


def _files(folder: Path, default: str, given: Any) -> set[Path]:
    found: set[Path] = set()
    for rel in [default, *_paths(given)]:
        path = _inside(folder, rel)
        if path is None:
            continue
        if path.is_file() and path.suffix == ".md":
            found.add(path)
        elif path.is_dir():
            found.update(p for p in path.rglob("*.md") if p.is_file())
    return found


def _json(folder: Path, rel: str) -> Any:
    path = _inside(folder, rel)
    try:
        return json.loads(path.read_text(errors="replace")) if path is not None and path.is_file() else None
    except OSError, ValueError:
        return None


def _hooks(folder: Path, given: Any) -> int:
    sources = [_json(folder, "hooks/hooks.json")]
    for g in given if isinstance(given, list) else [given]:
        sources.append(_json(folder, g) if isinstance(g, str) else g)
    seen: list[Any] = []
    count = 0
    for data in sources:
        if not isinstance(data, dict) or data in seen:  # the default file named again by the manifest counts once
            continue
        seen.append(data)
        events = data.get("hooks", data)
        for entries in events.values() if isinstance(events, dict) else []:
            for entry in entries if isinstance(entries, list) else []:
                handlers = entry.get("hooks") if isinstance(entry, dict) else None
                count += len(handlers) if isinstance(handlers, list) else 0
    return count


def _servers(folder: Path, given: Any) -> int:
    names: set[str] = set()
    sources = [_json(folder, ".mcp.json")]
    for g in given if isinstance(given, list) else [given]:
        sources.append(_json(folder, g) if isinstance(g, str) else g)
    for data in sources:
        if isinstance(data, dict):
            servers = data.get("mcpServers", data)
            names.update(servers if isinstance(servers, dict) else [])
    return len(names)


def _others(folder: Path, given: dict[str, Any]) -> int:
    count = 0
    for key in OTHERS:
        value = given.get(key)
        count += len(value) if isinstance(value, (dict, list)) else 1 if value else 0
    return count + (1 if (folder / ".lsp.json").is_file() else 0) + (1 if (folder / "output-styles").is_dir() else 0)
