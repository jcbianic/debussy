"""verification: the rules of the verification queue, from the data they are given (requests, answers, a ledger's text).

Pure: no file, no clock, no process. The service (`service/verification.py` and its private `_verify_*` collaborators) reads the files and
the pull requests and asks these.

  priority(req)                          the queue's one order: put in front, then a release's make ci, a deps lot's, an auto lot's, ci-fast
  paused_version(req)                    the name a request is held back under when its release is en pause (RELEASE_OFF/<name>)
  mode_of(name)                          an answer's mode (fast, full, targeted) from its file name
  check_slug, parse_check_states         a check's id, and the last [STATE] of each check in a run's output
  parse_ledger(text)                     the key=value lines of the product's ledger of a run
  history_stats(rows)                    the waits, the red rate and the top failing check over the answers the Labo lists
  auto_due, prefetch_due, review_ready   whether auto-scan / prefetch ask for a run, from the answers, the queue and gh's view of a PR
"""
from __future__ import annotations

import re
from collections import Counter
from datetime import datetime
from statistics import median

from guildery.domain import release_model as RM, verdict as VD

# The keys of a make ci request, in the queue's order (priority()).
FULL_KINDS = ("release", "deps", "auto")
STATE_LINE = re.compile(r"\[(WAITING|RUNNING|SUCCESS|FAIL|WARN|SKIP)\] (.+)")


def priority(r: dict) -> tuple[int, int, int, int]:
    """The queue's one order (bin/verify's worker, `verify status`, the console): the requests
    the Director put in front (`front_at`, ns; the latest put in front first), then a release's
    make ci (the run that unblocks a delivery), a deps lot's, an auto lot's, then ci-fast; FIFO
    by the id's ns timestamp in each."""
    ns = str(r.get("id") or "").split("-", 1)[0]
    at = r.get("front_at")
    at = at if isinstance(at, int) and at > 0 else 0
    kind = next((i for i, k in enumerate(FULL_KINDS) if r.get(k)), len(FULL_KINDS))
    return (0 if at else 1, -at, kind, int(ns) if ns.isdigit() else 0)


def paused_version(req: dict) -> str | None:
    """The name a request is held back under when its release may be en pause (operating/RELEASE_OFF/<name>), None when it has none
    (or one that cannot be a file name): a release's make ci (release), a lot's (auto-<d>, deps-<m>), a prefetch onto release/<v> (base)."""
    v = str(req.get("release") or (f"auto-{req['auto']}" if req.get("auto") else f"deps-{req['deps']}" if req.get("deps") else ""))
    if not v and RM.release_of_branch(base := str(req.get("base") or "")):
        v = base.removeprefix("release/")
    return v if re.fullmatch(r"[\w.-]{1,40}", v) else None


def mode_of(name: str) -> str:
    """A result's mode from its file name, so a listing reads only the answers it shows:
    full-<sha>-<date>.json (a make ci ledger) and <ns>-release-….json (a release's make ci),
    <ns>-targeted-….json, else a ci-fast request."""
    return ("full" if name.startswith("full-") or "-release-" in name
            else "targeted" if "-targeted" in name else "fast")


def check_slug(name: str) -> str:
    """A check's id in the ledger and logs/ci/, as the product's scripts/lib/progress.sh _p_slug() makes it."""
    return re.sub(r"[^a-z0-9]+", "-", name.lower()).rstrip("-")


def parse_check_states(lines) -> list[dict]:
    """Each check's last [STATE] line among `lines` of a run's output (newline-free), in the table's order. The lines
    carry no time: a check's seconds are only known from the ledger, once the run ends."""
    last: dict[str, str] = {}
    for line in lines:
        if m := STATE_LINE.fullmatch(line):
            last[m[2]] = m[1]
    return [{"name": n, "check": check_slug(n), "state": s} for n, s in last.items()]


def parse_ledger(text: str) -> dict:
    """A ledger's key=value lines: its fields, plus checks {slug: {state, seconds}} and facts {slug: text}."""
    led: dict = {"checks": {}, "facts": {}}
    for line in text.splitlines():
        k, sep, val = line.partition("=")
        if not sep:
            continue
        if k.startswith("check_"):
            state, _, secs = val.partition("|")
            led["checks"][k[6:]] = {"state": state, "seconds": int(secs) if secs.isdigit() else None}
        elif k.startswith("fact_"):
            led["facts"][k[5:]] = val
        else:
            led[k] = val
    return led


