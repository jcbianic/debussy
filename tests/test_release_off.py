"""operating/RELEASE_OFF/<version> (proposal 2026-10-31-d17): a release en pause, one file per
version, its first line the motif. bin/guildery refuses every session of that release (the one
its record would carry: --release, its release-* thread, --resume, the ledger), --force
included, a conversation turn excepted and a session with no known release let through;
bin/console's POST /api/release/line writes and removes the file for an open release only and
state() lists it; bin/release-watch makes no Livraison gesture, no wake and no check pass on it;
bin/verify asks no prefetch onto release/<v> and leaves its queued requests waiting. The
gateway's line-set "release:<v>" is in console2/gateway/tests/test_release_cmd_switch.py."""
import contextlib
import io
import json
import os
import shutil
import subprocess
import tempfile
import time
import unittest
from pathlib import Path
from unittest import mock

from tests.support import ROOT, load_script, tmp_home
from tests.test_doctor import farm, stub

CONSOLE = load_script("console")
RW = load_script("release-watch")
VERIFY = load_script("verify")
V = "1.5.2"
MOTIF = "on revoit le périmètre"
WORDING = f"release {V} en pause (operating/RELEASE_OFF/{V}) : {MOTIF}"


class Spawn(unittest.TestCase):
    """bin/guildery spawn in a throwaway home, claude and omp stubbed: never a real session."""

    def setUp(self):
        self.home = tmp_home(self)
        self.env = {**os.environ, "GUILDERY_HOME": str(self.home), "SECRETS_FILE": str(self.home / "no-secrets.env"),
                    "GUILDERY_CACHE": str(self.home / "cache"), "CLAUDE_CREDENTIALS": str(self.home / "none.json"),
                    "PI_CODING_AGENT_DIR": str(self.home / "omp"), "TZ": "UTC"}
        self.path = farm(self.home / "path", {"omp", "claude", "curl", "gh"})
        stub(self.path, "omp")
        stub(self.path, "claude")
        self.flag = self.home / "operating/RELEASE_OFF" / V
        self.flag.parent.mkdir(parents=True)
        self.flag.write_text(f"  {MOTIF}  \nla seconde ligne n'est pas le motif\n")

    def spawn(self, *args):
        r = subprocess.run([str(ROOT / "bin/guildery"), "spawn", *args], capture_output=True, text=True,
                           env={**self.env, "PATH": str(self.path)}, timeout=60)
        if r.returncode == 0:   # the runner finishes before the home goes
            rec = self.home / "runtime/sessions" / f"{r.stdout.strip()}.json"
            for _ in range(150):
                if json.loads(rec.read_text())["status"] != "running":
                    break
                time.sleep(0.1)
        return r

    def files(self) -> list:
        return sorted(p.name for p in (self.home / "runtime/sessions").glob("*"))

    def test_refused_force_included_then_accepted_once_lifted(self):
        r = self.spawn("grill-x", "--release", f"release/{V}", "--force", "--force-unknown", "--", "grill it")
        self.assertEqual(r.returncode, 3, r.stderr)
        self.assertIn(f"refusing to spawn grill-x: {WORDING}", r.stderr)
        self.assertEqual(self.files(), [], "no record, no prompt left")
        self.flag.unlink()
        r = self.spawn("grill-x", "--release", V, "--force", "--force-unknown", "--", "grill it")
        self.assertEqual(r.returncode, 0, r.stderr)
        rec = json.loads((self.home / "runtime/sessions" / f"{r.stdout.strip()}.json").read_text())
        self.assertEqual(rec["release"], V)

    def test_release_from_the_ledger_refused(self):
        old = "0123abcd-0000-4000-8000-0123456789ab"
        (self.home / "runtime/sessions" / f"{old}.json").write_text(json.dumps(
            {"id": old, "role": "builder-y", "status": "done", "scope": {"items": ["pr-12"], "release": V},
             "started_at": "2001-01-01T00:00:00+00:00"}))
        r = self.spawn("builder-z", "--item", "pr-12", "--force", "--force-unknown", "--", "fix it")
        self.assertEqual(r.returncode, 3, r.stderr)
        self.assertIn(WORDING, r.stderr)

    def test_conversation_turn_passes(self):
        r = self.spawn("converse-x", "--thread", f"release-{V}-20261101-000000", "--force", "--force-unknown", "--", "où en est-on ?")
        self.assertEqual(r.returncode, 0, r.stderr)
        rec = json.loads((self.home / "runtime/sessions" / f"{r.stdout.strip()}.json").read_text())
        self.assertEqual(rec["release"], V)

    def test_session_without_a_known_release_passes(self):
        r = self.spawn("doctor-check", "--force", "--force-unknown", "--", "nothing")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertNotIn("RELEASE_OFF", r.stderr)

    def test_another_release_not_refused(self):
        r = self.spawn("grill-x", "--release", "1.5.3", "--force", "--force-unknown", "--", "grill it")
        self.assertEqual(r.returncode, 0, r.stderr)


