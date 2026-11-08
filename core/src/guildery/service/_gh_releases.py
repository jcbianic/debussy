"""_gh_releases: the open PRs and the release branches: the milestone, the issues and the PRs (open, merged, stacked) of each, how far it stands from main, the proofs a PR attaches."""
from __future__ import annotations

import re
from typing import TYPE_CHECKING, Any

from guildery.domain.release_model import PROVISIONAL
from guildery.repository.git import GitError
from guildery.repository.github import GithubError
from guildery.service._gh_common import DONE_FIELDS, _guildery_review, _linked_issues, _names, _tldr

if TYPE_CHECKING:
    from guildery.service._gh_sync import GhSync


OPEN_PRS_QUERY = """
query($q: String!) { search(query: $q, type: ISSUE, first: 100) { nodes { ... on PullRequest {
  number title isDraft mergeable mergeStateStatus baseRefName headRefName headRefOid url additions deletions changedFiles updatedAt createdAt body
  files(first: 100) { nodes { path } }
  milestone { title } labels(first: 20) { nodes { name } }
  closingIssuesReferences(first: 50) { nodes { number } }
  commits(last: 1) { nodes { commit { committedDate
    statusCheckRollup { contexts(first: 30) { nodes {
      ... on CheckRun { name conclusion status }
      ... on StatusContext { context state } } } } } } }
  comments(last: 30) { nodes { body createdAt url } }
} } } }"""
MOVED_KEEP_S = 3600     # a merged PR that release-moves.json files under another branch is read again after an hour
PROOF_LINE = re.compile(r"(?im)^[ \t>*_-]*preuve[*_]*[ \t]*:[ \t]*(.*?)[ \t*_]*$")   # the first `preuve:` line, emphasis and a list marker tolerated
WHY_LINE = re.compile(r"\bwhy\b[*_]*\s*:", re.I)
GRILL_LINE = re.compile(r"[\s>*_-]*Grill\b.*\(Director\)[*_]*\s*:", re.I)
PROBLEM_HEAD = re.compile(r"\s*#+\s*Problem\b", re.I)


def _stacked(br: str, open_prs: list[dict]) -> list[tuple[dict, int | None]]:
    """A branch's open PRs, then those stacked on them (base = the head of a PR already here): [(PR, the PR it stacks on or None)]."""
    stack: dict[str, int | None] = {br: None}
    members: dict[int, tuple[dict, int | None]] = {}
    while more := [p for p in open_prs if p["baseRefName"] in stack and p["number"] not in members]:
        for p in more:
            members[p["number"]] = (p, stack[p["baseRefName"]])
            stack.setdefault(p["headRefName"], p["number"])
    return list(members.values())


def _size_box(body: str) -> str:
    m = re.search(r"(?i)app code[^\n]*", body or "")
    return re.sub(r"[*_`|>]+", "", m.group(0)).strip()[:160] if m else ""


def _issue_reason(body: str | None, comments: list | None = None) -> list[str]:
    """Why an issue is made: its `why:` (or `trace:`) line, its « Grill … (Director) : » lines, the first paragraph under « ## Problem »; without any, the
    last `why:` line of its comments. 4 lines at most, 600 characters in all; [] when none."""
    clean = lambda s: re.sub(r"[*_]+(?=\s*:)", "", re.sub(r"\s+", " ", s), count=1).strip(" \t-*>_")   # noqa: E731
    lines = (body or "").splitlines()
    why = next((ln for ln in lines if re.match(r"[\s>*_-]*(why|trace)\b", ln, re.I) and WHY_LINE.search(ln)), None)
    out = [why] if why else []
    out += [ln for ln in lines if GRILL_LINE.match(ln)]
    at = next((k for k, ln in enumerate(lines) if PROBLEM_HEAD.match(ln)), None)
    if at is not None:
        para: list[str] = []
        for ln in lines[at + 1:]:
            if ln.strip().startswith("#") or not ln.strip() and para:
                break
            para.append(ln)
        out.append(" ".join(para))
    if not out:
        found = [ln for c in comments or [] for ln in (c.get("body") or "").splitlines()
                 if re.match(r"[\s>*_-]*(why|trace)\b", ln, re.I) and WHY_LINE.search(ln)]
        out = found[-1:]
    reason, room = [], 600
    for ln in filter(None, map(clean, out)):
        if len(reason) == 4 or room <= 0:
            break
        reason.append(ln if len(ln) <= room else ln[:room - 1] + "…")
        room -= len(reason[-1])
    return reason


