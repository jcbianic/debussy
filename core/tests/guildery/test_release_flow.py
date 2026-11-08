"""service.release_flow: the board, one release, and the Director's commands on a release, played on a temporary
home, a FakeGithub and a FakeAgent's sessions. The mapping tests hand the service a computed board (`Board_`, a view per
release as the cache and the step files give it); `Computed` plays the computation itself from the state files.
No subprocess, no network, no real clock."""
import json
import os
import sys
import tempfile
import unittest
from datetime import datetime, timezone
from pathlib import Path
from types import SimpleNamespace

sys.path.insert(0, str(next((p for p in Path(__file__).resolve().parents if (p / "guildery.conf").is_file()), Path(__file__).resolve().parents[2]) / "core/src"))

from guildery.domain.policy import Policy  # noqa: E402
from guildery.repository.github import GithubError  # noqa: E402
from guildery.repository.github_fake import FakeGithub  # noqa: E402
from guildery.repository.state_store import StateStore  # noqa: E402
from guildery.repository.agent_fake import FakeAgent  # noqa: E402
from guildery.repository.settings import Settings  # noqa: E402
from guildery.service.ledger import Ledger  # noqa: E402
from guildery.service.release_flow import KINDS, ReleaseFlow, ReleaseRefused, _Board as Board  # noqa: E402
from guildery.service.sessions import Sessions  # noqa: E402

V = "1.6.0"
WORKFLOWS = {"version": 1, "threads": {"grill": {"lead": "product", "holds": True, "voices": []}}, "roles": [], "topic_owners": [], "issue_gestures": {}}
PROOFS = {"version": 1, "types": [{"id": "tests-verts", "for": ["product"]}, {"id": "capture", "for": ["product"], "axes": True}, {"id": "notes", "for": ["notes"]}]}
QUESTIONS = {"questions": [
    {"id": "q1", "theme": "portee", "owner": "design", "stakes": "high", "question": "Q ?", "approach": "faire",
     "options": [{"key": "A", "label": "Oui", "effect": "e"}], "recommendation": {"key": "A", "text": "parce que"}}]}


class FakeLive:
    """The board a mapping test hands the service (None: the service computes it from the files) and the GitHub reads asked for."""
    def __init__(self):
        self.board_ = None
        self.refreshed = 0
        self.error = ""

    def refresh(self):
        self.refreshed += 1
        return self.error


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
        self.put("guildery.conf", 'PRODUCT_DIR="/work/inklyne"\n')
        settings, store = Settings.load(self.home, {}), StateStore(self.home)
        policy = Policy.from_docs(WORKFLOWS, None, PROOFS)
        sessions = Sessions(store, settings, FakeAgent(), Ledger(store, settings, home=self.home, clock=self.clock), home=self.home, policy=policy, clock=self.clock)
        self.flow = ReleaseFlow(store, settings, self.github, sessions, home=self.home, repo="o/r", policy=policy,
                                departments=lambda: {"product", "design", "governor"}, wake=lambda: self.woken.append(1),
                                refresh=self.live.refresh, clock=self.clock, monotonic=lambda: self.mono[0])
        computed = self.flow._open
        self.flow._open = lambda: self.live.board_ if self.live.board_ is not None else computed()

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
        self.refused("wake", {}, "unsupported", "non servie")

    def test_the_public_interface_stays_small(self):
        public = [n for n in dir(ReleaseFlow) if not n.startswith("_") and n != "for_tree"]   # the factory is not a verb
        self.assertEqual(sorted(public), ["command", "forget", "lines", "list", "pull", "refresh", "view"])


def gh_rel(version=V, **extra):
    """A release as the console's GitHub read leaves it in runtime/console-gh.json."""
    prs = [{"number": 11, "title": "a", "url": "u/11", "state": "MERGED", "draft": False, "issues": [101], "labels": ["pr:in-progress"], "milestone": version},
           {"number": 12, "title": "b", "url": "u/12", "state": "OPEN", "draft": True, "issues": [102], "labels": [], "milestone": version, "head": "fix-b"}]
    issues = [{"number": 101, "title": "one", "state": "OPEN", "url": "u/i101", "labels": [{"name": "dept:tech"}, {"name": "type:feature"}, {"name": "priority:high"}]},
              {"number": 102, "title": "two", "state": "OPEN", "url": "u/i102", "labels": [{"name": "dept:design"}]}]
    return {"branch": f"release/{version}", "version": version, "head": "a" * 40, "milestone": {"title": version, "created": "2026-10-01T00:00:00Z"},
            "issues": issues, "prs": prs, "vs_main": {"ahead": 2, "behind": 0}, "to_main": None, "merged_main": None, "ship_facts": {}, "foreign": {}, **extra}


