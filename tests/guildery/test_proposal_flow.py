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
from guildery.repository.git import GitError  # noqa: E402
from guildery.repository.github_fake import FakeGithub  # noqa: E402
from guildery.repository.settings import Settings  # noqa: E402
from guildery.repository.state_store import StateStore  # noqa: E402
from guildery.service.proposal_flow import BoardMode, FlowRefused, ProposalFlow  # noqa: E402

PARIS = ZoneInfo("Europe/Paris")
NOW = datetime(2026, 11, 3, 12, 0, tzinfo=PARIS)
DAY = "2026-11-03"
TEMPO = {"id": "tempo", "label": "Tempo", "repo": {"github": "acme/shop"}, "branches": {"pr_target": "staging"},
         "workflow": {"steps": [{"id": "framing", "label": "Cadrage"}, {"id": "awaiting-verdict", "label": "Attente", "waitCause": "verdict"},
                                {"id": "building", "label": "Construction"}, {"id": "landing", "label": "PR vers staging"},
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
    def test_a_framed_card_waits_for_the_verdict_and_takes_every_answer(self):
        self.proposal("a1", problem="p")
        c = self.card("a1")
        self.assertEqual((c["stage"], c["why"], c["who"], c.step), ("framed", "à décider", "director", "awaiting-verdict"))
        self.assertEqual(c.verdicts, {"go", "later", "reframe", "close"})
        self.assertEqual((c["source"], c["origin"], c["kind"], c["context"], c["problem"], c["title"]), ("director", "director", "process", "", "p", "Une amélioration"))

    def test_an_idea_not_framed_yet_is_dropped_and_only_closes(self):
        self.idea("d1", "Une idée\nsur deux lignes")
        c = self.card("d1")
        self.assertEqual((c["stage"], c["why"], c["who"], c.step, c["title"]), ("dropped", "AIOps la cadre", "ops", "framing", "Une idée"))
        self.assertEqual(c.verdicts, {"close"})

    def test_a_go_is_building_for_the_v1_and_go_sent_as_a_step_until_a_session_runs(self):
        self.proposal("a1")
        self.answer("a1", "go", handled=False)
        c = self.card("a1")
        self.assertEqual((c["stage"], c["why"], c["who"], c.step), ("building", "Go en attente du maestro", "governor", "go-sent"))
        self.answer("a1", "go", handled=True)
        self.assertEqual(self.card("a1")["why"], "Go transmis : le maestro la fait appliquer")
        self.session("s1", "improve-a1", "running", started=10)
        c = self.card("a1")
        self.assertEqual((c["stage"], c.step, c["who"]), ("building", "building", "guildery"))
        self.assertTrue(c["why"].startswith("application en cours depuis "))
        self.assertEqual(c["run"], {"id": "s1", "status": "running", "started_at": c["run"]["started_at"], "ended_at": None, "cost_usd": 1.5})

    def test_a_go_in_the_queue_and_a_failed_session(self):
        self.proposal("a1")
        self.answer("a1", "go", at=ago(hours=2))
        self.put("runtime/improve-queue/a1", "")
        self.assertEqual(self.card("a1")["why"], "Go en file : pool plein")
        (self.home / "runtime/improve-queue/a1").unlink()
        self.session("s1", "improve-a1", "failed", started=50, ended=40)
        self.assertEqual(self.card("a1")["why"], "application échouée : le maestro reprend")

    def test_a_new_go_since_the_run_applies_it_again(self):
        self.proposal("a1")
        self.session("s1", "improve-a1", "failed", started=50, ended=40)
        self.answer("a1", "go", at=ago(minutes=5), handled=False)
        c = self.card("a1")
        self.assertEqual((c["why"], c["run"]), ("Go en attente du maestro", None))

    def test_a_finished_run_lands_when_bin_land_says_so_and_waits_for_main_before(self):
        self.proposal("a1", files=["departments/x/study.md"])
        self.answer("a1", "go", at=ago(hours=3))
        self.session("s1", "improve-a1", "done", started=60, ended=50)
        self.assertEqual(self.card("a1")["why"], "appliquée, pas encore dans main (bin/land) : le maestro vérifie")
        self.put(f"memory/log/events/{DAY}.jsonl", json.dumps({"ts": ago(minutes=20), "kind": "land.ok", "slug": "improve-a1", "commits": ["abc"], "checks": ["tests: 5 (1.0 s)"]}) + "\n")
        c = self.card("a1")
        self.assertEqual((c["stage"], c["why"], c.step, c["done_at"], c["report"]), ("landed", "livrée", "delivered", ago(minutes=20), "departments/x/study.md"))
        self.assertEqual(c["land"], {"at": ago(minutes=20), "commits": ["abc"], "checks": ["tests: 5 (1.0 s)"]})
        self.assertEqual(c.verdicts, set())

    def test_a_landed_card_leaves_the_board_after_thirty_days_unless_it_is_a_study(self):
        self.proposal("old")
        self.session("s1", "improve-old", "done", started=60 * 24 * 40, ended=60 * 24 * 40 - 5)
        self.put("memory/log/events/2026-09-24.jsonl", json.dumps({"ts": (NOW - timedelta(days=40)).isoformat(), "kind": "land.ok", "slug": "improve-old"}) + "\n")
        self.assertEqual(self.flow.board(), [])

    def test_close_and_expiry(self):
        self.proposal("a1")
        self.answer("a1", "close")
        c = self.card("a1")
        self.assertEqual((c["stage"], c["why"], c.step, c["done_at"]), ("closed", "fermée", "closed", "2026-11-03T11:30:00+01:00"))
        self.put("memory/log/proposals/old.json", {"source": "retro", "week_ending": "2026-10-20", "proposals": [{"id": "r1", "title": "x"}]})
        r = self.card("r1")
        self.assertEqual((r["stage"], r["why"], r["done_at"]), ("closed", "expirée sans Go", "2026-10-20"))

    def test_later_and_reframe_say_what_happens(self):
        self.proposal("a1")
        self.answer("a1", "later")
        self.assertEqual((self.card("a1")["why"], self.card("a1")["who"]), ("pas maintenant", ""))
        self.answer("a1", "reframe", at=ago(minutes=1))
        self.assertEqual((self.card("a1")["why"], self.card("a1")["who"]), ("recadrage demandé à AIOps", "ops"))

    def test_origin_theme_scope_and_pr_of_an_instance(self):
        self.put("operating/improvement-themes.json", {"themes": [{"id": "t1", "label": "Un thème"}], "assign": {"a1": "t1", "a2": "nope"}})
        self.put("operating/modules.json", {"v": 1, "modules": [{"id": "m1", "label": "M", "owner": "guildery", "files": [], "switch": None}]})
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
        self.idea("d9", "x", card_context="tempo")
        self.assertEqual([c.id for c in self.flow.board()], ["a1", "d9"])   # newest first by the day the card was framed
        self.assertEqual([c.id for c in self.flow.board("self")], ["a1"])
        self.assertEqual([c.id for c in self.flow.board("tempo")], ["d9"])
        self.assertEqual([c.id for c in self.flow.board("nope")], [])


class Ux(Case):
    def setUp(self):
        super().setUp()
        self.proposal("u1", kind="ux")
        self.answer("u1", "go", at=ago(hours=3))
        self.session("s1", "improve-u1", "done", started=60, ended=50)

    def deliver(self, patch="p1"):
        self.put("bridge/review/improve-u1.md", "note")
        self.put("bridge/review/improve-u1-home-avant.png", "a")
        self.put("bridge/review/improve-u1-home-apres.png", "b")
        self.git.patch = patch

    def test_the_gate_walks_from_the_governor_to_the_directors_look(self):
        self.assertEqual(self.card("u1")["why"], "appliquée, preuve pas encore déposée : le maestro la demande")
        self.put("bridge/review/improve-u1.md", "note")
        self.assertEqual(self.card("u1")["why"], "appliquée, pas encore dans main (bin/land) : le maestro vérifie")
        self.deliver()
        c = self.card("u1")
        self.assertEqual((c["stage"], c["why"], c["who"], c.step, c["pairs"]), ("validate", "à valider : regarde son avant/après", "director", "validation", 1))

    def test_validate_writes_land_valid_and_the_event_and_no_message(self):
        self.deliver()
        out = self.flow.decide("u1", "go", "bien")
        self.assertEqual(out, "improve-u1")
        self.assertEqual((self.home / "runtime/land.valid/improve-u1").read_text(), "p1\n")
        ev = json.loads((self.home / f"memory/log/events/{DAY}.jsonl").read_text().splitlines()[-1])
        self.assertEqual((ev["kind"], ev["slug"], ev["patch"], ev["pairs"], ev["note"]), ("improve.validated", "improve-u1", "p1", 1, "bien"))
        self.assertEqual(self.inbox(), [])
        c = self.card("u1")
        self.assertEqual((c["stage"], c["why"], c["who"]), ("building", "validée : le tick la lande", "guildery"))

    def test_refuse_sends_the_note_to_the_governor_and_needs_one(self):
        self.deliver()
        with self.assertRaises(FlowRefused) as e:
            self.flow.decide("u1", "reframe", "  ")
        self.assertEqual((e.exception.kind, e.exception.field), ("invalid", "note"))
        self.flow.decide("u1", "reframe", "pas ça")
        text = self.inbox()[0].read_text()
        self.assertIn("answer: refuse\n", text)
        self.assertIn("**Refusée à la validation.**", text)
        self.assertIn("Note : pas ça", text)
        self.assertEqual(self.card("u1")["why"], "refusée : le maestro la renvoie à sa session avec ta note")

    def test_validate_without_a_pair_or_a_branch_is_a_conflict(self):
        self.put("bridge/review/improve-u1.md", "note")
        self.git.patch = "p1"
        with self.assertRaises(FlowRefused) as e:
            self.flow.decide("u1", "go")
        self.assertEqual(e.exception.kind, "conflict")
        self.assertIn("pas de paire", str(e.exception))


class Decide(Case):
    def test_go_writes_one_message_for_the_governor_in_the_cards_conversation(self):
        self.proposal("a1", title="Mon titre")
        mid = self.flow.decide("a1", "go", "vas-y")
        (f,) = self.inbox()
        meta, body = StateStore.frontmatter(f.read_text())
        self.assertEqual(meta, {"from": "director", "via": "console", "to": "governor", "message_id": mid, "at": meta["at"], "proposal": "a1",
                                "answer": "go", "thread": "proposal-a1", "channel": "console", "where": "local"})
        self.assertTrue(mid.startswith("console-20261103T11"))
        self.assertTrue(body.startswith("Amélioration a1 (ton idée du 2026-11-03) : « Mon titre »\n\n**Go.**"))
        self.assertIn("**Où :** en local, sur la machine", body)   # no workers.json: « Local seulement », the Go says so
        self.assertTrue(body.strip().endswith("Note : vas-y"))
        self.assertEqual(self.woke, [1])
        self.assertEqual(self.card("a1")["reply"]["answer"], "go")   # read back: the board sees its own message (unhandled)
        self.assertEqual(self.card("a1")["why"], "Go en attente du maestro")

    def go_where(self, pid, where=None):
        self.proposal(pid)
        self.flow.decide(pid, "go", where=where)
        (meta, body), = (m for m in (StateStore.frontmatter(f.read_text()) for f in self.inbox()) if m[0]["proposal"] == pid)
        return meta.get("where"), body

    def test_a_go_says_where_by_the_boards_mode_and_its_default(self):
        """Proposal 2026-11-04-d16: « Les deux » takes a Go to the default and a Go naming the other place; one place only refuses
        the other, writing nothing."""
        modes = self.flow.modes
        self.assertEqual(modes.set("self", "both", "local"), modes.get("self"))
        self.assertEqual(modes.get("self").choices, ("local", "cloud"))
        self.assertEqual(self.go_where("b1")[0], "local")
        where, body = self.go_where("b2", "cloud")
        self.assertEqual(where, "cloud")
        self.assertIn("**Où :** dans le cloud de Claude Code (`bin/guildery spawn … --cloud`).", body)
        modes.set("self", "both", "cloud")
        self.assertEqual((self.go_where("b3")[0], self.go_where("b4", "local")[0]), ("cloud", "local"))
        modes.set("self", "cloud")
        self.assertEqual(self.go_where("b5")[0], "cloud")
        self.proposal("b6")
        n = len(self.inbox())
        with self.assertRaises(FlowRefused) as e:
            self.flow.decide("b6", "go", where="local")
        self.assertEqual((e.exception.kind, e.exception.field, str(e.exception)), ("invalid", "where", "le board est en mode « Cloud seulement » : pas de Go local"))
        self.assertEqual(len(self.inbox()), n)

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

    def test_the_card_mode_lives_in_workers_json_beside_the_where_mode(self):
        """`card_mode` (the engine's key, `bin/guildery card-mode`) is how new ideas are run; set_cards keeps every other key, set
        keeps card_mode; orchestrated needs the orchestrator's prompt installed."""
        modes = self.flow.modes
        self.assertEqual(modes.get("self").cards, "classic")
        self.put("operating/workers.json", {"max_workers": 4, "improve_where": "cloud", "improve_both": True})
        with self.assertRaises(FlowRefused) as e:
            modes.set_cards("self", "orchestrated")
        self.assertEqual((e.exception.kind, e.exception.field), ("conflict", "cards"))
        self.assertEqual(json.loads((self.home / "operating/workers.json").read_text()), {"max_workers": 4, "improve_where": "cloud", "improve_both": True})
        self.put("operating/prompts/orchestrator.md", "# orchestrator\n")
        self.assertEqual(modes.set_cards("self", "orchestrated").cards, "orchestrated")
        self.assertEqual(json.loads((self.home / "operating/workers.json").read_text()),
                         {"max_workers": 4, "improve_where": "cloud", "improve_both": True, "card_mode": "orchestrated"})
        modes.set("self", "local")
        self.assertEqual((modes.get("self").cards, modes.get("self").mode), ("orchestrated", "local"))
        self.assertEqual(modes.set_cards("", "classic").cards, "classic")   # leaving orchestrated needs nothing
        for ctx, cards, field in (("tempo", "classic", "context"), ("self", "auto", "cards")):
            with self.subTest(ctx=ctx, cards=cards), self.assertRaises(FlowRefused) as e:
                modes.set_cards(ctx, cards)
            self.assertEqual((e.exception.kind, e.exception.field), ("invalid", field))
        self.assertIsNone(modes.get("tempo"))

    def test_the_focus_mode_is_card_focus_in_workers_json_and_keeps_the_other_keys(self):
        """`card_focus` (Mode présence: the engine holds a Go not yet told) is read by get, written by set_focus; every other key kept."""
        modes = self.flow.modes
        base = {"max_workers": 4, "card_mode": "orchestrated"}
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

    def test_an_absent_card_mode_is_orchestrated_once_the_prompt_is_installed(self):
        """A new idea is orchestrated unless card_mode says "classic" or the orchestrator's prompt is not installed."""
        self.assertEqual(self.flow.modes.get("self").cards, "classic")   # no workers.json, no prompt
        self.put("operating/prompts/orchestrator.md", "# orchestrator\n")
        self.assertEqual(self.flow.modes.get("self").cards, "orchestrated")
        self.put("operating/workers.json", {"card_mode": "classic"})
        self.assertEqual(self.flow.modes.get("self").cards, "classic")

    def test_reframe_goes_to_ops_and_needs_a_note(self):
        self.proposal("a1")
        with self.assertRaises(FlowRefused) as e:
            self.flow.decide("a1", "reframe")
        self.assertEqual((e.exception.kind, e.exception.field, str(e.exception)), ("invalid", "note", "une note est requise pour recadrer"))
        self.assertEqual(self.inbox(), [])
        self.flow.decide("a1", "reframe", "plus petit")
        self.assertIn("to: ops\n", self.inbox()[0].read_text())

    def test_the_same_second_twice_keeps_both_messages(self):
        self.proposal("a1")
        self.proposal("a2")
        self.flow.decide("a1", "later")
        self.flow.decide("a2", "later")
        self.assertEqual(len(self.inbox()), 2)

    def test_refusals_write_nothing(self):
        self.proposal("a1")
        self.idea("d1")
        cases = [("zz", "go", "invalid", "task", "amélioration introuvable"), ("x" * 41, "go", "invalid", "task", "amélioration introuvable"),
                 ("a1", "maybe", "invalid", "verdict", "réponse inconnue"), ("d1", "go", "conflict", None, "pas encore cadrée : AIOps la cadre d'abord"),
                 ("d1", "later", "conflict", None, "pas encore cadrée : AIOps la cadre d'abord")]
        for pid, verdict, kind, field, msg in cases:
            with self.subTest(pid=pid, verdict=verdict), self.assertRaises(FlowRefused) as e:
                self.flow.decide(pid, verdict)
            self.assertEqual((e.exception.kind, e.exception.field, str(e.exception)), (kind, field, msg))
        self.assertEqual((self.inbox(), self.woke), ([], []))

    def test_a_decided_card_takes_only_close_and_a_closed_one_nothing(self):
        self.proposal("a1")
        self.flow.decide("a1", "go")
        for v in ("go", "reframe", "later"):
            with self.subTest(v), self.assertRaises(FlowRefused) as e:
                self.flow.decide("a1", v, "n")
            self.assertEqual((e.exception.kind, str(e.exception)), ("conflict", "déjà tranchée : le Go est transmis, la carte est en construction"))
        self.flow.decide("a1", "close")
        with self.assertRaises(FlowRefused) as e:
            self.flow.decide("a1", "close")
        self.assertEqual(str(e.exception), "déjà livrée ou fermée")

    def test_paused_refuses_go_and_reframe_with_its_motif_but_not_later_or_close(self):
        self.proposal("a1")
        self.proposal("a2")
        self.put("operating/NO_IMPROVE", "grande refonte\nsuite\n")
        for v in ("go", "reframe"):
            with self.assertRaises(FlowRefused) as e:
                self.flow.decide("a1", v, "n")
            self.assertEqual((e.exception.kind, str(e.exception)), ("conflict", "auto-amélioration en pause (operating/NO_IMPROVE) : grande refonte"))
        self.assertEqual(self.card("a1").verdicts, {"later", "close"})
        self.flow.decide("a1", "later")
        self.flow.decide("a2", "close")
        self.assertEqual(len(self.inbox()), 2)

    def test_an_unwritable_inbox_is_unavailable(self):
        self.proposal("a1")
        self.put("bridge/inbox", "a file, not a folder")
        with self.assertRaises(FlowRefused) as e:
            self.flow.decide("a1", "go")
        self.assertEqual(e.exception.kind, "unavailable")


class Idea(Case):
    def test_an_idea_gets_the_days_next_id_and_asks_aiops_to_frame_it(self):
        self.proposal(f"{DAY}-d1")
        pid = self.flow.idea("  une idée \r\n")
        self.assertEqual(pid, f"{DAY}-d2")
        (f,) = self.inbox()
        meta, body = StateStore.frontmatter(f.read_text())
        self.assertEqual((meta["to"], meta["channel"], meta["thread"], meta["idea"], "card_context" in meta), ("ops", "console", f"proposal-{pid}", pid, False))
        self.assertTrue(body.startswith("une idée\n\n— Idée déposée sur le tableau Auto-amélioration (" + pid + ")."))
        self.assertIn(f"memory/log/proposals/{pid}.json", body)
        self.assertEqual(self.woke, [1])
        c = self.card(pid)
        self.assertEqual((c["stage"], c["idea"]), ("dropped", "une idée"))

    def test_an_idea_for_a_context_tags_the_message_and_the_card(self):
        pid = self.flow.idea("pour Tempo", context="tempo")
        meta, body = StateStore.frontmatter(self.inbox()[0].read_text())
        self.assertEqual(meta["card_context"], "tempo")
        self.assertIn('écris `"context": "tempo"` dans la proposition', body)
        self.assertEqual(self.card(pid)["context"], "tempo")

    def test_empty_invalid_context_paused_and_duplicate_are_refused_without_writing(self):
        self.flow.idea("une")
        self.assertEqual(len(self.inbox()), 1)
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
        self.assertEqual(len(self.inbox()), 2)

    def test_the_same_idea_long_after_is_not_a_duplicate(self):
        self.idea(f"{DAY}-d1", "une", at=ago(minutes=10))
        self.assertEqual(self.flow.idea("une"), f"{DAY}-d2")


class Advance(Case):
    """« Play » (the Director) and the tick's relaunch: an idea nobody frames goes back to AIOps; a Go nobody works on, to the maestro."""
    def old_idea(self, pid, minutes=30, **meta):
        self.idea(pid, **meta)
        t = NOW.timestamp() - minutes * 60
        os.utime(self.home / f"bridge/inbox/processed/idea-{pid}.md", (t, t))

    def sent(self):
        return [StateStore.frontmatter(f.read_text()) for f in self.inbox()]

    def test_an_idea_unanswered_for_ten_minutes_with_no_session_is_stalled_a_young_one_or_one_with_a_session_is_not(self):
        self.old_idea("d1", minutes=30)
        self.old_idea("d2", minutes=5)
        self.old_idea("d3", minutes=30)
        self.put("runtime/sessions/s3.json", {"id": "s3", "role": "dept-ops", "status": "running", "thread": "proposal-d3", "started_at": ago(minutes=2)})
        self.assertEqual(self.card("d1")["framing_stall"], {"since": self.card("d1")["dropped_at"], "tries": 0})
        self.assertIsNone(self.card("d2")["framing_stall"])
        self.assertIsNone(self.card("d3")["framing_stall"])

    def test_an_idea_aiops_answered_is_waiting_for_the_director_not_stalled(self):
        self.old_idea("d1", minutes=30)
        self.message("ops-question", {"from": "ops", "thread": "proposal-d1"}, "Quelle page ?", box="bridge/outbox/sent")
        t = NOW.timestamp() - 600 + 60   # after the idea
        os.utime(self.home / "bridge/outbox/sent/ops-question.md", (t, t))
        self.assertIsNone(self.card("d1")["framing_stall"])

    def test_the_maestros_could_not_reach_aiops_reply_does_not_unstall_the_idea(self):
        self.old_idea("d1", minutes=30)
        self.message("gov-reply", {"from": "governor", "thread": "proposal-d1"}, "unknown agent: ops", box="bridge/outbox/sent")
        t = NOW.timestamp() - 1200
        os.utime(self.home / "bridge/outbox/sent/gov-reply.md", (t, t))
        self.assertEqual(self.card("d1")["framing_stall"]["tries"], 0)

    def test_play_on_a_stalled_idea_resends_it_to_aiops_in_its_thread(self):
        self.old_idea("d1", minutes=30, card_context="tempo")
        mid = self.flow.advance("d1")
        (meta, body), = [x for x in self.sent()]
        self.assertEqual((meta["to"], meta["thread"], meta["idea"], meta["card_context"], meta["message_id"]), ("ops", "proposal-d1", "d1", "tempo", mid))
        self.assertIn("Mon idée", body)
        self.assertIn("memory/log/proposals/d1.json", body)
        self.assertEqual(self.woke, [1])
        self.assertEqual(self.card("d1")["idea"], "Mon idée")   # the card still reads the first message

    def test_play_refuses_what_has_nothing_to_advance_and_writes_nothing(self):
        self.old_idea("d1")
        self.put("runtime/sessions/s1.json", {"id": "s1", "role": "dept-ops", "status": "running", "thread": "proposal-d1", "started_at": ago(minutes=2)})
        self.proposal("d2")
        self.proposal("d3")
        self.answer("d3", "go")
        self.session("s3", "improve-d3", "running", started=10)
        self.proposal("d4")
        self.answer("d4", "go")
        self.put("runtime/improve-queue/d4", "")
        for pid, why in (("d1", "une session y travaille"), ("d2", "attend ton verdict"), ("d3", "une session y travaille déjà"),
                         ("d4", "file d'attente"), ("nope", "introuvable")):
            with self.assertRaises(FlowRefused, msg=pid) as cm:
                self.flow.advance(pid)
            self.assertIn(why, str(cm.exception))
        self.assertEqual(self.sent(), [])

    def test_play_on_a_go_nobody_works_on_asks_the_maestro_in_the_cards_unblock_thread(self):
        self.proposal("d2")
        self.answer("d2", "go")
        self.session("s2", "improve-d2", "failed", started=60, ended=50)
        self.flow.advance("d2")
        (meta, body), = self.sent()
        self.assertEqual((meta["to"], meta["thread"]), ("governor", "unblock-card-proposal-d2"))
        self.assertTrue(body.startswith("[Débloquer · d2] "))

    def old_go(self, pid, minutes=30, **extra):
        """A framed card with its Go given `minutes` ago, the Go message and the maestro's reply old enough to be quiet."""
        self.proposal(pid, **extra)
        self.message(f"{pid}-go", {"proposal": pid, "answer": "go", "at": ago(minutes=minutes), "thread": f"proposal-{pid}"})
        t = NOW.timestamp() - minutes * 60
        os.utime(self.home / f"bridge/inbox/processed/{pid}-go.md", (t, t))

    def test_a_go_no_session_works_on_is_stalled_once_its_threads_are_quiet_a_card_with_a_session_or_a_young_go_is_not(self):
        self.old_go("d1", context="tempo")
        self.old_go("d2", minutes=3, context="tempo")
        self.old_go("d3", context="tempo")
        self.session("s3", "improve-d3", "running", started=10)
        self.old_go("d5")   # a Guildery card: « play » is its gesture, no stall
        self.old_go("d4", context="tempo")
        self.put("runtime/improve-queue/d4", "")
        self.assertEqual(self.card("d1")["go_stall"], {"since": self.card("d1")["reply"]["at"], "tries": 0})
        for pid in ("d2", "d3", "d4", "d5"):
            self.assertIsNone(self.card(pid)["go_stall"], pid)

    def test_play_on_a_production_context_go_asks_the_maestro_and_is_refused_while_the_orchestra_is_stopped(self):
        self.old_go("d1", context="tempo", issue=379)
        self.put("operating/NO_BUILD", "chantiers à l'arrêt\n")
        with self.assertRaises(FlowRefused) as cm:
            self.flow.advance("d1")
        self.assertIn("NO_BUILD", str(cm.exception))
        self.assertEqual(self.sent(), [])
        (self.home / "operating/NO_BUILD").unlink()
        self.flow.advance("d1")
        (meta, body), = self.sent()
        self.assertEqual((meta["to"], meta["thread"]), ("governor", "unblock-card-proposal-d1"))
        self.assertIn("contexte « tempo »", body)
        self.assertNotIn("Relancée par le tick", body)

    def test_play_on_a_production_context_card_whose_session_ran_or_runs_has_nothing_to_relaunch(self):
        self.old_go("d1", context="tempo", issue=379)
        self.session("s1", "build-379", "done", started=20, ended=10)
        with self.assertRaises(FlowRefused):
            self.flow.advance("d1")
        self.assertIsNone(self.card("d1")["go_stall"])

    def test_the_ticks_nudge_of_a_stalled_go_is_marked_counted_and_a_nudge_quiets_the_card_for_the_grace(self):
        self.old_go("d1", context="tempo")
        self.flow.advance("d1", auto=True)
        (meta, body), = self.sent()
        self.assertIn("Relancée par le tick", body)
        self.assertIsNone(self.card("d1")["go_stall"])   # the nudge is a fresh word in the card's threads
        t = NOW.timestamp() - 1800
        for f in self.inbox():
            os.utime(f, (t, t))
        self.assertEqual(self.card("d1")["go_stall"]["tries"], 1)

    def scope_card(self, pid="d1"):
        """A production-context card whose builder ended on AWAITING-VERDICT: its scope waits for the Director."""
        self.old_go(pid, context="tempo", issue=379)
        self.put("runtime/sessions/b1.json", {"id": "b1", "role": "build-379", "status": "done", "started_at": ago(minutes=20), "ended_at": ago(minutes=10),
                                              "result": "AWAITING-VERDICT: .scopes/scope-x.md\n\n**Intent**: un petit changement."})

    def test_a_builder_that_ended_on_awaiting_verdict_leaves_its_scope_to_validate_not_go_sent(self):
        self.scope_card()
        c = self.card("d1")
        self.assertEqual((c["stage"], c.step, c["who"]), ("validate", "validation", "director"))
        self.assertEqual((c["scope_wait"]["session"], "Intent" in c["scope_wait"]["text"]), ("b1", True))
        self.assertIsNone(c["go_stall"])
        self.assertEqual(set(c.verdicts), {"go", "reframe", "close", "later"})
        with self.assertRaises(FlowRefused):
            self.flow.advance("d1")   # it waits for his verdict

    def test_a_done_run_without_the_marker_stays_go_sent_and_a_guildery_card_never_waits_on_a_scope(self):
        self.scope_card()
        self.put("runtime/sessions/b1.json", {"id": "b1", "role": "build-379", "status": "done", "started_at": ago(minutes=20), "ended_at": ago(minutes=10), "result": "PR ouverte"})
        self.assertEqual((self.card("d1")["stage"], self.card("d1")["scope_wait"]), ("building", None))
        self.old_go("d2")
        self.put("runtime/sessions/b2.json", {"id": "b2", "role": "improve-d2", "status": "done", "started_at": ago(minutes=20), "ended_at": ago(minutes=10), "result": "AWAITING-VERDICT: x"})
        self.assertIsNone(self.card("d2")["scope_wait"])

    def test_a_go_on_a_scope_tells_the_governor_to_resume_the_builder_and_opens_no_build(self):
        self.scope_card()
        self.flow.decide("d1", "go")
        (meta, body), = self.sent()
        self.assertEqual((meta["scope_verdict"], meta["session"], meta["thread"], meta.get("answer"), meta.get("proposal")), ("approved", "b1", "proposal-d1", None, None))
        self.assertIn("`approved`", body)
        c = self.card("d1")
        self.assertIsNone(c["scope_wait"])   # his verdict is newer than the run's end: nothing waits any more
        self.assertEqual(c["stage"], "building")

    def test_changes_on_a_scope_need_a_note_and_carry_it_a_rejection_closes_the_card(self):
        self.scope_card()
        with self.assertRaises(FlowRefused) as cm:
            self.flow.decide("d1", "reframe")
        self.assertEqual(cm.exception.kind, "invalid")
        self.assertEqual(self.sent(), [])
        self.flow.decide("d1", "reframe", "Exclure le téléphone.")
        (meta, body), = self.sent()
        self.assertEqual(meta["scope_verdict"], "changes")
        self.assertIn("Exclure le téléphone.", body)
        for f in self.inbox():
            f.unlink()
        self.scope_card("d2")
        self.put("runtime/sessions/b1.json", {"id": "b1", "role": "build-379", "status": "done", "started_at": ago(minutes=20), "ended_at": ago(minutes=10),
                                              "result": "AWAITING-VERDICT: .scopes/scope-x.md\n\nx"})
        self.flow.decide("d2", "close")
        (meta, _), = self.sent()
        self.assertEqual((meta["scope_verdict"], meta["answer"], meta["proposal"]), ("rejected", "close", "d2"))

    def test_play_is_refused_while_improvement_is_paused(self):
        self.old_idea("d1")
        self.put("operating/NO_IMPROVE", "pause\n")
        with self.assertRaises(FlowRefused):
            self.flow.advance("d1")

    def test_the_ticks_play_says_so_and_a_paused_flow_refuses_it(self):
        self.old_idea("d1", minutes=30)
        self.flow.advance("d1", auto=True)
        self.assertIn("Relancée par le tick", self.sent()[0][1])
        self.put("operating/NO_IMPROVE", "pause\n")
        with self.assertRaises(FlowRefused):
            self.flow.advance("d1", auto=True)

    def incidents(self):
        f = self.home / f"memory/log/events/{DAY}.jsonl"
        return [e for e in map(json.loads, f.read_text().splitlines())] if f.exists() else []

    def test_play_on_a_stalled_idea_is_an_incident_card_event_the_ledger_still_reads(self):
        self.old_idea("d1", minutes=30)
        mid = self.flow.advance("d1")
        (e,) = self.incidents()
        self.assertEqual(e, {"ts": NOW.isoformat(timespec="seconds"), "kind": "incident.card", "card": "d1", "step": "framing",
                             "since": self.card("d1")["dropped_at"], "wait_s": 3600, "by": "director", "unblocked": "idea re-sent to AIOps",
                             "message": mid, "tries": 1})
        self.assertEqual(self.flow.landings(), {})   # an incident is not a landing, and reading the events does not trip on it
        self.assertEqual(self.card("d1")["stage"], "dropped")

    def test_the_ticks_relaunch_of_a_go_nobody_works_on_waits_since_its_failed_run(self):
        self.proposal("d2")
        self.answer("d2", "go", at=ago(minutes=70))
        self.session("s2", "improve-d2", "failed", started=60, ended=50)
        self.flow.advance("d2", auto=True)
        (e,) = self.incidents()
        self.assertEqual((e["card"], e["step"], e["wait_s"], e["by"], e["unblocked"]), ("d2", "go-sent", 3000, "tick", "maestro told"))
        self.assertNotIn("tries", e)

    def test_a_refused_play_is_no_incident_and_an_unwritable_ledger_keeps_the_message(self):
        self.old_idea("d1", minutes=30)
        self.put("runtime/sessions/s1.json", {"id": "s1", "role": "dept-ops", "status": "running", "thread": "proposal-d1", "started_at": ago(minutes=2)})
        with self.assertRaises(FlowRefused):
            self.flow.advance("d1")
        self.assertEqual(self.incidents(), [])
        self.old_idea("d5", minutes=30)
        self.put("memory/log/events", "not a folder")   # the event cannot be written
        mid = self.flow.advance("d5")
        self.assertEqual([m["message_id"] for m, _ in self.sent()], [mid])
        self.assertEqual([w[0] for w in self.warned], ["incident.card not written"])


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

    def test_context_reads_status_never_and_tag(self):
        self.declare({**TEMPO, "status": "wired", "never": ["git push", "gh pr merge", "", 3], "branches": {**TEMPO["branches"], "tag": "g2"}})
        (c,) = self.flow.contexts()
        self.assertEqual((c.wired, c.never, c.tag), (True, ("git push", "gh pr merge"), "g2"))
        self.declare({**TEMPO, "status": "declared-not-wired"})
        (c,) = self.flow.contexts()
        self.assertEqual((c.wired, c.never, c.tag), (False, (), ""))
        for bad in ("G2", "g-2", "", "abcdefghi", 7):
            self.declare({**TEMPO, "branches": {**TEMPO["branches"], "tag": bad}})
            (c,) = self.flow.contexts()
            self.assertEqual(c.tag, "", bad)

    def test_board_cards_of_a_wired_context(self):
        """A wired context has its own card mode (context_card_mode.<id> of workers.json, classic by default); the Guildery's
        card_mode is untouched; an unwired or unknown context has none and refuses one."""
        modes, workers = self.flow.modes, self.home / "operating/workers.json"
        self.put("operating/workers.json", {"max_workers": 4, "card_mode": "classic"})
        self.declare({**TEMPO, "status": "declared-not-wired"})
        self.assertIsNone(modes.get("tempo"))
        with self.assertRaises(FlowRefused) as e:
            modes.set_cards("tempo", "orchestrated")
        self.assertEqual((e.exception.kind, e.exception.field), ("conflict", "context"))
        self.assertEqual(json.loads(workers.read_text()), {"max_workers": 4, "card_mode": "classic"})
        self.declare({**TEMPO, "status": "wired"})
        self.assertEqual(modes.get("tempo"), BoardMode("tempo", "local", "local", "classic"))
        self.assertEqual(modes.set_cards("tempo", "orchestrated"), BoardMode("tempo", "local", "local", "orchestrated"))
        self.assertEqual(json.loads(workers.read_text()), {"max_workers": 4, "card_mode": "classic", "context_card_mode": {"tempo": "orchestrated"}})
        self.assertEqual(modes.get("tempo").cards, "orchestrated")
        self.assertEqual(modes.get("self").cards, "classic")
        with self.assertRaises(FlowRefused) as e:
            modes.set_cards("tempo", "auto")
        self.assertEqual((e.exception.kind, e.exception.field), ("invalid", "cards"))
        self.put("operating/workers.json", {"context_card_mode": {"tempo": "nope", "other": "orchestrated"}})
        self.assertEqual(modes.get("tempo").cards, "classic")
        self.assertEqual(modes.set_cards("tempo", "classic").cards, "classic")
        self.assertEqual(json.loads(workers.read_text()), {"context_card_mode": {"tempo": "classic", "other": "orchestrated"}})
        with self.assertRaises(FlowRefused) as e:
            modes.set_cards("nowhere", "classic")
        self.assertEqual((e.exception.kind, e.exception.field), ("invalid", "context"))
        self.assertIsNone(modes.get("nowhere"))

    def test_an_unusable_file_is_ignored_and_said_once(self):
        self.declare("{nope", "a.json")
        self.declare({**TEMPO, "id": "self"}, "b.json")
        self.declare({**TEMPO, "train": [{"id": "x"}]}, "c.json")
        for _ in range(2):
            self.assertEqual([c.id for c in self.flow.contexts()], ["tempo"])
        self.assertEqual([w for w, _ in self.warned], ["context-ignored", "context-ignored", "train-ignored"])
        self.assertEqual(self.warned[1][1]["why"], "id invalide")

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
            (8, "landing", True, "https://github.com/acme/shop/pull/8"), (1, "framing", False, "https://github.com/acme/shop/issues/1"),
            (9, "delivered", True, "https://github.com/acme/shop/pull/9"), (11, "rejected", True, None)])
        self.assertEqual([(p.task, p.head, p.step) for p in r.prs], [("gh-8", "d1-x", "landing"), ("gh-9", "d2", "delivered"), ("gh-11", "d4", "rejected")])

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

    def test_a_native_card_takes_its_step_from_its_pr_once_the_context_is_read(self):
        self.declare()
        self.idea("d1", "pour Tempo", card_context="tempo")
        self.assertEqual(self.card("d1").step, "framing")
        self.proposal("d1", context="tempo")
        self.assertEqual(self.card("d1").step, "awaiting-verdict")
        self.gh.rest["repos/acme/shop/issues?state=open&per_page=60"] = []
        self.gh._prs.append({"number": 8, "title": "PR", "state": "OPEN", "baseRefName": "staging", "createdAt": ago(hours=5), "headRefName": "d1-tempo"})
        self.flow.read_context("tempo")
        c = self.card("d1")
        self.assertEqual((c.step, c["stage"], c.verdicts), ("landing", "framed", {"close"}))
        self.gh._prs[0].update(state="MERGED", mergedAt=ago(hours=1))
        self.flow.read_context("tempo")
        self.assertEqual(self.card("d1").step, "delivered")

    def test_a_context_with_a_tag_gives_a_card_the_pr_of_its_tagged_branch_only(self):
        tagged = {**TEMPO, "branches": {**TEMPO["branches"], "tag": "g2"}}
        for doc, head, step in ((tagged, "d1-fix", "awaiting-verdict"), (tagged, "d1-g2-fix", "landing"), (TEMPO, "d1-fix", "landing")):
            with self.subTest(tag=doc["branches"].get("tag", ""), head=head):
                self.gh._prs.clear()
                self.declare(doc)
                self.proposal("d1", context="tempo")
                self.gh.rest["repos/acme/shop/issues?state=open&per_page=60"] = []
                self.gh._prs.append({"number": 8, "title": "PR", "state": "OPEN", "baseRefName": "staging", "createdAt": ago(hours=5), "headRefName": head})
                self.flow.read_context("tempo")
                self.assertEqual(self.card("d1").step, step)

    def test_a_context_cards_run_is_its_issues_build_session_and_it_is_never_landed_by_bin_land(self):
        self.declare()
        self.proposal("d1", context="tempo", issue=42)
        self.answer("d1", "go", at=ago(hours=3))
        self.session("s1", "build-42", "done", started=60, ended=50)
        c = self.card("d1")
        self.assertEqual((c["stage"], c["why"], c["who"]), ("building", "construction terminée : la PR vers la base n'est pas ouverte", "governor"))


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
            ("gh-analysis-5", "delivered", "acme/analysis"), ("gh-analysis-7", "landing", "acme/analysis"),
            ("gh-flows-7", "landing", "acme/flows"), ("gh-flows-9", "landing", "acme/flows")])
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

    def test_a_go_makes_one_card_in_framing_on_the_data_board_and_the_item_is_launched(self):
        self.ghs["acme/flows"].nodes = [issue("acme/flows", 1, "Selected", title="Un chantier"), issue("acme/analysis", 1, "In Progress")]
        pid = self.flow.intakes.go("data", "acme/flows#1")
        meta, body = StateStore.frontmatter(self.inbox()[0].read_text())
        self.assertEqual((meta["card_context"], meta["idea"], meta["to"]), ("data", pid, "ops"))
        self.assertTrue(body.startswith("Un chantier\n\nEntrée du contexte data : acme/flows#1 (Selected au projet acme/48"))
        self.assertIn("cadre ce travail", body)
        c = self.card(pid)
        self.assertEqual((c["context"], c["stage"], c.step, c["title"]), ("data", "dropped", "framing", "Un chantier"))
        self.assertEqual({i.ref: i.card for i in self.flow.intakes.items("data")}, {"acme/flows#1": pid, "acme/analysis#1": None})
        with self.assertRaises(FlowRefused) as e:
            self.flow.intakes.go("data", "acme/flows#1")
        self.assertEqual(e.exception.kind, "conflict")
        other = self.flow.intakes.go("data", "acme/analysis#1")
        bodies = {StateStore.frontmatter(f.read_text())[0]["idea"]: StateStore.frontmatter(f.read_text())[1] for f in self.inbox()}
        self.assertIn("récupère-le", bodies[other])
        self.assertNotIn("récupère-le", bodies[pid])
        self.assertNotEqual(other, pid)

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

    def test_the_board_reads_no_issue_and_a_go_makes_one_card_in_framing(self):
        self.gh._prs.append({"number": 9, "title": "PR 9", "state": "OPEN", "baseRefName": "staging", "createdAt": ago(hours=1), "headRefName": "b9"})
        r = self.flow.read_context("tempo")
        self.assertEqual([(x.task, x.step) for x in r.cards], [("gh-9", "landing")])
        self.assertEqual([x for x in self.gh.calls if x[0] == "api"], [])   # no issue read: they enter by the intake
        self.gh.nodes = [plain("acme/shop", 3, title="Exporter les heures")]
        pid = self.flow.intakes.go("tempo", "acme/shop#3")
        _, body = StateStore.frontmatter(self.inbox()[0].read_text())
        self.assertTrue(body.startswith("Exporter les heures\n\nEntrée du contexte tempo : acme/shop#3 (« À cadrer », Go « Partir au cadrage »)"))
        self.assertNotIn("projet", body.split("\n")[2])
        c = self.card(pid)
        self.assertEqual((c["context"], c.step), ("tempo", "framing"))
        self.assertEqual([(i.ref, i.card) for i in self.flow.intakes.items("tempo")], [("acme/shop#3", pid)])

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


class ForTree(unittest.TestCase):
    def test_the_real_adapters_read_a_throwaway_state_and_the_callers_warn_is_kept(self):
        with tempfile.TemporaryDirectory() as tmp:
            home, said = Path(tmp).resolve(), []
            (home / "contexts").mkdir()
            (home / "contexts/broken.json").write_text("{")
            settings = Settings.load(Path(__file__).resolve().parents[2], {"GUILDERY_HOME": str(home), "INSTANCE_DIR": str(home)})
            flow = ProposalFlow.for_tree(home, StateStore(home), settings, warn=lambda what, **f: said.append(what))
            self.assertEqual((flow.board(), flow.contexts()), ([], []))
            self.assertEqual(said, ["context-ignored"])


if __name__ == "__main__":
    unittest.main()
