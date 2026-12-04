"""`POST /cli` (card 221, 221-4): the CLI of a run's work, run by the gateway as the session its token proves. The route runs the real
`debussy` in a subprocess, on a ledger in a file; a run's token is the only key, the Director's session opens nothing here."""

import base64
import contextlib
import http.client
import json
import os
import signal
import socket
import threading
import time
from dataclasses import replace
from typing import Any

import pytest
import uvicorn
from fastapi.testclient import TestClient

from debussy.kernel.director import Directors
from debussy.kernel.settings import Settings
from debussy.kernel.work import Work
from debussy.session import Start, Tell
from debussy.session.claude import read_stream
from debussy.session.harnesses import Harnesses
from debussy.session.remote import Remote
from debussy.session.runner import Traits
from debussy_gateway import cli
from debussy_gateway.app import create_app

BOARD = '[board]\nname = "R"\n[[states]]\nid = "build"\n[[states]]\nid = "done"\nend = "success"\n[[types]]\nid = "work"\n'


@pytest.fixture
def served(file_world, tmp_path, gateway):
    """A client on the bricks of a world whose ledger is a file, which the `debussy` the route runs opens too."""
    settings = Settings(home=None, runtime=tmp_path / "runtime", instance=None)
    return file_world, gateway(file_world.debussy_for(settings))


def a_run(world, name="alpha"):
    """A live run of a session `name`: (the session, the run, its token)."""
    told = world.sessions.tell(Tell(owner=f"ticket:{name}", role="lead", name=name, text="go", start=Start(cwd="/w", instructions="x")))
    return told.session, told.run, world.agent.launches[-1][0].token


def call(client, token, *argv, env=None, stdin=None, cwd="/", files=None):
    """What the route answers: (status, the lines it streamed as dicts, stdout, stderr, exit) with the bytes put back."""
    headers = {"authorization": f"Bearer {token}"} if token is not None else {}
    body: dict[str, Any] = {
        "argv": list(argv),
        "cwd": cwd,
        "env": env or {},
        "stdin": base64.b64encode(stdin).decode() if stdin is not None else None,
    }
    if files is not None:  # what a runner's launcher sends; the Hub's sends none
        body["files"] = files
    with client.stream("POST", "/cli", json=body, headers=headers) as r:
        if r.status_code != 200:
            r.read()
            return r.status_code, r.json(), b"", b"", None
        lines = [json.loads(x) for x in r.iter_lines() if x]
    out = b"".join(base64.b64decode(x["out"]) for x in lines if "out" in x)
    err = b"".join(base64.b64decode(x["err"]) for x in lines if "err" in x)
    return 200, lines, out, err, [x["exit"] for x in lines if "exit" in x]


def test_with_a_live_token_whoami_is_the_token_s_session_whatever_the_env_claims(served):
    world, client = served
    session, _, token = a_run(world)
    other, _, _ = a_run(world, "beta")
    status, _, out, err, code = call(
        client, token, "whoami", env={"DEBUSSY_SESSION_ID": other, "DEBUSSY_RUN_ID": "x", "DEBUSSY_TOKEN": token}
    )
    assert status == 200 and code == [0], err
    assert f"session {session}\n" in out.decode() and "name alpha" in out.decode()


def test_the_token_of_an_ended_run_answers_401(served):
    world, client = served
    _, run, token = a_run(world)
    world.agent.finish(run)
    world.sessions.sweep()
    status, body, *_ = call(client, token, "whoami")
    assert status == 401 and body["code"] == "NO_RUN" and body["detail"]


def test_without_a_token_or_with_the_director_s_session_cli_answers_401(served, tmp_path):
    world, client = served
    a_run(world)
    for token in (None, "", "not-a-token"):
        status, body, *_ = call(client, token, "whoami")
        assert status == 401 and body["code"] == "NO_RUN", token
    (tmp_path / "director").mkdir()
    (tmp_path / "director" / "director.key").write_text("la-cle\n")
    settings = Settings(home=None, runtime=tmp_path / "runtime", instance=None)
    app = create_app(world.debussy_for(settings), directors=Directors(tmp_path / "director"), sweep_every=0, update_every=0, watch_every=0)
    with TestClient(app) as door:
        assert door.post("/director", json={"key": "la-cle"}).status_code == 204  # the Director's session, the cookie the client keeps
        assert door.get("/sessions").status_code == 200  # it opens every other route
        status, body, *_ = call(door, None, "whoami")
        assert status == 401 and body["code"] == "NO_RUN"  # and never this one