class Cached(Case):
    """A case with a GitHub cache, messages and the Livraison's checks to read."""

    def cache(self, *rels, **extra):
        self.put("runtime/console-gh.json", {"gh": list(rels), "newrel": {"proposals": {"minor": "1.7.0"}}, **extra})
        self.flow.forget()

    def message(self, name, meta, body="", box="bridge/inbox"):
        head = "".join(f"{k}: {v}\n" for k, v in meta.items())
        self.put(f"{box}/{name}.md", f"---\n{head}---\n{body}\n")
        self.tick = getattr(self, "tick", 1_700_000_000) + 10   # the files are read oldest first: a later message has a later mtime
        os.utime(self.home / f"{box}/{name}.md", (self.tick, self.tick))

    def checks(self, d=None):
        return {c["id"]: c for c in (d or self.flow.view(V))["ship"]["checks"]}


class Computed(Cached):
    """The per-release views the v1 console computed in memory, here from the cache file, the messages, the sessions and the step files."""

    def test_a_release_without_step_files_is_open_to_everything_and_ready_for_nothing(self):
        self.cache(gh_rel())
        d = self.flow.view(V)
        self.assertEqual(d["row"]["counts"], {"issues": 2, "issuesClosed": 0, "prs": 2, "prsMerged": 1})
        self.assertEqual([t["n"] for t in d["scope"]["tickets"]], [101, 102])
        self.assertEqual(d["scope"]["tickets"][0]["pr"], "merged")
        self.assertEqual({k: c["level"] for k, c in self.checks(d).items() if k in ("scope", "grill", "build", "review", "straight", "to_main")},
                         {"scope": "warn", "grill": "warn", "build": "warn", "review": "warn", "straight": "warn", "to_main": "warn"})
        self.assertFalse(d["ship"]["ready"])
        self.assertEqual(self.checks(d)["grill"]["label"], "Grill : pas encore de grill")
        self.assertEqual(d["facts"], {"costUsd": 0.0, "sessions": 0})

    def test_his_agree_message_validates_the_scope_and_a_moved_number_asks_for_it_again(self):
        self.cache(gh_rel())
        self.message("a", {"scope": V, "answer": "agree", "covers": "101,102,103", "at": "2026-11-01T10:00:00Z"})
        d = self.flow.view(V)
        self.assertEqual(d["scope"]["agreedAt"], "2026-11-01T11:00:00+01:00")
        self.assertEqual(d["scope"]["agreed"], [101, 102, 103])
        self.assertEqual(d["scope"]["recheck"], [103])   # an exit asks for his validation again, an entry does not
        self.assertEqual(self.checks(d)["scope"]["label"], "Cadrage : 1 changement à revalider depuis ta validation")
        self.message("b", {"scope": V, "answer": "agree", "covers": "101,102", "at": "2026-11-02T10:00:00Z"}, box="bridge/inbox/processed")
        self.flow.forget()
        d = self.flow.view(V)
        self.assertEqual((d["scope"]["agreed"], d["scope"].get("recheck")), ([101, 102], None))
        self.assertEqual(self.checks(d)["scope"]["level"], "ok")

    def test_the_grill_gate_waits_for_a_settled_answer_product_handled(self):
        self.cache(gh_rel())
        self.put(f"bridge/grills/{V}.json", {"version": V, "questions": [{"id": "q1", "stakes": "high", "question": "Q", "options": [{"key": "A", "label": "x"}]},
                                                                           {"id": "q2", "stakes": "low"}]})
        g = self.flow.view(V)["grill"]
        self.assertEqual((g["open"], g["unanswered"]), (False, ["q1"]))
        self.assertIn("sans réponse tranchée : q1", g["reason"])
        self.message("c", {"grill": V, "question": "q1", "answer": "A", "message_id": "m1", "at": "2026-11-02T10:00:00Z"})
        self.message("d", {"from": "product", "reply_to": "m1", "at": "2026-11-02T11:00:00Z"}, "Appliqué.", box="bridge/outbox")
        self.flow.forget()
        g = self.flow.view(V)["grill"]
        self.assertIn("réponse pas encore appliquée par Product : q1", g["reason"])   # his message waits in the inbox, not handled
        self.assertEqual(g["questions"][0]["thread"], [{"from": "product", "at": "2026-11-02T12:00:00+01:00", "text": "Appliqué."}])
        self.message("c", {"grill": V, "question": "q1", "answer": "A", "message_id": "m1", "at": "2026-11-02T10:00:00Z"}, box="bridge/inbox/processed")
        (self.home / "bridge/inbox/c.md").unlink()
        self.flow.forget()
        self.assertTrue(self.flow.view(V)["grill"]["open"])
        self.put(f"bridge/grills/{V}.waived", "")
        self.flow.forget()
        self.assertEqual(self.flow.view(V)["grill"]["waived"], True)

    def test_a_scope_validated_late_needs_a_shaper_verdict_per_open_issue(self):
        self.cache(gh_rel())
        self.github.rest["repos/o/r/milestones?state=all&per_page=100"] = [{"title": V, "state": "open"}]
        self.github._issues[:] = [{"number": 101, "milestone": {"title": V}}, {"number": 102, "milestone": {"title": V}}]
        self.put(f"bridge/grills/{V}.json", {"version": V, "questions": []})
        self.message("a", {"scope": V, "answer": "agree", "covers": "101,102", "at": "2026-11-01T10:00:00Z"})
        self.put("bridge/meetings/2026-11-01/shape-a.md", "GRID #101: PASS\nGRID #102: BLOCKED (le périmètre)\n")
        g = self.flow.view(V)["grill"]
        self.assertEqual((g["open"], g["reason"]), (False, "bloquées hors grill : #102"))
        self.github.fail = "down"
        self.flow.forget()
        self.flow._memo.clear()
        self.assertIn("illisibles (GitHub)", self.flow.view(V)["grill"]["reason"])

    def test_the_review_is_stale_when_the_branch_moved_and_blocks_while_a_blocker_stands(self):
        self.cache(gh_rel())
        self.put(f"bridge/release-reviews/{V}.json", {"verdict": "ok", "findings": [{"id": "f1", "severity": "blocker"}, {"id": "f2", "severity": "minor"}],
                                                       "reviewed": {"head": "b" * 40}})
        d = self.flow.view(V)
        self.assertTrue(d["review"]["stale"])
        self.assertEqual(self.checks(d)["review"]["label"], "Revue : 1 bloquant")
        self.message("e", {"review": V, "finding": "f1", "answer": "accept"})
        self.flow.forget()
        self.assertEqual(self.checks()["review"]["level"], "ok")
        self.assertIn("(la branche a bougé depuis)", self.checks()["review"]["label"])

    def test_the_straightening_reads_the_pr_to_main_the_labels_and_the_stack(self):
        tm = {"number": 20, "draft": False, "merge_state": "CLEAN", "closes": [101], "mentions": [11]}
        self.cache(gh_rel(to_main=tm))
        self.put("runtime/stacks/s1/env", f"RELEASE={V}\nBRANCH=release/{V}\n")
        self.put("runtime/stacks/s1/status.json", {"status": "up"})
        self.put("runtime/stacks/s1/deployed", "deadbeefcafe")
        d = self.flow.view(V)
        by = {c["id"]: c for c in d["straighten"]["checks"]}
        self.assertEqual(by["merge_pr_closes"]["level"], "bad")   # #102 would stay open
        self.assertEqual(by["stack"]["level"], "info")            # behind its branch, no final make ci asked
        self.put("runtime/verify/queue/1-release-%s-%s.json" % (V, "a" * 8), {"release": V, "requested_at": "t"})
        self.flow.forget()
        self.assertEqual({c["id"]: c for c in self.flow.view(V)["straighten"]["checks"]}["stack"]["level"], "warn")   # now it is due
        self.assertEqual(d["straighten"]["level"], "bad")

    def test_the_ledger_and_the_notes_gate_the_livraison(self):
        notes = {"missing": [], "last": "c" * 40, "after": [{"sha": "d" * 40, "pr": 11, "subject": "x"}, {"sha": "e" * 40, "pr": 12, "subject": "y"}], "lexicon": []}
        self.cache(gh_rel(ship_facts={"notes": notes, "ledger": {"only_ledger": True, "row": "r", "parent": "f" * 40,
                                                                  "run": {"result": "green", "dirty": False, "date": "2026-11-01T10:00:00", "tree": "wt", "failed": 0}}}))
        c = self.checks()
        self.assertEqual((c["ledger"]["level"], c["notes"]["level"]), ("ok", "warn"))
        self.assertEqual(c["notes"]["nums"], [11, 12])
        self.put("core/etc/release-notes-ok.json", {"releases": {V: {"prs": [11], "shas": ["e" * 40]}}})
        self.flow.forget()
        self.assertEqual(self.checks()["notes"]["level"], "ok")
        self.assertIn("(2 changements couverts selon toi)", self.checks()["notes"]["label"])

    def test_the_make_ci_runs_of_the_release_come_from_the_verify_results(self):
        self.cache(gh_rel())
        self.put("runtime/verify/results/9-release-%s-aaaaaaaa.json" % V,
                 {"id": "9-x", "mode": "full", "release": V, "sha": "a" * 40, "status": "red", "finished_at": "2026-11-02T10:00:00+01:00",
                  "failed": [{"check": "lint", "seconds": 3}]})
        self.put("runtime/verify/results/8-release-%s-bbbbbbbb.json" % V,
                 {"id": "8-x", "mode": "full", "release": V, "sha": "b" * 40, "status": "green", "finished_at": "2026-11-01T10:00:00+01:00"})
        self.put("runtime/verify/results/7-release-other-cccccccc.json", {"id": "7", "mode": "full", "release": "9.9.9", "status": "green"})
        d = self.flow.view(V)
        self.assertEqual([(r["state"]) for r in d["ci"]["runs"]], ["fail", "pass"])
        self.assertEqual(self.flow.list()["releases"][0]["gates"][5]["status"], "active")   # the last full run is red
        self.assertFalse(d["ci"]["requested"])

    def test_the_cost_and_the_opening_of_a_release_come_from_its_sessions_and_its_cadrage(self):
        self.cache(gh_rel())
        self.put("runtime/sessions/s1.json", {"id": "s1", "role": f"grill-{V}", "status": "done", "started_at": "2026-11-02T09:00:00+01:00", "cost_usd": 1.234,
                                               "scope": {"release": f"release/{V}", "items": [f"grill-{V}"]}})
        self.put("runtime/sessions/s2.json", {"id": "s2", "role": "build-9", "status": "done", "started_at": "2026-11-02T10:00:00+01:00", "cost_usd": 2,
                                               "scope": {"release": "release/9.9.9", "items": ["issue-9"]}})
        self.message("a", {"thread": f"scope-{V}", "at": "2026-11-01T08:00:00Z"}, "go")
        d = self.flow.view(V)
        self.assertEqual(d["facts"], {"costUsd": 1.23, "sessions": 1})
        self.assertEqual(self.flow.list()["releases"][0]["openedAt"], "2026-11-01T09:00:00+01:00")

    def test_a_pr_is_seen_with_his_verdict_the_sessions_on_it_and_its_demos(self):
        pr = {"number": 112, "title": "b", "url": "u/112", "state": "OPEN", "draft": True, "issues": [102], "labels": [], "milestone": V, "head": "fix-b"}
        self.cache(gh_rel(prs=[pr]))
        self.put("runtime/sessions/s1.json", {"id": "s1", "role": "build-102", "status": "running", "worker": True, "started_at": "2026-11-02T09:00:00+01:00",
                                               "scope": {"items": ["issue-102"]}})
        self.message("v", {"pr": 112, "verdict": "hold", "at": "2026-11-02T08:00:00Z"})
        self.put("bridge/review/pr-112-avant.png", "x")
        self.put("bridge/review/pr-112.md", "note")
        d = self.flow.pull(V, 112)
        self.assertEqual((d["verdict"]["kind"], d["reasonKey"], [s["id"] for s in d["sessions"]]), ("hold", "worker_running", ["s1"]))
        self.assertEqual(d["demos"], [{"path": "bridge/review/pr-112-avant.png", "kind": "image"}])
        self.assertEqual(d["whyIssues"], [{"n": 102, "title": "two", "reason": []}])
        self.assertEqual(self.flow.view(V)["build"]["pulls"][0]["stage"], "building")
        self.assertIsNone(self.flow.pull(V, 99))

    def test_an_auto_lot_and_a_deps_lot_have_their_own_livraison_and_no_steps(self):
        lot = gh_rel("auto-2026-11-02", kind="auto", date="2026-11-02", branch="auto/2026-11-02")
        deps = gh_rel("deps-2026-11", kind="deps", month="2026-11", branch="deps/2026-11", to_main={"number": 30, "draft": False, "merge_state": "CLEAN"})
        deps["prs"] = [{"number": 30, "state": "OPEN", "issues": [], "created": "2026-11-01T00:00:00Z", "last_commit": "2026-11-01T00:00:00Z",
                        "review": {"verdict": "0 blockers", "at": "2026-11-02T00:00:00Z", "needs_fixes": False, "base_blocked": False}}]
        self.cache(lot, deps)
        self.put("runtime/auto-lots/auto-2026-11-02.closed", "{}")
        a, b = self.flow.view("auto-2026-11-02"), self.flow.view("deps-2026-11")
        ca = {c["id"]: c for c in a["ship"]["checks"]}
        self.assertEqual((ca["build"]["level"], ca["to_main"]["label"], ca["ci"]["level"]), ("warn", "Pas encore de PR vers main", "warn"))
        self.assertIn("rien ne tourne", ca["ci"]["detail"])
        cb = {c["id"]: c for c in b["ship"]["checks"]}
        self.assertEqual((cb["to_main"]["level"], cb["review"]["level"]), ("ok", "ok"))
        self.assertNotIn("grill", a)
        self.put("runtime/verify/current.json", {"auto": "2026-11-02", "started_at": "2026-11-02T10:00:00+01:00", "sha": "a" * 40})
        self.flow.forget()
        self.assertIn("make ci en cours", {c["id"]: c for c in self.flow.view("auto-2026-11-02")["ship"]["checks"]}["ci"]["label"])

    def test_the_grill_talk_groups_the_messages_of_the_release_grill_threads(self):
        self.cache(gh_rel())
        self.put(f"bridge/grills/{V}.json", {"version": V, "questions": []})
        self.message("a", {"thread": f"grill-{V}-20261001-101500", "to": "product", "at": "2026-11-01T08:00:00Z"}, "a")
        self.message("b", {"thread": f"grill-{V}", "from": "product", "at": "2026-11-01T09:00:00Z"}, "b", box="bridge/outbox")
        self.message("c", {"thread": "grill-9.9.9"}, "elsewhere")
        self.message("d", {"thread": f"grill-{V}", "from": "product"}, "  ", box="bridge/outbox")
        talk = self.flow.view(V)["grill"]["discussion"]
        self.assertEqual([(t["from"], t["text"], t["me"]) for t in talk], [("director", "a", True), ("product", "b", False)])

    def test_the_lines_list_every_open_release_and_lot_with_the_motive_of_a_stopped_one(self):
        self.cache(gh_rel(), gh_rel("auto-2026-11-02", kind="auto"), gh_rel("deps-2026-11", kind="deps"))
        self.put(f"operating/RELEASE_OFF/{V}", "release en pause\nsecond line\n")
        got = {l["line"]: l for l in self.flow.lines()}
        self.assertEqual(list(got), [f"release:{V}", "release:auto-2026-11-02", "release:deps-2026-11"])
        self.assertEqual((got[f"release:{V}"]["enabled"], got[f"release:{V}"]["text"], got[f"release:{V}"]["label"]), (False, "release en pause", f"Release {V}"))
        self.assertTrue(got[f"release:{V}"]["since"].endswith("+00:00"))
        self.assertEqual((got["release:auto-2026-11-02"]["enabled"], got["release:auto-2026-11-02"]["since"], got["release:auto-2026-11-02"]["label"]),
                         (True, None, "Lot auto-2026-11-02"))
        self.assertEqual(got["release:deps-2026-11"]["label"], "Lot deps-2026-11")

    def test_a_release_whose_view_fails_is_left_out_and_the_others_stay(self):
        broken = gh_rel("1.5.0")
        del broken["prs"]
        self.cache(broken, gh_rel())
        self.assertEqual([r["id"] for r in self.flow.list()["releases"]], [V])

    def test_the_computation_is_kept_until_the_cache_changes_or_it_is_forgotten(self):
        self.cache(gh_rel())
        first = self.flow._open()
        self.assertIs(self.flow._open(), first)
        self.flow.forget()
        self.assertIsNot(self.flow._open(), first)


