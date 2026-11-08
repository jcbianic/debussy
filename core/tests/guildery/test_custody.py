"""domain/custody.py: which task-master instance holds which card (SUP-8, design § 7), through its interface.

plan(registry, cards, now) assigns the cards from their arming on to the newest instance with a free slot (5 for its lifetime),
spawns a new one when there is none, releases a slot when its card ends and retires an instance whose cards all ended."""
import random
import sys
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path

sys.path.insert(0, str(next((p for p in Path(__file__).resolve().parents if (p / "guildery.conf").is_file()), Path(__file__).resolve().parents[2]) / "core/src"))
from guildery.domain import card_log, custody  # noqa: E402
from guildery.domain.custody import Card, Registry  # noqa: E402
from guildery.domain.supervision import CardClass  # noqa: E402

T0 = datetime(2026, 11, 5, 9, 0, tzinfo=timezone.utc)
EMPTY = Registry(())


def t(n: float) -> datetime:
    return T0 + timedelta(minutes=n)


def going(*ids: str, at: int = 1) -> dict[str, Card]:
    """Cards with a Go at t(at), t(at+1), … in that order, not ended."""
    return {cid: Card(since=t(at + i), outcome=None) for i, cid in enumerate(ids)}


def held(reg: Registry) -> dict[str, list[str]]:
    """{instance: the cards of its live slots}."""
    return {i.id: [s.card for s in i.slots if s.ended_at is None] for i in reg.instances}


def journal(*verdicts: str, context: str = "") -> card_log.Journal:
    entries = [{"at": t(0).isoformat(), "from": "engine", "kind": "armed", "mode": "orchestrated", "idea": "x", "context": context}]
    entries += [{"at": t(i + 1).isoformat(), "from": "director", "kind": "answer", "verdict": v} for i, v in enumerate(verdicts)]
    return card_log.fold(entries)


class Assign(unittest.TestCase):
    def test_six_cards_with_a_go_fill_tm_self_1_then_spawn_tm_self_2(self):
        cards = {f"c{n}": Card(since=t(n), outcome=None) for n in (6, 3, 1, 5, 2, 4)}   # oldest Go first, not the dict's order
        p = custody.plan(EMPTY, cards, t(10))
        self.assertEqual(held(p.registry), {"tm-self-1": ["c1", "c2", "c3", "c4", "c5"], "tm-self-2": ["c6"]})
        self.assertEqual(p.spawned, ("tm-self-1", "tm-self-2"))
        self.assertEqual(p.assigned, (("c1", "tm-self-1"), ("c2", "tm-self-1"), ("c3", "tm-self-1"), ("c4", "tm-self-1"),
                                      ("c5", "tm-self-1"), ("c6", "tm-self-2")))
        tm1 = p.registry.instances[0]
        self.assertEqual((tm1.board, tm1.created_at, tm1.slots[0].assigned_at, tm1.retired_at), ("self", t(10), t(10), None))
        self.assertEqual(custody.holder(p.registry, "c6"), "tm-self-2")

    def test_a_card_with_no_journal_start_gets_no_custody(self):
        p = custody.plan(EMPTY, {"c1": Card(since=None, outcome=None)}, t(10))
        self.assertEqual((p.registry, p.spawned, p.assigned), (EMPTY, (), ()))
        self.assertIsNone(custody.holder(p.registry, "c1"))

    def test_an_armed_card_is_held_before_its_go(self):
        facts = custody.facts({"c1": journal()}, [])
        self.assertEqual(facts["c1"], Card(since=t(0), outcome=None))
        p = custody.plan(EMPTY, facts, t(10))
        self.assertEqual(custody.holder(p.registry, "c1"), "tm-self-1")
        later = custody.facts({"c1": journal("go")}, [])   # the Go then moves nothing: the card keeps its slot
        self.assertEqual(custody.plan(p.registry, later, t(20)).registry, p.registry)

    def test_a_go_then_later_keeps_the_custody(self):
        facts = custody.facts({"c1": journal("go")}, [])
        p = custody.plan(EMPTY, facts, t(10))
        later = custody.facts({"c1": journal("go", "later")}, [])
        self.assertEqual(later["c1"], Card(since=t(0), outcome=None))   # the arming, not the Go
        q = custody.plan(p.registry, later, t(20))
        self.assertEqual((custody.holder(q.registry, "c1"), q.registry), ("tm-self-1", p.registry))

    def test_a_second_plan_with_the_same_cards_changes_nothing(self):
        p = custody.plan(EMPTY, going("c1", "c2"), t(10))
        q = custody.plan(p.registry, going("c1", "c2"), t(20))
        self.assertEqual((q.registry, q.assigned, q.spawned, q.released, q.retired), (p.registry, (), (), (), ()))


