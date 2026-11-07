"""core/etc/workflows.json (proposal 2026-10-05-d25): what item a role works on. The rule that reads it is
guildery.domain.policy (item_for), checked on this same file by tests/guildery/test_policy.py; here, the shipped file
itself: it parses."""
import json
import sys
import unittest

from tests.support import ROOT

sys.path.insert(0, str(ROOT / "core/src"))
from guildery.domain.policy import Policy  # noqa: E402

FILE = ROOT / "core/etc/workflows.json"


class Workflows(unittest.TestCase):
    def setUp(self):
        self.w = json.loads(FILE.read_text())

    def test_shipped_file_is_v1_and_parses(self):
        self.assertEqual(self.w["version"], 1)
        Policy.from_docs(self.w)   # a malformed document raises

    def test_it_holds_only_role_rows(self):
        self.assertEqual(set(self.w) - {"about"}, {"version", "roles"})   # the departments' threads, owners and gestures are gone


if __name__ == "__main__":
    unittest.main()