class Verdict(Cached):
    """`pr-verdict`: his verdict on a PR of an open release, one message in the inbox."""

    def setUp(self):
        super().setUp()
        self.cache(gh_rel(), gh_rel("deps-2026-11", kind="deps", month="2026-11", branch="deps/2026-11", prs=[
            {"number": 30, "state": "OPEN", "issues": [], "labels": [], "created": "2026-11-01T00:00:00Z"}], to_main=None))

    def sent(self):
        return [StateStore.frontmatter(p.read_text()) for p in self.inbox()]

    def test_a_verdict_is_one_message_with_the_words_the_governor_reads(self):
        self.assertEqual(self.flow.command("pr-verdict", {"id": V, "pr": 12, "verdict": "approve"}), {"task": V})
        ((meta, body),) = self.sent()
        self.assertEqual((meta["pr"], meta["verdict"], meta["release"], meta["to"], meta["from"]), ("12", "approve", V, "governor", "director"))
        self.assertIn("**PR #12 : bon pour la release.**", body)
        self.assertNotIn("thread", meta)
        self.assertEqual(len(self.woken), 1)

    def test_a_question_and_a_proof_go_to_the_card_conversation_with_their_note_and_line(self):
        self.flow.command("pr-verdict", {"id": V, "pr": 12, "verdict": "question", "note": "pourquoi ?"})
        self.flow.command("pr-verdict", {"id": V, "pr": 12, "verdict": "proof", "proof": "preuve: Capture · thèmes clair, sombre"})
        by = {m["verdict"]: (m, b) for m, b in self.sent()}
        (q, _), (r, body) = by["question"], by["proof"]
        self.assertEqual((q["thread"], q["channel"], r["thread"], r["proof"]), ("pr-12", "console", "pr-12", "preuve: Capture · thèmes clair, sombre"))
        self.assertIn("`preuve: Capture · thèmes clair, sombre`", body)

    def test_a_deps_lot_pr_is_approved_for_main_by_his_own_merge(self):
        self.flow.command("pr-verdict", {"id": "deps-2026-11", "pr": 30, "verdict": "approve"})
        self.assertIn("(lot deps) : bon pour main", self.sent()[0][1])

    def test_the_refusals_write_nothing(self):
        for payload, code, field in [({"verdict": "zzz"}, "invalid", "verdict"), ({"verdict": "changes"}, "invalid", "note"), ({"verdict": "question"}, "invalid", "note"),
                                     ({"verdict": "proof"}, "invalid", "proof"), ({"verdict": "proof", "proof": "preuve: nope"}, "invalid", "proof"),
                                     ({"verdict": "proof", "proof": "preuve: notes"}, "invalid", "proof"),   # a kind of proof the product does not take
                                     ({"verdict": "proof", "proof": "preuve: capture · thèmes rose"}, "invalid", "proof"), ({"verdict": "approve", "proof": "preuve: x"}, "invalid", "proof"),
                                     ({"verdict": "approve", "pr": 0}, "invalid", "pr"), ({"verdict": "approve", "pr": True}, "invalid", "pr"),
                                     ({"verdict": "approve", "id": ""}, "invalid", "id"), ({"verdict": "approve", "note": "x" * 3001}, "invalid", "note"),
                                     ({"verdict": "approve", "nope": 1}, "invalid", "nope"), ({"verdict": "approve", "pr": 99}, "invalid", "pr"),
                                     ({"verdict": "approve", "id": "9.9.9"}, "invalid", "pr")]:
            with self.subTest(payload=payload):
                self.assertEqual(self.refused("pr-verdict", {"id": V, "pr": 12, **payload}, code).field, field)
        self.assertEqual(self.woken, [])

    def test_the_same_verdict_again_within_30_seconds_is_a_conflict_and_a_refusal_does_not_arm_the_guard(self):
        self.refused("pr-verdict", {"id": V, "pr": 12, "verdict": "changes"}, "invalid")
        self.flow.command("pr-verdict", {"id": V, "pr": 12, "verdict": "changes", "note": "ok"})
        self.refused("pr-verdict", {"id": V, "pr": 12, "verdict": "changes", "note": "ok"}, "conflict", "déjà envoyé")
        self.flow.command("pr-verdict", {"id": V, "pr": 12, "verdict": "hold"})   # another verdict passes
        self.mono[0] += 31
        self.flow.command("pr-verdict", {"id": V, "pr": 12, "verdict": "changes", "note": "ok"})


