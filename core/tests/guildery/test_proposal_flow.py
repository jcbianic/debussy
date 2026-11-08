"""guildery.service.proposal_flow on a throwaway home: files in, cards and messages out; FakeGithub for the contexts."""
import json
import os
import shutil
import sys
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "src"))
from guildery.domain import moment  # noqa: E402
from guildery.repository.git import GitError  # noqa: E402
from guildery.repository.github_fake import FakeGithub  # noqa: E402
from guildery.repository.settings import Settings  # noqa: E402
from guildery.repository.state_store import StateStore  # noqa: E402
from guildery.service.proposal_flow import FlowRefused, ProposalFlow  # noqa: E402

PARIS = ZoneInfo("Europe/Paris")
NOW = datetime(2026, 11, 3, 12, 0, tzinfo=PARIS)
DAY = "2026-11-03"
TEMPO = {"id": "tempo", "label": "Tempo", "repo": {"github": "acme/shop"}, "branches": {"pr_target": "staging"},
         "workflow": {"steps": [{"id": "framing", "label": "Cadrage"}, {"id": "awaiting-verdict", "label": "Attente", "waitCause": "verdict"},
                                {"id": "building", "label": "Construction"}, {"id": "delivering", "label": "PR vers staging"},
                                {"id": "delivered", "label": "Livré"}, {"id": "rejected", "label": "Rejeté"}]}}


def ago(**kw) -> str:
    return (NOW - timedelta(**kw)).astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


class FakeGit:
    """The two things the flow asks of git: heads (rev-parse) and a patch id."""
    def __init__(self, patch=""):
        self.patch = patch

    def read(self, *args, strip=True):
        if args[0] == "patch-id":
            return self.patch
        if args[0] == "rev-parse" and self.patch:
            return "aaa bbb"
        raise GitError("no branch")


class Case(unittest.TestCase):
    def setUp(self):
        self.home = Path(tempfile.mkdtemp(prefix="flow-")).resolve()
        self.addCleanup(shutil.rmtree, self.home, True)
        self.woke, self.warned, self.gh, self.git = [], [], FakeGithub("acme/shop"), FakeGit()
        self.flow = self.make()

    def make(self):
        return ProposalFlow(self.home, StateStore(self.home, clock=lambda: NOW), Settings.load(self.home, environ={}), self.git, lambda repo: self.gh,
                            wake=lambda: self.woke.append(1), warn=lambda what, **f: self.warned.append((what, f)), clock=lambda: NOW)

    def put(self, rel, text):
        p = self.home / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text if isinstance(text, str) else json.dumps(text))
        return p

    def message(self, name, meta, body="", box="bridge/inbox/processed"):
        head = {"from": "director", "at": ago(hours=1), **meta}
        self.put(f"{box}/{name}.md", "---\n" + "".join(f"{k}: {v}\n" for k, v in head.items()) + "---\n" + body + "\n")

    def proposal(self, pid, title="Une amélioration", **extra):
        self.put(f"memory/log/proposals/{pid}.json", {"source": "director", "framed_at": ago(hours=2),
                                                       "proposals": [{"id": pid, "title": title, "kind": "process", **extra}]})
        t = NOW.timestamp() - 7200   # framed_at d'une proposition vient du mtime de son fichier : NOW − 2 h, pas l'heure réelle (le test ne tient plus une fois NOW passé)
        os.utime(self.home / f"memory/log/proposals/{pid}.json", (t, t))

    def idea(self, pid, text="Mon idée", **meta):
        self.message(f"idea-{pid}", {"idea": pid, "thread": f"proposal-{pid}", **meta}, text + "\n\n— Idée déposée sur le tableau Auto-amélioration")

    def answer(self, pid, answer, at=None, note="", handled=True):
        self.message(f"{pid}-{answer}", {"proposal": pid, "answer": answer, "at": at or ago(minutes=30)}, note,
                     box="bridge/inbox/processed" if handled else "bridge/inbox")

    def session(self, sid, role, status, started=60, ended=None):
        self.put(f"runtime/sessions/{sid}.json", {"id": sid, "role": role, "status": status, "started_at": ago(minutes=started),
                                                    "ended_at": ago(minutes=ended) if ended is not None else None, "cost_usd": 1.5})

    def card(self, pid):
        return next(c for c in self.flow.board() if c.id == pid)

    def inbox(self):
        return sorted((self.home / "bridge/inbox").glob("*.md"))


