"""_tick_pass — what the steps of one pass of the heartbeat share (private to `heartbeat`).

A `Pass` is one run of bin/tick (or of the part of it that is ported): the clock of its start (`tick_at`, taken once the
tick holds its lock: the throttled steps compare their stamps with it), whether it is a `--followup` or a `--dry-run`, and
the four things every step does: say its line (`step`), write its log line (`log`), act (`mkdir`, `mv`, `rm`, `touch`,
`write`, `done`) and keep what the bash that follows needs to know (`export`).

The dry run is the tick's own (bin/tick header): one line per step, the guard as evaluated, then, indented, the acts and the
log lines the step would write, no timestamp; nothing is written, no child that acts runs. The format of an act is bin/tick's
`act`: its words joined by a space, paths relative to the home (`bin/<x>` for a script), the tick's clock as `@<tick>` and
a stamp as `<now>`; a newline `\\n`.

The step clock (proposal 2026-10-27-d3) is bin/tick's: runtime/tick.step holds `<start>\\t<step id>`, and a step that lasted
over STEP_SLOW_S, up to the next step or the pass's end, is one tick.log line `step <id> <s> s`.
"""
from __future__ import annotations

import re
import shlex
import time
import os
from datetime import datetime, timezone
from pathlib import Path
from dataclasses import dataclass, field
from typing import Any, Callable, Mapping, TextIO

from guildery.repository.settings import Settings
from guildery.repository.state_store import PARIS, StateStore
from guildery.service.switches import Switches

STEP_SLOW_S = 30
_STAMP = re.compile(r"[0-9]{8}T[0-9]{6}")
STOP = 10   # the exit status of a run that ends the tick (bin/tick's `exit 0` inside a step)


class Pass:
    def __init__(self, *, home: Path, code: Path, bin_dir: Path, settings: Settings, store: StateStore, out: TextIO,
                 tick_at: int, dry: bool = False, followup: bool = False, clock: Callable[[], datetime] | None = None):
        self.home, self.code, self.bin = Path(home), Path(code), Path(bin_dir)
        self.settings, self.store, self.out = settings, store, out
        self.tick_at, self.dry, self.followup = tick_at, dry, followup
        self.clock = clock or (lambda: datetime.now(PARIS))
        g = settings.get
        self.runtime = Path(g("RUNTIME") or self.home / "runtime")
        self.logs = Path(g("LOGS") or self.runtime / "logs")
        self.inbox = Path(g("INBOX") or self.home / "bridge/inbox")
        self.outbox = Path(g("OUTBOX") or self.home / "bridge/outbox")
        self.mailboxes = Path(g("MAILBOXES") or self.runtime / "mailboxes")
        self.switches = Switches(self.home, settings, self.runtime)
        self.exported: dict[str, str] = {}
        self._step_clock = self.runtime / "tick.step"

    # ----------------------------------------------------------------- lines

    def say(self, line: str) -> None:
        self.out.write(line + "\n")
        self.out.flush()

    def iso(self) -> str:
        return self.clock().isoformat(timespec="seconds")

    def log(self, text: str) -> None:
        """One line of runtime/logs/tick.log; a dry run prints it indented instead."""
        if self.dry:
            return self.say(f"    log: {text}")
        self.append_log(f"{self.iso()} {text}")

    def append_log(self, line: str) -> None:
        self.logs.mkdir(parents=True, exist_ok=True)
        with open(self.logs / "tick.log", "a", encoding="utf-8") as f:
            f.write(line.rstrip("\n") + "\n")

    def step(self, text: str) -> None:
        """A step's line: printed in a dry run; else it starts the step's clock (a line that begins with a space is not a step)."""
        if self.dry:
            return self.say(text)
        if text.startswith(" "):
            return
        self.step_done()
        try:
            self.runtime.mkdir(parents=True, exist_ok=True)
            self._step_clock.write_text(f"{int(time.time())}\t{text.split(':')[0]}\n")
        except OSError:
            pass

    def step_done(self) -> None:
        """The step that was running ends: a slow one is told in the log."""
        try:
            t0, _, ident = self._step_clock.read_text().rstrip("\n").partition("\t")
        except OSError:
            return
        now = int(time.time())
        if t0.isdigit() and now - int(t0) > STEP_SLOW_S:
            self.append_log(f"{self.iso()} step {ident} {now - int(t0)} s")
        self._step_clock.unlink(missing_ok=True)

    # ------------------------------------------------------------------ acts

    def act(self, *words: Any) -> None:
        """What a dry run prints for an act (bin/tick's `act`)."""
        s = " ".join(str(w) for w in words)
        s = s.replace(f"{self.bin}/", "bin/").replace(f"{self.home}/", "").replace("\n", "\\n")
        s = s.replace(f"@{self.tick_at}", "@<tick>")
        self.say("    act: " + _STAMP.sub("<now>", s))

    def mkdir(self, *dirs: Path) -> None:
        if self.dry:
            return self.act("mkdir", "-p", *dirs)
        for d in dirs:
            Path(d).mkdir(parents=True, exist_ok=True)

    def write(self, path: Path, text: str) -> None:
        if self.dry:
            return self.act("write", path)
        self.store.write(path, text)

    def move(self, src: Path, folder: Path) -> None:
        if self.dry:
            return self.act("mv", src, f"{folder}/")
        Path(folder).mkdir(parents=True, exist_ok=True)
        Path(src).replace(Path(folder) / Path(src).name)

    def rename(self, src: Path, dst: Path) -> None:
        if self.dry:
            return self.act("mv", src, dst)
        Path(src).replace(dst)

    def remove(self, *paths: Path) -> None:
        if self.dry:
            return self.act("rm", "-f", *paths)
        for f in paths:
            Path(f).unlink(missing_ok=True)

    def touch(self, path: Path, at: int | None = None) -> None:
        """`touch` (`-d @<at>` given one)."""
        if self.dry:
            return self.act("touch", *(("-d", f"@{at}") if at is not None else ()), path)
        p = Path(path)
        p.parent.mkdir(parents=True, exist_ok=True)
        p.touch()
        if at is not None:
            os.utime(p, (at, at))

    def post(self, box: str, slug: str, text: str) -> None:
        """A mail in `runtime/mailboxes/<box>/<UTC stamp>-<slug>.md`, written as it comes (bin/tick's `from:` form); a mail of
        that name already there (two of one key in one second) is kept, this one `<UTC stamp>.<n>-<slug>.md` (sorted after it)."""
        stamp = self.clock().astimezone(timezone.utc).strftime("%Y%m%dT%H%M%S")
        path, n = self.mailboxes / box / f"{stamp}-{slug}.md", 1
        while path.exists():
            n += 1
            path = self.mailboxes / box / f"{stamp}.{n}-{slug}.md"
        self.write(path, text)

    def var(self, name: str, default: str = "") -> str:
        """What an earlier step exported (`pace`, `rc`, `no_build`, `quota_unknown`)."""
        return self.exported.get(name, default)

    def export(self, **values: Any) -> None:
        """What the bash after this run reads (its variables: `pace`, `rc`, `quota_unknown`, `no_build`)."""
        self.exported.update({k: str(v) for k, v in values.items()})

    def shell_vars(self) -> str:
        return "".join(f"{k}={shlex.quote(v)}\n" for k, v in self.exported.items())

    # ----------------------------------------------------------------- reads

    def mtime(self, path: Path) -> int | None:
        try:
            return int(Path(path).stat().st_mtime)
        except OSError:
            return None

    def head(self, path: Path, n: int = 300) -> str:
        """`$(head -c N file)`: its first N bytes, the trailing newlines cut."""
        try:
            return Path(path).read_bytes()[:n].decode(errors="replace").rstrip("\n")
        except OSError:
            return ""

    def module_on(self, name: str) -> bool:
        """guildery.conf's `module_on`: `name` is not in MODULES_OFF."""
        return name not in self.settings.words("MODULES_OFF")


