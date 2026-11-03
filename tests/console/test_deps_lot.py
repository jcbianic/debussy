"""bin/console's deps lot (proposal 2026-10-08-d8): fetch_deps reads deps/<YYYY-MM>
and its PR to main into an entry of the releases (kind deps) with the Dependabot
PRs it replaces; deps_ship_view gates his merge on the PR, its review, main and
the last full make ci of the head, its make ci line saying what is under way
(ci_pending, proposal 2026-10-08-d24: queued, running, its builder's, or nothing);
POST /api/deps/new writes bin/tick deps_wake's `from: deps` mail unless a deps PR,
a deps-* session, a waiting deps mail or no Dependabot PR says no. gh is faked:
nothing reaches GitHub; the queue is the temporary home's."""
import json
import re
import unittest
from unittest import mock

from tests.support import load_script, tmp_home, ice

CONSOLE = load_script("console")
HEAD, OLD = "5" * 40, "8" * 40
BODY = """**TL;DR:** internal — Dependabot's 2026-10 frontend and backend lots, minus sqlmodel.

## Bumps taken

- vue 3.5.42 → 3.5.43

## Bumps withdrawn (kept at their previous version)

- `sqlmodel` 0.0.42 → 0.0.47 → #2191. 53 backend tests fail.
- `@tiptap/*` 3.30.6 → 3.31.x → #2193.

## Fixes made

- a spy dropped.

Remplace #1981
Remplace #1980
"""
REVIEW = "## Guildery review\n\n**Verdict: ready for Director** (0 blocker, 2 should)"


def pr(number, head, base="main", **kw) -> dict:
    """An open PR as open_release_prs gives it."""
    return {"number": number, "title": f"PR {number}", "isDraft": False, "mergeable": "MERGEABLE", "mergeStateStatus": "CLEAN",
            "baseRefName": base, "headRefName": head, "headRefOid": "f" * 40, "url": f"https://github.com/o/r/pull/{number}",
            "additions": 34, "deletions": 3, "changedFiles": 3, "updatedAt": "2026-10-06T22:00:00Z",
            "createdAt": "2026-10-04T19:18:34Z", "body": "", "files": [], "milestone": None, "labels": [],
            "closingIssuesReferences": [], "commits": [{"committedDate": "2026-10-06T21:00:00Z"}],
            "statusCheckRollup": [], "comments": []} | kw


DEPS_PR = pr(2188, "deps/2026-10", headRefOid=HEAD, body=BODY, labels=[{"name": "deps"}],
             comments=[{"body": REVIEW, "createdAt": "2026-10-06T22:59:00Z", "url": "https://github.com/o/r/pull/2188#c"}])
BOT = [pr(1981, "dependabot/npm_and_yarn/frontend/frontend-7668", createdAt="2026-10-01T06:24:12Z"),
       pr(1980, "dependabot/uv/backend/backend-2db7", createdAt="2026-10-01T06:15:10Z"),
       pr(1990, "dependabot/github_actions/actions-1234", createdAt="2026-10-02T06:00:00Z")]   # infra: never in the lot


@ice
class Base(unittest.TestCase):
    def setUp(self):
        self.home = tmp_home(self)
        self.runtime, self.mail = self.home / "runtime", self.home / "runtime/mailboxes/governor"
        self.sess, self.calls = [], []
        self.behind = 0
        for name, val in (("RUNTIME", self.runtime), ("MAIL", self.mail), ("wake", lambda: None), ("gh", self.gh),
                          ("sessions", lambda: self.sess)):
            p = mock.patch.object(CONSOLE, name, val)
            p.start()
            self.addCleanup(p.stop)
        p = mock.patch.object(CONSOLE.RS, "ARCHIVES", self.home / "bridge/archives")
        p.start()
        self.addCleanup(p.stop)
        p = mock.patch.dict(CONSOLE.CACHE, {"gh": [], "deps": []})
        p.start()
        self.addCleanup(p.stop)

    def gh(self, *args, timeout=60):
        self.calls.append(args)
        if args[:2] == ("api", "repos/" + CONSOLE.REPO + "/git/matching-refs/heads/deps/"):
            return [{"ref": "refs/heads/deps/2026-10", "object": {"sha": HEAD}}, {"ref": "refs/heads/deps/oops", "object": {"sha": OLD}}]
        if args[0] == "api" and "/compare/main..." in args[1]:
            return {"ahead_by": 4, "behind_by": self.behind, "status": "ahead"}
        if args[:2] == ("pr", "list"):
            return [{k: p[k] for k in ("number", "title", "headRefName", "baseRefName", "labels", "createdAt", "url")}
                    for p in self.open_prs]
        raise AssertionError(f"unexpected gh {args}")

    def ci_result(self, sha, status, ns=1, failed=()):
        (self.runtime / f"verify/results/{ns}-deps-2026-10-{sha[:8]}.json").write_text(json.dumps({
            "id": f"{ns}-deps-2026-10-{sha[:8]}", "deps": "2026-10", "branch": "deps/2026-10", "sha": sha, "mode": "full",
            "status": status, "source": "run", "finished_at": f"2026-10-07T00:{ns:02d}:00+02:00", "failed": [{"check": c} for c in failed]}))


