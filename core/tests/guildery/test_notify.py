"""Notify.open: the Director's channels wired from guildery.conf (the push script of the code's tree, the notify log of the state's)."""
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = next((p for p in Path(__file__).resolve().parents if (p / "guildery.conf").is_file()), Path(__file__).resolve().parents[2])
sys.path.insert(0, str(ROOT / "core/src"))

from guildery.repository.channel_fake import FakeChannel  # noqa: E402
from guildery.service.notify import Notify  # noqa: E402


class Open(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.home = Path(tmp.name).resolve()

    def test_the_log_is_the_states_and_the_push_the_codes(self):
        n = Notify.open(ROOT, {"GUILDERY_HOME": str(self.home)})
        self.assertEqual(n._push._script, str(ROOT / "bin/push"))
        self.assertTrue(n._log.send("x"))   # the log alone: the push script is not run from a test
        self.assertIn("[notify:journal] x", (self.home / "runtime/logs/notify.log").read_text())


class Send(unittest.TestCase):
    def test_a_message_goes_to_the_push_and_the_log(self):
        log, push = FakeChannel(), FakeChannel()
        n = Notify(log, push)
        self.assertTrue(n.send("a"))
        self.assertEqual((log.sent, push.sent, n.push), (["a"], ["a"], push))


if __name__ == "__main__":
    unittest.main()