FIVE = ("c1", "c2", "c3", "c4", "c5")


def ended(cards: dict[str, Card], *ids: str, outcome: str = "landed") -> dict[str, Card]:
    return cards | {cid: Card(cards[cid].since, outcome, cards[cid].board) for cid in ids}


class Release(unittest.TestCase):
    def setUp(self):
        self.cards = going(*FIVE, "c6")
        self.reg = custody.plan(EMPTY, self.cards, t(10)).registry

    def test_an_ended_card_ends_its_slot_and_a_new_card_never_goes_back_to_the_full_instance(self):
        cards = ended(self.cards, "c1") | going("c7", at=8)
        p = custody.plan(self.reg, cards, t(20))
        tm1 = p.registry.instances[0]
        self.assertEqual(tm1.slots[0], custody.Slot("c1", t(10), t(20), "landed"))
        self.assertEqual(len(tm1.slots), 5)
        self.assertEqual((p.released, p.assigned, p.spawned), ((("c1", "tm-self-1", "landed"),), (("c7", "tm-self-2"),), ()))
        self.assertEqual(held(p.registry), {"tm-self-1": ["c2", "c3", "c4", "c5"], "tm-self-2": ["c6", "c7"]})
        self.assertIsNone(custody.holder(p.registry, "c1"))

    def test_the_instance_retires_once_its_five_cards_ended(self):
        p = custody.plan(self.reg, ended(self.cards, "c1", "c2", "c3", "c4"), t(20))
        self.assertEqual((p.registry.instances[0].retired_at, p.retired), (None, ()))
        q = custody.plan(p.registry, ended(self.cards, *FIVE, outcome="close"), t(30))
        tm1 = q.registry.instances[0]
        self.assertEqual((tm1.retired_at, q.retired, q.released), (t(30), ("tm-self-1",), (("c5", "tm-self-1", "close"),)))
        self.assertEqual([s.outcome for s in tm1.slots], ["landed"] * 4 + ["close"])
        r = custody.plan(q.registry, ended(self.cards, *FIVE, outcome="close"), t(40))
        self.assertEqual((r.registry, r.retired), (q.registry, ()))

    def test_the_newest_instance_does_not_retire_with_free_slots(self):
        p = custody.plan(self.reg, ended(self.cards, "c6"), t(20))
        self.assertEqual(p.registry.instances[1].retired_at, None)
        q = custody.plan(p.registry, ended(self.cards, "c6") | going("c8", at=9), t(30))
        self.assertEqual(held(q.registry)["tm-self-2"], ["c8"])

    def test_a_card_absent_from_the_facts_keeps_its_slot(self):
        cards = {k: v for k, v in self.cards.items() if k != "c3"}
        p = custody.plan(self.reg, cards, t(20))
        self.assertEqual((p.registry, custody.holder(p.registry, "c3")), (self.reg, "tm-self-1"))

    def test_a_new_instance_takes_the_n_after_every_instance_retired_included(self):
        ten = going(*(f"c{n}" for n in range(1, 11)))
        reg = custody.plan(EMPTY, ten, t(10)).registry
        reg = custody.plan(reg, ended(ten, *ten), t(20)).registry
        self.assertEqual([(i.id, i.retired_at) for i in reg.instances], [("tm-self-1", t(20)), ("tm-self-2", t(20))])
        p = custody.plan(reg, ended(ten, *ten) | going("c11", at=11), t(30))
        self.assertEqual((p.spawned, custody.holder(p.registry, "c11")), (("tm-self-3",), "tm-self-3"))


