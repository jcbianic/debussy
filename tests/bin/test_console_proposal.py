"""bin/console /api/proposal (proposal 2026-10-08-d21): every answer on an
improvement card (Go, Pas maintenant, Fermer, Recadrer) is posted in the card's
own conversation, never the governor's main one; only a reframe goes to AIOps."""
import json
from datetime import date
import unittest
from unittest import mock

from tests.support import load_script, tmp_home, ice

CONSOLE = load_script("console")
PID = "2026-10-08-d99"


@ice
class ProposalThread(unittest.TestCase):
    def setUp(self):
        self.home = home = tmp_home(self)
        for g, v in (("HOME", home), ("INBOX", home / "bridge/inbox"), ("OUTBOX", home / "bridge/outbox"),
                     ("LOG", home / "memory/log"), ("RUNTIME", home / "runtime"),
                     ("THEMES", home / "operating/improvement-themes.json"), ("wake", lambda: None)):
            p = mock.patch.object(CONSOLE, g, v)
            p.start()
            self.addCleanup(p.stop)
        p = mock.patch.object(CONSOLE.STATE, "bump", lambda: None)
        p.start()
        self.addCleanup(p.stop)
        (home / "memory/log/proposals").mkdir(parents=True)
        (home / f"memory/log/proposals/{PID}.json").write_text(json.dumps(
            {"framed_at": date.today().isoformat(), "source": "director",
             "proposals": [{"id": PID, "title": "Une carte", "files": ["bin/console"]}]}))

    def answer(self, answer: str, **d) -> dict:
        CONSOLE.act("/api/proposal", {"id": PID, "answer": answer, "note": "n"} | d)
        [m] = [m for m in CONSOLE.messages() if m.get("proposal") == PID]
        for f in (self.home / "bridge/inbox").glob("*.md"):
            f.unlink()
        return m

    def test_every_answer_in_the_card_thread(self):
        for answer in ("go", "later", "close", "reframe"):
            with self.subTest(answer=answer):
                m = self.answer(answer)
                self.assertEqual((m["thread"], m["channel"]), (f"proposal-{PID}", "console"))
                self.assertEqual(m["to"], "ops" if answer == "reframe" else "governor")

    def test_page_thread_kept_only_if_the_cards(self):
        self.assertEqual(self.answer("go", thread=f"proposal-{PID}-20261008-182900")["thread"],
                         f"proposal-{PID}-20261008-182900")
        for th in ("dept-governor", f"proposal-{PID}-x", "proposal-2026-10-08-d1", f"proposal-{PID}\nto: ops"):
            with self.subTest(thread=th):
                self.assertEqual(self.answer("later", thread=th)["thread"], f"proposal-{PID}")


if __name__ == "__main__":
    unittest.main()
