"""pull_requests: the life of a product PR, from its size box to its merge and its verification.

One service for what bin/pr-size, bin/auto-merge, bin/release-merge, bin/verify, bin/testrun and
bin/ci-prep each carried on their own (the scripts are thin launchers now, through
`guildery.api.cli`). Six verbs:

    size(pr)                the PR's real size, as a box for its body (and the body updated)
    merge(pr, into=...)     decide, then squash-merge into an auto lot or a release: every rule is
                            listed when one fails
    verify(kind, key)       ask the single-slot queue for a ci-fast of a PR, or the make ci of a
                            release, a deps lot or an auto lot; prep: bin/ci-prep on a worktree
    work(task)              the queue's own jobs: the worker, its kick, import-full, auto-scan
    status()                the queue's depth, the run in the slot, the waits
    run_tests(argv)         a targeted test run, recorded for the Labo (bin/testrun)

Ports it is given: the `Github` and `Git` ports, the `StateStore` (events) and a `Config` read from
`Settings`. A refusal that stops a command is a `Refused`; the caller (api.cli) turns results and
refusals into messages and exit codes. The mechanics of running `make`, taking the test Postgres lock
and starting the worker as a systemd unit are host effects with no second adapter: they stay in
`guildery.service._verify_queue` (the queue's state and its runs) and in this module, as subprocess
calls; so do the git writes `Git` deliberately has no verb for (heal, ledger commit).
"""
from __future__ import annotations

import json
import re
import sys
from dataclasses import dataclass, field, replace
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable

from guildery.domain import release_model as RM
from guildery.domain import verdict as VD
from guildery.repository.git import Git, GitError
from guildery.repository.github import Github, GithubError
from guildery.repository.settings import Settings
from guildery.repository.state_store import StateStore


class Refused(Exception):
    """A command that stops with a reason (a dirty worktree, a bad version, a missing PR...)."""

    def __init__(self, reason: str):
        super().__init__(reason)
        self.reason = reason


@dataclass(frozen=True)
class Config:
    """The paths, names and limits the service works with; `Config.read` takes them from guildery.conf.

    home: the Guildery's checkout the scripts sit in (events, bin/, guildery.conf); state: GUILDERY_HOME
    (the flag files operating/NO_VERIFY, operating/RELEASE_OFF/<v>)."""
    home: Path
    state: Path
    inklyne: Path
    repo: str
    release_branch: str
    runtime: Path
    logs: Path
    inbox: Path
    outbox: Path
    auto_paths: tuple[str, ...]
    max_app_loc: int
    max_total_loc: int
    max_files: int
    catalogue: Path        # operating/routines.json (the Director's objectives)
    routine_runs: Path     # memory/log/routines.jsonl (one line per auto run)
    extra: dict = field(default_factory=dict)

    @classmethod
    def read(cls, settings: Settings, home: Path | str) -> "Config":
        home = Path(home)
        get = settings.get
        instance = home / "instance" if (home / "instance/instance.conf").exists() else home
        return cls(
            home=home, state=Path(get("GUILDERY_HOME") or home), inklyne=Path(get("INKLYNE_DIR")),
            repo=get("INKLYNE_REPO"), release_branch=get("RELEASE_BRANCH"),
            runtime=Path(get("RUNTIME")), logs=Path(get("LOGS")), inbox=Path(get("INBOX")), outbox=Path(get("OUTBOX")),
            auto_paths=tuple(get("AUTO_PATHS").split()),
            max_app_loc=int(settings.number("PR_MAX_APP_LOC", 0)), max_total_loc=int(settings.number("PR_MAX_TOTAL_LOC", 0)),
            max_files=int(settings.number("PR_MAX_FILES", 0)),
            catalogue=instance / "operating/routines.json", routine_runs=home / "memory/log/routines.jsonl")


# ---- results -------------------------------------------------------------------------

@dataclass(frozen=True)
class SizeReport:
    """`box`: the markdown box; `measured`: {rows, app, total, files}; `updated`: the PR's body was rewritten."""
    box: str
    measured: dict
    updated: bool = False


