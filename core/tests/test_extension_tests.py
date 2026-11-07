"""Every extension of modules.json that has files has its own tests (extensions/<name>/tests/, discovered by bin/test), or says why not.

The mechanism is bin/lib/suite.py's (docs/operating/extensions.md § Les tests d'une extension). An exemption names its reason and goes
when the tests arrive: an exempt extension that has tests is a fault too, so the list cannot rot.
"""
import json
import unittest

from tests.support import ROOT

# module id → why its tests are not (yet) in extensions/<name>/tests/
EXEMPT = {
    "voix": "its tests are still in core/tests (test_voice.py and the gateway's test_voice.py), they move with the voice extension's own pass",
    "discord": "notify and responder are shell entry points whose tests (test_land, test_svc…) live in core/tests; the extension is being removed",
}


def extension_dirs(module):
    """The extensions/<name>/ folders a module's files sit in."""
    return sorted({"/".join(f.split("/")[:2]) for f in module.get("files", []) if f.startswith("extensions/")})


class ExtensionTests(unittest.TestCase):
    modules = json.loads((ROOT / "core/etc/modules.json").read_text())["modules"]

    def has_tests(self, d):
        t = ROOT / d / "tests"
        return (t / "__init__.py").is_file() and any(t.rglob("test_*.py"))

    def test_each_extension_with_files_has_tests_or_a_reason(self):
        for m in self.modules:
            dirs = extension_dirs(m)
            if not m.get("files") or not dirs:
                continue
            with self.subTest(module=m["id"]):
                if m["id"] in EXEMPT:
                    self.assertTrue(EXEMPT[m["id"]].strip(), "an exemption says why")
                    continue
                for d in dirs:
                    self.assertTrue(self.has_tests(d), f"{d}/tests/ (with __init__.py and a test_*.py) is missing, and {m['id']} has no exemption")

    def test_no_exemption_outlives_its_reason(self):
        ids = {m["id"]: m for m in self.modules}
        for mid in EXEMPT:
            with self.subTest(module=mid):
                self.assertIn(mid, ids, "exemption for a module modules.json no longer has")
                self.assertFalse(any(self.has_tests(d) for d in extension_dirs(ids[mid])), "it has tests now: drop the exemption")


if __name__ == "__main__":
    unittest.main()