class ConsoleLine(unittest.TestCase):
    """bin/console act("/api/release/line") and state()'s release_off."""

    def setUp(self):
        self.home = tmp_home(self)
        for g, v in (("RELEASE_OFF", self.home / "operating/RELEASE_OFF"),
                     ("CACHE", {**CONSOLE.CACHE, "gh": [{"version": V}, {"version": "auto-2026-10-31"}]})):
            p = mock.patch.object(CONSOLE, g, v)
            p.start()
            self.addCleanup(p.stop)
        p = mock.patch.object(CONSOLE.STATE, "bump", lambda: None)
        p.start()
        self.addCleanup(p.stop)
        self.flag = self.home / "operating/RELEASE_OFF" / V

    def test_pause_then_relaunch(self):
        self.assertEqual(CONSOLE.act("/api/release/line", {"version": V, "off": True}), {"release_off": True})
        motif = self.flag.read_text().splitlines()[0]
        self.assertTrue(motif.startswith(f"release {V} en pause par le Director via la console "), motif)
        self.assertEqual(CONSOLE.release_off(), {V: motif})
        self.assertEqual(CONSOLE.act("/api/release/line", {"version": V, "off": False}), {"release_off": False})
        self.assertFalse(self.flag.exists())
        self.assertEqual(CONSOLE.release_off(), {})

    def test_a_lot_is_a_line_too(self):
        self.assertEqual(CONSOLE.act("/api/release/line", {"version": "auto-2026-10-31", "off": True}), {"release_off": True})

    def test_unknown_or_merged_version_refused(self):
        for v in ("1.4.0", "", "../PAUSE"):
            with self.subTest(v=v):
                with self.assertRaises(ValueError) as e:
                    CONSOLE.act("/api/release/line", {"version": v, "off": True})
                self.assertEqual(str(e.exception), "release inconnue ou déjà mergée dans main")
        self.assertFalse((self.home / "operating/RELEASE_OFF").exists())


class ReleaseWatch(unittest.TestCase):
    """bin/release-watch scan and check skip a release en pause."""

    def setUp(self):
        self.home = tmp_home(self)
        rt = self.home / "runtime"
        self.off = self.home / "operating/RELEASE_OFF"
        for g, p in {"RUNTIME": rt, "STATE": rt / "release-watch", "VERIFY": rt / "verify",
                     "EVENTS": self.home / "memory/log/events", "RELEASE_OFF": self.off}.items():
            self.patch(RW, g, p)
        self.close, self.spawn, self.box = mock.Mock(), mock.Mock(return_value=(0, "sid")), mock.Mock(return_value=[])
        self.patch(RW, "prs_to_main", lambda: {V: {"number": 2400, "headRefOid": "a" * 40}})
        self.patch(RW, "close", self.close)
        self.patch(RW, "spawn", self.spawn)
        self.patch(RW, "verify_of", lambda v: ([], []))
        self.patch(RW, "stack_of", lambda v: None)
        self.patch(RW, "head_release", lambda: (V, V, "a" * 40))
        self.patch(RW.RS, "running_records", lambda: [{"role": RW.role(V)}])   # its run goes on: no wake either way
        self.patch(RW.RS, "box_messages", self.box)
        out = contextlib.redirect_stdout(io.StringIO())
        self.out = out.__enter__()
        self.addCleanup(out.__exit__, None, None, None)

    def patch(self, obj, name, value):
        p = mock.patch.object(obj, name, value)
        p.start()
        self.addCleanup(p.stop)

    def pause(self):
        self.off.mkdir(parents=True)
        (self.off / V).write_text(f"{MOTIF}\n")

    def test_scan_makes_no_gesture_on_a_release_en_pause(self):
        self.pause()
        RW.scan()
        self.close.assert_not_called()
        self.spawn.assert_not_called()
        self.assertIn(f"release-watch {V}: en pause (operating/RELEASE_OFF/{V}) : {MOTIF}", self.out.getvalue())
        (self.off / V).unlink()
        RW.scan()
        self.close.assert_called_once()

    def test_check_passes_over_a_release_en_pause(self):
        self.pause()
        RW.check(dry=True)
        self.box.assert_not_called()
        self.assertIn(f"release-watch check {V}: en pause", self.out.getvalue())


