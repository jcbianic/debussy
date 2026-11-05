"""domain/custody.py: which task-master instance holds which card (SUP-8, design § 7), through its interface.

plan(registry, cards, now) assigns the cards from their Go on to the newest instance with a free slot (5 for its lifetime),
spawns a new one when there is none, releases a slot when its card ends and retires an instance whose cards all ended."""
import sys
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "src"))
from guildery.domain import card_log, custody  # noqa: E402
from guildery.domain.custody import Card, Registry  # noqa: E402
from guildery.domain.supervision import CardClass  # noqa: E402

T0 = datetime(2026, 11, 5, 9, 0, tzinfo=timezone.utc)
EMPTY = Registry(())


def t(n: float) -> datetime:
    return T0 + timedelta(minutes=n)


def going(*ids: str, at: int = 1) -> dict[str, Card]:
    """Cards with a Go at t(at), t(at+1), … in that order, not ended."""
    return {cid: Card(go_at=t(at + i), outcome=None) for i, cid in enumerate(ids)}


def held(reg: Registry) -> dict[str, list[str]]:
    """{instance: the cards of its live slots}."""
    return {i.id: [s.card for s in i.slots if s.ended_at is None] for i in reg.instances}


def journal(*verdicts: str) -> card_log.Journal:
    entries = [{"at": t(0).isoformat(), "from": "engine", "kind": "armed", "mode": "orchestrated", "idea": "x", "context": ""}]
    entries += [{"at": t(i + 1).isoformat(), "from": "director", "kind": "answer", "verdict": v} for i, v in enumerate(verdicts)]
    return card_log.fold(entries)


class Assign(unittest.TestCase):
    def test_six_cards_with_a_go_fill_tm_self_1_then_spawn_tm_self_2(self):
        cards = {f"c{n}": Card(go_at=t(n), outcome=None) for n in (6, 3, 1, 5, 2, 4)}   # oldest Go first, not the dict's order
        p = custody.plan(EMPTY, cards, t(10))
        self.assertEqual(held(p.registry), {"tm-self-1": ["c1", "c2", "c3", "c4", "c5"], "tm-self-2": ["c6"]})
        self.assertEqual(p.spawned, ("tm-self-1", "tm-self-2"))
        self.assertEqual(p.assigned, (("c1", "tm-self-1"), ("c2", "tm-self-1"), ("c3", "tm-self-1"), ("c4", "tm-self-1"),
                                      ("c5", "tm-self-1"), ("c6", "tm-self-2")))
        tm1 = p.registry.instances[0]
        self.assertEqual((tm1.board, tm1.created_at, tm1.slots[0].assigned_at, tm1.retired_at), ("self", t(10), t(10), None))
        self.assertEqual(custody.holder(p.registry, "c6"), "tm-self-2")

    def test_a_card_with_no_go_gets_no_custody(self):
        p = custody.plan(EMPTY, {"c1": Card(go_at=None, outcome=None)}, t(10))
        self.assertEqual((p.registry, p.spawned, p.assigned), (EMPTY, (), ()))
        self.assertIsNone(custody.holder(p.registry, "c1"))

    def test_a_go_then_later_keeps_the_custody(self):
        facts = custody.facts({"c1": journal("go")}, [])
        p = custody.plan(EMPTY, facts, t(10))
        later = custody.facts({"c1": journal("go", "later")}, [])
        self.assertEqual(later["c1"], Card(go_at=t(1), outcome=None))
        q = custody.plan(p.registry, later, t(20))
        self.assertEqual((custody.holder(q.registry, "c1"), q.registry), ("tm-self-1", p.registry))

    def test_a_second_plan_with_the_same_cards_changes_nothing(self):
        p = custody.plan(EMPTY, going("c1", "c2"), t(10))
        q = custody.plan(p.registry, going("c1", "c2"), t(20))
        self.assertEqual((q.registry, q.assigned, q.spawned, q.released, q.retired), (p.registry, (), (), (), ()))


class Facts(unittest.TestCase):
    def test_the_go_and_the_end_come_from_the_journal_and_the_class(self):
        js = {"c1": journal("go"), "c2": journal("go", "close"), "c3": journal("go"), "c4": journal("reframe"),
              "k1": card_log.fold([{"at": t(0).isoformat(), "from": "engine", "kind": "armed", "mode": "classic", "idea": "x",
                                    "context": ""}, {"at": t(1).isoformat(), "from": "director", "kind": "answer", "verdict": "go"}])}
        classes = [CardClass("c3", "closed", "landed", None, False), CardClass("c1", "moving", "", None, False)]
        self.assertEqual(custody.facts(js, classes), {
            "c1": Card(t(1), None), "c2": Card(t(1), "close"), "c3": Card(t(1), "landed"), "c4": Card(None, None)})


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
