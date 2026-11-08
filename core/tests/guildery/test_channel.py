"""Channel adapters: the journal alone, the Web Push script, the fake."""
import sys
import tempfile
import unittest
from datetime import datetime
from pathlib import Path

ROOT = next((p for p in Path(__file__).resolve().parents if (p / "guildery.conf").is_file()), Path(__file__).resolve().parents[2])
sys.path.insert(0, str(ROOT / "core/src"))

from guildery.repository.channel import LogOnly, WebPush  # noqa: E402
from guildery.repository.channel_fake import FakeChannel  # noqa: E402
from guildery.repository.state_store import PARIS  # noqa: E402

CLOCK = lambda: datetime(2026, 11, 3, 13, 0, 0, tzinfo=PARIS)  # noqa: E731


class Case(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.dir = Path(tmp.name)
        self.log = self.dir / "runtime/logs/notify.log"

    def logged(self):
        return self.log.read_text().splitlines() if self.log.exists() else []


class Others(Case):
    def test_the_journal_alone_keeps_the_text_of_the_message(self):
        self.assertTrue(LogOnly(self.log, CLOCK).send("---\nfrom: x\n---\nle texte\n"))
        self.assertEqual(self.logged(), ["2026-11-03T13:00:00+01:00 [notify:journal] le texte"])

    def test_the_fake_keeps_what_it_is_given_or_refuses(self):
        c = FakeChannel()
        self.assertTrue(c.send("a"))
        c.fail = True
        self.assertFalse(c.send("b"))
        self.assertEqual(c.sent, ["a"])


class WebPushScript(Case):
    def test_the_message_goes_to_the_script_as_it_is_and_a_failure_never_blocks(self):
        seen = []
        self.assertTrue(WebPush("/x/bin/push", lambda cmd, text: seen.append((cmd, text))).send("---\nping: false\n---\nhi\n"))
        self.assertEqual(seen, [(["/x/bin/push"], "---\nping: false\n---\nhi\n")])

        def boom(cmd, text):
            raise OSError("no script")
        self.assertTrue(WebPush("/x/bin/push", boom).send("hi"))


if __name__ == "__main__":
    unittest.main()
