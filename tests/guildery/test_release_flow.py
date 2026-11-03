"""service.release_flow: the board, one release, and the Director's commands on a release, played on a temporary
home, a FakeGithub and a fake Live (the v1's per-release views). No subprocess, no network, no real clock."""
import json
import sys
import tempfile
import unittest
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "src"))

from guildery.domain.policy import Policy  # noqa: E402
from guildery.repository.github import GithubError  # noqa: E402
from guildery.repository.github_fake import FakeGithub  # noqa: E402
from guildery.repository.state_store import StateStore  # noqa: E402
from guildery.service.release_flow import KINDS, Board, ReleaseFlow, ReleaseRefused  # noqa: E402

V = "1.6.0"
WORKFLOWS = {"version": 1, "threads": {"grill": {"lead": "product", "holds": True, "voices": []}}, "roles": [], "topic_owners": [], "issue_gestures": {}}
QUESTIONS = {"questions": [
    {"id": "q1", "theme": "portee", "owner": "design", "stakes": "high", "question": "Q ?", "approach": "faire",
     "options": [{"key": "A", "label": "Oui", "effect": "e"}], "recommendation": {"key": "A", "text": "parce que"}}]}


class FakeLive:
    def __init__(self):
        self.board_ = Board()
        self.refreshed = 0

    def board(self):
        return self.board_

    def refresh(self):
        self.refreshed += 1


class Clock:
    def __init__(self):
        self.t = 1000.0
        self.now = datetime(2026, 11, 3, 10, 0, 0, tzinfo=timezone.utc)

    def __call__(self):
        return self.now


