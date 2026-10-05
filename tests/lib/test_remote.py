from datetime import datetime, timezone
import unittest

import tests.support  # noqa: F401  (bin/lib on sys.path)
import remote as RL

PARIS, UTC = RL.PARIS, timezone.utc
CONF_IDLE = 30


def paris(day, h, m=0):
    return datetime(2026, 10, day, h, m, tzinfo=PARIS)   # 2026-10-05 is a Monday


NIGHT = {"start": "22:00", "end": "02:00", "days": [5]}   # Friday 22:00 → Saturday 02:00
WEEKDAYS = {"start": "08:00", "end": "20:00", "days": [1, 2, 3, 4, 5]}


def cfg(window=None, idle=CONF_IDLE):
    return {"idle_min": idle, "window": window}


def state(on, activity, held=None):
    return {"on": on, "activity": activity.timestamp(), "held": held}


class Settings(unittest.TestCase):
    def test_missing_or_unreadable_is_todays_behaviour(self):
        for raw in (None, [], "x", 3):
            self.assertEqual(RL.settings(raw, CONF_IDLE), {"idle_min": CONF_IDLE, "window": None})

    def test_any_refused_field_drops_the_whole_file(self):
        for raw in ({"idle_min": 4, "window": WEEKDAYS}, {"idle_min": 721}, {"idle_min": True},
                    {"idle_min": "60"}, {"idle_min": 60, "window": {"start": "8:00", "end": "20:00", "days": [1]}},
                    {"idle_min": 60, "window": {"start": "08:00", "end": "08:00", "days": [1]}},
                    {"idle_min": 60, "window": {"start": "08:00", "end": "20:00", "days": []}},
                    {"idle_min": 60, "window": {"start": "08:00", "end": "20:00", "days": [0, 8]}},
                    {"idle_min": 60, "window": {"start": "24:00", "end": "20:00", "days": [1]}}):
            self.assertEqual(RL.settings(raw, CONF_IDLE), {"idle_min": CONF_IDLE, "window": None}, raw)

    def test_valid_file_over_conf_days_normalised(self):
        raw = {"idle_min": 120, "window": {"start": "22:00", "end": "02:00", "days": [7, 5, 5]},
               "by": "192.168.1.10", "at": "2026-10-05T12:00:00+02:00"}
        self.assertEqual(RL.settings(raw, CONF_IDLE),
                         {"idle_min": 120, "window": {"start": "22:00", "end": "02:00", "days": [5, 7]}})
        self.assertEqual(RL.settings({"window": None}, CONF_IDLE), {"idle_min": CONF_IDLE, "window": None})

    def test_endpoint_checks_raise(self):
        self.assertEqual(RL.idle_min(5), 5)
        self.assertEqual(RL.idle_min(720), 720)
        for v in (4, 721, None, 30.0, True):
            with self.assertRaises(ValueError):
                RL.idle_min(v)
        with self.assertRaises(ValueError):
            RL.window({"start": "08:00", "end": "20:00"})