class Hidden(unittest.TestCase):
    """Review 3 S3.2: an instance file that cannot be read is set aside, not the registry: the readable instances go on; a card
    is assigned only when it cannot be in the unreadable file (its arming later than that file's last write), else it waits
    unassigned (an orphan) until the file is repaired; the unreadable ids keep their numbers."""

    def setUp(self):
        self.cards = going(*FIVE, "c6")
        self.reg = custody.plan(EMPTY, self.cards, t(10)).registry
        self.tm2 = Registry(tuple(i for i in self.reg.instances if i.id == "tm-self-2"))   # tm-self-1 unreadable

    def test_a_card_armed_after_the_unreadable_file_s_last_write_is_assigned_the_others_wait(self):
        cards = ended(self.cards, "c6") | going("c7", at=16) | going("c9", at=12)
        p = custody.plan(self.tm2, cards, t(20), hidden={"tm-self-1": t(15)})
        self.assertEqual(held(p.registry), {"tm-self-2": ["c7"]})
        self.assertEqual((p.assigned, p.released, p.orphans), ((("c7", "tm-self-2"),), (("c6", "tm-self-2", "landed"),), ("c1", "c2", "c3", "c4", "c5", "c9")))
        self.assertEqual(custody.faults(p.registry), [])

    def test_an_unreadable_newest_instance_keeps_its_number_and_a_new_card_goes_to_a_fresh_one(self):
        tm1 = Registry(tuple(i for i in self.reg.instances if i.id == "tm-self-1"))   # tm-self-2 unreadable
        p = custody.plan(tm1, self.cards | going("c7", at=16), t(20), hidden={"tm-self-2": t(15)})
        self.assertEqual((p.spawned, p.assigned, p.orphans), (("tm-self-3",), (("c7", "tm-self-3"),), ("c6",)))

    def test_a_card_armed_before_the_unreadable_file_s_last_write_stays_an_orphan_whatever_its_go(self):
        facts = custody.facts({"c1": journal("go")}, [])   # armed t(0), Go t(1), the file last written t(0.5)
        p = custody.plan(EMPTY, facts, t(20), hidden={"tm-self-1": t(0.5)})
        self.assertEqual((p.assigned, p.spawned, p.orphans), ((), (), ("c1",)))


class Reassign(unittest.TestCase):
    def setUp(self):
        self.cards = going(*FIVE, "c6")
        self.reg = custody.plan(EMPTY, self.cards, t(10)).registry

    def test_to_new_ends_the_slot_and_spawns_a_fresh_instance(self):
        p = custody.reassign(self.reg, "c3", "new", t(20))
        tm1 = p.registry.instances[0]
        self.assertEqual(tm1.slots[2], custody.Slot("c3", t(10), t(20), "reassigned"))
        self.assertEqual(len(tm1.slots), 5)   # the freed slot still counts: 5 for its lifetime
        self.assertEqual((p.spawned, p.assigned, p.released), (("tm-self-3",), (("c3", "tm-self-3"),), (("c3", "tm-self-1", "reassigned"),)))
        self.assertEqual(held(p.registry)["tm-self-3"], ["c3"])
        self.assertEqual(custody.plan(p.registry, self.cards, t(30)).registry, p.registry)   # the next pass leaves it there

    def test_to_an_instance_with_a_free_slot_moves_the_card(self):
        p = custody.reassign(self.reg, "c3", "tm-self-2", t(20))
        self.assertEqual((custody.holder(p.registry, "c3"), p.spawned), ("tm-self-2", ()))
        self.assertEqual(held(p.registry), {"tm-self-1": ["c1", "c2", "c4", "c5"], "tm-self-2": ["c6", "c3"]})

    def test_a_full_retired_or_unknown_target_or_a_card_in_no_custody_is_refused(self):
        retired = custody.plan(self.reg, ended(self.cards, *FIVE), t(20)).registry
        for reg, card, to in ((self.reg, "c6", "tm-self-1"), (retired, "c6", "tm-self-1"), (self.reg, "c3", "tm-self-9"),
                              (self.reg, "c3", "nope"), (self.reg, "c9", "new"), (retired, "c1", "new"), (self.reg, "c3", "tm-self-1")):
            with self.assertRaises(custody.CustodyRefused, msg=(card, to)):
                custody.reassign(reg, card, to, t(30))


