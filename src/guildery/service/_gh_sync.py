"""_gh_sync: reading GitHub for the releases board, writing the cache the board reads, parking the merged releases.

Private to `ReleaseFlow` (which exposes it as `refresh()` and `pull(..., diff=)`): the console's GitHub loop (`refresh_gh`, `fetch_releases`,
`fetch_lots`, `fetch_deps`, `fetch_roadmap`, `archive`, `pr_diff` of bin/console) as one object on the ports it is given: the `Github` port for
GitHub, a `Git` on the product's checkout for the heads, the notes, the ledger and a PR's diff, the `StateStore` for every file.

One read is: the open PRs (one GraphQL query), the release branches with their milestone, issues and PRs (open, merged, stacked), the auto lots and
the deps lots, the roadmap; the merged ones are parked (`bridge/archives/<v>.release.json`, under the `runtime/archive.lock` flock, so two
processes park a release once), and `runtime/console-gh.json` is rewritten with the others. A failed read keeps the last file and returns the error.
"""
from __future__ import annotations

import json
import re
import threading
import time
import unicodedata
from collections.abc import Callable, Iterable
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
from zoneinfo import ZoneInfo

from guildery.domain.release_model import NUMBER, PROVISIONAL
from guildery.repository.git import Git, GitError
from guildery.repository.github import Github, GithubError
from guildery.repository.settings import Settings
from guildery.repository.state_store import StateStore

PARIS = ZoneInfo("Europe/Paris")
CACHE_FILE = "runtime/console-gh.json"   # the last good read: the board's source, reloaded at start
ARCHIVES = "bridge/archives"
DONE_FIELDS = ("number,title,baseRefName,headRefName,headRefOid,mergeCommit,url,additions,deletions,mergedAt,"
               "closingIssuesReferences,body,milestone,labels")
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
AUTO_BRANCH = re.compile(r"auto/(\d{4}-\d{2}-\d{2}(?:-\d+)?)")
AUTO_VERSION = re.compile(r"auto-\d{4}-\d{2}-\d{2}(?:-\d+)?")
DEPS_BRANCH = re.compile(r"deps/(\d{4}-\d{2})")
DEPENDABOT_HEAD = re.compile(r"dependabot/[^/]+/(frontend|backend)/")   # the lot bin/tick deps_wake takes: frontend and backend only
LOT_KINDS = ("auto", "deps")
NOTES_DIR = "frontend/content/release-notes"
METRICS_LEDGER = "docs/architecture/metrics-history.md"
NATURE_ORDER = ("patch", "minor", "major")
PRIORITY = {"critical": 0, "high": 1, "medium": 2, "low": 3}
MOVED_KEEP_S = 3600     # a merged PR that release-moves.json files under another branch is read again after an hour
DIFF_CTX = {"3": "-U3", "fn": "--function-context", "all": "-U100000"}
DIFF_KEEP = 40          # a sha's diff never changes: cached by (n, sha, ctx), the oldest dropped past this
DIFF_HUNK = re.compile(r"@@ -(\d+)(?:,\d+)? \+(\d+)(?:,\d+)? @@")
PROOF_FOR = ("inklyne", "amélioration", "release", "notes")
PROOF_LINE = re.compile(r"(?im)^[ \t>*_-]*preuve[*_]*[ \t]*:[ \t]*(.*?)[ \t*_]*$")   # the first `preuve:` line, emphasis and a list marker tolerated
WHY_LINE = re.compile(r"\bwhy\b[*_]*\s*:", re.I)
GRILL_LINE = re.compile(r"[\s>*_-]*Grill\b.*\(Director\)[*_]*\s*:", re.I)
PROBLEM_HEAD = re.compile(r"\s*#+\s*Problem\b", re.I)
LETTER = r"[^\W\d_]"
NO_PROOFS = {"version": 1, "axes": {}, "defaults": {}, "types": []}   # no usable operating/proofs.json: nothing is asked for


def _one_line(s: Any, n: int = 160) -> str:
    return re.sub(r"\s+", " ", str(s or "")).strip()[:n]


def _names(p: dict) -> list[str]:
    return [x["name"] for x in p.get("labels") or [] if x.get("name")]


def _ts(s: Any) -> datetime | None:
    try:
        d = datetime.fromisoformat(str(s).replace("Z", "+00:00"))
    except ValueError:
        return None
    return d if d.tzinfo else d.replace(tzinfo=PARIS)


def _linked_issues(p: dict) -> list[int]:
    """Issues a PR works on: closingIssuesReferences (only filled onto the default branch), `Closes #N` in the body, the number at the head of the branch."""
    nums = {i["number"] for i in p.get("closingIssuesReferences") or []}
    nums |= {int(n) for n in re.findall(r"(?i)\b(?:close[sd]?|fix(?:e[sd])?|resolve[sd]?|refs?|part of)\s+#(\d+)", p.get("body") or "")}
    if m := re.match(r"(\d{3,5})-", p.get("headRefName") or ""):
        nums.add(int(m.group(1)))
    return sorted(nums - {p.get("number")})


def _stacked(br: str, open_prs: list[dict]) -> list[tuple[dict, int | None]]:
    """A branch's open PRs, then those stacked on them (base = the head of a PR already here): [(PR, the PR it stacks on or None)]."""
    stack: dict[str, int | None] = {br: None}
    members: dict[int, tuple[dict, int | None]] = {}
    while more := [p for p in open_prs if p["baseRefName"] in stack and p["number"] not in members]:
        for p in more:
            members[p["number"]] = (p, stack[p["baseRefName"]])
            stack.setdefault(p["headRefName"], p["number"])
    return list(members.values())


