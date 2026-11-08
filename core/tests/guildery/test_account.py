"""domain/account + service/account: the Claude Code account as `claude auth status --json` says it, never more than four fields, masked emails."""
import json
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(next((p for p in Path(__file__).resolve().parents if (p / "guildery.conf").is_file()), Path(__file__).resolve().parents[2]) / "core/src"))
from guildery.domain import account as rules  # noqa: E402
from guildery.repository.command import Answer  # noqa: E402
from guildery.service.account import Accounts  # noqa: E402

FULL = {"loggedIn": True, "authMethod": "claude.ai", "orgId": "08cdadef", "orgName": "j@x.org's Organization", "email": "jean.dupont@x.org",
        "subscriptionType": "max", "token": "SECRET", "configDirectory": "/home/x/.claude"}


class ParseTest(unittest.TestCase):
    def test_four_fields_and_nothing_else(self):
        a = rules.parse_status(0, json.dumps(FULL))
        self.assertEqual(a, rules.Account(known=True, logged_in=True, email="jean.dupont@x.org", organization="j@x.org's Organization", subscription="max"))
        self.assertNotIn("SECRET", repr(a))

    def test_logged_out_is_an_answer_whatever_the_exit_code(self):
        self.assertEqual(rules.parse_status(1, '{"loggedIn": false, "email": null}'), rules.Account(known=True, logged_in=False))

    def test_values_are_trimmed_and_cut(self):
        a = rules.parse_status(0, json.dumps({"loggedIn": True, "email": "  " + "a" * 300 + "  ", "orgName": " ", "subscriptionType": "s" * 80, "x": 1}))
        self.assertEqual((len(a.email), a.organization, len(a.subscription)), (200, None, 40))
        self.assertIsNone(rules.parse_status(0, '{"loggedIn": true, "email": 12}').email)

    def test_an_unknown_account_carries_no_cli_output(self):
        for code, out, reason in ((1, "token=SECRET", rules.UNAVAILABLE), (127, "", rules.UNAVAILABLE), (124, "", rules.UNAVAILABLE),
                                  (0, "pas du json SECRET", rules.UNREADABLE), (0, '{"x": 1}', rules.UNREADABLE), (0, "", rules.UNREADABLE),
                                  (0, "[1]", rules.UNREADABLE)):
            with self.subTest(code=code, out=out):
                a = rules.parse_status(code, out)
                self.assertEqual((a.known, a.reason), (False, reason))
                self.assertNotIn("SECRET", repr(a))

    def test_masking(self):
        self.assertEqual(rules.mask_email("jc.bianic@gmail.com"), "j***@gmail.com")
        self.assertEqual(rules.mask_email("Organisation de a.b@c.d.fr et x@y.io"), "Organisation de a***@c.d.fr et x***@y.io")
        self.assertEqual(rules.mask_email("pas d'email"), "pas d'email")
        a = rules.masked(rules.parse_status(0, json.dumps(FULL)))
        self.assertEqual((a.email, a.organization), ("j***@x.org", "j***@x.org's Organization"))
        self.assertEqual(rules.masked(rules.Account(known=True, logged_in=False)), rules.Account(known=True, logged_in=False))


class Clock:
    def __init__(self):
        self.t = 0.0

    def __call__(self):
        return self.t


class AccountsTest(unittest.TestCase):
    def setUp(self):
        self.calls, self.answer, self.clock = [], Answer(0, json.dumps(FULL)), Clock()
        self.accounts = Accounts(lambda argv: self.calls.append(argv) or self.answer, self.clock)

    def test_status_only_never_login_or_logout(self):
        self.accounts.read()
        self.assertEqual(self.calls, [["claude", "auth", "status", "--json"]])

    def test_emails_are_masked_unless_revealed(self):
        self.assertEqual(self.accounts.read().email, "j***@x.org")
        self.assertEqual(self.accounts.read(reveal_email=True).email, "jean.dupont@x.org")
        self.assertEqual(len(self.calls), 1)   # one reading serves both: the cache holds the account, not its masking

    def test_the_answer_is_kept_for_a_minute(self):
        self.accounts.read()
        self.clock.t = 59.9
        self.accounts.read()
        self.assertEqual(len(self.calls), 1)
        self.clock.t = 60.0
        self.accounts.read()
        self.assertEqual(len(self.calls), 2)

    def test_a_cli_that_cannot_answer_is_unknown(self):
        self.answer = Answer(127)
        a = self.accounts.read()
        self.assertEqual((a.known, a.reason), (False, rules.UNAVAILABLE))


if __name__ == "__main__":
    unittest.main()
