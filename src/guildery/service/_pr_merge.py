"""_pr_merge: `Merger`, the squash-merge of `PullRequests.merge` (private helper): it reads what the rules need (the PR and its
files from GitHub, the Director's verdicts from the inbox, Security's from the outbox, the queue's results, the objectives'
scopes), asks the pure rules (guildery.domain.pr_merge) what is broken, then merges and writes the merge log and events.
Takes the `Github` port, the `StateStore`, the `Config` and a clock; reads nothing of `PullRequests`.
Also the readers of the objectives' scope that bin/lib/auto_scope and `_build` import from here."""
from __future__ import annotations

import json
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Callable

from guildery.domain import pr_merge as rules, release_model as RM
from guildery.domain.pr_merge import AUTO_BASE, PROTECTED, linked_issues, objective_scope as _scope, under as _under   # noqa: F401  (what bin/lib/auto_scope and _build import from here)
from guildery.repository.github import Github
from guildery.repository.state_store import StateStore
from guildery.service._pr_config import Config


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


def _objective(catalogue: Path, oid: str) -> dict | None:
    """The objective `oid` of operating/routines.json, None when unknown or the catalogue is unreadable."""
    try:
        cat = json.loads(catalogue.read_text()).get("routines")
    except (OSError, ValueError, AttributeError):
        return None
    return next((o for o in cat if isinstance(o, dict) and o.get("id") == oid), None) if isinstance(cat, list) else None


def _routine_of(runs: Path, pr: int, issues: list[int]) -> str | None:
    """The objective a PR serves, from memory/log/routines.jsonl: the latest line naming this PR, else the
    latest naming one of its issues; None when no line does."""
    by_pr = by_issue = None
    try:
        lines = runs.read_text().splitlines()
    except OSError:
        return None
    for line in lines:
        try:
            r = json.loads(line)
        except ValueError:
            continue
        if not isinstance(r, dict) or not r.get("routine"):
            continue
        if r.get("pr") == pr:
            by_pr = str(r["routine"])
        elif r.get("issue") in issues:
            by_issue = str(r["routine"])
    return by_pr or by_issue


def _allowed(catalogue: Path, runs: Path, pr: int, issues: list[int], auto_paths: list[str]) -> tuple[list[str], str]:
    """The entries a PR's files must fall under (AUTO_PATHS + its objective's scope) and the words naming them
    in a refusal."""
    oid = _routine_of(runs, pr, issues)
    if oid is None:
        return auto_paths, f"AUTO_PATHS (no routines.jsonl line for #{pr} or its issues)"
    o = _objective(catalogue, oid)
    if o is None:
        return auto_paths, f"AUTO_PATHS (objective `{oid}` unknown to operating/routines.json)"
    s = _scope(o)
    if not s:
        return auto_paths, f"AUTO_PATHS (objective `{oid}` has no file scope)"
    return auto_paths + s, f"AUTO_PATHS + the scope of objective `{oid}` ({' '.join(s)})"




