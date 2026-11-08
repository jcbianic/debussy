"""The supervision board (SUP-12): what the console's Supervision panel reads, built from the registry, the supervisors' files
and the session records, writing nothing. A throwaway home seeded by core/console2/gateway/tests/supervision_fixture.py, an
injected clock."""
import json
import sys
import unittest
from datetime import datetime, timezone
from pathlib import Path

ROOT = next((p for p in Path(__file__).resolve().parents if (p / "guildery.conf").is_file()), Path(__file__).resolve().parents[2])
sys.path.insert(0, str(ROOT / "core/src"))
sys.path.insert(0, str(ROOT / "core/console2/gateway/tests"))

import supervision_fixture  # noqa: E402
from guildery.domain import supervise_caps, supervision_board  # noqa: E402
from guildery.service.supervision_board import SupervisionBoard  # noqa: E402
from tests.support import tmp_home  # noqa: E402

T0 = datetime(2026, 11, 5, 14, 0, tzinfo=timezone.utc)   # 15:00 in Paris


class Domain(unittest.TestCase):
    def test_an_instance_is_down_from_its_second_failure_in_a_row(self):
        self.assertEqual([supervision_board.down(n) for n in (0, 1, 2, 3)], [False, False, True, True])

    def test_an_unknown_wake_mode_reads_off(self):
        self.assertEqual([supervision_board.mode(w) for w in ("off", "dry", "on", " on ", "", "nope", None)],
                         ["off", "dry", "on", "on", "off", "off", "off"])

    def test_the_board_master_is_absent_without_its_prompt_whatever_else(self):
        state = supervision_board.board_master_state
        self.assertEqual(state(prompt=False, failures=5, running=True), "absent")
        self.assertEqual(state(prompt=True, failures=2, running=False), "down")
        self.assertEqual(state(prompt=True, failures=0, running=True), "running")
        self.assertEqual(state(prompt=True, failures=1, running=False), "idle")

    def test_the_board_master_is_off_while_sup_bm_is_off_unless_a_wake_runs(self):
        """Review 3, S2.3: its prompt ships, so « idle » under the default SUP_BM=off said it would come; nobody wakes it."""
        state = supervision_board.board_master_state
        self.assertEqual(state(prompt=True, failures=0, running=False, mode="off"), "off")
        self.assertEqual(state(prompt=True, failures=2, running=False, mode="off"), "off")
        self.assertEqual(state(prompt=True, failures=0, running=True, mode="off"), "running")
        self.assertEqual(state(prompt=False, failures=0, running=False, mode="off"), "absent")
        self.assertEqual([state(prompt=True, failures=0, running=False, mode=m) for m in ("dry", "on")], ["idle", "idle"])

    def test_a_slot_s_last_note_is_the_newest_taskmaster_note_of_its_card(self):
        lines = [{"at": "2026-11-05T10:00:00Z", "from": "taskmaster", "kind": "note", "topic": "diagnosis", "by": "tm-self-1", "text": "a"},
                 {"at": "2026-11-05T11:00:00Z", "from": "orchestrator", "kind": "say", "type": "update", "text": "b"},
                 {"at": "2026-11-05T12:00:00Z", "from": "taskmaster", "kind": "note", "topic": "escalated", "by": "tm-self-1", "text": "c"},
                 {"at": "2026-11-05T13:00:00Z", "from": "director", "kind": "note", "topic": "flag", "by": "x", "text": "pas du tm"},
                 {"at": "pas un instant", "from": "taskmaster", "kind": "note", "topic": "flag", "by": "tm-self-1", "text": "illisible"}]
        n = supervision_board.last_note(lines)
        self.assertEqual((n["at"], n["topic"], n["by"], n["text"]), (datetime(2026, 11, 5, 12, tzinfo=timezone.utc), "escalated", "tm-self-1", "c"))
        self.assertIsNone(supervision_board.last_note(lines[1:2]))

    def test_an_excerpt_is_cut_at_a_word_and_says_so(self):
        self.assertEqual(supervision_board.excerpt("  court  "), "court")
        self.assertEqual(supervision_board.excerpt("un deux trois quatre", 10), "un deux …")

    def test_a_thread_is_oldest_first_and_keeps_the_newest(self):
        at = lambda h: datetime(2026, 11, 5, h, tzinfo=timezone.utc)   # noqa: E731
        msgs = [{"at": at(9), "text": "b"}, {"at": None, "text": "sans date"}]
        replies = [{"at": at(8), "text": "a"}, {"at": at(10), "text": "c"}]
        self.assertEqual([e["text"] for e in supervision_board.thread(msgs, replies)], ["a", "b", "c"])
        self.assertEqual([e["text"] for e in supervision_board.thread(msgs, replies, limit=2)], ["b", "c"])