class Ship(Cached):
    """`ship-merge`: the squash-merge of a release into main, refused unless GitHub answers, the head is the one he saw and every check is green."""
    HEAD = "a" * 40

    def setUp(self):
        super().setUp()
        self.tm = {"number": 42, "draft": False, "merge_state": "CLEAN", "closes": [], "mentions": []}
        self.github._prs[:] = [{"number": 42, "state": "OPEN", "headRefOid": self.HEAD}]
        self.cache(gh_rel(to_main=self.tm))
        self.green(True)

    def green(self, ok):
        real = ReleaseFlow._view
        self.flow._view = lambda rel, *a, **k: real(self.flow, rel, *a, **k) | {"ship": {"ready": ok, "checks": [{"id": "ci", "label": "CI finale", "level": "ok" if ok else "bad"}]}}

    def merge(self, **kw):
        return self.flow.command("ship-merge", {"id": V, "head": self.HEAD, **kw})

    def test_a_green_release_is_merged_on_its_head_and_leaves_a_trace(self):
        self.assertEqual(self.merge(), {"task": V})
        self.assertEqual(self.github.merged, [(42, self.HEAD)])
        (msg,) = self.inbox()
        meta, body = StateStore.frontmatter(msg.read_text())
        self.assertEqual((meta["release"], meta["thread"], meta["via"]), (V, f"release-{V}", "console"))
        self.assertIn("mergée dans main depuis la console (#42, squash", body)
        self.assertGreaterEqual(self.live.refreshed, 1)   # GitHub read again before the merge (and after, in the background)

    def test_a_lot_is_merged_without_a_post_mortem(self):
        self.cache(gh_rel("auto-2026-11-02", kind="auto", date="2026-11-02", branch="auto/2026-11-02", to_main=self.tm))
        self.flow.command("ship-merge", {"id": "auto-2026-11-02", "head": self.HEAD})
        self.assertIn("Il est archivé, sans post-mortem", self.inbox()[0].read_text())

    def test_each_refusal_merges_and_writes_nothing(self):
        self.live.error = "rate limit"
        self.refused("ship-merge", {"id": V, "head": self.HEAD}, "unavailable", "GitHub ne répond pas : rate limit")
        self.live.error = ""
        self.refused("ship-merge", {"id": "9.9.9", "head": self.HEAD}, "invalid", "release inconnue")
        self.refused("ship-merge", {"id": V, "head": "b" * 40}, "conflict", "la branche a bougé (aaaaaaaa)")
        self.green(False)
        self.refused("ship-merge", {"id": V, "head": self.HEAD}, "conflict", "pas tout vert : CI finale")
        self.green(True)
        self.cache(gh_rel(to_main=None))
        self.refused("ship-merge", {"id": V, "head": self.HEAD}, "invalid", "sans PR vers main")
        self.assertEqual(self.github.merged, [])

    def test_a_merge_github_refuses_is_a_conflict_with_its_message_and_a_timeout_is_unavailable(self):
        self.github._prs[0]["headRefOid"] = "c" * 40
        self.refused("ship-merge", {"id": V, "head": self.HEAD}, "conflict", "GitHub refuse le merge : gh pr merge")
        self.github.merge = lambda n, sha: (_ for _ in ()).throw(GithubError("gh pr merge: timed out after 30s"))
        self.refused("ship-merge", {"id": V, "head": self.HEAD}, "unavailable", "avant de réessayer")
        self.github.merge = lambda n, sha: (_ for _ in ()).throw(GithubError("gh pr merge: [Errno 2] No such file or directory: 'gh'"))
        self.refused("ship-merge", {"id": V, "head": self.HEAD}, "unavailable", "gh est inutilisable")

    def test_the_same_merge_again_is_refused_and_a_merge_in_flight_blocks_the_next_one(self):
        self.merge()
        self.refused("ship-merge", {"id": V, "head": self.HEAD}, "conflict", "vient d'être demandée")
        self.flow._merging.acquire()
        self.refused("ship-merge", {"id": "1.7.0", "head": self.HEAD}, "conflict", "déjà en cours")
        self.flow._merging.release()

    def test_a_malformed_command_never_reaches_github(self):
        before = len(self.github.calls)
        for bad in ({"head": "xyz"}, {"head": ""}, {"id": "../x"}, {"id": 5}, {"extra": 1}):
            with self.subTest(bad=bad):
                self.refused("ship-merge", {"id": V, "head": self.HEAD, **bad}, "invalid")
        self.assertEqual((len(self.github.calls), self.live.refreshed), (before, 0))


