"""_gh_lots: the auto lots, the deps lots and the roadmap: the issues each lot carries, the run of the day, the Dependabot PRs."""
from __future__ import annotations

import json
import re
from datetime import datetime
from typing import TYPE_CHECKING, Any

from guildery.repository.github import GithubError
from guildery.service._gh_common import ARCHIVES, DONE_FIELDS, _guildery_review, _linked_issues, _names, PARIS, _tldr

if TYPE_CHECKING:
    from guildery.service._gh_sync import GhSync


AUTO_BRANCH = re.compile(r"auto/(\d{4}-\d{2}-\d{2}(?:-\d+)?)")
AUTO_VERSION = re.compile(r"auto-\d{4}-\d{2}-\d{2}(?:-\d+)?")
DEPS_BRANCH = re.compile(r"deps/(\d{4}-\d{2})")
DEPENDABOT_HEAD = re.compile(r"dependabot/[^/]+/(frontend|backend)/")   # the lot bin/tick deps_wake takes: frontend and backend only
PRIORITY = {"critical": 0, "high": 1, "medium": 2, "low": 3}


def _ts(s: Any) -> datetime | None:
    try:
        d = datetime.fromisoformat(str(s).replace("Z", "+00:00"))
    except ValueError:
        return None
    return d if d.tzinfo else d.replace(tzinfo=PARIS)