def _version_key(v: str, launched: str = "") -> tuple:
    """The board's order: numbers by their numbers, then the provisional names, by `launched` (ISO), then name."""
    if PROVISIONAL.fullmatch(v):
        return (1, [], launched, v)
    return (0, [int(x) if x.isdigit() else 0 for x in re.split(r"[.\-]", v)], "", "")


def _proof_of(body: str | None, cat: dict) -> dict | None:
    """An issue's `preuve: <id>[, <id>…] [· thèmes …] [· langues …] [· appareils …]` line as {line, types, axes}; {line, bad: True} when an id is not in the
    catalogue or the line is malformed (counted as absent); None without a line."""
    m = PROOF_LINE.search(body or "")
    if not m:
        return None
    line = f"preuve: {m[1].strip()}".strip()[:300]
    bad = {"line": line, "bad": True}
    head, *segs = [s.strip() for s in m[1].split("·")]
    ids = [x.strip().lower() for x in head.split(",")]
    known = {t["id"] for t in cat["types"]}
    if not all(ids) or len(set(ids)) != len(ids) or not set(ids) <= known:
        return bad
    axes: dict[str, list[str]] = {}
    for seg in segs:
        word, _, rest = seg.partition(" ")
        word = word.lower()
        ax = word if word in cat["axes"] else word[:-1] if word.endswith("s") and word[:-1] in cat["axes"] else None
        vals = [v for v in re.split(r"[,\s]+", rest.lower()) if v]
        if not ax or ax in axes or not vals or len(set(vals)) != len(vals) or not set(vals) <= set(cat["axes"][ax]):
            return bad
        axes[ax] = [v for v in cat["axes"][ax] if v in vals]
    return {"line": line, "types": ids, "axes": axes}


def _proof_media(proof: dict | None, cat: dict) -> bool:
    """Whether a readable proof asks for something on screen (a type with axes)."""
    types = {t["id"]: t for t in cat["types"]}
    return bool(proof) and not proof.get("bad") and any(types.get(t, {}).get("axes") for t in proof["types"])


def _proof_merge(proofs: list, cat: dict) -> dict | None:
    """A PR's proof from its issues': the one readable line, or their types and the contexts of those asking for a media together (an axis a line leaves
    out counts at its default); an unreadable line when none reads; None when none has a line."""
    good = [p for p in proofs if p and not p.get("bad")]
    if len(good) <= 1:
        return good[0] if good else next((p for p in proofs if p), None)
    media = [p for p in good if _proof_media(p, cat)]
    axes = {k: [v for v in vs if any(v in p["axes"].get(k, [cat["defaults"][k]]) for p in media)] for k, vs in cat["axes"].items()}
    return {"line": " ; ".join(dict.fromkeys(p["line"] for p in good)),
            "types": list(dict.fromkeys(t for p in good for t in p["types"])),
            "axes": {k: v for k, v in axes.items() if v and v != [cat["defaults"][k]]}}


def _proof_suggest(title: str | None, files: list[str] | None, cat: dict, scope: str = "product") -> list[str]:
    """The catalogue's types for `scope` whose `suggest` holds for this title and these files (None: unknown, an issue's): each criterion read must hold; a
    criterion that cannot be read is skipped, and a hint with none read proposes nothing. Title types: `!type` excludes it, a plain `type` requires one."""
    m = re.match(r"\s*([A-Za-z]+)(?:\([^)]*\))?!?:", title or "")
    kind = m[1].lower() if m else None
    out = []
    for t in cat["types"]:
        s = t.get("suggest")
        if scope not in t["for"] or not s:
            continue
        read = False
        if "title_types" in s:
            read = True
            plain = [x for x in s["title_types"] if not x.startswith("!")]
            if kind and "!" + kind in s["title_types"] or plain and kind not in plain:
                continue
        if files is not None and ("paths" in s or "not_paths" in s):
            read = True
            if not any(f.startswith(tuple(s.get("paths") or [""])) and not any(re.search(r, f) for r in s.get("not_paths", [])) for f in files):
                continue
        if read:
            out.append(t["id"])
    return out


