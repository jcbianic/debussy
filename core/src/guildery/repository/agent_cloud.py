"""agent_cloud: a run in Claude Code's cloud, an adapter of the AgentRunner port (ADR 0013 D10; proposal 2026-10-22-d3).

  launch(l)          `claude --cloud "<prompt>"` from `l.cwd` (its branch pushed), under a pty; the Ref's session is the
                     cloud session's id, its pid the watcher's (detached: `<control> cloud-watch <run>`)
  send(session, l)   the prompt queued into the cloud session (`claude -p --cloud <session>`, which returns at once),
                     a new run, watched again
  observe(ref)       where the run stands: alive while its watcher is, then the exit code and the result it wrote
                     (0 done, 1 failed); the session's URL and branch in `observe(...).summary.result` until then
  kill(ref)          the watcher stopped: nobody reads the session's end any more. The cloud session itself keeps
                     going: only archiving it on claude.ai/code stops it (Security, 2026-10-22: the caller says so)
  watch(run)         the watcher's loop, run by the process `cloud-watch` starts (service/session_runs): GitHub read
                     every `poll_s` until the run's end: the branch's open PR labelled pr:ready-for-review is done (the PR
                     taken out of draft here: the cloud's GitHub proxy refuses GraphQL), a comment starting BLOCKED on
                     the issue (the PR without one) since the start is done, its text the result; neither after
                     `timeout_s`: failed. A gh error waits for the next poll. Its CloudEnd, also written for `observe`.

What it keeps, per run, in `logs`: <run>.cloud.json (the cloud session, its URL, the branch, when it started, then the
end), <run>.err (what the CLI printed), <run>.rc. What the end leads to (the worktree following origin, the review,
the governor's notice of a session left open) is the caller's.
"""
from __future__ import annotations

import json
import os
import pty
import re
import select
import signal
import subprocess
import time
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Callable, Optional, Sequence

from guildery.repository.agent_runner import TAIL_BYTES, CloudError, Events, Launch, Ref, Summary
from guildery.repository.git import Git
from guildery.repository.github import Github, GithubError

_ANSI = re.compile(rb"\x1b\[[0-9;?]*[ -/]*[@-~]|\x1b[]P][^\x07\x1b]*(?:\x07|\x1b\\)|\x1b[()][A-Z0-9]")
_CLOUD_URL = re.compile(r"https://claude\.ai/code/((?:session|cse)_[A-Za-z0-9]+)")
_BLOCKED = re.compile(r"\s*BLOCKED")
CLOUD_PROMPT_MAX = 120_000
CLOUD_WAIT_S = 120


@dataclass(frozen=True)
class CloudEnd:
    """How a cloud run ended, as its watcher read it on GitHub: `status` done | failed, `result` one line (the BLOCKED
    comment whole), `pr` the branch's open PR ("" none), `ready` its pr:ready-for-review label was read."""
    status: str
    result: str
    pr: str = ""
    ready: bool = False
    branch: str = ""
    url: str = ""


