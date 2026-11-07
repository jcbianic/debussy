"""Transcripts: the move of the session transcripts, against a fake rsync and ps and folders in a temp dir, no process."""
import filecmp
import os
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = next((p for p in Path(__file__).resolve().parents if (p / "guildery.conf").is_file()), Path(__file__).resolve().parents[2])
sys.path.insert(0, str(ROOT / "core/src"))

from guildery.repository.command import Answer  # noqa: E402
from guildery.service.transcripts import Transcripts, ours  # noqa: E402


def same(a: Path, b: Path) -> bool:
    cmp = filecmp.dircmp(a, b)
    return not (cmp.left_only or cmp.right_only or cmp.diff_files or any(not same(a / d, b / d) for d in cmp.common_dirs))


class Fake:
    """rsync: -a copies a tree, -anc says what differs (one line per difference); ps answers `procs`."""

    def __init__(self):
        self.procs, self.calls, self.break_copy = [], [], False

    def __call__(self, argv):
        self.calls.append(argv)
        if argv[0] == "ps":
            return Answer(0, "".join(f"{p}\n" for p in self.procs))
        if argv[0] == "rsync":
            a, b = Path(argv[-2].rstrip("/")), Path(argv[-1].rstrip("/"))
            if argv[1] == "-a":
                if not self.break_copy:
                    shutil.copytree(a, b, dirs_exist_ok=True, symlinks=True)
                return Answer(0)
            return Answer(0, "" if same(a, b) else ">fc.... differs\n")
        raise AssertionError(argv)


class Case(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        self.omp, self.claude, self.cache = self.root / "omp", self.root / "claude", self.root / "cache"
        (self.omp / "sessions/a").mkdir(parents=True)
        (self.omp / "sessions/a/t.jsonl").write_text("omp transcript")
        for slug in ("-home-me-guildery", "-home-me-inklyne-wt", "-home-me-other"):
            (self.claude / "projects" / slug).mkdir(parents=True)
            (self.claude / "projects" / slug / "s.jsonl").write_text(slug)
        self.cache.mkdir()
        self.fake = Fake()

    def transcripts(self, **kw):
        return Transcripts(self.omp, self.claude, self.cache, run=self.fake, proc=self.root / "no-proc", pid=1234, product="inklyne",
                           which=lambda n: "/usr/bin/rsync", **kw)


class Relocate(Case):
    def test_moves_ours_leaves_the_directors_other_projects_and_prints_the_rollback(self):
        r = self.transcripts().relocate()
        self.assertEqual((r.code, r.err), (0, ""))
        dest = self.cache / "transcripts"
        for src, copy in ((self.omp / "sessions", dest / "omp-sessions"), (self.claude / "projects/-home-me-guildery", dest / "claude-projects/-home-me-guildery"),
                          (self.claude / "projects/-home-me-inklyne-wt", dest / "claude-projects/-home-me-inklyne-wt")):
            self.assertTrue(src.is_symlink() and src.resolve() == copy)
            self.assertIn(f"relocated: {src} -> {copy}\n", r.out)
        self.assertEqual((self.omp / "sessions/a/t.jsonl").read_text(), "omp transcript")   # still read at the same path
        self.assertFalse((self.claude / "projects/-home-me-other").is_symlink())
        self.assertEqual(len([l for l in r.out.splitlines() if l.startswith("  rm ")]), 3)
        self.assertFalse(list(self.omp.glob("*.relocating.*")))

    def test_a_second_run_finds_everything_already_relocated(self):
        self.transcripts().relocate()
        r = self.transcripts().relocate()
        self.assertEqual(r.code, 0)
        self.assertEqual(r.out.count("already relocated: "), 3)
        self.assertNotIn("relocated: ", r.out.replace("already relocated: ", ""))

    def test_a_symlink_elsewhere_is_left_alone_and_the_exit_says_so(self):
        shutil.rmtree(self.omp / "sessions")
        os.symlink(self.root, self.omp / "sessions")
        r = self.transcripts().relocate()
        self.assertEqual(r.code, 1)
        self.assertIn(f"skipped: {self.omp / 'sessions'} is a symlink to {self.root}, not to {self.cache / 'transcripts/omp-sessions'}", r.err)
        self.assertTrue((self.claude / "projects/-home-me-guildery").is_symlink())   # the others went on

    def test_a_running_session_stops_everything_before_anything_moves(self):
        for proc in ("301 /usr/bin/omp --resume x", "302 omp __omp_helper", "303 node /x/claude"):
            self.fake.procs = [proc]
            r = self.transcripts().relocate()
            if proc.startswith("301"):
                self.assertEqual(r.code, 75)
                self.assertIn("sessions running, nothing moved:\n301 omp --resume x", r.err)
                self.assertIn("Pause the tick", r.err)
            elif proc.startswith("302"):
                self.assertEqual(r.code, 0, "a __omp_ helper writes no transcript")
                for p in (self.omp / "sessions", *(self.claude / "projects").iterdir()):   # undo, for the next one
                    if p.is_symlink():
                        target = p.resolve()
                        p.unlink()
                        shutil.copytree(target, p)
                shutil.rmtree(self.cache / "transcripts")
            else:
                self.assertEqual(r.code, 75)   # a claude whose cwd cannot be read counts
                self.assertIn("303 claude (cwd unknown)", r.err)
        self.assertFalse(any(p.is_symlink() for p in (self.claude / "projects").iterdir()))

    def test_a_claude_whose_cwd_is_elsewhere_does_not_hold_the_move(self):
        (self.root / "no-proc/304").mkdir(parents=True)
        os.symlink("/home/me/other", self.root / "no-proc/304/cwd")
        self.fake.procs = ["304 claude --print"]
        self.assertEqual(self.transcripts().relocate().code, 0)
        os.unlink(self.root / "no-proc/304/cwd")
        os.symlink("/home/me/guildery", self.root / "no-proc/304/cwd")
        r = self.transcripts().relocate()   # a Guildery cwd: busy, whatever was moved before
        self.assertEqual((r.code, "304 claude (cwd /home/me/guildery)" in r.err), (75, True))


class Refusals(Case):
    def test_without_the_cache_or_rsync_nothing_is_moved(self):
        shutil.rmtree(self.cache)
        r = self.transcripts().relocate()
        self.assertEqual(r.code, 1)
        self.assertIn("missing or not writable (FastData mounted?): nothing moved", r.err)
        self.cache.mkdir()
        t = Transcripts(self.omp, self.claude, self.cache, run=self.fake, which=lambda n: None)
        self.assertIn("rsync not found: nothing moved", t.relocate().err)
        self.assertFalse((self.omp / "sessions").is_symlink())

    def test_a_copy_that_differs_keeps_the_original(self):
        self.fake.break_copy = True
        r = self.transcripts().relocate()
        self.assertEqual(r.code, 1)
        self.assertIn("differs from it, original kept:", r.err)
        self.assertFalse((self.omp / "sessions").is_symlink())
        self.assertEqual((self.omp / "sessions/a/t.jsonl").read_text(), "omp transcript")

    def test_ours_is_a_guildery_or_product_slug(self):
        self.assertEqual([ours(s, "inklyne") for s in ("-home-me-guildery", "-x-inklyne-live", "-home-me-other", "guildery")], [True, True, False, False])


if __name__ == "__main__":
    unittest.main()
