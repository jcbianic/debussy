"""_gh_common: what the GitHub reading modules share: the constants of the cache and the archives, the patterns and the small readers of a time and a name."""
from __future__ import annotations

from zoneinfo import ZoneInfo


PARIS = ZoneInfo("Europe/Paris")
CACHE_FILE = "runtime/console-gh.json"   # the last good read: the board's source, reloaded at start
ARCHIVES = "bridge/archives"