class Board(Case):
    """The board reads old classic cards read-only (an archive): what ended as landed, closed, or the one retro/production/ux proposal a Go can still arm."""
    def retro(self, pid="r1", week_ending="2026-11-01", source="retro", **extra):
        self.put(f"memory/log/proposals/{week_ending}.json", {"source": source, "week_ending": week_ending, "proposals": [{"id": pid, "title": "Une rétro", "kind": "process", **extra}]})

    def land_ok(self, pid, **extra):
        self.put(f"memory/log/events/{DAY}.jsonl", json.dumps({"ts": ago(minutes=20), "kind": "land.ok", "slug": f"improve-{pid}", **extra}) + "\n")

    def test_a_retro_proposal_inside_its_ttl_waits_for_a_go_or_a_close_only(self):
        self.retro(problem="p")
        c = self.card("r1")
        self.assertEqual((c["stage"], c["why"], c["who"], c.step), ("framed", "à décider", "director", "awaiting-verdict"))
        self.assertEqual(c.verdicts, {"go", "close"})
        self.assertEqual((c["source"], c["origin"], c["kind"], c["context"], c["problem"], c["title"]), ("retro", "auto", "process", "", "p", "Une rétro"))

    def test_a_classic_card_with_a_go_and_no_land_ok_is_archived_whatever_its_session_says(self):
        self.proposal("a1")
        self.answer("a1", "go")
        self.session("s1", "improve-a1", "running", started=10)
        self.put("runtime/improve-queue/a1", "")
        c = self.card("a1")
        self.assertEqual((c["stage"], c["why"], c["who"], c.step, c["run"], c.verdicts), ("closed", "archivée", "", "closed", None, set()))
        self.assertEqual(c["done_at"], "2026-11-03T11:30:00+01:00")   # the day of its Go

    def test_an_answered_proposal_is_archived_and_only_a_close_says_fermee(self):
        for pid, verdict in (("l1", "later"), ("r2", "reframe"), ("c1", "close")):
            self.proposal(pid)
            self.answer(pid, verdict)
        self.assertEqual([(self.card(p)["why"], self.card(p).verdicts) for p in ("l1", "r2", "c1")],
                         [("archivée", set()), ("archivée", set()), ("fermée", set())])

    def test_an_idea_with_no_framing_and_no_journal_is_archived(self):
        self.idea("d1", "Une idée\nsur deux lignes")
        c = self.card("d1")
        self.assertEqual((c["stage"], c["why"], c.step, c["title"], c["idea"]), ("closed", "archivée", "closed", "Une idée", "Une idée\nsur deux lignes"))
        self.assertEqual(c.verdicts, set())

    def test_a_landed_card_reads_livree_from_its_land_ok_alone(self):
        self.proposal("a1", files=["departments/x/study.md"])
        self.answer("a1", "go", at=ago(hours=3))
        self.assertEqual(self.card("a1")["why"], "archivée")   # no land.ok: never landed as far as the archive knows
        self.land_ok("a1", commits=["abc"], checks=["tests: 5 (1.0 s)"])
        c = self.card("a1")
        self.assertEqual((c["stage"], c["why"], c.step, c["done_at"], c["report"]), ("delivered", "livrée", "delivered", ago(minutes=20), "departments/x/study.md"))
        self.assertEqual(c["land"], {"at": ago(minutes=20), "commits": ["abc"], "checks": ["tests: 5 (1.0 s)"]})
        self.assertEqual((c.verdicts, c["run"]), (set(), None))

    def test_a_card_delivered_by_its_agent_reads_livree_from_the_card_delivered_event(self):
        self.proposal("a2", files=["departments/x/study.md"])
        self.answer("a2", "go", at=ago(hours=3))
        self.put(f"memory/log/events/{DAY}.jsonl", json.dumps({"ts": ago(minutes=20), "kind": "card.delivered", "card": "a2", "slug": "improve-a2", "ref": "abc1234"}) + "\n")
        c = self.card("a2")
        self.assertEqual((c["stage"], c["why"], c.step, c["done_at"]), ("delivered", "livrée", "delivered", ago(minutes=20)))

    def test_a_landed_card_leaves_the_board_after_thirty_days_unless_it_is_a_study(self):
        self.proposal("old")
        self.put("memory/log/events/2026-09-24.jsonl", json.dumps({"ts": (NOW - timedelta(days=40)).isoformat(), "kind": "land.ok", "slug": "improve-old"}) + "\n")
        self.assertEqual(self.flow.board(), [])
        self.proposal("study", files=["instance/guildery/departments/x/study.md"])
        self.put("memory/log/events/2026-09-25.jsonl", json.dumps({"ts": (NOW - timedelta(days=40)).isoformat(), "kind": "land.ok", "slug": "improve-study"}) + "\n")
        self.assertEqual([c.id for c in self.flow.board()], ["study"])

    def test_close_and_expiry(self):
        self.proposal("a1")
        self.answer("a1", "close")
        c = self.card("a1")
        self.assertEqual((c["stage"], c["why"], c.step, c["done_at"]), ("closed", "fermée", "closed", "2026-11-03T11:30:00+01:00"))
        self.retro(week_ending="2026-10-20")
        r = self.card("r1")
        self.assertEqual((r["stage"], r["why"], r["done_at"]), ("closed", "expirée sans Go", "2026-10-20"))
        self.assertEqual(r.verdicts, set())

    def test_a_journal_card_armed_from_a_retro_takes_its_framing_from_its_own_file_only(self):
        self.put("core/prompts/orchestrator.md", "# orchestrator\n")
        self.retro(problem="le problème de la rétro", change="le changement de la rétro")
        self.flow.decide("r1", "go")   # arms the card: its framing is still to come
        c = self.card("r1")
        self.assertEqual((c["stage"], c["problem"], c["change"], c["framed_at"], c["mode"]), ("dropped", None, None, None, "orchestrated"))
        self.assertIn("Une rétro", c["idea"])   # the idea quotes the proposal: the day file is read for that, once
        self.put("memory/log/proposals/r1.json", {"source": "director", "framed_at": ago(hours=1), "proposals": [
            {"id": "r1", "title": "Cadré par l'orchestrateur", "kind": "process", "problem": "le problème cadré"}]})
        c = self.card("r1")
        self.assertEqual((c["stage"], c["title"], c["problem"], c["change"], c["source"]), ("framed", "Cadré par l'orchestrateur", "le problème cadré", None, "retro"))

    def test_origin_theme_scope_and_pr_of_an_instance(self):
        self.put("core/etc/improvement-themes.json", {"themes": [{"id": "t1", "label": "Un thème"}], "assign": {"a1": "t1", "a2": "nope"}})
        self.put("core/etc/modules.json", {"v": 1, "modules": [{"id": "m1", "label": "M", "owner": "guildery", "files": [], "switch": None}]})
        self.put("departments/roster.json", {"departments": [{"id": "sec"}]})
        self.put("memory/log/proposals/x.json", {"source": "instance", "proposals": [
            {"id": "a1", "title": "x", "scope": "module:m1", "pr": 7}, {"id": "a2", "title": "y", "scope": "module:zz", "origin": "sec"}]})
        a1, a2 = self.card("a1"), self.card("a2")
        self.assertEqual((a1["origin"], a1["theme"], a1["scope"], a1["pr"]), ("instance", "t1", "module:m1", 7))
        self.assertEqual((a2["theme"], a2["scope"]), ("", "instance"))
        self.put("memory/log/proposals/y.json", {"source": "director", "proposals": [{"id": "a3", "title": "z", "origin": "sec"}]})
        self.assertEqual(self.card("a3")["origin"], "sec")

    def test_the_board_is_newest_first_and_filters_by_context(self):
        self.proposal("a1")
        self.idea("d9", "x", card_context="tempo", at=ago(days=2))
        self.assertEqual([c.id for c in self.flow.board()], ["a1", "d9"])   # newest first
        self.assertEqual([c.id for c in self.flow.board("self")], ["a1"])
        self.assertEqual([c.id for c in self.flow.board("tempo")], ["d9"])
        self.assertEqual([c.id for c in self.flow.board("nope")], [])


