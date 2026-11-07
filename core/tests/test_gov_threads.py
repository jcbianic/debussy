"""The way back to the governor (chantier 3 of AIR, Director 2026-10-08): a
department head's answer in its permanent thread gov-<id>, or a reply addressed
to the governor in another thread, is copied once to runtime/mailboxes/governor
by bin/tick step 2b, so it wakes the governor's ops run like any agent mail;
any other department reply wakes no one.

A real `tick --followup` in a throwaway home with PAUSE set: it runs steps 1 to
2b and stops at 3, before any spawn. bin/tick runs from a copy beside stubs of
bin/observe and bin/verify (background jobs that would outlive the test)."""
import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

from tests.support import ROOT, tmp_home


def reply(frm: str, thread: str, body: str, **extra: str) -> str:
    head = "".join(f"{k}: {v}\n" for k, v in extra.items())
    return f"---\nfrom: {frm}\nthread: {thread}\nchannel: console\n{head}---\n{body}\n"


class RelayToGovernor(unittest.TestCase):
    def setUp(self):
        self.home = h = tmp_home(self)
        (h / "departments/roster.json").write_text(
            '{"departments": [{"id": "governor"}, {"id": "security"}, {"id": "product"}, {"id": "qa"}]}\n')
        (h / "operating/PAUSE").write_text("test: stop at step 3\n")
        self.bin = Path(tempfile.mkdtemp(prefix="guildery-relay-bin-"))
        self.addCleanup(shutil.rmtree, self.bin, True)
        (self.bin / "bin").mkdir()
        shutil.copy2(ROOT / "bin/tick", self.bin / "bin/tick")
        (self.bin / "guildery.conf").symlink_to(ROOT / "guildery.conf")
        for name in ("guildery", "conversation", "lib"):   # lib: bin/lib/pyrun, which runs the ported steps of the tick
            (self.bin / "bin" / name).symlink_to(ROOT / "bin" / name)
        for name in ("observe", "verify"):
            (self.bin / "bin" / name).write_text("#!/bin/sh\nexit 0\n")
            (self.bin / "bin" / name).chmod(0o755)
        stubs = self.bin / "stubs"
        stubs.mkdir()
        for name in ("gh", "curl", "systemctl"):
            (stubs / name).write_text("#!/bin/sh\nexit 1\n")
            (stubs / name).chmod(0o755)
        self.env = {k: v for k, v in os.environ.items() if k not in ("TICK_DRY_RUN", "MODULES_OFF", "GUILDERY_SESSION_ID")}
        self.env.update(GUILDERY_HOME=str(h), PATH=f"{stubs}:{os.environ['PATH']}",
                        GUILDERY_CACHE=str(h / "absent/cache"), SECRETS_FILE=str(h / "absent.env"),
                        INKLYNE_DIR=str(h / "absent/inklyne"))
        self.outbox, self.mail = h / "bridge/outbox", h / "runtime/mailboxes/governor"

    def tick(self):
        r = subprocess.run([str(self.bin / "bin/tick"), "--followup"], env=self.env,
                           capture_output=True, text=True, timeout=120)
        self.assertEqual(r.returncode, 0, r.stderr)

    def relayed(self) -> dict[str, str]:
        """The governor's new mail: the relayed reply's name → the mail's text."""
        out = {}
        for p in self.mail.glob("*.md"):
            name = p.name.split("-answer-", 1)[1]
            self.assertNotIn(name, out, "relayed twice")
            out[name] = p.read_text()
        return out

    def test_answers_reach_the_governor_once_others_wake_no_one(self):
        (self.outbox / "sec.md").write_text(reply("security", "gov-security", "OK pour improve-x : rien de sensible.",
                                                  reply_to="20261008T170000-governor-42"))
        (self.outbox / "qa.md").write_text(reply("qa", "grill-1.4.0", "Tri J1 : 3.2 est un défaut.",
                                                 reply_to="20261008T004131-governor-2828026"))
        (self.outbox / "to.md").write_text(reply("product", "scope-1.4.0", "#2340 entre au jalon.", to="governor"))
        (self.outbox / "dept.md").write_text(reply("security", "dept-security", "Réponse au Directeur."))
        (self.outbox / "director.md").write_text(reply("qa", "scope-1.4.0", "Testable.", reply_to="console-20261008T1640-f075"))
        (self.outbox / "gov.md").write_text(reply("governor", "gov-security", "Le gouverneur parle."))
        (self.outbox / "done.md").write_text(reply("security", "gov-security", "Déjà transmis.", relayed="governor"))
        self.tick()

        got = self.relayed()
        self.assertEqual(sorted(got), ["qa.md", "sec.md", "to.md"])
        sec = got["sec.md"]
        self.assertTrue(sec.startswith("---\nfrom: security\nthread: gov-security\nreply: bridge/outbox/sent/sec.md\n"), sec)
        self.assertTrue(sec.endswith("---\n[@security] réponse dans `gov-security` :\n\nOK pour improve-x : rien de sensible.\n"), sec)
        # Filed as usual, marked so that a reply left in the outbox is relayed once.
        self.assertEqual(sorted(p.name for p in self.outbox.glob("*.md")), [])
        self.assertIn("\nrelayed: governor\n", (self.outbox / "sent/sec.md").read_text())
        self.assertNotIn("relayed:", (self.outbox / "sent/dept.md").read_text())
        # What the ops run reads: the agent and the answer.
        r = subprocess.run([str(ROOT / "bin/conversation"), "--pending"], env=self.env, capture_output=True, text=True)
        self.assertIn("[agent security, ", r.stdout)
        self.assertIn("OK pour improve-x : rien de sensible.", r.stdout)


if __name__ == "__main__":
    unittest.main()