class FetchDeps(Base):
    open_prs = [DEPS_PR, *BOT, pr(2200, "fix-1", base="release/1.3.13")]

    def test_the_branch_its_pr_the_dependabot_prs_and_its_runs(self):
        self.ci_result(HEAD, "green")
        [lot] = CONSOLE.fetch_deps(self.open_prs, {})
        self.assertEqual((lot["kind"], lot["version"], lot["branch"], lot["month"], lot["head"]),
                         ("deps", "deps-2026-10", "deps/2026-10", "2026-10", HEAD))
        self.assertIsNone(lot["milestone"])
        self.assertEqual(lot["to_main"]["number"], 2188)
        self.assertTrue(lot["to_main"]["tldr"].startswith("internal"))
        self.assertIn("ready for Director", lot["to_main"]["review"]["verdict"])
        self.assertEqual([p["number"] for p in lot["prs"]], [2188])
        self.assertFalse(lot["prs"][0]["demo_due"])
        self.assertEqual([(p["number"], p["named"]) for p in lot["dependabot"]], [(1980, True), (1981, True)])
        self.assertEqual(len(lot["withdrawn"]), 2)
        self.assertTrue(lot["withdrawn"][0].startswith("`sqlmodel`"))
        self.assertEqual(lot["vs_main"], {"ahead": 4, "behind": 0, "status": "ahead"})
        self.assertEqual([r["sha"] for r in lot["ci_runs"]], [HEAD])

    def test_merged_into_main_it_comes_back_from_its_merge_then_archived_it_is_gone(self):
        merged = {"number": 2188, "title": "lot", "url": "u", "headRefName": "deps/2026-10", "headRefOid": HEAD, "additions": 1,
                  "deletions": 0, "mergedAt": "2026-10-08T10:00:00Z", "mergeCommit": {"oid": "c" * 40}, "body": BODY,
                  "closingIssuesReferences": [], "milestone": None, "labels": []}
        [lot] = CONSOLE.fetch_deps(BOT, {"deps/2026-10": merged})
        self.assertIsNone(lot["to_main"])
        self.assertEqual(lot["merged_main"]["number"], 2188)
        self.assertEqual([(p["number"], p["state"]) for p in lot["prs"]], [(2188, "MERGED")])
        (self.home / "bridge/archives/deps-2026-10.release.json").write_text("{}")
        self.assertEqual(CONSOLE.fetch_deps(BOT, {"deps/2026-10": merged}), [])