class Decide(Case):
    def test_where_goes_only_with_a_go_on_the_guilderys_board(self):
        self.proposal("c1")
        for verdict, note in (("later", ""), ("reframe", "plus petit"), ("close", "")):
            with self.subTest(verdict), self.assertRaises(FlowRefused) as e:
                self.flow.decide("c1", verdict, note, where="cloud")
            self.assertEqual((e.exception.kind, e.exception.field), ("invalid", "where"))
        self.assertEqual(self.inbox(), [])

    def test_the_mode_lives_in_workers_json_as_the_engine_reads_it(self):
        """improve_where is the default (_improve_cloud routes a Go that names no place there), improve_both the second place;
        the other keys of the file are kept. Absent: « Local seulement »."""
        self.assertEqual(self.flow.modes.get("self"), self.flow.modes.get(""))
        self.assertEqual((self.flow.modes.get("self").mode, self.flow.modes.get("self").default), ("local", "local"))
        self.put("operating/workers.json", {"max_workers": 4, "improve_where": "cloud"})   # set by `bin/guildery improve-where cloud`
        self.assertEqual((self.flow.modes.get("self").mode, self.flow.modes.get("self").choices), ("cloud", ("cloud",)))
        self.flow.modes.set("self", "both", "cloud")
        self.assertEqual(json.loads((self.home / "operating/workers.json").read_text()), {"max_workers": 4, "improve_where": "cloud", "improve_both": True})
        self.flow.modes.set("self", "local")
        self.assertEqual(json.loads((self.home / "operating/workers.json").read_text()), {"max_workers": 4, "improve_where": "local", "improve_both": False})
        self.assertIsNone(self.flow.modes.get("tempo"))
        cases = [("tempo", "both", None, "context"), ("self", "partout", None, "mode"), ("self", "both", "lune", "default"), ("self", "local", "cloud", "default")]
        for ctx, mode, default, field in cases:
            with self.subTest(ctx=ctx, mode=mode, default=default), self.assertRaises(FlowRefused) as e:
                self.flow.modes.set(ctx, mode, default)
            self.assertEqual((e.exception.kind, e.exception.field), ("invalid", field))
        self.assertEqual(self.flow.modes.get("self").mode, "local")

    def test_the_board_mode_has_no_card_mode_any_more(self):
        """Every card is orchestrated: BoardMode has no `cards`, BoardModes no `set_cards`; `set` keeps a stray `card_mode` key as any other."""
        modes = self.flow.modes
        self.assertFalse(hasattr(modes.get("self"), "cards"))
        self.assertFalse(hasattr(modes, "set_cards"))
        self.put("operating/workers.json", {"max_workers": 4, "card_mode": "classic"})
        modes.set("self", "both", "cloud")
        self.assertEqual(json.loads((self.home / "operating/workers.json").read_text()),
                         {"max_workers": 4, "card_mode": "classic", "improve_where": "cloud", "improve_both": True})

    def test_the_focus_mode_is_card_focus_in_workers_json_and_keeps_the_other_keys(self):
        """`card_focus` (Mode présence: the engine holds a Go not yet told) is read by get, written by set_focus; every other key kept."""
        modes = self.flow.modes
        base = {"max_workers": 4}
        self.put("operating/workers.json", base)
        self.assertFalse(modes.get("self").focus)
        self.assertTrue(modes.set_focus("self", True).focus)
        self.assertEqual(json.loads((self.home / "operating/workers.json").read_text()), {**base, "card_focus": True})
        self.assertFalse(modes.set_focus("", False).focus)
        self.assertEqual(json.loads((self.home / "operating/workers.json").read_text()), {**base, "card_focus": False})
        before = (self.home / "operating/workers.json").read_text()
        for ctx, on, field in (("acme", True, "context"), ("self", "yes", "focus")):
            with self.subTest(ctx=ctx, on=on), self.assertRaises(FlowRefused) as e:
                modes.set_focus(ctx, on)
            self.assertEqual((e.exception.kind, e.exception.field), ("invalid", field))
        self.assertEqual((self.home / "operating/workers.json").read_text(), before)

    def test_refusals_write_nothing(self):
        self.proposal("a1")
        self.idea("d1")
        cases = [("zz", "go", "invalid", "task", "amélioration introuvable"), ("x" * 41, "go", "invalid", "task", "amélioration introuvable"),
                 ("a1", "maybe", "invalid", "verdict", "réponse inconnue"), ("d1", "go", "conflict", None, "carte archivée : déjà livrée ou fermée"),
                 ("d1", "close", "conflict", None, "carte archivée : déjà livrée ou fermée")]   # an idea of the inbox with no journal: archived
        for pid, verdict, kind, field, msg in cases:
            with self.subTest(pid=pid, verdict=verdict), self.assertRaises(FlowRefused) as e:
                self.flow.decide(pid, verdict)
            self.assertEqual((e.exception.kind, e.exception.field, str(e.exception)), (kind, field, msg))
        self.assertEqual((self.inbox(), self.woke), ([], []))

