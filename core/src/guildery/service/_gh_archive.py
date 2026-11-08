"""_gh_archive: parking a release merged into main (`bridge/archives/<v>.release.json`, once, under the archives' lock) with the cost of its sessions."""
from __future__ import annotations

import re
from typing import TYPE_CHECKING, Any

from guildery.service._gh_common import ARCHIVES, PARIS

if TYPE_CHECKING:
    from guildery.service._gh_sync import GhSync


LOT_KINDS = ("auto", "deps")


class Archive:
    """Parking a merged release; `o` is the GhSync that owns the state (store, home, clock)."""

    def __init__(self, o: "GhSync"):
        self._o = o

    def archived(self, version: str) -> bool:
        return (self._o._home / ARCHIVES / f"{version}.release.json").exists()

    def archive(self, rel: dict) -> None:
        """Park a release merged into main, once: under the runtime/archive.lock flock (also taken by the v1 console), nothing when the record already
        exists (parked by the other process: no `.request` redeposited, no wake). Its post-mortem request first, then its record (written last: it is the
        park mark), which bin/postmortem reads. A lot is parked with no post-mortem request, an auto lot with its runs."""
        v, auto = rel["version"], rel.get("kind") in LOT_KINDS
        with self._o._store.lock("runtime/archive.lock"):
            if self.archived(v):
                return
            names = lambda x: [lb["name"] if isinstance(lb, dict) else lb for lb in x.get("labels") or []]   # noqa: E731
            rec: dict[str, Any] = {"version": v, "branch": rel["branch"], "archived_at": self._o._clock().astimezone(PARIS).isoformat(timespec="seconds"),
                                   "note": "", "milestone": rel["milestone"], "merged_main": rel["merged_main"],
                                   "summary": self._entry("operating/release-summaries.json", v).get("text", ""),
                                   "priority": self._entry("operating/release-priorities.json", v).get("text", ""),
                                   "issues": [{"number": i["number"], "title": i["title"], "state": i["state"], "url": i["url"], "labels": names(i)}
                                              for i in rel["issues"]],
                                   "prs": [{k: p.get(k) for k in ("number", "title", "url", "state", "merged", "additions", "deletions", "issues",
                                                                  "milestone", "labels")} for p in rel["prs"]],
                                   "sessions": self._sessions_of(rel)}
            if rel.get("kind") == "deps":
                rec |= {"kind": "deps", "month": rel["month"], "withdrawn": rel.get("withdrawn") or []}
            elif auto:
                rec |= {"kind": "auto", "date": rel["date"], "runs": rel.get("runs") or []}
            else:   # the first of its gates (the gates pass follows the others)
                rec["gates"] = {"merged": rel["merged_main"]["merged"]}
            (self._o._home / ARCHIVES / f"{v}.failed").unlink(missing_ok=True)
            if not auto:
                self._o._store.write(f"{ARCHIVES}/{v}.request", "\n")
            self._o._store.write(f"{ARCHIVES}/{v}.release.json", rec)
        if not auto:
            self._o._wake()

    def _entry(self, path: str, version: str) -> dict:
        d = self._o._store.read(path)
        e = ((d or {}).get("releases") or {}).get(version) if isinstance(d, dict) else None
        return e if isinstance(e, dict) else {}

    def _sessions_of(self, rel: dict) -> dict:
        """The recorded sessions that worked on a release: scoped to it, to one of its PRs or issues, or to one of its steps."""
        v = rel["version"]
        nums = {p["number"] for p in rel["prs"]} | {i["number"] for i in rel["issues"]}
        keys = {f"{k}-{n}" for k in ("pr", "issue") for n in nums} | {f"{k}-{v}" for k in ("release", "scope", "grill", "review", "straighten")}
        rows = [s for s in self._o._sessions()
                if re.sub(r"^(auto|deps)/", r"\1-", str(s["scope"].get("release") or "").removeprefix("release/")).lstrip("v") == v
                or keys & set(s["scope"].get("items") or [])]
        kinds: dict[str, dict] = {}
        for s in rows:
            k = kinds.setdefault(re.sub(rf"-({re.escape(v)}|\d+)$", "", s.get("role") or "?"), {"count": 0, "cost_usd": 0.0})
            k["count"] += 1
            k["cost_usd"] = round(k["cost_usd"] + (s.get("cost_usd") or 0), 2)
        starts = sorted(s["started_at"] for s in rows if s.get("started_at"))
        return {"count": len(rows), "cost_usd": round(sum(s.get("cost_usd") or 0 for s in rows), 2), "by_kind": kinds,
                "first": starts[0] if starts else None, "last": starts[-1] if starts else None}