@dataclass(frozen=True)
class MergeResult:
    """status: merged | holds (--check: every rule holds) | refused (the PR stays open, `reasons` says why) |
    error (a read or the merge failed: `error`). `base`: the PR's base; `sha`: what was merged (the squash
    commit, else the head)."""
    status: str
    pr: int
    base: str | None = None
    reasons: tuple[str, ...] = ()
    sha: str = ""
    head: str = ""
    error: str = ""


# ---- the service ---------------------------------------------------------------------

class PullRequests:
    """Public verbs: size, merge, verify, work, status, run_tests."""

    def __init__(self, config: Config, *, github: Github, git: Callable[[Path | str], Git], store: StateStore,
                 clock: Callable[[], datetime] | None = None, loc_tools: tuple[Callable, Callable] | None = None):
        self._cfg, self._github, self._git_for, self._store = config, github, git, store
        self._clock = clock or (lambda: datetime.now(timezone.utc))
        self._loc_tools = loc_tools   # (classify, comment_counter) of inklyne's scripts/loc-history, loaded on first use

    @classmethod
    def open(cls, home: Path | str, environ: dict | None = None) -> "PullRequests":
        """The service on the real adapters: guildery.conf of `home`, the `gh` CLI, git, the home's files."""
        from guildery.repository.github import GhCli
        settings = Settings.load(home, environ)
        cfg = Config.read(settings, home)
        return cls(cfg, github=GhCli(cfg.repo), git=Git, store=StateStore(cfg.home))

    # ------------------------------------------------------------------ size

    def size(self, pr: int | str | None = None, *, update: bool = False, base: str | None = None,
             repo: Path | str | None = None) -> SizeReport:
        """How much product code PR `pr` really adds (inklyne's own categories and comment detection,
        caps from PR_MAX_*), as a box. `update`: upsert the box into the PR's body, under its TL;DR.
        `pr` None: the checkout `repo`'s HEAD against origin/<base> (default RELEASE_BRANCH), for a builder
        checking before pushing. GitError when git fails."""
        if pr is None:
            git = self._git_for(repo or Path.cwd())
            base_branch = base or self._cfg.release_branch
            git.fetch(base_branch)
            merge_base = git.read("merge-base", f"origin/{base_branch}", "HEAD")
            m = self._measure(git, merge_base, "HEAD")
            return SizeReport(self._box(m), m)
        info = self._github.pr(pr, "baseRefName,headRefOid,body")
        git = self._git_for(self._cfg.inklyne)
        git.fetch(info["baseRefName"], f"pull/{pr}/head")
        merge_base = git.read("merge-base", f"origin/{info['baseRefName']}", info["headRefOid"])
        m = self._measure(git, merge_base, info["headRefOid"])
        block = self._box(m)
        done = False
        if update:
            new = _upsert(info["body"] or "", block)
            if new != info["body"]:
                self._github.edit_body(int(pr), new)
                done = True
        return SizeReport(block, m, done)

    # ------------------------------------------------------------------ merge

    def merge(self, pr: int | str, *, into: str, check: bool = False) -> MergeResult:
        """Squash-merge PR `pr` when every mechanical rule holds; every broken rule is listed otherwise.
        into="auto": an auto/<date> lot (norms/L5-quality.md § Branches auto/<date>): base, paths, protected
        paths, size, a green ci-fast, the Guildery review. into="release": a release/<x.y.z> branch after the
        Director's approve (his latest approve stands: guildery.domain.verdict.may_merge, Security's latest
        verdict not a blocker, a green ci-fast). `check`: decide only, write nothing. The head the rules read
        is the one merged (GitHub refuses the merge if it moved)."""
        if into not in ("auto", "release"):
            raise ValueError(f"merge into {into!r}: auto or release")
        return (self._merge_release if into == "release" else self._merge_auto)(int(pr), check)

    def _merge_release(self, pr: int, check: bool) -> MergeResult:
        base = None

        def report(line: str, reasons: list[str]) -> None:
            if not check:
                self._log("release-merge.log", line)
                self._store.log("release.merge.refused", pr=pr, base=base, reasons=reasons)

        try:
            view = self._github.pr(pr, "number,state,isDraft,mergeable,baseRefName,headRefOid")
            base, sha = view.get("baseRefName"), view.get("headRefOid") or ""
        except (RuntimeError, ValueError) as e:
            report(f"error #{pr} → {base}: {e}", [f"error: {e}"])
            return MergeResult("error", pr, base, error=str(e))
        why = self._release_refusals(pr, view, self._verdicts(pr), self._security(pr), bool(sha) and self._ci_green(pr, sha))
        if why:
            line = f"refused #{pr} → {base}: " + "; ".join(why)
            report(line, why)
            return MergeResult("refused", pr, base, tuple(why), head=sha)
        if check:
            return MergeResult("holds", pr, base, head=sha)
        if not RM.release_of_branch(base or ""):   # _release_refusals refused it already: never reach gh pr merge without it
            return MergeResult("error", pr, base, head=sha)
        try:
            self._github.merge(pr, sha=sha)
        except RuntimeError as e:
            self._log("release-merge.log", f"error #{pr} → {base}: merge failed: {e}")
            self._store.log("release.merge.refused", pr=pr, base=base, reasons=[f"merge failed: {e}"])
            return MergeResult("error", pr, base, error=str(e), head=sha)
        try:   # the squash commit on the release branch; the head's sha if GitHub doesn't say yet
            merged = (self._github.pr(pr, "mergeCommit").get("mergeCommit") or {}).get("oid") or sha
        except RuntimeError:
            merged = sha
        self._log("release-merge.log", f"merged #{pr} → {base} ({merged[:8]}, head {sha[:8]})")
        self._store.log("release.merge.ok", pr=pr, base=base, sha=merged, head=sha)
        return MergeResult("merged", pr, base, sha=merged, head=sha)

    def _release_refusals(self, pr: int, view: dict, said: list[dict], sec: list[dict], ci: bool) -> list[str]:
        """Every rule the PR breaks; empty = it may be merged. `said`: his verdicts; `sec`: Security's;
        `ci`: a green ci-fast on the head."""
        why: list[str] = []
        base = view.get("baseRefName") or ""
        sha = view.get("headRefOid") or ""
        if not RM.release_of_branch(base):
            why.append(f"base {base or '?'} is not release/<x.y.z> nor release/<nature>-<word> "
                       "(main is the Director's, auto/* is bin/auto-merge's)")
        if view.get("state") != "OPEN":
            why.append(f"PR is {str(view.get('state')).lower()}")
        if view.get("isDraft"):
            why.append("PR is a draft")
        if view.get("mergeable") == "CONFLICTING":
            why.append(f"conflicts with {base or '?'} (rebase it)")
        if not sha or not ci:
            why.append(f"no green ci-fast on {sha[:8] or '?'} (bin/verify request {pr})")
        if sec and sec[-1]["verdict"] == "blocker":
            b = sec[-1]
            why.append(f"Sécurité : bloquant de {_iso(b['at'])} sur #{pr} @{b['sha']} toujours ouvert "
                       f"(tête {sha[:8] or '?'}) : son OK dans une réponse plus récente le lève")
        return why + VD.merge_refusals(said, pr=pr)

    def _verdicts(self, pr: int) -> list[dict]:
        """His verdicts on the PR (console /api/pr), oldest first: {verdict, at, file, body}; `at` from
        the message (its mtime without one)."""
        inbox, out = self._cfg.inbox, []
        for f in [*inbox.glob("*.md"), *inbox.glob("to-*/*.md"), *(inbox / "processed").glob("*.md")]:
            text = self._store.read(f)
            if f"\npr: {pr}\n" not in text:
                continue
            meta, body = StateStore.frontmatter(text)
            if meta.get("pr") != str(pr) or not meta.get("verdict"):
                continue
            try:
                at = _ts(meta["at"])
            except (KeyError, ValueError):
                try:
                    at = f.stat().st_mtime
                except OSError:
                    continue
            out.append({"verdict": meta["verdict"], "at": at, "file": f.name, "body": body})
        return sorted(out, key=lambda v: v["at"])

    def _security(self, pr: int) -> list[dict]:
        """Security's verdicts on the PR, oldest first: {verdict, sha, at, file}, one per
        `security-<pr>: ok|blocker <sha8>` header line of its answers; `at` is the answer's mtime."""
        key, out, outbox = f"security-{pr}", [], self._cfg.outbox
        for f in [*outbox.glob("*.md"), *(outbox / "sent").glob("*.md")]:
            try:
                at = f.stat().st_mtime
            except OSError:
                continue
            text = self._store.read(f)
            if f"\n{key}:" not in text:
                continue
            meta, _ = StateStore.frontmatter(text)
            words = meta.get(key, "").split()
            if meta.get("from") != "security" or not words or words[0] not in ("ok", "blocker"):
                continue
            out.append({"verdict": words[0], "sha": words[1][:8] if len(words) > 1 else "?", "at": at, "file": f.name})
        return sorted(out, key=lambda v: v["at"])

    def _ci_green(self, pr: int, sha: str) -> bool:
        """A green `make ci-fast` of `pr` on exactly `sha` in the verification queue's results."""
        for f in (self._cfg.runtime / "verify" / "results").glob(f"*-pr{pr}-{sha[:8]}.json"):
            r = self._store.read(f)
            if isinstance(r, dict) and r.get("pr") == pr and r.get("sha") == sha and r.get("mode") == "fast" and r.get("status") == "green":
                return True
        return False

    def _log(self, name: str, line: str) -> None:
        logs = self._cfg.logs
        logs.mkdir(parents=True, exist_ok=True)
        with open(logs / name, "a") as f:
            f.write(f"{self._clock().astimezone().isoformat(timespec='seconds')} {line}\n")

    def _tools(self) -> tuple[Callable, Callable]:
        if self._loc_tools is None:
            sys.path.insert(0, str(self._cfg.inklyne / "scripts" / "loc-history"))
            from collect_loc_history import classify   # inklyne's own, so the numbers match its report
            from pr_metrics import _comment_counter
            self._loc_tools = (classify, _comment_counter)
        return self._loc_tools

    def _measure(self, git: Git, base: str, head: str) -> dict:
        classify, _ = self._tools()
        rows = {k: [0, 0] for k in ("backend", "frontend", "mcp", "app_other", "tests", "docs", "tooling")}
        files = 0
        for line in git.read("diff", "--numstat", "--no-renames", base, head).splitlines():
            a, d, path = line.split("\t", 2)
            cat = classify(path)
            if cat == "lockfiles":
                continue
            files += 1
            if a == "-":  # binary
                continue
            a, d = int(a), int(d)
            if cat in _APP:
                removed, added = _changed_numbers(git, base, head, path)
                code_a = self._code_lines(_show(git, head, path), path, added)
                code_d = self._code_lines(_show(git, base, path), path, removed)
                rows[_APP[cat]][0] += code_a
                rows[_APP[cat]][1] += code_d
                rows["app_other"][0] += a - code_a
                rows["app_other"][1] += d - code_d
            else:
                key = "tests" if cat in _TESTS else "docs" if cat == "docs" else "tooling"
                rows[key][0] += a
                rows[key][1] += d
        app = [sum(rows[k][i] for k in _APP.values()) for i in (0, 1)]
        total = [sum(r[i] for r in rows.values()) for i in (0, 1)]
        return {"rows": rows, "app": app, "total": total, "files": files}

    def _code_lines(self, text: str, path: str, numbers: set[int]) -> int:
        """How many of these line numbers are code: non-blank and not a comment."""
        lines = text.splitlines()
        counter = self._tools()[1](path)
        comments = counter(text)[1] if counter else set()
        return sum(1 for n in numbers if n <= len(lines) and lines[n - 1].strip() and n not in comments)

    def _box(self, m: dict) -> str:
        cfg = self._cfg
        over = []
        if m["app"][0] > cfg.max_app_loc:
            over.append(f"app code +{m['app'][0]} > {cfg.max_app_loc}")
        if m["total"][0] > cfg.max_total_loc:
            over.append(f"total +{m['total'][0]} > {cfg.max_total_loc}")
        if m["files"] > cfg.max_files:
            over.append(f"{m['files']} files > {cfg.max_files}")
        r = m["rows"]
        table = [
            ("App code — backend", r["backend"]), ("App code — frontend", r["frontend"]), ("App code — MCP", r["mcp"]),
            ("App files — comments, blank lines", r["app_other"]), ("Tests", r["tests"]), ("Docs", r["docs"]),
            ("Tooling (scripts, config, CI)", r["tooling"]),
        ]
        lines = [_BEGIN, "> [!WARNING]" if over else "> [!NOTE]",
                 f"> **App code: +{m['app'][0]} / −{m['app'][1]} lines** — product code only, without tests, docs, "
                 f"tooling, comments or blank lines (cap {cfg.max_app_loc}).", ">",
                 "> | | added | removed |", "> |---|---:|---:|"]
        lines += [f"> | {name} | {a} | {d} |" for name, (a, d) in table if a or d]
        lines.append(f"> | **Whole diff** ({m['files']} files, lockfiles excluded) | **{m['total'][0]}** | **{m['total'][1]}** |")
        if over:
            lines += [">", f"> ⚠ Over the review cap ({', '.join(over)}). Split it, or cut tests down to what "
                           "the acceptance criteria need (norms/L5-quality.md)."]
        lines.append(_END)
        return "\n".join(lines)


