"""_pump: the small process that runs one Claude Managed Agents session for the supervisor, as `claude -p` runs for it (ADR 0115, D3).

`local.py` starts it by its path, `python -I _pump.py <configuration file>`, in its own process group, so it imports nothing of Debussy and
uses the standard library alone: the run's text arrives on its standard input, every event of the platform leaves on its standard output
once (the run's `.jsonl`, whose first line is `{"type":"debussy.session","id":…}` and last `{"type":"debussy.end","why":…,"message":…}`),
and its exit code is written by the supervisor.

It makes the platform's environment and agent once (their ids are kept in `<dir>/agents.json`, the agent by the digest of its content),
creates the session or resumes `native`, opens the stream *before* it reads the history, sends the text, and follows the events until
the session is at rest with nothing asked of it (`idle` but for `requires_action`), over a connection that drops: it opens the stream
again, reads the history, and writes what it had not written (by the event's `id`). A watchdog on `time.monotonic()` drops a stream
that brings no new event for `watchdog` seconds, which the socket's timeout, bounding one read, cannot. A SIGTERM is an interruption:
it sends `user.interrupt`, waits for the rest, and ends.

Why it ends is one of `done` (exit 0), `budget` (3), `platform` (4), `pump` (1: the key refused, the platform unreachable at the start)
and `interrupted` (143). The key is read from `<dir>/.env`; it is never in the pump's environment and goes in a header alone.
The platform's shapes are those of its documentation, not observed (ADR 0115, D12)."""

from __future__ import annotations

import contextlib
import fcntl
import json
import signal
import sys
import time
import urllib.error
import urllib.request
from collections.abc import Iterator
from pathlib import Path
from typing import Any

VERSION = "2023-06-01"
BETA = "managed-agents-2026-04-01"
KEY = "ANTHROPIC_API_KEY"
EXIT = {"done": 0, "pump": 1, "budget": 3, "platform": 4, "interrupted": 143}
RETRIES = 6  # consecutive attempts to join the platform again, with nothing new, before the run is given up
INTERRUPT_WAIT = 60.0  # how long an interrupted session is waited for to be at rest


class Ended(Exception):
    """The run ends here: `why` is one of EXIT's codes."""

    def __init__(self, why: str, message: str = ""):
        super().__init__(message or why)
        self.why, self.message = why, message


class Interrupted(Exception):
    """A SIGTERM, raised where it is safe to be interrupted."""


class Dropped(Exception):
    """The stream ended or failed: it is opened again."""


def dotenv(path: Path, name: str) -> str:
    """The value of `name` in a `.env` file, the last line that sets it winning, quotes and `export` dropped; "" when there is none."""
    value = ""
    try:
        text = path.read_text()
    except OSError:
        return ""
    for line in text.splitlines():
        var, eq, rest = line.strip().removeprefix("export ").lstrip().partition("=")
        if eq and var.strip() == name:
            value = rest.strip().strip("\"'")
    return value


class Api:
    """The few calls of the platform the pump makes, the key in a header."""

    def __init__(self, base: str, key: str, timeout: float):
        self.base, self.key, self.timeout = base.rstrip("/"), key, timeout

    def request(self, method: str, path: str, body: Any = None) -> urllib.request.Request:
        headers = {"x-api-key": self.key, "anthropic-version": VERSION, "anthropic-beta": BETA, "content-type": "application/json"}
        data = None if body is None else json.dumps(body).encode()
        return urllib.request.Request(self.base + path, data=data, method=method, headers=headers)

    def call(self, method: str, path: str, body: Any = None) -> dict[str, Any]:
        with urllib.request.urlopen(self.request(method, path, body), timeout=self.timeout) as r:
            answer: dict[str, Any] = json.loads(r.read() or b"{}")
            return answer

    def stream(self, path: str) -> Any:
        return urllib.request.urlopen(self.request("GET", path), timeout=self.timeout)


