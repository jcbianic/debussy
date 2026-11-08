"""_aftermath — what follows the end of a run, as a table by role (ADR 0013 D10). Internal to the session module.

`Aftermath.ended(entry, run, runs)` runs every reaction of REACTIONS whose rule matches the session and its ended run, in the
table's order; a reaction that fails is one line to `warn`, never a stop of the others nor of the settle. `alert(entry, run,
cost)` is the budget alert alone, which also fires while a run goes (the check of a live run).

  budget-alert     a run past its session's alert_usd: one mail to the governor, once per run (the run goes on)
  context-warning  a conversation turn past CONTEXT_WARN_PCT of its window: the Director is told once, in the conversation
  turn-cut         a governor conversation turn stopped by its cap with messages still in its box: one mail to the governor
  tick-followup    the governor, a department head, the committee: the Director waits on the reply, `bin/tick --followup` now
  auto-review      a builder ended done in a worktree of bin/build: `bin/pr-review <pr>` now, when the PR is unreviewed (a cloud
                   builder's worktree first follows origin/<branch>: the review needs what the cloud pushed; one that cannot: none)

Ported from service/_followups.py (`Followups.ended`, `warn_context`, `cut_turn`, `auto_review`), service/sessions.py
(`_alert_governor`) and service/_cloud.py (the follow of a cloud builder's end). Every command of the Guildery goes through
the injected `shell(argv) -> (code, output)`.
"""
from __future__ import annotations

import re
import subprocess
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Callable, Optional, Sequence

from guildery.domain import limits
from guildery.domain.session_gates import Capacity
from guildery.domain.session_ledger import Run, SessionEntry
from guildery.repository.github import Github, GithubError
from guildery.repository.settings import Settings
from guildery.repository.state_store import StateStore

_REVIEW = re.compile(r"\s*#*\s*Guildery review", re.I)
REVIEW_LOCK_WAIT_S = 120


def run_shell(argv: list, env: Optional[dict] = None) -> "tuple[int, str]":
    """A command of the Guildery (bin/tick, bin/pr-review): (exit code, stdout + stderr); (127, "") when it cannot run."""
    try:
        p = subprocess.run(argv, capture_output=True, text=True, stdin=subprocess.DEVNULL, env=env)
        return p.returncode, (p.stdout or "") + (p.stderr or "")
    except OSError:
        return 127, ""


def is_build(role: str) -> bool:
    return role == "build" or role.startswith("build-")


def num_text(x) -> str:
    return "null" if x is None else (str(int(x)) if float(x) == int(x) else repr(float(x)))


def usd(x: float) -> str:
    return f"{num_text(round(x * 100) / 100)} $"


@dataclass(frozen=True)
class Places:
    """Where the reactions write and read: the home, the tree whose bin/ holds the scripts, runtime/, runtime/logs/, the
    mailboxes, bridge/inbox and bridge/outbox."""
    home: Path
    code: Path
    runtime: Path
    logs: Path
    mail: Path
    inbox: Path
    outbox: Path

    @classmethod
    def of(cls, settings: Settings, home: Path, code: Path) -> "Places":
        runtime = Path(settings.get("RUNTIME") or home / "runtime")
        return cls(home, code, runtime, Path(settings.get("LOGS") or runtime / "logs"),
                   Path(settings.get("MAILBOXES") or runtime / "mailboxes"), Path(settings.get("INBOX") or home / "bridge/inbox"),
                   Path(settings.get("OUTBOX") or home / "bridge/outbox"))