class DepsShip(Base):
    open_prs = [DEPS_PR, *BOT]

    def ship(self, prs=None):
        lot = CONSOLE.fetch_deps(prs or self.open_prs, {})[0]
        return CONSOLE.release_view(lot, [], [])["ship"]

    def failing(self, sv):
        return {c["id"]: c["level"] for c in sv["checks"] if c["level"] != "ok"}

    def test_green_when_pr_review_main_and_the_heads_make_ci_are(self):
        self.ci_result(OLD, "red", ns=1)
        self.ci_result(HEAD, "green", ns=2)
        sv = self.ship()
        self.assertEqual(self.failing(sv), {})
        self.assertTrue(sv["ready"])
        self.assertEqual(sv["head"], HEAD)

    def test_a_draft_pr_holds_it(self):
        self.ci_result(HEAD, "green")
        sv = self.ship([DEPS_PR | {"isDraft": True}, *BOT])
        self.assertEqual(self.failing(sv), {"to_main": "warn"})
        self.assertFalse(sv["ready"])

    def test_the_heads_last_make_ci_red_or_only_an_older_head_green_holds_it(self):
        self.ci_result(HEAD, "green", ns=1)
        self.ci_result(HEAD, "red", ns=2, failed=["e2e"])
        sv = self.ship()
        self.assertEqual(self.failing(sv), {"ci": "bad"})
        self.assertIn("e2e", next(c for c in sv["checks"] if c["id"] == "ci")["detail"])
        for p in self.runtime.glob("verify/results/*.json"):
            p.unlink()
        self.ci_result(OLD, "green")
        self.assertEqual(self.failing(self.ship()), {"ci": "warn"})

    def test_a_blocker_commits_after_the_review_or_main_ahead_hold_it(self):
        self.ci_result(HEAD, "green")
        blocked = [{"body": REVIEW.replace("ready for Director** (0", "needs fixes** (1"), "createdAt": "2026-10-06T22:59:00Z", "url": "u"}]
        self.assertEqual(self.failing(self.ship([DEPS_PR | {"comments": blocked}, *BOT])), {"review": "bad"})
        later = [{"committedDate": "2026-10-07T08:00:00Z"}]
        self.assertEqual(self.failing(self.ship([DEPS_PR | {"commits": later}, *BOT])), {"review": "warn"})
        self.behind = 2
        self.assertEqual(self.failing(self.ship()), {"vs_main": "warn"})

    def test_a_deps_lot_has_no_cadrage_grill_mise_au_carre_nor_notes(self):
        CONSOLE.CACHE["gh"] = CONSOLE.fetch_deps(self.open_prs, {})
        for path in ("/api/grill", "/api/review", "/api/straighten", "/api/ship/notes-ok", "/api/release-summary"):
            with self.subTest(path=path), self.assertRaisesRegex(ValueError, "ni milestone"):
                CONSOLE.act(path, {"version": "deps-2026-10"})


class LotCiPending(Base):
    """A lot's make ci line (deps and auto): what the queue or the lot's session has under
    way, read only; another lot's or a release's request is not the lot's."""
    open_prs = [DEPS_PR, *BOT]
    LOT_SESS = {"role": "deps-2026-10", "status": "running", "started_at": "2026-10-08T19:42:00+02:00", "scope": {}}

    def setUp(self):
        super().setUp()
        self.vq = self.runtime / "verify"
        (self.vq / "queue").mkdir(parents=True, exist_ok=True)

    def queue(self, rid, **req):
        (self.vq / f"queue/{rid}.json").write_text(json.dumps({"id": rid, "mode": "full", "sha": HEAD} | req))

    def view(self, sess=()):
        lot = CONSOLE.fetch_deps(self.open_prs, {})[0]
        rel = CONSOLE.release_view(lot, [], [], sess=list(sess))
        return rel["ci_pending"], next(c for c in rel["ship"]["checks"] if c["id"] == "ci"), rel["ship"]["ready"]

    def test_a_request_of_the_lot_waiting_in_the_queue(self):
        self.ci_result(OLD, "green")
        self.queue("7-deps-2026-10-55555555", deps="2026-10", requested_at="2026-10-08T19:44:00+02:00")
        pending, line, ready = self.view([self.LOT_SESS])
        self.assertEqual(pending, {"state": "queued", "since": "2026-10-08T19:44:00+02:00", "sha": HEAD})
        self.assertEqual((line["level"], line["label"]), ("warn", "make ci en file depuis 19:44 sur 55555555"))
        self.assertIn("Aucun make ci complet sur la tête 55555555", line["detail"])
        self.assertFalse(ready)

    def test_the_lots_run_in_the_slot(self):
        (self.vq / "current.json").write_text(json.dumps({"id": "7-deps", "deps": "2026-10", "sha": HEAD, "mode": "full",
                                                          "started_at": "2026-10-08T20:01:00+02:00"}))
        pending, line, ready = self.view()
        self.assertEqual(pending["state"], "running")
        self.assertEqual(line["label"], "make ci en cours depuis 20:01")
        self.assertFalse(ready)

    def test_the_lots_session_running_without_a_green_run_on_the_head(self):
        self.ci_result(OLD, "green")
        other = self.LOT_SESS | {"role": "deps-2026-09", "started_at": "2026-10-08T18:00:00+02:00"}
        pending, line, _ = self.view([self.LOT_SESS, other, self.LOT_SESS | {"status": "done"}])
        self.assertEqual(pending, {"state": "builder", "since": "2026-10-08T19:42:00+02:00", "sha": HEAD})
        self.assertEqual(line["label"], "le builder du lot le lance après ci-fast")
        self.ci_result(HEAD, "green", ns=2)   # green on the head: nothing awaited any more
        pending, line, ready = self.view([self.LOT_SESS])
        self.assertIsNone(pending)
        self.assertEqual(line["level"], "ok")
        self.assertTrue(ready)

    def test_nothing_runs_another_lots_or_a_releases_run_aside(self):
        self.queue("1-release-1.3.13-aaaaaaaa", release="1.3.13")
        self.queue("2-deps-2026-09-aaaaaaaa", deps="2026-09")
        (self.vq / "current.json").write_text(json.dumps({"id": "3-auto", "auto": "2026-10-10", "sha": HEAD, "mode": "full"}))
        pending, line, ready = self.view([self.LOT_SESS | {"role": "deps-2026-09"}])
        self.assertIsNone(pending)
        self.assertEqual((line["level"], line["label"], line["detail"]),
                         ("warn", "Aucun make ci complet sur la tête 55555555", "rien ne tourne : demande-le dans la conversation du lot"))
        self.assertFalse(ready)

    def test_an_auto_lots_livraison_reads_its_own_key(self):
        lot = {"kind": "auto", "version": "auto-2026-10-10", "branch": "auto/2026-10-10", "date": "2026-10-10",
               "head": HEAD, "prs": [], "vs_main": {"ahead": 3, "behind": 0}, "to_main": None, "closed": True}
        self.queue("4-deps-2026-10-55555555", deps="2026-10")
        self.assertIsNone(CONSOLE.ci_pending(lot | {"ci_runs": []}, []))
        auto = lot | {"ci_runs": [], "ci_pending": None}
        self.queue("5-auto-2026-10-10-55555555", auto="2026-10-10", requested_at="2026-10-08T21:05:00+02:00")
        auto["ci_pending"] = CONSOLE.ci_pending(auto, [])
        line = next(c for c in CONSOLE.lot_ship_view(auto, {}, set())["checks"] if c["id"] == "ci")
        self.assertEqual(line["label"], "make ci en file depuis 21:05 sur 55555555")


