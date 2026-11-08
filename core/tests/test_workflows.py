"""core/etc/workflows.json (proposal 2026-10-05-d25): who leads which
conversation and which department a role belongs to. The rules that read it are
guildery.domain.policy (dept_for, holder_for, role_scope), checked on this same
file by tests/guildery/test_policy.py; here, the shipped file itself: it parses,
and every department it names is in this tree's roster."""
import json
import sys
import unittest

from tests.support import ROOT
from roster import roster_path   # bin/lib, on sys.path once tests.support is imported

sys.path.insert(0, str(ROOT / "core/src"))
from guildery.domain.policy import Policy  # noqa: E402

FILE = ROOT / "core/etc/workflows.json"
# The departments of this tree, as its scripts resolve them (bin/lib/roster.py): the
# Guildery's, or an instance's own.
ROSTER = {d["id"] for d in json.loads(roster_path(ROOT).read_text())["departments"]}


class Workflows(unittest.TestCase):
    def setUp(self):
        self.w = json.loads(FILE.read_text())

    def test_shipped_file_is_v1_and_parses(self):
        self.assertEqual(self.w["version"], 1)
        Policy.from_docs(self.w)   # a malformed document raises

    def test_every_department_named_is_in_the_roster(self):
        w = self.w
        named = {("lead", p): k["lead"] for p, k in w["threads"].items() if k["lead"] not in ("owner", "committee")}
        named |= {("voice", p, v): v for p, k in w["threads"].items() for v in k["voices"]}
        named |= {("role", r): d for r, d, _ in w["roles"] if d}
        named |= {("topic_owner", v): v for v in w["topic_owners"]}
        named |= {("gesture", g): v for g, v in w["issue_gestures"].items()}
        self.assertEqual({k: v for k, v in named.items() if v not in ROSTER}, {})


if __name__ == "__main__":
    unittest.main()
