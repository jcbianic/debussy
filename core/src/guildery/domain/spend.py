"""spend: what a session's cost went to (stdlib only)."""
from __future__ import annotations

from typing import Optional

# What a session's cost went to, the rules of bin/lib/usage_split.py (kept in step by tests/guildery/test_ledger.py,
# which runs that module's TABLE through here). First that matches wins; "autre" is shown, never hidden.
RELEASE_THREADS = ("scope-", "grill-", "release-", "review-", "pr-")
RELEASE_ROLES = ("build", "review", "shaper", "grill", "release-review", "rebase", "straighten",
                 "shots", "demo", "split", "bench", "stack", "verify")


def _is_family(role: str, *names: str) -> bool:
    return any(role == n or role.startswith(n + "-") for n in names)


def purpose(role: Optional[str], thread: Optional[str]) -> str:
    role, thread = role or "", thread or ""
    if role.startswith("improve-") or thread.startswith("proposal-"):
        return "auto-amélioration"
    if (role == "governor" and not thread) or role == "committee" or role.startswith(("compact", "postmortem-")):
        return "auto-guidage"
    if thread.startswith(RELEASE_THREADS):
        return "release"
    if _is_family(role, "dept", "governor") or role.startswith("brief-"):
        return "conversation"
    if _is_family(role, *RELEASE_ROLES):
        return "release"
    return "autre"
