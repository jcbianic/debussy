"""merge_rules — guildery.conf's values for the scripts that still read them by key (bin/publish,
bin/release-rename). What bin/auto-merge and bin/release-merge shared with it, a GitHub timestamp and the
verification queue's word on a PR's head, is guildery.service.pull_requests now."""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "src"))   # the guildery package (src/)
from guildery.repository.settings import Settings  # noqa: E402


def conf(home: Path, keys: list[str]) -> dict[str, str]:
    """`keys` as guildery.conf sets them for `home` (GUILDERY_HOME from the
    environment wins, as in every script)."""
    settings = Settings.load(home)
    return {k: settings.get(k) for k in keys}