class Idea(Case):
    """An idea arms an orchestrated card; the orchestrated path itself is tested in test_proposal_flow_orchestrated."""
    def setUp(self):
        super().setUp()
        self.put("core/prompts/orchestrator.md", "# orchestrator\n")

    def cards(self):
        return sorted((self.home / "memory/log/cards").glob("*.jsonl"))

    def test_an_idea_gets_the_days_next_id_and_arms_a_card_without_asking_aiops(self):
        self.proposal(f"{DAY}-d1")
        pid = self.flow.idea("  une idée \r\n")
        self.assertEqual(pid, f"{DAY}-d2")
        self.assertEqual(self.inbox(), [])
        self.assertEqual(self.woke, [1])
        c = self.card(pid)
        self.assertEqual((c["stage"], c["idea"]), ("dropped", "une idée"))

    def test_an_idea_for_a_context_is_refused_and_nothing_is_written(self):
        with self.assertRaises(FlowRefused) as e:
            self.flow.idea("pour Tempo", context="tempo")
        self.assertEqual((e.exception.kind, str(e.exception)), ("conflict", "ce board n'a pas encore de chemin orchestré"))
        self.assertEqual((self.inbox(), self.cards(), self.woke), ([], [], []))

    def test_empty_invalid_context_paused_and_duplicate_are_refused_without_writing(self):
        self.flow.idea("une")
        self.assertEqual(len(self.cards()), 1)
        cases = [(("  ",), "invalid", "idée vide"), (("x", "self"), "invalid", "contexte invalide"), (("x", "A b"), "invalid", "contexte invalide")]
        for args, kind, msg in cases:
            with self.subTest(args), self.assertRaises(FlowRefused) as e:
                self.flow.idea(*args)
            self.assertEqual((e.exception.kind, str(e.exception)), (kind, msg))
        with self.assertRaises(FlowRefused) as e:
            self.flow.idea("une")
        self.assertEqual((e.exception.kind, str(e.exception)), ("conflict", f"idée déjà déposée à l'instant ({DAY}-d1) : elle est en cours de cadrage"))
        self.flow.idea("autre")
        self.put("operating/NO_IMPROVE", "")
        with self.assertRaises(FlowRefused) as e:
            self.flow.idea("encore")
        self.assertEqual(str(e.exception), "auto-amélioration en pause (operating/NO_IMPROVE)")
        self.assertEqual((len(self.cards()), self.inbox()), (2, []))

    def test_the_same_idea_long_after_is_not_a_duplicate(self):
        self.idea(f"{DAY}-d1", "une", at=ago(minutes=10))
        self.assertEqual(self.flow.idea("une"), f"{DAY}-d2")


class Advance(Case):
    """« Play » on an archived card has nothing to relaunch; the orchestrated cards' relaunch is tested in test_proposal_flow_orchestrated."""
    def test_play_is_refused_while_improvement_is_paused(self):
        self.idea("d1")
        self.put("operating/NO_IMPROVE", "pause\n")
        with self.assertRaises(FlowRefused):
            self.flow.advance("d1")

    def test_a_classic_card_has_no_stall_to_relaunch(self):
        self.idea("d1", at=ago(hours=5))
        self.assertNotIn("framing_stall", self.card("d1").data)
        self.assertNotIn("go_stall", self.card("d1").data)
        with self.assertRaises(FlowRefused) as e:
            self.flow.advance("d1")
        self.assertEqual(str(e.exception), "carte archivée : rien à relancer")


class Landings(Case):
    def test_events_by_branch_oldest_first_and_only_land_kinds(self):
        lines = [{"ts": ago(minutes=5), "kind": "land.ok", "slug": "improve-a1"}, {"ts": ago(minutes=9), "kind": "land.refused", "slug": "improve-a1", "reason": "test"},
                 {"ts": ago(minutes=7), "kind": "tick", "slug": "improve-a1"}, {"ts": ago(minutes=3), "kind": "land.held", "slug": "improve-b2"}]
        self.put(f"memory/log/events/{DAY}.jsonl", "\n".join(json.dumps(x) for x in lines) + "\nnot json\n")
        got = self.flow.landings()
        self.assertEqual({k: [e["kind"] for e in v] for k, v in got.items()}, {"improve-a1": ["land.refused", "land.ok"], "improve-b2": ["land.held"]})
        self.assertEqual(list(self.flow.landings("b2")), ["improve-b2"])
        self.assertEqual(self.flow.landings("zz"), {"improve-zz": []})


