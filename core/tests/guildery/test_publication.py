"""Publication: the publish gates of a merged release, at the service tier (a fake GitHub, a fake notes page, a fixed clock, a throwaway home) and the
rule of one pass (`domain.release_publication`) without any."""
import json
import sys
import tempfile
import unittest
from datetime import datetime, timezone
from pathlib import Path

ROOT = next((p for p in Path(__file__).resolve().parents if (p / "guildery.conf").is_file()), Path(__file__).resolve().parents[2])
sys.path.insert(0, str(ROOT / "core/src"))

from guildery.domain import release_publication as R  # noqa: E402
from guildery.repository.github_fake import FakeGithub  # noqa: E402
from guildery.repository.settings import Settings  # noqa: E402
from guildery.repository.state_store import StateStore  # noqa: E402
from guildery.service.ledger import Ledger  # noqa: E402
from guildery.service.publication import Publication  # noqa: E402

V = "1.8.0"
MERGED = "2026-11-02T08:00:00Z"
NOW = datetime(2026, 11, 2, 12, 0, 0, tzinfo=timezone.utc)
RELEASES = "repos/o/r/releases?per_page=20"
MM = {"number": 42, "merged": MERGED}


class Rule(unittest.TestCase):
    """`cross`: one archive, one GitHub release, one page: what is crossed, as the archive must now be written."""

    def cross(self, rec, release=None, page="<html></html>", pipeline=None):
        reads = []

        def read():
            reads.append(1)
            return page
        out = R.cross(pipeline, V, {"merged_main": MM, **rec}, release or {}, NOW, read)
        return out, len(reads)

    def test_a_draft_crosses_packages_only_and_the_look_is_kept(self):
        out, reads = self.cross({"gates": {"merged": MERGED}}, {"created_at": "2026-11-02T09:00:00Z", "draft": True, "published_at": None})
        self.assertEqual(out.gates, (("packages", "2026-11-02T09:00:00Z", 60),))
        self.assertEqual(out.record["gates"], {"merged": MERGED, "packages": "2026-11-02T09:00:00Z"})
        self.assertEqual(out.record["gates_checked"], "2026-11-02T12:00:00Z")
        self.assertEqual(reads, 0)   # the page is read only once published

    def test_published_needs_a_release_that_is_not_a_draft(self):
        rel = {"created_at": "2026-11-02T09:00:00Z", "draft": False, "published_at": "2026-11-02T10:30:00Z"}
        out, _ = self.cross({"gates": {"merged": MERGED, "packages": "x"}}, rel)
        self.assertEqual([g[:2] for g in out.gates], [("published", "2026-11-02T10:30:00Z")])
        out, _ = self.cross({"gates": {"merged": MERGED}}, {**rel, "draft": True})
        self.assertNotIn("published", out.record["gates"])

    def test_live_when_the_page_shows_the_version_only(self):
        rec = {"gates": {"merged": MERGED, "packages": "a", "published": "2026-11-02T10:30:00Z"}}
        out, reads = self.cross(rec, page=f'<main data-version="{V}"></main>')
        self.assertEqual((out.gates, reads), ((("live", "2026-11-02T12:00:00Z", 240),), 1))
        out, _ = self.cross(rec, page='<main data-version="1.7.9"></main>')
        self.assertEqual((out.gates, out.record["gates_checked"]), ((), "2026-11-02T12:00:00Z"))

    def test_an_unreadable_page_keeps_live_and_the_last_check(self):
        rec = {"gates": {"merged": MERGED, "packages": "a", "published": "b"}, "gates_checked": "2026-11-01T00:00:00Z"}
        out, _ = self.cross(rec, page=None)
        self.assertEqual((out.gates, out.record["gates_checked"]), ((), "2026-11-01T00:00:00Z"))

    def test_an_archive_without_gates_is_backfilled_and_never_live(self):
        out, reads = self.cross({}, {"created_at": "2026-11-02T09:00:00Z", "published_at": "2026-11-02T10:00:00Z", "draft": False}, page=f'data-version="{V}"')
        self.assertEqual(set(out.record["gates"]), {"merged", "packages", "published"})
        self.assertEqual((out.record["gates_backfilled"], reads), ("2026-11-02T12:00:00Z", 0))

    def test_only_the_followed_gates_are_crossed(self):
        out, _ = self.cross({}, {"created_at": "2026-11-02T09:00:00Z", "published_at": "2026-11-02T10:00:00Z", "draft": False},
                            pipeline={"gates": ["merged", "published"]})
        self.assertEqual(set(out.record["gates"]), {"merged", "published"})

    def test_without_the_published_gate_live_does_not_wait_for_it(self):
        out, _ = self.cross({"gates": {"merged": MERGED}}, page=f'data-version="{V}"', pipeline={"gates": ["merged", "live"]})
        self.assertEqual([g[0] for g in out.gates], ["live"])

    def test_the_gap_is_written_as_the_page_writes_it(self):
        self.assertEqual([R.gap(s) for s in (0, 2400, 12120, -5)], ["0 min", "40 min", "3 h 22", "0 min"])

    def test_the_announcement_lists_each_gate_with_its_gap(self):
        rec = {"merged_main": MM, "gates": {"merged": MERGED, "packages": "2026-11-02T09:00:00Z", "published": "2026-11-02T10:30:00Z", "live": "2026-11-02T12:00:00Z"}}
        body = R.announcement(V, rec, ("merged", "packages", "published", "live"), "https://notes")
        self.assertIn("Release 1.8.0 en ligne : https://notes la montre. De la merge à la page, 4 h 00.", body)
        self.assertIn("- mergée dans main : 02/11 09:00 (#42)", body)
        self.assertIn("- en ligne : 02/11 13:00, 1 h 30 après (à 10 min près)", body)


