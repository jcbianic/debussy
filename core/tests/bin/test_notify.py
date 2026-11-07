"""bin/notify (a launcher of guildery.api.cli.notify) in a throwaway tree: `curl` and `bin/push` are stand-ins that keep
what they were given, nothing leaves the machine. Discord off or on, the bot, the webhook, the log line, the push."""
import json
import os
import shutil
import subprocess
import unittest

from tests.support import ROOT, tmp_home


class Notify(unittest.TestCase):
    def setUp(self):
        self.home = h = tmp_home(self)
        (h / "bin/lib").mkdir(parents=True)
        for lib in ("pyrun", "python312"):
            shutil.copy(ROOT / "bin/lib" / lib, h / "bin/lib" / lib)
        shutil.copy(ROOT / "bin/notify", h / "bin/notify")
        shutil.copy(ROOT / "core/.python-version", h / ".python-version")
        shutil.copy(ROOT / "guildery.conf", h / "guildery.conf")
        (h / "src").symlink_to(ROOT / "core/src")
        (h / "bin/push").write_text('#!/bin/sh\ncat >> "$GUILDERY_HOME/push.in"\n')
        stubs = h / "stubs"
        stubs.mkdir()
        (stubs / "curl").write_text('#!/bin/sh\nprintf "%s\\n" "$*" >> "$GUILDERY_HOME/curl.args"\ncat >> "$GUILDERY_HOME/curl.body"\n'
                                    '[ ! -f "$GUILDERY_HOME/curl.fail" ] || exit 22\n')
        for p in (h / "bin/notify", h / "bin/push", stubs / "curl"):
            p.chmod(0o755)
        (h / "bot.env").write_text("DISCORD_BOT_TOKEN=tok123\n")
        (h / "secrets.env").write_text('DISCORD_WEBHOOK_URL="https://hook.example/w"\n')
        self.env = {k: v for k, v in os.environ.items() if k not in ("GUILDERY_INSTANCE_CONF", "DISCORD_BOT_TOKEN", "MODULES_OFF")} | {
            "GUILDERY_HOME": str(h), "PATH": f"{stubs}:{os.environ['PATH']}", "SECRETS_FILE": str(h / "secrets.env"),
            "DISCORD_BOT_ENV": str(h / "bot.env"), "GUILDERY_CACHE": str(h / "absent/cache")}

    def notify(self, *args, stdin=None):
        return subprocess.run([str(self.home / "bin/notify"), *args], env=self.env, input=stdin, capture_output=True, text=True)

    def calls(self):
        f = self.home / "curl.args"
        return f.read_text().splitlines() if f.exists() else []

    def log(self):
        f = self.home / "runtime/logs/notify.log"
        return f.read_text() if f.exists() else ""

    def test_a_message_is_posted_as_the_bot_to_the_channel_and_pushed(self):
        r = self.notify("Bonjour")
        self.assertEqual(r.returncode, 0, r.stderr)
        (call,) = self.calls()
        self.assertIn("Authorization: Bot tok123", call)
        self.assertIn("https://discord.com/api/v10/channels/1552763761914544189/messages", call)
        body = json.loads((self.home / "curl.body").read_text())
        self.assertEqual(body["content"], "<@1551205007452413963> Bonjour")
        self.assertEqual(body["allowed_mentions"], {"parse": [], "users": ["1551205007452413963"]})
        self.assertEqual((self.home / "push.in").read_text(), "Bonjour")

    def test_a_message_comes_from_stdin_with_its_frontmatter_read(self):
        r = self.notify(stdin="---\nreply_to: 42\nping: false\n---\nLa réponse\n")
        self.assertEqual(r.returncode, 0, r.stderr)
        body = json.loads((self.home / "curl.body").read_text())
        self.assertEqual(body["content"], "La réponse")
        self.assertEqual(body["message_reference"], {"message_id": "42", "fail_if_not_exists": False})
        self.assertEqual(body["allowed_mentions"], {"parse": []})
        self.assertIn("reply_to: 42", (self.home / "push.in").read_text())   # bin/push reads the same message and decides itself

    def test_discord_off_only_logs_but_still_pushes(self):
        (self.home / "operating/DISCORD_OFF").write_text("")
        self.assertEqual(self.notify("Chut").returncode, 0)
        self.assertEqual(self.calls(), [])
        self.assertIn("[notify:discord-off] <@1551205007452413963> Chut", self.log())
        self.assertEqual((self.home / "push.in").read_text(), "Chut")

    def test_a_discord_module_switched_off_only_logs(self):
        self.env["MODULES_OFF"] = "verify discord"
        self.assertEqual(self.notify("Chut").returncode, 0)
        self.assertEqual(self.calls(), [])
        self.assertIn("[notify:discord-off]", self.log())

    def test_a_failed_bot_post_falls_back_to_the_webhook_and_a_failed_webhook_is_an_error(self):
        self.env["DISCORD_BOT_ENV"] = str(self.home / "absent.env")   # no token: the webhook straight away
        self.assertEqual(self.notify("Via hook").returncode, 0)
        self.assertEqual(len(self.calls()), 1)
        self.assertIn("https://hook.example/w", self.calls()[0])
        self.assertEqual(json.loads((self.home / "curl.body").read_text())["username"], "The Guildery")
        (self.home / "curl.fail").write_text("")
        self.assertNotEqual(self.notify("Perdu").returncode, 0)

    def test_no_webhook_no_token_is_a_log_line_and_success(self):
        self.env["DISCORD_BOT_ENV"] = str(self.home / "absent.env")
        self.env["SECRETS_FILE"] = str(self.home / "absent2.env")
        self.assertEqual(self.notify("Seul").returncode, 0)
        self.assertEqual(self.calls(), [])
        self.assertIn("[notify:undelivered]", self.log())


if __name__ == "__main__":
    unittest.main()