class ClaudeCloud:
    """`logs`: runtime/logs; `github`: the product repository's (`repo`, owner/name) reads and its `ready`; `control`: the
    argv prefix of the runner's reports (`cloud-watch <run>` is appended); `git(cwd)` reads the branch checked out."""

    def __init__(self, logs: Path | str, github: Github, repo: str, *, claude: str = "claude",
                 control: Sequence[str] | None = None, poll_s: float = 120, timeout_s: float = 21600,
                 git: Callable[[str], Git] = Git, clock: Callable[[], float] = time.time,
                 sleep: Callable[[float], None] = time.sleep):
        self._logs, self._github, self._repo, self._claude = Path(logs), github, repo, claude
        self._control = list(control) if control else None
        self._poll, self._timeout = poll_s, timeout_s
        self._git, self._clock, self._sleep = git, clock, sleep
        self._procs: dict[str, subprocess.Popen] = {}   # the watchers this object started (polled: no zombie reads alive)

    def launch(self, l: Launch) -> Ref:
        """CloudError (its line also in <run>.err) when no cloud session started: a folder Claude Code does not trust
        stops it on a dialog (refused, never answered), a branch missing on GitHub would start it elsewhere (refused),
        a prompt over 120 kB (one argument) is refused; no `control`, nothing is started."""
        self._need_control()
        self._logs.mkdir(parents=True, exist_ok=True)
        err = self._logs / f"{l.run}.err"
        try:
            session, url = _cloud_launch(self._claude, l.cwd, Path(l.prompt_file).read_text(encoding="utf-8"), err)
        except CloudError as e:
            with open(err, "a", encoding="utf-8") as f:
                f.write(e.why + "\n")
            raise
        return self._watched(l, session, url)

    def send(self, session: str, l: Launch) -> Ref:
        """The prompt file's text queued into `session`; CloudError with what the CLI said when it was not taken."""
        self._need_control()
        message = Path(l.prompt_file).read_text(encoding="utf-8")
        try:
            p = subprocess.run([self._claude, "-p", "--cloud", session, "--output-format", "json"], input=message,
                               capture_output=True, text=True, timeout=120)
            out = (p.stdout or "") + (p.stderr or "")
            ok = p.returncode == 0 and json.loads(p.stdout or "null").get("ok") is True
        except (OSError, subprocess.SubprocessError, ValueError, AttributeError) as e:
            raise CloudError(f"cloud session {session}: message not sent: {e}") from e
        if not ok:
            raise CloudError(f"cloud session {session}: message not sent: {' '.join(out.split())[:300]}")
        return self._watched(l, session, f"https://claude.ai/code/{session}")

    def observe(self, ref: Ref, steps: int = 0, tail_bytes: int = TAIL_BYTES) -> Events:
        """No transcript here (it is in the cloud): no steps, no subagents, no cost."""
        state = self._state(ref.run)
        rc = _int((self._logs / f"{ref.run}.rc"))
        end = state.get("end") or {}
        result = end.get("result") or (f"En cloud : {state['url']}" if state.get("url") else "")
        proc = self._procs.get(ref.run)
        alive = proc.poll() is None if proc is not None else _alive(ref.pid)
        return Events(alive=rc is None and alive, exit_code=rc, session=state.get("session") or ref.session,
                      summary=Summary(result=result, error=end.get("status") == "failed"),
                      last_event="result" if end else "")

    def kill(self, ref: Ref) -> None:
        if ref.pid:
            try:
                os.killpg(ref.pid, signal.SIGTERM)
            except (ProcessLookupError, PermissionError):
                pass

    def watch(self, run: str, *, issue: str = "") -> CloudEnd:
        """Until the run's end is read on GitHub (`issue`: the issue number its BLOCKED comment may come on)."""
        state = self._state(run)
        t0, branch, url = float(state.get("started") or self._clock()), state.get("branch") or "", state.get("url") or ""
        since = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(t0))
        owner = self._repo.split("/")[0]
        while True:
            pr, draft, ready, blocked = "", False, False, ""
            if branch:
                try:
                    found = self._github.api(f"repos/{self._repo}/pulls?head={owner}:{branch}&state=open")
                    if isinstance(found, list) and found and isinstance(found[0], dict):
                        pr, draft = str(found[0].get("number")), found[0].get("draft") is True
                        ready = "pr:ready-for-review" in [x.get("name") for x in found[0].get("labels") or [] if isinstance(x, dict)]
                except GithubError:
                    pass
            on = issue or pr
            if on:
                try:
                    comments = self._github.api(f"repos/{self._repo}/issues/{on}/comments?since={since}&per_page=100")
                    hits = [c.get("body") for c in comments or [] if isinstance(c, dict) and _BLOCKED.match(c.get("body") or "")]
                    blocked = hits[-1] if hits else ""
                except GithubError:
                    pass
            if ready:
                result = f"PR #{pr} prête (pr:ready-for-review)"
                if draft:
                    try:
                        self._github.ready(int(pr))
                    except GithubError:
                        result += ", encore en brouillon : gh pr ready a échoué"
                end = CloudEnd("done", result, pr, True, branch, url)
                break
            if blocked:
                end = CloudEnd("done", blocked[:2000], pr, False, branch, url)
                break
            if self._clock() - t0 >= self._timeout:
                end = CloudEnd("failed", f"Aucune PR prête ni BLOCKED après {int(self._timeout // 60)} min : "
                                         f"la session cloud continue peut-être, {url}", pr, False, branch, url)
                break
            self._sleep(self._poll)
        self._write(run, {**state, "end": asdict(end)})
        _atomic(self._logs / f"{run}.rc", f"{0 if end.status == 'done' else 1}\n")
        return end

    # --------------------------------------------------------------- internal

    def _need_control(self) -> None:
        if not self._control:
            raise CloudError("no control command: the watcher of a cloud session cannot be started")

    def _watched(self, l: Launch, session: str, url: str) -> Ref:
        """The run's state written, its watcher detached (its own process group, the run's stderr file for its output)."""
        try:
            branch = self._git(l.cwd).read("branch", "--show-current")
        except Exception:   # noqa: BLE001  (a folder that is no repository: no branch, nothing watched on GitHub but the issue)
            branch = ""
        (self._logs / f"{l.run}.rc").unlink(missing_ok=True)
        self._write(l.run, {"session": session, "url": url, "branch": branch, "started": self._clock(), "cwd": l.cwd})
        with open(self._logs / f"{l.run}.err", "ab") as err:
            proc = subprocess.Popen([*self._control, "cloud-watch", l.run], stdin=subprocess.DEVNULL, stdout=err, stderr=err,
                                    env={**os.environ, "GUILDERY_SESSION_ID": l.session, "GUILDERY_RUN_ID": l.run},
                                    start_new_session=True, close_fds=True)
        self._procs[l.run] = proc
        return Ref(l.run, proc.pid, session, None)

    def _state(self, run: str) -> dict:
        try:
            doc = json.loads((self._logs / f"{run}.cloud.json").read_text())
            return doc if isinstance(doc, dict) else {}
        except (OSError, ValueError):
            return {}

    def _write(self, run: str, doc: dict) -> None:
        self._logs.mkdir(parents=True, exist_ok=True)
        _atomic(self._logs / f"{run}.cloud.json", json.dumps(doc, ensure_ascii=False))