class Verify(unittest.TestCase):
    """bin/verify: a release en pause's requests wait in the queue; no prefetch onto it."""

    def setUp(self):
        root = Path(tempfile.mkdtemp(prefix="guildery-test-"))
        self.addCleanup(shutil.rmtree, root, True)
        v = root / "runtime/verify"
        for d in ("queue", "results", "logs"):
            (v / d).mkdir(parents=True)
        self.root, self.queue, self.off = root, v / "queue", root / "operating/RELEASE_OFF"
        self.gh_calls: list[tuple] = []
        self.head = "c" * 40
        self.prs = [{"number": 5, "baseRefName": f"release/{V}", "headRefName": "pr-5", "headRefOid": self.head,
                     "isDraft": False, "mergeable": "MERGEABLE", "labels": []}]
        (root / "inklyne/.claude/worktrees/pr-5").mkdir(parents=True)
        for name, val in {"RUNTIME": root / "runtime", "QUEUE": self.queue, "RESULTS": v / "results",
                          "CURRENT": v / "current.json", "QLOCK": v / "queue.lock", "RELEASE_OFF": self.off,
                          "INKLYNE": root / "inklyne", "kick_worker": mock.Mock(), "gh_json": self.gh,
                          "lane_busy": lambda: None, "is_dirty": lambda wt: False,
                          "git": lambda wt, *a: subprocess.CompletedProcess(a, 0, self.head + "\n", "")}.items():
            p = mock.patch.object(VERIFY, name, val)
            p.start()
            self.addCleanup(p.stop)
        err = contextlib.redirect_stderr(io.StringIO())
        err.__enter__()
        self.addCleanup(err.__exit__, None, None, None)
        self.off.mkdir(parents=True)
        (self.off / V).write_text(f"{MOTIF}\n")

    def gh(self, *args):
        self.gh_calls.append(args)
        return self.prs if args[:2] == ("pr", "list") else None   # pr view: unreadable, the PR is left

    def put(self, rid: str, **req):
        (self.queue / f"{rid}.json").write_text(json.dumps({"id": rid, "sha": "d" * 40, **req}))

    def test_its_requests_wait_in_the_queue(self):
        self.put(f"1-release-{V}-dddddddd", release=V, mode="full")
        self.put("2-pr5-dddddddd", pr=5, mode="fast", base=f"release/{V}")
        self.put("3-pr9-dddddddd", pr=9, mode="fast")
        self.assertEqual(VERIFY.dequeue()["id"], "3-pr9-dddddddd")
        self.assertIsNone(VERIFY.dequeue())
        self.assertEqual(sorted(p.stem for p in self.queue.glob("*.json")), [f"1-release-{V}-dddddddd", "2-pr5-dddddddd"])
        (self.off / V).unlink()
        self.assertEqual(VERIFY.dequeue()["id"], f"1-release-{V}-dddddddd")

    def test_no_prefetch_onto_it(self):
        VERIFY.prefetch()
        self.assertEqual([a[:2] for a in self.gh_calls], [("pr", "list")], "its PR was not even read")
        (self.off / V).unlink()
        VERIFY.prefetch()
        self.assertIn(("pr", "view", "5", "--json", "comments,commits"), self.gh_calls)


if __name__ == "__main__":
    unittest.main()