class WakeEnded(unittest.TestCase):
    def test_failed_lost_or_over_budget_counts_a_failure_and_done_resets(self):
        inst = custody.Instance("tm-self-1", "self", t(0))
        for n, status in enumerate(("failed", "lost", "over-budget", "timed-out"), 1):
            inst = custody.wake_ended(inst, status, t(n))
            self.assertEqual((inst.failures, inst.last_failure_at), (n, t(n)))
        self.assertEqual(custody.wake_ended(inst, "stopped", t(9)), inst)
        done = custody.wake_ended(inst, "done", t(10))
        self.assertEqual((done.failures, done.last_failure_at), (0, t(4)))
        self.assertEqual(custody.FAIL_STATUSES, ("failed", "lost", "over-budget", "timed-out"))

    def test_a_stopped_wake_counts_as_timed_out_only_when_the_tick_stopped_it_for_its_time(self):
        # review 3 S3.3: the tick's stop after SUP_WAKE_MAX_MIN is a failed wake, a person's stop is not
        self.assertEqual([custody.ended_as("stopped", over_budget=False, timed_out=t_) for t_ in (False, True)], ["stopped", "timed-out"])
        self.assertEqual(custody.ended_as("done", over_budget=False, timed_out=True), "done")
        self.assertEqual(custody.ended_as("stopped", over_budget=True, timed_out=True), "over-budget")


class Faults(unittest.TestCase):
    def test_a_sound_registry_has_none(self):
        self.assertEqual(custody.faults(custody.plan(EMPTY, going(*FIVE, "c6"), t(10)).registry), [])

    def test_each_broken_rule_is_named(self):
        s = custody.Slot("c1", t(0))
        a = custody.Instance("tm-self-1", "self", t(0), slots=(s,) * 6)
        b = custody.Instance("tm-self-2", "self", t(0), slots=(custody.Slot("c1", t(0)),), retired_at=t(1))
        self.assertEqual(custody.faults(Registry((a, b, b))), [
            "tm-self-1: 6 slots, over 5", "tm-self-1: c1 live in 6 slots", "tm-self-2: retired with c1 live",
            "tm-self-2: retired with c1 live", "tm-self-2: id twice", "c1: live in tm-self-1, tm-self-2, tm-self-2"])


class Capacity(unittest.TestCase):
    """SUP-17: each instance records its own slot count at its spawn (SUP_TM_SLOTS then); a file without one reads as 5."""

    def test_with_three_slots_the_fourth_card_goes_to_tm_self_2(self):
        p = custody.plan(EMPTY, going("c1", "c2", "c3", "c4"), t(10), capacity=3)
        self.assertEqual(held(p.registry), {"tm-self-1": ["c1", "c2", "c3"], "tm-self-2": ["c4"]})
        self.assertEqual([i.capacity for i in p.registry.instances], [3, 3])
        q = custody.plan(p.registry, ended(going("c1", "c2", "c3", "c4"), "c1", "c2", "c3"), t(20), capacity=3)
        self.assertEqual(q.retired, ("tm-self-1",))

    def test_lowering_the_setting_leaves_a_live_instance_its_own_five(self):
        p = custody.plan(EMPTY, going(*FIVE[:4]), t(10))
        q = custody.plan(p.registry, going(*FIVE), t(20), capacity=3)
        self.assertEqual((held(q.registry), q.spawned), ({"tm-self-1": list(FIVE)}, ()))
        self.assertEqual(custody.faults(q.registry), [])
        r = custody.plan(q.registry, going(*FIVE, "c6"), t(30), capacity=3)
        self.assertEqual((r.spawned, r.registry.instances[1].capacity), (("tm-self-2",), 3))

    def test_faults_and_reassign_use_each_instance_s_own_capacity(self):
        small = custody.Instance("tm-self-1", "self", t(0), slots=tuple(custody.Slot(f"c{n}", t(0)) for n in range(4)), capacity=3)
        self.assertEqual(custody.faults(Registry((small,))), ["tm-self-1: 4 slots, over 3"])
        p = custody.plan(EMPTY, going("c1", "c2", "c3"), t(10), capacity=2)
        with self.assertRaises(custody.CustodyRefused):
            custody.reassign(p.registry, "c3", "tm-self-1", t(20))
        moved = custody.reassign(p.registry, "c1", "new", t(20), capacity=4)
        self.assertEqual((moved.spawned, moved.registry.instances[-1].capacity), (("tm-self-3",), 4))

    def test_an_old_file_reads_as_five_and_a_recorded_count_round_trips(self):
        doc = {"id": "tm-self-1", "board": "self", "created_at": "2026-11-05T10:00:00+01:00", "slots": [], "failures": 0}
        self.assertEqual(custody.of_doc(doc).capacity, 5)
        self.assertNotIn("capacity", custody.to_doc(custody.of_doc(doc)))
        three = doc | {"capacity": 3}
        self.assertEqual((custody.of_doc(three).capacity, custody.to_doc(custody.of_doc(three))), (3, three))
        for bad in (0, -1, "3", True):
            self.assertIsNone(custody.of_doc(doc | {"capacity": bad}), bad)


