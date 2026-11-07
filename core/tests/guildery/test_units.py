"""Units: svc's verbs and exit codes over a FakeHost and a fake service manager's `run`, no process."""
import sys
import unittest
from pathlib import Path

ROOT = next((p for p in Path(__file__).resolve().parents if (p / "guildery.conf").is_file()), Path(__file__).resolve().parents[2])
sys.path.insert(0, str(ROOT / "core/src"))

from guildery.service.units import Units  # noqa: E402


class Manager:
    """What systemctl / launchctl answer (`run`), and what was asked of them."""

    def __init__(self, code=0, out=""):
        self.code, self.out, self.argvs = code, out, []

    def run(self, argv):
        self.argvs.append(argv)
        return self.code, self.out


def units(platform, code=0, out="", quiet=False):
    m = Manager(code, out)
    u = Units(platform, run=m.run, uid=501)
    u.quiet = quiet
    return u, m


class Linux(unittest.TestCase):
    def test_restart_is_one_call_and_its_exit_code(self):
        u, m = units("linux", code=5)
        self.assertEqual(u.restart("guildery-gateway"), 5)
        self.assertEqual(m.argvs, [["systemctl", "--user", "restart", "guildery-gateway"]])

    def test_start_does_not_block(self):
        u, m = units("linux")
        self.assertEqual(u.start("guildery-tick.service"), 0)
        self.assertEqual(m.argvs, [["systemctl", "--user", "start", "--no-block", "guildery-tick.service"]])

    def test_state_is_systemctls_word_and_code(self):
        u, m = units("linux", code=3, out="activating\n")
        a = u.state("guildery-compact@production.service")
        self.assertEqual((a.state, a.code), ("activating", 3))
        u, m = units("linux", quiet=True)
        u.state("guildery-responder")
        self.assertEqual(m.argvs, [["systemctl", "--user", "is-active", "--quiet", "guildery-responder"]])


class Darwin(unittest.TestCase):
    def test_start_and_restart_kickstart_the_agent_with_its_code(self):
        u, m = units("darwin")
        self.assertEqual(u.start("guildery-tick.service"), 0)
        self.assertEqual(m.argvs, [["launchctl", "kickstart", "gui/501/app.guildery.tick"]])
        u, m = units("darwin", code=113)
        self.assertEqual(u.restart("guildery-gateway"), 113)
        self.assertEqual(m.argvs, [["launchctl", "kickstart", "-k", "gui/501/app.guildery.gateway"]])

    def test_state_follows_the_agent_and_a_templated_unit_is_never_started(self):
        u, _ = units("darwin", out="gui/501/app.guildery.responder = {\n\tstate = running\n}")
        a = u.state("guildery-responder")
        self.assertEqual((a.state, a.code), ("active", 0))
        u, _ = units("darwin", code=113)
        a = u.state("guildery-responder")
        self.assertEqual((a.state, a.code), ("inactive", 3))
        u, m = units("darwin")
        self.assertEqual(u.start("guildery-compact@production.service"), 1)   # no agent: nothing ran, a failure
        self.assertEqual(m.argvs, [])


if __name__ == "__main__":
    unittest.main()