class Due(unittest.TestCase):
    def test_no_window_is_the_idle_rule(self):
        now = paris(5, 12)
        self.assertEqual(RL.remote_due(now, cfg(), state(True, paris(5, 11, 29))), "close")
        self.assertIsNone(RL.remote_due(now, cfg(), state(True, paris(5, 11, 31))))
        self.assertIsNone(RL.remote_due(now, cfg(), state(False, paris(5, 1))))
        self.assertEqual(RL.remote_due(now, cfg(idle=120), state(True, paris(5, 9, 59))), "close")
        self.assertIsNone(RL.remote_due(now, cfg(idle=120), state(True, paris(5, 10, 1))))

    def test_window_past_midnight(self):
        c = cfg(NIGHT)
        old = paris(1, 0)
        self.assertEqual(RL.remote_due(paris(9, 22), c, state(False, old)), "open")   # Friday, at its start
        self.assertIsNone(RL.remote_due(paris(9, 21, 59), c, state(False, old)))
        self.assertEqual(RL.remote_due(paris(10, 1, 59), c, state(False, old)), "open")   # Saturday, from Friday's
        self.assertIsNone(RL.remote_due(paris(10, 2), c, state(False, old)))
        self.assertIsNone(RL.remote_due(paris(10, 23), c, state(False, old)))   # Saturday's evening: not a day of it
        self.assertIsNone(RL.remote_due(paris(9, 1), c, state(False, old)))   # Friday's night: Thursday is not
        self.assertEqual(RL.occurrence(paris(10, 1), NIGHT), (paris(9, 22), paris(10, 2)))

    def test_window_in_paris_time_whatever_the_zone_of_now(self):
        c = cfg(NIGHT)
        self.assertEqual(RL.remote_due(datetime(2026, 10, 9, 20, 30, tzinfo=UTC), c, state(False, paris(1, 0))), "open")
        self.assertIsNone(RL.remote_due(datetime(2026, 10, 9, 19, 30, tzinfo=UTC), c, state(False, paris(1, 0))))

    def test_excluded_day_keeps_the_idle_rule(self):
        c = cfg(WEEKDAYS)
        saturday = paris(10, 12)
        self.assertIsNone(RL.remote_due(saturday, c, state(False, paris(1, 0))))
        self.assertEqual(RL.remote_due(saturday, c, state(True, paris(10, 11))), "close")

    def test_no_idle_closing_in_the_window(self):
        self.assertIsNone(RL.remote_due(paris(5, 19, 59), cfg(WEEKDAYS), state(True, paris(5, 8))))

    def test_closed_by_hand_held_until_the_next_window(self):
        c = cfg(WEEKDAYS)
        key = RL.hold(paris(5, 10), c)
        self.assertEqual(key, "2026-10-05T08:00")
        self.assertIsNone(RL.remote_due(paris(5, 10, 1), c, state(False, paris(5, 10), key)))
        self.assertIsNone(RL.remote_due(paris(5, 19, 59), c, state(False, paris(5, 10), key)))
        self.assertEqual(RL.remote_due(paris(6, 8), c, state(False, paris(5, 10), key)), "open")
        night = cfg(NIGHT)   # past midnight: the same occurrence after 00:00
        key = RL.hold(paris(9, 23), night)
        self.assertEqual(key, "2026-10-09T22:00")
        self.assertIsNone(RL.remote_due(paris(10, 1), night, state(False, paris(9, 23), key)))
        self.assertIsNone(RL.hold(paris(9, 21), night))

    def test_end_of_window_back_to_the_idle_rule(self):
        c = cfg(WEEKDAYS)
        self.assertEqual(RL.remote_due(paris(5, 20), c, state(True, paris(5, 8))), "close")   # unused: at its end
        self.assertIsNone(RL.remote_due(paris(5, 20), c, state(True, paris(5, 19, 50))))   # in use: not cut
        self.assertIsNone(RL.remote_due(paris(5, 20, 19), c, state(True, paris(5, 19, 50))))
        self.assertEqual(RL.remote_due(paris(5, 20, 21), c, state(True, paris(5, 19, 50))), "close")
        self.assertIsNone(RL.remote_due(paris(5, 20, 1), c, state(False, paris(5, 8))))   # closed: no reopening after it

    def test_closes_at(self):
        act = paris(5, 9)
        self.assertEqual(RL.closes_at(paris(5, 10), cfg(WEEKDAYS), act.timestamp()), (paris(5, 20).timestamp(), "window"))
        self.assertEqual(RL.closes_at(paris(5, 21), cfg(WEEKDAYS, 60), act.timestamp()), (paris(5, 10).timestamp(), "idle"))
        self.assertEqual(RL.closes_at(paris(10, 1), cfg(NIGHT), act.timestamp())[0], paris(10, 2).timestamp())


if __name__ == "__main__":
    unittest.main()