class Property(unittest.TestCase):
    """200 seeded random histories (Go, end, reassign, absent from a read), a plan after each step: the invariants hold at every step."""

    def check(self, before: Registry, after: Registry):
        self.assertEqual(custody.faults(after), [])
        ids = [i.id for i in after.instances]
        self.assertEqual(ids[:len(before.instances)], [i.id for i in before.instances])   # never removed, never reordered
        newest = {b: max((i.id for i in after.instances if i.board == b), key=custody.number) for b in {i.board for i in after.instances}}
        for old, new in zip(before.instances, after.instances):
            self.assertEqual([s.card for s in new.slots[:len(old.slots)]], [s.card for s in old.slots])   # slots never removed
            for o, s in zip(old.slots, new.slots):
                if o.ended_at:
                    self.assertEqual(s, o)   # an ended slot never changes again
            if old.retired_at:
                self.assertEqual(new, old)
        for inst in after.instances:
            self.assertLessEqual(len(inst.slots), custody.CAPACITY)
            if inst.retired_at:
                self.assertTrue(all(s.ended_at for s in inst.slots), inst)
                self.assertTrue(len(inst.slots) == custody.CAPACITY or inst.id != newest[inst.board], inst)
        for b in {i.board for i in after.instances}:   # ids never reused, per board
            self.assertEqual([custody.number(i.id) for i in after.instances if i.board == b], list(range(1, 1 + sum(i.board == b for i in after.instances))))

    def test_two_hundred_random_histories_keep_the_invariants(self):
        for seed in range(200):
            rng = random.Random(seed)
            reg, cards, n = EMPTY, {}, 0
            for minute in range(rng.randint(5, 60)):
                roll = rng.random()
                waiting = [c for c, f in cards.items() if f.since is None]
                live = [c for c, f in cards.items() if f.since and f.outcome is None]
                if roll < 0.3:
                    n += 1
                    cards[f"c{n}"] = Card(None, None, rng.choice(("self", "inklyne")))
                elif roll < 0.65 and waiting:
                    cid = rng.choice(waiting)
                    cards[cid] = Card(t(minute), None, cards[cid].board)
                elif roll < 0.8 and live:
                    cid = rng.choice(live)
                    to = rng.choice(["new"] + [i.id for i in reg.instances])
                    try:
                        moved = custody.reassign(reg, cid, to, t(minute)).registry
                    except custody.CustodyRefused:
                        moved = reg
                    else:
                        self.assertEqual(custody.holder(moved, cid), to if to != "new" else moved.instances[-1].id)
                    self.check(reg, moved)
                    reg = moved
                elif live:
                    cid = rng.choice(live)
                    cards[cid] = Card(cards[cid].since, rng.choice(("landed", "close")), cards[cid].board)
                seen = {c: f for c, f in cards.items() if rng.random() > 0.1}   # a read glitch hides a card now and then
                before, reg = reg, custody.plan(reg, seen, t(minute)).registry
                try:
                    self.check(before, reg)
                    for cid, f in seen.items():
                        if f.since and f.outcome is None:
                            self.assertIsNotNone(custody.holder(reg, cid))   # every live card with a Go is held
                            self.assertEqual(next(i.board for i in reg.instances if i.id == custody.holder(reg, cid)), f.board)
                        elif f.outcome:
                            self.assertIsNone(custody.holder(reg, cid))
                except AssertionError as e:
                    raise AssertionError(f"seed {seed}, step {minute}: {e}") from None