def test_the_stream_carries_out_and_err_apart_and_the_exact_exit(served):
    world, client = served
    _, _, token = a_run(world)
    world.define("recaps", BOARD)
    _, lines, out, err, code = call(client, token, "whoami")
    assert code == [0] and out and not err and list(lines[-1]) == ["exit"]  # the exit ends the stream
    assert call(client, token, "card", "create", "--title", "T", "--board", "recaps")[4] == [0]
    assert call(client, token, "card", "state", "--id", "1", "--to", "done")[4] == [0]
    _, _, out, err, code = call(client, token, "card", "show", "--id", "999")
    assert code == [1] and not out and err  # not found: on stderr alone
    assert call(client, token, "card", "show", "--no-such-option")[4] == [2]  # a request the CLI rejects
    assert call(client, token, "card", "prune", "--id", "1")[4] == [3]  # refused: no recap yet


@pytest.fixture
def live(file_world, tmp_path, monkeypatch):
    """A real server on a free port, serving the bricks of a world on a file, and the `debussy` the route runs a script of the test's."""
    script = tmp_path / "debussy"
    script.write_text(f"#!/bin/sh\necho $$ > {tmp_path}/pid\nexec sleep 60\n")
    script.chmod(0o755)
    monkeypatch.setattr(cli, "work_of", lambda settings: replace(Work.of(settings), debussy=script))
    settings = Settings(home=None, runtime=tmp_path / "runtime", instance=None)
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        port = s.getsockname()[1]
    app = create_app(file_world.debussy_for(settings), sweep_every=0, update_every=0, watch_every=0)
    server = uvicorn.Server(uvicorn.Config(app, host="127.0.0.1", port=port, log_level="error"))
    thread = threading.Thread(target=server.run, daemon=True)
    thread.start()
    while not server.started:
        time.sleep(0.01)
    yield file_world, port, tmp_path / "pid"
    server.should_exit = True
    thread.join(5)


@pytest.mark.slow
def test_a_client_gone_kills_the_command_s_group(live):
    world, port, pidfile = live
    _, _, token = a_run(world)
    conn = http.client.HTTPConnection("127.0.0.1", port, timeout=10)
    body = json.dumps({"argv": ["x"], "cwd": "/", "env": {}, "stdin": None})
    conn.request("POST", "/cli", body, {"authorization": f"Bearer {token}", "content-type": "application/json"})
    deadline = time.monotonic() + 10
    while not pidfile.exists() and time.monotonic() < deadline:
        time.sleep(0.05)
    pid = int(pidfile.read_text())
    os.kill(pid, 0)  # alive while the client is there
    conn.sock.shutdown(socket.SHUT_RDWR)
    conn.close()  # the client is gone
    deadline = time.monotonic() + 8
    while time.monotonic() < deadline:
        try:
            os.kill(pid, 0)
        except ProcessLookupError:
            return
        time.sleep(0.1)
    with contextlib.suppress(ProcessLookupError):
        os.killpg(pid, signal.SIGKILL)
    raise AssertionError("the command outlived its client")


def test_a_file_sent_by_a_runner_run_is_read_by_the_cli_at_the_hub(served, tmp_path, monkeypatch):
    world, client = served
    _, _, token = a_run(world)
    reader = tmp_path / "reader"
    reader.write_text('#!/bin/sh\ncat "$1"\npwd\n')  # a command that reads the path it is given, where it runs
    reader.chmod(0o755)
    monkeypatch.setattr(cli, "work_of", lambda settings: replace(Work.of(settings), debussy=reader))
    body: dict[str, Any] = {"argv": ["notes/brief.md"], "cwd": "/on/the/runners/machine", "env": {}, "stdin": None}
    sent = {"notes/brief.md": base64.b64encode(b"from the runner\n").decode()}
    with client.stream("POST", "/cli", json={**body, "files": sent}, headers={"authorization": f"Bearer {token}"}) as r:
        lines = [json.loads(x) for x in r.iter_lines() if x]
    out = b"".join(base64.b64decode(x["out"]) for x in lines if "out" in x).decode()
    assert [x["exit"] for x in lines if "exit" in x] == [0]
    assert out.startswith("from the runner\n")  # the file is where its relative path says, in a folder of the Hub's
    assert "/on/the/runners/machine" not in out and out.strip().splitlines()[-1] != "/"


