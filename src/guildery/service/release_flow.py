"""release_flow: the life of a product release, as the console reads and drives it.

One service for what the console's gateway spread over a dozen modules: the board (`list`), one release
(`view`, `pull`) and the Director's commands on a release (`command`): the plan, a new release, the grill
(answer, "show me", free message), the review's findings, the release's own line (its switch). The reads
are computed from the state files: the GitHub cache `runtime/console-gh.json` (the console's loop writes it),
the plan `operating/release-plan.json`, the archives `bridge/archives/*.release.json`, the conversation
(`bridge/inbox`, `bridge/outbox`), the sessions (`Sessions.list`), the step files (`bridge/grills`,
`bridge/release-reviews`, `bridge/straighten`), the stacks and the make ci queue (`runtime/`). The scans
themselves (bin/grill, bin/release-review, bin/straighten...) are scripts: this service only reads their files.
Reading GitHub again and archiving what was merged is `refresh()` (`_gh_sync.GhSync`: the releases, the auto and deps lots, the roadmap, the
cache file); `pull(..., diff=ctx)` reads a PR's diff from the product's checkout.

`ReleaseFlow` is only the facade: it builds the state (store, settings, GitHub, clock, locks, memo) and delegates, each part holding the
facade as its owner (`self._o`) to read that state: `_release_board` (the board: reads, memo, rows, order, plan, archives, gates),
`_release_sheet` + `_release_ship` (one release's sheet and its ship checks), `_release_pull` (a PR and the page's sections),
`_release_commands` (plan, new release, review, verdict, merge), `_release_dialogue` (grill, asks, mail), `_release_lines` (the
production lines); `_release_common` holds what they share.

Results are plain JSON-shaped dicts named as the contract's views (the gateway validates them); a refused
command raises `ReleaseRefused(code, message, field)`, the caller maps the code to its status
(invalid, conflict, unavailable). Nothing here reads the environment, the system clock or a subprocess:
the ports (store, settings, GitHub, sessions, wake, refresh, departments, policy, clocks) are passed in (`for_tree` is the one place that builds the real ones).
"""
from __future__ import annotations

import threading
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable, Iterable

from guildery.domain.policy import Policy
from guildery.repository.git import Git
from guildery.repository.github import GhCli, Github
from guildery.repository.settings import Settings
from guildery.repository.state_store import StateStore
from guildery.service._gh_sync import GhSync
from guildery.service._release_board import Board
from guildery.service._release_commands import Commands
from guildery.service._release_common import _Board, ReleaseRefused
from guildery.service._release_dialogue import Dialogue
from guildery.service._release_lines import ProdLines
from guildery.service._release_pull import Pulls
from guildery.service._release_sheet import Sheet
from guildery.service.sessions import Sessions


KINDS = ("release-plan-add", "release-plan-order", "release-new", "grill-answer", "grill-visual", "grill-message",
         "review-answer", "line-set", "pr-verdict", "ship-merge", "ask-answer", "ask-brief", "mail-send")   # the command kinds `command` serves


def _no_clock() -> float:
    raise RuntimeError("ReleaseFlow needs a monotonic clock (monotonic=...) to guard duplicates")


