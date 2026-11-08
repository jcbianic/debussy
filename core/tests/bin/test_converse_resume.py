"""bin/converse resumes the thread's previous session only while it is light and
recent (improve-2026-10-15-g1): a resumed turn on a cold prompt cache re-writes
the whole context, and a 648k-token one costs more than the turn's cap. Heavy:
context_tokens >= CONVERSE_RESUME_MAX_TOKENS, or, with no context recorded (a
turn stopped at its budget cap), a transcript >= CONVERSE_RESUME_MAX_BYTES; old:
ended more than CONVERSE_RESUME_MAX_AGE_H hours ago. Then the turn starts fresh,
like the first of the thread, and says why on stderr. gov-* never resumes.
Only a Claude Code turn whose transcript is still in $CLAUDE_CONFIG_DIR/projects/
is resumed (proposal 2026-10-31-d14): an omp turn's history is carried instead."""
import json
import os
import shutil
import subprocess
import unittest
from datetime import datetime, timedelta, timezone

from tests.support import ROOT, tmp_home

NOW = datetime(2026, 10, 15, 12, 0, tzinfo=timezone.utc)
LIMITS = {"CONVERSE_RESUME_MAX_TOKENS": "150000", "CONVERSE_RESUME_MAX_BYTES": "600000",
          "CONVERSE_RESUME_MAX_AGE_H": "5"}


class Decision(unittest.TestCase):
    """too_heavy_or_old, sourced alone: nothing spawned, a fixed `now`."""

    def setUp(self):
        self.home = tmp_home(self)

    def record(self, tokens=None, ago_h=1.0, transcript_bytes=1000, ended=True) -> str:
        tr = self.home / "t.jsonl"
        tr.write_bytes(b"x" * transcript_bytes)
        when = (NOW - timedelta(hours=ago_h)).isoformat()
        rec = {"id": "s1", "transcript": str(tr), "started_at": (NOW - timedelta(hours=ago_h + 0.1)).isoformat()}
        if ended:
            rec["ended_at"] = when
        if tokens is not None:
            rec["context_tokens"] = tokens
        p = self.home / "runtime/sessions/s1.json"
        p.write_text(json.dumps(rec))
        return str(p)

    def decide(self, rec: str) -> tuple[bool, str]:
        """(starts fresh, why)"""
        r = subprocess.run(["bash", "-c", '. "$1"; too_heavy_or_old "$2" "$3"', "_",
                            str(ROOT / "bin/lib/converse-resume.sh"), rec, str(int(NOW.timestamp()))],
                           env=os.environ | LIMITS, capture_output=True, text=True)
        self.assertEqual(r.stderr, "")
        return r.returncode == 0, r.stdout.strip()

    def test_light_and_recent_resumes(self):
        self.assertEqual(self.decide(self.record(tokens=149999, ago_h=4.9)), (False, ""))

    def test_heavy_context_starts_fresh(self):
        self.assertEqual(self.decide(self.record(tokens=648123, ago_h=0.1)), (True, "context 648k >= 150k"))
        self.assertEqual(self.decide(self.record(tokens=150000, ago_h=0.1)), (True, "context 150k >= 150k"))

    def test_no_context_recorded_falls_back_on_the_transcript_size(self):
        # A turn stopped at its budget cap: context_tokens 0, or absent.
        self.assertEqual(self.decide(self.record(tokens=0, ago_h=0.1, transcript_bytes=600000)),
                         (True, "no context recorded, transcript 600 kB >= 600 kB"))
        self.assertTrue(self.decide(self.record(tokens=None, ago_h=0.1, transcript_bytes=2_500_000))[0])
        self.assertEqual(self.decide(self.record(tokens=0, ago_h=0.1, transcript_bytes=599999)), (False, ""))

    def test_a_small_context_ignores_a_big_transcript(self):
        # A recorded context wins: the transcript of a resumed-in-place thread
        # also holds compacted or older turns.
        self.assertEqual(self.decide(self.record(tokens=40000, ago_h=0.1, transcript_bytes=900000)), (False, ""))

    def test_old_starts_fresh(self):
        self.assertEqual(self.decide(self.record(tokens=40000, ago_h=7.2)), (True, "idle 7.2 h > 5 h"))
        # No ended_at (a turn killed before its end was recorded): its start counts.
        self.assertTrue(self.decide(self.record(tokens=40000, ago_h=6, ended=False))[0])