def _guildery_review(comments: list) -> dict | None:
    revs = [c for c in comments or [] if re.match(r"^\s*#*\s*Guildery review", c.get("body") or "", re.I)]
    if not revs:
        return None
    c = revs[-1]
    body = c.get("body") or ""
    m = re.search(r"^.*verdict.*$", body, re.I | re.M)
    needs_fixes = bool(re.search(r"verdict.*needs fixes", body, re.I))
    base = None if needs_fixes else re.search(r"^.*verdict.*blocked by base.*$", body, re.I | re.M)   # « blocked by base — release/x @ <head>, attend #N »
    wait = re.findall(r"#\d+", base.group(0)) if base else []
    return {"at": c.get("createdAt"), "needs_fixes": needs_fixes, "base_blocked": bool(base), "base_wait": wait[-1] if wait else "",
            "verdict": re.sub(r"[*_`#>]+", "", m.group(0)).strip()[:200] if m else "", "url": c.get("url")}


def _tldr(body: str) -> str:
    m = re.search(r"(?:^|\n)[ \t>*_#]*TL;?DR[*_:\s]*(.+?)(?:\n\s*\n|\n#|$)", body or "", re.I | re.S)
    return re.sub(r"\s+", " ", m.group(1)).strip(" —-:*_")[:400] if m else ""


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


def _number_of(name: str, exact: bool = True) -> tuple[int, int, int] | None:
    m = (NUMBER.fullmatch if exact else NUMBER.match)(str(name or "").strip())
    return tuple(map(int, m.groups())) if m else None   # type: ignore[return-value]


def _version_key(v: str, launched: str = "") -> tuple:
    """The board's order: numbers by their numbers, then the provisional names, by `launched` (ISO), then name."""
    if PROVISIONAL.fullmatch(v):
        return (1, [], launched, v)
    return (0, [int(x) if x.isdigit() else 0 for x in re.split(r"[.\-]", v)], "", "")


def _proofs_check(d: Any) -> dict:
    """`d` if it has the shape operating/proofs.json promises, else ValueError saying what is off."""
    def strs(x, what):
        if not isinstance(x, list) or not x or not all(isinstance(v, str) and v for v in x):
            raise ValueError(f"{what}: a list of strings expected")
    if not isinstance(d, dict) or d.get("version") != 1:
        raise ValueError("version 1 expected")
    axes, dflt = d.get("axes"), d.get("defaults")
    if not isinstance(axes, dict) or not axes:
        raise ValueError("axes: {axis: [values]} expected")
    for k, v in axes.items():
        strs(v, f"axes.{k}")
        if not re.fullmatch(r"\w+", k) or k.endswith("s") or len(set(v)) != len(v) or any(re.search(r"[\s,·]", x) for x in v):
            raise ValueError(f"axes.{k}: a word not ending in s, distinct values without space, comma or ·")
    if not isinstance(dflt, dict) or set(dflt) != set(axes) or any(dflt[k] not in axes[k] for k in axes):
        raise ValueError("defaults: one value of each axis expected")
    if not isinstance(d.get("types"), list) or not d["types"]:
        raise ValueError("types: a list expected")
    seen: set[str] = set()
    for i, t in enumerate(d["types"]):
        if not isinstance(t, dict) or not isinstance(t.get("id"), str) or not re.fullmatch(r"[a-z0-9][a-z0-9-]*", t["id"]) or t["id"] in seen:
            raise ValueError(f"types[{i}]: a new id (a-z, 0-9, -) expected")
        seen.add(t["id"])
        if not all(isinstance(t.get(k), str) and t[k].strip() for k in ("label", "when", "how")) \
                or not all(isinstance(t.get(k), bool) for k in ("axes", "required")):
            raise ValueError(f"types.{t['id']}: label, when, how (text) and axes, required (true or false) expected")
        strs(t.get("for"), f"types.{t['id']}.for")
        if not set(t["for"]) <= set(PROOF_FOR):
            raise ValueError(f"types.{t['id']}.for: among {', '.join(PROOF_FOR)}")
        if "required_kinds" in t:
            strs(t["required_kinds"], f"types.{t['id']}.required_kinds")
        s = t.get("suggest")
        if s is None:
            continue
        if not isinstance(s, dict) or not s or not set(s) <= {"paths", "not_paths", "title_types"}:
            raise ValueError(f"types.{t['id']}.suggest: {{paths, not_paths, title_types}} expected")
        for k, v in s.items():
            strs(v, f"types.{t['id']}.suggest.{k}")
        for r in s.get("not_paths", []):
            try:
                re.compile(r)
            except re.error as e:
                raise ValueError(f"types.{t['id']}.suggest.not_paths: {e}") from None
    return d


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


def _proof_suggest(title: str | None, files: list[str] | None, cat: dict, scope: str = "inklyne") -> list[str]:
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


def _docs_only(paths: list[str]) -> bool:
    """Paths no build or test consumes: scripts/ci-run-status.sh's allowlist (frontend/content ships, so it is not docs)."""
    return bool(paths) and all(p.startswith(("docs/", ".scopes/", ".claude/")) or ("/" not in p and p.endswith(".md")) for p in paths)


def _scan(text: str, lex: dict) -> list[tuple[int, str]]:
    """Every hit of the strict lexicon in `text`: (1-based line, the word as written), between letter boundaries (a hyphen is one)."""
    alts = "|".join(f"(?:{t['pattern']})" for t in lex["terms"])
    rx = re.compile(f"(?<!{LETTER})(?:{alts})(?!{LETTER})", re.IGNORECASE)
    return [(n, m[0]) for n, line in enumerate(unicodedata.normalize("NFC", text).splitlines(), 1) for m in rx.finditer(line)]


def _in_scope(path: str, lex: dict) -> bool:
    glob = lambda prefix: re.compile(re.escape(prefix).replace(r"\*", "[^/]*"))   # noqa: E731
    hit = lambda key: any(glob(p).match(path) for p in lex["scope"].get(key) or [])   # noqa: E731
    return hit("paths") and not hit("exclude")