class Pump:
    def __init__(self, cfg: dict[str, Any], api: Api, text: str, out: Any):
        self.cfg, self.api, self.text, self.out = cfg, api, text, out
        self.dir = Path(cfg["dir"])
        self.sid = ""
        self.seen: set[str] = set()
        self.cost = ""
        self.interrupted = False
        self.pending = False  # a SIGTERM that came while a line was being written
        self.busy = False
        self.deadline = 0.0
        self.progress = time.monotonic()
        self.transcript: Path | None = None  # the session's own file, where every run's events are kept
        self.taken = 0  # the events written so far
        self.sent = False  # the run's text is with the platform

    # ------------------------------------------------------------ the run

    def run(self) -> None:
        """Set up, send, follow: returns when the session is at rest, raises `Ended` for any other end."""
        self.sid = self.cfg.get("native") or self._create()
        self.dir.joinpath("sessions").mkdir(parents=True, exist_ok=True)
        self.transcript = self.dir / "sessions" / f"{self.sid}.jsonl"
        self._write({"type": "debussy.session", "id": self.sid}, keep=False)
        resp = self._open()
        for ev in self._history():
            self.seen.add(str(ev.get("id")))  # what was there before this run is not this run's
        self._send({"type": "user.message", "content": [{"type": "text", "text": self.text}]})
        self.sent = True
        self._follow(resp)

    def abort(self) -> None:
        """A SIGTERM that came where `_follow` was not: the platform's session, if it has the text, is told to stop all the same."""
        if self.sent and not self.interrupted:
            with contextlib.suppress(Ended):
                self._send({"type": "user.interrupt"})

    def _follow(self, resp: Any) -> None:
        failures, taken = 0, self.taken
        while True:
            try:
                if resp is None:
                    resp = self._open()
                    for ev in self._history():
                        self._take(ev)
                for ev in self._events(resp):
                    self._take(ev)
                raise Dropped("the stream ended")
            except Interrupted:
                if not self.interrupted:
                    self.interrupted = True
                    self.deadline = time.monotonic() + INTERRUPT_WAIT
                    self._send({"type": "user.interrupt"})
                resp = None
            except (Dropped, OSError, ValueError, urllib.error.URLError) as e:
                if isinstance(e, urllib.error.HTTPError) and e.code in (401, 403):
                    raise Ended("pump", "la clé Anthropic est refusée") from None
                failures = 1 if self.taken != taken else failures + 1  # a new event since the last attempt: counted afresh
                taken = self.taken
                if failures > RETRIES:
                    raise Ended("platform", "la plateforme ne répond plus") from None
                time.sleep(min(self.cfg.get("backoff", 1.0) * failures, 10.0))
                resp = None

    def _events(self, resp: Any) -> Iterator[dict[str, Any]]:
        """The events of an open stream, each when its block is complete; the stream's end or a stall is `Dropped`."""
        data: list[str] = []
        self.progress = time.monotonic()
        try:
            while True:
                if self.interrupted and time.monotonic() > self.deadline:
                    raise Ended("interrupted", "la session n'a pas rendu la main à temps")
                raw = resp.readline()
                if not raw:
                    return
                line = raw.decode("utf-8", "replace").rstrip("\r\n")
                if line.startswith("data:"):
                    data.append(line[5:].lstrip())
                elif not line and data:
                    block, data = "\n".join(data), []
                    try:
                        ev = json.loads(block)
                    except ValueError:
                        continue
                    if isinstance(ev, dict):
                        yield ev
                if time.monotonic() - self.progress > self.cfg["watchdog"]:
                    raise Dropped("no new event")
        except Dropped:
            raise
        except (OSError, ValueError) as e:
            raise Dropped(str(e)) from None
        finally:
            resp.close()

    def _take(self, ev: dict[str, Any]) -> None:
        """Write an event not written yet, and end the run if it says the session is at rest or over."""
        ident = ev.get("id")
        if ident is not None:
            if str(ident) in self.seen:
                return
            self.seen.add(str(ident))
        self.progress = time.monotonic()
        self.taken += 1
        self._write(ev)
        kind = ev.get("type")
        if kind == "session.usage":
            self.cost = str(ev.get("list_cost", (ev.get("usage") or {}).get("list_cost", "")))
        elif kind == "session.status_terminated":
            raise Ended("platform", "la plateforme a terminé la session en erreur")
        elif kind == "session.status_idle":
            stop = str((ev.get("stop_reason") or {}).get("type") or "")
            if stop == "budget_reached":
                raise Ended("budget", self._budget())
            if stop == "retries_exhausted":
                raise Ended("platform", "la plateforme a épuisé ses nouvelles tentatives")
            if stop != "requires_action":
                raise Ended("interrupted" if self.interrupted else "done")

    def _budget(self) -> str:
        spent = f"{int(self.cost) / 100:.2f} $" if self.cost.isdigit() else "?"
        return f"budget de session atteint : {spent} sur {self.cfg['budget']:g} $ ; la session distante reste en pause"

    # ------------------------------------------------------------ the platform

    def _create(self) -> str:
        """The platform's session of a launch, on the agent kept for this content (made once)."""
        agent, environment = self._agent()
        body = {
            "agent": agent,
            "environment_id": environment,
            "budget": {"type": "limit", "max_list_cost": {"amount": f"{self.cfg['budget']:g}", "currency": "USD"}},
        }
        return str(self._call("POST", "/v1/sessions", body)["id"])

    def _agent(self) -> tuple[str, str]:
        """The ids of the platform's agent for this content and of the environment, made when they are not kept yet."""
        self.dir.mkdir(parents=True, exist_ok=True)
        with open(self.dir / "agents.lock", "w") as lock:
            fcntl.flock(lock, fcntl.LOCK_EX)
            path = self.dir / "agents.json"
            try:
                kept = json.loads(path.read_text())
            except OSError, ValueError:
                kept = {}
            kept.setdefault("agents", {})
            if not kept.get("environment"):
                kept["environment"] = self._call("POST", "/v1/environments", {"name": "debussy"})["id"]
                self._keep(path, kept)
            digest = self.cfg["digest"]
            if digest not in kept["agents"]:
                kept["agents"][digest] = self._call("POST", "/v1/agents", self.cfg["agent"])["id"]
                self._keep(path, kept)
            return kept["agents"][digest], kept["environment"]

    @staticmethod
    def _keep(path: Path, kept: dict[str, Any]) -> None:
        tmp = path.with_suffix(".tmp")
        tmp.write_text(json.dumps(kept))
        tmp.replace(path)

    def _call(self, method: str, path: str, body: Any = None) -> dict[str, Any]:
        """A call while the run is being set up: what fails is a pump that cannot run, with the words for it."""
        try:
            return self.api.call(method, path, body)
        except urllib.error.HTTPError as e:
            if e.code in (401, 403):
                raise Ended("pump", "la clé Anthropic est refusée") from None
            raise Ended("pump", f"Anthropic répond {e.code}") from None
        except (OSError, ValueError) as e:
            raise Ended("pump", f"Anthropic est injoignable : {e}") from None

    def _send(self, ev: dict[str, Any]) -> None:
        self._call("POST", f"/v1/sessions/{self.sid}/events", {"events": [ev]})

    def _open(self) -> Any:
        return self.api.stream(f"/v1/sessions/{self.sid}/stream")

    def _history(self) -> Iterator[dict[str, Any]]:
        page = ""
        while True:
            got = self.api.call("GET", f"/v1/sessions/{self.sid}/events" + (f"?page={page}" if page else ""))
            yield from (e for e in got.get("data", []) if isinstance(e, dict))
            page = got.get("next_page") or ""
            if not page:
                return

    # ------------------------------------------------------------ the output

    def _write(self, ev: dict[str, Any], keep: bool = True) -> None:
        """A line of the run's stream (and of the session's own file); a SIGTERM waits for the line to be whole."""
        self.busy = True
        try:
            line = json.dumps(ev) + "\n"
            self.out.write(line)
            self.out.flush()
            if keep and self.transcript is not None:
                with open(self.transcript, "a") as f:
                    f.write(line)
        finally:
            self.busy = False
        if self.pending:
            self.pending = False
            raise Interrupted