class Case(unittest.TestCase):
    def setUp(self):
        self.home = tmp_home(self)
        self.now = T0
        self.seeded = supervision_fixture.seed(self.home, T0)
        self.env = {"GUILDERY_HOME": str(self.home), "HOME": str(self.home)}

    def board(self, **env) -> SupervisionBoard:
        return SupervisionBoard.for_tree(ROOT, {**self.env, **env}, clock=lambda: self.now)

    def tree(self) -> dict:
        return {str(p.relative_to(self.home)): p.read_bytes() for p in sorted(self.home.rglob("*")) if p.is_file()}


class Overview(Case):
    def test_the_second_instance_failed_twice_and_is_the_one_down(self):
        o = self.board().overview()
        self.assertEqual(o["at"], T0)
        self.assertEqual([(i["id"], i["failures"], i["down"]) for i in o["instances"]],
                         [("tm-self-1", 0, False), ("tm-self-2", 2, True)])
        self.assertEqual(o["down"], ["tm-self-2"])

    def test_the_slots_are_the_registry_s_ended_ones_included(self):
        s0, s1, s2, _ = self.seeded["cards"]
        tm1 = self.board().overview()["instances"][0]
        self.assertEqual([(s["card"], s["outcome"]) for s in tm1["slots"]], [(s0, "landed"), (s1, None), (s2, None)])
        self.assertIsNotNone(tm1["slots"][0]["ended_at"])

    def test_the_board_master_is_absent_while_its_prompt_is_missing(self):
        self.assertEqual(self.board().overview()["board_master"]["state"], "absent")
        (self.home / "core/prompts").mkdir(parents=True, exist_ok=True)
        (self.home / "core/prompts/boardmaster.md").write_text("You are the Board Master.\n")
        self.assertEqual(self.board(SUP_BM="on").overview()["board_master"]["state"], "idle")

    def test_the_board_master_carries_sup_bm_and_is_off_when_sup_bm_is_off(self):
        (self.home / "core/prompts").mkdir(parents=True, exist_ok=True)
        (self.home / "core/prompts/boardmaster.md").write_text("You are the Board Master.\n")
        self.assertEqual({k: self.board(SUP_BM="off").overview()["board_master"][k] for k in ("state", "mode")}, {"state": "off", "mode": "off"})
        bm = self.board(SUP_BM="dry").overview()["board_master"]
        self.assertEqual((bm["state"], bm["mode"]), ("idle", "dry"))
        self.assertEqual(self.board(SUP_BM="nope").overview()["board_master"]["mode"], "off")

    def test_an_unreadable_registry_file_is_listed_in_the_custody_faults(self):
        # review 3 S3.2: the console says which file custody set aside
        self.assertEqual(self.board().overview()["custody_faults"], [])
        (self.home / "runtime/supervision/tm/tm-self-3.json").write_text("{garbage")
        o = self.board().overview()
        self.assertEqual((o["custody_faults"], [i["id"] for i in o["instances"]]), (["tm-self-3.json"], ["tm-self-1", "tm-self-2"]))

    def test_the_wake_mode_is_off_for_an_unknown_word(self):
        self.assertEqual(self.board(SUP_WAKE="nope").overview()["mode"], "off")
        self.assertEqual(self.board(SUP_WAKE="dry").overview()["mode"], "dry")

    def test_no_improve_then_pause_say_why_supervision_is_held(self):
        self.assertIsNone(self.board().overview()["paused"])
        (self.home / "operating").mkdir(exist_ok=True); (self.home / "core/etc").mkdir(parents=True, exist_ok=True)
        (self.home / "operating/PAUSE").write_text("x\n")
        self.assertEqual(self.board().overview()["paused"], "PAUSE")
        (self.home / "operating/NO_IMPROVE").write_text("x\n")
        self.assertEqual(self.board().overview()["paused"], "NO_IMPROVE")

    def test_the_day_s_spend_of_each_family_against_its_cap(self):
        self.assertEqual(self.board().overview()["costs"],
                         [{"family": "tm-self", "spent_usd": 0.42, "cap_usd": 5}, {"family": "boardmaster", "spent_usd": 0, "cap_usd": 6}])

    def test_an_instance_s_last_wake_and_the_day_s_count(self):
        tm1, tm2 = self.board().overview()["instances"]
        self.assertEqual({k: tm1["wake"][k] for k in ("run", "status", "wakes_today")}, {"run": "w-tm1", "status": "done", "wakes_today": 2})
        self.assertIn("run-silent", tm1["wake"]["reason"])
        self.assertIsNone(tm2["wake"])

    def test_a_live_slot_carries_its_card_s_class_and_open_episodes_an_ended_one_none(self):
        s0, s1, s2, _ = self.seeded["cards"]
        slots = {s["card"]: s for s in self.board().overview()["instances"][0]["slots"]}
        self.assertEqual(slots[s1]["card_class"], "run-silent")
        self.assertEqual([(e["cause"], e["step"]) for e in slots[s1]["episodes"]], [("run-silent", "building")])
        self.assertTrue(slots[s1]["episodes"][0]["id"].startswith(f"{s1}:run-silent:"))
        self.assertEqual((slots[s2]["card_class"], slots[s2]["episodes"]), ("moving", []))
        self.assertEqual((slots[s0]["card_class"], slots[s0]["episodes"]), (None, []))
        self.assertIsNone(slots[s1]["last_note"])   # seed() alone writes no journal

    def test_a_memo_is_an_excerpt_and_its_instant(self):
        tm1, tm2 = self.board().overview()["instances"]
        self.assertIn("bin/test figé", tm1["memo"]["text"])
        self.assertIsNotNone(tm1["memo"]["at"])
        self.assertIsNone(tm2["memo"])

    def test_a_thread_is_the_inbox_read_and_pending_and_the_replies_oldest_first(self):
        tm1 = self.board().overview()["instances"][0]
        self.assertEqual([(e["from"], e["state"]) for e in tm1["threads"]],
                         [("director", "read"), ("tm-self-1", "reply"), ("director", "pending")])
        self.assertEqual(tm1["threads"][-1]["text"], "Et maintenant ?")

    def test_the_board_master_s_report_word_to_the_director_and_thread_even_while_absent(self):
        bm = self.board().overview()["board_master"]
        self.assertEqual(bm["state"], "absent")
        self.assertTrue(bm["report"]["text"].startswith("Rien d'urgent"))
        self.assertEqual([t["text"][:len(self.seeded["cards"][3])] for t in bm["tell_director"]], [self.seeded["cards"][3]])
        self.assertEqual([e["state"] for e in bm["threads"]], ["reply"])

    def test_the_side_questions_newest_first_twenty_at_most(self):
        o = self.board().overview()
        self.assertEqual([a["q"] for a in o["asides"]], ["Et le sous-agent ?", "Que fait bin/test ?"])
        with (self.home / "memory/log/supervision/asides.jsonl").open("a") as f:
            for n in range(25):
                f.write(f'{{"at": "2026-11-05T15:{n:02d}:00+01:00", "by": "boardmaster", "card": "x", "q": "q{n}", "a": "a"}}\n')
        asides = self.board().overview()["asides"]
        self.assertEqual((len(asides), asides[0]["q"]), (20, "q24"))

    def test_reading_writes_nothing(self):
        before = self.tree()
        self.board().overview()
        self.assertEqual(self.tree(), before)