def _ts(s: str) -> float:
    return datetime.fromisoformat(s.replace("Z", "+00:00")).timestamp()


def _iso(t: float) -> str:
    return datetime.fromtimestamp(t, timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


_BEGIN, _END = "<!-- guildery:size -->", "<!-- /guildery:size -->"
_HUNK = re.compile(r"^@@ -(\d+)(?:,(\d+))? \+(\d+)(?:,(\d+))? @@")
_APP = {"backend_app": "backend", "frontend_app": "frontend", "mcp_app": "mcp"}
_TESTS = {"backend_test", "frontend_test", "mcp_test"}
_TLDR = re.compile(r"^\s*(?:[>*_#\s]*)TL;?DR", re.I | re.M)


def _show(git: Git, rev: str, path: str) -> str:
    try:
        return git.read("show", f"{rev}:{path}", strip=False)
    except GitError:
        return ""   # a file the revision does not have


def _changed_numbers(git: Git, base: str, head: str, path: str) -> tuple[set[int], set[int]]:
    """(removed line numbers in base, added line numbers in head) for one file."""
    removed: set[int] = set()
    added: set[int] = set()
    for line in git.read("diff", "-U0", "--no-renames", base, head, "--", path).splitlines():
        m = _HUNK.match(line)
        if m:
            o, oc = int(m[1]), 1 if m[2] is None else int(m[2])
            n, nc = int(m[3]), 1 if m[4] is None else int(m[4])
            removed.update(range(o, o + oc))
            added.update(range(n, n + nc))
    return removed, added


def _upsert(body: str, block: str) -> str:
    """Body with the size box in place: TL;DR paragraph first (moved up if
    something else got above it), then the box, then the rest."""
    if _BEGIN in body and _END in body:
        start, end = body.index(_BEGIN), body.index(_END) + len(_END)
        body = body[:start].rstrip("\n") + ("\n\n" if body[:start].strip() else "") + body[end:].lstrip("\n")
    m = _TLDR.search(body)
    if not m:
        return block + "\n\n" + body
    para_end = body.find("\n\n", m.start())
    para_end = len(body) if para_end < 0 else para_end
    tldr = body[m.start():para_end].strip("\n")
    rest = (body[:m.start()].rstrip("\n") + "\n\n" + body[para_end:].lstrip("\n")).strip("\n")
    return tldr + "\n\n" + block + ("\n\n" + rest if rest else "") + "\n"