class Releases:
    """The open PRs and the release branches; `o` is the GhSync that owns the state (GitHub, git, store, the moved rows)."""

    def __init__(self, o: "GhSync"):
        self._o = o

    def open_prs(self) -> list[dict]:
        """Open PRs in the shape `_releases` reads. One GraphQL call: `pr list` with commits and comments exceeds GitHub's node limit."""
        data = self._o._github.api("graphql", method="POST", fields={"query": OPEN_PRS_QUERY, "q": f"repo:{self._o._repo} is:pr is:open"})
        out = []
        for n in data["data"]["search"]["nodes"]:
            if not n:
                continue
            commit = (n["commits"]["nodes"] or [{}])[-1].get("commit") or {}
            checks = ((commit.get("statusCheckRollup") or {}).get("contexts") or {}).get("nodes") or []
            out.append(n | {"closingIssuesReferences": n["closingIssuesReferences"]["nodes"],
                            "commits": [{"committedDate": commit["committedDate"]}] if commit else [],
                            "statusCheckRollup": checks, "comments": n["comments"]["nodes"],
                            "labels": n["labels"]["nodes"], "files": (n.get("files") or {}).get("nodes") or []})
        return out

    def graphql(self, fields: str) -> dict:
        owner, name = self._o._repo.split("/", 1)
        query = f'query {{ repository(owner: "{owner}", name: "{name}") {{ {fields} }} }}'
        return self._o._github.api("graphql", method="POST", fields={"query": query}) or {}

    def _foreign_issues(self, nums: set[int]) -> dict[int, dict]:
        """{n: {state, milestone}} for the issues the release's PRs work on that its milestone does not hold (one GraphQL call, aliases)."""
        if not nums:
            return {}
        data = self.graphql(" ".join(f"n{n}: issueOrPullRequest(number: {n}) {{ ... on Issue {{ number state milestone {{ title }} }} }}"
                                      for n in sorted(nums)[:80]))
        out = {}
        for v in ((data or {}).get("data") or {}).get("repository", {}).values():
            if v and v.get("number"):
                out[v["number"]] = {"state": v["state"], "milestone": (v.get("milestone") or {}).get("title", "")}
        return out

    def _release_prs(self, br: str, moves: dict) -> list[dict]:
        """The merged PRs of a branch, newest first, read by their base (never a window of the latest created); release-moves.json files merged PRs whose
        recorded base is another branch: those it files elsewhere are dropped, those it files under `br` are read by number (once an hour; a failed read
        keeps the last row)."""
        prs = [p for p in self._o._github.prs(base=br, state="merged", limit=200, fields=DONE_FIELDS) if moves.get(str(p["number"]), br) == br]
        seen = {p["number"] for p in prs}
        view = DONE_FIELDS + ",state"
        for n in sorted({int(k) for k, b in moves.items() if b == br and str(k).isdigit()} - seen):
            hit = self._o._moved.get(n)
            if not hit or self._o._mono() - hit[0] >= MOVED_KEEP_S:
                try:
                    p = self._o._github.pr(n, view)
                    hit = self._o._moved[n] = (self._o._mono(), p if isinstance(p, dict) and p.get("state") == "MERGED" else None)
                except GithubError:
                    pass
            if hit and hit[1]:
                prs.append(hit[1])
        return sorted(prs, key=lambda p: -p["number"])

    def vs_main(self, br: str, merged_main: Any) -> dict:
        if merged_main:
            return {"error": "branche mergée dans main"}
        try:   # main…branch: commits the branch lacks (to rebase) and brings
            cmp = self._o._github.api(f"repos/{self._o._repo}/compare/main...{br}")
            return {"ahead": cmp.get("ahead_by"), "behind": cmp.get("behind_by"), "status": cmp.get("status")}
        except GithubError as e:
            return {"error": str(e)[:200]}

    def _demo_due(self, p: dict) -> bool:
        """An open PR waits for its demo before « Pour toi » when a media type of the catalogue suggests itself for its title and files."""
        files = [(x or {}).get("path") or "" for x in p.get("files") or []]
        return _proof_media({"types": _proof_suggest(p.get("title"), files, self._o._cat)}, self._o._cat)

    def open_row(self, p: dict, on: int | None) -> dict:
        commits, checks = p.get("commits") or [], p.get("statusCheckRollup") or []
        failing = [c.get("name") or c.get("context") for c in checks
                   if (c.get("conclusion") or c.get("state") or "").upper() in ("FAILURE", "ERROR", "TIMED_OUT")]
        pending = [c for c in checks if (c.get("status") or "").upper() in ("IN_PROGRESS", "QUEUED", "PENDING")]
        return {"number": p["number"], "title": p["title"], "url": p["url"], "draft": p["isDraft"], "sha": p["headRefOid"],
                "head": p["headRefName"], "additions": p["additions"], "deletions": p["deletions"],
                "files": p.get("changedFiles"), "mergeable": p.get("mergeable"), "updated": p["updatedAt"], "created": p["createdAt"],
                "issues": _linked_issues(p), "milestone": (p.get("milestone") or {}).get("title", ""), "labels": _names(p),
                "last_commit": commits[-1]["committedDate"] if commits else None,
                "review": _guildery_review(p.get("comments")), "tldr": _tldr(p.get("body")), "size": _size_box(p.get("body")),
                "ci": "failing" if failing else "pending" if pending else "ok" if checks else "none",
                "ci_failing": failing[:4], "demo_due": self._demo_due(p), "state": "OPEN"} | ({"stacked_on": on} if on else {})

    @staticmethod
    def merged_row(p: dict) -> dict:
        return {"number": p["number"], "title": p["title"], "url": p["url"], "head": p["headRefName"],
                "additions": p["additions"], "deletions": p["deletions"], "merged": p["mergedAt"],
                "merge_sha": (p.get("mergeCommit") or {}).get("oid", ""),
                "issues": _linked_issues(p), "milestone": (p.get("milestone") or {}).get("title", ""),
                "labels": _names(p), "state": "MERGED"}

    def stacked_rows(self, br: str, open_prs: list[dict]) -> list[dict]:
        return [self.open_row(p, on) for p, on in _stacked(br, open_prs)]

    @staticmethod
    def main_prs(to_main: dict | None, merged_main: dict | None) -> dict:
        """A branch's open PR to main and its merge into main, as its entry keeps them."""
        return {"to_main": to_main and {"number": to_main["number"], "url": to_main["url"], "title": to_main["title"],
                                        "draft": to_main["isDraft"], "mergeable": to_main.get("mergeable"),
                                        "merge_state": to_main.get("mergeStateStatus"), "updated": to_main["updatedAt"],
                                        "closes": sorted(i["number"] for i in to_main["closingIssuesReferences"]),
                                        "mentions": sorted({int(n) for n in re.findall(r"#(\d+)", to_main.get("body") or "")}),
                                        "labels": _names(to_main)},
                "merged_main": merged_main and {"number": merged_main["number"], "url": merged_main["url"],
                                                "merged": merged_main["mergedAt"], "commit": (merged_main.get("mergeCommit") or {}).get("oid", "")}}

    def attach_proofs(self, rel: dict) -> None:
        """Each issue's `proof` from its body's `preuve:` line and its `reason` (the body and comments dropped), `proof_suggest` when it has no line,
        and each PR's `proof` inherited from its issues, which then decides an open PR's demo_due."""
        by: dict[int, dict | None] = {}
        for i in rel["issues"]:
            body, comments = i.pop("body", None), i.pop("comments", None)
            reason = _issue_reason(body, comments)
            if reason:
                i["reason"] = reason
            p = by[i["number"]] = _proof_of(body, self._o._cat)
            if p:
                i["proof"] = p
            else:
                i["proof_suggest"] = _proof_suggest(i.get("title"), None, self._o._cat)
        for pr in rel["prs"]:
            p = _proof_merge([by.get(n) for n in pr.get("issues") or []], self._o._cat)
            if p:
                pr["proof"] = p
                if pr["state"] == "OPEN" and not p.get("bad"):
                    pr["demo_due"] = _proof_media(p, self._o._cat)

    def releases(self, open_prs: list[dict]) -> tuple[list[dict], dict]:
        """Open release branches, their milestone issues and PRs (open + merged), how far the branch stands from main, its PR to main, and the milestone of
        the issues its PRs work on outside its own; a release merged into main comes back from its merged PR (GitHub deletes its branch) until `_archive`
        parks it. The auto and deps lots follow the releases. Also the names already taken (a branch or a milestone), for the numbers the natures take."""
        refs = self._o._github.api(f"repos/{self._o._repo}/git/matching-refs/heads/release/")
        heads = {r["ref"].removeprefix("refs/heads/"): (r.get("object") or {}).get("sha", "") for r in refs or []}
        # Only the merges into main (`shipped`): a release's own PRs are read by its branch.
        shipped: dict[str, dict] = {}   # branch -> its merge into main, newest first
        for p in self._o._github.prs(state="merged", limit=120, fields=DONE_FIELDS):
            if p["baseRefName"] == "main" and p["headRefName"].startswith(("release/", "auto/", "deps/")):
                shipped.setdefault(p["headRefName"], p)
        branches = list(heads) + [b for b in shipped if b not in heads and b.startswith("release/")]
        milestones = self._o._github.api(f"repos/{self._o._repo}/milestones?state=all&per_page=100&sort=due_on&direction=desc")
        moves = self._o._store.read("operating/release-moves.json")
        moves = moves.get("prs", {}) if isinstance(moves, dict) and isinstance(moves.get("prs", {}), dict) else {}
        try:   # the heads the ledger and notes checks read; a failed fetch leaves the last one
            if self._o._git is not None:
                self._o._git.fetch("--prune", "main", "+refs/heads/release/*:refs/remotes/origin/release/*")
        except GitError:
            pass
        releases: list[dict] = []
        for br in branches:
            ver = br.removeprefix("release/")
            if self._o._arch.archived(ver):
                continue   # parked: the Archives tab shows it from its record
            to_main = next((p for p in open_prs if p["headRefName"] == br and p["baseRefName"] == "main"), None)
            merged_main = None if to_main else shipped.get(br)
            head = heads.get(br) or (merged_main or {}).get("headRefOid", "")
            ms = next((m for m in milestones or [] if m["title"].lstrip("v") == ver), None)
            issues = self._o._github.issues(milestone=ms["title"], state="all", limit=100,
                                         fields="number,title,state,labels,url,body,comments") if ms else []
            mp = self.main_prs(to_main, merged_main)
            releases.append({"branch": br, "version": ver, "head": head, "milestone": ms and {
                "title": ms["title"], "url": ms["html_url"], "open": ms["open_issues"], "closed": ms["closed_issues"],
                "due": ms.get("due_on"), "created": ms.get("created_at")}, "issues": issues,
                "prs": self.stacked_rows(br, open_prs) + [self.merged_row(p) for p in self._release_prs(br, moves)],
                "vs_main": self.vs_main(br, merged_main), "to_main": mp["to_main"], "merged_main": mp["merged_main"],
                "ship_facts": {} if merged_main or not head else self._o._facts.ship_facts(head, ver)})
            self.attach_proofs(releases[-1])
        held = {i["number"] for r in releases for i in r["issues"]}
        outside = {n for r in releases for p in r["prs"] for n in p["issues"]} - held
        try:
            foreign = self._foreign_issues(outside)
        except GithubError:
            foreign = {}
        for r in releases:
            r["foreign"] = {str(n): foreign[n] for p in r["prs"] for n in p["issues"] if n in foreign}
        # The provisional names after the numbers, the oldest launched first (their milestone's creation).
        releases.sort(key=lambda r: _version_key(r["version"], (r["milestone"] or {}).get("created") or ""))
        releases += self._o._lotsr.lots(open_prs, shipped) + self._o._lotsr.deps(open_prs, shipped)
        taken = {b.removeprefix("release/") for b in branches} | {m["title"].lstrip("v") for m in milestones or []}
        return releases, {"taken": sorted(taken)}
