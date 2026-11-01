"""bin/lib/remote.py: the remote access's pure rule, the session's duration (proposal 2026-10-31-d11) and the login's cap (2026-11-01-d7)."""
import threading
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


class LoginWait(unittest.TestCase):
    def test_four_failures_in_the_window_still_let_the_address_try(self):
        self.assertEqual(RL.login_wait([], NOW), 0)
        self.assertEqual(RL.login_wait([NOW - 800, NOW - 600, NOW - 10, NOW], NOW), 0)

    def test_the_fifth_locks_until_the_oldest_leaves_the_window(self):
        tries = [NOW - 600, NOW - 400, NOW - 200, NOW - 100, NOW]
        self.assertEqual(RL.login_wait(tries, NOW), 300)
        self.assertEqual(RL.login_wait(tries, NOW + 299.5), 1)   # never 0 while locked
        self.assertEqual(RL.login_wait(tries, NOW + 300), 0)     # the oldest out: one more try
        self.assertEqual(RL.login_wait([NOW] * 5, NOW), RL.LOGIN_WINDOW_S)
        self.assertEqual((RL.LOGIN_FAILS, RL.LOGIN_WINDOW_S), (5, 900))

    def test_tries_outside_the_window_or_ahead_do_not_count(self):
        self.assertEqual(RL.login_wait([NOW - 900] * 4 + [NOW], NOW), 0)
        self.assertEqual(RL.login_wait([NOW + 5] * 5, NOW), 0)


class LoginTries(unittest.TestCase):
    def test_counted_per_address_and_cleared_by_a_login_ok(self):
        t = RL.LoginTries()
        for i in range(5):
            self.assertEqual(t.wait("10.8.0.2", NOW + i), 0)
            t.add("10.8.0.2", NOW + i)
        self.assertEqual(t.wait("10.8.0.2", NOW + 4), 896)
        self.assertEqual(t.wait("192.168.1.10", NOW + 4), 0)   # another address, LAN or not, is not held
        t.clear("10.8.0.2")
        self.assertEqual(t.wait("10.8.0.2", NOW + 4), 0)

    def test_parallel_tries_are_all_counted(self):
        t = RL.LoginTries()
        threads = [threading.Thread(target=t.add, args=("10.8.0.2", NOW)) for _ in range(50)]
        for th in threads:
            th.start()
        for th in threads:
            th.join()
        self.assertEqual(len(t._tries["10.8.0.2"]), 50)

    def test_addresses_done_trying_are_forgotten(self):
        t = RL.LoginTries()
        t.add("a", NOW)
        t.add("b", NOW + 901)
        self.assertEqual(set(t._tries), {"b"})
        self.assertEqual(t.wait("b", NOW + 1802), 0)
        self.assertEqual(t._tries, {})


if __name__ == "__main__":
    unittest.main()