def a_runner_run(world, name="alpha"):
    """A live run of a session at a runner whose order the runner took: (the session, the secret of the take, which is the run's token)."""
    world.sessions._runner = Harnesses(
        [world.agent], remote=Remote(world.runners, {"claude": read_stream})
    )  # the world's router reaches runners
    runner = world.runners.join("jc", "laptop").id
    told = world.sessions.tell(
        Tell(owner=f"ticket:{name}", role="lead", name=name, text="go", start=Start(cwd="runtime:work/1", instructions="x", runner=runner))
    )
    (order,) = world.runners.pending(runner, 0)
    return told.session, world.runners.take(runner, order.id).secret


def test_a_runner_run_s_cli_acts_as_its_session_through_the_door(served):
    world, client = served
    session, secret = a_runner_run(world)
    other, _, _ = a_run(world, "beta")
    status, _, out, err, code = call(client, secret, "whoami", env={"DEBUSSY_SESSION_ID": other}, files={})
    assert status == 200 and code == [0], err
    assert f"session {session}\n" in out.decode() and "name alpha" in out.decode()


def test_a_verb_of_the_machine_from_a_runner_run_is_refused(served):
    world, client = served
    _, secret = a_runner_run(world)
    for argv in (("run", "--", "true"), ("test",), ("card", "artifact", "--id", "1", "--run", "x")):
        status, _, out, err, code = call(client, secret, *argv, files={})
        assert (status, code, out) == (200, [3], b""), argv  # refused: the stream says it, exit 3
        assert "travaille ailleurs" in err.decode()
    _, _, _, _, code = call(client, secret, "whoami", files={})
    assert code == [0]  # what is not of the machine still runs


@pytest.mark.proves("334:C3")
def test_a_verb_of_the_machine_from_a_cloud_run_is_refused_and_a_read_is_not(served):
    world, client = served
    world.agent._known += (Traits("sky", "Sky", cloud=True),)
    told = world.sessions.tell(
        Tell(owner="ticket:sky", role="lead", name="sky", text="go", start=Start(cwd="/w", instructions="x", harness="sky"))
    )
    token = world.agent.launches[-1][0].token
    assert told.run
    for argv in (("run", "--", "echo", "x"), ("test",), ("card", "artifact", "--id", "1", "--run", "x")):
        status, _, out, err, code = call(client, token, *argv, files={})
        assert (status, code, out) == (200, [3], b""), argv
        assert "travaille ailleurs" in err.decode()
    _, _, _, _, code = call(client, token, "whoami", files={})
    assert code == [0]


@pytest.mark.proves("334:C4")
def test_a_cloud_run_reads_no_file_of_the_machine_through_its_arguments(served):
    world, client = served
    world.agent._known += (Traits("sky", "Sky", cloud=True),)
    world.sessions.tell(
        Tell(owner="ticket:sky", role="lead", name="sky", text="go", start=Start(cwd="/w", instructions="x", harness="sky"))
    )
    token = world.agent.launches[-1][0].token
    base = ("card", "artifact", "--id", "1", "--type", "review")
    for tail in (
        ("--file", "/etc/hosts"),
        ("--file", "../x"),
        ("--file=/etc/hosts",),
        ("--file", "~/.ssh/id_ed25519"),
        ("--file=a/../../x",),
    ):
        status, _, out, err, code = call(client, token, *base, *tail, files={})
        assert (status, code, out) == (200, [3], b""), tail
        assert "files" in err.decode()
    _, _, _, _, code = call(client, token, "whoami", files={})
    assert code == [0]  # an argument that is no path still runs