def _atomic(path: Path, text: str) -> None:
    tmp = path.with_name(path.name + ".part")
    tmp.write_text(text)
    os.replace(tmp, path)


def _alive(pid: Optional[int]) -> bool:
    if not pid:
        return False
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    except PermissionError:
        return True
    return True


def _int(path: Path) -> Optional[int]:
    try:
        return int(path.read_text().strip())
    except (OSError, ValueError):
        return None


def _cloud_launch(claude: str, cwd: str, prompt: str, err: Path) -> tuple[str, str]:
    """(session id, URL): `claude --cloud` starts a cloud session only from a terminal: under a pty it prints the
    session's View: URL and exits within seconds. What it printed goes to `err`."""
    size = len(prompt.encode())
    if size > CLOUD_PROMPT_MAX:
        raise CloudError(f"prompt of {size} bytes: over the 120 kB one argument holds")
    pid, fd = pty.fork()
    if pid == 0:
        try:
            os.chdir(cwd)
            os.execvp(claude, [claude, "--cloud", prompt])
        finally:
            os._exit(127)
    buf, end, url, why = b"", time.time() + CLOUD_WAIT_S, None, ""
    while time.time() < end:
        if select.select([fd], [], [], 0.5)[0]:
            try:
                chunk = os.read(fd, 65536)
            except OSError:   # EIO: the CLI has exited
                chunk = b""
            if not chunk:
                break
            buf += chunk
        text = _ANSI.sub(b" ", buf).decode("utf-8", "replace")
        if "trust this folder" in text:
            why = f"{cwd} is not a folder Claude Code trusts: open claude there once and trust it"
            break
        if url is None and (m := _CLOUD_URL.search(text)):
            url, end = m, min(end, time.time() + 15)   # the CLI's last lines, then it exits
    try:
        os.kill(pid, signal.SIGKILL)
    except ProcessLookupError:
        pass
    os.waitpid(pid, 0)
    os.close(fd)
    lines: list[str] = []
    for line in _ANSI.sub(b" ", buf).decode("utf-8", "replace").replace("\r", "\n").split("\n"):
        line = " ".join(line.split())
        if line and line not in lines:
            lines.append(line)
    text = "\n".join(lines)
    with open(err, "a", encoding="utf-8") as f:
        f.write(text + "\n")
    if not why and (m := re.search(r"Branch \S+ is not on GitHub", text)):
        why = f"{m[0]}: the session started elsewhere" + (f", archive it: {url[0]}" if url else "")
    if why or not url:
        raise CloudError(why or "no cloud session URL in the CLI's output", text)
    return url[1], url[0]
