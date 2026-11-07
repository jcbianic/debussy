"""domain/budget_order and domain/switches: the budget instruction's rules (what the console may ask, the file, the message to the governor)
and the Director's switches (what turning one means), as pure functions: time is given, nothing is read or written."""
import sys
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path

sys.path.insert(0, str(next((p for p in Path(__file__).resolve().parents if (p / "guildery.conf").is_file()), Path(__file__).resolve().parents[2]) / "core/src"))
from guildery.domain import budget_order as bo  # noqa: E402
from guildery.domain import switches as sw  # noqa: E402

NOW = datetime(2026, 11, 3, 12, 0, 0, tzinfo=timezone.utc)


def soon(hours=3):
    return (NOW + timedelta(hours=hours)).strftime("%Y-%m-%dT%H:%M:%SZ")


def parse(week=None, five_hour=None, workers=None, note=""):
    return bo.parse(week, five_hour, workers, note, NOW)


class Parse(unittest.TestCase):
    def test_a_level_left_out_is_normal_and_all_normal_has_no_document(self):
        order = parse()
        self.assertEqual((order.week.mode, order.five_hour.mode, order.note), ("normal", "normal", ""))
        self.assertIsNone(order.document(NOW))

    def test_the_request_is_normalised(self):
        order = parse({"mode": "burn", "until": f"  {soon(48)} "}, {"mode": "frugal", "until": soon(2), "capPct": 40}, 6, "  go  ")
        self.assertEqual((order.week.until, order.five_hour.cap_pct, order.max_workers, order.note), (NOW + timedelta(hours=48), 40, 6, "go"))
        self.assertEqual(parse({"mode": "burn", "until": soon(48)}), parse({"mode": "burn", "until": f" {soon(48)}"}))   # the same instruction: a duplicate's signature

    def test_invalid_requests_say_which_field(self):
        bad = [
            ({"week": {"mode": "yolo"}}, "week"), ({"week": {"mode": "burn"}}, "week"), ({"week": "burn"}, "week"),
            ({"week": {"mode": "burn", "until": soon(), "capPct": 50}}, "week"), ({"five_hour": {"mode": "frugal", "until": soon(), "capPct": 100}}, "five_hour"),
            ({"five_hour": {"mode": "frugal", "until": soon(), "capPct": True}}, "five_hour"),
            ({"five_hour": {"mode": "normal", "until": soon()}}, "five_hour"), ({"workers": 0}, "maxWorkers"), ({"workers": 25}, "maxWorkers"),
            ({"workers": True}, "maxWorkers"), ({"note": "x" * 1001}, "note"), ({"note": None}, "note"),
            ({"week": {"mode": "burn", "until": soon(), "x": 1}}, "week"), ({"week": {"mode": "burn", "until": "x" * 41}}, "week"),
        ]
        for kw, field in bad:
            with self.subTest(kw), self.assertRaises(bo.Invalid) as caught:
                parse(**kw)
            self.assertEqual(caught.exception.field, field)

    def test_the_deadline_is_in_the_future_and_8_days_at_most(self):
        for until in ("2020-01-01T00:00:00Z", "pas une date", soon(24 * 9), NOW.strftime("%Y-%m-%dT%H:%M:%SZ")):
            with self.subTest(until), self.assertRaises(bo.Invalid) as caught:
                parse({"mode": "burn", "until": until})
            self.assertIn("échéance invalide pour « Semaine »", caught.exception.message)
            self.assertIsNone(caught.exception.field)
        parse({"mode": "burn", "until": soon(24 * 8)})

    def test_the_shapes_are_judged_before_the_deadlines(self):
        with self.assertRaises(bo.Invalid) as caught:
            parse({"mode": "burn", "until": "2020-01-01T00:00:00Z"}, workers=0)
        self.assertEqual(caught.exception.field, "maxWorkers")


class Document(unittest.TestCase):
    def test_the_file_is_the_v1s(self):
        order = parse({"mode": "burn", "until": soon(48)}, {"mode": "frugal", "until": soon(2), "capPct": 40}, 6, "go")
        self.assertEqual(order.document(NOW), {"week": {"mode": "burn", "until": soon(48)}, "five_hour": {"mode": "frugal", "until": soon(2), "cap_pct": 40},
                                               "max_workers": 6, "note": "go", "by": "director via console", "at": "2026-11-03T13:00:00+01:00"})

    def test_the_worker_pool_only_counts_for_a_burn(self):
        order = parse({"mode": "frugal", "until": soon(10)}, workers=8)
        self.assertNotIn("max_workers", order.document(NOW))

    def test_a_normal_level_is_not_in_the_file(self):
        self.assertEqual(list(parse({"mode": "burn", "until": soon(5)}).document(NOW))[:1], ["week"])
        self.assertNotIn("five_hour", parse({"mode": "burn", "until": soon(5)}).document(NOW))

    def test_the_tags_name_each_level(self):
        self.assertEqual(parse({"mode": "burn", "until": soon(5)}, {"mode": "frugal", "until": soon(2)}).tags(), "week=burn five_hour=frugal")
        self.assertEqual(parse().tags(), "week=normal five_hour=normal")


