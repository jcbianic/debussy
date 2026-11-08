"""`debussy switch improve-where`: where a new improve-* runs, `local` (this machine) or `cloud` (Claude Code's cloud). One setting,
`improve_where` of operating/workers.json (the file's other keys, the pool and the builders' settings, are kept); the sessions
already started stay where they are. Ported from `ImproveCloud.where`; functions only, no state."""
from __future__ import annotations

from pathlib import Path
from typing import Mapping

from guildery.repository.settings import Settings
from guildery.repository.state_store import StateStore

WHERE = ("local", "cloud")


def workers_file(settings: Settings, home: Path) -> Path:
    return Path(settings.get("WORKERS_FILE") or home / "operating/workers.json")


def improve_where(settings: Settings, store: StateStore, home: Path | str, value: str = "") -> str:
    """`improve_where` of operating/workers.json: `cloud` or `local` (a missing file, key or any other value reads local). With
    `value`, it is written and returned. ValueError for a value that is neither."""
    path = workers_file(settings, Path(home))
    doc = store.read(path)
    doc = doc if isinstance(doc, dict) else {}
    if value:
        if value not in WHERE:
            raise ValueError(f"improve_where: local or cloud, not « {value} »")
        doc["improve_where"] = value
        store.write(path, doc)
    return "cloud" if doc.get("improve_where") == "cloud" else "local"


def for_tree(code_root: Path | str, environ: Mapping[str, str] | None, value: str = "") -> str:
    """`improve_where` on the real adapters: guildery.conf of the tree `code_root`, its GUILDERY_HOME the state."""
    settings = Settings.load(code_root, environ)
    state = Path(settings.get("GUILDERY_HOME") or code_root)
    return improve_where(settings, StateStore(state), state, value)
