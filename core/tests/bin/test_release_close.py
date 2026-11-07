"""bin/release-watch close (improve-2026-10-08-d18): the Livraison moves on by
script, each gesture at most once per head of the branch: the final make ci
asked of the queue (one relaunch after an `error` on the head), the notes
asked of the governor in straighten-<v>, each with its console marker, an
event and a line of the Release Manager's next wake. bin/verify is a stub
script, gh, git and bin/conversation are stubbed: nothing reaches the queue,
GitHub or a session."""
import contextlib
import io
import json
import stat
import unittest
from pathlib import Path
from unittest import mock

from tests.support import load_script, tmp_home

RW = load_script("release-watch")
RS = RW.RS
from guildery.repository.github_fake import FakeGithub   # noqa: E402  (src/ is on sys.path since release_steps)


class Onto(FakeGithub):
    """The PRs open onto the release (`test.onto`) and its open issues (`test.issues`), as the test sets them."""

    def __init__(self, test):
        super().__init__("o/r")
        self.test = test

    def prs(self, **kw):
        return [{"number": n} for n in self.test.onto]

    def issues(self, **kw):
        return self.test.issues

V = "1.3.14"
H1, H2 = "a" * 40, "b" * 40
NOTES_LAST = "n" * 40
STUB = """#!/usr/bin/env bash
printf '%s|%s\\n' "$*" "$GUILDERY_SESSION_ID" >> "{calls}"
rc=$(cat "{rc}" 2>/dev/null || echo 0)
if [ "$rc" = 0 ]; then printf '{{"id": "1-release-%s-aaaaaaaa", "status": "queued"}}\\n' "$2"
else echo "verify: refused: worktree x has a local commit" >&2; fi
exit "$rc"
"""