class Merger:
    """The merge into an auto lot or a release. One verb: `merge`."""

    def __init__(self, config: Config, *, github: Github, store: StateStore, clock: Callable[[], datetime]):
        """`config`: the inbox, outbox, runtime, logs, objectives' catalogue and the caps; `clock`: stamps the merge logs."""
        self._cfg, self._github, self._store, self._clock = config, github, store, clock

    def merge(self, pr: int | str, *, into: str, check: bool = False) -> MergeResult:
        """Squash-merge PR `pr` when every mechanical rule holds (guildery.domain.pr_merge), every broken rule listed
        otherwise. `check`: decide only, write nothing. ValueError when `into` is neither auto nor release."""
        if into not in ("auto", "release"):
            raise ValueError(f"merge into {into!r}: auto or release")
        return (self._merge_release if into == "release" else self._merge_auto)(int(pr), check)

    def _merge_release(self, pr: int, check: bool) -> MergeResult:
        base = None

        def report(line: str, reasons: list[str]) -> None:
            if not check:
                self._append_log("release-merge.log", line)
                self._store.log("release.merge.refused", pr=pr, base=base, reasons=reasons)

        try:
            view = self._github.pr(pr, "number,state,isDraft,mergeable,baseRefName,headRefOid")
            base, sha = view.get("baseRefName"), view.get("headRefOid") or ""
        except (RuntimeError, ValueError) as e:
            report(f"error #{pr} → {base}: {e}", [f"error: {e}"])
            return MergeResult("error", pr, base, error=str(e))
        why = rules.release_refusals(pr, view, self._verdicts(pr), self._security(pr), bool(sha) and self._ci_green(pr, sha))
        if why:
            line = f"refused #{pr} → {base}: " + "; ".join(why)
            report(line, why)
            return MergeResult("refused", pr, base, tuple(why), head=sha)
        if check:
            return MergeResult("holds", pr, base, head=sha)
        if not RM.release_of_branch(base or ""):   # the rules refused it already: never reach gh pr merge without it
            return MergeResult("error", pr, base, head=sha)
        try:
            self._github.merge(pr, sha=sha)
        except RuntimeError as e:
            self._append_log("release-merge.log", f"error #{pr} → {base}: merge failed: {e}")
            self._store.log("release.merge.refused", pr=pr, base=base, reasons=[f"merge failed: {e}"])
            return MergeResult("error", pr, base, error=str(e), head=sha)
        try:   # the squash commit on the release branch; the head's sha if GitHub doesn't say yet
            merged = (self._github.pr(pr, "mergeCommit").get("mergeCommit") or {}).get("oid") or sha
        except RuntimeError:
            merged = sha
        self._append_log("release-merge.log", f"merged #{pr} → {base} ({merged[:8]}, head {sha[:8]})")
        self._store.log("release.merge.ok", pr=pr, base=base, sha=merged, head=sha)
        return MergeResult("merged", pr, base, sha=merged, head=sha)

    def _merge_auto(self, pr: int, check: bool) -> MergeResult:
        cfg = self._cfg
        try:
            view = self._github.pr(pr, "number,state,isDraft,baseRefName,headRefName,headRefOid,changedFiles,commits,comments,body,closingIssuesReferences")
            files = self._github.api(f"repos/{cfg.repo}/pulls/{pr}/files", paginate=True)
        except (RuntimeError, ValueError) as e:
            return MergeResult("error", pr, error=str(e))
        sha = view.get("headRefOid") or ""
        entries, scope = _allowed(cfg.catalogue, cfg.routine_runs, pr, linked_issues(view), list(cfg.auto_paths))
        why = rules.auto_refusals(pr, view, files, entries=entries, scope=scope, max_files=cfg.max_files,
                                  max_total_loc=cfg.max_total_loc, ci_green=bool(sha) and self._ci_green(pr, sha))
        base = view.get("baseRefName")
        if why:
            if not check:
                self._append_log("auto-merge.log", f"refused #{pr} → {base}: " + "; ".join(why))
            return MergeResult("refused", pr, base, tuple(why), head=view.get("headRefOid") or "")
        if check:
            return MergeResult("holds", pr, base, head=view.get("headRefOid") or "")
        if not AUTO_BASE.fullmatch(base or ""):   # the rules refused it already: never reach gh pr merge without it
            return MergeResult("error", pr, base)
        head = view["headRefOid"]
        try:
            self._github.merge(pr, sha=head)
        except RuntimeError as e:
            self._append_log("auto-merge.log", f"merge failed #{pr} → {base}: {e}")
            return MergeResult("error", pr, base, error=str(e), head=head)
        self._append_log("auto-merge.log", f"merged #{pr} → {base} ({head[:8]})")
        return MergeResult("merged", pr, base, sha=head, head=head)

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
                at = rules.epoch_of(meta["at"])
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

    def _append_log(self, name: str, line: str) -> None:
        logs = self._cfg.logs
        logs.mkdir(parents=True, exist_ok=True)
        with open(logs / name, "a") as f:
            f.write(f"{self._clock().astimezone().isoformat(timespec='seconds')} {line}\n")