class Converse(unittest.TestCase):
    """The real bin/converse in a throwaway home, guildery and conversation stubbed:
    what it hands to `guildery spawn`, and what it says on stderr."""

    def setUp(self):
        self.home = h = tmp_home(self)
        (h / "bin/lib").mkdir(parents=True)
        shutil.copy(ROOT / "bin/converse", h / "bin/converse")
        for lib in ("pyrun", "python312", "converse-resume.sh"):   # bin/converse is a launcher: the package runs from src/
            shutil.copy(ROOT / "bin/lib" / lib, h / "bin/lib" / lib)
        shutil.copy(ROOT / "core/.python-version", h / ".python-version")
        (h / "src").symlink_to(ROOT / "core/src")
        shutil.copy(ROOT / "guildery.conf", h / "guildery.conf")
        for stub in ("guildery", "conversation"):   # each records its arguments, nothing runs
            (h / "bin" / stub).write_text(f'#!/usr/bin/env bash\nprintf "%s\\n" "$*" >> "$GUILDERY_HOME/{stub}.args"\n')
            (h / "bin" / stub).chmod(0o755)
        (h / "departments/roster.json").write_text(json.dumps({"departments": [
            {"id": "governor", "name": "Maestro"}, {"id": "qa", "name": "QA"}, {"id": "ops", "name": "AIOps"}]}))
        (h / "core/prompts").mkdir(parents=True, exist_ok=True)
        for p in ("governor", "department", "conversation"):
            (h / "core/prompts" / f"{p}.md").write_text(f"PROMPT {p}\n")
        (h / "memory/journal").mkdir(parents=True)
        (h / "memory/journal/2026-10-15.md").write_text("# journal\n")
        self.env = {k: v for k, v in os.environ.items()
                    if k not in ("GUILDERY_HOME", "GUILDERY_INSTANCE_CONF") and not k.startswith("CONVERSE_RESUME_")} | {
            "GUILDERY_HOME": str(h), "SECRETS_FILE": str(h / "absent.env"), "GUILDERY_CACHE": str(h / "absent/cache"),
            "CLAUDE_CONFIG_DIR": str(h / "claude")}

    def previous(self, agent: str, thread: str, tokens: int, ago_min: int, engine="claude"):
        sid = "5e55102d-0000-4000-8000-000000000001"
        tr = (self.home / "claude/projects/-slug-" / f"{sid}.jsonl" if engine == "claude"
              else self.home / "omp" / f"2026-10-31_{sid}.jsonl")
        tr.parent.mkdir(parents=True, exist_ok=True)
        tr.write_text("{}\n")
        end = datetime.now(timezone.utc) - timedelta(minutes=ago_min)
        (self.home / "runtime/sessions/prev1.json").write_text(json.dumps({
            "id": "prev1", "role": "governor" if agent == "governor" else f"dept-{agent}", "thread": thread,
            "agent": engine, "session": sid,
            "status": "done", "started_at": (end - timedelta(minutes=2)).isoformat(), "ended_at": end.isoformat(),
            "transcript": str(tr), "context_tokens": tokens}))
        return tr

    def turn(self, agent: str, thread: str) -> tuple[str, str, str]:
        """(guildery's arguments, the prompt, stderr)"""
        box = self.home / "bridge/inbox" / f"to-{agent}"
        box.mkdir(parents=True, exist_ok=True)
        (box / "20261015T120000-director.md").write_text(f"---\nfrom: director\nthread: {thread}\n---\nbonjour\n")
        r = subprocess.run([str(self.home / "bin/converse"), agent, thread], env=self.env, capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stderr)
        return ((self.home / "guildery.args").read_text(),
                (self.home / "runtime" / f"converse-{agent}.prompt.md").read_text(), r.stderr)

    def test_a_light_recent_session_is_resumed(self):
        self.previous("governor", "dept-governor", tokens=40000, ago_min=30)
        args, prompt, err = self.turn("governor", "dept-governor")
        self.assertIn(" --resume prev1 ", args)
        self.assertTrue(prompt.startswith("# Next turn of this conversation\n"), prompt)
        self.assertEqual(err, "")

    def test_only_a_claude_transcript_on_disk_is_resumed(self):
        tr = self.previous("governor", "dept-governor", tokens=40000, ago_min=30)
        tr.unlink()
        args, prompt, _ = self.turn("governor", "dept-governor")
        self.assertNotIn("--resume", args)
        (self.home / "guildery.args").unlink()
        self.previous("governor", "dept-governor", tokens=40000, ago_min=30, engine="omp")   # its file is there
        args, prompt, err = self.turn("governor", "dept-governor")
        self.assertNotIn("--resume", args)
        self.assertTrue(prompt.startswith("PROMPT governor\n"), prompt)
        self.assertIn("## Conversation so far", prompt)
        self.assertEqual(err, "")

    def test_a_heavy_session_starts_fresh_and_says_why(self):
        self.previous("governor", "dept-governor", tokens=648000, ago_min=30)
        args, prompt, err = self.turn("governor", "dept-governor")
        self.assertNotIn("--resume", args)
        self.assertTrue(prompt.startswith("PROMPT governor\n"), prompt)
        self.assertIn("## Conversation so far", prompt)
        self.assertEqual(err, "converse governor dept-governor: fresh session (context 648k >= 150k)\n")

    def test_an_old_session_starts_fresh_and_the_limit_can_be_overridden(self):
        self.previous("qa", "dept-qa", tokens=40000, ago_min=7 * 60 + 12)
        args, _, err = self.turn("qa", "dept-qa")
        self.assertNotIn("--resume", args)
        self.assertEqual(err, "converse qa dept-qa: fresh session (idle 7.2 h > 5 h)\n")
        (self.home / "guildery.args").unlink()
        self.env["CONVERSE_RESUME_MAX_AGE_H"] = "8"
        args, _, err = self.turn("qa", "dept-qa")
        self.assertIn(" --resume prev1 ", args)
        self.assertEqual(err, "")

    def test_a_gov_thread_never_resumes(self):
        self.previous("qa", "gov-qa", tokens=40000, ago_min=5)
        args, prompt, err = self.turn("qa", "gov-qa")
        self.assertNotIn("--resume", args)
        self.assertTrue(prompt.startswith("PROMPT department\n"), prompt)
        self.assertEqual(err, "")

    def test_only_aiops_framing_skips_its_default_in_a_proposal_thread(self):
        """proposal 2026-10-22-d2: the governor's turns in proposal-* follow its
        department default (Sonnet); AIOps framing there falls back to slow/high;
        a conversation's own setting wins for both."""
        conv = self.home / "bridge/conversations"
        conv.mkdir(parents=True)
        (conv / "defaults.json").write_text(json.dumps({
            "governor": {"model": "default", "effort": "medium"}, "ops": {"model": "scout", "effort": "low"}}))
        spawned = lambda agent, thread: self.turn(agent, thread)[0].splitlines()[-1]
        self.assertIn(" --model default --effort medium ", spawned("governor", "proposal-2026-10-22-d2"))
        self.assertIn(" --model slow --effort high ", spawned("ops", "proposal-2026-10-22-d2-20261022-101500"))
        self.assertIn(" --model scout --effort low ", spawned("ops", "dept-ops"))
        (conv / "proposal-2026-10-22-d2.json").write_text(json.dumps({"model": "slow", "effort": "xhigh"}))
        self.assertIn(" --model slow --effort xhigh ", spawned("governor", "proposal-2026-10-22-d2"))
        self.assertIn(" --model slow --effort xhigh ", spawned("ops", "proposal-2026-10-22-d2"))


if __name__ == "__main__":
    unittest.main()
