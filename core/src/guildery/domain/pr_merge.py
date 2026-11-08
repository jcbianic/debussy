"""pr_merge: the mechanical rules that let a script squash-merge a product PR, facts in and refusals out.

Pure rules, no I/O. Two targets: an auto lot (`auto/<date>`: base, paths, protected paths, size, a green ci-fast, the
Guildery review; norms/L5-quality.md § Branches auto/<date>) and a release (`release/*`: Director's approve through
`verdict.merge_refusals`, Security's latest verdict, a green ci-fast). Both return every broken rule, empty = it may be
merged. The caller reads the facts (the PR, its files, the verdicts, the queue's results, the objectives' scopes) and the
limits come as arguments.

Public interface: auto_refusals, release_refusals, linked_issues, objective_scope, under, epoch_of; constants AUTO_BASE, PROTECTED.
"""
from __future__ import annotations

import re
from datetime import datetime

from guildery.domain import moment, release_model as RM, verdict as VD

AUTO_BASE = re.compile(r"auto/\d{4}-\d{2}-\d{2}(-\d+)?")
# L5 « Protected paths »: auth, billing, migrations, infra, AI prompts. Matched anywhere in the path,
# case-insensitive; `author` is not auth. The one definition: bin/lib/auto_scope (the console's scope
# check) reads it through service/_pr_merge.
PROTECTED = re.compile(r"auth(?!or)|billing|stripe|payment|subscription|migration|alembic"
                       r"|infra|terraform|docker|(^|/)\.github/|prompt", re.I)


def under(path: str, entries: list[str]) -> bool:
    """`path` is one of the exact files or under one of the prefixes (`…/`)."""
    return any(path.startswith(p) if p.endswith("/") else path == p for p in entries)


def objective_scope(o: dict) -> list[str]:
    """The objective's scope as the rules apply it: its string entries, the protected ones dropped
    (the console never saves one; a hand edit might)."""
    paths = o.get("paths")
    return [p for p in paths if isinstance(p, str) and p and not PROTECTED.search(p)] if isinstance(paths, list) else []


def linked_issues(p: dict) -> list[int]:
    """Issues a PR works on. closingIssuesReferences is only filled for PRs onto the default branch, so also
    read `Closes #N` in the body and the issue number bin/build puts at the head of the branch name."""
    nums = {i["number"] for i in p.get("closingIssuesReferences") or []}
    nums |= {int(n) for n in re.findall(r"(?i)\b(?:close[sd]?|fix(?:e[sd])?|resolve[sd]?|refs?|part of)\s+#(\d+)",
                                         p.get("body") or "")}
    if m := re.match(r"(\d{3,5})-", p.get("headRefName") or ""):
        nums.add(int(m.group(1)))
    return sorted(nums - {p.get("number")})


def epoch_of(s: str) -> float:
    """A GitHub timestamp (`…Z`, or with an offset) or an ISO date as epoch seconds; one without an offset is read as local time."""
    return datetime.fromisoformat(s.replace("Z", "+00:00")).timestamp()


def auto_refusals(pr: int, view: dict, files: list[dict], *, entries: list[str], scope: str, max_files: int,
                  max_total_loc: int, ci_green: bool) -> list[str]:
    """Every rule an auto-lot PR breaks; empty = it may be merged. `view`: the PR as gh gives it (baseRefName, state,
    isDraft, changedFiles, headRefOid, commits, comments); `files`: its diff files; `entries`: what the files must fall
    under, and `scope`: the words naming them in a refusal; `ci_green`: a green ci-fast on the head."""
    why = []
    base = view.get("baseRefName") or ""
    if not AUTO_BASE.fullmatch(base):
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
    outside = [p for p in paths if not under(p, entries)]
    if outside:
        why.append(f"{len(outside)} file(s) outside {scope}: {', '.join(outside[:5])}")
    protected = [p for p in paths if PROTECTED.search(p)]
    if protected:
        why.append(f"protected path (L5): {', '.join(protected[:5])}")

    added = sum(int(f.get("additions") or 0) for f in files)
    if len(files) > max_files:
        why.append(f"{len(files)} files > {max_files}")
    if added > max_total_loc:
        why.append(f"{added} added lines > {max_total_loc}")

    sha = view.get("headRefOid") or ""
    if not sha or not ci_green:
        why.append(f"no green ci-fast on {sha[:8] or '?'} (bin/verify request {pr})")

    commits = view.get("commits") or []
    last_commit = epoch_of(commits[-1]["committedDate"]) if commits else None
    v = VD.read_verdict(view.get("comments"))
    if not v.posted:
        why.append("no Guildery review")
    else:
        if last_commit is not None and epoch_of(v.at) < last_commit:
            why.append("Guildery review older than the last commit")
        # « blocked by base » is not ready either (bin/verify's reading; the stricter of the two copies).
        if v.state != "ready":
            why.append("Guildery review verdict is not « ready for Director »")
        if v.blockers:
            why.append(f"Guildery review names {v.blockers} blocker line(s)")
    return why


def release_refusals(pr: int, view: dict, said: list[dict], sec: list[dict], ci: bool) -> list[str]:
    """Every rule a release PR breaks; empty = it may be merged. `view`: the PR as gh gives it (baseRefName, state,
    isDraft, mergeable, headRefOid); `said`: his verdicts ({verdict, at, body}, oldest first); `sec`: Security's
    ({verdict, sha, at}, oldest first); `ci`: a green ci-fast on the head."""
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
        why.append(f"Sécurité : bloquant de {moment.z_epoch(b['at'])} sur #{pr} @{b['sha']} toujours ouvert "
                   f"(tête {sha[:8] or '?'}) : son OK dans une réponse plus récente le lève")
    return why + VD.merge_refusals(said, pr=pr)