class Contexts(Case):
    def declare(self, doc=TEMPO, name="tempo.json"):
        self.put(f"contexts/{name}", doc if isinstance(doc, str) else json.dumps(doc))

    def test_declared_contexts_in_file_order_with_their_workflow_and_train(self):
        self.assertEqual(self.flow.contexts(), [])
        self.declare()
        (c,) = self.flow.contexts()
        self.assertEqual((c.id, c.label, c.repo, c.pr_target, [s.id for s in c.steps], c.wait_causes), ("tempo", "Tempo", "acme/shop", "staging", [s["id"] for s in TEMPO["workflow"]["steps"]], {"awaiting-verdict": "verdict"}))
        self.assertEqual([t["kind"] for t in c.train], ["work", "pr", "base"])

    def test_a_context_is_wired_and_has_a_branch_tag_only_once_wired(self):
        """`status: wired` makes the board wired (an idea arms an orchestrated card of it), served by modes.get; `branches.tag` is the
        instance tag of its work branches ("" when invalid). A declared-not-wired context has no mode."""
        self.declare({**TEMPO, "status": "declared-not-wired"})
        self.assertIsNone(self.flow.modes.get("tempo"))
        self.assertFalse(self.flow.contexts()[0].wired)
        self.declare({**TEMPO, "status": "wired", "branches": {"pr_target": "staging", "tag": "g2"}})
        (c,) = self.flow.contexts()
        self.assertEqual((c.wired, c.tag, self.flow.modes.get("tempo").context), (True, "g2", "tempo"))
        self.declare({**TEMPO, "status": "wired", "branches": {"tag": "g 2!"}})
        (c,) = self.flow.contexts()
        self.assertEqual((c.wired, c.tag), (True, ""))

    def test_an_unusable_file_is_ignored_and_said_once(self):
        self.declare("{nope", "a.json")
        self.declare({**TEMPO, "id": "self"}, "b.json")
        self.declare({**TEMPO, "train": [{"id": "x"}]}, "c.json")
        for _ in range(2):
            self.assertEqual([c.id for c in self.flow.contexts()], ["tempo"])
        self.assertEqual([w for w, _ in self.warned], ["context-ignored", "context-ignored", "train-ignored"])
        self.assertEqual(self.warned[1][1]["why"], "id invalide")

    def test_a_context_file_that_still_declares_the_old_landing_step_keeps_its_prs(self):
        old = json.loads(json.dumps(TEMPO).replace('"delivering"', '"landing"'))
        self.declare(old)
        self.gh.rest["repos/acme/shop/issues?state=open&per_page=60"] = []
        self.gh._prs += [{"number": 8, "title": "PR ouverte", "state": "OPEN", "baseRefName": "staging", "createdAt": ago(hours=5),
                          "url": "https://github.com/acme/shop/pull/8", "headRefName": "d1-x"}]
        r = self.flow.read_context("tempo")
        self.assertEqual([(c.number, c.step) for c in r.cards], [(8, "delivering")])
        self.assertEqual([(p.task, p.head, p.step) for p in r.prs], [("gh-8", "d1-x", "delivering")])   # not dropped for lack of the new id

    def test_read_context_lists_issues_and_prs_and_keeps_the_last_14_days(self):
        self.declare()
        self.gh.rest["repos/acme/shop/issues?state=open&per_page=60"] = [
            {"number": 1, "title": "Une issue", "created_at": ago(days=1), "html_url": "https://github.com/acme/shop/issues/1"},
            {"number": 2, "title": "Une PR vue comme issue", "created_at": ago(days=1), "pull_request": {}}]
        self.gh._prs += [
            {"number": 8, "title": "PR ouverte", "state": "OPEN", "baseRefName": "staging", "createdAt": ago(hours=5), "url": "https://github.com/acme/shop/pull/8", "headRefName": "d1-x"},
            {"number": 9, "title": "Fusionnée", "state": "MERGED", "baseRefName": "staging", "createdAt": ago(days=3), "mergedAt": ago(days=2), "url": "https://github.com/acme/shop/pull/9", "headRefName": "d2"},
            {"number": 10, "title": "Trop vieille", "state": "MERGED", "baseRefName": "staging", "createdAt": ago(days=30), "mergedAt": ago(days=20), "headRefName": "d3"},
            {"number": 11, "title": "Fermée", "state": "CLOSED", "baseRefName": "staging", "createdAt": ago(days=4), "closedAt": ago(days=3), "headRefName": "d4"},
            {"number": 12, "title": "Autre base", "state": "OPEN", "baseRefName": "main", "createdAt": ago(hours=1), "headRefName": "d5"}]
        r = self.flow.read_context("tempo")
        self.assertEqual([(c.number, c.step, c.pr, c.url) for c in r.cards], [
            (8, "delivering", True, "https://github.com/acme/shop/pull/8"), (1, "framing", False, "https://github.com/acme/shop/issues/1"),
            (9, "delivered", True, "https://github.com/acme/shop/pull/9"), (11, "rejected", True, None)])
        self.assertEqual([(p.task, p.head, p.step) for p in r.prs], [("gh-8", "d1-x", "delivering"), ("gh-9", "d2", "delivered"), ("gh-11", "d4", "rejected")])

    def test_a_step_the_workflow_lacks_gets_no_card_and_no_repo_no_call(self):
        doc = json.loads(json.dumps(TEMPO))
        doc["workflow"]["steps"] = [s for s in doc["workflow"]["steps"] if s["id"] in ("framing", "building")]
        self.declare(doc)
        self.gh._prs.append({"number": 8, "title": "PR", "state": "OPEN", "baseRefName": "staging", "createdAt": ago(hours=5), "headRefName": "d1"})
        self.gh.rest["repos/acme/shop/issues?state=open&per_page=60"] = []
        self.assertEqual(self.flow.read_context("tempo").cards, ())
        no_repo = {**TEMPO, "repo": None}
        self.declare(no_repo)
        self.gh.calls.clear()
        self.assertEqual(self.flow.read_context("tempo").cards, ())
        self.assertEqual(self.gh.calls, [])

    def test_unknown_context_and_a_github_failure(self):
        with self.assertRaises(FlowRefused) as e:
            self.flow.read_context("tempo")
        self.assertEqual((e.exception.kind, e.exception.field), ("invalid", "context"))
        self.declare()
        self.gh.fail = "offline"
        with self.assertRaises(FlowRefused) as e:
            self.flow.read_context("tempo")
        self.assertEqual(e.exception.kind, "unavailable")

    def test_an_archived_context_card_reads_livree_only_when_its_pr_merged(self):
        self.declare()
        self.idea("d1", "pour Tempo", card_context="tempo")
        c = self.card("d1")
        self.assertEqual((c["stage"], c.step, c["why"], c.verdicts), ("closed", "rejected", "archivée", set()))   # the context's workflow has no « closed » step
        self.gh.rest["repos/acme/shop/issues?state=open&per_page=60"] = []
        self.gh._prs.append({"number": 8, "title": "PR", "state": "OPEN", "baseRefName": "staging", "createdAt": ago(hours=5), "headRefName": "d1-tempo"})
        self.flow.read_context("tempo")
        c = self.card("d1")
        self.assertEqual((c.step, c["stage"], c.verdicts), ("rejected", "closed", set()))   # an open PR is no landing of an archived card
        self.gh._prs[0].update(state="MERGED", mergedAt=ago(hours=1))
        self.flow.read_context("tempo")
        c = self.card("d1")
        self.assertEqual((c.step, c["stage"], c["why"], c.verdicts), ("delivered", "delivered", "livrée", set()))
        self.assertEqual(c["done_at"], moment.paris_epoch((NOW - timedelta(hours=1)).timestamp()))

    def test_a_tagged_context_card_adopts_only_the_pr_whose_branch_carries_the_tag(self):
        self.declare({**TEMPO, "status": "wired", "branches": {"pr_target": "staging", "tag": "g2"}})
        self.proposal("d1", context="tempo")
        self.gh.rest["repos/acme/shop/issues?state=open&per_page=60"] = []
        self.gh._prs.append({"number": 8, "title": "PR", "state": "MERGED", "baseRefName": "staging", "createdAt": ago(hours=5),
                             "mergedAt": ago(hours=1), "headRefName": "d1-x"})
        self.flow.read_context("tempo")
        self.assertEqual(self.card("d1").step, "rejected")   # an archive whose merged PR does not carry the tag: not its PR
        self.gh._prs[0]["headRefName"] = "d1-g2-x"
        self.flow.read_context("tempo")
        self.assertEqual(self.card("d1").step, "delivered")

    def test_a_context_cards_build_session_is_not_read(self):
        self.declare()
        self.proposal("d1", context="tempo", issue=42)
        self.answer("d1", "go", at=ago(hours=3))
        self.session("s1", "build-42", "done", started=60, ended=50)
        c = self.card("d1")
        self.assertEqual((c["stage"], c["why"], c["run"]), ("closed", "archivée", None))