def frontmatter(path: Path) -> Mapping[str, str]:
    """bin/tick's `fm`: the `key: value` lines of a message's frontmatter (the first word after the colon)."""
    try:
        text = Path(path).read_text(errors="replace")
    except OSError:
        return {}
    lines = text.split("\n")
    if not lines or not lines[0].startswith("---"):
        return {}
    out: dict[str, str] = {}
    for line in lines[1:]:
        if line.startswith("---"):
            break
        parts = line.split()
        if parts and parts[0].endswith(":") and parts[0][:-1] not in out:
            out[parts[0][:-1]] = parts[1] if len(parts) > 1 else ""
    return out


@dataclass
class Ports:
    """What the steps call, each one a service already ported or the door to a script that is not (see `Heartbeat.open`).
    `run(argv, env, cwd, timeout)`: (exit code, stdout + stderr) of a command (124 past its `timeout` seconds); `background(argv, log)`: start one detached, its stderr
    appended to `log`; `verify(task)`: bin/verify's `work`; `notify(text)`: bin/notify; `usage()`: bin/usage's report;
    `wake(department, thread, session, text)`: `guildery send <department> --thread <thread> <text>` from that session
    (a refusal raises SessionError); `drain(**kw)`: bin/spawn-drain."""
    sessions: Any
    talk: Any
    converse: Any
    git: Any
    run: Callable[..., "tuple[int, str]"]
    background: Callable[[list, Path], None]
    verify: Callable[[str], int]
    notify: Callable[[str], bool]
    usage: Callable[[], Any]
    wake: Callable[[str, str, str, str], str]
    drain: Callable[..., None]
    state: dict = field(default_factory=dict)   # what one step tells the next (the quota's rc)
    github: Any = None                  # the product repository's Github port (ttl 0)
    inklyne: Any = None                 # a Git on the product checkout (INKLYNE_DIR)
    instance_prs: Callable[[], Any] = None   # InstanceLink.review_prs: a Result (out, err)
    framing: Callable[[], list] = None   # the ids of the stalled ideas the tick re-sent to AIOps (ProposalFlow.advance, auto)
    cards: Any = None                   # CardJournal of the home: the orchestrated cards' journals (step 3'' cards)
    merge: Callable[[int], Any] = None   # PullRequests.merge(pr, into="release"): a MergeResult
    stacks: Callable[[], Any] = None     # Stacks.refresh(): a Result (code, out, err)
    stack_listing: Callable[[], str] = None   # Portal.listing()
    sweep: Callable[[], int] = None      # bin/sweep: Chantiers.sweep
    child: Callable[..., tuple] = None   # (code, stdout, stderr) of a command, stdin closed
    supervision: Any = None             # Supervision of the home: the live orchestrated cards classified (step 3''' supervise)
    custody: Any = None                 # Custody of the home: the task-masters' registry, settled each pass (step 3''' supervise)
    identities: Any = None              # Identities of the home (service/identities.py): the card-<id> sessions (steps 2c land, 3'' cards)
