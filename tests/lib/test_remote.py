"""bin/lib/remote.py: the remote access's pure rule and the session's duration (proposal 2026-10-31-d11)."""
import unittest

import tests.support  # noqa: F401  (bin/lib on sys.path)
import remote as RL

NOW = 1_800_000_000
H6 = 6 * 3600


class Verdict(unittest.TestCase):
    def test_a_local_client_is_never_refused_here(self):
        for device in (True, False):
            for cut in (True, False):
                self.assertEqual(RL.verdict(False, device, cut), "")

    def test_an_authorised_device_gets_in_at_any_hour_unless_cut(self):
        self.assertEqual(RL.verdict(True, True, False), "")
        self.assertEqual(RL.verdict(True, True, True), "closed")

    def test_an_unknown_device_is_refused_whether_cut_or_not(self):
        self.assertEqual(RL.verdict(True, False, False), "unknown")
        self.assertEqual(RL.verdict(True, False, True), "unknown")


class SessionHours(unittest.TestCase):
    def test_a_whole_number_of_hours(self):
        self.assertEqual(RL.session_hours("6"), 6)
        self.assertEqual(RL.session_hours(" 12 "), 12)
        self.assertEqual(RL.session_hours("1"), 1)

    def test_anything_else_is_the_default(self):
        for raw in ("", "0", "-3", "1.5", "6h", "٣", None, 6):
            self.assertEqual(RL.session_hours(raw), RL.SESSION_H, raw)
        self.assertEqual(RL.SESSION_H, 6)


class SessionLive(unittest.TestCase):
    def test_a_session_signed_now_lives_its_hours_then_ends(self):
        exp = NOW + H6
        self.assertTrue(RL.session_live(exp, NOW, H6))
        self.assertTrue(RL.session_live(exp, exp - 1, H6))
        self.assertFalse(RL.session_live(exp, exp, H6))
        self.assertFalse(RL.session_live(exp, exp + 3600, H6))

    def test_a_cookie_signed_for_longer_is_refused(self):
        # The 90 days every cookie got before this proposal: refused from the landing on, one login and it is 6 h.
        self.assertFalse(RL.session_live(NOW + 90 * 86400, NOW, H6))
        self.assertFalse(RL.session_live(NOW + H6 + 1, NOW, H6))
        self.assertTrue(RL.session_live(NOW + H6 + 1, NOW + 1, H6))   # issued a second ago: in force


if __name__ == "__main__":
    unittest.main()
