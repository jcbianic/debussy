"""publication: the publish gates of a merged release, followed until it is live.

A release merged into main goes through the gates of operating/pipeline.json (`release_model.gate_state`: the four by default): merged -> packages
pushed (the GitHub release draft ship.sh creates once the images are pushed) -> published (the draft made public after the deploy) -> live (the
notes page carries `data-version="<x.y.z>"`). The release's archive (`bridge/archives/<v>.release.json`) keeps the UTC instant of each gate crossed
(`gates`) and the last look that found the next one still closed (`gates_checked`). An auto lot has no gates. What a pass decides is
`release_publication.cross` (pure); this reads the archives and GitHub's releases, reads the page once when a release waits only for `live`, writes
the archives back, records each gate crossed as a `release.gate` event and, at `live`, posts the gates' times in the release's conversation (a console
message filed straight into outbox/sent: nothing to send, no wake).

  pending()    (version, archive) of the releases merged into main with a gate still open
  refresh()    one pass over them; False when a pass already runs, or when nothing is open

An error of gh changes nothing; an unreadable page leaves `live` and `gates_checked` as they were. The notes page (`page`) and the clock are
passed in; the real page is `fetch_page` (the URL is RELEASE_NOTES_URL).
"""
from __future__ import annotations

import os
import threading
from datetime import datetime, timezone
from pathlib import Path
from typing import Callable, Mapping
from urllib.request import Request, urlopen

from guildery.domain.moment import z
from guildery.domain.release_model import gate_state
from guildery.domain.release_publication import announcement, cross
from guildery.repository.github import Github, GhCli
from guildery.repository.settings import Settings
from guildery.repository.state_store import StateStore
from guildery.service._threads import Threads
from guildery.service.ledger import Ledger

ARCHIVES = "bridge/archives"
PAGE_MAX = 4 * 1024 * 1024
RELEASES_PER_PAGE = 20


def fetch_page(url: str) -> str | None:
    """The HTML of the notes page, None when it cannot be read."""
    try:
        with urlopen(Request(url, headers={"User-Agent": "guildery-console"}), timeout=20) as r:
            return r.read(PAGE_MAX).decode("utf-8", "replace")
    except (OSError, ValueError):
        return None


class Publication:
    """Public verbs: pending and refresh."""

    def __init__(self, store: StateStore, settings: Settings, github: Github, ledger: Ledger, *, home: Path | str, repo: str,
                 page: Callable[[str], str | None] = fetch_page, clock: Callable[[], datetime] | None = None):
        self._store, self._settings, self._github, self._ledger = store, settings, github, ledger
        self._home, self._repo, self._page = Path(home), repo, page
        self._clock = clock or (lambda: datetime.now(timezone.utc))
        self._threads = Threads(store, settings, home=self._home, clock=self._clock)
        self._lock = threading.Lock()   # one pass at a time

    @classmethod
    def for_tree(cls, code_root: Path | str, environ: Mapping[str, str] | None = None) -> "Publication":
        """The service on the real adapters: guildery.conf of the tree `code_root` (its GUILDERY_HOME the state), the product's repository by `gh`."""
        env = dict(os.environ if environ is None else environ)
        settings = Settings.load(Path(code_root), env)
        state = Path(settings.get("GUILDERY_HOME") or code_root)
        repo = settings.get("INKLYNE_REPO")
        return cls(StateStore(state), settings, GhCli(repo, timeout=30, ttl=0), Ledger.for_tree(code_root, env), home=state, repo=repo)

    def pending(self) -> list[tuple[str, dict]]:
        """(version, record) of the releases (not the auto lots) merged into main with a gate still open."""
        pipeline = self._store.read("operating/pipeline.json")
        out = []
        for p in sorted((self._home / ARCHIVES).glob("*.release.json")):
            rec = self._store.read(p)
            if isinstance(rec, dict) and gate_state(pipeline, rec).pending:
                out.append((p.name.removesuffix(".release.json"), rec))
        return out

    def refresh(self) -> bool:
        """One pass over the open gates. False when a pass already runs, or when there is nothing to do."""
        if not self._lock.acquire(blocking=False):
            return False
        try:
            if recs := self.pending():
                self._pass(recs)
                return True
            return False
        finally:
            self._lock.release()

    # ------------------------------------------------------------------ internal

    def _pass(self, recs: list[tuple[str, dict]]) -> None:
        try:
            rels = {r.get("tag_name"): r for r in self._github.api(f"repos/{self._repo}/releases?per_page={RELEASES_PER_PAGE}") or []}
        except Exception:   # noqa: BLE001 : an error of gh changes nothing
            return
        pipeline = self._store.read("operating/pipeline.json")
        url = self._settings.get("RELEASE_NOTES_URL")
        read: list[str | None] = []   # the page, read at most once per pass and only when a release waits for `live`

        def page() -> str | None:
            if not read:
                read.append(self._page(url))
            return read[0]
        now = self._clock()
        for v, rec in recs:
            done = cross(pipeline, v, rec, rels.get(f"v{v}") or {}, now, page)
            self._store.write(f"{ARCHIVES}/{v}.release.json", done.record)
            for gate, at, minutes in done.gates:
                self._ledger.record("release.gate", version=v, gate=gate, at=at, minutes=minutes)
            if any(g == "live" for g, _, _ in done.gates):
                self._announce(v, done.record, url, pipeline)

    def _announce(self, v: str, rec: dict, url: str, pipeline) -> None:
        """The gates' times of a release now live: a console message in its conversation, filed straight into outbox/sent/."""
        head = {"thread": self._threads.current(f"release-{v}"), "release": v, "channel": "console", "at": z(self._clock())}
        self._store.post(self._home / "bridge/outbox/sent", "console", announcement(v, rec, gate_state(pipeline, rec).gates, url), f"gates-{v}", head)
