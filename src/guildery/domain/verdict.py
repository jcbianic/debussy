"""verdict: what the verdicts on a PR say, and whether a script may merge it.

Pure rules, no I/O. Two kinds of verdict meet on a release PR:

- the Guildery's review, a PR comment headed `Guildery review` (a `#` heading
  tolerated) whose `verdict` line says `ready for Director`, `needs fixes` or
  `blocked by base` (read_verdict);
- the Director's console verdicts (`approve`, `hold`, `changes`, ...), messages
  of his in bridge/inbox: may_merge says whether his latest approve lets
  bin/release-merge and bin/tick merge without the governor (merge_refusals
  says why not).

Public interface: read_verdict, is_review, is_guildery_post, may_merge,
merge_refusals.
"""
from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import datetime, timezone

_REVIEW = re.compile(r"^\s*#*\s*Guildery review", re.I)
_MARKER = "<!-- guildery -->"   # what bin/sweep's reposts carry besides a review heading
_NO_BLOCKER = re.compile(r"\b(0|no|zero|none|aucun)\b[^.\n]{0,20}\bblockers?\b|\bblockers?\b\W{0,5}(0|none)\b"
                         r"|\bnot\s+(a\s+|any\s+)?blockers?\b", re.I)
_NOTE = re.compile(r"^Note : ", re.M)   # an approve with a note: the governor reads it (bin/tick)
STOPS = ("hold", "changes")   # a verdict of his that takes an approve back


def is_review(body: str) -> bool:
    """A PR comment that is a Guildery review (by its heading)."""
    return bool(_REVIEW.match(body or ""))


def is_guildery_post(body: str) -> bool:
    """A PR comment the Guildery wrote: a review, or one carrying the marker
    (anything else on a PR is the Director's: everything runs as his account)."""
    return is_review(body) or _MARKER in (body or "")


@dataclass(frozen=True)
class Verdict:
    """The latest Guildery review of a PR. `state`: none (no review),
    needs fixes, blocked by base, ready (`ready for Director`), or unclear (a
    review whose verdict line says none of these). `at`: the comment's
    createdAt as posted. `blockers`: lines naming a blocker, « 0 blocker » and
    « not a blocker » aside."""
    state: str = "none"
    at: str = ""
    body: str = ""
    blockers: int = 0

    @property
    def posted(self) -> bool:
        return self.state != "none"

    @property
    def at_epoch(self) -> float:
        """`at` as epoch seconds; 0 when absent or unreadable (as old as can be)."""
        try:
            t = datetime.fromisoformat(self.at.replace("Z", "+00:00"))
        except ValueError:
            return 0.0
        return (t if t.tzinfo else t.replace(tzinfo=timezone.utc)).timestamp()

    @property
    def label(self) -> str:
        """The three-way label of bin/observe and bin/sweep: needs fixes,
        blocked by base, else ready (an unclear review counts as ready there)."""
        return "ready" if self.state in ("ready", "unclear") else self.state


def read_verdict(comments) -> Verdict:
    """The verdict of the latest Guildery review among a PR's comments (dicts
    with `body`, `createdAt`, oldest first, as gh gives them). Needs fixes wins
    over blocked by base, which wins over ready: a body saying several is read
    at its strictest."""
    revs = [c for c in comments or [] if is_review(c.get("body") or "")]
    if not revs:
        return Verdict()
    c = revs[-1]
    body = c.get("body") or ""
    if re.search(r"verdict.*needs fixes", body, re.I):
        state = "needs fixes"
    elif re.search(r"verdict.*blocked by base", body, re.I):
        state = "blocked by base"
    elif re.search(r"verdict\W*ready for director", body, re.I):
        state = "ready"
    else:
        state = "unclear"
    n = sum(1 for line in body.splitlines() if re.search(r"\bblockers?\b", line, re.I) and not _NO_BLOCKER.search(line))
    return Verdict(state, str(c.get("createdAt") or ""), body, n)


def _iso(t: float) -> str:
    return datetime.fromtimestamp(t, timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def merge_refusals(said, *, pr=None, notes_block: bool = True) -> list[str]:
    """Why the Director's verdicts do not let a script merge: empty = they do.
    `said`: his verdicts on the PR, oldest first, dicts {verdict, at (epoch),
    body}. His latest approve must stand (no hold or changes newer), and carry no
    `Note : ` line (an approve with a note is the governor's to read, as bin/tick
    leaves it); `notes_block=False` ignores the note; `pr` names the PR in the text."""
    why: list[str] = []
    approves = [v for v in said if v["verdict"] == "approve"]
    if not approves:
        return [f"no approve from the Director on {'#' + str(pr) if pr else 'this PR'} (console verdict)"]
    last = approves[-1]
    for v in said:
        if v["verdict"] in STOPS and v["at"] > last["at"]:
            why.append(f"his {v['verdict']} of {_iso(v['at'])} is newer than the approve of {_iso(last['at'])}")
    if notes_block and _NOTE.search(last.get("body") or ""):
        why.append(f"his approve of {_iso(last['at'])} carries a note: the governor reads it")
    return why


def may_merge(said, *, notes_block: bool = True) -> bool:
    """Whether the Director's verdicts let a script merge (see merge_refusals)."""
    return not merge_refusals(said, notes_block=notes_block)