class Aftermath:
    """`capacity()`: the pool as the gates see it (workers, cap, saturation); `busy(pr, worktree)`: the sessions running for
    that PR's review or in that worktree ("" none)."""

    def __init__(self, state: StateStore, settings: Settings, places: Places, *, clock: Callable[[], datetime],
                 sleep: Callable[[float], None], shell: Callable[..., "tuple[int, str]"], github: Optional[Github],
                 git: Callable, capacity: Callable[[], Capacity], busy: Callable[[int, str], str],
                 warn: Callable[[str], None]):
        self._state, self._settings, self._at = state, settings, places
        self._clock, self._sleep, self._shell, self._github, self._git = clock, sleep, shell, github, git
        self._capacity, self._busy, self._warn = capacity, busy, warn

    def ended(self, entry: SessionEntry, run: Run, runs: Sequence[Run]) -> list[str]:
        """Every reaction whose rule matches, in order; the names of those that ran."""
        done = []
        for name, rule, react in REACTIONS:
            if not rule(entry, run):
                continue
            try:
                react(self, entry, run, runs)
                done.append(name)
            except Exception as e:   # noqa: BLE001  (a reaction never stops the others nor the settle)
                self._warn(f"aftermath {name} of {entry.name or entry.id[:8]}: {e}")
        return done

    def alert(self, entry: SessionEntry, run: Run, cost: float) -> None:
        """A run past its alert: one mail to the governor, who decides; the run goes on."""
        items = list(entry.items)
        who = entry.name or entry.id[:8]
        text = (f"{entry.role} (session {who}{', ' + ', '.join(items) if items else ''})"
                f" a passé {usd(entry.alert_usd or 0)}, à {usd(cost)} ; continue sauf si tu le stoppes (`debussy session stop {who}`)."
                + (f" Arrêt de sécurité à {usd(entry.budget_usd)}." if entry.budget_usd else " Aucun arrêt de sécurité."))
        self._state.post(self._at.mail / "governor", "budget", text, f"budget-alert-{run.id[:8]}", headers={"at": self._now()})

    # ------------------------------------------------------------------ the reactions

    def _budget_alert(self, entry: SessionEntry, run: Run, runs: Sequence[Run]) -> None:
        cost = run.cost_usd or 0.0
        if limits.budget_alert(cost, entry.alert_usd, run.budget_alert is not None):
            self.alert(entry, run, cost)

    def _warn_context(self, entry: SessionEntry, run: Run, runs: Sequence[Run]) -> None:
        """Past CONTEXT_WARN_PCT of the model's window, tell the Director once, in the conversation itself."""
        ctx, win = run.context_tokens or 0, run.context_window or 0
        if win <= 0:
            return
        pct = int(ctx * 100 // win)
        warn_pct = int(self._settings.number("CONTEXT_WARN_PCT", 50))
        before = [r for r in runs if r.n == run.n - 1]
        prev = int((before[0].context_tokens or 0) * 100 // before[0].context_window) if before and (before[0].context_window or 0) > 0 else 0
        if not (pct >= warn_pct and prev < warn_pct):
            return
        thread = entry.thread
        model = run.model_id or entry.model
        files = [f for f in (self._at.inbox / "processed").glob("*.md") if f"thread: {thread}" in _lines(f)]
        newest = max(files, key=lambda f: f.stat().st_mtime, default=None)
        console = newest is not None and any(re.match(r"channel:\s*console", l) for l in _lines(newest))
        tail = ("Démarre une nouvelle conversation (＋ Nouvelle conversation)." if console
                else "Démarre une nouvelle conversation : ＋ dans la console, ou écris `/new` ici.")
        body = (f"⚠️ Cette conversation remplit {pct} % du contexte de {model} ({int(ctx) // 1000}k sur {int(win) // 1000}k tokens) : "
                f"chaque réponse relit tout cet historique, elle devient plus lente et plus chère. {tail}")
        headers = {"thread": thread, "channel": "console" if console else "", "ping": "false", "context": pct}
        self._state.post(self._at.outbox, "guildery", body, "context-warning", headers=headers)

    def _cut_turn(self, entry: SessionEntry, run: Run, runs: Sequence[Run]) -> None:
        """A governor turn stopped by its cap: its messages stay in bridge/inbox/to-governor/, one mail hands the reply it owes
        to the next ops run (governor.md § Ops runs)."""
        if run.budget_exceeded is None:
            return
        thread, box = entry.thread, self._at.inbox / "to-governor"
        msgs = sorted((f for f in box.glob("*.md") if f"thread: {thread}" in _lines(f)), key=lambda f: f.stat().st_mtime) if box.is_dir() else []
        if not msgs:
            return
        lines = [f"Tour de conversation du gouverneur coupé à son plafond, ses messages pas encore rangés : session {entry.id}"
                 f" ({usd(run.budget_exceeded)} sur {usd(entry.budget_usd or 0)}), fil `{thread}`. Sa réponse est due, sauf si elle est"
                 " déjà dans bridge/outbox/ (governor.md § Ops runs). Ses messages, encore dans la boîte :"]
        home = self._at.home
        for m in msgs:
            meta, _ = self._state.frontmatter(m.read_text(errors="replace"))
            console = any(re.match(r"channel:\s*console", l) for l in _lines(m))
            lines.append(f"- `{m.relative_to(home) if m.is_relative_to(home) else m}` "
                         f"(message_id: {meta.get('message_id') or '?'}{', channel: console' if console else ''})")
        self._state.post(self._at.mail / "governor", "budget", "\n".join(lines), f"turn-cut-{run.id[:8]}", headers={"at": self._now()})

    def _followup(self, entry: SessionEntry, run: Run, runs: Sequence[Run]) -> None:
        self._shell([str(self._at.code / "bin/tick"), "--followup"])

    def _auto_review(self, entry: SessionEntry, run: Run, runs: Sequence[Run]) -> None:
        """A builder done in a worktree of bin/build: its open PR onto release/* gets `bin/pr-review` now, when no Guildery
        review is newer than its last commit, no session runs in the worktree, the pool has room and the machine keeps up.
        Anything else starts nothing (bin/sweep and the governor stay the fallback); tick.log says what it did."""
        root = self._settings.get("PRODUCT_DIR").rstrip("/") + "/.claude/worktrees/"
        wt = (entry.cwd or "").rstrip("/")
        if not wt.startswith(root) or len(wt) <= len(root) or self._github is None:
            return
        branch = wt[len(root):]
        if entry.backend == "claude-cloud":
            err = self._git(entry.cwd).follow(branch)
            if err:
                return self._log(f"review.auto: build {entry.id[:8]} ({branch}): {err}: no review, left to bin/sweep")

        def note(text: str) -> None:
            self._log(f"review.auto: build {entry.id[:8]} ({branch}): {text}")
        deadline = self._clock().timestamp() + REVIEW_LOCK_WAIT_S
        while True:   # one check at a time: two builders ending together don't both take the last slot
            with self._state.lock(self._at.runtime / "auto-review.lock", wait=False) as held:
                if held:
                    self._review(entry, wt, branch, note)
                    return
            if self._clock().timestamp() >= deadline:
                note("lock busy, left to bin/sweep")
                return
            self._sleep(1)

    def _review(self, entry: SessionEntry, wt: str, branch: str, note: Callable[[str], None]) -> None:
        cap = self._capacity()
        if cap.workers >= cap.cap:
            return note(f"cap full ({cap.workers}/{cap.cap} chantiers), left to bin/sweep")
        if cap.saturation:
            return note(f"machine saturée ({cap.saturation}), left to bin/sweep")
        try:
            prs = self._github.prs(head=branch, state="open", fields="number,baseRefName")
        except GithubError:
            return note("gh pr list failed, left to bin/sweep")
        pr = next((p["number"] for p in prs if str(p.get("baseRefName") or "").startswith("release/")), None)
        if pr is None:
            return note("no open PR onto release/*")
        try:
            view = self._github.pr(pr, "commits,comments")
        except GithubError:
            return note(f"gh pr view {pr} failed, left to bin/sweep")
        commits = (view or {}).get("commits") or []
        commit_at = (commits[-1].get("committedDate") if commits else "") or ""
        if not commit_at:
            return note(f"PR #{pr} has no commit")
        reviews = [c.get("createdAt") for c in (view or {}).get("comments") or [] if _REVIEW.match(c.get("body") or "")]
        if reviews and _epoch(reviews[-1]) >= _epoch(commit_at):
            return note(f"PR #{pr} already reviewed since its last commit")
        busy = self._busy(pr, wt)
        if busy:
            return note(f"PR #{pr}: {busy} running in the worktree")
        code, out = self._shell([str(self._at.code / "bin/pr-review"), str(pr)])
        lines = out.strip().splitlines() or [""]
        if code:
            return note(f"bin/pr-review {pr} refused, left to bin/sweep: {lines[-1]}")
        sid = lines[-1]
        note(f"PR #{pr} unreviewed since {commit_at}: bin/pr-review {pr} → review-{pr} {sid[:8]}")
        self._state.log("review.auto", pr=pr, branch=branch, build=entry.id, session=sid, commit_at=commit_at)

    # ------------------------------------------------------------------ internal

    def _now(self) -> str:
        return self._clock().isoformat(timespec="seconds")

    def _log(self, text: str) -> None:
        """One line in runtime/logs/tick.log."""
        self._at.logs.mkdir(parents=True, exist_ok=True)
        with open(self._at.logs / "tick.log", "a", encoding="utf-8") as f:
            f.write(f"{self._now()} {text}\n")


def _thread(entry: SessionEntry, run: Run) -> bool:
    return bool(entry.thread)


# (name, rule(entry, ended run), reaction), run in this order.
REACTIONS: tuple = (
    ("budget-alert", lambda e, r: e.alert_usd is not None, Aftermath._budget_alert),
    ("context-warning", _thread, Aftermath._warn_context),
    ("turn-cut", lambda e, r: bool(e.thread) and e.role == "governor", Aftermath._cut_turn),
    ("tick-followup", lambda e, r: e.role in ("governor", "committee") or e.role.startswith("dept-"), Aftermath._followup),
    ("auto-review", lambda e, r: is_build(e.role) and r.status == "done", Aftermath._auto_review),
)


def _lines(path: Path) -> list[str]:
    try:
        return path.read_text(errors="replace").splitlines()
    except OSError:
        return []


def _epoch(text: str) -> float:
    try:
        return datetime.fromisoformat(text.replace("Z", "+00:00")).timestamp()
    except ValueError:
        return 0.0
