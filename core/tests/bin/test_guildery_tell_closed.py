"""`bin/guildery tell <run>` (the console's « Écrire à une session ») to a run whose identity is closed: code 3 and the closure
said, nothing queued (docs/operating/session-module.md slice 1, C10, § 10)."""
import io

from tests.guildery.test_sessions import Case  # first: it puts src/ on the path
from guildery.api.cli import guildery as cli  # noqa: E402


class TellClosed(Case):
    def test_c10_a_tell_to_a_closed_card_session_is_3_with_its_reason(self):
        s = self.svc.open("card-d1", "go")
        self.end(s, result="ok")
        self.put("memory/log/identities/closed/card-d1.json",
                 {"v": 1, "name": "card-d1", "role": "card-d1", "thread": "", "state": "closed", "created_at": "x", "created_by": "tick",
                  "charter": {}, "keys": [], "lineage": [], "closing": None,
                  "closed": {"at": "2026-11-03T12:00:00+01:00", "by": "tick", "reason": "delivered", "note": ""}})
        out, err = io.StringIO(), io.StringIO()
        code = cli.main(["tell", s.id, "--", "encore une chose"], home=self.home, environ={}, out=out, err=err, sessions=self.svc,
                        ancestors=lambda: [])
        self.assertEqual(code, 3, err.getvalue())
        self.assertIn("session fermée (delivered, 2026-11-03T12:00:00+01:00 par tick)", err.getvalue())
        self.assertFalse((self.home / "runtime/tell" / s.id).exists())
