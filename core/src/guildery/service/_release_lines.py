"""_release_lines: the production lines (a release's own switch): the reading of `operating/release-priorities.json` and the `line-set` command."""
from __future__ import annotations

from datetime import datetime, timezone
from typing import TYPE_CHECKING

from guildery.service._release_common import _conflict, _invalid, LOT_KINDS, PARIS

if TYPE_CHECKING:
    from guildery.service.release_flow import ReleaseFlow


class ProdLines:
    """The production lines; `o` is the ReleaseFlow that owns the state."""

    def __init__(self, o: "ReleaseFlow"):
        self._o = o

    def read(self) -> list[dict]:
        """The production line of each open release or lot, `release:<version>`: {line, label, enabled, since, text}; a line is stopped by
        its flag operating/RELEASE_OFF/<version> (`since`: the flag's time, UTC; `text`: its first line, the motive)."""
        out = []
        for version, kind in self._open_versions().items():
            flag = self._o._home / "operating/RELEASE_OFF" / version
            try:
                since = datetime.fromtimestamp(flag.stat().st_mtime, timezone.utc).isoformat()
            except OSError:
                since = None
            text = (self._o._store.read(flag).strip().splitlines() or [""])[0][:300] if since else ""
            out.append({"line": f"release:{version}", "label": f"{'Lot' if kind in LOT_KINDS else 'Release'} {version}", "enabled": since is None,
                        "since": since, "text": text or None})
        return out

    def _open_versions(self) -> dict[str, str]:
        """The open releases and lots of the GitHub cache (not yet merged into main) -> their kind: `release`, `auto` or `deps`."""
        d = self._o._store.read("runtime/console-gh.json")
        return {r["version"]: r.get("kind") or "release" for r in (d.get("gh") if isinstance(d, dict) else None) or []
                if isinstance(r, dict) and isinstance(r.get("version"), str)}

    def line_set(self, raw: dict) -> dict:
        """Stop or restart a release's line (`release:<version>` of an open release or lot): the flag operating/RELEASE_OFF/<version>.
        No session of it starts, no step, no Livraison gesture, no prefetch while it is set; its conversations go on."""
        self._o._cmds.only(raw, ("line", "enabled"))
        line, on = raw.get("line"), raw.get("enabled")
        version = line[len("release:"):] if isinstance(line, str) and line.startswith("release:") else None
        if version is None or version not in self._open_versions():
            raise _invalid("line : improve ou release:<version ouverte>", "line")
        if not isinstance(on, bool):
            raise _invalid("enabled : true ou false", "enabled")
        flag = self._o._home / "operating/RELEASE_OFF" / version
        with self._o._lock:
            if (not flag.exists()) == on:
                raise _conflict(f"la release {version} tourne déjà" if on else f"la release {version} est déjà en pause")
            try:
                if on:
                    flag.unlink(missing_ok=True)
                else:
                    self._o._store.write(flag, f"release {version} en pause par le Director via la console "
                                      f"{self._o._clock().astimezone(PARIS).isoformat(timespec='seconds')}\n")
            except OSError as e:
                raise self._o._cmds.unavailable(e)
        return {"task": line}
