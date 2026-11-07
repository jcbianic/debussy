"""bin/passwd: the console's login (runtime/console.auth), set without the v1.

Compatibility first: the vectors below are what `bin/console passwd` (the v1's `passwd()`, run on these inputs with its
`secrets.token_hex` fixed) wrote, byte for byte; the new code must read them as the console reads them, and write the same
bytes on the same inputs, so a login already set keeps working and either writer's file is the other's."""
import io
import json
import stat
import sys
import tempfile
import unittest
import unittest.mock
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

ROOT = next((p for p in Path(__file__).resolve().parents if (p / "guildery.conf").is_file()), Path(__file__).resolve().parents[2])
sys.path.insert(0, str(ROOT / "core/src"))

from guildery.api import access  # noqa: E402
from guildery.api.access import Rules, Session  # noqa: E402
from guildery.api.cli import passwd as cli  # noqa: E402
from guildery.domain import password  # noqa: E402
from guildery.repository.settings import Settings  # noqa: E402
from guildery.repository.state_store import StateStore  # noqa: E402
from guildery.service.console_login import ConsoleLogin  # noqa: E402

# bin/console passwd, user "director", password PW, salt and secret fixed: its file, exactly (no trailing newline).
PW = "correct horse battery staple"
SALT, SECRET = "00112233445566778899aabbccddeeff", "ab" * 32
V1_FILE = (b'{"user": "director", "salt": "00112233445566778899aabbccddeeff", '
           b'"hash": "9a49a53ee1c70e30541625d79dbdd33b6222e9cab9ec2fb88212c7e3cb4cec5e", '
           b'"secret": "abababababababababababababababababababababababababababababababab"}')
# bin/console's pw_hash("é-ünïcode pass", "ff" * 16): a password off ASCII (UTF-8, as the v1 encodes it).
V1_UNICODE = ("é-ünïcode pass", "ff" * 16, "384dfc26638fd6c5ca49051c913143c685731f32687252426579daad42953e11")


class Home(unittest.TestCase):
    def setUp(self):
        d = tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        self.home = Path(d.name)
        (self.home / "guildery.conf").write_text('CONSOLE2_PORT="3150"\n')
        self.state = StateStore(self.home)
        self.file = self.home / password.FILE

    def session(self, now=1_800_000_000.0):
        rules = Rules.from_state(Settings.load(self.home, {"HOME": str(self.home)}), self.state, self.home)
        return Session(rules, self.state, lambda: now)

    def tokens(self, *values):
        it = iter(values)
        return lambda n: next(it)


class Rule(unittest.TestCase):
    def test_the_v1_vectors_hash_alike(self):
        self.assertEqual(password.digest(PW, SALT), json.loads(V1_FILE)["hash"])
        self.assertEqual(password.digest(V1_UNICODE[0], V1_UNICODE[1]), V1_UNICODE[2])
        self.assertEqual(password.ROUNDS, 300_000)
        self.assertEqual(access.PBKDF2_ROUNDS, password.ROUNDS)

    def test_the_document_is_the_v1s_bytes(self):
        creds = password.credentials("director", PW, SALT, SECRET)
        self.assertEqual(password.document(creds).encode(), V1_FILE)
        self.assertEqual(list(creds), ["user", "salt", "hash", "secret"])

    def test_parse_reads_the_v1_file_and_refuses_the_rest(self):
        self.assertEqual(password.parse(V1_FILE.decode()), json.loads(V1_FILE))
        for bad in ("", "{not json", "[]", '"x"', '{"user": "d", "salt": "00", "hash": "x"}'):
            self.assertIsNone(password.parse(bad), bad)

    def test_identifier_and_password_rules_are_the_v1s(self):
        for ok in ("director", "a", "x_y-z", "é", "a" * 32):
            self.assertIsNone(password.user_refusal(ok), ok)
        for bad in ("", "a" * 33, "a b", "a.b", "a/b", "dir\n"):
            self.assertEqual(password.user_refusal(bad), "Identifiant : lettres, chiffres, _ ou -.", bad)
        self.assertEqual(password.password_refusal("1234567"), "8 caractères au moins.")
        self.assertIsNone(password.password_refusal("12345678"))


