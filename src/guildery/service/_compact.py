"""_compact: bin/compact, the event log turned into reviews the Guildery learns from (reached through `Control.compact`).

  daily [day]        that day (default today, Paris)                    -> memory/log/daily/<day>.md
  weekly [day]       the 7 days ending there                            -> memory/log/weekly/<day>.md + proposals/<day>.json
  production [day]   the production analyst on the 7 days ending there  -> memory/log/production/<day>-p<n>.md
                     + proposals/<day>-p<n>.json (n: the first free that day: a manual run never overwrites the scheduled one)

Each pass first flushes the event log (`bin/observe`) and purges: the Director's console attachments (a day for an upload never
sent, ATTACH_KEEP_DAYS for a message's files unless the message still waits), the verification queue's answers and run logs
(VERIFY_KEEP_DAYS), and the inklyne builders' worktrees whose PR is merged or closed for more than WORKTREE_KEEP_HOURS (clean
ones only: no tracked change, no unpushed commit). Then, unless paused, stopped by the weekly quota, under NO_IMPROVE (weekly and
production only: they write proposals) or, for production, off its cadence (operating/production.json {"every_days": N}, N in
0 1 2 3 7, 0 = off; « Analyser maintenant » leaves runtime/compact/production-manual, which lifts the cadence), it composes a prompt
and starts the session through `guildery spawn` (--force: a few dollars of reflection a day are part of the budget). The numbers are
computed in Python (observe stats, lib/ux.py stats, lib/production.py stats); the model only reads them and writes prose.
"""
from __future__ import annotations

import json
import os
import re
import sys
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from typing import Callable
from zoneinfo import ZoneInfo

from guildery.domain import card_log, postmortem, supervise_caps
from guildery.repository.github import GithubError
from guildery.service import supervision
from guildery.service.switches import Switches