class ReleaseFlow:
    """Public verbs: list, view, pull, lines, command (the kinds it serves are `KINDS`), refresh and forget."""

    def __init__(self, store: StateStore, settings: Settings, github: Github, sessions: Sessions, *, home: Path | str, repo: str,
                 policy: Policy, departments: Callable[[], Iterable[str]], wake: Callable[[], None], refresh: Callable[[], str] | None = None,
                 git: Git | None = None, clock: Callable[[], datetime] | None = None, monotonic: Callable[[], float] | None = None):
        self._store, self._settings, self._github, self._sess = store, settings, github, sessions
        self._home, self._repo = Path(home), repo
        self._runtime = self._home / "runtime"
        self._policy, self._departments, self._wake = policy, departments, wake
        self._clock = clock or (lambda: datetime.now(timezone.utc))
        self._mono = monotonic or _no_clock
        self._memo: dict[tuple, tuple[float, Any]] = {}   # the board (by the cache's and the plan's stamps), a shape gate's reads of GitHub
        self._lock = threading.Lock()         # one write at a time, and the duplicate guard with it
        self._launch = threading.Lock()       # one launch of a release at a time (GitHub calls can be long)
        self._merging = threading.Lock()      # one merge at a time, and only it: the other commands do not wait for it
        self._recent: dict[tuple, float] = {}
        self._sheets = Sheet(self)
        self._boards = Board(self)
        self._pulls = Pulls(self)
        self._cmds = Commands(self)
        self._dialogue = Dialogue(self)
        self._prodlines = ProdLines(self)
        inklyne = settings.get("INKLYNE_DIR")
        self._sync = GhSync(store, settings, github, git if git is not None else Git(inklyne, timeout=90) if inklyne else None, home=self._home,
                            repo=repo, sessions=self._boards.sessions, ci_runs=self._sheets.ci_runs, departments=departments, wake=wake, forget=self.forget,
                            clock=self._clock, monotonic=monotonic)
        self._refresh = refresh or (lambda: self.refresh())
        self._handlers: dict[str, Callable[[dict], dict]] = {
            "release-plan-add": self._cmds.plan_add, "release-plan-order": self._cmds.plan_order, "release-new": self._cmds.new,
            "grill-answer": self._dialogue.grill_answer, "grill-visual": self._dialogue.grill_visual, "grill-message": self._dialogue.grill_message,
            "review-answer": self._cmds.review_answer, "line-set": self._prodlines.line_set, "pr-verdict": self._cmds.pr_verdict, "ship-merge": self._cmds.ship_merge,
            "ask-answer": self._dialogue.ask_answer, "ask-brief": self._dialogue.ask_brief, "mail-send": self._dialogue.mail_send,
        }

    @classmethod
    def for_tree(cls, store: StateStore, settings: Settings, sessions: Sessions, *, home: Path | str, wake: Callable[[], None],
                 gh_timeout_s: float = 30) -> "ReleaseFlow":
        """The service on the real adapters of the state `home` (the caller's `store` and `settings`, already built): the product's
        repository (INKLYNE_REPO) by `gh` of the PATH, never cached, and its checkout (INKLYNE_DIR) by git; the policy
        (operating/workflows.json, model-policy.json, proofs.json), the departments (the ROSTER, read again at each ask) and the
        monotonic clock are the state's own. `wake` asks the tick to run now; `sessions` is the caller's."""
        workflows = store.read("operating/workflows.json") or settings.operating("workflows")
        policy = Policy.from_docs(workflows, settings.operating("model-policy") or {}, store.read("operating/proofs.json") or settings.operating("proofs"))
        roster = lambda: (store.read(settings.get("ROSTER")) if settings.get("ROSTER") else None) or {}   # noqa: E731  read again at each ask
        repo = settings.get("INKLYNE_REPO")
        return cls(store, settings, GhCli(repo, timeout=gh_timeout_s, ttl=0), sessions, home=home, repo=repo, policy=policy,
                   departments=lambda: {d["id"] for d in roster().get("departments", []) if isinstance(d, dict) and d.get("id")},
                   wake=wake, monotonic=lambda: time.monotonic())

    def command(self, kind: str, payload: dict) -> dict:
        """Run one release command; the receipt's fields (`task`). Raises ReleaseRefused, writing nothing."""
        handler = self._handlers.get(kind)
        if handler is None:
            raise ReleaseRefused("unsupported", f"commande de release non servie ({kind})")
        return handler(payload)

    def list(self) -> dict:
        """The board: {base, next, releases}: the shipped (oldest first), the open ones, then the planned."""
        return self._boards.board(self._open())[0]

    def view(self, ident: str) -> dict | None:
        """One release: its row and its sections (scope, grill, build, review, straighten, ci, notes, ship, facts);
        a shipped or planned one has no live view (post-mortem and cost from its archive). None: unknown."""
        return self._boards.one(ident)

    def pull(self, ident: str, n: int, *, diff: str | None = None) -> dict | None:
        """One PR of an open release (None when it is not one of its PRs): the PR, its reason, CI, TL;DR, review,
        Director's verdict, sessions, demos, stack and the issues it answers. With `diff` (`3`, `fn` or `all`: the context lines), its patch instead,
        read from the product's checkout: {n, sha, base, ctx, files: [{path, status, additions, deletions, hunks}]} or {error}."""
        return self._pulls.one(ident, n, diff=diff)

    def refresh(self, wait: bool = True) -> str:
        """Read GitHub again: the releases, the auto and deps lots, the roadmap; park what was merged into main; rewrite `runtime/console-gh.json`.
        The error of the read, "" when it succeeded (the last good file is then kept). A read already under way: `wait` makes this one follow it,
        otherwise it answers "" at once (the loop's read is not queued)."""
        return self._sync.refresh(wait)

    def forget(self) -> None:
        """Forget what was computed (the next read recomputes it): a test, or a write that changes what a read shows."""
        self._memo.clear()

    def _open(self) -> _Board:
        return self._boards.open()

    def _view(self, rel: dict, msgs: list[dict], stks: list[dict], running: set, sess: list[dict], others: list[dict]) -> dict:
        """One release as the page shows it: GitHub's row of it and each step's view (a lot: its review and its Livraison only)."""
        return self._sheets.view(rel, msgs, stks, running, sess, others)

    def lines(self) -> list[dict]:
        """The production line of each open release or lot, `release:<version>`: {line, label, enabled, since, text}; a line is stopped by
        its flag operating/RELEASE_OFF/<version> (`since`: the flag's time, UTC; `text`: its first line, the motive)."""
        return self._prodlines.read()
