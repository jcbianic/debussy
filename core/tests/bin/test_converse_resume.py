"""bin/converse resumes the thread's previous session only while it is light and
recent (improve-2026-10-15-g1): a resumed turn on a cold prompt cache re-writes
the whole context, and a 648k-token one costs more than the turn's cap. Heavy:
context_tokens >= CONVERSE_RESUME_MAX_TOKENS, or, with no context recorded (a
turn stopped at its budget cap), a transcript >= CONVERSE_RESUME_MAX_BYTES; old:
ended more than CONVERSE_RESUME_MAX_AGE_H hours ago. Then the turn starts fresh,
like the first of the thread, and says why on stderr. gov-* never resumes.
Only a turn whose transcript is still on disk is resumed. The decision is
`_converse.why_not_resumed` (it was converse-resume.sh's `too_heavy_or_old`);
the turn runs in-process through the command's entry, the session module on a FakeAgent."""
import contextlib
import io
import unittest
from datetime import datetime, timedelta, timezone

import tests.guildery.test_converse as tc
import tests.guildery.test_talk as tt
from guildery.api.cli import converse as cli
from guildery.repository.settings import Settings
from guildery.service import _converse as c

NOW = datetime(2026, 10, 15, 12, 0, tzinfo=timezone.utc)
LIMITS = {"CONVERSE_RESUME_MAX_TOKENS": "150000", "CONVERSE_RESUME_MAX_BYTES": "600000", "CONVERSE_RESUME_MAX_AGE_H": "5"}


class Decision(unittest.TestCase):
    """why_not_resumed alone: a fixed `now`."""

    def decide(self, tokens=None, ago_h=1.0, transcript_bytes=1000, ended=True) -> tuple[bool, str]:
        """(starts fresh, why)"""
        when = (NOW - timedelta(hours=ago_h)).isoformat()
        rec = {"started_at": (NOW - timedelta(hours=ago_h + 0.1)).isoformat(), "context_tokens": tokens}
        if ended:
            rec["ended_at"] = when
        why = c.why_not_resumed(rec, NOW.timestamp(), LIMITS.get, transcript_bytes)
        return bool(why), why

    def test_light_and_recent_resumes(self):
        self.assertEqual(self.decide(tokens=149999, ago_h=4.9), (False, ""))

    def test_heavy_context_starts_fresh(self):
        self.assertEqual(self.decide(tokens=648123, ago_h=0.1), (True, "context 648k >= 150k"))
        self.assertEqual(self.decide(tokens=150000, ago_h=0.1), (True, "context 150k >= 150k"))

    def test_no_context_recorded_falls_back_on_the_transcript_size(self):
        # A turn stopped at its budget cap: context_tokens 0, or absent.
        self.assertEqual(self.decide(tokens=0, ago_h=0.1, transcript_bytes=600000),
                         (True, "no context recorded, transcript 600 kB >= 600 kB"))
        self.assertTrue(self.decide(tokens=None, ago_h=0.1, transcript_bytes=2_500_000)[0])
        self.assertEqual(self.decide(tokens=0, ago_h=0.1, transcript_bytes=599999), (False, ""))

    def test_a_small_context_ignores_a_big_transcript(self):
        # A recorded context wins: the transcript of a resumed-in-place thread also holds compacted or older turns.
        self.assertEqual(self.decide(tokens=40000, ago_h=0.1, transcript_bytes=900000), (False, ""))

    def test_old_starts_fresh(self):
        self.assertEqual(self.decide(tokens=40000, ago_h=7.2), (True, "idle 7.2 h > 5 h"))
        # No ended_at (a turn killed before its end was recorded): its start counts.
        self.assertTrue(self.decide(tokens=40000, ago_h=6, ended=False)[0])


class Converse(tc.Case):
    """A turn through the command's entry: what the session module is told, and what is said on stderr."""

    def turn(self, agent: str, thread: str):
        """(the launches so far, the prompt, stderr)"""
        self.msg(f"bridge/inbox/to-{agent}/20261015T120000-director.md", {"from": "director", "thread": thread}, "bonjour")
        err = io.StringIO()
        with contextlib.redirect_stderr(err):
            self.assertEqual(cli.main([agent, thread], converse=self.cv, home=self.home), 0, err.getvalue())
        return (self.agent.launches, (self.home / "runtime" / f"converse-{agent}.prompt.md").read_text(), err.getvalue())

    def setUp(self):
        super().setUp()
        self.cv._say = cli.say   # the command's own: stderr

    def test_a_light_recent_session_is_resumed(self):
        self.previous(tokens=40000, ago_min=30, role="governor", thread="dept-governor")
        launches, prompt, err = self.turn("governor", "dept-governor")
        self.assertEqual([resumes for _, resumes in launches], ["prev1"])
        self.assertTrue(prompt.startswith("# Next turn of this conversation\n"), prompt)
        self.assertEqual(err, "")

    def test_only_a_transcript_on_disk_is_resumed(self):
        self.previous(tokens=40000, ago_min=30, role="governor", thread="dept-governor")
        (self.home / "claude/projects/-slug/5e55102d-0000-4000-8000-000000000001.jsonl").unlink()
        launches, prompt, err = self.turn("governor", "dept-governor")
        self.assertEqual([resumes for _, resumes in launches], [None])
        self.assertTrue(prompt.startswith("PROMPT governor\n"), prompt)
        self.assertIn("## Conversation so far", prompt)
        self.assertEqual(err, "")

    def test_a_heavy_session_starts_fresh_and_says_why(self):
        self.previous(tokens=648000, ago_min=30, role="governor", thread="dept-governor")
        launches, prompt, err = self.turn("governor", "dept-governor")
        self.assertEqual([resumes for _, resumes in launches], [None])
        self.assertTrue(prompt.startswith("PROMPT governor\n"), prompt)
        self.assertIn("## Conversation so far", prompt)
        self.assertEqual(err, "converse governor dept-governor: fresh session (context 648k >= 150k)\n")

    def test_an_old_session_starts_fresh(self):
        self.previous(tokens=40000, ago_min=7 * 60 + 12, thread="dept-tech", role="dept-tech")
        launches, _, err = self.turn("tech", "dept-tech")
        self.assertEqual([resumes for _, resumes in launches], [None])
        self.assertEqual(err, "converse tech dept-tech: fresh session (idle 7.2 h > 5 h)\n")

    def test_the_limit_can_be_overridden(self):
        self.put("guildery.conf", tc.CONF.format(home=self.home).replace('CONVERSE_RESUME_MAX_AGE_H="5"', 'CONVERSE_RESUME_MAX_AGE_H="8"'))
        self.cv._settings = Settings.load(self.home, {}, now=tt.NOW.timestamp())
        self.previous(tokens=40000, ago_min=7 * 60 + 12, thread="dept-tech", role="dept-tech")
        launches, _, err = self.turn("tech", "dept-tech")
        self.assertEqual([resumes for _, resumes in launches], ["prev1"])
        self.assertEqual(err, "")

    def test_a_gov_thread_never_resumes(self):
        self.previous(tokens=40000, ago_min=5, thread="gov-tech", role="dept-tech")
        launches, prompt, err = self.turn("tech", "gov-tech")
        self.assertEqual([resumes for _, resumes in launches], [None])
        self.assertTrue(prompt.startswith("PROMPT department\n"), prompt)
        self.assertEqual(err, "")


if __name__ == "__main__":
    unittest.main()
