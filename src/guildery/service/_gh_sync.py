"""_gh_sync: reading GitHub for the releases board, writing the cache the board reads, parking the merged releases.

Private to `ReleaseFlow` (which exposes it as `refresh()` and `pull(..., diff=)`): the console's GitHub loop (`refresh_gh`, `fetch_releases`,
`fetch_lots`, `fetch_deps`, `fetch_roadmap`, `archive`, `pr_diff` of bin/console) as one object on the ports it is given: the `Github` port for
GitHub, a `Git` on the product's checkout for the heads, the notes, the ledger and a PR's diff, the `StateStore` for every file.

One read is: the open PRs (one GraphQL query), the release branches with their milestone, issues and PRs (open, merged, stacked), the auto lots and
the deps lots, the roadmap; the merged ones are parked (`bridge/archives/<v>.release.json`, under the `runtime/archive.lock` flock, so two
processes park a release once), and `runtime/console-gh.json` is rewritten with the others. A failed read keeps the last file and returns the error.

`GhSync` keeps the read itself (`refresh`, `_read`, the proofs catalogue) and the hooks the tests replace (`_releases`, `_open_prs`, `_deps_open`,
`_roadmap`, `_new_release_proposals`, `_archive`, `diff`); the work is in private parts that hold it as their owner (`self._o`): `_gh_releases` (open PRs and
release branches), `_gh_lots` (auto and deps lots, roadmap), `_gh_facts` (heads, ledger, notes, proposals), `_gh_archive` (parking a merged
release), `_gh_diff` (a PR's patch); `_gh_common` holds what they share.
"""
from __future__ import annotations

import re
import threading
import time
from collections.abc import Callable, Iterable
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from guildery.repository.git import Git
from guildery.repository.github import Github
from guildery.repository.settings import Settings
from guildery.repository.state_store import StateStore
from guildery.service._gh_archive import Archive
from guildery.service._gh_common import CACHE_FILE
from guildery.service._gh_diff import Diff
from guildery.service._gh_facts import Facts
from guildery.service._gh_lots import Lots
from guildery.service._gh_releases import Releases


PROOF_FOR = ("inklyne", "amélioration", "release", "notes")


NO_PROOFS = {"version": 1, "axes": {}, "defaults": {}, "types": []}   # no usable operating/proofs.json: nothing is asked for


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
        self._diffr = Diff(self)
        self._facts = Facts(self)
        self._arch = Archive(self)
        self._lotsr = Lots(self)
        self._rels = Releases(self)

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

    def _open_prs(self) -> list[dict]:
        """Open PRs in the shape `_releases` reads. One GraphQL call: `pr list` with commits and comments exceeds GitHub's node limit."""
        return self._rels.open_prs()

    def _releases(self, open_prs: list[dict]) -> tuple[list[dict], dict]:
        """Open release branches, their milestone issues and PRs (open + merged), how far the branch stands from main, its PR to main, and the milestone of
        the issues its PRs work on outside its own; a release merged into main comes back from its merged PR (GitHub deletes its branch) until `_archive`
        parks it. The auto and deps lots follow the releases. Also the names already taken (a branch or a milestone), for the numbers the natures take."""
        return self._rels.releases(open_prs)

    def _deps_open(self, open_prs: list[dict]) -> list[dict]:
        """What « Lancer un lot de dépendances » reads: the open PRs labelled `deps` and the Dependabot frontend/backend ones, as `pr list` gives them."""
        return self._lotsr.deps_open(open_prs)

    def _new_release_proposals(self, versions: dict) -> dict:
        """The number each nature would take today, shown beside a provisional release, for information: it is given at the Livraison. A patch follows the
        line of the latest release shipped (the archives, the tags `v*`), after every number of that line taken; a minor and a major follow the highest known."""
        return self._facts.new_release_proposals(versions)

    def _roadmap(self, open_prs: list[dict]) -> dict:
        """Per-department roadmap: issues labelled `roadmap` + `dept:<id>` (one call). State is derived: closed = livré, open with an open PR referencing it =
        en cours, else à venir. An issue with two dept:* labels is a double claim."""
        return self._lotsr.roadmap(open_prs)

    def _archive(self, rel: dict) -> None:
        """Park a release merged into main, once: under the runtime/archive.lock flock (also taken by the v1 console), nothing when the record already
        exists (parked by the other process: no `.request` redeposited, no wake). Its post-mortem request first, then its record (written last: it is the
        park mark), which bin/postmortem reads. A lot is parked with no post-mortem request, an auto lot with its runs."""
        return self._arch.archive(rel)

    def diff(self, n: int, ctx: str) -> dict:
        """PR #n's files and hunks, or {error}: open, its base's tip...its head (stacked, the head of the PR under it); merged, its merge commit against its
        first parent. An object the checkout lacks (a PR pushed from elsewhere): one fetch of pull/<n>/head into FETCH_HEAD, then the same diff."""
        return self._diffr.one(n, ctx)