class Facts(unittest.TestCase):
    def test_the_start_and_the_end_come_from_the_journal_and_the_class(self):
        js = {"c1": journal("go"), "c2": journal("go", "close"), "c3": journal("go"), "c4": journal("reframe"),
              "k1": card_log.fold([{"at": t(0).isoformat(), "from": "engine", "kind": "armed", "mode": "classic", "idea": "x",
                                    "context": ""}, {"at": t(1).isoformat(), "from": "director", "kind": "answer", "verdict": "go"}])}
        classes = [CardClass("c3", "closed", "landed", None, False), CardClass("c1", "moving", "", None, False)]
        self.assertEqual(custody.facts(js, classes), {
            "c1": Card(t(0), None), "c2": Card(t(0), "close"), "c3": Card(t(0), "landed"), "c4": Card(t(0), None)})   # the arming, never the Go


    def test_the_board_is_the_context_empty_is_self_and_a_context_that_is_no_board_is_skipped(self):
        got = custody.facts({"a": journal(), "b": journal(context="inklyne"), "c": journal(context="Bad Ctx"),
                             "d": journal(context="a-b"), "e": journal(context="x" * 3)}, [])
        self.assertEqual(got, {"a": Card(t(0), None, "self"), "b": Card(t(0), None, "inklyne"), "e": Card(t(0), None, "xxx")})


class Boards(unittest.TestCase):
    """A card goes to an instance of its own board; retirement is per board."""

    def mixed(self, *ids_boards):
        return {cid: Card(t(1 + n), None, b) for n, (cid, b) in enumerate(ids_boards)}

    def test_cards_of_two_boards_go_to_their_own_instances(self):
        cards = self.mixed(("s1", "self"), ("i1", "inklyne"), ("s2", "self"), ("i2", "inklyne"))
        p = custody.plan(EMPTY, cards, t(10))
        self.assertEqual(p.assigned, (("s1", "tm-self-1"), ("i1", "tm-inklyne-1"), ("s2", "tm-self-1"), ("i2", "tm-inklyne-1")))
        self.assertEqual(p.spawned, ("tm-self-1", "tm-inklyne-1"))
        self.assertEqual([(i.id, i.board) for i in p.registry.instances], [("tm-self-1", "self"), ("tm-inklyne-1", "inklyne")])

    def test_every_board_s_full_instance_retires_once_its_cards_ended(self):
        cards = self.mixed(("s1", "self"), ("i1", "inklyne"))
        reg = custody.plan(EMPTY, cards, t(10), capacity=1).registry
        q = custody.plan(reg, ended(cards, "s1", "i1"), t(20), capacity=1)
        self.assertEqual(q.retired, ("tm-self-1", "tm-inklyne-1"))

    def test_reassign_stays_on_the_holder_s_board(self):
        cards = self.mixed(("s1", "self"), ("i1", "inklyne"))
        reg = custody.plan(EMPTY, cards, t(10)).registry
        with self.assertRaises(custody.CustodyRefused):
            custody.reassign(reg, "i1", "tm-self-1", t(20))
        p = custody.reassign(reg, "i1", "new", t(20))
        self.assertEqual(p.spawned, ("tm-inklyne-2",))


class Docs(unittest.TestCase):
    def test_a_registry_file_round_trips_its_unknown_keys(self):
        doc = {"id": "tm-self-1", "board": "self", "created_at": "2026-11-05T10:00:00+01:00",
               "slots": [{"card": "c1", "assigned_at": "2026-11-05T10:00:00+01:00"},
                         {"card": "c2", "assigned_at": "2026-11-05T10:00:00+01:00", "ended_at": "2026-11-05T11:00:00+01:00",
                          "outcome": "landed"}],
               "failures": 1, "last_failure_at": "2026-11-05T10:30:00+01:00",
               "last_digest": "abc", "last_wake": {"run": "R1", "at": "x", "status": "done"}, "day": {"date": "2026-11-05"}}
        inst = custody.of_doc(doc)
        self.assertEqual((inst.id, inst.slots[1].outcome, inst.failures, inst.last_failure_at), ("tm-self-1", "landed", 1, t(30)))
        self.assertEqual(custody.to_doc(inst), doc)

    def test_a_doc_that_is_no_instance_is_none(self):
        for doc in (None, [], {}, {"id": "x"}, {"id": "tm-self-1", "board": "self", "created_at": "nope", "slots": []},
                    {"id": "tm-self-1", "board": "self", "created_at": "2026-11-05T10:00:00+01:00", "slots": [{"card": 1}]}):
            self.assertIsNone(custody.of_doc(doc), doc)


if __name__ == "__main__":
    unittest.main()
