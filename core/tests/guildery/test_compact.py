"""Control.compact (bin/compact): the purges, the reasons a pass runs no session, the prompts of the three reviews and the spawn.
Fakes: no subprocess, no gh, no claude; the clock is the Case's."""
import json
import os
import sys
import unittest
from datetime import timedelta
from pathlib import Path

ROOT = next((p for p in Path(__file__).resolve().parents if (p / "guildery.conf").is_file()), Path(__file__).resolve().parents[2])
sys.path.insert(0, str(ROOT / "core/src"))

from guildery.repository.github import GithubError  # noqa: E402

from tests.guildery.test_sessions import CONF, Case  # noqa: E402

DAY = "2026-11-03"


class Compact(Case):
    def setUp(self):
        super().setUp()
        self.build(CONF + f'PRODUCT_DIR="{self.home}/inklyne"\nPRODUCT_REPO="o/inklyne"\nWORKTREE_KEEP_HOURS="24"\n')
        for name, text in (("compact-daily", "DAILY\n"), ("compact-weekly", "WEEKLY\n"), ("production-analyst", "ANALYST\n")):
            self.put_text(f"core/prompts/{name}.md", text)
        self.out, self.err, self.ran, self.spawned = [], [], [], []
        self.answers = {"observe": (0, ""), "git": (0, ""), "du": (0, "1024\t/x\n")}
        self.spawn_answer = (0, "0123abcd-4567\n")

    def put_text(self, path: str, text: str):
        p = self.home / path
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text)

    def run_cmd(self, argv):
        self.ran.append(argv)
        return self.answers.get(Path(argv[0]).name, (0, ""))

    def stdout_cmd(self, argv):
        self.ran.append(argv)
        script = Path(argv[1]).name
        sub = argv[2] if len(argv) > 2 else ""
        return 0, {"observe": '{"stats": %s}\n' % argv[-1], "ux.py": '{"ux": 1}\n', "production.py": '{"p": 1}\n'}.get(script, "")

    def spawn(self, argv):
        self.spawned.append(argv)
        return self.spawn_answer

    def compact(self, mode, day=DAY):
        return self.svc.control.compact(mode, day, run=self.run_cmd, stdout=self.stdout_cmd, spawn=self.spawn,
                                        out=self.out.append, err=self.err.append)

    def log(self) -> str:
        p = self.home / "runtime/logs/compact.log"
        return p.read_text() if p.exists() else ""

    def prompt(self, name: str) -> str:
        return (self.home / "runtime/compact" / name).read_text()

    # -- the sessions

    def test_daily_reads_and_writes_only_and_prints_the_session(self):
        self.put_text(f"memory/journal/{DAY}.md", "journal text")
        self.put_text(f"memory/log/events/{DAY}.jsonl", json.dumps({"kind": "a", "week_resets": 1, "result": "x" * 200}) + "\nnot json\n")
        self.assertEqual(self.compact("daily"), 0)
        self.assertEqual(self.spawned, [["spawn", "compact-daily", "--dept", "ops", "--force", "--model", "default", "--budget", "2",
                                         "--tools", "read,write", "--prompt-file", str(self.home / f"runtime/compact/daily-{DAY}.prompt.md")]])
        p = self.prompt(f"daily-{DAY}.prompt.md")
        self.assertTrue(p.startswith(f"DAILY\n\n## Day\n{DAY} (Paris). Write `memory/log/daily/{DAY}.md`.\n\n## Stats"))
        self.assertIn('```json\n{"stats": 1}\n```\n\n## Governor journal for the day\njournal text\n\n## Events (JSON lines, oldest first)\n```\n', p)
        self.assertIn('{"kind":"a","result":"' + "x" * 160 + '"}\n```\n', p)
        self.assertEqual((self.out, self.err), (["0123abcd-4567"], []))
        self.assertIn(f"compact daily {DAY} → memory/log/daily/{DAY}.md (session 0123abcd-4567)", self.log())

    def test_weekly_carries_the_dailies_the_board_and_leaves_out_the_samples(self):
        self.put_text(f"memory/log/daily/2026-11-01.md", "Sunday review\n")
        ev = "\n".join(json.dumps({"kind": k}) for k in ("keep", "quota.sample", "host.sample", "keep2")) + "\n"
        self.put_text("memory/log/events/2026-11-02.jsonl", ev)
        self.put_text("memory/log/proposals/2026-10-30.json", json.dumps({"source": "retro", "proposals": [{"id": "p1", "title": "T1", "kind": "ux"}]}))
        self.put_text("bridge/inbox/processed/a.md", "proposal: p1\nanswer: go\nother\n")
        self.assertEqual(self.compact("weekly"), 0)
        s = self.spawned[0]
        self.assertEqual((s[1], s[s.index("--model") + 1], s[s.index("--budget") + 1], "--tools" in s), ("compact-weekly", "slow", "5", False))
        p = self.prompt(f"weekly-{DAY}.prompt.md")
        self.assertIn(f"## Week\n7 days ending {DAY} (Paris). Write `memory/log/weekly/{DAY}.md` and `memory/log/proposals/{DAY}.json`.", p)
        self.assertIn('## Console usage (computed, trust these numbers)\n```json\n{"ux": 1}\n```', p)
        self.assertIn("## Daily reviews\n\n---\nSunday review\n", p)
        self.assertIn("- p1 [retro/ux]: T1\n", p)
        self.assertIn("proposal: p1\tanswer: go\n", p.replace("proposal: p1\tanswer: go\n" * 2, "proposal: p1\tanswer: go\n"))
        self.assertIn('{"kind":"keep"}\n{"kind":"keep2"}\n```', p)
        self.assertNotIn("quota.sample", p)

    def test_weekly_lists_the_board_master_s_open_cards_by_cause_not_the_closed_or_landed_ones(self):
        lines = [{"at": "2026-11-01T10:00:00+01:00", "card": c, "cause": cause, "episodes": ["e1", "e2"], "title": f"T {c}"}
                 for c, cause in (("2026-11-01-d1", "run-silent"), ("2026-11-01-d2", "blocked"), ("2026-11-01-d3", "land-stuck"))]
        self.put_text("memory/log/supervision/proposals.jsonl", "".join(json.dumps(l) + "\n" for l in lines))
        for c, verdict in (("2026-11-01-d1", "go"), ("2026-11-01-d2", "close"), ("2026-11-01-d3", "go")):
            self.put_text(f"memory/log/cards/{c}.jsonl", "".join(json.dumps(l) + "\n" for l in (
                {"at": "2026-11-01T10:00:00+01:00", "from": "engine", "kind": "armed", "mode": "orchestrated", "idea": "i",
                 "context": "", "source": "boardmaster"},
                {"at": "2026-11-01T11:00:00+01:00", "from": "director", "kind": "answer", "verdict": verdict})))
        self.put_text("memory/log/events/2026-11-02.jsonl", json.dumps({"ts": "2026-11-02T10:00:00+01:00", "kind": "land.ok",
                                                                         "slug": "improve-2026-11-01-d3"}) + "\n")
        self.assertEqual(self.compact("weekly"), 0)
        p = self.prompt(f"weekly-{DAY}.prompt.md")
        self.assertIn("## Board Master cards (open, by cause)\nDo not propose on these causes: the Board Master's card holds "
                      "each.\n- run-silent: 2026-11-01-d1 « T 2026-11-01-d1 »\n\n", p)
        self.assertNotIn("2026-11-01-d2 «", p)
        self.assertNotIn("2026-11-01-d3 «", p)

    def test_weekly_with_no_board_master_card_says_none(self):
        self.assertEqual(self.compact("weekly"), 0)
        self.assertIn("## Board Master cards (open, by cause)\n(none)\n", self.prompt(f"weekly-{DAY}.prompt.md"))

    def test_weekly_carries_the_post_mortems_in_two_layers_without_double_counting(self):
        # SUP-17: the roll-ups sealed in the week first, then the task-master reports no roll-up covers
        def tm(n, day):
            at = f"2026-11-0{day}T10:00:00+01:00"
            return {"v": 1, "kind": "tm", "id": f"tm-self-{n}", "instance": f"tm-self-{n}", "status": "facts-only", "facts_at": at,
                    "sealed_at": at, "slots": [], "metrics": {"cards": 5, "landed": 4, "episodes": 2}, "findings": [], "judgment": None,
                    "index": {"causes": ["run-silent"], "outcomes": ["landed"], "period": [at, at]}}
        for n in range(1, 8):
            self.put_text(f"memory/log/supervision/postmortems/tm-self-{n}.json", json.dumps(tm(n, 1 if n <= 5 else 2)))
        bm = {"v": 1, "kind": "bm", "id": "bm-1", "covers": [f"tm-self-{n}" for n in range(1, 6)], "status": "facts-only",
              "facts_at": "2026-11-01T11:00:00+01:00", "sealed_at": "2026-11-01T11:00:00+01:00",
              "metrics": {"instances": 5, "cards": 25, "landed": 20, "episodes": 10}, "recurring": [], "suggestions": [],
              "judgment": None, "index": {"causes": [], "outcomes": [], "period": [None, None]}}
        self.put_text("memory/log/supervision/postmortems/bm-1.json", json.dumps(bm))
        self.assertEqual(self.compact("weekly"), 0)
        p = self.prompt(f"weekly-{DAY}.prompt.md")
        block = p.split("## Post-mortems (computed, trust these numbers)\n```json\n", 1)[1]
        agg = json.loads(block[:block.index("```")])
        self.assertEqual((agg["instances"], agg["cards"], [r["id"] for r in agg["rollups"]], [r["id"] for r in agg["uncovered"]]),
                         (7, 35, ["bm-1"], ["tm-self-6", "tm-self-7"]))

    def test_weekly_with_no_post_mortem_says_none(self):
        self.assertEqual(self.compact("weekly"), 0)
        self.assertIn("## Post-mortems (computed, trust these numbers)\n(none)\n", self.prompt(f"weekly-{DAY}.prompt.md"))

    def test_production_takes_the_first_free_pass_and_consumes_the_note(self):
        self.put_text("runtime/compact/production-note.txt", "look at X")
        self.put_text(f"memory/log/production/{DAY}-p1.md", "report 1")
        self.put_text("memory/log/weekly/2026-10-29.md", "retro")
        self.put_text("memory/log/production/2026-11-02-p1.md", "yesterday")
        os.utime(self.home / f"memory/log/production/{DAY}-p1.md", (0, 0))   # old: the cadence lets it run
        os.utime(self.home / "memory/log/production/2026-11-02-p1.md", (0, 0))
        self.assertEqual(self.compact("production"), 0)
        s = self.spawned[0]
        self.assertEqual((s[1], s[s.index("--model") + 1], s[s.index("--budget") + 1]), ("compact-production", "slow", "3"))
        p = self.prompt(f"production-{DAY}-p2.prompt.md")
        self.assertIn(f"Pass 2 of {DAY} (Paris), on the 7 days ending that day. Write `memory/log/production/{DAY}-p2.md`"
                      f" and `memory/log/proposals/{DAY}-p2.json`; proposal ids `{DAY}-p2-<k>`.", p)
        self.assertIn('```json\n{"p": 1}\n```\n\n## Note from the Director\nlook at X\n\n## Last weekly retro\nretro\n', p)
        self.assertIn(f"## Previous production report\nreport 1\n", p)   # the newest dated on or before the day
        self.assertFalse((self.home / "runtime/compact/production-note.txt").exists())

    def test_a_failing_spawn_is_its_exit_code_and_logs_nothing(self):
        self.spawn_answer = (3, "no\n")
        self.assertEqual(self.compact("daily"), 3)
        self.assertEqual((self.out, self.log()), ([], ""))

    def test_an_unknown_mode_is_refused_after_the_purges(self):
        self.assertEqual(self.compact("nope"), 2)
        self.assertEqual(self.err, ["usage: compact daily|weekly|production [YYYY-MM-DD]"])
        self.assertTrue(any(a[0].endswith("observe") for a in self.ran))

    # -- the reasons to skip

    def test_skips(self):
        def skipped(mode):
            self.out.clear()
            self.assertEqual(self.compact(mode), 0)
            return self.out[-1] if self.out and self.out[-1].startswith("skipped") else ""
        self.assertEqual(skipped("daily").startswith("skipped"), False)
        self.put_text("runtime/quota.hardstop", "")
        self.assertEqual(skipped("daily"), "skipped: quota hard-stop")
        self.put_text("operating/PAUSE", "")
        self.assertEqual(skipped("daily"), "skipped: paused")
        (self.home / "operating/PAUSE").unlink()
        (self.home / "runtime/quota.hardstop").unlink()
        self.put_text("operating/NO_IMPROVE", "\n  pause pour le test  \nsecond\n")
        self.assertEqual(skipped("weekly"), "skipped: auto-amélioration en pause (operating/NO_IMPROVE) : pause pour le test")
        self.assertEqual(skipped("production"), "skipped: auto-amélioration en pause (operating/NO_IMPROVE) : pause pour le test")
        self.assertEqual(skipped("daily"), "")   # a review with no proposal is unchanged
        self.assertIn(f"compact weekly {DAY} skipped: auto-amélioration en pause", self.log())

    def test_the_production_cadence(self):
        report = self.home / "memory/log/production/2026-11-03-p1.md"
        self.put_text("memory/log/production/2026-11-03-p1.md", "r")
        os.utime(report, (self.now.timestamp() - 3 * 3600,) * 2)
        self.put_text("operating/production.json", json.dumps({"every_days": 2}))
        self.compact("production")
        self.assertEqual(self.out[-1], "skipped: cadence (every 2 day(s), last report 3 h ago)")
        self.put_text("runtime/compact/production-manual", "")   # « Analyser maintenant » lifts it, once
        self.compact("production")
        self.assertTrue(self.spawned)
        self.assertFalse((self.home / "runtime/compact/production-manual").exists())
        self.put_text("operating/production.json", json.dumps({"every_days": 0}))
        self.out.clear()
        self.compact("production")
        self.assertEqual(self.out, ["skipped: cadence (off)"])
        self.put_text("operating/production.json", "garbage")   # invalid: every day
        os.utime(report, (self.now.timestamp() - 23 * 3600,) * 2)
        self.out.clear()
        n = len(self.spawned)
        self.compact("production")
        self.assertEqual(len(self.spawned), n + 1)   # a bad value is every day, and 23 h is within the 2 h of slack

    # -- the purges

    def test_attachments_and_verify_answers_are_purged(self):
        att = self.home / "bridge/inbox/attachments"
        for name, days in ((".staging/up1", 2), (".staging/up2", 0), ("console-old", 40), ("console-kept", 40), ("console-new", 5)):
            d = att / name
            d.mkdir(parents=True)
            t = self.now.timestamp() - days * 86400
            os.utime(d, (t, t))
        self.put_text("bridge/inbox/waiting.md", "from: x\nmessage_id: console-kept\n")
        for sub, name, days in (("results", "old.json", 40), ("results", "new.json", 1), ("logs", "old.log", 40), ("results", "current.json", 0)):
            f = self.home / "runtime/verify" / sub / name
            f.parent.mkdir(parents=True, exist_ok=True)
            f.write_text("{}")
            t = self.now.timestamp() - days * 86400
            os.utime(f, (t, t))
        self.compact("daily")
        self.assertEqual(sorted(p.name for p in (att / ".staging").iterdir()), ["up2"])
        self.assertEqual(sorted(p.name for p in att.iterdir() if p.name != ".staging"), ["console-kept", "console-new"])
        self.assertEqual(sorted(p.name for p in (self.home / "runtime/verify/results").iterdir()), ["current.json", "new.json"])
        self.assertIn("compact purged bridge/inbox/attachments/console-old", self.log())
        self.assertIn("compact purged 2 verify results/logs older than 30 days", self.log())

    def test_worktrees_of_closed_prs_are_removed_only_when_clean_and_pushed(self):
        wts = self.home / "inklyne/.claude/worktrees"
        for b in ("1-merged", "2-dirty", "3-unpushed", "4-open", "5-recent", "release-1.5", "6-nopr"):
            (wts / b).mkdir(parents=True)
        old, recent = "2026-10-20T00:00:00Z", "2026-11-03T11:00:00Z"
        self.github._prs += [
            {"number": 1, "headRefName": "1-merged", "headRefOid": "a1", "state": "MERGED", "mergedAt": old},
            {"number": 2, "headRefName": "2-dirty", "headRefOid": "a2", "state": "CLOSED", "closedAt": old},
            {"number": 3, "headRefName": "3-unpushed", "headRefOid": "a3", "state": "MERGED", "mergedAt": old},
            {"number": 4, "headRefName": "4-open", "headRefOid": "a4", "state": "MERGED", "mergedAt": old},
            {"number": 44, "headRefName": "4-open", "headRefOid": "a44", "state": "OPEN"},
            {"number": 5, "headRefName": "5-recent", "headRefOid": "a5", "state": "MERGED", "mergedAt": recent},
            {"number": 7, "headRefName": "release-1.5", "headRefOid": "a7", "state": "MERGED", "mergedAt": old}]
        porcelain = "".join(f"worktree {wts / b}\nHEAD x\nbranch refs/heads/{b}\n\n" for b in
                            ("1-merged", "2-dirty", "3-unpushed", "4-open", "5-recent", "release-1.5", "6-nopr")) + f"worktree {wts}/det\nHEAD y\ndetached\n\n"
        removed = []

        def git(argv):
            self.ran.append(argv)
            where, sub = argv[2], argv[3:]
            if sub[:2] == ["worktree", "remove"] or argv[3:5] == ["worktree", "remove"]:
                removed.append(Path(argv[-1]).name)
                return 0, ""
            if "status" in argv:
                return 0, " M file\n" if "2-dirty" in where else ""
            if "rev-list" in argv:
                return 0, "2\n" if "3-unpushed" in where else "0\n"
            if "merge-base" in argv:
                return 1, ""
            return 0, ""
        self.run_cmd = lambda argv: git(argv) if argv[0] == "git" else (0, "2048\t" + argv[-1] + "\n") if argv[0] == "du" else (0, "")
        self.svc._git = lambda cwd: _PorcelainGit(porcelain)
        self.compact("daily")
        self.assertEqual(removed, ["1-merged"])
        log = self.log()
        self.assertIn("compact worktree kept 2-dirty: tracked changes", log)
        self.assertIn("compact worktree kept 3-unpushed: unpushed commits (2)", log)
        self.assertIn("compact removed 1 inklyne worktrees (PR merged/closed > 24 h), 0.0 GB freed", log)

    def test_gh_failing_skips_the_worktrees_with_a_line(self):
        (self.home / "inklyne/.claude/worktrees").mkdir(parents=True)
        self.github.fail = "HTTP 502"
        self.compact("daily")
        self.assertIn("compact worktrees skipped: cannot list the PRs of o/inklyne", self.log())


class _PorcelainGit:
    def __init__(self, porcelain):
        self.porcelain = porcelain

    def read(self, *args, strip=True):
        return self.porcelain


if __name__ == "__main__":
    unittest.main()
