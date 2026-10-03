"""usage_split — what a session's cost went to (improve-2026-10-03-d33).

purpose(role, thread) → one of POSTES, from the session record's role and
thread (runtime/sessions/*.json, the session.start/end events). Rules in
order, the first that matches wins:
  1. role improve-* or thread proposal-*                       → auto-amélioration
  2. role governor without thread (a tick wake), committee,
     compact*, postmortem-*                                     → auto-guidage
  3. thread scope-*/grill-*/release-*/review-*/pr-* (a cadrage
     or grill counts in the release it prepares)                → release
  4. role dept-*, governor (its threads), brief-*               → conversation
  5. role build/review/shaper/grill/release-review/rebase/
     straighten/shots/demo/split/bench/stack/verify             → release
  otherwise                                                     → autre
'autre' is shown, never hidden: a new role prefix lands there until a rule
names it. The $ are the API-equivalent the sessions report, not quota %: the
shares hold, not the amounts.

Read by bin/observe stats (sessions.by_purpose) and bin/console (the « Coût
aujourd'hui » signal). `python3 bin/lib/usage_split.py` runs the table below.
"""
POSTES = ("release", "auto-amélioration", "auto-guidage", "conversation", "autre")
RELEASE_THREADS = ("scope-", "grill-", "release-", "review-", "pr-")
RELEASE_ROLES = ("build", "review", "shaper", "grill", "release-review", "rebase", "straighten",
                 "shots", "demo", "split", "bench", "stack", "verify")


def _family(role: str, *names: str) -> bool:
    return any(role == n or role.startswith(n + "-") for n in names)


def purpose(role: str | None, thread: str | None) -> str:
    role, thread = role or "", thread or ""
    if role.startswith("improve-") or thread.startswith("proposal-"):
        return "auto-amélioration"
    if (role == "governor" and not thread) or role == "committee" or role.startswith(("compact", "postmortem-")):
        return "auto-guidage"
    if thread.startswith(RELEASE_THREADS):
        return "release"
    if _family(role, "dept", "governor") or role.startswith("brief-"):
        return "conversation"
    if _family(role, *RELEASE_ROLES):
        return "release"
    return "autre"


def split(sessions) -> dict:
    """{poste: {n, cost_usd, pct}} over records or session.end events (role,
    thread, cost_usd), postes by decreasing cost; pct of the summed cost."""
    out = {}
    for s in sessions:
        p = out.setdefault(purpose(s.get("role"), s.get("thread")), {"n": 0, "cost_usd": 0.0})
        p["n"] += 1
        p["cost_usd"] += s.get("cost_usd") or 0
    total = sum(p["cost_usd"] for p in out.values())
    return {k: {"n": p["n"], "cost_usd": round(p["cost_usd"], 2),
                "pct": round(100 * p["cost_usd"] / total) if total else 0}
            for k, p in sorted(out.items(), key=lambda kv: -kv[1]["cost_usd"])}


# Real (role, thread) pairs: one per role/thread shape in runtime/sessions on
# 2026-10-03, plus the auto-guidage roles seen earlier (committee, compact,
# postmortem).
TABLE = [
    ("improve-2026-10-03-d1", None, "auto-amélioration"),
    ("dept-ops", "proposal-2026-10-03-d1", "auto-amélioration"),
    ("governor", None, "auto-guidage"),
    ("committee", None, "auto-guidage"),
    ("compact-daily", None, "auto-guidage"),
    ("compact-weekly", None, "auto-guidage"),
    ("postmortem-1.3.10", None, "auto-guidage"),
    ("dept-product", "scope-1.3.11-20261003-000517", "release"),
    ("dept-tech", "scope-1.3.11-20261003-000517", "release"),
    ("dept-marketing", "scope-1.3.12-20261003-000600", "release"),
    ("dept-qa", "scope-1.3.12-20261003-000600", "release"),
    ("dept-product", "grill-1.3.11-20261003-001010", "release"),
    ("dept-data", "grill-1.3.11-20261003-001010", "release"),
    ("dept-security", "grill-1.3.11-20261003-001010", "release"),
    ("dept-design", "grill-1.3.12-20261003-003707", "release"),
    ("dept-marketing", "grill-1.3.12-20261003-003707", "release"),
    ("dept-tech", "grill-1.3.12-20261003-003707", "release"),
    ("dept-qa", "grill-1.3.11", "release"),
    ("governor", "release-1.3.11-20261002-111641", "release"),
    ("governor", "review-1.3.12-20261003-114359", "release"),
    ("governor", "pr-2009-20261003-024020", "release"),
    ("governor", "dept-governor", "conversation"),
    ("governor", "ask-0043e612e3-20261003-010048", "conversation"),
    ("brief-5ab41637d9", None, "conversation"),
    ("build-1948", None, "release"),
    ("build-1952-pr2", None, "release"),
    ("review-1948", None, "release"),
    ("shaper-1069", None, "release"),
    ("shaper-1982-2004", None, "release"),
    ("shaper-1.3.13-vitest", None, "release"),
    ("shaper-mobile-1952-1954-1955", None, "release"),
    ("shaper-ci-tools-1961-1963-2010", None, "release"),
    ("grill-1.3.11", None, "release"),
    ("grill-judge-1.3.13", None, "release"),
    ("release-review-1.3.11", None, "release"),
    ("rebase-1.3.11", None, "release"),
    ("straighten-1.3.11", None, "release"),
    ("shots-1941", None, "release"),
    ("shots-1.3.11", None, "release"),
    ("demo-1979", None, "release"),
    ("split-1979", None, "release"),
    ("bench-2039", None, "release"),
    ("stack-preview-overlay", None, "release"),
    ("--help", None, "autre"),   # bin/guildery spawn --help recorded as a session
]

if __name__ == "__main__":
    bad = [(r, t, want, purpose(r, t)) for r, t, want in TABLE if purpose(r, t) != want]
    for r, t, want, got in bad:
        print(f"FAIL purpose({r!r}, {t!r}) = {got!r}, want {want!r}")
    print(f"{len(TABLE) - len(bad)}/{len(TABLE)} ok")
    raise SystemExit(1 if bad else 0)