class Close(unittest.TestCase):
    def setUp(self):
        self.home = tmp_home(self)
        rt = self.home / "runtime"
        for g, p in {"RUNTIME": rt, "STATE": rt / "release-watch", "VERIFY": rt / "verify",
                     "EVENTS": self.home / "memory/log/events", "PAUSE": self.home / "operating/PAUSE",
                     "NO_VERIFY": self.home / "operating/NO_VERIFY"}.items():
            self.patch(RW, g, p)
        c = mock.patch.dict(RW.C, {"PRODUCT_REPO": "o/r", "PRODUCT_DIR": str(self.home / "none")})
        c.start()
        self.addCleanup(c.stop)
        self.calls, self.rc = self.home / "verify.calls", self.home / "verify.rc"
        stub = self.home / "verify-stub"
        stub.write_text(STUB.format(calls=self.calls, rc=self.rc))
        stub.chmod(stub.stat().st_mode | stat.S_IXUSR)
        self.patch(RW, "VERIFY_BIN", stub)
        self.onto, self.issues = [], []
        self.notes = {"missing": [], "last": NOTES_LAST, "after": []}
        self.patch(RW, "GH", Onto(self))
        self.patch(RW, "run", lambda args: "")   # bin/conversation: no current thread
        self.patch(RW, "behind_main", lambda head: False)
        self.patch(RS, "notes_after", lambda head, ver, checkout: dict(self.notes))
        self.patch(RS, "milestone", lambda repo, v: v)
        (self.home / f"bridge/release-reviews/{V}.json").write_text(json.dumps({"findings": []}))
        self.st = {}
        out = contextlib.redirect_stdout(io.StringIO())
        out.__enter__()
        self.addCleanup(out.__exit__, None, None, None)

    def patch(self, obj, name, value):
        p = mock.patch.object(obj, name, value)
        p.start()
        self.addCleanup(p.stop)

    def close(self, head=H1):
        RW.close(V, {"number": 2400, "headRefOid": head, "isDraft": False, "mergeable": "MERGEABLE"}, self.st, [])

    def verify_calls(self) -> list[str]:
        return self.calls.read_text().splitlines() if self.calls.exists() else []

    def events(self) -> list[dict]:
        return [json.loads(line) for f in sorted((self.home / "memory/log/events").glob("*.jsonl"))
                for line in f.read_text().splitlines()]

    def result(self, status, sha=H1, n=1):
        p = self.home / f"runtime/verify/results/{n}-release-{V}-{sha[:8]}.json"
        p.write_text(json.dumps({"id": p.stem, "release": V, "sha": sha, "status": status,
                                 "finished_at": f"2026-10-08T1{n}:00:00+00:00"}))

    def inbox(self) -> list[Path]:
        return sorted((self.home / "bridge/inbox").glob("*.md"))

    def test_make_ci_asked_once_per_head(self):
        self.close()
        self.assertEqual(self.verify_calls(), [f"release {V} --no-wait|release-watch"])
        marker = json.loads((self.home / f"bridge/straighten/{V}.ci.json").read_text())
        self.assertEqual(marker["head"], H1)   # « Demander le make ci final » greys on this head
        ev = self.events()
        self.assertEqual([(e["kind"], e["version"], e["head"], e["ok"]) for e in ev],
                         [("release.close.ci", V, H1, True)])
        self.assertEqual(ev[0]["id"], f"1-release-{V}-aaaaaaaa")
        self.close()
        self.close()
        self.assertEqual(len(self.verify_calls()), 1)
        self.close(H2)   # a new head (a merge, a rebase): asked again
        self.assertEqual(len(self.verify_calls()), 2)

    def test_error_on_the_head_relaunched_once(self):
        self.close()
        self.result("error", n=1)
        self.close()
        self.assertEqual(len(self.verify_calls()), 2)
        self.assertEqual(self.events()[-1]["key"], "ci-retry")
        self.result("error", n=2)
        self.close()
        self.close()
        self.assertEqual(len(self.verify_calls()), 2)

    def test_a_refused_request_is_not_repeated_on_the_head(self):
        self.rc.write_text("2")
        self.close()
        self.close()
        self.assertEqual(len(self.verify_calls()), 1)
        self.assertFalse((self.home / f"bridge/straighten/{V}.ci.json").exists())
        ev = self.events()[0]
        self.assertEqual((ev["kind"], ev["ok"]), ("release.close.ci", False))
        self.assertIn("local commit", ev["what"])

    def test_repetitions_off_or_pause_hold_the_gesture_without_spending_it(self):
        for held in ("NO_VERIFY", "PAUSE"):
            with self.subTest(held=held):
                (self.home / f"operating/{held}").write_text("")
                self.close()
                self.assertEqual(self.verify_calls(), [])
                (self.home / f"operating/{held}").unlink()
        self.close()
        self.assertEqual(len(self.verify_calls()), 1)

    def test_nothing_while_a_pr_is_open_onto_the_release(self):
        self.onto = [2410]
        self.notes = {"missing": ["v1.3.14.md"], "last": "", "after": []}
        self.close()
        self.assertEqual((self.verify_calls(), self.inbox(), self.events()), ([], [], []))

    def test_late_notes_asked_of_the_governor_once_per_head(self):
        late = [{"sha": "c" * 40, "pr": 2369, "subject": "fix: x (#2369)"}]
        self.notes = {"missing": [], "last": NOTES_LAST, "after": late}
        self.close()
        [msg] = self.inbox()
        meta, body = RS.frontmatter(msg.read_text())
        self.assertEqual({k: meta[k] for k in ("from", "to", "thread", "release", "channel")},
                         {"from": "release-watch", "to": "governor", "thread": f"straighten-{V}", "release": V,
                          "channel": "console"})
        self.assertEqual(body, f"[@release-watch] régénérer les notes de release {V} : changements non couverts #2369")
        marker = json.loads((self.home / f"bridge/straighten/{V}.notes.json").read_text())
        self.assertEqual((marker["last"], marker["head"]), (NOTES_LAST, H1))
        self.assertEqual(self.verify_calls(), [])   # the notes first: no make ci on late notes
        self.close()
        self.assertEqual(len(self.inbox()), 1)
        self.assertEqual([e["kind"] for e in self.events()], ["release.close.notes"])

    def test_notes_work_open_on_the_milestone_asks_nothing(self):
        self.notes = {"missing": ["v1.3.14.md", "v1.3.14.en.md"], "last": "", "after": []}
        self.issues = [{"number": 2245, "title": "fix(notes,journal): focus", "labels": [{"name": "dept:tech"}]},
                       {"number": 2450, "title": "docs(release-notes): notes 1.3.14 FR et EN",
                        "labels": [{"name": "dept:marketing"}]}]
        self.close()
        self.assertEqual((self.inbox(), self.verify_calls()), ([], []))
        self.issues = self.issues[:1]   # #2245 is no notes work
        self.close(H2)
        self.assertEqual(len(self.inbox()), 1)

    def test_covered_notes_by_his_word_hold_nothing(self):
        self.notes = {"missing": [], "last": NOTES_LAST, "after": [{"sha": "c" * 40, "pr": 2369, "subject": "s"}]}
        (self.home / RS.NOTES_OK_FILE).write_text(json.dumps({"releases": {V: {"prs": [2369], "shas": []}}}))
        self.close()
        self.assertEqual((len(self.inbox()), len(self.verify_calls())), (0, 1))

    def test_the_wake_carries_each_gesture_once(self):
        self.close()
        lines = "\n".join(RW.close_lines(self.st))
        self.assertIn("Gestes du tick", lines)
        self.assertIn(f"final make ci queued on {H1[:8]}", lines)
        RW.close_told(self.st)
        self.assertEqual(RW.close_lines(self.st), [])
        self.close(H2)
        self.assertEqual(len(RW.close_lines(self.st)), 2)   # the heading and the new head's gesture


if __name__ == "__main__":
    unittest.main()