ASK = "- [ ] 2026-10-30 Garder le cache de 20 s ? — options: A) oui / B) non — context: la liste coûte cher\n"


class Mail(Cached):
    """`ask-answer`, `ask-brief`, `mail-send`: the Director's mail, one message in the inbox or one request file each."""

    def setUp(self):
        super().setUp()
        import hashlib
        self.key = hashlib.sha1(ASK.strip()[len("- [ ] "):][:90].encode()).hexdigest()[:10]
        self.put("bridge/asks.md", "# Asks\n\n" + ASK + "- [x] 2026-10-01 Vieille question (answered A)\n")

    def sent(self):
        return [StateStore.frontmatter(p.read_text()) for p in self.inbox()]

    def test_an_answer_is_one_message_in_the_asks_own_conversation(self):
        self.assertEqual(self.flow.command("ask-answer", {"key": self.key, "choice": "B", "note": "plutôt non"}), {"task": self.key})
        ((meta, body),) = self.sent()
        self.assertEqual((meta["ask"], meta["answer"], meta["thread"], meta["channel"]), (self.key, "B", f"ask-{self.key}-20261103-110000", "console"))
        self.assertIn("Réponse à l'ask du 2026-10-30 : « Garder le cache de 20 s ? »", body)
        self.assertIn("**B** — non", body)
        self.assertIn("Note : plutôt non", body)
        self.assertEqual(len(self.woken), 1)

    def test_an_answer_joins_the_open_conversation_and_skips_an_archived_one(self):
        self.put("bridge/outbox/o.md", f"---\nthread: ask-{self.key}\nat: 2026-11-02T10:00:00Z\nfrom: governor\n---\nr\n")
        self.flow.command("ask-answer", {"key": self.key, "choice": "later"})
        self.assertEqual(self.sent()[0][0]["thread"], f"ask-{self.key}")
        self.assertIn("**Pas maintenant.**", self.sent()[0][1])
        self.put(f"bridge/conversations/ask-{self.key}.json", {"archived": "2026-11-02T11:00:00+01:00"})
        self.mono[0] += 31
        self.flow.command("ask-answer", {"key": self.key, "choice": "A"})
        self.assertTrue(any(m["thread"].startswith(f"ask-{self.key}-2026") for m, _ in self.sent()))

    def test_an_answer_refused_writes_nothing(self):
        for payload, code, field in [({"choice": "other"}, "invalid", "note"), ({"choice": "Z"}, "invalid", "choice"), ({"choice": "C"}, "invalid", "choice"),
                                     ({"key": "nope"}, "invalid", "key"), ({"key": "0" * 10}, "conflict", None), ({"nope": 1}, "invalid", "nope"),
                                     ({"note": "x" * 3001}, "invalid", "note"), ({"note": 5}, "invalid", "note")]:
            with self.subTest(payload=payload):
                self.assertEqual(self.refused("ask-answer", {"key": self.key, "choice": "A", **payload}, code).field, field)

    def test_the_options_of_the_readers_card_answer_an_ask_without_options(self):
        self.put("bridge/asks.md", "- [ ] 2026-10-31 Une question sans options\n")
        import hashlib
        key = hashlib.sha1("2026-10-31 Une question sans options".encode()).hexdigest()[:10]
        self.refused("ask-answer", {"key": key, "choice": "A"}, "invalid", "choix inconnu")
        self.put(f"bridge/briefs/{key}.json", {"key": key, "options": [{"key": "A", "label": "d'accord"}]})
        self.flow.command("ask-answer", {"key": key, "choice": "A"})
        self.assertIn("**A** — d'accord", self.sent()[0][1])

    def test_a_remark_to_the_reader_is_a_request_file_asked_once(self):
        self.assertEqual(self.flow.command("ask-brief", {"key": self.key, "note": "pas clair"}), {"task": self.key})
        self.assertEqual((self.home / f"bridge/briefs/{self.key}.redo").read_text().strip(), "pas clair")
        self.mono[0] += 31
        self.refused("ask-brief", {"key": self.key, "note": "encore"}, "conflict", "relecture déjà demandée")
        self.refused("ask-brief", {"key": "0" * 10, "note": "x"}, "conflict", "introuvable")
        self.refused("ask-brief", {"key": self.key, "note": " "}, "invalid", "")
        self.assertEqual(self.inbox(), [])

    def test_a_message_goes_to_a_department_in_its_latest_conversation(self):
        self.assertEqual(self.flow.command("mail-send", {"to": "design", "text": " Salut\r\n"})["task"][:8], "console-")
        ((meta, body),) = self.sent()
        self.assertEqual((meta["to"], meta["thread"], meta["channel"], body.strip()), ("design", "dept-design-20261103-110000", "console", "Salut"))

    def test_a_message_to_the_governor_in_a_cadrage_goes_to_its_lead_and_the_main_chat_stays_out_of_the_console(self):
        self.flow.command("mail-send", {"to": "governor", "text": "a", "thread": f"grill-{V}"})
        self.flow.command("mail-send", {"to": "governor", "text": "b", "thread": "dept-governor"})
        by = {b.strip(): m for m, b in self.sent()}
        self.assertEqual((by["a"]["to"], by["a"]["channel"]), ("product", "console"))
        self.assertEqual((by["b"]["to"], "channel" in by["b"]), ("governor", False))

    def test_writing_in_an_archived_conversation_takes_it_out_of_the_archives(self):
        self.put("bridge/conversations/dept-design-20261001-101500.json", {"archived": "2026-11-01T10:00:00+01:00", "model": "slow"})
        self.flow.command("mail-send", {"to": "design", "text": "hop", "thread": "dept-design-20261001-101500"})
        self.assertEqual(json.loads((self.home / "bridge/conversations/dept-design-20261001-101500.json").read_text()), {"model": "slow"})

    def test_a_message_refused_writes_nothing_and_the_same_one_twice_is_a_conflict(self):
        for payload, field in [({"to": "nobody"}, "to"), ({"to": "Bad Name"}, "to"), ({"text": " "}, "text"), ({"text": "x" * 4001}, "text"),
                               ({"thread": "x"}, "thread"), ({"thread": 5}, "thread"), ({"nope": 1}, "nope")]:
            with self.subTest(payload=payload):
                self.assertEqual(self.refused("mail-send", {"to": "design", "text": "hi", **payload}, "invalid").field, field)
        self.flow.command("mail-send", {"to": "design", "text": "hi"})
        self.refused("mail-send", {"to": "design", "text": "hi"}, "conflict", "vient d'être envoyé")


