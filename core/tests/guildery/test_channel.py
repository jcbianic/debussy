"""Channel adapters: Discord (what bin/notify posts), the journal alone, the fake."""
import sys
import tempfile
import unittest
from datetime import datetime
from pathlib import Path

ROOT = next((p for p in Path(__file__).resolve().parents if (p / "guildery.conf").is_file()), Path(__file__).resolve().parents[2])
sys.path.insert(0, str(ROOT / "core/src"))

from guildery.repository.channel import Discord, LogOnly, WebPush  # noqa: E402
from guildery.repository.channel_fake import FakeChannel  # noqa: E402
from guildery.repository.state_store import PARIS  # noqa: E402

CLOCK = lambda: datetime(2026, 11, 3, 13, 0, 0, tzinfo=PARIS)  # noqa: E731


class Case(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.dir = Path(tmp.name)
        self.log = self.dir / "runtime/logs/notify.log"
        self.calls, self.failures = [], []

    def http(self, url, headers, body):
        self.calls.append((url, headers, body))
        if self.failures:
            raise OSError(self.failures.pop(0))

    def discord(self, **kw):
        base = dict(log=self.log, off=self.dir / "DISCORD_OFF", bot_token="tok", channel="111", director="999", webhook="https://hook", http=self.http, clock=CLOCK)
        return Discord(**(base | kw))

    def logged(self):
        return self.log.read_text().splitlines() if self.log.exists() else []


class DiscordPost(Case):
    def test_a_message_is_posted_as_the_bot_and_mentions_the_director(self):
        self.assertTrue(self.discord().send("Bonjour\n"))
        [(url, headers, body)] = self.calls
        self.assertEqual(url, "https://discord.com/api/v10/channels/111/messages")
        self.assertEqual(headers, {"Authorization": "Bot tok"})
        self.assertEqual(body, {"content": "<@999> Bonjour", "allowed_mentions": {"parse": [], "users": ["999"]}})
        self.assertEqual(self.logged(), [])

    def test_the_frontmatter_is_metadata_and_a_reply_threads_without_a_leading_mention(self):
        raw = "---\nreply_to: '1234567'\nchat_id: 222\nmodel: claude-opus-5-5\neffort: high\ncontext: 25\nthread: x\n---\nLa réponse\n"
        self.discord().send(raw)
        [(url, _, body)] = self.calls
        self.assertTrue(url.endswith("/channels/222/messages"))
        self.assertEqual(body, {"content": "La réponse\n-# claude-opus-5-5 · effort high · contexte 25 %",
                                "allowed_mentions": {"parse": [], "users": ["999"], "replied_user": True},
                                "message_reference": {"message_id": "1234567", "fail_if_not_exists": False}})

    def test_ping_false_mentions_no_one(self):
        self.discord().send("---\nping: false\n---\nchut")
        self.assertEqual(self.calls[0][2], {"content": "chut", "allowed_mentions": {"parse": []}})

    def test_a_text_without_a_frontmatter_is_the_message_and_is_cut_at_1850(self):
        self.discord(director="").send("x" * 3000)
        self.assertEqual(self.calls[0][2]["content"], "x" * 1850)

    def test_the_webhook_takes_over_when_the_bot_fails(self):
        self.failures = ["boom"]
        self.assertTrue(self.discord().send("a"))
        self.assertEqual([c[0] for c in self.calls], ["https://discord.com/api/v10/channels/111/messages", "https://hook"])
        self.assertEqual(self.calls[1][2]["username"], "The Guildery")
        self.assertEqual(self.logged(), ["2026-11-03T13:00:00+01:00 [notify] bot post failed, trying the webhook"])

    def test_a_failing_webhook_is_a_failure(self):
        self.failures = ["a", "b"]
        self.assertFalse(self.discord().send("a"))

    def test_nothing_to_post_to_is_logged_and_counts_as_delivered(self):
        self.assertTrue(self.discord(bot_token="", webhook="").send("coucou"))
        self.assertEqual((self.calls, self.logged()), ([], ["2026-11-03T13:00:00+01:00 [notify:undelivered] <@999> coucou"]))


class DiscordOff(Case):
    def test_the_flag_file_only_logs(self):
        (self.dir / "DISCORD_OFF").write_text("x")
        self.assertTrue(self.discord().send("a" * 300))
        self.assertEqual(self.calls, [])
        self.assertEqual(self.logged(), ["2026-11-03T13:00:00+01:00 [notify:discord-off] <@999> " + "a" * 193])

    def test_the_module_off_is_the_same(self):
        self.assertTrue(self.discord(modules_off=("verify", "discord")).send("a"))
        self.assertEqual(self.calls, [])
        self.assertIn("[notify:discord-off]", self.logged()[0])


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
