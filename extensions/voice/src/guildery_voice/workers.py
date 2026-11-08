"""voice: the door to `bin/voice` (Whisper and Piper), the Voix extension's one external system.

    DictationWorker(binary)   `bin/voice serve`, kept loaded between dictations: ask, why, stop
    ReadingWorker(binary)     `bin/voice speak-serve`, the loaded Piper voices: warm, ask, frame, line, why, stop
    SpeakProcess(argv)        `bin/voice speak`, one reading by a process of its own: start, read, end
    SetupRun(binary, log)     `bin/voice setup`, the install, detached from the caller: start, running, tail
    wav_header(rate)          the header of a WAV stream

A worker that cannot start, or fails, is not tried again for `retry_s`: the caller falls back to the one-shot process.
Callers hold their own lock around a worker (the GPU's): none is thread-safe by itself.
"""
from __future__ import annotations

import json
import os
import select
import struct
import subprocess
import threading
import time
from collections import deque
from pathlib import Path

RETRY_S = 60       # a worker that failed: the one-shot process for this long, before trying one again
LOAD_TIMEOUT = 60  # s for a worker to say it is ready (Whisper loaded)


def wav_header(rate: int) -> bytes:
    """16-bit mono PCM, sizes 0xFFFFFFFF (a stream): bin/voice's own."""
    return struct.pack("<4sI4s4sIHHIIHH4sI", b"RIFF", 0xFFFFFFFF, b"WAVE", b"fmt ", 16, 1, 1,
                       rate, rate * 2, 2, 16, b"data", 0xFFFFFFFF)