def history_stats(rows: list[dict]) -> tuple[dict, dict]:
    """What the Labo shows over the listed answers (`rows`: result rows, newest first, each with mode, source, status, wait_s, failed):
    (the waits of the ci-fast runs, the counts of the recent ci-fast ones: runs, red, red rate, the top failing check)."""
    fast = [x for x in rows if x["mode"] == "fast"]
    waits = [x["wait_s"] for x in fast if x["source"] == "run" and x["wait_s"] is not None][::-1]
    runs = [x for x in fast if x["source"] == "run" and x["status"] in ("green", "red")]
    red = sum(x["status"] == "red" for x in runs)
    top = Counter(f["check"] for x in fast for f in x["failed"]).most_common(1)
    return ({"avg_wait_s": round(sum(waits) / len(waits)) if waits else None,
             "median_wait_s": round(median(waits)) if waits else None,
             "last_wait_s": waits[-1] if waits else None,
             "max_wait_s": max(waits) if waits else None, "runs_counted": len(waits)},
            {"fast": len(fast), "runs": len(runs), "red": red,
             "red_rate": round(red / len(runs), 2) if runs else None,
             "top_failing": {"check": top[0][0], "count": top[0][1]} if top else None})


# ---- what the tick's scans ask for ----------------------------------------------------

def iso_ts(s) -> float:
    """An ISO 8601 time as epoch seconds; 0 when absent or unreadable (as old as can be)."""
    try:
        return datetime.fromisoformat(str(s)).timestamp()
    except ValueError:
        return 0.0


def auto_due(pr: dict, results: list[dict], queued: list[dict], now: float, retry_min: int = 60) -> tuple[bool, str]:
    """Whether auto-scan asks for the make ci of an open PR auto/<lot> → main: (due, why). pr: gh's isDraft,
    mergeable and headRefOid, plus `lot` and `has_main` (origin/main is an ancestor of its head); results: the
    queue's answers; queued: the requests waiting and the one running; now: epoch seconds."""
    lot, head = pr["lot"], pr["headRefOid"]
    if pr.get("isDraft"):
        return False, "draft"
    if pr.get("mergeable") == "CONFLICTING":
        return False, "conflicts with main"
    if not pr.get("has_main"):
        return False, "behind origin/main: the tick's sync rebases it first"
    if any(r.get("auto") == lot and r.get("sha") == head for r in queued):
        return False, f"its make ci on {head[:8]} is queued or running"
    mine = [r for r in results if r.get("auto") == lot and r.get("sha") == head]
    if done := next((r for r in mine if r.get("status") in ("green", "red")), None):
        return False, f"{done['status']} on {head[:8]} ({done.get('id')})"   # a red is an issue, never a retry
    last = max((iso_ts(r.get("finished_at")) for r in mine if r.get("status") in ("refused", "error", "stale")), default=None)
    if last is not None and now - last < retry_min * 60:
        return False, f"not verified on {head[:8]} {int((now - last) // 60)} min ago: again after {retry_min} min"
    return True, f"no make ci on {head[:8]} yet" if last is None else f"again on {head[:8]} after {retry_min} min"


def prefetch_due(pr: dict, results: list[dict], queued: list[dict]) -> tuple[bool, str]:
    """Whether prefetch may ask for the ci-fast of an open PR's head, before its review is read: (due, why).
    pr: gh's number, baseRefName, headRefOid, isDraft, mergeable, labels; results: the queue's answers; queued:
    the requests waiting and the one running."""
    n, head, base = pr["number"], pr.get("headRefOid") or "", pr.get("baseRefName") or ""
    if not RM.release_of_branch(base):
        return False, f"base {base or '?'} is not release/<v>"   # a stage waits for the PR under it
    if pr.get("isDraft"):
        return False, "draft"
    if "status:blocked" in {lab.get("name") for lab in pr.get("labels") or []}:
        return False, "status:blocked"
    if pr.get("mergeable") == "CONFLICTING":
        return False, f"conflicts with {base}"
    if not head:
        return False, "no head"
    mine = lambda r: r.get("pr") == n and r.get("sha") == head and r.get("mode") == "fast"   # noqa: E731
    if any(mine(r) for r in queued):
        return False, f"a ci-fast on {head[:8]} is queued or running"
    if done := next((r for r in results if mine(r)), None):
        return False, f"ci-fast {done.get('status')} on {head[:8]} ({done.get('id')})"
    return True, f"no ci-fast on {head[:8]}"


def review_ready(view: dict) -> tuple[bool, str]:
    """Whether the PR's latest Guildery review (bin/pr-review's, or the one bin/sweep carried over a rebase)
    says ready for Director and is newer than its last commit: (ready, why). view: gh's comments and commits."""
    v = VD.read_verdict(view.get("comments"))
    if not v.posted:
        return False, "no Guildery review"
    commits = view.get("commits") or []
    if commits and iso_ts(v.at) < iso_ts(commits[-1].get("committedDate")):
        return False, "commits since its latest Guildery review"
    if v.state != "ready":
        return False, "latest Guildery review is not « ready for Director »"
    return True, "review carried over a rebase" if re.search(r"Guildery review \(reconduite\)", v.body, re.I) else "review ready"