DATA = {"id": "data", "label": "Data", "repo": {"github": ["acme/flows", "acme/analysis"]}, "branches": {"pr_target": "master"},
        "board": {"issues": False, "prs_of": "me"},
        "intake": {"project": "acme/48", "assignee": "me", "groups": [
            {"id": "frame", "label": "À cadrer", "go": "Partir au cadrage", "statuses": ["Planned", "Selected"]},
            {"id": "resume", "label": "À reprendre", "go": "Récupérer", "statuses": ["In Progress", "In Review"], "resume": True}]},
        "workflow": TEMPO["workflow"]}


class ProjectGithub(FakeGithub):
    """FakeGithub plus `graphql`: the project search answers `search` (nodes), one page; `queries` records the variables."""
    def __init__(self, repo, nodes=()):
        super().__init__(repo)
        self.nodes, self.queries = list(nodes), []

    def graphql(self, query, **variables):
        self._enter("api", "graphql", variables.get("q"))
        self.queries.append(variables)
        return {"data": {"search": {"pageInfo": {"hasNextPage": False, "endCursor": None}, "nodes": self.nodes}}}


def issue(repo, n, status, project=48, owner="acme", title=None):
    return {"number": n, "title": title or f"Issue {n}", "url": f"https://github.com/{repo}/issues/{n}", "updatedAt": ago(hours=n % 24),
            "repository": {"nameWithOwner": repo},
            "projectItems": {"nodes": [{"project": {"number": project, "owner": {"login": owner}}, "status": status and {"name": status}}]}}