class DepsNew(Base):
    open_prs = list(BOT)

    def launch(self):
        return CONSOLE.act("/api/deps/new", {})

    def mails(self):
        return sorted(self.mail.glob("*.md"))

    def test_writes_the_ticks_mail_and_deps_last(self):
        out = self.launch()
        self.assertEqual((out["month"], out["prs"]), ("2026-10", [1980, 1981]))
        [m] = self.mails()
        self.assertTrue(m.name.endswith("-deps.md"))
        self.assertEqual(m.read_text(),
                         "from: deps\n\nDependabot lots open onto main, no `deps` PR open and no deps-* session running: "
                         "start `bin/build --deps 2026-10` (governor.md § Drive, « from: deps »).\n\n"
                         "- #1980 `dependabot/uv/backend/backend-2db7` (opened 2026-10-01): PR 1980\n"
                         "- #1981 `dependabot/npm_and_yarn/frontend/frontend-7668` (opened 2026-10-01): PR 1981\n")
        self.assertEqual((self.runtime / "drive/deps.last").read_text(), "1980 1981\n")
        self.assertEqual(CONSOLE.deps_view(self.sess)["refuse"], "un mail deps attend déjà le maestro")

    def test_the_four_refusals_write_nothing(self):
        cases = {
            "une PR deps est déjà ouverte": lambda: self.open_prs.append(pr(2188, "deps/2026-10", labels=[{"name": "deps"}])),
            "une session deps-* tourne": lambda: self.sess.append({"role": "deps-2026-10", "status": "running"}),
            "un mail deps attend déjà le maestro": lambda: (self.mail / "20261008T100000-deps.md").write_text("from: deps\n"),
            "aucune PR Dependabot": lambda: self.open_prs.__setitem__(slice(None), [BOT[2]]),   # actions only
        }
        for why, arrange in cases.items():
            with self.subTest(why=why):
                self.open_prs, self.sess = list(BOT), []
                for p in self.mail.glob("*.md"):
                    p.unlink()
                arrange()
                before = self.mails()
                with self.assertRaisesRegex(ValueError, re.escape(why)):
                    self.launch()
                self.assertEqual(self.mails(), before)
                self.assertFalse((self.runtime / "drive/deps.last").exists())


if __name__ == "__main__":
    unittest.main()