class Service(Home):
    def test_set_writes_the_v1s_bytes_mode_0600(self):
        ConsoleLogin.open(self.home, token=self.tokens(SALT, SECRET)).set("director", PW)
        self.assertEqual(self.file.read_bytes(), V1_FILE)
        self.assertEqual(stat.S_IMODE(self.file.stat().st_mode), 0o600)
        self.assertEqual([p.name for p in self.file.parent.iterdir()], ["console.auth"])   # no .part left

    def test_a_v1_file_logs_in_through_the_console_v2(self):
        self.file.parent.mkdir()
        self.file.write_bytes(V1_FILE)
        self.assertEqual(ConsoleLogin.open(self.home).user(), "director")
        s = self.session()
        self.assertEqual(s.login("director", PW, "127.0.0.1"), ("ok", 0))
        self.assertEqual(s.login("director", "wrong password", "127.0.0.1"), ("failed", 0))

    def test_what_it_writes_logs_in_through_the_console_v2(self):
        ConsoleLogin.open(self.home).set("boss", "un autre mot de passe")
        s = self.session()
        self.assertEqual(s.login("boss", "un autre mot de passe", "127.0.0.1"), ("ok", 0))
        self.assertEqual(s.login("director", "un autre mot de passe", "127.0.0.1"), ("failed", 0))

    def test_a_new_password_rotates_the_salt_and_the_secret(self):
        login = ConsoleLogin.open(self.home)
        login.set("director", PW)
        cookie = self.session().cookie()
        first = json.loads(self.file.read_text())
        login.set("director", PW)
        second = json.loads(self.file.read_text())
        self.assertNotEqual(first["salt"], second["salt"])
        self.assertNotEqual(first["secret"], second["secret"])
        self.assertEqual((len(second["salt"]), len(second["secret"])), (32, 64))
        self.assertFalse(self.session().valid(cookie))   # every device logged out

    def test_set_refuses_what_the_rules_refuse_and_writes_nothing(self):
        login = ConsoleLogin.open(self.home)
        for user, pw in (("a b", PW), ("director", "short")):
            with self.assertRaises(ValueError):
                login.set(user, pw)
        self.assertFalse(self.file.exists())
        self.assertIsNone(login.user())


class Cli(Home):
    def run_cli(self, argv=(), answers=("",), secrets_=(PW, PW), token=None):
        asked, hidden = iter(answers), iter(secrets_)
        login = ConsoleLogin.open(self.home, token=token) if token else None
        out, err = io.StringIO(), io.StringIO()
        with redirect_stdout(out), redirect_stderr(err):
            code = cli.main(list(argv), home=self.home, login=login,
                            ask=lambda prompt: next(asked), hidden=lambda prompt: next(hidden))
        return code, out.getvalue(), err.getvalue()

    def test_the_default_identifier_and_the_v1s_file(self):
        code, out, err = self.run_cli(token=self.tokens(SALT, SECRET))
        self.assertEqual((code, err), (0, ""))
        self.assertEqual(out, "Login enregistré pour « director ». Les appareils déjà connectés doivent se reconnecter.\n")
        self.assertEqual(self.file.read_bytes(), V1_FILE)
        self.assertNotIn(PW, out + err)

    def test_refusals_exit_1_and_write_nothing(self):
        for answers, hidden, message in (((" a b ",), (PW, PW), "Identifiant : lettres, chiffres, _ ou -."),
                                         (("director",), ("short", "short"), "8 caractères au moins."),
                                         (("director",), (PW, PW + "!"), "Les deux saisies diffèrent.")):
            code, out, err = self.run_cli(answers=answers, secrets_=hidden)
            self.assertEqual((code, out, err.strip()), (1, "", message))
            self.assertFalse(self.file.exists())

    def test_no_password_on_the_command_line(self):
        code, out, err = self.run_cli(argv=[PW])
        self.assertEqual((code, out), (2, ""))
        self.assertIn("usage: passwd", err)
        self.assertNotIn(PW, err)
        self.assertFalse(self.file.exists())

    def test_end_of_input_gives_up(self):
        def eof(prompt):
            raise EOFError
        err = io.StringIO()
        with redirect_stderr(err), redirect_stdout(io.StringIO()):
            code = cli.main([], home=self.home, ask=eof, hidden=eof)
        self.assertEqual(code, 1)
        self.assertFalse(self.file.exists())

    def test_the_launcher_is_a_pyrun_one(self):
        self.assertEqual((ROOT / "bin/passwd").read_text(),
                         '#!/usr/bin/env bash\nexec "$(dirname "$(readlink -f "$0")")/lib/pyrun" passwd "$@"\n')


if __name__ == "__main__":
    unittest.main()
