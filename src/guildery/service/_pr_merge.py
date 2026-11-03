"""_pr_merge: the rules and the squash-merge of `PullRequests.merge` (private helper): the refusals of an auto lot and of a
release, the verdicts and the security reviews a release PR needs, the objectives an auto PR is allowed under, the merge log."""
from __future__ import annotations

import json
import re
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path

from guildery.domain import release_model as RM, verdict as VD
from guildery.repository.state_store import StateStore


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


_AUTO_BASE = re.compile(r"auto/\d{4}-\d{2}-\d{2}(-\d+)?")
# L5 « Protected paths »: auth, billing, migrations, infra, AI prompts. Matched anywhere in the path,
# case-insensitive; `author` is not auth. The one definition: bin/lib/auto_scope (the console's scope
# check) reads it from here.
PROTECTED = re.compile(r"auth(?!or)|billing|stripe|payment|subscription|migration|alembic"
                       r"|infra|terraform|docker|(^|/)\.github/|prompt", re.I)


def _under(path: str, entries: list[str]) -> bool:
    """`path` is one of the exact files or under one of the prefixes (`…/`)."""
    return any(path.startswith(p) if p.endswith("/") else path == p for p in entries)


def _objective(catalogue: Path, oid: str) -> dict | None:
    """The objective `oid` of operating/routines.json, None when unknown or the catalogue is unreadable."""
    try:
        cat = json.loads(catalogue.read_text()).get("routines")
    except (OSError, ValueError, AttributeError):
        return None
    return next((o for o in cat if isinstance(o, dict) and o.get("id") == oid), None) if isinstance(cat, list) else None


def _scope(o: dict) -> list[str]:
    """The objective's scope as the rules apply it: its string entries, the protected ones dropped
    (the console never saves one; a hand edit might)."""
    paths = o.get("paths")
    return [p for p in paths if isinstance(p, str) and p and not PROTECTED.search(p)] if isinstance(paths, list) else []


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


def _linked_issues(p: dict) -> list[int]:
    """Issues a PR works on. closingIssuesReferences is only filled for PRs onto the default branch, so also
    read `Closes #N` in the body and the issue number bin/build puts at the head of the branch name."""
    nums = {i["number"] for i in p.get("closingIssuesReferences") or []}
    nums |= {int(n) for n in re.findall(r"(?i)\b(?:close[sd]?|fix(?:e[sd])?|resolve[sd]?|refs?|part of)\s+#(\d+)",
                                         p.get("body") or "")}
    if m := re.match(r"(\d{3,5})-", p.get("headRefName") or ""):
        nums.add(int(m.group(1)))
    return sorted(nums - {p.get("number")})


def _ts(s: str) -> float:
    return datetime.fromisoformat(s.replace("Z", "+00:00")).timestamp()


def _iso(t: float) -> str:
    return datetime.fromtimestamp(t, timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


class _Merging:
    """The merge into an auto lot or a release. A mixin of `PullRequests` (service/pull_requests.py): it reads the attributes its `__init__` sets."""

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
        why = self._auto_refusals(pr, view, files)
        base = view.get("baseRefName")
        if why:
            if not check:
                self._append_log("auto-merge.log", f"refused #{pr} → {base}: " + "; ".join(why))
            return MergeResult("refused", pr, base, tuple(why), head=view.get("headRefOid") or "")
        if check:
            return MergeResult("holds", pr, base, head=view.get("headRefOid") or "")
        if not _AUTO_BASE.fullmatch(base or ""):   # _auto_refusals refused it already: never reach gh pr merge without it
            return MergeResult("error", pr, base)
        head = view["headRefOid"]
        try:
            self._github.merge(pr, sha=head)
        except RuntimeError as e:
            self._append_log("auto-merge.log", f"merge failed #{pr} → {base}: {e}")
            return MergeResult("error", pr, base, error=str(e), head=head)
        self._append_log("auto-merge.log", f"merged #{pr} → {base} ({head[:8]})")
        return MergeResult("merged", pr, base, sha=head, head=head)

    def _auto_refusals(self, pr: int, view: dict, files: list[dict]) -> list[str]:
        """Every rule the PR breaks; empty = it may be merged."""
        cfg, why = self._cfg, []
        base = view.get("baseRefName") or ""
        if not _AUTO_BASE.fullmatch(base):
            why.append(f"base {base or '?'} is not auto/<YYYY-MM-DD>[-<n>] (main is the Director's; release/* merges follow his approve)")
        if view.get("state") != "OPEN":
            why.append(f"PR is {str(view.get('state')).lower()}")
        if view.get("isDraft"):
            why.append("PR is a draft")

        paths = sorted({p for f in files for p in (f.get("filename"), f.get("previous_filename")) if p})
        if len(files) != view.get("changedFiles", len(files)):
            why.append(f"diff incomplete ({len(files)} of {view.get('changedFiles')} files read)")
        if not files:
            why.append("empty diff")
        entries, scope = _allowed(cfg.catalogue, cfg.routine_runs, pr, _linked_issues(view), list(cfg.auto_paths))
        outside = [p for p in paths if not _under(p, entries)]
        if outside:
            why.append(f"{len(outside)} file(s) outside {scope}: {', '.join(outside[:5])}")
        protected = [p for p in paths if PROTECTED.search(p)]
        if protected:
            why.append(f"protected path (L5): {', '.join(protected[:5])}")

        added = sum(int(f.get("additions") or 0) for f in files)
        if len(files) > cfg.max_files:
            why.append(f"{len(files)} files > {cfg.max_files}")
        if added > cfg.max_total_loc:
            why.append(f"{added} added lines > {cfg.max_total_loc}")

        sha = view.get("headRefOid") or ""
        if not sha or not self._ci_green(pr, sha):
            why.append(f"no green ci-fast on {sha[:8] or '?'} (bin/verify request {pr})")

        commits = view.get("commits") or []
        last_commit = _ts(commits[-1]["committedDate"]) if commits else None
        v = VD.read_verdict(view.get("comments"))
        if not v.posted:
            why.append("no Guildery review")
        else:
            if last_commit is not None and _ts(v.at) < last_commit:
                why.append("Guildery review older than the last commit")
            # « blocked by base » is not ready either (bin/verify's reading; the stricter of the two copies).
            if v.state != "ready":
                why.append("Guildery review verdict is not « ready for Director »")
            if v.blockers:
                why.append(f"Guildery review names {v.blockers} blocker line(s)")
        return why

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

    def _append_log(self, name: str, line: str) -> None:
        logs = self._cfg.logs
        logs.mkdir(parents=True, exist_ok=True)
        with open(logs / name, "a") as f:
            f.write(f"{self._clock().astimezone().isoformat(timespec='seconds')} {line}\n")