class Case(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.home = Path(tmp.name).resolve()
        self.live, self.github, self.clock, self.woken, self.mono = FakeLive(), FakeGithub("o/r"), Clock(), [], [100.0]
        self.flow = ReleaseFlow(StateStore(self.home), self.github, self.live, home=self.home, repo="o/r",
                                policy=Policy.from_docs(WORKFLOWS), departments=lambda: {"product", "design", "governor"},
                                wake=lambda: self.woken.append(1), clock=self.clock, monotonic=lambda: self.mono[0])

    def put(self, rel, doc):
        p = self.home / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(json.dumps(doc) if not isinstance(doc, str) else doc)

    def inbox(self):
        return sorted((self.home / "bridge/inbox").glob("*.md"))

    def files(self):
        return {p: p.read_bytes() for p in self.home.rglob("*") if p.is_file() and p.suffix != ".lock"}

    def refused(self, kind, payload, code, fragment=""):
        before = self.files()
        with self.assertRaises(ReleaseRefused) as cm:
            self.flow.command(kind, payload)
        self.assertEqual(cm.exception.code, code)
        self.assertIn(fragment, cm.exception.message)
        self.assertEqual(self.files(), before, "a refusal writes nothing")
        return cm.exception


class Board_(Case):
    def test_the_board_orders_shipped_then_open_then_planned(self):
        self.put("bridge/archives/1.5.0.release.json", {"version": "1.5.0", "kind": "release", "merged_main": {"mergedAt": "2026-10-01T00:00:00Z"},
                                                         "priority": "avant", "sessions": {"cost_usd": 3.456}})
        self.put("operating/release-plan.json", {"planned": [{"id": "p1", "type": "minor", "title": "Plus tard"}], "budgets": {V: {"usd": 5, "days": 2}}})
        self.live.board_ = Board(views={V: {"version": V, "branch": f"release/{V}", "prs": [{"state": "MERGED"}, {"state": "OPEN"}], "issues": [{"state": "CLOSED"}],
                                            "priority": {"text": "Refondre"}, "facts": {"cost_usd": 1.234}}}, proposals={"minor": "1.7.0"})
        board = self.flow.list()
        self.assertEqual([(r["id"], r["status"], r["order"], r["pinned"]) for r in board["releases"]],
                         [("1.5.0", "shipped", 0, True), (V, "running", 1, True), ("p1", "planned", 2, False)])
        self.assertEqual(board["base"], "1.5.0")
        self.assertEqual(board["next"], {"minor": "1.7.0"})
        open_row = board["releases"][1]
        self.assertEqual((open_row["type"], open_row["title"], open_row["spentUsd"], open_row["budget"]), ("minor", "Refondre", 1.23, {"usd": 5.0, "days": 2}))
        self.assertEqual(open_row["counts"], {"issues": 1, "issuesClosed": 1, "prs": 2, "prsMerged": 1})
        self.assertEqual(board["releases"][2]["version"], "1.7.0")

    def test_the_gates_follow_the_v1_view(self):
        qs = [{"id": f"q{i}", "stakes": "high" if i < 3 else "low"} for i in range(4)]
        view = {"version": V, "scope": {"agreed": {"at": "t", "covers": [1, 2]}, "issues": [{}, {}, {}]},
                "grill": {"doc": {"questions": qs}, "answers": {"q0": {"answer": "A"}, "q1": {"answer": "later"}}, "gate": {"open": False, "reason": "q1, q2"}},
                "ship": {"checks": [{"id": "scope", "level": "ok", "label": "ok"}], "ready": False}, "prs": [], "ci_runs": [{"status": "green"}]}
        self.live.board_ = Board(views={V: view})
        gates = {g["id"]: g for g in self.flow.list()["releases"][0]["gates"]}
        self.assertEqual((gates["scope"]["status"], gates["scope"]["done"], gates["scope"]["total"]), ("done", 2, 3))
        self.assertEqual((gates["grill"]["status"], gates["grill"]["done"], gates["grill"]["waiting"]), ("you", 1, 2))   # "later" stays open
        self.assertEqual((gates["ci"]["status"], gates["ship"]["status"]), ("done", "locked"))

    def test_view_of_a_live_release_a_shipped_one_and_an_unknown_one(self):
        self.put("bridge/archives/1.5.0.release.json", {"version": "1.5.0", "archived_at": "2026-10-02T00:00:00Z", "sessions": {"cost_usd": 2, "count": 4}})
        self.put("bridge/archives/1.5.0.json", {})
        self.live.board_ = Board(views={V: {"version": V, "grill": {"doc": {"questions": [{"id": "q1", "stakes": "high", "options": [{"key": "A"}, {"label": "no key"}]}]},
                                                                  "answers": {"q1": {"answer": "A", "at": "t", "note": " ok "}}, "gate": {"open": True}},
                                            "review": {"doc": {"findings": [{"id": "f1"}, {"id": "f2"}]}, "answers": {"f1": {"answer": "follow-up", "at": "t"}}}}},
                                 talk={V: [{"from": "director", "at": "1", "text": "a", "me": True}]})
        live = self.flow.view(V)
        q = live["grill"]["questions"][0]
        self.assertEqual((q["settled"], q["answer"], [o["key"] for o in q["options"]]), (True, {"key": "A", "at": "t", "note": "ok"}, ["A"]))
        self.assertEqual(live["grill"]["discussion"], [{"from": "director", "at": "1", "text": "a", "me": True}])
        self.assertEqual([f["answer"] for f in live["review"]["findings"]], [{"verdict": "issue", "at": "t", "note": None}, None])   # follow-up reads as issue
        self.assertEqual(self.flow.view("1.5.0")["postmortem"], {"archivedAt": "2026-10-02T00:00:00Z", "written": True})
        self.assertEqual(self.flow.view("1.5.0")["facts"], {"costUsd": 2.0, "sessions": 4})
        self.assertIsNone(self.flow.view("9.9.9"))

    def test_a_pr_is_read_only_inside_its_release(self):
        pr = {"number": 12, "title": "t", "state": "OPEN", "issues": [3], "ci": "ok", "review": {"verdict": "ok"}}
        self.live.board_ = Board(views={V: {"version": V, "prs": [pr], "issues": [{"number": 3, "title": "i", "reason": ["r"]}]}}, stage=lambda p: "build",
                                 pull_facts=lambda p: {"key": "k", "args": {"a": 1, "b": None}, "sessions": [{"id": 7, "role": "build-1", "status": "running"}]})
        got = self.flow.pull(V, 12)
        self.assertEqual((got["pull"]["stage"], got["reasonKey"], got["reasonArgs"], got["ci"]), ("build", "k", {"a": 1}, "ok"))
        self.assertEqual((got["whyIssues"], got["sessions"][0]["id"]), ([{"n": 3, "title": "i", "reason": ["r"]}], "7"))
        self.assertIsNone(self.flow.pull(V, 99))
        self.assertIsNone(self.flow.pull("9.9.9", 12))


class Plan(Case):
    def test_add_then_order(self):
        a = self.flow.command("release-plan-add", {"kind": "release-plan-add", "type": "minor", "title": " Un "})["task"]
        b = self.flow.command("release-plan-add", {"type": "patch", "title": "Deux", "direction": "d"})["task"]
        plan = json.loads((self.home / "operating/release-plan.json").read_text())
        self.assertEqual([(p["id"], p["title"], p.get("direction")) for p in plan["planned"]], [(a, "Un", None), (b, "Deux", "d")])
        self.assertEqual(self.flow.command("release-plan-order", {"ids": [b, a]}), {"task": b})
        self.refused("release-plan-order", {"ids": [a]}, "conflict", "la file a changé")
        self.refused("release-plan-order", {"ids": [a, a]}, "invalid", "deux fois")

    def test_validation_and_an_unreadable_plan_is_never_overwritten(self):
        self.refused("release-plan-add", {"type": "huge", "title": "t"}, "invalid", "type")
        self.refused("release-plan-add", {"type": "minor", "title": "  "}, "invalid", "non vide")
        self.refused("release-plan-add", {"type": "minor", "title": "t", "x": 1}, "invalid", "champ inconnu")
        self.put("operating/release-plan.json", "not json")
        self.refused("release-plan-add", {"type": "minor", "title": "t"}, "unavailable", "pas un JSON lisible")


class Launch(Case):
    GH = {f"repos/o/r/git/matching-refs/heads/release/patch-x1": [], "repos/o/r/milestones?state=all&per_page=100": [],
          "repos/o/r/git/ref/heads/main": {"object": {"sha": "0123456789abcdef"}}}

    def setUp(self):
        super().setUp()
        self.github.rest.update(self.GH)

    def test_a_launch_cuts_the_branch_opens_the_milestone_and_briefs_product(self):
        out = self.flow.command("release-new", {"version": "patch-x1", "text": "Corriger", "issues": [4, 2, 4], "note": "n"})
        self.assertEqual(out, {"task": "patch-x1"})
        self.assertEqual([w[:2] for w in self.github.writes], [("POST", "repos/o/r/milestones"), ("POST", "repos/o/r/git/refs")])
        self.assertEqual(self.github.writes[1][2], {"ref": "refs/heads/release/patch-x1", "sha": "0123456789abcdef"})
        (mail,) = self.inbox()
        meta, body = StateStore.frontmatter(mail.read_text())
        self.assertEqual((meta["to"], meta["thread"], meta["release"]), ("product", "scope-patch-x1", "patch-x1"))
        self.assertIn("Direction : Corriger", body)
        self.assertIn("#2, #4", body)
        direction = json.loads((self.home / "operating/release-priorities.json").read_text())["releases"]["patch-x1"]
        self.assertEqual(direction["text"], "Corriger")
        self.assertEqual((self.live.refreshed, len(self.woken)), (1, 1))

    def test_refusals_write_nothing(self):
        self.refused("release-new", {"version": "1.2.3"}, "invalid", "version invalide")
        self.refused("release-new", {"version": "patch-x1", "text": "x" * 201}, "invalid", "text")
        self.github.rest["repos/o/r/git/matching-refs/heads/release/patch-x1"] = [{"ref": "refs/heads/release/patch-x1"}]
        self.refused("release-new", {"version": "patch-x1"}, "conflict", "existe déjà")
        self.github.rest["repos/o/r/git/matching-refs/heads/release/patch-x1"] = []
        self.github.rest["repos/o/r/milestones?state=all&per_page=100"] = [{"title": "patch-x1", "state": "closed"}]
        self.refused("release-new", {"version": "patch-x1"}, "conflict", "fermé")
        self.put("bridge/archives/patch-x1.release.json", {})
        self.refused("release-new", {"version": "patch-x1"}, "conflict", "déjà livrée")
        self.assertEqual(self.github.writes, [])

    def test_github_down_is_unavailable_and_the_same_launch_twice_is_a_conflict(self):
        self.github.fail = "HTTP 403: rate limit"
        e = self.refused("release-new", {"version": "patch-x1"}, "unavailable", "GitHub")
        self.assertIsInstance(e, ReleaseRefused)
        self.github.fail = ""
        self.flow.command("release-new", {"version": "patch-x1"})
        self.refused("release-new", {"version": "patch-x1"}, "conflict", "vient d'être demandé")


class Grill(Case):
    def setUp(self):
        super().setUp()
        self.put(f"bridge/grills/{V}.json", QUESTIONS)

    def message(self):
        (mail,) = self.inbox()
        return StateStore.frontmatter(mail.read_text())

    def test_an_answer_goes_to_product_in_the_grills_conversation(self):
        self.assertEqual(self.flow.command("grill-answer", {"id": V, "question": "q1", "key": "A", "note": "ok"}), {"task": V})
        meta, body = self.message()
        self.assertEqual((meta["to"], meta["answer"], meta["thread"], meta["channel"], meta["from"]), ("product", "A", f"grill-{V}", "console", "director"))
        self.assertIn("**A** — Oui", body)
        self.assertIn("Note : ok", body)
        self.assertIn("Porteur de la question : design.", body)
        self.assertEqual(len(self.woken), 1)

    def test_dig_goes_to_the_owner(self):
        self.flow.command("grill-answer", {"id": V, "question": "q1", "key": "dig"})
        self.assertEqual(self.message()[0]["to"], "design")

    def test_refusals(self):
        self.refused("grill-answer", {"id": V, "question": "q1", "key": "Z"}, "invalid", "choix inconnu")
        self.refused("grill-answer", {"id": V, "question": "q1", "key": "other"}, "invalid", "une note est requise")
        self.refused("grill-answer", {"id": V, "question": "q9", "key": "A"}, "invalid", "question introuvable")
        self.refused("grill-answer", {"id": "topic-x", "question": "q1", "key": "A"}, "invalid", "release inconnue")
        self.refused("grill-answer", {"id": "auto-2026-10-01", "question": "q1", "key": "A"}, "conflict", "un lot")
        self.refused("grill-answer", {"id": V, "question": "q1", "key": "A", "extra": 1}, "invalid", "champ inconnu")

    def test_the_same_answer_twice_in_30_seconds_is_a_conflict_until_the_delay_passes(self):
        payload = {"id": V, "question": "q1", "key": "A"}
        self.flow.command("grill-answer", payload)
        self.refused("grill-answer", payload, "conflict", "déjà envoyée")
        self.mono[0] += 31
        self.flow.command("grill-answer", payload)

    def test_show_me_writes_to_design_and_records_the_request(self):
        self.flow.command("grill-visual", {"id": V, "question": "q1", "note": "vite"})
        meta, body = self.message()
        self.assertEqual((meta["to"], meta["visual"], meta["question"]), ("design", "request", "q1"))
        self.assertNotIn("answer", meta)
        self.assertIn("Montre-moi", body)
        reg = json.loads((self.home / f"bridge/grills/{V}.visuals.json").read_text())
        self.assertEqual((reg["q1"]["by"], reg["q1"]["message_id"]), ("director", meta["message_id"]))

    def test_a_free_message_picks_the_latest_open_conversation_else_a_new_one(self):
        self.flow.command("grill-message", {"id": V, "text": "bonjour"})
        meta, _ = self.message()
        self.assertEqual((meta["to"], meta["thread"]), ("product", f"grill-{V}-20261103-110000"))   # Paris is UTC+1 in November
        self.mono[0] += 31
        self.flow.command("grill-message", {"id": V, "text": "suite"})
        self.assertEqual({StateStore.frontmatter(p.read_text())[0]["thread"] for p in self.inbox()}, {f"grill-{V}-20261103-110000"})
        self.put(f"bridge/conversations/grill-{V}-20261103-110000.json", {"archived": True})
        self.mono[0] += 31
        self.clock.now = datetime(2026, 11, 3, 12, 0, 0, tzinfo=timezone.utc)
        self.flow.command("grill-message", {"id": V, "text": "encore"})
        self.assertIn(f"grill-{V}-20261103-130000", {StateStore.frontmatter(p.read_text())[0]["thread"] for p in self.inbox()})

    def test_message_validation(self):
        self.refused("grill-message", {"id": V, "text": "  "}, "invalid", "message vide")
        self.refused("grill-message", {"id": V, "text": "x" * 4001}, "invalid", "4000")
        self.refused("grill-message", {"id": "auto-2026-10-01", "text": "t"}, "conflict", "un lot")
        self.refused("grill-message", {"id": "topic-x", "text": "t"}, "invalid", "release inconnue")


class Review(Case):
    def setUp(self):
        super().setUp()
        self.put(f"bridge/release-reviews/{V}.json", {"findings": [{"id": "f1", "severity": "blocker", "dimension": "tests", "title": "T", "detail": "D",
                                                                      "evidence": ["a.py:3"], "proposal": "P", "recommendation": "fix"}]})

    def test_the_alias_is_sent_as_follow_up_and_shares_the_duplicate_guard(self):
        self.assertEqual(self.flow.command("review-answer", {"id": V, "finding": "f1", "verdict": "issue"}), {"task": f"{V}/f1"})
        (mail,) = self.inbox()
        meta, body = StateStore.frontmatter(mail.read_text())
        self.assertEqual((meta["answer"], meta["thread"], meta["finding"]), ("follow-up", f"review-{V}", "f1"))
        self.assertIn("Preuves : a.py:3", body)
        self.refused("review-answer", {"id": V, "finding": "f1", "verdict": "follow-up"}, "conflict", "déjà tranché")

    def test_refusals(self):
        self.refused("review-answer", {"id": V, "finding": "zz", "verdict": "fix"}, "conflict", "constat introuvable")
        self.refused("review-answer", {"id": "9.9.9", "finding": "f1", "verdict": "fix"}, "conflict", "constat introuvable")
        self.refused("review-answer", {"id": V, "finding": "f1", "verdict": "later"}, "invalid", "verdict")


class Line(Case):
    def setUp(self):
        super().setUp()
        self.put("runtime/console-gh.json", {"gh": [{"version": V}]})
        self.flag = self.home / "operating/RELEASE_OFF" / V

    def test_stop_then_restart_a_release_line(self):
        self.flow.command("line-set", {"line": f"release:{V}", "enabled": False})
        self.assertIn(f"release {V} en pause par le Director via la console 2026-11-03T11:00:00+01:00", self.flag.read_text())
        self.refused("line-set", {"line": f"release:{V}", "enabled": False}, "conflict", "déjà en pause")
        self.assertEqual(self.flow.command("line-set", {"line": f"release:{V}", "enabled": True}), {"task": f"release:{V}"})
        self.assertFalse(self.flag.exists())
        self.refused("line-set", {"line": f"release:{V}", "enabled": True}, "conflict", "tourne déjà")

    def test_only_an_open_release(self):
        self.refused("line-set", {"line": "release:9.9.9", "enabled": False}, "invalid", "release:<version ouverte>")
        self.refused("line-set", {"line": "improve", "enabled": False}, "invalid", "line")


class Kinds(Case):
    def test_the_kinds_are_the_served_ones_and_another_is_refused(self):
        self.assertEqual(set(KINDS), set(self.flow._handlers))
        self.refused("ship-merge", {}, "unsupported", "non servie")

    def test_the_public_interface_stays_small(self):
        public = [n for n in dir(ReleaseFlow) if not n.startswith("_")]
        self.assertEqual(sorted(public), ["command", "list", "pull", "view"])


if __name__ == "__main__":
    unittest.main()
