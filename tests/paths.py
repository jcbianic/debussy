"""paths — per bin/lib module, its path globals, relative to the home: what
tests/support.py tmp_home points into a throwaway home. Not a protected path
(operating/protected-paths): a new module's entry lands like any test."""

PATHS = {
    "asks": {"HOME": ".", "ASKS": "bridge/asks.md", "BRIEFS": "bridge/briefs"},
    "ux": {"DIR": "memory/log/ux"},
    "release_steps": {"HOME": ".", "INBOX": "bridge/inbox", "OUTBOX": "bridge/outbox",
                      "SESSIONS": "runtime/sessions", "GRILLS": "bridge/grills",
                      "REVIEWS": "bridge/release-reviews", "STRAIGHTEN": "bridge/straighten",
                      "ARCHIVES": "bridge/archives"},
    "factory": {"RECORDS": "runtime/sessions", "CLAUDE": ".claude", "OMP": ".omp/agent"},
    "auto_scope": {"HOME": ".", "CATALOGUE": "operating/routines.json", "RUNS": "memory/log/routines.jsonl"},
    "auto_merge": {"HOME": ".", "RESULTS": "runtime/verify/results"},
    "reap": {"HOME": ".", "EVENTS": "memory/log/events"},
}