class Lots:
    """The auto and deps lots and the roadmap; `o` is the GhSync that owns the state (GitHub, store, home)."""

    def __init__(self, o: "GhSync"):
        self._o = o

    def _lot_issues(self, nums: set[int]) -> list[dict]:
        """The issues of a lot as `issue list` gives a release's (number, title, state, labels, url, body, comments): one GraphQL call, aliases."""
        if not nums:
            return []
        data = self._o._rels.graphql(" ".join(
            f"n{n}: issueOrPullRequest(number: {n}) {{ ... on Issue {{ number title state url body labels(first: 20) {{ nodes {{ name }} }}"
            f" comments(last: 30) {{ nodes {{ body }} }} }} }}" for n in sorted(nums)[:100]))
        out = [{"number": v["number"], "title": v["title"], "state": v["state"], "labels": v["labels"]["nodes"], "url": v["url"],
                "body": v.get("body") or "", "comments": (v.get("comments") or {}).get("nodes") or []}
               for v in ((data.get("data") or {}).get("repository") or {}).values() if v and v.get("number")]
        return sorted(out, key=lambda i: i["number"])

    def _lot_key(self, lot: str) -> tuple[str, int]:
        return lot[:10], int(lot[11:] or 1)

    def _lot_closed(self, version: str) -> bool:
        return (self._o._home / f"runtime/auto-lots/{version}.closed").exists()

    def _lot_marker(self, version: str) -> dict | None:
        """A directed lot's marker {direction, routines, by, at}; None for a default lot. An unreadable marker still makes the lot directed."""
        p = self._o._home / f"runtime/auto-lots/{version}.json"
        if not p.exists():
            return None
        d = self._o._store.read(p)
        d = d if isinstance(d, dict) else {}
        ids = d.get("routines") if isinstance(d.get("routines"), list) else []
        return {"direction": d["direction"] if isinstance(d.get("direction"), str) else "",
                "routines": [r for r in ids if isinstance(r, str)], "by": str(d.get("by") or ""), "at": str(d.get("at") or "")}

    def _reset_day(self) -> str | None:
        """The day (Paris) of the coming weekly reset, as bin/tick dates the lots of the week; None while the quota has never been read."""
        usage = self._o._store.read("runtime/usage.json")
        at = _ts(((usage or {}).get("seven_day") or {}).get("resets_at") or "") if isinstance(usage, dict) else None
        return at.astimezone(PARIS).date().isoformat() if at else None

    def _directed_lots(self, day: str | None) -> dict[str, dict]:
        """The open directed lots of this week (the reset unknown: dated today or later): lot id -> marker."""
        today = self._o._clock().astimezone(PARIS).date().isoformat()
        out = {}
        for f in (self._o._home / "runtime/auto-lots").glob("auto-*.json"):
            lid = f.name[5:-5]
            live = (lid[:10] == day if day else lid[:10] >= today) and not self._lot_closed(f"auto-{lid}")
            if AUTO_BRANCH.fullmatch(f"auto/{lid}") and live:
                out[lid] = self._lot_marker(f"auto-{lid}") or {"direction": "", "routines": []}
        return out

    def _routine_runs(self) -> list[dict]:
        out = []
        for line in self._o._store.read("memory/log/routines.jsonl").splitlines():
            try:
                r = json.loads(line)
            except ValueError:
                continue
            if isinstance(r, dict) and r.get("date"):
                out.append(r)
        return out

    def _run_lot(self, run: dict, pr_day: dict, days: list[str]) -> str | None:
        """The lot of one routine run: the auto/<lot> its session was spawned on, else the lot holding its PR, else the first lot dated on or after the run's day."""
        sid = str(run.get("session") or "")
        if re.fullmatch(r"[0-9a-f]{6,36}", sid):
            for f in (self._o._home / "runtime/sessions").glob(f"{sid}*.json"):
                rec = self._o._store.read(f)
                m = AUTO_BRANCH.fullmatch(str((rec or {}).get("release") or "")) if isinstance(rec, dict) else None
                if m:
                    return m[1]
        if run.get("pr") in pr_day:
            return pr_day[run["pr"]]
        day = str(run.get("date"))[:10]
        return next((d for d in days if day <= d[:10]), None)

    def lots(self, open_prs: list[dict], shipped: dict) -> list[dict]:
        """The open auto/<date>[-<n>] lots, oldest first, and one merged into main until `_archive` parks it. Its merged PRs come from their own list (the
        branch's base), its open ones are stacked as for a release. An open directed lot is listed before its branch is cut (0 PR)."""
        refs = self._o._github.api(f"repos/{self._o._repo}/git/matching-refs/heads/auto/")
        heads = {b: (r.get("object") or {}).get("sha", "") for r in refs or [] if AUTO_BRANCH.fullmatch(b := r["ref"].removeprefix("refs/heads/"))}
        ids = {AUTO_BRANCH.fullmatch(b)[1] for b in list(heads) + list(shipped) if AUTO_BRANCH.fullmatch(b)}   # type: ignore[index]
        ids |= set(self._directed_lots(self._reset_day()))
        lots: dict[str, dict] = {}
        for lid in sorted(ids, key=self._lot_key):
            br, v = f"auto/{lid}", f"auto-{lid}"
            if self._o._arch.archived(v):
                continue
            to_main = next((p for p in open_prs if p["headRefName"] == br and p["baseRefName"] == "main"), None)
            merged_main = None if to_main else shipped.get(br)
            cut = br in heads or merged_main
            merged = self._o._github.prs(base=br, state="merged", limit=200, fields=DONE_FIELDS) if cut else []
            mark = self._lot_marker(v) or {"direction": "", "routines": []}
            lots[lid] = {"branch": br, "version": v, "kind": "auto", "date": lid[:10],
                         "head": heads.get(br) or (merged_main or {}).get("headRefOid", ""), "milestone": None,
                         "issues": [], "prs": self._o._rels.stacked_rows(br, open_prs) + [self._o._rels.merged_row(p) for p in merged or []],
                         "vs_main": self._o._rels.vs_main(br, merged_main) if cut else {"error": "branche pas encore coupée de main : au premier concert du lot"},
                         **self._o._rels.main_prs(to_main, merged_main), "ship_facts": {}, "foreign": {}, "runs": [],
                         "direction": mark["direction"], "routines": mark["routines"]}
        archived = {p.name.removesuffix(".release.json") for p in (self._o._home / ARCHIVES).glob("auto-*.release.json")}
        every = sorted(ids | {a[5:] for a in archived if AUTO_VERSION.fullmatch(a)}, key=self._lot_key)
        pr_day = {p["number"]: d for d, lot in lots.items() for p in lot["prs"]}
        for r in self._routine_runs():
            lot = lots.get(self._run_lot(r, pr_day, every))   # type: ignore[arg-type]
            if not lot:
                continue
            pr = next((p for p in lot["prs"] if p["number"] == r.get("pr")), None)
            lot["runs"].append({"at": r["date"], "routine": str(r.get("routine") or ""), "target": str(r.get("target") or ""),
                                "issue": r.get("issue"), "pr": r.get("pr"), "session": str(r.get("session") or ""),
                                "note": str(r.get("note") or ""),
                                "state": "none" if not r.get("pr") else pr["state"].lower() if pr else "closed"})
        for lot in lots.values():
            lot["runs"].sort(key=lambda r: str(_ts(r["at"]) or r["at"]))
            nums = {n for p in lot["prs"] for n in p["issues"]} | {r["issue"] for r in lot["runs"] if isinstance(r["issue"], int)}
            try:
                lot["issues"] = self._lot_issues(nums)
            except GithubError:
                lot["issues"] = []
            self._o._rels.attach_proofs(lot)
        return list(lots.values())

    @staticmethod
    def _is_dependabot(p: dict) -> bool:
        return p["baseRefName"] == "main" and bool(DEPENDABOT_HEAD.match(p["headRefName"]))

    @staticmethod
    def _withdrawn(body: str) -> list[str]:
        """The items of a deps PR body's « withdrawn » section (each bump kept at its previous version and its issue)."""
        m = re.search(r"^#+[^\n]*(?:withdrawn|retir)[^\n]*\n(.*?)(?=^#|\Z)", body or "", re.I | re.M | re.S)
        return [re.sub(r"\s+", " ", ln.strip()[2:]).strip()[:400] for ln in (m[1] if m else "").splitlines() if ln.strip()[:2] in ("- ", "* ")][:20]

    def deps(self, open_prs: list[dict], shipped: dict) -> list[dict]:
        """The deps/<YYYY-MM> branches, oldest first, and one merged into main until `_archive` parks it: its PR to main (with its TL;DR and Guildery
        review), the Dependabot PRs open onto main and its make ci runs."""
        refs = self._o._github.api(f"repos/{self._o._repo}/git/matching-refs/heads/deps/")
        heads = {b: (r.get("object") or {}).get("sha", "") for r in refs or [] if DEPS_BRANCH.fullmatch(b := r["ref"].removeprefix("refs/heads/"))}
        bot = sorted(filter(self._is_dependabot, open_prs), key=lambda p: p["number"])
        out = []
        for br in sorted(set(heads) | {b for b in shipped if DEPS_BRANCH.fullmatch(b)}):
            v = "deps-" + br[5:]
            if self._o._arch.archived(v):
                continue
            to_main = next((p for p in open_prs if p["headRefName"] == br and p["baseRefName"] == "main"), None)
            merged_main = None if to_main else shipped.get(br)
            body = (to_main or merged_main or {}).get("body") or ""
            named = {int(n) for n in re.findall(r"(?i)\bremplace\s+#(\d+)", body)}
            mp = self._o._rels.main_prs(to_main, merged_main)
            if to_main:
                mp["to_main"] |= {"tldr": _tldr(body), "review": _guildery_review(to_main.get("comments"))}
            # a deps PR has no demo: its proof is its make ci
            prs = [self._o._rels.open_row(to_main, None) | {"demo_due": False}] if to_main else [self._o._rels.merged_row(merged_main)] if merged_main else []
            out.append({"branch": br, "version": v, "kind": "deps", "month": br[5:],
                        "head": heads.get(br) or (merged_main or {}).get("headRefOid", ""), "milestone": None,
                        "issues": [], "prs": prs, **mp, "vs_main": self._o._rels.vs_main(br, merged_main),
                        "dependabot": [{"number": p["number"], "title": p["title"], "url": p["url"], "named": p["number"] in named} for p in bot],
                        "withdrawn": self._withdrawn(body), "ci_runs": self._o._ci_runs(br), "ship_facts": {}, "foreign": {}})
        return out

    def deps_open(self, open_prs: list[dict]) -> list[dict]:
        """What « Lancer un lot de dépendances » reads: the open PRs labelled `deps` and the Dependabot frontend/backend ones, as `pr list` gives them."""
        return [{"number": p["number"], "title": p["title"], "url": p["url"], "headRefName": p["headRefName"],
                 "baseRefName": p["baseRefName"], "createdAt": p["createdAt"], "labels": [{"name": n} for n in _names(p)]}
                for p in open_prs if "deps" in _names(p) or self._is_dependabot(p)]

    def roadmap(self, open_prs: list[dict]) -> dict:
        """Per-department roadmap: issues labelled `roadmap` + `dept:<id>` (one call). State is derived: closed = livré, open with an open PR referencing it =
        en cours, else à venir. An issue with two dept:* labels is a double claim."""
        issues = self._o._github.issues(label="roadmap", state="all", limit=300, search="sort:updated-desc",
                                     fields="number,title,state,labels,milestone,url,closedAt")
        prs_of: dict[int, list[dict]] = {}
        for p in open_prs:
            for n in _linked_issues(p):
                prs_of.setdefault(n, []).append({"number": p["number"], "url": p["url"], "draft": p["isDraft"]})
        out: dict[str, dict] = {d: {"todo": [], "doing": [], "done": []} for d in self._o._departments()}
        doubles = []
        for i in issues or []:
            names = [x["name"] for x in i.get("labels") or []]
            depts = sorted(n[5:] for n in names if n.startswith("dept:"))
            prio = next((n[9:] for n in names if n.startswith("priority:")), "")
            item = {"number": i["number"], "title": i["title"], "url": i["url"], "priority": prio,
                    "milestone": (i.get("milestone") or {}).get("title", ""), "closed": i.get("closedAt"),
                    "prs": prs_of.get(i["number"], []), "depts": depts}
            state = "done" if i["state"] == "CLOSED" else "doing" if item["prs"] else "todo"
            if len(depts) > 1 and state != "done":
                doubles.append(item)
            for d in depts:
                out.setdefault(d, {"todo": [], "doing": [], "done": []})[state].append(item)
        for r in out.values():
            r["todo"].sort(key=lambda x: (PRIORITY.get(x["priority"], 9), x["number"]))
            r["done"] = sorted(r["done"], key=lambda x: x["closed"] or "", reverse=True)[:10]
        return {"depts": out, "doubles": doubles}