class DataContext(Case):
    """A context on two repositories whose issues enter only by its intake (proposal 2026-11-04-d4)."""
    def setUp(self):
        super().setUp()
        self.ghs = {r: ProjectGithub(r) for r in ("acme/flows", "acme/analysis")}
        self.flow = ProposalFlow(self.home, StateStore(self.home, clock=lambda: NOW), Settings.load(self.home, environ={}), self.git, lambda repo: self.ghs[repo],
                                 wake=lambda: self.woke.append(1), warn=lambda what, **f: self.warned.append((what, f)), clock=lambda: NOW)
        self.put("contexts/data.json", DATA)

    def pr(self, repo, n, who, assignees=(), state="OPEN", **extra):
        self.ghs[repo]._prs.append({"number": n, "title": f"PR {n}", "state": state, "baseRefName": "master", "createdAt": ago(hours=n),
                                    "headRefName": f"b{n}", "author": {"login": who}, "assignees": [{"login": a} for a in assignees], **extra})

    def test_two_repositories_no_issue_only_my_prs_and_the_id_carries_the_repository(self):
        (c,) = self.flow.contexts()
        self.assertEqual((c.repo, c.repos, c.issues, c.mine, [g.id for g in c.intake.groups]), ("acme/flows", ("acme/flows", "acme/analysis"), False, "me", ["frame", "resume"]))
        self.pr("acme/flows", 7, "me")
        self.pr("acme/flows", 8, "someone")
        self.pr("acme/flows", 9, "someone", assignees=["me"])
        self.pr("acme/analysis", 7, "me")
        self.pr("acme/analysis", 5, "me", state="MERGED", mergedAt=ago(days=1))
        r = self.flow.read_context("data")
        self.assertEqual(sorted((x.task, x.step, x.repo) for x in r.cards), [
            ("gh-analysis-5", "delivered", "acme/analysis"), ("gh-analysis-7", "delivering", "acme/analysis"),
            ("gh-flows-7", "delivering", "acme/flows"), ("gh-flows-9", "delivering", "acme/flows")])
        self.assertEqual({p.task for p in r.prs}, {"gh-flows-7", "gh-flows-9", "gh-analysis-7", "gh-analysis-5"})
        self.assertEqual([x for g in self.ghs.values() for x in g.calls if x[0] == "api"], [])   # no issue read

    def test_the_intake_groups_my_project_issues_by_status_and_leaves_the_rest_out(self):
        self.ghs["acme/flows"].nodes = [issue("acme/flows", 1, "Selected"), issue("acme/flows", 2, "Planned"), issue("acme/analysis", 1, "In Review"),
                                        issue("acme/flows", 3, "Done"), issue("acme/flows", 4, None), issue("acme/flows", 5, "Selected", project=12),
                                        issue("acme/other", 6, "Selected"), {"broken": True}]
        items = self.flow.intakes.items("data")
        self.assertEqual(sorted((i.ref, i.group, i.status, i.card) for i in items), [
            ("acme/analysis#1", "resume", "In Review", None), ("acme/flows#1", "frame", "Selected", None), ("acme/flows#2", "frame", "Planned", None)])
        (q,) = self.ghs["acme/flows"].queries
        self.assertEqual(q["q"], "is:issue is:open assignee:me project:acme/48 repo:acme/flows repo:acme/analysis")

    def test_a_go_is_refused_on_a_context_board_and_an_item_launched_before_stays_launched(self):
        self.ghs["acme/flows"].nodes = [issue("acme/flows", 1, "Selected", title="Un chantier"), issue("acme/analysis", 1, "In Progress")]
        self.idea("d1", "Un chantier\n\nEntrée du contexte data : acme/flows#1 (Selected au projet acme/48)", card_context="data")   # a card of the old flow
        self.assertEqual({i.ref: i.card for i in self.flow.intakes.items("data")}, {"acme/flows#1": "d1", "acme/analysis#1": None})
        with self.assertRaises(FlowRefused) as e:
            self.flow.intakes.go("data", "acme/flows#1")
        self.assertEqual((e.exception.kind, str(e.exception)), ("conflict", "acme/flows#1 est déjà lancée : carte d1"))
        with self.assertRaises(FlowRefused) as e:
            self.flow.intakes.go("data", "acme/analysis#1")
        self.assertEqual((e.exception.kind, str(e.exception)), ("conflict", "ce board n'a pas encore de chemin orchestré"))
        self.assertEqual(self.inbox(), [])
        self.assertEqual({i.ref: i.card for i in self.flow.intakes.items("data")}, {"acme/flows#1": "d1", "acme/analysis#1": None})
        self.assertFalse((self.home / "memory/log/cards").exists())

    def test_refusals_write_nothing(self):
        self.ghs["acme/flows"].nodes = [issue("acme/flows", 1, "Done")]
        for ctx, ref, kind in (("data", "acme/flows#1", "invalid"), ("data", "not a ref", "invalid"), ("nope", "acme/flows#1", "invalid")):
            with self.assertRaises(FlowRefused) as e:
                self.flow.intakes.go(ctx, ref)
            self.assertEqual(e.exception.kind, kind)
        self.put("contexts/tempo.json", TEMPO)
        with self.assertRaises(FlowRefused) as e:
            self.flow.intakes.items("tempo")
        self.assertEqual((e.exception.kind, e.exception.field), ("invalid", "context"))
        self.ghs["acme/flows"].fail = "HTTP 403: Your token has not been granted the required scopes: read:project"
        with self.assertRaises(FlowRefused) as e:
            self.flow.intakes.items("data")
        self.assertEqual(e.exception.kind, "unavailable")
        self.assertIn("read:project", str(e.exception))
        self.assertEqual(self.inbox(), [])

    def test_an_invalid_intake_is_said_once_and_the_context_stays(self):
        self.put("contexts/data.json", {**DATA, "intake": {"project": "acme", "assignee": "me", "groups": []}})
        for _ in range(2):
            (c,) = self.flow.contexts()
            self.assertIsNone(c.intake)
        self.assertEqual([w for w, _ in self.warned], ["intake-ignored"])


TEMPO_INTAKE = {**TEMPO, "board": {"issues": False}, "intake": {"groups": [{"id": "frame", "label": "À cadrer", "go": "Partir au cadrage"}]}}


def plain(repo, n, who="me", kind="User", title=None):
    """An issue of the search without a project: no projectItems, its author."""
    return {"number": n, "title": title or f"Issue {n}", "url": f"https://github.com/{repo}/issues/{n}", "updatedAt": ago(hours=n),
            "repository": {"nameWithOwner": repo}, "author": {"__typename": kind, "login": who}}


