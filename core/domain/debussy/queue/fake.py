"""fake: an Executor that runs nothing, for tests (the brick's, the edges').

`start` registers the job. By default the job ends at once with what `answers` says of its command (output, return code; ("", 0) when
it says nothing); with `stay` set it keeps running until the test plays its end (`finish`), or makes its process vanish with no return
code (`vanish`: a lost job). `refuse`, when set, makes the next starts raise OSError. `started` lists the jobs started, in order, `envs` the environment each was started in (None: the executor's own); `stopped` the pids stopped, and
`stubborn` makes `stop` say that a process survived. `limits` has the memory limit (MiB) each job was started with; `weigh` plays the peak of a job that
still runs, and `finish` its end with a peak and the cause the queue stopped it for (`memory`)."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass

from debussy.queue.runner import Ending


@dataclass
class _Job:
    command: str
    cwd: str
    alive: bool = True
    rc: int | None = None
    text: str = ""
    peak_mib: int | None = None
    stopped_by: str = ""


class FakeExecutor:
    def __init__(self, first_pid: int = 5000):
        self._pid = first_pid
        self._jobs: dict[int, _Job] = {}
        self._pids: dict[int, int] = {}
        self.answers: dict[str, tuple[str, int]] = {}
        self.stay = False
        self.refuse = ""
        self.started: list[int] = []
        self.envs: dict[int, dict[str, str] | None] = {}
        self.stopped: list[int] = []
        self.stubborn = False
        self.limits: dict[int, int] = {}

    def start(self, job: int, command: str, cwd: str, env: Mapping[str, str] | None, mem_mib: int = 0) -> int:
        if self.refuse:
            raise OSError(self.refuse)
        self._pid += 1
        self.started.append(job)
        self.limits[job] = mem_mib
        self.envs[job] = None if env is None else dict(env)
        self._pids[self._pid] = job
        self._jobs[job] = _Job(command, cwd)
        if not self.stay:
            text, rc = self.answers.get(command, ("", 0))
            self.finish(job, rc, text)
        return self._pid

    def alive(self, pid: int) -> bool:
        job = self._jobs.get(self._pids.get(pid, 0))
        return job is not None and job.alive

    def ending(self, job: int) -> Ending:
        found = self._jobs.get(job)
        return Ending(found.rc, found.peak_mib, found.stopped_by) if found else Ending(None, None, "")

    def output(self, job: int, offset: int | None, limit: int | None) -> tuple[bytes, int, int]:
        text = self._jobs[job].text.encode() if job in self._jobs else b""
        start = max(0, len(text) - limit) if offset is None and limit is not None else offset or 0
        return (text[start:] if limit is None else text[start : start + limit]), start, len(text)

    def finish(self, job: int, rc: int, text: str = "", *, peak_mib: int | None = None, stopped_by: str = "") -> None:
        """Play the end of a job: it wrote `text` and its return code `rc`, and, as its supervisor does, its peak and why it was stopped."""
        found = self._jobs[job]
        found.alive, found.rc, found.text = False, rc, found.text + text
        found.peak_mib, found.stopped_by = peak_mib, stopped_by

    def weigh(self, job: int, peak_mib: int) -> None:
        """Play the peak a job that still runs has reached."""
        self._jobs[job].peak_mib = peak_mib

    def say(self, job: int, text: str) -> None:
        """Play some output of a job that still runs."""
        self._jobs[job].text += text

    def vanish(self, job: int) -> None:
        """Play a lost job: its process is gone and left no return code."""
        self._jobs[job].alive = False

    def stop(self, pid: int) -> bool:
        self.stopped.append(pid)
        job = self._jobs.get(self._pids.get(pid, 0))
        if job is not None:
            job.alive = False
        return not self.stubborn
