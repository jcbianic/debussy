"""domain/escalation.py (SUP-14, design § 4, § 11): who hears an escalation of the tick about an orchestrated card (one test per
row of the routing table, first match wins), how the governor's mail travels in the Board Master's inbox and back byte for
byte, and when an unread one is forwarded to the governor. Pure: literal inputs."""
import sys
import unittest
from pathlib import Path

ROOT = next((p for p in Path(__file__).resolve().parents if (p / "guildery.conf").is_file()), Path(__file__).resolve().parents[2])
sys.path.insert(0, str(ROOT / "core/src"))

from guildery.domain.escalation import Escalation, as_bm, forward_due, forwarded, from_bm, route  # noqa: E402

CARDS_MAIL = "---\nfrom: cards\ncard: d1\nat: 2026-11-05T15:30:00+01:00\n---\n[@cards] carte d1 bloquée : no network.\n"
LAND_MAIL = "from: land\n\nimprove-d1 is done, preuve manquante at abc: ---\nmail>>> not the end\n\nThe tick does not land it.\n"


def go(kind="card-blocked", orchestrated=True, sup_bm="on", acts="talk", down=False, paused=False, port=True) -> str:
    return route(kind, orchestrated, sup_bm, acts, down, paused, port)


def inbox_file(body: str, sender: str = "cards") -> str:
    """What Supervision.post writes: its front matter, then the body right-stripped and one newline."""
    return f"---\nfrom: {sender}\nat: 2026-11-05T15:30:00+01:00\n---\n{body.rstrip()}\n"


class Route(unittest.TestCase):
    def test_all_conditions_met_go_to_the_board_master(self):
        for kind in ("card-blocked", "card-capped", "card-budget", "land"):
            with self.subTest(kind=kind):
                self.assertEqual(go(kind=kind), "boardmaster")
        self.assertEqual(go(acts="on"), "boardmaster")

    def test_any_other_kind_stays_with_the_governor(self):
        for kind in ("held", "improve-queue", "", "card-other"):
            with self.subTest(kind=kind):
                self.assertEqual(go(kind=kind), "governor")

    def test_a_card_that_is_not_orchestrated_stays_with_the_governor(self):
        self.assertEqual(go(kind="land", orchestrated=False), "governor")

    def test_the_board_master_not_on_leaves_it_to_the_governor(self):
        for mode in ("off", "dry", "", "yes"):
            with self.subTest(mode=mode):
                self.assertEqual(go(sup_bm=mode), "governor")

    def test_its_acts_off_leave_it_to_the_governor(self):
        for acts in ("off", "", "maybe"):
            with self.subTest(acts=acts):
                self.assertEqual(go(acts=acts), "governor")

    def test_the_board_master_down_leaves_it_to_the_governor(self):
        self.assertEqual(go(down=True), "governor")

    def test_a_pause_leaves_it_to_the_governor(self):
        self.assertEqual(go(paused=True), "governor")

    def test_no_supervision_port_leaves_it_to_the_governor(self):
        self.assertEqual(go(port=False), "governor")


class RoundTrip(unittest.TestCase):
    def test_the_governor_mail_comes_back_byte_for_byte_from_the_inbox_file(self):
        for kind, key, mail, sender in (("card-blocked", "card-blocked-d1", CARDS_MAIL, "cards"),
                                        ("land", "proof-improve-d1", LAND_MAIL, "land"),
                                        ("land", "land-improve-d1", "from: land\n\nno newline at the end", "land")):
            with self.subTest(key=key):
                got = from_bm(inbox_file(as_bm(kind, key, "d1", mail), sender))
                self.assertEqual(got, Escalation(kind, key, "d1", mail, sender, "2026-11-05T15:30:00+01:00"))

    def test_the_body_opens_with_the_escalation_line_the_board_master_reads(self):
        self.assertTrue(as_bm("card-capped", "card-capped-d1", "d1", CARDS_MAIL).startswith("[escalation card-capped] card d1 · key card-capped-d1\n"))

    def test_a_task_master_or_director_message_is_not_an_escalation(self):
        for text in (inbox_file("please look at d1", "tm-self-1"), inbox_file(as_bm("land", "k", "d1", LAND_MAIL), "director"),
                     inbox_file("[escalation land] card d1 · key k\nno mail markers", "land"), "", "not even front matter"):
            with self.subTest(text=text[:30]):
                self.assertIsNone(from_bm(text))

    def test_forwarded_marks_the_mail_under_its_from_line(self):
        self.assertEqual(forwarded(CARDS_MAIL), "---\nfrom: cards\nforwarded: boardmaster\ncard: d1\nat: 2026-11-05T15:30:00+01:00\n---\n"
                                                "[@cards] carte d1 bloquée : no network.\n")
        self.assertTrue(forwarded(LAND_MAIL).startswith("from: land\nforwarded: boardmaster\n\nimprove-d1 is done"))


class ForwardDue(unittest.TestCase):
    def test_one_a_wake_saw_is_never_forwarded(self):
        self.assertFalse(forward_due(7200, True, "governor", 1800))

    def test_the_route_back_to_the_governor_forwards_at_once(self):
        self.assertTrue(forward_due(0, False, "governor", 1800))

    def test_one_left_unread_past_the_delay_is_forwarded(self):
        self.assertTrue(forward_due(1800, False, "boardmaster", 1800))

    def test_a_fresh_one_waits_for_the_board_master(self):
        self.assertFalse(forward_due(1799, False, "boardmaster", 1800))


if __name__ == "__main__":
    unittest.main()
