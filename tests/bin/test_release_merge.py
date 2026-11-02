"""bin/release-merge (proposal 2026-10-08-d15): a PR the Director approved is
squash-merged into release/<x.y.z> only when every mechanical rule holds;
anything else is refused with every reason, for the governor. gh is stubbed:
nothing reaches GitHub."""
import json
import os
import unittest
from unittest import mock

from tests.support import load_script, tmp_home

RM = load_script("release-merge")

PR, SHA, OLD = 2350, "0123456789abcdef0123456789abcdef01234567", "fedcba9876543210fedcba9876543210fedcba98"
APPROVED = "2026-10-08T12:00:00Z"


class ReleaseMerge(unittest.TestCase):
    def setUp(self):
        self.home = h = tmp_home(self)
        for g, rel in (("RESULTS", "runtime/verify/results"), ("LOGS", "runtime/logs"),
                       ("INBOX", "bridge/inbox"), ("OUTBOX", "bridge/outbox"), ("EVENTS", "memory/log/events")):
            p = mock.patch.object(RM, g, h / rel)
            p.start()
            self.addCleanup(p.stop)
        self.view = {"number": PR, "state": "OPEN", "isDraft": False, "mergeable": "MERGEABLE",
                     "baseRefName": "release/1.3.14", "headRefOid": SHA}
        self.calls = []
        p = mock.patch.object(RM, "gh", self.gh)
        p.start()
        self.addCleanup(p.stop)
        self.green(SHA)
        self.says("approve", APPROVED, box="to-governor")

    def gh(self, *args):
        self.calls.append(args)
        if args[:2] == ("pr", "view"):
            return "9" * 40 if "mergeCommit" in args else json.dumps(self.view)
        if args[:2] == ("pr", "merge"):
            return ""
        raise AssertionError(f"unexpected gh {args}")

    def green(self, sha):
        (self.home / f"runtime/verify/results/1-pr{PR}-{sha[:8]}.json").write_text(
            json.dumps({"pr": PR, "sha": sha, "mode": "fast", "status": "green"}))

    def says(self, verdict, at, box="processed", body=""):
        d = self.home / "bridge/inbox" / box
        d.mkdir(parents=True, exist_ok=True)
        (d / f"{at.replace(':', '')}-{verdict}.md").write_text(
            f"---\nfrom: director\nvia: console\nmessage_id: console-x\nat: {at}\npr: {PR}\nverdict: {verdict}\n---\n**PR #{PR}**\n{body}")

    def security(self, minute, *lines, frm="security", box="sent"):
        """A Security answer in gov-security with these header lines, its mtime at 2026-10-08 13:<minute>Z."""
        d = self.home / "bridge/outbox" / box
        d.mkdir(parents=True, exist_ok=True)
        f = d / f"20261008T13{minute:02d}00-{frm}-gov-{frm}.md"
        f.write_text(f"---\nfrom: {frm}\nthread: gov-{frm}\nreply_to: 20261008T125900-governor-1\n"
                     + "".join(l + "\n" for l in lines) + f"ping: false\n---\nNO-GO #{PR} @{SHA[:9]} : un bloquant.\n")
        t = 1791464400 + minute * 60   # 2026-10-08T13:00:00Z
        os.utime(f, (t, t))

    def run_(self, *flags):
        with mock.patch("builtins.print") as out:
            code = RM.main([str(PR), *flags])
        return code, " ".join(str(c.args[0]) for c in out.call_args_list)

    def merges(self):
        return [c for c in self.calls if c[:2] == ("pr", "merge")]

    def events(self):
        return [json.loads(l) for f in (self.home / "memory/log/events").glob("*.jsonl") for l in f.read_text().splitlines()]

    def refused(self, *reason):
        code, out = self.run_()
        self.assertEqual(code, 1, out)
        self.assertEqual(self.merges(), [])
        for r in reason:
            self.assertIn(r, out)
        [e] = self.events()
        self.assertEqual((e["kind"], e["pr"]), ("release.merge.refused", PR))
        self.assertIn(f"refused #{PR}", (self.home / "runtime/logs/release-merge.log").read_text())
        return e

    def test_every_rule_holds_squash_merges_the_checked_head(self):
        code, out = self.run_()
        self.assertEqual(code, 0, out)
        self.assertEqual(self.merges(), [("pr", "merge", str(PR), "-R", RM.REPO, "--squash", "--match-head-commit", SHA)])
        self.assertIn(f"merged #{PR} → release/1.3.14 (99999999)", out)
        [e] = self.events()
        self.assertEqual((e["kind"], e["base"], e["head"]), ("release.merge.ok", "release/1.3.14", SHA))

    def test_check_merges_nothing_and_writes_nothing(self):
        self.assertEqual(self.run_("--check")[0], 0)
        self.view["isDraft"] = True
        self.assertEqual(self.run_("--check")[0], 1)
        self.assertEqual(self.merges(), [])
        self.assertEqual(self.events(), [])
        self.assertFalse((self.home / "runtime/logs/release-merge.log").exists())

    def test_base_other_than_release_is_refused(self):
        for base in ("main", "auto/2026-10-08"):
            with self.subTest(base=base):
                self.view["baseRefName"] = base
                self.calls.clear()
                code, out = self.run_("--check")
                self.assertEqual(code, 1)
                self.assertIn(f"base {base} is not release/<x.y.z>", out)
        self.view["baseRefName"] = "main"
        self.refused("base main")

    def test_draft_and_conflicting_are_each_listed(self):
        self.view.update(isDraft=True, mergeable="CONFLICTING")
        e = self.refused("PR is a draft", "conflicts with release/1.3.14")
        self.assertEqual(len(e["reasons"]), 2)

    def test_ci_fast_green_on_another_sha_is_not_enough(self):
        (self.home / f"runtime/verify/results/1-pr{PR}-{SHA[:8]}.json").unlink()
        self.green(OLD)
        self.refused(f"no green ci-fast on {SHA[:8]}")

    def test_a_later_hold_or_changes_takes_the_approve_back(self):
        self.says("question", "2026-10-08T12:30:00Z")   # a question does not
        self.assertEqual(self.run_("--check")[0], 0)
        self.says("hold", "2026-10-08T13:00:00Z")
        self.refused("his hold of 2026-10-08T13:00:00Z is newer than the approve")

    def test_an_approve_after_the_hold_counts(self):
        self.says("changes", "2026-10-08T11:30:00Z")
        self.assertEqual(self.run_("--check")[0], 0)

    def test_an_approve_with_a_note_is_the_governors_as_in_the_tick(self):
        # bin/tick leaves an approve whose body has a `Note : ` line to the governor; the hand-run script agrees.
        self.says("approve", "2026-10-08T12:30:00Z", box="to-governor", body="Note : vérifier le libellé\n")
        self.refused("carries a note")

    def test_a_later_plain_approve_replaces_the_noted_one(self):
        self.says("approve", "2026-10-08T11:00:00Z", box="to-governor", body="Note : x\n")
        code, out = self.run_()
        self.assertEqual(code, 0, out)

    def test_no_approve_is_refused(self):
        for f in (self.home / "bridge/inbox/to-governor").glob("*.md"):
            f.unlink()
        self.refused(f"no approve from the Director on #{PR}")

    def test_a_head_rebased_after_the_approve_is_still_covered(self):
        # His approve covers the PR, not one sha: the rebased head merges once its own ci-fast is green.
        self.view["headRefOid"] = OLD
        self.refused(f"no green ci-fast on {OLD[:8]}")
        self.green(OLD)
        self.assertEqual(self.run_()[0], 0)
        self.assertEqual(self.merges(), [("pr", "merge", str(PR), "-R", RM.REPO, "--squash", "--match-head-commit", OLD)])

    def test_gh_failure_is_an_error(self):
        def broken(*args):
            raise RuntimeError("gh pr view: HTTP 502")
        with mock.patch.object(RM, "gh", broken), mock.patch("sys.stderr"):
            self.assertEqual(RM.main([str(PR)]), 2)
        [e] = self.events()
        self.assertEqual(e["reasons"], ["error: gh pr view: HTTP 502"])

    def test_an_open_security_blocker_refuses_the_approve(self):
        self.security(5, f"security-{PR}: blocker {SHA[:8]}")
        e = self.refused(f"Sécurité : bloquant de 2026-10-08T13:05:00Z sur #{PR} @{SHA[:8]} toujours ouvert "
                         f"(tête {SHA[:8]}) : son OK dans une réponse plus récente le lève")
        self.assertEqual(len(e["reasons"]), 1)

    def test_a_newer_security_ok_lifts_the_blocker(self):
        self.security(5, f"security-{PR}: blocker {OLD[:8]}")
        self.security(20, f"security-{PR}: ok {SHA[:8]}", box="")
        self.assertEqual(self.run_()[0], 0)
        self.assertEqual(len(self.merges()), 1)

    def test_a_blocker_newer_than_the_ok_refuses_even_on_a_new_head(self):
        # The latest verdict counts, not the head: a push after the blocker does not lift it.
        self.security(5, f"security-{PR}: ok {OLD[:8]}")
        self.security(20, f"security-{PR}: blocker {OLD[:8]}")
        self.refused(f"bloquant de 2026-10-08T13:20:00Z sur #{PR} @{OLD[:8]} toujours ouvert (tête {SHA[:8]})")

    def test_another_prs_blocker_or_another_sender_does_not_count(self):
        self.security(5, f"security-{PR + 1}: blocker {SHA[:8]}", f"security-{PR}0: blocker {SHA[:8]}")
        self.security(6, f"security-{PR}: blocker {SHA[:8]}", frm="design")
        self.assertEqual(self.run_("--check")[0], 0)

    def test_one_answer_on_two_prs_gives_each_its_verdict(self):
        self.security(5, f"security-{PR + 1}: ok {OLD[:8]}", f"security-{PR}: blocker {SHA[:8]}")
        self.assertEqual([v["verdict"] for v in RM.security(PR)], ["blocker"])
        self.assertEqual([(v["verdict"], v["sha"]) for v in RM.security(PR + 1)], [("ok", OLD[:8])])
        self.refused(f"bloquant de 2026-10-08T13:05:00Z sur #{PR} @{SHA[:8]}")

    def test_an_answer_without_the_header_line_changes_nothing(self):
        self.security(5)   # « NO-GO #2350 » in prose only: no verdict read
        self.assertEqual(RM.security(PR), [])
        self.assertEqual(self.run_("--check")[0], 0)
