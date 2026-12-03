"""ManagedCloud and its pump (`_pump.py`) against a played Anthropic: a server of the standard library that serves the Managed Agents calls
the pump makes, plays a script of events on the stream of a session, and keeps what it receives (card 334, T5a). The platform's shapes are
those of its documentation, not observed (ADR 0115, D12). The pump runs for real, under the supervisor, as a run of the harness does."""

import json
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any

import pytest

from debussy.kernel.settings import Settings
from debussy.kernel.work import Work
from debussy.session import Kit
from debussy.session.managed import ManagedCloud
from debussy.session.places import PlaceKey
from debussy.session.runner import Launch, LaunchError

KEY = "sk-ant-the-instances-key-0123456789"


def event(kind: str, n: int, **fields: Any) -> dict[str, Any]:
    return {"type": kind, "id": f"evt_{n}", **fields}


TURN = [
    event("agent.message", 1, content=[{"type": "text", "text": "Bonjour !"}]),
    event("session.usage", 2, list_cost="12"),
    event("session.status_idle", 3, stop_reason={"type": "end_turn"}),
]


class Anthropic:
    """The platform, played. `script`: the events it emits after each `user.message` it receives, one list per message in turn (the last
    is reused). `cut_after`: close the stream after that many events of a script, once. What it received is in `received`."""

    def __init__(self, script: list[list[dict[str, Any]]] | None = None, *, cut_after: int | None = None, hold: bool = False):
        self.script = script or [TURN]
        self.cut_after = cut_after
        self.hold = hold  # the stream stays open and silent after a message until an interrupt comes
        self.received: list[tuple[str, str, Any]] = []  # (method, path, body)
        self.history: list[dict[str, Any]] = []
        self.keys: set[str] = set()
        self.messages = 0
        self.refuse = False
        self.mute = False  # a stream says nothing, whatever the session does: only the history knows
        self.agents = 0
        self._cond = threading.Condition()
        self._cut = False
        outer = self

        class Handler(BaseHTTPRequestHandler):
            def log_message(self, *a: Any) -> None:
                pass

            def _body(self) -> Any:
                n = int(self.headers.get("content-length") or 0)
                return json.loads(self.rfile.read(n) or b"{}")

            def _json(self, code: int, value: Any) -> None:
                data = json.dumps(value).encode()
                self.send_response(code)
                self.send_header("content-type", "application/json")
                self.send_header("content-length", str(len(data)))
                self.end_headers()
                self.wfile.write(data)

            def do_POST(self) -> None:
                outer.keys.add(self.headers.get("x-api-key", ""))
                if outer.refuse:
                    return self._json(401, {})
                body = self._body()
                outer.received.append(("POST", self.path, body))
                if self.path == "/v1/environments":
                    return self._json(200, {"id": "env_1"})
                if self.path == "/v1/agents":
                    outer.agents += 1
                    return self._json(200, {"id": f"agent_{outer.agents}", "version": 1})
                if self.path == "/v1/sessions":
                    return self._json(200, {"id": "sesn_1"})
                if self.path == "/v1/sessions/sesn_1/events":
                    for e in body.get("events", []):
                        outer._receive(e)
                    return self._json(200, {})
                self._json(404, {})

            def do_GET(self) -> None:
                outer.keys.add(self.headers.get("x-api-key", ""))
                outer.received.append(("GET", self.path, None))
                if self.path.startswith("/v1/sessions/sesn_1/events"):
                    with outer._cond:
                        return self._json(200, {"data": list(outer.history), "next_page": None})
                if self.path.startswith("/v1/sessions/sesn_1/stream"):
                    return outer._stream(self)
                self._json(404, {})

        self.server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self.server.daemon_threads = True
        self.url = f"http://127.0.0.1:{self.server.server_address[1]}"
        threading.Thread(target=self.server.serve_forever, daemon=True).start()

    def new_session(self) -> None:
        """The next session the platform creates starts from nothing (it answers the same id)."""
        self.history.clear()
        self.messages = 0

    def _receive(self, e: dict[str, Any]) -> None:
        with self._cond:
            if e.get("type") == "user.interrupt":
                self._emit(event("session.status_idle", 90 + len(self.history), stop_reason={"type": "end_turn"}))
            elif e.get("type") == "user.message":
                self.messages += 1
                if not self.hold:
                    for ev in self.script[min(self.messages, len(self.script)) - 1]:
                        self._emit(ev)

    def _emit(self, ev: dict[str, Any]) -> None:
        self.history.append(ev)
        self._cond.notify_all()

    def _stream(self, h: BaseHTTPRequestHandler) -> None:
        h.send_response(200)
        h.send_header("content-type", "text/event-stream")
        h.end_headers()
        h.wfile.write(b": open\n\n")
        h.wfile.flush()
        sent = 0
        with self._cond:
            at = len(self.history)  # a stream carries what comes after it opens; the history holds the rest
        try:
            while True:
                with self._cond:
                    while at >= len(self.history) or self.mute:
                        self._cond.wait(timeout=0.1)
                        if self.server_closed:
                            return
                    if at > len(self.history):
                        at = len(self.history)  # a new session emptied the history
                    ev = self.history[at]
                    at += 1
                h.wfile.write(f"event: {ev['type']}\ndata: {json.dumps(ev)}\n\n".encode())
                h.wfile.flush()
                sent += 1
                if self.cut_after is not None and sent >= self.cut_after and not self._cut:
                    self._cut = True
                    return  # the connection drops; what was not sent stays in the history
        except OSError:
            return

    server_closed = False

    def close(self) -> None:
        self.server_closed = True
        self.server.shutdown()
        self.server.server_close()

    def posts(self, path_end: str) -> list[Any]:
        return [b for m, p, b in self.received if m == "POST" and p.endswith(path_end)]

    def sent(self, kind: str) -> list[dict[str, Any]]:
        return [e for b in self.posts("/events") for e in b["events"] if e["type"] == kind]


