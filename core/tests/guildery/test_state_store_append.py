"""StateStore.append: one O_APPEND write, folder created, concurrent writers never interleave."""
import sys
import tempfile
import threading
import unittest
from pathlib import Path

sys.path.insert(0, str(next((p for p in Path(__file__).resolve().parents if (p / "guildery.conf").is_file()), Path(__file__).resolve().parents[2]) / "core/src"))
from guildery.repository.state_store import StateStore  # noqa: E402


class Append(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.store = StateStore(self.root)

    def test_creates_the_folder_and_adds_at_the_end(self):
        self.store.append("a/b/c.jsonl", "one\n")
        self.store.append(self.root / "a/b/c.jsonl", "two é\n")
        self.assertEqual((self.root / "a/b/c.jsonl").read_text(), "one\ntwo é\n")

    def test_concurrent_appends_keep_every_line_whole(self):
        line = "x" * 3000 + "\n"
        ts = [threading.Thread(target=lambda: [self.store.append("f.log", line) for _ in range(20)]) for _ in range(6)]
        [t.start() for t in ts]
        [t.join() for t in ts]
        lines = (self.root / "f.log").read_text().split("\n")[:-1]
        self.assertEqual(len(lines), 120)
        self.assertTrue(all(l == "x" * 3000 for l in lines))


if __name__ == "__main__":
    unittest.main()