class ForTree(unittest.TestCase):
    """The factory wires the state's own policy, roster and real adapters: seen from the interface (a throwaway home, no GitHub read)."""

    def test_the_departments_are_the_rosters_and_the_wake_is_the_callers(self):
        with tempfile.TemporaryDirectory() as tmp:
            home, woken = Path(tmp).resolve(), []
            (home / "departments").mkdir()
            (home / "departments/roster.json").write_text(json.dumps({"departments": [{"id": "design"}]}))
            settings = Settings.load(next((p for p in Path(__file__).resolve().parents if (p / "guildery.conf").is_file()), Path(__file__).resolve().parents[2]), {"GUILDERY_HOME": str(home)})
            flow = ReleaseFlow.for_tree(StateStore(home), settings, SimpleNamespace(list=lambda **kw: []), home=home, wake=lambda: woken.append(1))
            self.assertEqual(flow.list(), {"base": None, "next": None, "releases": []})
            flow.command("mail-send", {"to": "design", "text": "hi"})
            self.assertEqual(woken, [1])
            with self.assertRaises(ReleaseRefused) as refused:
                flow.command("mail-send", {"to": "ghost", "text": "hi"})
            self.assertEqual(refused.exception.code, "invalid")


if __name__ == "__main__":
    unittest.main()