@pytest.fixture
def anthropic():
    made: list[Anthropic] = []

    def make(*a: Any, **kw: Any) -> Anthropic:
        made.append(Anthropic(*a, **kw))
        return made[-1]

    yield make
    for m in made:
        m.close()


def a_work(tmp_path) -> Work:
    return Work.of(Settings(home=None, runtime=tmp_path / "data"), tmp=tmp_path / "tmp")


def cloud(tmp_path, api: Anthropic | None = None, *, key=True, budget: float | None = 5.0) -> ManagedCloud:
    home = tmp_path / "managed-home"
    home.mkdir(exist_ok=True)
    if key:
        (home / ".env").write_text(f"ANTHROPIC_API_KEY={KEY}\n")
    return ManagedCloud(
        tmp_path / "logs",
        work=a_work(tmp_path),
        managed_dir=home,
        api=api.url if api else "http://127.0.0.1:9",
        budget=budget,
        watchdog=2.0,
    )


def launch(tmp_path, run="r-1", text="Relis la carte", kit=None, **kw) -> Launch:
    return Launch(
        session="s-1",
        run=run,
        told=((text, ()),),
        cwd=PlaceKey("local:" + str(tmp_path).lstrip("/")),
        model="sonnet",
        harness="managed",
        kit=kit,
        token="run-token",
        **kw,
    )


def wait_ended(c: ManagedCloud, ref, timeout=20.0):
    stop = time.monotonic() + timeout
    while time.monotonic() < stop:
        ev = c.observe(ref, steps=10)
        if not ev.alive and ev.exit_code is not None:
            return ev
        time.sleep(0.05)
    raise AssertionError(f"the run did not end: {c.observe(ref)}")


def lines(tmp_path, run="r-1") -> list[dict[str, Any]]:
    return [json.loads(x) for x in (tmp_path / "logs" / f"{run}.jsonl").read_text().splitlines()]


# ------------------------------------------------------------------ launch and observe


def test_a_launch_is_read_back_as_a_run_with_its_native_id_its_say_and_its_cost(tmp_path, anthropic):
    api = anthropic()
    c = cloud(tmp_path, api)
    ref = c.launch(launch(tmp_path))
    ev = wait_ended(c, ref)
    assert ev.exit_code == 0
    assert ev.native == "sesn_1"
    assert [s.text for s in ev.steps if s.kind == "say"] == ["Bonjour !"]
    assert (ev.summary.cost, ev.summary.per_run, ev.summary.error) == (0.12, False, False)
    assert api.sent("user.message")[0]["content"] == [{"type": "text", "text": "Relis la carte"}]
    assert lines(tmp_path)[0] == {"type": "debussy.session", "id": "sesn_1"}
    assert lines(tmp_path)[-1] == {"type": "debussy.end", "why": "done"}
    assert api.keys == {KEY}  # the key goes in a header, never in the run's environment
    assert KEY not in (tmp_path / "logs" / "r-1.jsonl").read_text()


