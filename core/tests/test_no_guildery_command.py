"""ADR 0013: `bin/guildery` and its session verbs are gone; nothing an agent reads names them (it names `debussy`).

A grep over the tracked files. The ADRs are the record and may name the old command; so may the legacy files a later slice deletes
(ALLOWED: the deletion slice empties it)."""
import re
import subprocess
import unittest
from pathlib import Path

ROOT = next((p for p in Path(__file__).resolve().parents if (p / "guildery.conf").is_file()), Path(__file__).resolve().parents[1])
OLD = re.compile(r"\bbin/guildery\b(?!\.)|\bguildery (?:spawn|tell|stop|ps|logs|send|archived|reconcile|improve-where)\b")
SKIP_DIRS = ("docs/adr/",)
# The legacy files the deletion slice removes (and the tests of those). Empty this list when they are gone.
ALLOWED = (
    "core/bin/guildery",
    "core/src/guildery/api/cli/guildery.py",
    "core/bin/spawn-drain",
    "core/src/guildery/api/cli/spawn_drain.py",
    "core/tests/test_no_guildery_command.py",
)
ALLOWED_PREFIXES = ()  # e.g. a test file family named after the legacy command


def tracked() -> list[str]:
    out = subprocess.run(["git", "-C", str(ROOT), "ls-files", "-z"], capture_output=True, check=True).stdout
    return [p for p in out.decode().split("\0") if p]


class NoGuilderyCommand(unittest.TestCase):
    def test_nothing_names_the_old_command(self):
        found = []
        for rel in tracked():
            if rel.startswith(SKIP_DIRS) or rel in ALLOWED or rel.startswith(ALLOWED_PREFIXES):
                continue
            p = ROOT / rel
            if not p.is_file() or p.is_symlink():
                continue
            try:
                text = p.read_text(encoding="utf-8")
            except (UnicodeDecodeError, OSError):
                continue
            for n, line in enumerate(text.splitlines(), 1):
                if OLD.search(line):
                    found.append(f"{rel}:{n}: {line.strip()[:110]}")
        self.assertEqual(found, [], "the old command is named (use `bin/debussy`, ADR 0013):\n" + "\n".join(found))


if __name__ == "__main__":
    unittest.main()