class ActivityCase(Case):
    """The fixture's activity (SUP-16): what the board's supervisor panel reads beyond the overview, on top of seed()."""

    def setUp(self):
        super().setUp()
        self.activity = supervision_fixture.seed_activity(self.home, T0)

    def ledger(self) -> list[dict]:
        p = self.home / "runtime/supervision/actions.jsonl"
        return [json.loads(l) for l in p.read_text().splitlines()]


class Activity(ActivityCase):
    def test_the_four_seeded_cards_fold_as_orchestrated_cards_with_their_go(self):
        from guildery.service.card_journal import CardJournal
        journals = CardJournal.for_tree(ROOT, self.env).journals()
        cards = self.seeded["cards"]
        self.assertEqual(sorted(c for c, j in journals.items() if j.mode == "orchestrated"), cards)
        self.assertTrue(all(journals[c].go_at is not None for c in cards))

    def test_tm_self_1_s_ledger_has_each_verb_its_aside_held_once_and_its_wake_a_reason(self):
        lines = self.ledger()
        mine = [l for l in supervise_caps.settled(lines) if l["by"] == "tm-self-1"]
        self.assertEqual(sorted({l["verb"] for l in mine}), ["aside", "escalate", "look", "memo", "note", "nudge", "stop"])
        self.assertEqual(len([l for l in lines if l.get("hold")]), 2)
        self.assertEqual([l["result"] for l in mine if l["verb"] == "aside"][0][:2], "ok")
        self.assertTrue(next(l for l in mine if l["verb"] == "nudge")["result"].startswith("refused: "))
        wake = [l for l in lines if l["verb"] == "wake"][-1]
        self.assertEqual((wake["by"], wake["run"]), ("tick", "w-tm1"))
        self.assertIn("run-silent", wake["reason"])

    def test_tm_self_1_signed_a_diagnosis_and_an_escalated_note_on_its_cards(self):
        s0, s1, _, _ = self.seeded["cards"]
        notes = {}
        for card in (s0, s1):
            for l in (self.home / f"memory/log/cards/{card}.jsonl").read_text().splitlines():
                d = json.loads(l)
                if d["kind"] == "note":
                    notes[card] = (d["from"], d["by"], d["topic"])
        self.assertEqual(notes, {s0: ("taskmaster", "tm-self-1", "diagnosis"), s1: ("taskmaster", "tm-self-1", "escalated")})

    def test_its_escalation_waits_unread_in_the_board_master_s_inbox(self):
        bm = self.board().overview()["board_master"]
        self.assertEqual([(m["from"], m["state"]) for m in bm["threads"] if m["state"] == "pending"], [("tm-self-1", "pending")])

    def test_a_slot_carries_its_card_s_last_taskmaster_note_ended_ones_included(self):
        s0, s1, s2, _ = self.seeded["cards"]
        slots = {s["card"]: s for s in self.board().overview()["instances"][0]["slots"]}
        self.assertEqual((slots[s0]["last_note"]["topic"], slots[s1]["last_note"]["topic"]), ("diagnosis", "escalated"))
        self.assertTrue(slots[s1]["last_note"]["text"].startswith("port 8910"))
        self.assertIsNone(slots[s2]["last_note"])

    def test_tm_self_0_retired_yesterday_with_five_ended_slots(self):
        tm0 = next(i for i in self.board().overview()["instances"] if i["id"] == "tm-self-3")
        self.assertIsNotNone(tm0["retired_at"])
        self.assertEqual(len(tm0["slots"]), 5)
        self.assertTrue(all(s["ended_at"] is not None for s in tm0["slots"]))
        self.assertEqual(self.activity["retired"], ["tm-self-3"])