def test_the_agent_of_the_platform_is_made_once_for_a_content_and_not_at_each_run(tmp_path, anthropic):
    api = anthropic()
    c = cloud(tmp_path, api)
    kit = Kit(agent="vivaldi", persona="Tu es Vivaldi.", instructions="Livre.", tools=("Bash", "Read"), model="opus")
    wait_ended(c, c.launch(launch(tmp_path, "r-1", kit=kit)))
    api.new_session()
    wait_ended(c, c.launch(launch(tmp_path, "r-2", kit=kit)))
    (agent, *_) = api.posts("/v1/agents")
    assert api.agents == 1 and len(api.posts("/v1/environments")) == 1 and len(api.posts("/v1/sessions")) == 2
    assert agent["model"] == "claude-opus-5-5" and agent["system"] == "Tu es Vivaldi.\n\nLivre."
    toolset, custom = agent["tools"]
    assert {t["name"] for t in toolset["configs"] if not t["enabled"]} == {"web_fetch", "web_search", "write", "edit", "glob", "grep"}
    assert custom["name"] == "debussy" and custom["input_schema"]["additionalProperties"] is False
    assert api.posts("/v1/sessions")[0]["budget"] == {"type": "limit", "max_list_cost": {"amount": "5", "currency": "USD"}}


def test_a_kit_with_other_content_makes_another_agent(tmp_path, anthropic):
    api = anthropic()
    c = cloud(tmp_path, api)
    wait_ended(c, c.launch(launch(tmp_path, "r-1", kit=Kit(agent="a", instructions="un"))))
    api.new_session()
    wait_ended(c, c.launch(launch(tmp_path, "r-2", kit=Kit(agent="a", instructions="deux"))))
    assert api.agents == 2


# ------------------------------------------------------------------ send, kill


def test_send_wakes_the_same_session_and_writes_only_what_the_run_brought(tmp_path, anthropic):
    second = [
        event("agent.message", 11, content=[{"type": "text", "text": "Encore."}]),
        event("session.status_idle", 12, stop_reason={"type": "end_turn"}),
    ]
    api = anthropic([TURN, second])
    c = cloud(tmp_path, api)
    wait_ended(c, c.launch(launch(tmp_path, "r-1")))
    ref = c.send("sesn_1", launch(tmp_path, "r-2", text="Et ensuite ?"))
    ev = wait_ended(c, ref)
    assert ev.exit_code == 0 and ev.native == "sesn_1"
    assert [m["content"][0]["text"] for m in api.sent("user.message")] == ["Relis la carte", "Et ensuite ?"]
    assert len(api.posts("/v1/sessions")) == 1  # no new session
    assert [s.text for s in ev.steps if s.kind == "say"] == ["Encore."]  # the first run's events are not this run's
    transcript = (tmp_path / "managed-home" / "sessions" / "sesn_1.jsonl").read_text().splitlines()
    assert [json.loads(x)["id"] for x in transcript] == [
        "evt_1",
        "evt_2",
        "evt_3",
        "evt_11",
        "evt_12",
    ]  # one file, every run, no event twice


def test_a_kill_interrupts_the_session_and_the_run_ends_interrupted(tmp_path, anthropic):
    api = anthropic(hold=True)
    c = cloud(tmp_path, api)
    ref = c.launch(launch(tmp_path))
    stop = time.monotonic() + 10
    while not api.sent("user.message") and time.monotonic() < stop:
        time.sleep(0.05)
    time.sleep(0.3)  # the pump is following the stream
    c.kill(ref)
    stop = time.monotonic() + 10
    while lines(tmp_path)[-1]["type"] != "debussy.end" and time.monotonic() < stop:
        time.sleep(0.05)
    # SIGTERM reaches the supervisor too, as it does for `claude -p`: the pump's 143 is not written, the stream says how it ended
    assert lines(tmp_path)[-1] == {"type": "debussy.end", "why": "interrupted"}
    assert len(api.sent("user.interrupt")) == 1
    ev = c.observe(ref)
    assert ev.alive is False and ev.summary.error is False


# ------------------------------------------------------------------ a stream that drops


