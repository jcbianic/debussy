"""bin/console /api/gates/check (proposal 2026-10-06-d38): his click on a
release's gate runs a pass over that record at once; a record archived before
the gates were followed never gets `gates.live` (the time it went live is
unknown), only `live_seen`, what the notes page showed at the click."""
import json
import unittest
from unittest import mock

from tests.support import load_script, tmp_home

CONSOLE = load_script("console")
RS = CONSOLE.RS
MERGED = {"number": 900, "merged": "2026-10-06T13:27:00Z", "url": "https://github.com/x/y/pull/900"}


class GatesCheck(unittest.TestCase):
    def setUp(self):
        tmp_home(self)
        self.events, self.messages = [], []
        self.releases, self.page = [], ""
        for g, v in (("GATES", CONSOLE.GATES_ALL), ("gh", lambda *a, **k: self.releases),
                     ("release_notes_page", lambda: self.page),
                     ("log_event", lambda kind, **d: self.events.append((kind, d))),
                     ("gates_message", lambda v, mm, g: self.messages.append(v))):
            p = mock.patch.object(CONSOLE, g, v)
            p.start()
            self.addCleanup(p.stop)
        p = mock.patch.object(CONSOLE.STATE, "bump", lambda: None)
        p.start()
        self.addCleanup(p.stop)

    def put(self, v: str, **rec) -> None:
        (RS.ARCHIVES / f"{v}.release.json").write_text(json.dumps({"version": v, "merged_main": MERGED} | rec))

    def rec(self, v: str) -> dict:
        return json.loads((RS.ARCHIVES / f"{v}.release.json").read_text())

    def check(self, v: str) -> dict:
        CONSOLE.act("/api/gates/check", {"version": v})
        return self.rec(v)

    def test_crosses_a_gate_github_shows(self):
        self.put("1.3.12", gates={"merged": MERGED["merged"]})
        self.releases = [{"tag_name": "v1.3.12", "draft": True, "created_at": "2026-10-06T16:00:00Z", "published_at": None}]
        rec = self.check("1.3.12")
        self.assertEqual(rec["gates"], {"merged": MERGED["merged"], "packages": "2026-10-06T16:00:00Z"})
        self.assertIn("gates_checked", rec)
        self.assertEqual([(k, d["gate"]) for k, d in self.events], [("release.gate", "packages")])
        self.assertNotIn("live_seen", rec)
        [a] = CONSOLE.archives_view(set())
        self.assertTrue(a["gates_open"])   # published and live still open: it stays in « Vers la prod »

    def test_live_closes_the_gates(self):
        self.put("1.3.12", gates={"merged": MERGED["merged"], "packages": "2026-10-06T16:00:00Z"})
        self.releases = [{"tag_name": "v1.3.12", "draft": False, "created_at": "2026-10-06T16:00:00Z",
                          "published_at": "2026-10-06T17:00:00Z"}]
        self.page = '<main data-version="1.3.12">'
        rec = self.check("1.3.12")
        self.assertEqual(set(rec["gates"]), set(CONSOLE.GATES_ALL))
        self.assertEqual(self.messages, ["1.3.12"])
        [a] = CONSOLE.archives_view(set())
        self.assertFalse(a["gates_open"])

    def test_backfill_never_gets_live(self):
        self.put("1.3.10")   # archived before the gates were followed
        self.releases = [{"tag_name": "v1.3.10", "draft": False, "created_at": "2026-10-02T10:00:00Z",
                          "published_at": "2026-10-02T11:00:00Z"}]
        self.page = '<main data-version="1.3.10">'
        rec = self.check("1.3.10")
        self.assertEqual(set(rec["gates"]), {"merged", "packages", "published"})
        self.assertIn("gates_backfilled", rec)
        self.assertTrue(rec["live_seen"]["seen"])
        self.assertNotIn("live", [d["gate"] for _, d in self.events])
        self.assertEqual(self.messages, [])
        rec = self.check("1.3.10")   # a second click: still no `live`, whatever the page shows
        self.assertNotIn("live", rec["gates"])
        self.assertNotIn("live", [d["gate"] for _, d in self.events])

    def test_live_seen_follows_the_page(self):
        g = {"merged": MERGED["merged"], "packages": "2026-10-02T10:00:00Z", "published": "2026-10-02T11:00:00Z"}
        self.put("1.3.11", gates=g, gates_backfilled="2026-10-04T20:10:00Z")
        self.page = '<main data-version="1.3.12">'
        self.assertFalse(self.check("1.3.11")["live_seen"]["seen"])
        self.page = '<main data-version="1.3.11">'
        self.assertTrue(self.check("1.3.11")["live_seen"]["seen"])
        self.page = None   # unreadable: said, and the last reading kept
        with self.assertRaises(ValueError):
            self.check("1.3.11")
        self.assertTrue(self.rec("1.3.11")["live_seen"]["seen"])
        self.assertEqual(self.rec("1.3.11")["gates"], g)

    def test_one_check_at_a_time(self):
        self.put("1.3.12", gates={"merged": MERGED["merged"]})
        self.releases = [{"tag_name": "v1.3.12", "draft": True, "created_at": "2026-10-06T16:00:00Z"}]
        with CONSOLE.GATES_LOCK, self.assertRaisesRegex(ValueError, "déjà en cours"):
            self.check("1.3.12")
        self.assertEqual(self.rec("1.3.12")["gates"], {"merged": MERGED["merged"]})


if __name__ == "__main__":
    unittest.main()
