"""state_store: how the Guildery reads and writes its own files.

One place for what every script used to copy: the atomic replace (a hidden
.part file, fsync, rename; mode 0600 for a secret), the flock, the markdown
frontmatter, the JSONL event log (memory/log/events/<Paris day>.jsonl) and the
mailboxes (a message is a .md file; bin/tick reads *.md only, so a half-written
one stays hidden until it is renamed into place).

The clock is injected: a test gives it a fixed time, nothing sleeps.
"""
from __future__ import annotations

import contextlib
import errno
import fcntl
import json
import os
import re
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable, Iterator

from guildery.domain import layout
from guildery.domain.moment import PARIS
EVENTS_DIR = "memory/log/events"
MAILBOXES_DIR = "runtime/mailboxes"


def _paris_now() -> datetime:
    return datetime.now(PARIS)


class StateStore:
    """The files under one home (`root`): JSON and text documents, events, mail, locks."""

    def __init__(self, root: Path | str, clock: Callable[[], datetime] | None = None):
        self._root = Path(root)
        self._clock = clock or _paris_now

    # ------------------------------------------------------------------ files

    def read(self, path: Path | str) -> Any:
        """A `.json` file parsed, None when absent or not valid JSON; any other
        file as text, "" when absent or unreadable (undecodable bytes replaced)."""
        p = self._path(path)
        try:
            if p.suffix == ".json":
                return json.loads(p.read_text())
            return p.read_text(errors="replace")
        except (OSError, ValueError):
            return None if p.suffix == ".json" else ""

    def write(self, path: Path | str, doc: Any, *, private: bool = False,
              indent: int | None = 1, sort_keys: bool = False) -> None:
        """Replace `path` at once: `doc` is bytes, text, or a JSON value (written
        with `indent`, one trailing newline). It is written to a hidden `.part`
        file next to it, fsync'd, then renamed over `path`, so a reader (or a
        writer killed half-way) never sees a truncated file. `private`: mode 0600,
        the parent folder created as it is."""
        p = self._path(path)
        if isinstance(doc, bytes):
            data = doc
        elif isinstance(doc, str):
            data = doc.encode()
        else:
            data = (json.dumps(doc, ensure_ascii=False, indent=indent, sort_keys=sort_keys) + "\n").encode()
        p.parent.mkdir(parents=True, exist_ok=True)
        tmp = p.with_name(f".{p.name}.{os.getpid()}.part")
        tmp.unlink(missing_ok=True)
        try:
            fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600 if private else 0o666)
            with os.fdopen(fd, "wb") as f:
                f.write(data)
                f.flush()
                os.fsync(f.fileno())
            os.replace(tmp, p)
        except BaseException:
            tmp.unlink(missing_ok=True)
            raise

    @contextlib.contextmanager
    def lock(self, path: Path | str, wait: bool = True) -> Iterator[bool]:
        """An exclusive flock on `path` (created if need be), released on exit.
        Yields True once held; with `wait` off, False at once when another holds it."""
        p = self._path(path)
        p.parent.mkdir(parents=True, exist_ok=True)
        with open(p, "a") as f:
            try:
                fcntl.flock(f, fcntl.LOCK_EX | (0 if wait else fcntl.LOCK_NB))
            except OSError as e:
                if wait or e.errno not in (errno.EAGAIN, errno.EACCES):
                    raise
                yield False
                return
            try:
                yield True
            finally:
                fcntl.flock(f, fcntl.LOCK_UN)

    # ------------------------------------------------------------ frontmatter

    @staticmethod
    def frontmatter(text: str, bare_from: bool = False) -> tuple[dict, str]:
        """(meta, body) of a markdown message. The header is the `---` block at the
        very top (`key: value` lines, a ` #` comment and one pair of quotes dropped; the body without its leading newlines);
        no (closed) block: ({}, text). `bare_from`: a first line `from: X` with no
        block is the header too (the tick's mail), its body what follows the blank line."""
        if text.startswith("---"):
            head, sep, body = text[3:].partition("\n---")
            if sep:
                meta = {}
                for line in head.splitlines():
                    k, s, v = line.partition(":")
                    if s and k.strip():
                        meta[k.strip()] = v.split(" #")[0].strip().strip("\"'")
                return meta, body.lstrip("\n")
        elif bare_from and (m := re.match(r"from:[ \t]*(\S+)[^\n]*\n", text)):
            return {"from": m.group(1)}, text[m.end():].lstrip("\n")
        return {}, text

    # ----------------------------------------------------------------- events

    def log(self, kind: str, /, *, when: datetime | None = None, **data: Any) -> None:
        """Append one event to memory/log/events/<Paris day>.jsonl:
        {"ts": <Paris ISO, seconds>, "kind": kind, **data}, one line, one write
        (O_APPEND), so concurrent writers never interleave. `when`: the event's own time."""
        d = (when or self._clock()).astimezone(PARIS)
        line = json.dumps({"ts": d.isoformat(timespec="seconds"), "kind": kind, **data}, ensure_ascii=False) + "\n"
        self.append(self._root / EVENTS_DIR / f"{d.date().isoformat()}.jsonl", line)

    def append(self, path: Path | str, text: str) -> None:
        """Add `text` at the end of `path` (created with its folder if need be) in ONE write (O_APPEND), so two writers
        never interleave their lines; the caller ends `text` with its newline. A reader may meet the file mid-write only
        if the disk splits a write: it skips a partial last line."""
        p = self._path(path)
        p.parent.mkdir(parents=True, exist_ok=True)
        fd = os.open(p, os.O_WRONLY | os.O_APPEND | os.O_CREAT, 0o666)
        try:
            os.write(fd, text.encode())
        finally:
            os.close(fd)

    # ---------------------------------------------------------------- mailbox

    def post(self, box: Path | str, sender: str, body: str, slug: str,
             headers: dict | None = None) -> Path:
        """Drop a message in a mailbox: a folder, or a name under runtime/mailboxes/.
        The file is `<UTC stamp>-<slug>.md`, put in place atomically. Without
        `headers` it is the tick's bare form (`from: <sender>`, a blank line, the
        body); with them, the console's frontmatter form (`from` first, empty values
        left out). Returns the file."""
        folder = self._root / MAILBOXES_DIR / box if isinstance(box, str) and "/" not in box else self._path(box)
        stamp = self._clock().astimezone(timezone.utc).strftime("%Y%m%dT%H%M%S")
        if headers is None:
            text = f"from: {sender}\n\n{body.strip()}\n"
        else:
            head = {"from": sender} | headers
            text = "---\n" + "".join(f"{k}: {v}\n" for k, v in head.items() if v not in (None, "")) + "---\n" + body.strip() + "\n"
        path = folder / f"{stamp}-{slug}.md"
        self.write(path, text)
        return path

    # --------------------------------------------------------------- internal

    def _path(self, path: Path | str) -> Path:
        p = Path(path)
        return p if p.is_absolute() else layout.where(self._root, p.as_posix())