def _diff_hunks(section: list[str]) -> list[dict]:
    """One file's patch -> its hunks; the lines before the first @@ are its header."""
    hunks: list[dict] = []
    old = new = 0
    for ln in section:
        if ln.startswith("@@"):
            m = DIFF_HUNK.match(ln)
            old, new = (int(m[1]), int(m[2])) if m else (0, 0)
            hunks.append({"header": ln, "lines": []})
        elif hunks and ln[:1] in ("+", "-", " "):
            t = ln[0]
            hunks[-1]["lines"].append({"t": t, "old": old if t != "+" else None, "new": new if t != "-" else None, "text": ln[1:]})
            old += t != "+"
            new += t != "-"
    return hunks   # "\ No newline at end of file" dropped


class GhSync:
    """One reading of GitHub (`refresh`) and the diff of a PR it listed (`diff`). `sessions` lists the session records as `ReleaseFlow._sessions` does
    (a parked release keeps the cost of its sessions), `ci_runs(branch)` the make ci runs of a lot, `departments` the roadmap's columns."""

    def __init__(self, store: StateStore, settings: Settings, github: Github, git: Git | None, *, home: Path | str, repo: str,
                 sessions: Callable[[], list[dict]], ci_runs: Callable[[str], list[dict]], departments: Callable[[], Iterable[str]],
                 wake: Callable[[], None], forget: Callable[[], None], clock: Callable[[], datetime] | None = None,
                 monotonic: Callable[[], float] | None = None):
        self._store, self._settings, self._github, self._git = store, settings, github, git
        self._home, self._repo = Path(home), repo
        self._sessions, self._ci_runs, self._departments, self._wake, self._forget = sessions, ci_runs, departments, wake, forget
        self._clock = clock or (lambda: datetime.now(timezone.utc))
        self._mono = monotonic or time.monotonic
        self._busy = threading.Lock()                                  # the one lock of every GitHub read: a read under way makes the next one mute
        self._moved: dict[int, tuple[float, dict | None]] = {}         # the rows of the PRs release-moves.json files under another branch
        self._diffs: dict[tuple, dict] = {}
        self._cat: dict = NO_PROOFS

    # ------------------------------------------------------------------ the read

    def refresh(self, wait: bool = True) -> str:
        """Read GitHub again, park the releases merged into main, rewrite the cache. The error of the read, "" when it succeeded; `wait` off: a read already
        under way answers "" at once (the loop's own read is not queued behind it), on: it finishes first and this one runs after."""
        if not self._busy.acquire(blocking=wait):
            return ""
        try:
            return self._read()
        finally:
            self._busy.release()
            self._forget()

    def _read(self) -> str:
        before = self._store.read(CACHE_FILE)
        before = before if isinstance(before, dict) else {}
        try:
            self._cat = self._catalogue()
            open_prs = self._open_prs()
            rels, versions = self._releases(open_prs)
            for r in rels:
                if r["merged_main"]:   # merged into main: archived, its post-mortem asked for
                    self._archive(r)
            doc: dict[str, Any] = {"gh": [r for r in rels if not r["merged_main"]], "deps": self._deps_open(open_prs),
                                   "newrel": self._new_release_proposals(versions)}
            try:   # its own failure (label search, rate limit) keeps the last roadmap, not the releases
                doc["roadmap"] = self._roadmap(open_prs)
            except Exception:   # noqa: BLE001
                doc["roadmap"] = before.get("roadmap")
            doc["gh_at"] = self._clock().timestamp()
            self._store.write(CACHE_FILE, doc, indent=None)
        except Exception as e:   # noqa: BLE001  gh down, auth, rate limit, an answer of another shape: keep the last good data
            return (str(e) or type(e).__name__)[:300]
        return ""

    def _catalogue(self) -> dict:
        for doc in (self._store.read("operating/proofs.json"), self._settings.operating("proofs")):
            try:
                return {k: v for k, v in _proofs_check(doc).items() if k != "_doc"}
            except ValueError:
                continue
        return NO_PROOFS

    # ---- GitHub

    def _open_prs(self) -> list[dict]:
        """Open PRs in the shape `_releases` reads. One GraphQL call: `pr list` with commits and comments exceeds GitHub's node limit."""
        data = self._github.api("graphql", method="POST", fields={"query": OPEN_PRS_QUERY, "q": f"repo:{self._repo} is:pr is:open"})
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

    def _graphql(self, fields: str) -> dict:
        owner, name = self._repo.split("/", 1)
        query = f'query {{ repository(owner: "{owner}", name: "{name}") {{ {fields} }} }}'
        return self._github.api("graphql", method="POST", fields={"query": query}) or {}

    def _foreign_issues(self, nums: set[int]) -> dict[int, dict]:
        """{n: {state, milestone}} for the issues the release's PRs work on that its milestone does not hold (one GraphQL call, aliases)."""
        if not nums:
            return {}
        data = self._graphql(" ".join(f"n{n}: issueOrPullRequest(number: {n}) {{ ... on Issue {{ number state milestone {{ title }} }} }}"
                                      for n in sorted(nums)[:80]))
        out = {}
        for v in ((data or {}).get("data") or {}).get("repository", {}).values():
            if v and v.get("number"):
                out[v["number"]] = {"state": v["state"], "milestone": (v.get("milestone") or {}).get("title", "")}
        return out

    def _lot_issues(self, nums: set[int]) -> list[dict]:
        """The issues of a lot as `issue list` gives a release's (number, title, state, labels, url, body, comments): one GraphQL call, aliases."""
        if not nums:
            return []
        data = self._graphql(" ".join(
            f"n{n}: issueOrPullRequest(number: {n}) {{ ... on Issue {{ number title state url body labels(first: 20) {{ nodes {{ name }} }}"
            f" comments(last: 30) {{ nodes {{ body }} }} }} }}" for n in sorted(nums)[:100]))
        out = [{"number": v["number"], "title": v["title"], "state": v["state"], "labels": v["labels"]["nodes"], "url": v["url"],
                "body": v.get("body") or "", "comments": (v.get("comments") or {}).get("nodes") or []}
               for v in ((data.get("data") or {}).get("repository") or {}).values() if v and v.get("number")]
        return sorted(out, key=lambda i: i["number"])

    def _release_prs(self, br: str, moves: dict) -> list[dict]:
        """The merged PRs of a branch, newest first, read by their base (never a window of the latest created); release-moves.json files merged PRs whose
        recorded base is another branch: those it files elsewhere are dropped, those it files under `br` are read by number (once an hour; a failed read
        keeps the last row)."""
        prs = [p for p in self._github.prs(base=br, state="merged", limit=200, fields=DONE_FIELDS) if moves.get(str(p["number"]), br) == br]
        seen = {p["number"] for p in prs}
        view = DONE_FIELDS + ",state"
        for n in sorted({int(k) for k, b in moves.items() if b == br and str(k).isdigit()} - seen):
            hit = self._moved.get(n)
            if not hit or self._mono() - hit[0] >= MOVED_KEEP_S:
                try:
                    p = self._github.pr(n, view)
                    hit = self._moved[n] = (self._mono(), p if isinstance(p, dict) and p.get("state") == "MERGED" else None)
                except GithubError:
                    pass
            if hit and hit[1]:
                prs.append(hit[1])
        return sorted(prs, key=lambda p: -p["number"])

    def _vs_main(self, br: str, merged_main: Any) -> dict:
        if merged_main:
            return {"error": "branche mergée dans main"}
        try:   # main…branch: commits the branch lacks (to rebase) and brings
            cmp = self._github.api(f"repos/{self._repo}/compare/main...{br}")
            return {"ahead": cmp.get("ahead_by"), "behind": cmp.get("behind_by"), "status": cmp.get("status")}
        except GithubError as e:
            return {"error": str(e)[:200]}

    # ---- rows

    def _demo_due(self, p: dict) -> bool:
        """An open PR waits for its demo before « Pour toi » when a media type of the catalogue suggests itself for its title and files."""
        files = [(x or {}).get("path") or "" for x in p.get("files") or []]
        return _proof_media({"types": _proof_suggest(p.get("title"), files, self._cat)}, self._cat)

    def _open_row(self, p: dict, on: int | None) -> dict:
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
    def _merged_row(p: dict) -> dict:
        return {"number": p["number"], "title": p["title"], "url": p["url"], "head": p["headRefName"],
                "additions": p["additions"], "deletions": p["deletions"], "merged": p["mergedAt"],
                "merge_sha": (p.get("mergeCommit") or {}).get("oid", ""),
                "issues": _linked_issues(p), "milestone": (p.get("milestone") or {}).get("title", ""),
                "labels": _names(p), "state": "MERGED"}

    def _stacked_rows(self, br: str, open_prs: list[dict]) -> list[dict]:
        return [self._open_row(p, on) for p, on in _stacked(br, open_prs)]

    @staticmethod
    def _main_prs(to_main: dict | None, merged_main: dict | None) -> dict:
        """A branch's open PR to main and its merge into main, as its entry keeps them."""
        return {"to_main": to_main and {"number": to_main["number"], "url": to_main["url"], "title": to_main["title"],
                                        "draft": to_main["isDraft"], "mergeable": to_main.get("mergeable"),
                                        "merge_state": to_main.get("mergeStateStatus"), "updated": to_main["updatedAt"],
                                        "closes": sorted(i["number"] for i in to_main["closingIssuesReferences"]),
                                        "mentions": sorted({int(n) for n in re.findall(r"#(\d+)", to_main.get("body") or "")}),
                                        "labels": _names(to_main)},
                "merged_main": merged_main and {"number": merged_main["number"], "url": merged_main["url"],
                                                "merged": merged_main["mergedAt"], "commit": (merged_main.get("mergeCommit") or {}).get("oid", "")}}

    def _attach_proofs(self, rel: dict) -> None:
        """Each issue's `proof` from its body's `preuve:` line and its `reason` (the body and comments dropped), `proof_suggest` when it has no line,
        and each PR's `proof` inherited from its issues, which then decides an open PR's demo_due."""
        by: dict[int, dict | None] = {}
        for i in rel["issues"]:
            body, comments = i.pop("body", None), i.pop("comments", None)
            reason = _issue_reason(body, comments)
            if reason:
                i["reason"] = reason
            p = by[i["number"]] = _proof_of(body, self._cat)
            if p:
                i["proof"] = p
            else:
                i["proof_suggest"] = _proof_suggest(i.get("title"), None, self._cat)
        for pr in rel["prs"]:
            p = _proof_merge([by.get(n) for n in pr.get("issues") or []], self._cat)
            if p:
                pr["proof"] = p
                if pr["state"] == "OPEN" and not p.get("bad"):
                    pr["demo_due"] = _proof_media(p, self._cat)

    # ---- the product's checkout

    def _igit(self, *args: str) -> str:
        if self._git is None:
            raise GitError("INKLYNE_DIR n'est pas réglé : pas de dépôt local")
        return self._git.read(*args, strip=False)

    def _lexicon(self) -> dict:
        for doc in (self._store.read("operating/copy-lexicon.json"), self._settings.operating("copy-lexicon")):
            if isinstance(doc, dict):
                return doc
        raise ValueError("operating/copy-lexicon.json : illisible")

    def _ci_run(self, sha: str) -> dict | None:
        """The full `make ci` record of a commit, from whichever worktree of the checkout ran it; a green run on a clean tree wins."""
        found = []
        for line in self._igit("worktree", "list", "--porcelain").splitlines():
            if not line.startswith("worktree "):
                continue
            p = Path(line[9:]) / "logs/ci/runs" / f"{sha}.full"
            if p.is_file():
                rec = dict(x.partition("=")[::2] for x in p.read_text(errors="replace").splitlines() if "=" in x)
                found.append({"result": rec.get("result", ""), "dirty": rec.get("dirty") != "false", "date": rec.get("date", ""),
                              "failed": rec.get("failed", ""), "tree": Path(line[9:]).name})
        return max(found, key=lambda r: (r["result"] == "green" and not r["dirty"], r["date"])) if found else None

    def _ledger_facts(self, head: str) -> dict:
        """The ledger commit at `head`: {commit, only_ledger, row, parent, run}."""
        files = [f for f in self._igit("diff-tree", "--no-commit-id", "--name-only", "-r", head).splitlines() if f]
        patch = self._igit("show", "--format=", head, "--", METRICS_LEDGER)
        parent = self._igit("rev-parse", f"{head}^").strip()
        row = re.search(r"^\+\| (_in preparation_|v\d[\w.\-]*) \|", patch, re.M)
        return {"commit": head, "only_ledger": files == [METRICS_LEDGER], "row": row[1] if row else "", "parent": parent, "run": self._ci_run(parent)}

    def _notes_facts(self, head: str, ver: str) -> dict:
        """The release notes at the head, the commits since their last edit that change more than docs, and the lexicon's hits in the copy it ships."""
        paths = [f"{NOTES_DIR}/v{ver}.md", f"{NOTES_DIR}/v{ver}.en.md"]
        present = set(self._igit("ls-tree", "--name-only", head, "--", *paths).split())
        last = self._igit("log", "-1", "--format=%H", head, "--", *paths).strip()
        after = []
        if last:
            for chunk in self._igit("log", "--reverse", "--format=%x1e%H%x1f%s", "--name-only", f"{last}..{head}").split("\x1e")[1:]:
                line, _, names = chunk.partition("\n")
                sha, _, subj = line.partition("\x1f")
                files = [f for f in names.splitlines() if f.strip()]
                if not files or _docs_only(files):
                    continue
                nums = re.findall(r"\(#(\d+)\)", subj)
                after.append({"sha": sha, "pr": int(nums[-1]) if nums else None, "subject": subj[:140]})
        missing = [p.rsplit("/", 1)[1] for p in paths if p not in present]
        return {"missing": missing, "last": last, "after": after} | self._copy_hits(head, [p for p in paths if p.rsplit("/", 1)[1] not in missing])

    def _copy_hits(self, head: str, notes: list[str]) -> dict:
        """{lexicon: [{file, line, term}]}: the strict lexicon's words in the release's `notes` and in the landings of its scope changed between main and
        the head, read at the head; {lexicon_error} when the list cannot be read."""
        try:
            lex = self._lexicon()
            _scan("", lex)
        except (OSError, ValueError, KeyError, TypeError, re.error) as e:
            return {"lexicon": [], "lexicon_error": f"operating/copy-lexicon.json : {e}"[:200]}
        changed = [f for f in self._igit("diff", "--name-only", "--diff-filter=d", f"origin/main...{head}").splitlines()
                   if _in_scope(f, lex) and not f.startswith(NOTES_DIR + "/")]
        return {"lexicon": [{"file": f, "line": n, "term": w} for f in notes + changed for n, w in _scan(self._igit("show", f"{head}:{f}"), lex)]}

    def _ship_facts(self, head: str, ver: str) -> dict:
        out = {}
        for key, fn in (("ledger", lambda h, v: self._ledger_facts(h)), ("notes", self._notes_facts)):
            try:
                out[key] = fn(head, ver)
            except (RuntimeError, OSError) as e:
                out[key] = {"error": str(e)[:200]}
        return out

    # ---- the releases

    def _archived(self, version: str) -> bool:
        return (self._home / ARCHIVES / f"{version}.release.json").exists()

    def _releases(self, open_prs: list[dict]) -> tuple[list[dict], dict]:
        """Open release branches, their milestone issues and PRs (open + merged), how far the branch stands from main, its PR to main, and the milestone of
        the issues its PRs work on outside its own; a release merged into main comes back from its merged PR (GitHub deletes its branch) until `_archive`
        parks it. The auto and deps lots follow the releases. Also the names already taken (a branch or a milestone), for the numbers the natures take."""
        refs = self._github.api(f"repos/{self._repo}/git/matching-refs/heads/release/")
        heads = {r["ref"].removeprefix("refs/heads/"): (r.get("object") or {}).get("sha", "") for r in refs or []}
        # Only the merges into main (`shipped`): a release's own PRs are read by its branch.
        shipped: dict[str, dict] = {}   # branch -> its merge into main, newest first
        for p in self._github.prs(state="merged", limit=120, fields=DONE_FIELDS):
            if p["baseRefName"] == "main" and p["headRefName"].startswith(("release/", "auto/", "deps/")):
                shipped.setdefault(p["headRefName"], p)
        branches = list(heads) + [b for b in shipped if b not in heads and b.startswith("release/")]
        milestones = self._github.api(f"repos/{self._repo}/milestones?state=all&per_page=100&sort=due_on&direction=desc")
        moves = self._store.read("operating/release-moves.json")
        moves = moves.get("prs", {}) if isinstance(moves, dict) and isinstance(moves.get("prs", {}), dict) else {}
        try:   # the heads the ledger and notes checks read; a failed fetch leaves the last one
            if self._git is not None:
                self._git.fetch("--prune", "main", "+refs/heads/release/*:refs/remotes/origin/release/*")
        except GitError:
            pass
        releases: list[dict] = []
        for br in branches:
            ver = br.removeprefix("release/")
            if self._archived(ver):
                continue   # parked: the Archives tab shows it from its record
            to_main = next((p for p in open_prs if p["headRefName"] == br and p["baseRefName"] == "main"), None)
            merged_main = None if to_main else shipped.get(br)
            head = heads.get(br) or (merged_main or {}).get("headRefOid", "")
            ms = next((m for m in milestones or [] if m["title"].lstrip("v") == ver), None)
            issues = self._github.issues(milestone=ms["title"], state="all", limit=100,
                                         fields="number,title,state,labels,url,body,comments") if ms else []
            mp = self._main_prs(to_main, merged_main)
            releases.append({"branch": br, "version": ver, "head": head, "milestone": ms and {
                "title": ms["title"], "url": ms["html_url"], "open": ms["open_issues"], "closed": ms["closed_issues"],
                "due": ms.get("due_on"), "created": ms.get("created_at")}, "issues": issues,
                "prs": self._stacked_rows(br, open_prs) + [self._merged_row(p) for p in self._release_prs(br, moves)],
                "vs_main": self._vs_main(br, merged_main), "to_main": mp["to_main"], "merged_main": mp["merged_main"],
                "ship_facts": {} if merged_main or not head else self._ship_facts(head, ver)})
            self._attach_proofs(releases[-1])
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
        releases += self._lots(open_prs, shipped) + self._deps(open_prs, shipped)
        taken = {b.removeprefix("release/") for b in branches} | {m["title"].lstrip("v") for m in milestones or []}
        return releases, {"taken": sorted(taken)}

    # ---- the auto lots

    def _lot_key(self, lot: str) -> tuple[str, int]:
        return lot[:10], int(lot[11:] or 1)

    def _lot_closed(self, version: str) -> bool:
        return (self._home / f"runtime/auto-lots/{version}.closed").exists()

    def _lot_marker(self, version: str) -> dict | None:
        """A directed lot's marker {direction, routines, by, at}; None for a default lot. An unreadable marker still makes the lot directed."""
        p = self._home / f"runtime/auto-lots/{version}.json"
        if not p.exists():
            return None
        d = self._store.read(p)
        d = d if isinstance(d, dict) else {}
        ids = d.get("routines") if isinstance(d.get("routines"), list) else []
        return {"direction": d["direction"] if isinstance(d.get("direction"), str) else "",
                "routines": [r for r in ids if isinstance(r, str)], "by": str(d.get("by") or ""), "at": str(d.get("at") or "")}

    def _reset_day(self) -> str | None:
        """The day (Paris) of the coming weekly reset, as bin/tick dates the lots of the week; None while the quota has never been read."""
        usage = self._store.read("runtime/usage.json")
        at = _ts(((usage or {}).get("seven_day") or {}).get("resets_at") or "") if isinstance(usage, dict) else None
        return at.astimezone(PARIS).date().isoformat() if at else None

    def _directed_lots(self, day: str | None) -> dict[str, dict]:
        """The open directed lots of this week (the reset unknown: dated today or later): lot id -> marker."""
        today = self._clock().astimezone(PARIS).date().isoformat()
        out = {}
        for f in (self._home / "runtime/auto-lots").glob("auto-*.json"):
            lid = f.name[5:-5]
            live = (lid[:10] == day if day else lid[:10] >= today) and not self._lot_closed(f"auto-{lid}")
            if AUTO_BRANCH.fullmatch(f"auto/{lid}") and live:
                out[lid] = self._lot_marker(f"auto-{lid}") or {"direction": "", "routines": []}
        return out

    def _routine_runs(self) -> list[dict]:
        out = []
        for line in self._store.read("memory/log/routines.jsonl").splitlines():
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
            for f in (self._home / "runtime/sessions").glob(f"{sid}*.json"):
                rec = self._store.read(f)
                m = AUTO_BRANCH.fullmatch(str((rec or {}).get("release") or "")) if isinstance(rec, dict) else None
                if m:
                    return m[1]
        if run.get("pr") in pr_day:
            return pr_day[run["pr"]]
        day = str(run.get("date"))[:10]
        return next((d for d in days if day <= d[:10]), None)

    def _lots(self, open_prs: list[dict], shipped: dict) -> list[dict]:
        """The open auto/<date>[-<n>] lots, oldest first, and one merged into main until `_archive` parks it. Its merged PRs come from their own list (the
        branch's base), its open ones are stacked as for a release. An open directed lot is listed before its branch is cut (0 PR)."""
        refs = self._github.api(f"repos/{self._repo}/git/matching-refs/heads/auto/")
        heads = {b: (r.get("object") or {}).get("sha", "") for r in refs or [] if AUTO_BRANCH.fullmatch(b := r["ref"].removeprefix("refs/heads/"))}
        ids = {AUTO_BRANCH.fullmatch(b)[1] for b in list(heads) + list(shipped) if AUTO_BRANCH.fullmatch(b)}   # type: ignore[index]
        ids |= set(self._directed_lots(self._reset_day()))
        lots: dict[str, dict] = {}
        for lid in sorted(ids, key=self._lot_key):
            br, v = f"auto/{lid}", f"auto-{lid}"
            if self._archived(v):
                continue
            to_main = next((p for p in open_prs if p["headRefName"] == br and p["baseRefName"] == "main"), None)
            merged_main = None if to_main else shipped.get(br)
            cut = br in heads or merged_main
            merged = self._github.prs(base=br, state="merged", limit=200, fields=DONE_FIELDS) if cut else []
            mark = self._lot_marker(v) or {"direction": "", "routines": []}
            lots[lid] = {"branch": br, "version": v, "kind": "auto", "date": lid[:10],
                         "head": heads.get(br) or (merged_main or {}).get("headRefOid", ""), "milestone": None,
                         "issues": [], "prs": self._stacked_rows(br, open_prs) + [self._merged_row(p) for p in merged or []],
                         "vs_main": self._vs_main(br, merged_main) if cut else {"error": "branche pas encore coupée de main : au premier concert du lot"},
                         **self._main_prs(to_main, merged_main), "ship_facts": {}, "foreign": {}, "runs": [],
                         "direction": mark["direction"], "routines": mark["routines"]}
        archived = {p.name.removesuffix(".release.json") for p in (self._home / ARCHIVES).glob("auto-*.release.json")}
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
            self._attach_proofs(lot)
        return list(lots.values())

    # ---- the deps lots

    @staticmethod
    def _is_dependabot(p: dict) -> bool:
        return p["baseRefName"] == "main" and bool(DEPENDABOT_HEAD.match(p["headRefName"]))

    @staticmethod
    def _withdrawn(body: str) -> list[str]:
        """The items of a deps PR body's « withdrawn » section (each bump kept at its previous version and its issue)."""
        m = re.search(r"^#+[^\n]*(?:withdrawn|retir)[^\n]*\n(.*?)(?=^#|\Z)", body or "", re.I | re.M | re.S)
        return [re.sub(r"\s+", " ", ln.strip()[2:]).strip()[:400] for ln in (m[1] if m else "").splitlines() if ln.strip()[:2] in ("- ", "* ")][:20]

    def _deps(self, open_prs: list[dict], shipped: dict) -> list[dict]:
        """The deps/<YYYY-MM> branches, oldest first, and one merged into main until `_archive` parks it: its PR to main (with its TL;DR and Guildery
        review), the Dependabot PRs open onto main and its make ci runs."""
        refs = self._github.api(f"repos/{self._repo}/git/matching-refs/heads/deps/")
        heads = {b: (r.get("object") or {}).get("sha", "") for r in refs or [] if DEPS_BRANCH.fullmatch(b := r["ref"].removeprefix("refs/heads/"))}
        bot = sorted(filter(self._is_dependabot, open_prs), key=lambda p: p["number"])
        out = []
        for br in sorted(set(heads) | {b for b in shipped if DEPS_BRANCH.fullmatch(b)}):
            v = "deps-" + br[5:]
            if self._archived(v):
                continue
            to_main = next((p for p in open_prs if p["headRefName"] == br and p["baseRefName"] == "main"), None)
            merged_main = None if to_main else shipped.get(br)
            body = (to_main or merged_main or {}).get("body") or ""
            named = {int(n) for n in re.findall(r"(?i)\bremplace\s+#(\d+)", body)}
            mp = self._main_prs(to_main, merged_main)
            if to_main:
                mp["to_main"] |= {"tldr": _tldr(body), "review": _guildery_review(to_main.get("comments"))}
            # a deps PR has no demo: its proof is its make ci
            prs = [self._open_row(to_main, None) | {"demo_due": False}] if to_main else [self._merged_row(merged_main)] if merged_main else []
            out.append({"branch": br, "version": v, "kind": "deps", "month": br[5:],
                        "head": heads.get(br) or (merged_main or {}).get("headRefOid", ""), "milestone": None,
                        "issues": [], "prs": prs, **mp, "vs_main": self._vs_main(br, merged_main),
                        "dependabot": [{"number": p["number"], "title": p["title"], "url": p["url"], "named": p["number"] in named} for p in bot],
                        "withdrawn": self._withdrawn(body), "ci_runs": self._ci_runs(br), "ship_facts": {}, "foreign": {}})
        return out

    def _deps_open(self, open_prs: list[dict]) -> list[dict]:
        """What « Lancer un lot de dépendances » reads: the open PRs labelled `deps` and the Dependabot frontend/backend ones, as `pr list` gives them."""
        return [{"number": p["number"], "title": p["title"], "url": p["url"], "headRefName": p["headRefName"],
                 "baseRefName": p["baseRefName"], "createdAt": p["createdAt"], "labels": [{"name": n} for n in _names(p)]}
                for p in open_prs if "deps" in _names(p) or self._is_dependabot(p)]

    # ---- the rest of the cache

    def _new_release_proposals(self, versions: dict) -> dict:
        """The number each nature would take today, shown beside a provisional release, for information: it is given at the Livraison. A patch follows the
        line of the latest release shipped (the archives, the tags `v*`), after every number of that line taken; a minor and a major follow the highest known."""
        try:
            tags = self._igit("for-each-ref", "--format=%(refname:short)", "refs/tags/v*").split()
        except (GitError, RuntimeError):
            tags = []
        shipped = {t for p in (self._home / ARCHIVES).glob("*.release.json") if (t := _number_of(p.name.removesuffix(".release.json")))}
        shipped |= {t for x in tags if (t := _number_of(x))}
        known = shipped | {t for v in versions["taken"] if (t := _number_of(v, exact=False))}
        top = max(known, default=(0, 0, 0))
        line = max(shipped, default=top)[:2]
        nxt = {"patch": (*line, 1 + max((k[2] for k in known if k[:2] == line), default=0)),
               "minor": (top[0], top[1] + 1, 0), "major": (top[0] + 1, 0, 0)}
        return {"proposals": {n: ".".join(map(str, nxt[n])) for n in NATURE_ORDER}}

    def _roadmap(self, open_prs: list[dict]) -> dict:
        """Per-department roadmap: issues labelled `roadmap` + `dept:<id>` (one call). State is derived: closed = livré, open with an open PR referencing it =
        en cours, else à venir. An issue with two dept:* labels is a double claim."""
        issues = self._github.issues(label="roadmap", state="all", limit=300, search="sort:updated-desc",
                                     fields="number,title,state,labels,milestone,url,closedAt")
        prs_of: dict[int, list[dict]] = {}
        for p in open_prs:
            for n in _linked_issues(p):
                prs_of.setdefault(n, []).append({"number": p["number"], "url": p["url"], "draft": p["isDraft"]})
        out: dict[str, dict] = {d: {"todo": [], "doing": [], "done": []} for d in self._departments()}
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

    # ------------------------------------------------------------------ the park

    def _archive(self, rel: dict) -> None:
        """Park a release merged into main, once: under the runtime/archive.lock flock (also taken by the v1 console), nothing when the record already
        exists (parked by the other process: no `.request` redeposited, no wake). Its post-mortem request first, then its record (written last: it is the
        park mark), which bin/postmortem reads. A lot is parked with no post-mortem request, an auto lot with its runs."""
        v, auto = rel["version"], rel.get("kind") in LOT_KINDS
        with self._store.lock("runtime/archive.lock"):
            if self._archived(v):
                return
            names = lambda x: [lb["name"] if isinstance(lb, dict) else lb for lb in x.get("labels") or []]   # noqa: E731
            rec: dict[str, Any] = {"version": v, "branch": rel["branch"], "archived_at": self._clock().astimezone(PARIS).isoformat(timespec="seconds"),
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
            (self._home / ARCHIVES / f"{v}.failed").unlink(missing_ok=True)
            if not auto:
                self._store.write(f"{ARCHIVES}/{v}.request", "\n")
            self._store.write(f"{ARCHIVES}/{v}.release.json", rec)
        if not auto:
            self._wake()

    def _entry(self, path: str, version: str) -> dict:
        d = self._store.read(path)
        e = ((d or {}).get("releases") or {}).get(version) if isinstance(d, dict) else None
        return e if isinstance(e, dict) else {}

    def _sessions_of(self, rel: dict) -> dict:
        """The recorded sessions that worked on a release: scoped to it, to one of its PRs or issues, or to one of its steps."""
        v = rel["version"]
        nums = {p["number"] for p in rel["prs"]} | {i["number"] for i in rel["issues"]}
        keys = {f"{k}-{n}" for k in ("pr", "issue") for n in nums} | {f"{k}-{v}" for k in ("release", "scope", "grill", "review", "straighten")}
        rows = [s for s in self._sessions()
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

    # ------------------------------------------------------------------ a PR's diff

    def _diff_target(self, n: int) -> dict | None:
        """PR #n in the last GitHub read: the sha and base shown, git's range, the objects it needs in the checkout."""
        doc = self._store.read(CACHE_FILE)
        for rel in (doc.get("gh") or []) if isinstance(doc, dict) else []:
            pr = next((p for p in rel["prs"] if p["number"] == n), None)
            if not pr:
                continue
            if pr["state"] == "MERGED":
                m = pr.get("merge_sha") or ""
                return m and {"sha": m, "base": f"{m}^1", "range": [f"{m}^1", m], "need": [m]} or {}
            on = pr.get("stacked_on")
            base = next((p["sha"] for p in rel["prs"] if p["number"] == on), "") if on \
                else "origin/main" if pr.get("head") == rel["branch"] else f"origin/{rel['branch']}"   # a deps lot's PR is its PR to main
            return base and {"sha": pr["sha"], "base": base, "range": [f"{base}...{pr['sha']}"], "need": [base, pr["sha"]]} or {}
        return None

    def _has(self, *objs: str) -> bool:
        try:
            for o in objs:
                self._igit("cat-file", "-e", f"{o}^{{commit}}")
            return True
        except RuntimeError:
            return False

    def diff(self, n: int, ctx: str) -> dict:
        """PR #n's files and hunks, or {error}: open, its base's tip...its head (stacked, the head of the PR under it); merged, its merge commit against its
        first parent. An object the checkout lacks (a PR pushed from elsewhere): one fetch of pull/<n>/head into FETCH_HEAD, then the same diff."""
        tg = self._diff_target(n)
        if tg is None:
            return {"error": f"PR #{n} absente de la dernière lecture GitHub"}
        if not tg:
            return {"error": f"PR #{n} : ni tête ni commit de merge connus (la prochaine lecture GitHub les apporte)"}
        if self._git is None:
            return {"error": "INKLYNE_DIR n'est pas réglé : pas de dépôt local où lire le diff"}
        key = (n, tg["sha"], ctx)
        if key in self._diffs:
            return self._diffs[key]
        if not self._has(*tg["need"]):
            try:
                self._git.fetch(f"pull/{n}/head")
            except GitError:
                pass
            if not self._has(*tg["need"]):
                return {"error": f"{' ou '.join(o[:12] for o in tg['need'])} absent du dépôt local, même après un fetch de pull/{n}/head"}
        opts = ["diff", "-M", "--no-color", "--no-ext-diff", "--no-textconv"]
        try:
            num = self._igit(*opts, "--numstat", "-z", *tg["range"]).split("\0")
            names = self._igit(*opts, "--name-status", "-z", *tg["range"]).split("\0")
            patch = self._igit(*opts, DIFF_CTX[ctx], *tg["range"])
        except RuntimeError as e:
            return {"error": str(e)[:300]}
        files: list[dict] = []
        i = 0
        while i < len(num) and num[i]:   # "add\tdel\tpath", or "add\tdel\t" then old, new for a rename
            a, d, path = num[i].split("\t", 2)
            prev = None
            if not path:
                prev, path, i = num[i + 1], num[i + 2], i + 2
            files.append({"path": path, "previous": prev, "status": "M", "additions": 0 if a == "-" else int(a),
                          "deletions": 0 if d == "-" else int(d), "binary": a == "-", "hunks": []})
            i += 1
        i = k = 0
        while i < len(names) and names[i] and k < len(files):   # "R100", old, new; else "M", path: in numstat's order
            files[k]["status"] = names[i][:1]
            i += 3 if names[i][:1] in "RC" else 2
            k += 1
        sections: list[list[str]] = []
        cur: list[str] | None = None
        for ln in patch.split("\n"):
            if ln.startswith("diff --git "):
                cur = []
                sections.append(cur)
            elif cur is not None:
                cur.append(ln)
        for f, sec in zip(files, sections):
            f["hunks"] = _diff_hunks(sec)
        out = {"n": n, "sha": tg["sha"], "base": tg["base"], "ctx": ctx, "files": files}
        while len(self._diffs) >= DIFF_KEEP:
            self._diffs.pop(next(iter(self._diffs)))
        self._diffs[key] = out
        return out