class InstanceDetail(ActivityCase):
    """SupervisionBoard.instance(id) (SUP-16): what a supervisor did, for the Actions tab of its sheet on the board."""

    def test_its_actions_are_its_settled_ledger_lines_newest_first_an_aside_once(self):
        d = self.board().instance("tm-self-1")
        self.assertEqual([a["verb"] for a in d["actions"]],
                         ["memo", "escalate", "note", "nudge", "aside", "look", "note", "stop", "look"])
        aside = d["actions"][4]
        self.assertEqual((aside["result"], aside["cost_usd"]), ("ok digest", 0.03))
        self.assertTrue(d["actions"][3]["result"].startswith("refused: "))
        self.assertEqual(d["actions"][0]["at"].tzinfo is not None, True)

    def test_its_actions_keep_seven_days_and_two_hundred_at_most(self):
        with (self.home / "runtime/supervision/actions.jsonl").open("a") as f:
            f.write('{"at": "2026-10-20T10:00:00+02:00", "by": "tm-self-1", "verb": "look", "card": "old", "result": "ok"}\n')
            for n in range(250):
                f.write(f'{{"at": "2026-11-05T09:{n % 60:02d}:00+01:00", "by": "tm-self-1", "verb": "look", "card": "c{n}", "result": "ok"}}\n')
        acts = self.board().instance("tm-self-1")["actions"]
        self.assertEqual(len(acts), 200)
        self.assertNotIn("old", [a["card"] for a in acts])

    def test_its_wakes_are_its_session_records_with_the_ledger_s_reason(self):
        _, s1, _, _ = self.seeded["cards"]
        s0 = self.seeded["cards"][0]
        wakes = self.board().instance("tm-self-1")["wakes"]
        self.assertEqual([(w["run"], w["status"], w["cost_usd"]) for w in wakes], [("w-tm1", "done", 0.42), ("w-tm1a", "done", 0.15)])
        self.assertEqual([w["reason"] for w in wakes], [f"changed: {s1} run-silent", f"changed: {s0} run-silent"])
        self.assertIsNotNone(wakes[0]["ended_at"])

    def test_a_wake_missing_from_the_ledger_takes_its_reason_from_its_wake_file(self):
        p = self.home / "runtime/supervision/actions.jsonl"
        p.write_text("".join(l + "\n" for l in p.read_text().splitlines() if '"verb": "wake"' not in l))
        self.assertEqual([w["reason"] for w in self.board().instance("tm-self-1")["wakes"]][0], f"changed: {self.seeded['cards'][1]} run-silent")
        self.assertEqual([w["reason"] for w in self.board().instance("tm-self-1")["wakes"]][1], "")

    def test_its_notes_asides_and_today_s_spend(self):
        s0, s1, _, _ = self.seeded["cards"]
        d = self.board().instance("tm-self-1")
        self.assertEqual([(n["card"], n["topic"]) for n in d["notes"]], [(s1, "escalated"), (s0, "diagnosis")])
        self.assertEqual([a["q"] for a in d["asides"]], ["Et le sous-agent ?", "Que fait bin/test ?"])
        self.assertEqual(d["spent_today"], {"wakes_usd": 0.57, "asides_usd": 0.03})
        self.assertIsNone(d["postmortem"])
        self.assertEqual((d["id"], d["at"]), ("tm-self-1", T0))

    def test_a_retired_instance_reads_and_an_unknown_one_is_a_key_error(self):
        d = self.board().instance("tm-self-3")
        self.assertEqual([a["verb"] for a in d["actions"]], ["memo", "rebase", "look"])
        with self.assertRaises(KeyError):
            self.board().instance("tm-self-9")

    def test_reading_the_detail_writes_nothing(self):
        before = self.tree()
        self.board().instance("tm-self-1")
        self.assertEqual(self.tree(), before)


if __name__ == "__main__":
    unittest.main()