def pump(cfg: dict[str, Any], text: str, out: Any, err: Any) -> int:
    """Run one session's run: its exit code, its stream on `out` ending with `debussy.end`, its reason on `err`."""
    key = dotenv(Path(cfg["dir"]) / ".env", KEY)
    p = Pump(cfg, Api(cfg["api"], key, cfg["watchdog"]), text, out)

    def on_term(_n: int, _f: Any) -> None:
        signal.signal(signal.SIGTERM, signal.SIG_IGN)
        if p.busy:
            p.pending = True
        else:
            raise Interrupted

    signal.signal(signal.SIGTERM, on_term)
    why, message = "done", ""
    try:
        if not key:
            raise Ended("pump", "aucune clé Anthropic n'est enregistrée pour cette instance")
        p.run()
    except Interrupted:
        why = "interrupted"
        p.abort()
    except Ended as e:
        why, message = e.why, e.message
    except Exception as e:  # a pump that fails otherwise says so, in its stream: the run must end with a reason
        why, message = "pump", f"la pompe a échoué : {type(e).__name__}"
    end = {"type": "debussy.end", "why": why, **({"message": message} if message else {})}
    out.write(json.dumps(end) + "\n")
    out.flush()
    if message:
        err.write(message + "\n")
    return EXIT[why]


if __name__ == "__main__":
    config = json.loads(Path(sys.argv[1]).read_text())
    sys.exit(pump(config, sys.stdin.read(), sys.stdout, sys.stderr))
