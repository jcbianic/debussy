"""bin/console /api/issue/new (proposal 2026-10-19-d6): « ＋ Nouvelle issue »
creates his issue on inklyne with `gh issue create`, typed, in an open
release's milestone or none (never a lot), and only with a milestone tells
Product in the cadrage's conversation. A gh shim on PATH logs every call: no
issue ever reaches GitHub."""
import json
import os
import shutil
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from tests.support import load_script, tmp_home, ice

CONSOLE = load_script("console")

GH = """#!/usr/bin/env python3
import json, os, sys
with open(os.environ["GH_LOG"], "a") as f:
    f.write(json.dumps(sys.argv[1:]) + "\\n")
if os.environ.get("GH_FAIL"):
    print("could not add label: 'type:bug' not found", file=sys.stderr)
    sys.exit(1)
print("https://github.com/jcbianic/inklyne/issues/2650")
"""

RELEASES = [
    {"version": "1.4.3", "branch": "release/1.4.3", "milestone": {"title": "1.4.3"}},
    {"version": "auto-2026-10-19-1", "branch": "auto/2026-10-19-1", "kind": "auto", "milestone": None},
    {"version": "deps-2026-10", "branch": "deps/2026-10", "kind": "deps", "milestone": None},
]


@ice
class IssueNew(unittest.TestCase):
    def setUp(self):
        self.home = home = tmp_home(self)
        stubs = Path(tempfile.mkdtemp(prefix="guildery-test-gh-"))
        self.addCleanup(shutil.rmtree, stubs, True)
        (stubs / "gh").write_text(GH)
        (stubs / "gh").chmod(0o755)
        self.log = stubs / "gh.log"
        p = mock.patch.dict(os.environ, {"PATH": f"{stubs}:{os.environ['PATH']}", "GH_LOG": str(self.log)})
        p.start()
        self.addCleanup(p.stop)
        self.refreshed = []
        for g, v in (("HOME", home), ("INBOX", home / "bridge/inbox"), ("OUTBOX", home / "bridge/outbox"),
                     ("LOG", home / "memory/log"), ("wake", lambda: None),
                     ("refresh_gh", lambda: self.refreshed.append(1))):
            p = mock.patch.object(CONSOLE, g, v)
            p.start()
            self.addCleanup(p.stop)
        p = mock.patch.dict(CONSOLE.CACHE, {"gh": RELEASES})
        p.start()
        self.addCleanup(p.stop)

    def new(self, **d) -> dict:
        return CONSOLE.act("/api/issue/new", {"title": "L'export PDF perd la marge", "body": "Constat.", "type": "bug"} | d)

    def gh_calls(self) -> list:
        return [json.loads(line) for line in self.log.read_text().splitlines()] if self.log.exists() else []

    def events(self) -> list:
        return [json.loads(line) for f in sorted((self.home / "memory/log/events").glob("*.jsonl"))
                for line in f.read_text().splitlines()]

    def flag(self, args: list, name: str):
        return args[args.index(name) + 1] if name in args else None

    def test_without_milestone(self):
        self.assertEqual(self.new(), {"ok": True, "number": 2650, "url": "https://github.com/jcbianic/inklyne/issues/2650"})
        [args] = self.gh_calls()
        self.assertEqual(args[:4], ["issue", "create", "-R", CONSOLE.REPO])
        self.assertEqual((self.flag(args, "--title"), self.flag(args, "--label")), ("L'export PDF perd la marge", "type:bug"))
        self.assertNotIn("--milestone", args)
        body = self.flag(args, "--body")
        self.assertTrue(body.startswith("Constat.\n"))
        self.assertRegex(body.splitlines()[-1], r"^Créée par le Director depuis la console, \d{4}-\d\d-\d\d ")
        self.assertNotIn("Entrée au milestone", body)
        self.assertEqual(CONSOLE.messages(), [])   # no milestone: nothing to Product
        [ev] = self.events()
        self.assertEqual((ev["kind"], ev["number"], ev["version"], ev["type"]), ("issue.new", 2650, "", "bug"))
        self.assertEqual(self.refreshed, [1])

    def test_with_milestone_tells_product(self):
        self.new(version="1.4.3", type="feature")
        [args] = self.gh_calls()
        self.assertEqual((self.flag(args, "--milestone"), self.flag(args, "--label")), ("1.4.3", "type:feature"))
        self.assertEqual(self.flag(args, "--body").splitlines()[-1], "Entrée au milestone 1.4.3 : placée par le Director (console).")
        [m] = CONSOLE.messages()
        self.assertEqual((m["to"], m["thread"], m["release"]), ("product", "scope-1.4.3", "1.4.3"))
        self.assertIn("J'ai créé #2650 « L'export PDF perd la marge » et je l'ai mise au milestone 1.4.3 : range-la dans le cadrage.", m["body"])
        self.assertEqual(self.events()[0]["version"], "1.4.3")

    def test_refused_before_github(self):
        for d, why in (({"version": "1.9.9"}, "release inconnue"), ({"version": "auto-2026-10-19-1"}, "auto-2026-10-19-1"),
                       ({"version": "deps-2026-10"}, "deps-2026-10"), ({"type": "docs"}, "type inconnu"),
                       ({"type": ""}, "type inconnu"), ({"title": "  "}, "titre requis"),
                       ({"title": "deux\nlignes"}, "une ligne"), ({"title": "x" * 201}, "titre trop long"),
                       ({"body": "x" * 20001}, "description trop longue")):
            with self.subTest(d=d), self.assertRaisesRegex(ValueError, why):
                self.new(**d)
        self.assertEqual(self.gh_calls(), [])
        self.assertEqual((CONSOLE.messages(), self.events(), self.refreshed), ([], [], []))

    def test_github_refusal(self):
        with mock.patch.dict(os.environ, {"GH_FAIL": "1"}), self.assertRaisesRegex(ValueError, r"^GitHub : could not add label"):
            self.new(version="1.4.3")
        self.assertEqual((CONSOLE.messages(), self.events()), ([], []))


if __name__ == "__main__":
    unittest.main()