class Brief(unittest.TestCase):
    def test_a_burn_week_tells_the_governor_to_drive_with_the_pool(self):
        text = parse({"mode": "burn", "until": soon(48)}, {"mode": "frugal", "until": soon(2), "capPct": 40}, 6, "go").brief(NOW, pool=12, improve=3)
        self.assertIn("**Consigne budget** (guildery.conf) :", text)
        self.assertIn("(Paris) : on consomme la semaine", text)
        self.assertIn("on garde la fenêtre, plafond 40 %.", text)
        self.assertIn("pool global de 6 sessions", text)
        self.assertIn("dont 3 réservées", text)
        self.assertTrue(text.endswith("Note : go"))

    def test_without_max_workers_the_pool_is_the_confs_and_the_reserve_leaves_one_for_chantiers(self):
        text = parse(None, {"mode": "burn", "until": soon(2)}).brief(NOW, pool=4, improve=9)
        self.assertIn("pool global de 4 sessions", text)
        self.assertIn("dont 3 réservées", text)
        self.assertIn("tant que la semaine reste dans le rythme", text)

    def test_a_frugal_week_holds_the_chantiers_back_even_with_a_burning_window(self):
        text = parse({"mode": "frugal", "until": soon(10)}, {"mode": "burn", "until": soon(2)}).brief(NOW, pool=4, improve=1)
        self.assertIn("Pas de nouveau chantier de toi-même", text)
        self.assertNotIn("pool global", text)

    def test_all_normal_says_the_return_to_the_normal_pace(self):
        self.assertEqual(parse().brief(NOW, 4, 1), "**Budget : retour au rythme normal** (guildery.conf), semaine et fenêtre de 5 h.")


class Read(unittest.TestCase):
    def test_a_level_is_active_until_its_deadline_and_an_expired_one_stays(self):
        doc = {"week": {"mode": "burn", "until": soon(48)}, "five_hour": {"mode": "frugal", "until": soon(-2), "cap_pct": 40},
               "max_workers": 6, "note": "go", "by": "director via console", "at": "2026-11-03T13:00:00+01:00"}
        got = bo.read(doc, NOW)
        self.assertTrue(got.week.active)
        self.assertEqual((got.five_hour.mode, got.five_hour.active, got.five_hour.cap_pct), ("frugal", False, 40))
        self.assertEqual((got.max_workers, got.note, got.by, got.at), (6, "go", "director via console", NOW))

    def test_what_is_not_a_budget_is_none(self):
        self.assertIsNone(bo.read(None, NOW))
        self.assertIsNone(bo.read([], NOW))
        got = bo.read({"week": {"mode": "yolo"}, "five_hour": "x", "max_workers": "3", "note": ""}, NOW)
        self.assertEqual((got.week, got.five_hour, got.max_workers, got.note, got.at), (None, None, None, None, None))

    def test_a_level_without_a_readable_deadline_is_inactive(self):
        got = bo.read({"week": {"mode": "burn", "until": "pas une date"}, "five_hour": {"mode": "burn"}}, NOW)
        self.assertEqual((got.week.until, got.week.active, got.five_hour.until, got.five_hour.active), (None, False, None, False))


class Transition(unittest.TestCase):
    def test_a_gesture_already_made_is_only_its_sentence(self):
        t = sw.transition("build", False, running=False, hardstop=False)
        self.assertEqual((t.already, t.lift_hardstop, t.wake_tick, t.kick_verify), (sw.ALREADY[("build", False)], False, False, False))

    def test_resuming_the_pause_acts_while_the_hard_stop_lasts(self):
        t = sw.transition("pause", True, running=True, hardstop=True)
        self.assertEqual((t.already, t.lift_hardstop, t.wake_tick), ("", True, True))
        self.assertNotEqual(sw.transition("pause", True, running=True, hardstop=False).already, "")

    def test_what_each_gesture_means(self):
        effects = {(n, on): (t.lift_hardstop, t.wake_tick, t.kick_verify) for n in sw.FLAG_OF for on in (True, False)
                   for t in [sw.transition(n, on, running=not on, hardstop=False)]}
        self.assertEqual({k: v for k, v in effects.items() if any(v)}, {("pause", True): (True, True, False), ("verify", True): (False, False, True)})

    def test_every_gesture_has_its_sentences(self):
        for name in sw.FLAG_OF:
            self.assertIn(name, sw.OFF_TEXT)
            for on in (True, False):
                self.assertIn((name, on), sw.ALREADY)

    def test_the_off_line_carries_the_time_in_paris(self):
        self.assertEqual(sw.off_line("pause", NOW), "paused by Director via console 2026-11-03T13:00:00+01:00\n")

    def test_the_halt_reasons(self):
        self.assertEqual(sw.halt_reason(pause=True, hardstop=True), "en pause")
        self.assertEqual(sw.halt_reason(pause=False, hardstop=True), "arrêt de quota")
        self.assertIsNone(sw.halt_reason(pause=False, hardstop=False))

    def test_an_unknown_switch_is_refused(self):
        with self.assertRaises(ValueError):
            sw.transition("hardstop", True, running=True, hardstop=False)


if __name__ == "__main__":
    unittest.main()