PARIS = ZoneInfo("Europe/Paris")
MODES = ("daily", "weekly", "production")
EVENTS_MAX_BYTES = 150000
BOARD_DAYS = 35
_KEPT = re.compile(r"(live|release|deps|demo|constat|straighten)[-/]")
_STATE_ISO = re.compile(r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z")


class Compact:
    """`run(argv) -> (exit code, stdout + stderr)`, `stdout(argv) -> (exit code, stdout)` and `spawn(argv) -> (exit code, stdout)` are
    the commands of the machine (`spawn` takes `guildery spawn`'s arguments); `home`: the checkout the scripts sit in; `state`:
    GUILDERY_HOME."""

    def __init__(self, *, store, settings, github, git, home: Path, state: Path, clock: Callable[[], datetime],
                 run: Callable[[list], "tuple[int, str]"], stdout: Callable[[list], "tuple[int, str]"], spawn: Callable[[list], "tuple[int, str]"],
                 out: Callable[[str], None], err: Callable[[str], None]):
        self._store, self._s, self._gh, self._git = store, settings, github, git
        self._home, self._state, self._clock, self._run, self._stdout, self._spawn, self.out, self.err = home, state, clock, run, stdout, spawn, out, err
        self.logdir = state / "memory/log"
        self.runtime = Path(settings.get("RUNTIME") or state / "runtime")
        self.logs = Path(settings.get("LOGS") or self.runtime / "logs")
        self.inbox = Path(settings.get("INBOX") or state / "bridge/inbox")

    # ------------------------------------------------------------------ the pass

    def run(self, mode: str, day: str = "") -> int:
        """The exit code of bin/compact: 0 (a skipped pass is not a failed unit), 2 an unknown mode (said after the purges, as
        ever), else `guildery spawn`'s own when it fails. On stdout: the session id, or « skipped: <why> »."""
        day = day or self._clock().astimezone(PARIS).date().isoformat()
        for sub in ("daily", "weekly", "production", "proposals"):
            (self.logdir / sub).mkdir(parents=True, exist_ok=True)
        (self.runtime / "compact").mkdir(parents=True, exist_ok=True)
        self._run([str(self._home / "bin/observe")])   # flush what happened since the last tick
        self._purge_attachments()
        self._purge_verify()
        try:
            self._reap_worktrees()
        except Exception as e:   # a purge never stops the review
            self._log(f"compact worktrees skipped: {e}")
        manual = False
        flag = self.runtime / "compact/production-manual"
        if mode == "production" and flag.exists():
            manual = True
            flag.unlink(missing_ok=True)
        skip = self._skip(mode, manual)
        if skip:
            self._log(f"compact {mode} {day} skipped: {skip}")
            self.out(f"skipped: {skip}")
            return 0
        if mode not in MODES:
            self.err("usage: compact daily|weekly|production [YYYY-MM-DD]")
            return 2
        prompt, out, model, budget, tools = self._compose(mode, day)
        argv = ["spawn", f"compact-{mode}", "--dept", "ops", "--force", "--model", model, "--budget", str(budget),
                *(["--tools", tools] if tools else []), "--prompt-file", str(prompt)]
        code, said = self._spawn(argv)
        if code:
            return code
        sid = said.rstrip("\n")
        self._log(f"compact {mode} {day} → {out} (session {sid})")
        self.out(sid)
        return 0

    def _log(self, text: str) -> None:
        self.logs.mkdir(parents=True, exist_ok=True)
        with open(self.logs / "compact.log", "a", encoding="utf-8") as f:
            f.write(f"{self._clock().astimezone().isoformat(timespec='seconds')} {text}\n")

    def _now(self) -> float:
        return self._clock().timestamp()

    # ------------------------------------------------------------------ purges

    def _purge_attachments(self) -> None:
        """The Director's console attachments: uploads never sent after a day, a message's files after ATTACH_KEEP_DAYS unless the
        message is still waiting for its turn. The message keeps naming the (gone) path."""
        attach = self.inbox / "attachments"
        now = self._now()
        for d in _dirs(attach / ".staging"):
            if now - _mtime(d) > 1440 * 60:
                _rm(d)
        keep = int(self._s.number("ATTACH_KEEP_DAYS", 30) or 30)
        names = None
        for d in _dirs(attach):
            if not d.name.startswith("console-") or (now - _mtime(d)) // 86400 <= keep:
                continue
            if names is None:
                names = self._waiting_messages()
            if f"message_id: {d.name}" in names:
                continue
            _rm(d)
            self._log(f"compact purged {d.relative_to(self._state)}" if d.is_relative_to(self._state) else f"compact purged {d}")

    def _waiting_messages(self) -> set:
        """The `message_id:` lines of the messages in the inbox and the agents' boxes (a message that still waits)."""
        lines: set = set()
        for f in [*sorted(self.inbox.glob("*.md")), *sorted(self.inbox.glob("to-*/*.md"))]:
            try:
                lines.update(f.read_text(errors="replace").split("\n"))
            except OSError:
                continue
        return lines

    def _purge_verify(self) -> None:
        """The verification queue's answers and run logs older than VERIFY_KEEP_DAYS (results/*.json and logs/*.log only, never
        current.json nor queue/: a run in progress, requests waiting their turn)."""
        keep = int(self._s.number("VERIFY_KEEP_DAYS", 30) or 30)
        now, purged = self._now(), 0
        for sub, ext in (("results", ".json"), ("logs", ".log")):
            folder = self.runtime / "verify" / sub
            for f in sorted(folder.glob(f"*{ext}")) if folder.is_dir() else []:
                if f.is_file() and now - _mtime(f) > keep * 1440 * 60:
                    try:
                        f.unlink()
                        purged += 1
                    except OSError:
                        pass
        if purged:
            self._log(f"compact purged {purged} verify results/logs older than {keep} days")

    def _reap_worktrees(self) -> None:
        """Remove the inklyne builders' worktrees (~1.5 GB each with node_modules and .venv) whose PR is MERGED or CLOSED for more
        than WORKTREE_KEEP_HOURS (no PR of that branch still open), and only when clean: no tracked change, no unpushed commit
        (every commit on a remote ref, or HEAD the PR's head or behind it: a merged PR's remote branch is often deleted). Never a
        detached worktree, a branch without a PR, nor a live-*, release-*, deps-*, demo-*, constat-* or straighten-* worktree.
        `git worktree remove` without --force: a refusal is logged and skipped. The local branch stays (bin/build recreates the
        worktree from it). One line per pass."""
        ink = Path(self._s.get("INKLYNE_DIR") or "")
        root = ink / ".claude/worktrees"
        if not root.is_dir():
            return
        hours = self._s.number("WORKTREE_KEEP_HOURS", 24) or 24
        try:
            rows = self._gh.prs(state="all", limit=1000, fields="headRefName,headRefOid,state,mergedAt,closedAt") or []
        except GithubError:
            self._log(f"compact worktrees skipped: cannot list the PRs of {self._s.get('INKLYNE_REPO')}")
            return
        cut = self._now() - hours * 3600
        by_branch: dict = {}
        for r in rows:
            by_branch.setdefault(r.get("headRefName"), []).append(r)
        gone = {}
        for branch, group in by_branch.items():
            if any(r.get("state") == "OPEN" for r in group):
                continue
            stamped = [(_iso_epoch(r.get("mergedAt") or r.get("closedAt")), r) for r in group]
            t, last = max(stamped, key=lambda x: (x[0] is not None, x[0] or 0))
            if t is not None and t < cut:
                gone[branch] = last.get("headRefOid")
        git = self._git(ink)
        n = total = 0
        log_name = f"{hours:g}"
        for path, branch in _worktrees(git.read("worktree", "list", "--porcelain", strip=False), root):
            rel = str(path.relative_to(root))
            oid = gone.get(branch)
            if not oid or not path.is_dir() or _KEPT.match(rel):
                continue
            code, said = self._run(["git", "-C", str(path), "status", "--porcelain", "-uno"])
            if code or said.strip():
                self._log(f"compact worktree kept {rel}: tracked changes")
                continue
            code, said = self._run(["git", "-C", str(path), "rev-list", "--count", "HEAD", "--not", "--remotes"])
            count = said.strip() if code == 0 else "?"
            if count != "0" and self._run(["git", "-C", str(path), "merge-base", "--is-ancestor", "HEAD", oid])[0] != 0:
                self._log(f"compact worktree kept {rel}: unpushed commits ({count})")
                continue
            code, said = self._run(["du", "-sk", str(path)])
            kb = int(said.split()[0]) if code == 0 and said.split()[:1] and said.split()[0].isdigit() else 0
            code, said = self._run(["git", "-C", str(ink), "worktree", "remove", str(path)])
            if code == 0:
                n, total = n + 1, total + kb
            else:
                self._log(f"compact worktree kept {rel}: git refused: {said.strip().replace(chr(10), ' ')}")
        self._run(["git", "-C", str(ink), "worktree", "prune"])
        self._log(f"compact removed {n} inklyne worktrees (PR merged/closed > {log_name} h), {total / 1048576:.1f} GB freed")

    # ------------------------------------------------------------------ skipping

    def _skip(self, mode: str, manual: bool) -> str:
        """Why this pass runs no session, "" when it does. Paused (operating/PAUSE) beats the quota's hard stop; under
        operating/NO_IMPROVE the weekly and production passes write proposals, so they run none (daily, a review with no
        proposal, is unchanged); the production analyst's timer pass also follows its cadence."""
        skip = ""
        sw = Switches(self._state, self._s, self.runtime)
        if sw.on("HARDSTOP"):
            skip = "quota hard-stop"
        if sw.on("PAUSE"):
            skip = "paused"
        if not skip and sw.on("NO_IMPROVE") and mode in ("weekly", "production"):
            skip = sw.refusal("NO_IMPROVE")
        if not skip and mode == "production" and not manual:
            skip = self._cadence()
        return skip

    def _cadence(self) -> str:
        """Why the timer's production pass skips: off, or the last report is younger than N x 24 h - 2 h (a pass a little early
        still runs); "" when it runs."""
        doc = self._store.read(self._state / "operating/production.json")
        every = doc.get("every_days") if isinstance(doc, dict) else None
        every = every if isinstance(every, int) and not isinstance(every, bool) and every in (0, 1, 2, 3, 7) else 1
        if every == 0:
            return "cadence (off)"
        folder = self.logdir / "production"
        stamps = [_mtime(f) for f in folder.glob("*.md")] if folder.is_dir() else []
        if not stamps:
            return ""
        age = int(self._now() - int(max(stamps)))
        if age < every * 86400 - 7200:
            return f"cadence (every {every} day(s), last report {age // 3600} h ago)"
        return ""

    # ------------------------------------------------------------------ the prompt

    def _prompt_file(self, name: str) -> str:
        instance = self._s.get("INSTANCE_DIR")
        if instance and (Path(instance) / "operating/prompts" / f"{name}.md").is_file():
            return (Path(instance) / "operating/prompts" / f"{name}.md").read_text(errors="replace")
        return (self._state / "operating/prompts" / f"{name}.md").read_text(errors="replace")

    def _stats(self, *argv: str) -> str:
        return self._stdout([sys.executable, *argv])[1]

    def _events(self, day: str, n: int) -> str:
        """The raw events of the `n` days ending `day`, oldest first, trimmed to fit a prompt."""
        end = date.fromisoformat(day)
        out = []
        for i in range(n - 1, -1, -1):
            f = self.logdir / "events" / f"{(end - timedelta(days=i)).isoformat()}.jsonl"
            try:
                text = f.read_text(errors="replace")
            except OSError:
                continue
            for line in text.splitlines():
                try:
                    e = json.loads(line)
                except ValueError:
                    continue
                if isinstance(e, dict):
                    e.pop("week_resets", None)
                    if e.get("result") is not None and e.get("result") is not False:
                        e["result"] = e["result"][:160]
                out.append(json.dumps(e, ensure_ascii=False, separators=(",", ":")) + "\n")
        data = "".join(out).encode("utf-8")
        return data[-EVENTS_MAX_BYTES:].decode("utf-8", errors="ignore")

    def _board(self) -> str:
        """The whole Auto-amélioration board: the proposals of the last 35 days, all sources, and his answers."""
        out, now = [], self._now()
        folder = self.logdir / "proposals"
        for f in sorted(folder.glob("*.json")) if folder.is_dir() else []:
            if (now - _mtime(f)) // 86400 >= BOARD_DAYS:
                continue
            try:
                doc = json.loads(f.read_text())
                source = doc.get("source") or "retro"
                for p in doc.get("proposals") or []:
                    out.append(f"- {p['id']} [{source}/{p.get('kind') or 'process'}]: {p['title']}\n")
            except (OSError, ValueError, AttributeError, KeyError, TypeError):
                continue
        lines = []
        for root in (self.inbox, self.inbox / "processed"):   # grep -r on both, the second one inside the first
            for f in sorted(p for p in root.rglob("*") if p.is_file()) if root.is_dir() else []:
                try:
                    text = f.read_text(errors="replace").split("\n")
                except OSError:
                    continue
                if text and text[-1] == "":
                    text.pop()
                keep: set = set()
                for i, line in enumerate(text):
                    if line.startswith("proposal:"):
                        keep.update(range(i, min(i + 4, len(text))))
                lines += [text[i] for i in sorted(keep) if re.match(r"(proposal|answer):", text[i])]
        for i in range(0, len(lines), 2):
            out.append("\t".join(lines[i:i + 2]) + "\n")
        return "".join(out)

    def _bm_cards(self) -> str:
        """The Board Master's open cards by cause (SUP-13): its proposals (memory/log/supervision/proposals.jsonl) whose card is
        armed, not closed (card_log.fold of its journal) and not landed (land.ok): the retro proposes nothing on those causes."""
        open_, titles = self._bm_open()
        if not open_:
            return "(none)\n"
        return ("Do not propose on these causes: the Board Master's card holds each.\n"
                + "".join(f"- {cause}: " + ", ".join(f"{c} « {titles.get(c, '')} »" for c in cs) + "\n" for cause, cs in sorted(open_.items())))

    def _postmortems(self, day: str) -> str:
        """SUP-17: the post-mortems of the 7 days ending `day` in two layers (guildery.domain.postmortem.aggregate): the
        roll-ups sealed then, with their own numbers, then the task-master reports no roll-up covers; a suggestion whose cause
        has an open Board Master card is `covered_by` it (the same map as _bm_cards). JSON, or (none)."""
        docs = []
        for f in sorted((self.logdir / "supervision/postmortems").glob("*.json")):
            try:
                d = json.loads(f.read_text(errors="replace"))
            except (OSError, ValueError):
                continue
            if isinstance(d, dict) and d.get("id") == f.stem:
                docs.append(d)
        end = datetime.combine(date.fromisoformat(day) + timedelta(days=1), datetime.min.time(), PARIS)
        open_, _ = self._bm_open() if docs else ({}, {})
        agg = postmortem.aggregate([d for d in docs if d.get("kind") == "tm"], [d for d in docs if d.get("kind") == "bm"],
                                   end - timedelta(days=7), end, open_causes={c: cs[0] for c, cs in open_.items() if cs})
        if not agg["rollups"] and not agg["uncovered"]:
            return "(none)\n"
        return "```json\n" + json.dumps(agg, ensure_ascii=False, indent=1) + "\n```\n"

    def _bm_open(self) -> tuple[dict, dict]:
        """({cause: [open card]}, {card: title}) of the Board Master's proposals (_bm_cards' doc)."""
        lines = supervision.proposals(self._state)
        cards = {d["card"] for d in lines}
        journals = {}
        for c in cards:
            if not re.fullmatch(r"[A-Za-z0-9._-]{1,80}", c):
                continue
            rows = []
            try:
                text = (self.logdir / "cards" / f"{c}.jsonl").read_text(errors="replace")
            except OSError:
                continue
            for line in text.splitlines():
                try:
                    rows.append(json.loads(line))
                except ValueError:
                    continue
            journals[c] = card_log.fold(rows)
        since = min((str(d.get("at") or "")[:10] for d in lines), default="")
        open_ = supervise_caps.open_cards(lines, journals, supervision.landed_cards(self._state, cards, since))
        return open_, {d["card"]: str(d.get("title") or "") for d in lines}

    def _latest(self, folder: Path, day: str, except_: Path | None = None) -> str:
        """The newest .md there dated on or before `day` (by name), its text, or ""."""
        names = sorted(p for p in folder.glob("*.md")) if folder.is_dir() else []
        found = [p for p in names if p.name[:10] <= day and p != except_]
        return found[-1].read_text(errors="replace") if found else ""

    def _compose(self, mode: str, day: str):
        """(prompt file, report path, model, budget, tools) after writing the prompt under runtime/compact/."""
        bin_, st = self._home / "bin", self._state
        prompt = self.runtime / "compact" / f"{mode}-{day}.prompt.md"
        tools = ""
        if mode == "daily":
            out = f"memory/log/daily/{day}.md"
            journal = st / "memory/journal" / f"{day}.md"
            text = (self._prompt_file("compact-daily")
                    + f"\n## Day\n{day} (Paris). Write `{out}`.\n\n## Stats (computed, trust these numbers)\n```json\n"
                    + self._stats(str(bin_ / "observe"), "stats", day, "1")
                    + "```\n\n## Governor journal for the day\n"
                    + (journal.read_text(errors="replace") if journal.exists() else "(none)\n")
                    + "\n\n## Events (JSON lines, oldest first)\n```\n" + self._events(day, 1) + "```\n")
            # read and write only (what compact-daily.md asks): without bash it writes from the inputs instead of recomputing
            # the day until its cap (proposal 2026-10-22-2).
            model, budget, tools = "default", 2, "read,write"
        elif mode == "weekly":
            out, props = f"memory/log/weekly/{day}.md", f"memory/log/proposals/{day}.json"
            ux = self._stats(str(bin_ / "lib/ux.py"), "stats", day, "7").rstrip("\n") or "{}"
            reviews = ""
            for i in range(6, -1, -1):
                f = self.logdir / "daily" / f"{(date.fromisoformat(day) - timedelta(days=i)).isoformat()}.md"
                if f.exists():
                    reviews += "\n---\n" + f.read_text(errors="replace")
            events = "".join(ln for ln in self._events(day, 7).splitlines(keepends=True)
                             if '"quota.sample"' not in ln and '"host.sample"' not in ln)
            text = (self._prompt_file("compact-weekly")
                    + f"\n## Week\n7 days ending {day} (Paris). Write `{out}` and `{props}`.\n\n## Stats (computed, trust these numbers)\n```json\n"
                    + self._stats(str(bin_ / "observe"), "stats", day, "7")
                    + "```\n\n## Console usage (computed, trust these numbers)\n```json\n" + ux
                    + "\n```\n\n## Daily reviews\n" + reviews
                    + "\n\n## Earlier proposals and the Director's answers\nThe whole board: every proposal file touched in the last 35 days, all sources.\n"
                    + self._board() + "\n## Board Master cards (open, by cause)\n" + self._bm_cards()
                    + "\n## Post-mortems (computed, trust these numbers)\n" + self._postmortems(day)
                    + "\n## Events (JSON lines, oldest first, may be trimmed)\n```\n" + events + "```\n")
            model, budget = "slow", 5
        else:
            # The first n free that day: neither its report nor its prompt (written below, before the session runs) exists yet.
            n = 1
            while (self.logdir / "production" / f"{day}-p{n}.md").exists() or (self.runtime / f"compact/production-{day}-p{n}.prompt.md").exists():
                n += 1
            out, props = f"memory/log/production/{day}-p{n}.md", f"memory/log/proposals/{day}-p{n}.json"
            prompt = self.runtime / f"compact/production-{day}-p{n}.prompt.md"
            note = self.runtime / "compact/production-note.txt"
            stats = self._stdout([sys.executable, str(bin_ / "lib/production.py"), "stats", day, "7"])
            text = (self._prompt_file("production-analyst")
                    + f"\n## Run\nPass {n} of {day} (Paris), on the 7 days ending that day. Write `{out}` and `{props}`; proposal ids `{day}-p{n}-<k>`.\n"
                    + "\n## Production stats (computed by bin/lib/production.py, trust these numbers)\n```json\n"
                    + (stats[1] if stats[0] == 0 else "{}\n")
                    + "```\n\n## Note from the Director\n"
                    + (note.read_text(errors="replace") if note.exists() and note.stat().st_size else "(none: the scheduled pass)\n")
                    + "\n\n## Last weekly retro\n" + (self._latest(self.logdir / "weekly", day) or "(none)\n")
                    + "\n\n## Previous production report\n"
                    + (self._latest(self.logdir / "production", day, st / out) or "(none)\n")
                    + "\n\n## The board and the Director's answers\nEvery proposal file touched in the last 35 days, all sources.\n"
                    + self._board())
            self._store.write(prompt, text)
            note.unlink(missing_ok=True)   # read once: a later pass, scheduled or not, starts without it
            return prompt, out, "slow", 3, ""
        self._store.write(prompt, text)
        return prompt, out, model, budget, tools


# ---------------------------------------------------------------------- helpers

def _mtime(p: Path) -> float:
    try:
        return p.stat().st_mtime
    except OSError:
        return 0.0


def _dirs(p: Path) -> list:
    try:
        return sorted(d for d in p.iterdir() if d.is_dir() and not d.is_symlink())
    except OSError:
        return []


def _rm(p: Path) -> None:
    import shutil
    shutil.rmtree(p, ignore_errors=True)


def _iso_epoch(s) -> float | None:
    if not isinstance(s, str) or not _STATE_ISO.fullmatch(s):
        return None
    return datetime.strptime(s, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc).timestamp()


def _worktrees(porcelain: str, root: Path) -> list:
    """(path, branch) of the worktrees under `root` that are on a branch (a detached one is never touched)."""
    out, path, branch = [], None, ""
    for line in [*porcelain.split("\n"), ""]:
        if line.startswith("worktree "):
            path, branch = Path(line[9:]), ""
        elif line.startswith("branch refs/heads/"):
            branch = line[18:]
        elif not line:
            if path is not None and branch and str(path).startswith(str(root) + "/"):
                out.append((path, branch))
            path, branch = None, ""
    return out