class IntakeWithoutProject(Case):
    """Tempo: no project, no assignee; every open issue of its repository but a bot's enters by « Entrées » (proposal 2026-11-04-d11)."""
    def setUp(self):
        super().setUp()
        self.gh = ProjectGithub("acme/shop")
        self.flow = ProposalFlow(self.home, StateStore(self.home, clock=lambda: NOW), Settings.load(self.home, environ={}), self.git, lambda repo: self.gh,
                                 wake=lambda: self.woke.append(1), warn=lambda what, **f: self.warned.append((what, f)), clock=lambda: NOW)
        self.put("contexts/tempo.json", TEMPO_INTAKE)

    def test_one_group_every_open_issue_but_a_bots_without_status_nor_project_scope(self):
        (c,) = self.flow.contexts()
        self.assertEqual((c.issues, c.mine, c.intake.project, c.intake.assignee, [(g.id, g.statuses) for g in c.intake.groups]),
                         (False, None, "", None, [("frame", ())]))
        self.gh.nodes = [plain("acme/shop", 1), plain("acme/shop", 2, who="someone"), plain("acme/shop", 5, who="renovate", kind="Bot"),
                         plain("acme/shop", 6, who="dependabot[bot]"), plain("acme/other", 7)]
        items = self.flow.intakes.items("tempo")
        self.assertEqual([(i.ref, i.group, i.status) for i in items], [("acme/shop#1", "frame", ""), ("acme/shop#2", "frame", "")])
        (q,) = self.gh.queries
        self.assertEqual(q["q"], "is:issue is:open repo:acme/shop")
        (call,) = [x for x in self.gh.calls if x[0] == "api"]
        self.assertNotIn("projectItems", str(self.gh.queries) + str(call))

    def test_the_issue_a_card_of_the_context_was_built_from_is_never_an_entry(self):
        self.put("memory/log/proposals/w.json", {"proposals": [{"id": "2026-11-04-d9", "context": "tempo", "issue": 2},
                                                              {"id": "2026-11-04-d8", "context": "other", "issue": 3}]})
        self.gh.nodes = [plain("acme/shop", 1), plain("acme/shop", 2), plain("acme/shop", 3)]
        self.assertEqual([i.ref for i in self.flow.intakes.items("tempo")], ["acme/shop#1", "acme/shop#3"])

    def test_the_board_reads_no_issue_and_a_go_is_refused_without_a_card(self):
        self.gh._prs.append({"number": 9, "title": "PR 9", "state": "OPEN", "baseRefName": "staging", "createdAt": ago(hours=1), "headRefName": "b9"})
        r = self.flow.read_context("tempo")
        self.assertEqual([(x.task, x.step) for x in r.cards], [("gh-9", "delivering")])
        self.assertEqual([x for x in self.gh.calls if x[0] == "api"], [])   # no issue read: they enter by the intake
        self.gh.nodes = [plain("acme/shop", 3, title="Exporter les heures")]
        with self.assertRaises(FlowRefused) as e:
            self.flow.intakes.go("tempo", "acme/shop#3")
        self.assertEqual((e.exception.kind, str(e.exception)), ("conflict", "ce board n'a pas encore de chemin orchestré"))
        self.assertEqual(self.inbox(), [])
        self.assertEqual([(i.ref, i.card) for i in self.flow.intakes.items("tempo")], [("acme/shop#3", None)])

    def test_a_projectless_intake_takes_one_group_and_no_status(self):
        for bad in ({"groups": [{"id": "a", "label": "A", "go": "Go"}, {"id": "b", "label": "B", "go": "Go"}]},
                    {"groups": [{"id": "a", "label": "A", "go": "Go", "statuses": ["Todo"]}]},
                    {"project": "acme/48", "groups": [{"id": "a", "label": "A", "go": "Go", "statuses": ["Todo"]}]}):   # a project needs its assignee
            self.warned.clear()
            self.put("contexts/tempo.json", {**TEMPO_INTAKE, "intake": bad})
            (c,) = self.flow.contexts()
            self.assertIsNone(c.intake, bad)
        self.put("contexts/tempo.json", {**TEMPO_INTAKE, "intake": {"assignee": "me", "groups": TEMPO_INTAKE["intake"]["groups"]}})
        self.gh.nodes = []
        self.flow.intakes.items("tempo")
        self.assertEqual(self.gh.queries[-1]["q"], "is:issue is:open assignee:me repo:acme/shop")


class InstanceContexts(Case):
    """The Mauricio instance's own context files, as the repository ships them (never the live home's)."""
    def test_tempo_follows_selfs_steps_and_is_wired(self):
        from guildery.domain.stage import SELF_WORKFLOW
        tempo_file = next((p for p in Path(__file__).resolve().parents if (p / "guildery.conf").is_file()), Path(__file__).resolve().parents[2]) / "instance/mauricio/contexts/tempo.json"
        shutil.copy(tempo_file, self.put("contexts/tempo.json", ""))
        tempo = {c.id: c for c in self.flow.contexts()}["tempo"]
        self.assertNotIn("cards", json.loads(tempo_file.read_text())["board"])   # no card mode: every card is orchestrated
        self.assertTrue(tempo.wired)   # wired by the Director, 2026-11-06
        self.assertEqual([s.id for s in tempo.steps], ["framing", "awaiting-verdict", "go-sent", "building", "validation", "delivering", "delivered", "closed", "rejected"])
        labels = {s.id: s.label for s in tempo.steps}
        self.assertEqual({k: labels[k] for k in ("delivering", "delivered", "closed")}, {"delivering": "PR vers staging", "delivered": "Livré sur staging", "closed": "Fermée"})
        self.assertLessEqual({s.id for s in SELF_WORKFLOW}, {s.id for s in tempo.steps})
        self.assertEqual(self.warned, [])


class ForTree(unittest.TestCase):
    def test_the_real_adapters_read_a_throwaway_state_and_the_callers_warn_is_kept(self):
        with tempfile.TemporaryDirectory() as tmp:
            home, said = Path(tmp).resolve(), []
            (home / "contexts").mkdir()
            (home / "contexts/broken.json").write_text("{")
            settings = Settings.load(next((p for p in Path(__file__).resolve().parents if (p / "guildery.conf").is_file()), Path(__file__).resolve().parents[2]), {"GUILDERY_HOME": str(home), "INSTANCE_DIR": str(home)})
            flow = ProposalFlow.for_tree(home, StateStore(home), settings, warn=lambda what, **f: said.append(what))
            self.assertEqual((flow.board(), flow.contexts()), ([], []))
            self.assertEqual(said, ["context-ignored"])


if __name__ == "__main__":
    unittest.main()
