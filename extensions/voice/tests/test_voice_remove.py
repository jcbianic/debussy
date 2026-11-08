"""bin/voice remove (card 2026-11-05-d24): removes only the sub-folders bin/voice
itself creates under VOICE_DIR (venv, cache, hf, tmp, piper, python), then the
folder if nothing else is left in it; refuses (exit 5) while another bin/voice
process runs. Hermetic: VOICE_DIR is a temp folder, never runtime/voice."""
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from tests.support import ROOT

VOICE = ROOT / "bin/voice"
OURS = ["cache", "hf", "piper", "python", "tmp", "venv"]


def remove(voice_dir: Path) -> subprocess.CompletedProcess:
    env = dict(os.environ, VOICE_DIR=str(voice_dir))
    return subprocess.run([sys.executable, str(VOICE), "remove"], env=env, capture_output=True, text=True, timeout=60)


class Remove(unittest.TestCase):
    def setUp(self):
        self.dir = Path(tempfile.mkdtemp(prefix="voice-remove-"))
        self.addCleanup(shutil.rmtree, self.dir, ignore_errors=True)

    def fill(self, names):
        for n in names:
            (self.dir / n / "sub").mkdir(parents=True)
            (self.dir / n / "sub/file.bin").write_bytes(b"x" * 10)

    def test_removes_its_six_folders_and_leaves_a_foreign_file(self):
        self.fill(OURS)
        (self.dir / "keep.txt").write_text("mine")
        r = remove(self.dir)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(json.loads(r.stdout), {"dir": str(self.dir), "removed": OURS})
        self.assertEqual([p.name for p in self.dir.iterdir()], ["keep.txt"])

    def test_removes_the_folder_too_when_nothing_else_is_in_it(self):
        self.fill(OURS)
        r = remove(self.dir)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertFalse(self.dir.exists())

    def test_an_empty_or_absent_folder_removes_nothing(self):
        r = remove(self.dir)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(json.loads(r.stdout)["removed"], [])
        gone = self.dir / "never"
        r = remove(gone)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(json.loads(r.stdout), {"dir": str(gone), "removed": []})

    def test_another_bin_voice_process_refuses_with_exit_5_and_removes_nothing(self):
        self.fill(OURS)
        # a live process whose arguments name this very copy of bin/voice; killed by its PID
        other = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(30)", str(VOICE.resolve()), "serve"])
        self.addCleanup(other.wait)
        self.addCleanup(other.kill)
        r = remove(self.dir)
        self.assertEqual(r.returncode, 5, r.stderr)
        self.assertTrue(r.stderr.startswith("voice: un autre processus bin/voice tourne"), r.stderr)
        self.assertEqual(sorted(p.name for p in self.dir.iterdir()), OURS)


if __name__ == "__main__":
    unittest.main()
