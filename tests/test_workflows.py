"""operating/workflows.json (proposal 2026-10-05-d25): who leads which
conversation and which department a role belongs to. The rules that read it are
guildery.domain.policy (dept_for, holder_for, role_scope), checked on this same
file by tests/guildery/test_policy.py; here, the shipped file itself: it parses,
and every department it names is in this tree's roster."""
import json
import sys
import unittest

from tests.support import ROOT
from roster import roster_path   # bin/lib, on sys.path once tests.support is imported

sys.path.insert(0, str(ROOT / "src"))
from guildery.domain.policy import Policy  # noqa: E402

FILE = ROOT / "operating/workflows.json"
# The departments of this tree, as its scripts resolve them (bin/lib/roster.py): the
# Guildery's, or an instance's cut by bin/instance-new --depts (operating/instances.md § 3).
ROSTER = {d["id"] for d in json.loads(roster_path(ROOT).read_text())["departments"]}


def cut(w: dict, ids: set) -> dict:
    """w named only by the departments ids, by bin/instance-new's rule (tests/test_instance_new.py, frozen with
    the fork model): a thread led by another dropped (owner and committee stay), voices, topic owners and
    gestures of another removed, a role row of another dropped or, if it maps an item, kept without its department."""
    return dict(w,
                threads={p: dict(k, voices=[v for v in k["voices"] if v in ids]) for p, k in w["threads"].items()
                         if k["lead"] in ("owner", "committee") or k["lead"] in ids},
                roles=[r if r[1] is None or r[1] in ids else [r[0], None, r[2]] for r in w["roles"]
                       if r[1] is None or r[1] in ids or r[2] is not None],
                topic_owners=[v for v in w["topic_owners"] if v in ids],
                issue_gestures={g: v for g, v in w["issue_gestures"].items() if v in ids})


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