def test_a_stream_cut_in_the_middle_loses_no_event_and_writes_none_twice(tmp_path, anthropic):
    turn = [
        event("agent.message", 1, content=[{"type": "text", "text": "un"}]),
        event("agent.message", 2, content=[{"type": "text", "text": "deux"}]),
        event("agent.message", 3, content=[{"type": "text", "text": "trois"}]),
        event("session.status_idle", 4, stop_reason={"type": "end_turn"}),
    ]
    api = anthropic([turn], cut_after=2)
    c = cloud(tmp_path, api)
    ev = wait_ended(c, c.launch(launch(tmp_path)))
    assert ev.exit_code == 0
    ids = [x["id"] for x in lines(tmp_path) if "id" in x and x["type"] != "debussy.session"]
    assert ids == ["evt_1", "evt_2", "evt_3", "evt_4"]
    assert len([p for m, p, _ in api.received if p.startswith("/v1/sessions/sesn_1/stream")]) == 2  # opened again


@pytest.mark.slow
def test_a_stream_that_says_nothing_is_dropped_by_the_watchdog_and_the_history_fills_the_gap(tmp_path, anthropic):
    api = anthropic(hold=True)
    c = cloud(tmp_path, api)  # the watchdog is 2 s
    ref = c.launch(launch(tmp_path))
    stop = time.monotonic() + 10
    while not api.sent("user.message") and time.monotonic() < stop:
        time.sleep(0.05)
    api.mute = True
    with api._cond:  # the events land in the history while the stream says nothing
        api.history.extend(TURN)
    assert wait_ended(c, ref).exit_code == 0


# ------------------------------------------------------------------ how a run goes wrong


def test_a_session_stopped_by_its_budget_fails_the_run_with_the_reason(tmp_path, anthropic):
    turn = [event("session.usage", 1, list_cost="520"), event("session.status_idle", 2, stop_reason={"type": "budget_reached"})]
    c = cloud(tmp_path, anthropic([turn]))
    ev = wait_ended(c, c.launch(launch(tmp_path)))
    assert ev.exit_code == 3
    assert ev.summary.error is True
    assert ev.summary.result == "budget de session atteint : 5.20 $ sur 5 $ ; la session distante reste en pause"


def test_a_session_the_platform_ends_in_error_is_a_failed_run(tmp_path, anthropic):
    c = cloud(tmp_path, anthropic([[event("session.status_terminated", 1)]]))
    ev = wait_ended(c, c.launch(launch(tmp_path)))
    assert ev.exit_code == 4 and ev.summary.error is True


def test_a_key_the_platform_refuses_ends_the_run_without_the_key_in_any_file(tmp_path, anthropic):
    api = anthropic()
    api.refuse = True
    c = cloud(tmp_path, api)
    ev = wait_ended(c, c.launch(launch(tmp_path)))
    assert ev.exit_code == 1
    assert ev.summary.result == "la clé Anthropic est refusée"
    for f in (tmp_path / "logs").iterdir():
        assert KEY not in f.read_text()


def test_a_platform_that_cannot_be_reached_at_the_start_is_a_pump_that_could_not_run(tmp_path):
    c = cloud(tmp_path)  # nothing listens on its address
    ev = wait_ended(c, c.launch(launch(tmp_path)))
    assert ev.exit_code == 1 and ev.summary.error is True and ev.summary.result.startswith("Anthropic est injoignable")


# ------------------------------------------------------------------ ready


def test_it_is_not_ready_without_a_key_or_without_a_budget_and_says_why(tmp_path):
    assert "clé" in cloud(tmp_path, key=False).ready("managed")
    assert "DEBUSSY_MANAGED_BUDGET" in cloud(tmp_path, budget=None).ready("managed")
    assert cloud(tmp_path).ready("managed") == ""
    with pytest.raises(LaunchError, match="DEBUSSY_MANAGED_BUDGET"):
        cloud(tmp_path, budget=None).launch(launch(tmp_path))


def test_the_shells_anthropic_key_is_not_in_the_pumps_environment(tmp_path, anthropic, monkeypatch):
    monkeypatch.setenv("ANTHROPIC_API_KEY", "sk-the-shell-key")
    api = anthropic()
    c = cloud(tmp_path, api)
    wait_ended(c, c.launch(launch(tmp_path)))
    assert api.keys == {KEY}  # the instance's key, not the shell's
