"""`conversation --thread ID --since T --agent A`, what a resumed turn of A gets
(improve-2026-10-15-g1): A's own posts (`from: A`; for the governor also the
replies with no `from:`, its ops runs' and the tick's) cut at 400 characters
with a line naming the file holding the rest, since A wrote them; everyone
else's, the Director's above all, at 4000 as before."""
import os
import subprocess
import time
import unittest

from tests.support import ROOT, tmp_home

T = int(time.time()) - 3600


class SinceAgent(unittest.TestCase):
    def setUp(self):
        self.home = h = tmp_home(self)
        self.env = {k: v for k, v in os.environ.items() if k != "GUILDERY_INSTANCE_CONF"} | {
            "GUILDERY_HOME": str(h), "SECRETS_FILE": str(h / "absent.env"),
            "GUILDERY_CACHE": str(h / "absent/cache"), "INKLYNE_DIR": str(h / "absent/inklyne")}
        posts = [  # (file, from, body char, mtime offset from T)
            ("bridge/outbox/sent/old-gov.md", "governor", "o", -60),
            ("bridge/inbox/processed/director.md", "director", "d", 10),
            ("bridge/inbox/processed/director-bare.md", None, "b", 20),
            ("bridge/outbox/sent/gov.md", "governor", "g", 30),
            ("bridge/outbox/sent/ops.md", None, "p", 40),
            ("bridge/outbox/sent/qa.md", "qa", "q", 50),
        ]
        for rel, frm, ch, dt in posts:
            p = h / rel
            p.write_text(f"---\n{f'from: {frm}' + chr(10) if frm else ''}thread: dept-governor\n---\n{ch * 5000}\n")
            os.utime(p, (T + dt, T + dt))

    def since(self, *agent: str) -> str:
        r = subprocess.run([str(ROOT / "bin/conversation"), "--thread", "dept-governor", "--since", str(T), *agent],
                           env=self.env, capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stderr)
        return r.stdout

    def body(self, out: str, ch: str) -> str:
        """The rendered body of the post written with `ch`: its run of `ch` and what follows, up to the blank line."""
        start = out.index(ch * 10)
        return out[start:out.index("\n\n", start)]

    def test_the_governor_s_own_posts_are_cut_the_director_s_kept(self):
        out = self.since("--agent", "governor")
        self.assertNotIn("o" * 10, out)   # before T
        for ch, rel in (("g", "bridge/outbox/sent/gov.md"), ("p", "bridge/outbox/sent/ops.md")):
            self.assertEqual(self.body(out, ch), f"{ch * 400} […]\n(cut at 400 characters: the rest in `{rel}`)")
        # The Director's, with `from: director` or none (an inbox message), and a department's: 4000, no pointer.
        for ch in "dbq":
            self.assertEqual(self.body(out, ch), f"{ch * 4000} […]")

    def test_a_department_s_own_posts_are_cut_not_the_governor_s(self):
        out = self.since("--agent", "qa")
        self.assertEqual(self.body(out, "q"), f"{'q' * 400} […]\n(cut at 400 characters: the rest in `bridge/outbox/sent/qa.md`)")
        for ch in "dbgp":
            self.assertEqual(self.body(out, ch), f"{ch * 4000} […]")

    def test_without_agent_every_post_keeps_4000(self):
        out = self.since()
        for ch in "dbgpq":
            self.assertEqual(self.body(out, ch), f"{ch * 4000} […]")
        self.assertNotIn("cut at", out)


if __name__ == "__main__":
    unittest.main()
