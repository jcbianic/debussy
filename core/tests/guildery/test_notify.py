"""Notify.open: the Director's channels wired from guildery.conf, the bot's env file and the secrets file (what bin/notify sourced), on a throwaway home."""
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = next((p for p in Path(__file__).resolve().parents if (p / "guildery.conf").is_file()), Path(__file__).resolve().parents[2])
sys.path.insert(0, str(ROOT / "core/src"))

from guildery.service import notify  # noqa: E402
from guildery.service.notify import Notify  # noqa: E402


class EnvFile(unittest.TestCase):
    def test_key_value_lines_with_export_and_one_pair_of_quotes(self):
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "bot.env"
            p.write_text('# comment\nDISCORD_BOT_TOKEN="abc.def"\nexport OTHER=\'x y\'\nPLAIN=1\nbroken line\n')
            self.assertEqual(notify._env_file(str(p)), {"DISCORD_BOT_TOKEN": "abc.def", "OTHER": "x y", "PLAIN": "1"})
            self.assertEqual(notify._env_file(str(Path(tmp) / "absent")), {})
            self.assertEqual(notify._env_file(""), {})


class Open(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.home = Path(tmp.name).resolve()

    def env(self, **kw):
        return {"GUILDERY_HOME": str(self.home), **kw}

    def test_the_bot_token_and_the_webhook_come_from_their_files(self):
        bot, secrets = self.home / "bot.env", self.home / "secrets.env"
        bot.write_text("DISCORD_BOT_TOKEN=tok\n")
        secrets.write_text("DISCORD_WEBHOOK_URL=https://hook.example/1\n")
        discord, push = Notify.open(ROOT, self.env(DISCORD_BOT_ENV=str(bot), SECRETS_FILE=str(secrets))).channels()
        self.assertEqual((discord._token, discord._webhook), ("tok", "https://hook.example/1"))
        self.assertTrue(discord._channel and discord._director)   # guildery.conf names the Director's channel and himself

    def test_without_files_the_environment_gives_the_webhook(self):
        discord, _ = Notify.open(ROOT, self.env(DISCORD_WEBHOOK_URL="https://hook.example/2", DISCORD_BOT_ENV="", SECRETS_FILE="")).channels()
        self.assertEqual((discord._token, discord._webhook), ("", "https://hook.example/2"))


if __name__ == "__main__":
    unittest.main()