class _Worker:
    """A resident `bin/voice` process: its stderr kept (the last `voice:` line says why it failed), its stdout read by a line."""

    def __init__(self, binary: Path | str, argv: list[str], retry_s: float = RETRY_S):
        self._argv = [str(binary), *argv]
        self._retry_s = retry_s
        self._proc: subprocess.Popen | None = None
        self._reader: threading.Thread | None = None
        self._errs: deque = deque(maxlen=20)
        self._failed_at = -retry_s

    def _start(self) -> bool:
        if time.monotonic() - self._failed_at < self._retry_s:
            return False
        try:
            self._proc = subprocess.Popen(self._argv, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        except OSError:   # bin/voice not executable
            self._failed_at = time.monotonic()
            return False
        self._errs = errs = deque(maxlen=20)
        self._reader = threading.Thread(daemon=True, target=lambda p=self._proc: errs.extend(
            x.decode(errors="replace").rstrip() for x in p.stderr))
        self._reader.start()
        return True

    def _running(self) -> bool:
        return bool(self._proc and self._proc.poll() is None)

    def _write(self, req: dict) -> bool:
        try:
            self._proc.stdin.write(json.dumps(req, ensure_ascii=False).encode() + b"\n")
            self._proc.stdin.flush()
        except OSError:   # it ended (idle) or crashed since
            return False
        return True

    def line(self, deadline: float):
        """The worker's next answer (a JSON line), None if it ends or the deadline passes first."""
        out = self._proc.stdout
        while (left := deadline - time.monotonic()) > 0:
            if select.select([out], [], [], left)[0]:
                try:
                    return json.loads(out.readline() or b"null")
                except ValueError:
                    return None
        return None

    def stop(self, failed: bool = False) -> None:
        if self._proc:
            self._proc.kill()
            try:
                self._proc.wait(timeout=10)
            except subprocess.TimeoutExpired:
                pass
            self._reader.join(timeout=1)   # its last stderr lines, for why()
            for f in (self._proc.stdin, self._proc.stdout, self._proc.stderr):
                try:
                    f.close()
                except OSError:
                    pass
            self._proc = None
        if failed:
            self._failed_at = time.monotonic()

    def why(self) -> str:
        """Its last `voice:` line on stderr (not set up, GPU taken…)."""
        return next((x.removeprefix("voice: ")[:300] for x in reversed(self._errs) if x.startswith("voice: ")), "")


class DictationWorker(_Worker):
    """`bin/voice serve` (one JSON line each way). `ask` answers {segments, audio_s, secs}, {error, code} (an audio's failure:
    1 or 4), or None: it failed (killed), the caller falls back."""

    def __init__(self, binary: Path | str, retry_s: float = RETRY_S):
        super().__init__(binary, ["serve"], retry_s)

    def ask(self, req: dict, timeout: float) -> dict | None:
        if not self._running() and not self._boot():
            return None
        if not self._write(req):
            return self.stop(failed=True)
        res = self.line(time.monotonic() + timeout)
        if not isinstance(res, dict) or ("segments" not in res and res.get("code") not in (1, 4)):
            return self.stop(failed=True)   # timeout, no answer, or the GPU's failure (3)
        return res

    def _boot(self) -> bool:
        if not self._start():
            return False
        if not (self.line(time.monotonic() + LOAD_TIMEOUT) or {}).get("ready"):
            self.stop(failed=True)
            return False
        return True


class ReadingWorker(_Worker):
    """`bin/voice speak-serve` (a JSON line in; JSON lines and PCM frames out). It answers in order: a reading first reads past
    the answers to the warms sent before it. Its stdout is read with os.read into a buffer, never through the file object, so
    select() sees all that is left."""

    def __init__(self, binary: Path | str, device: str = "cuda", retry_s: float = RETRY_S):
        super().__init__(binary, ["speak-serve", "--device", device], retry_s)
        self._buf, self._pending = bytearray(), 0

    def _send(self, req: dict) -> bool:
        """The request written, the worker started first if it is not running (gone idle: no failure)."""
        if self._proc and self._proc.poll() is not None:
            self.stop(failed=self._proc.returncode != 0)   # 2: not set up, then no new try for retry_s
        if not self._proc:
            if not self._start():
                return False
            self._buf, self._pending = bytearray(), 0
        if not self._write(req):
            self.stop(failed=True)
            return False
        return True

    def warm(self, voice: str) -> None:
        """This voice loaded, without waiting for it."""
        if self._send({"warm": voice}):
            self._pending += 1

    def ask(self, req: dict, timeout: float) -> dict | None:
        """{voice, text}: {rate} once the first sentence is ready (its frames follow: `frame`), or None: no worker, it failed
        (killed), or it refused this text (its error: no frame follows, it stays)."""
        if not self._send(req):
            return None
        deadline = time.monotonic() + timeout
        while self._pending:   # the warms' answers, whatever they say
            if self.line(deadline) is None:
                return self.stop(failed=True)
            self._pending -= 1
        res = self.line(deadline)
        if not isinstance(res, dict):
            return self.stop(failed=True)
        return res if isinstance(res.get("rate"), int) else None

    def _fill(self, deadline: float) -> bool:
        fd = self._proc.stdout.fileno()
        left = deadline - time.monotonic()
        if left <= 0 or not select.select([fd], [], [], left)[0]:
            return False
        data = os.read(fd, 65536)
        self._buf += data
        return bool(data)

    def line(self, deadline: float):
        """The worker's next JSON line, None if it ends or the deadline passes first."""
        while b"\n" not in self._buf:
            if not self._fill(deadline):
                return None
        i = self._buf.index(b"\n")
        ln = bytes(self._buf[:i])
        del self._buf[:i + 1]
        try:
            return json.loads(ln)
        except ValueError:
            return None

    def frame(self, deadline: float) -> bytes | None:
        """The next sentence's PCM, b"" after the last, None if it ends or the deadline passes first."""
        while len(self._buf) < 4 or len(self._buf) < 4 + (n := struct.unpack_from("<I", self._buf)[0]):
            if not self._fill(deadline):
                return None
        pcm = bytes(self._buf[4:4 + n])
        del self._buf[:4 + n]
        return pcm


class SpeakProcess:
    """One reading by a process of its own (`bin/voice speak`, the text on its stdin, the WAV on its stdout, its stats on its
    stderr). `end` kills it past `timeout` seconds from `start`."""

    def __init__(self, argv: list[str], timeout: float):
        self._argv, self._timeout = argv, timeout
        self._proc: subprocess.Popen | None = None
        self._errs: list[str] = []
        self._killed = False
        self._timer: threading.Timer | None = None
        self._reader: threading.Thread | None = None

    def start(self, text: str) -> bool:
        try:
            self._proc = subprocess.Popen(self._argv, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        except OSError:   # bin/voice not executable
            return False
        proc = self._proc
        self._reader = threading.Thread(target=lambda: self._errs.extend(proc.stderr.read().decode(errors="replace").splitlines()), daemon=True)
        self._reader.start()
        self._timer = threading.Timer(self._timeout, self._kill)
        self._timer.start()
        try:
            proc.stdin.write(text.encode())
            proc.stdin.close()
        except OSError:   # bin/voice ended before reading: its exit code says why
            pass
        return True

    def _kill(self) -> None:
        self._killed = True
        self._proc.kill()

    def read(self) -> bytes:
        """The next piece of audio, b"" at the end."""
        return self._proc.stdout.read1(65536)

    def end(self) -> "tuple[int | str, list[str]]":
        """(exit code, or "timeout" when it was killed; its stderr lines). Kills it first if it still runs."""
        if self._timer:
            self._timer.cancel()
        if self._proc.poll() is None:
            self._proc.kill()
        code = "timeout" if self._killed else self._proc.wait()
        self._proc.wait()
        self._reader.join(5)
        self._proc.stdout.close()
        return code, self._errs


class SetupRun:
    """`bin/voice setup` (the venv, Whisper and the three voices: several GB, minutes) run detached, its output appended to `log`
    with a last line `voice-setup: exit <code>` when it ends. It outlives the caller: `running` also finds a run of an earlier
    process by its pid file (`log` + `.pid`)."""

    def __init__(self, binary: Path | str, log: Path | str):
        self._bin, self._log = str(binary), Path(log)
        self._pidfile = self._log.with_suffix(".pid")
        self._proc: subprocess.Popen | None = None

    def start(self) -> bool:
        """False when a run is under way or `bin/voice` cannot start."""
        if self.running():
            return False
        self._log.parent.mkdir(parents=True, exist_ok=True)
        try:
            with open(self._log, "w") as out:   # a new run, a new log
                self._proc = subprocess.Popen(["sh", "-c", '"$0" setup; echo "voice-setup: exit $?"', self._bin], stdin=subprocess.DEVNULL,
                                              stdout=out, stderr=subprocess.STDOUT, start_new_session=True)
        except OSError:
            return False
        self._pidfile.write_text(str(self._proc.pid))
        return True

    def running(self) -> bool:
        if self._proc is not None:
            return self._proc.poll() is None
        try:
            os.kill(int(self._pidfile.read_text()), 0)
        except (OSError, ValueError):
            return False
        return True

    def tail(self, n: int = 12) -> list[str]:
        """The last `n` lines of the log, [] when there was no run."""
        try:
            return self._log.read_text(errors="replace").splitlines()[-n:]
        except OSError:
            return []