class Case(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.home = Path(tmp.name)
        self.path = self.home / f"bridge/archives/{V}.release.json"

    def archive(self, gates="absent", **extra):
        rec = {"version": V, "merged_main": MM, **extra}
        if gates != "absent":
            rec["gates"] = gates
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.path.write_text(json.dumps(rec))

    def make(self, releases, page="<html></html>", pipeline=None):
        settings = Settings.load(ROOT, {"GUILDERY_HOME": str(self.home)})
        store = StateStore(self.home, clock=lambda: NOW)
        if pipeline:
            (self.home / "operating").mkdir(exist_ok=True); (self.home / "core/etc").mkdir(parents=True, exist_ok=True)
            (self.home / "core/etc/pipeline.json").write_text(json.dumps(pipeline))
        self.github = FakeGithub(rest={RELEASES: releases})
        self.pages = []

        def read(url):
            self.pages.append(url)
            return page
        return Publication(store, settings, self.github, Ledger(store, settings, home=self.home, clock=lambda: NOW), home=self.home, repo="o/r",
                           page=read, clock=lambda: NOW)

    def read(self):
        return json.loads(self.path.read_text())

    def events(self):
        return [json.loads(x) for f in (self.home / "memory/log/events").glob("*.jsonl") for x in f.read_text().splitlines()]

    def test_nothing_is_pending_without_an_open_gate(self):
        self.archive({"merged": MERGED, "packages": "a", "published": "b", "live": "c"})
        (self.home / "bridge/archives/auto-2026-11-01.release.json").write_text(json.dumps({"kind": "auto", "merged_main": {"merged": MERGED}}))
        p = self.make([])
        self.assertEqual((p.pending(), p.refresh()), ([], False))
        self.assertEqual(self.github.calls, [])

    def test_a_draft_crosses_packages_then_the_published_release_crosses_published(self):
        self.archive({"merged": MERGED})
        p = self.make([{"tag_name": f"v{V}", "created_at": "2026-11-02T09:00:00Z", "draft": True, "published_at": None}])
        self.assertTrue(p.refresh())
        self.assertEqual(self.read()["gates"], {"merged": MERGED, "packages": "2026-11-02T09:00:00Z"})
        self.assertEqual(self.read()["gates_checked"], "2026-11-02T12:00:00Z")
        self.assertEqual([(e["kind"], e["gate"], e["minutes"]) for e in self.events()], [("release.gate", "packages", 60)])
        p = self.make([{"tag_name": f"v{V}", "created_at": "2026-11-02T09:00:00Z", "draft": False, "published_at": "2026-11-02T10:30:00Z"}])
        p.refresh()
        self.assertEqual(self.read()["gates"]["published"], "2026-11-02T10:30:00Z")
        self.assertNotIn("live", self.read()["gates"])

    def test_live_is_crossed_when_the_page_shows_the_version_and_the_times_are_posted(self):
        self.archive({"merged": MERGED, "packages": "2026-11-02T09:00:00Z", "published": "2026-11-02T10:30:00Z"})
        p = self.make([{"tag_name": f"v{V}"}], page=f'<main data-version="{V}"></main>')
        p.refresh()
        self.assertEqual(self.read()["gates"]["live"], "2026-11-02T12:00:00Z")
        (msg,) = (self.home / "bridge/outbox/sent").glob("*-gates-1.8.0.md")
        head, body = StateStore.frontmatter(msg.read_text())
        self.assertEqual((head["thread"], head["from"], head["release"]), (f"release-{V}", "console", V))
        self.assertIn("De la merge à la page, 4 h 00.", body)
        self.assertEqual(p.pending(), [])

    def test_the_announcement_goes_to_the_current_conversation_of_the_release(self):
        self.archive({"merged": MERGED, "packages": "2026-11-02T09:00:00Z", "published": "2026-11-02T10:30:00Z"})
        conv = self.home / "bridge/conversations"
        conv.mkdir(parents=True)
        (conv / f"release-{V}.json").write_text(json.dumps({"archived": True}))   # the old thread is closed: a new one starts
        p = self.make([{"tag_name": f"v{V}"}], page=f'data-version="{V}"')
        p.refresh()
        (msg,) = (self.home / "bridge/outbox/sent").glob("*-gates-1.8.0.md")
        self.assertEqual(StateStore.frontmatter(msg.read_text())[0]["thread"], f"release-{V}-20261102-130000")

    def test_an_unreadable_page_keeps_live_and_the_last_check(self):
        self.archive({"merged": MERGED, "packages": "a", "published": "b"}, gates_checked="2026-11-01T00:00:00Z")
        self.make([{"tag_name": f"v{V}"}], page=None).refresh()
        self.assertNotIn("live", self.read()["gates"])
        self.assertEqual(self.read()["gates_checked"], "2026-11-01T00:00:00Z")

    def test_a_record_without_gates_is_backfilled_and_never_live(self):
        self.archive()
        p = self.make([{"tag_name": f"v{V}", "created_at": "2026-11-02T09:00:00Z", "published_at": "2026-11-02T10:00:00Z", "draft": False}], page=f'data-version="{V}"')
        p.refresh()
        self.assertEqual(self.read()["gates_backfilled"], "2026-11-02T12:00:00Z")
        self.assertEqual(set(self.read()["gates"]), {"merged", "packages", "published"})
        self.assertEqual((p.pending(), self.pages), ([], []))   # a backfilled archive no longer waits for `live`, and the page was not read

    def test_a_failing_github_changes_nothing(self):
        self.archive({"merged": MERGED})
        before = self.path.read_text()
        p = self.make([])
        self.github.fail = "gh: HTTP 502"
        self.assertTrue(p.refresh())
        self.assertEqual(self.path.read_text(), before)

    def test_only_the_gates_of_the_pipeline_are_followed(self):
        self.archive({"merged": MERGED})
        self.make([{"tag_name": f"v{V}", "created_at": "2026-11-02T09:00:00Z", "published_at": "2026-11-02T10:00:00Z", "draft": False}],
                  pipeline={"gates": ["merged", "published"]}).refresh()
        self.assertEqual(set(self.read()["gates"]), {"merged", "published"})

    def test_the_page_is_read_once_for_several_releases(self):
        self.archive({"merged": MERGED, "packages": "a", "published": "b"})
        other = self.home / "bridge/archives/1.9.0.release.json"
        other.write_text(json.dumps({"version": "1.9.0", "merged_main": MM, "gates": {"merged": MERGED, "packages": "a", "published": "b"}}))
        p = self.make([{"tag_name": f"v{V}"}, {"tag_name": "v1.9.0"}], page="<html>nothing yet</html>")
        p.refresh()
        self.assertEqual(len(self.pages), 1)   # one read for the two releases

    def test_a_pass_already_running_is_not_doubled(self):
        self.archive({"merged": MERGED})
        p = self.make([])
        self.assertTrue(p._lock.acquire(blocking=False))
        self.assertFalse(p.refresh())
        p._lock.release()

    def test_for_tree_builds_on_the_real_adapters_without_touching_them(self):
        p = Publication.for_tree(ROOT, {"GUILDERY_HOME": str(self.home)})
        self.assertEqual(p.pending(), [])


if __name__ == "__main__":
    unittest.main()
