"""The launcher of the work (card 221, 221-5): the script `Work` writes, run for real against a real gateway on a free port. It knows a URL
and reads a run token; the `debussy` the gateway runs for it is a stand-in whose behaviour the argument chooses."""

import base64
import contextlib
import hashlib
import http.server
import json
import os
import signal
import socket
import ssl
import subprocess
import sys
import threading
import time
from dataclasses import replace
from pathlib import Path
from typing import Any, ClassVar

import pytest
import uvicorn

from debussy.kernel.settings import Settings
from debussy.kernel.work import Work
from debussy.session import Start, Tell
from debussy_gateway import cli
from debussy_gateway.app import create_app

STAND_IN = """#!{python}
import os, sys, time
what, *rest = sys.argv[1:]
if what == "exit":
    sys.exit(int(rest[0]))
if what == "both":
    sys.stdout.write("to stdout\\n"); sys.stdout.flush()
    sys.stderr.write("to stderr\\n"); sys.stderr.flush()
if what == "file":  # `--file`: a path as the command reads it, where it runs
    sys.stdout.write(open(rest[0]).read())
if what == "env":
    sys.stdout.write(",".join(sorted(k for k in os.environ if k.startswith("DEBUSSY_"))))
if what == "who":
    sys.stdout.write(os.environ["DEBUSSY_SESSION_ID"])
if what == "sleep":
    open(rest[0], "w").write(str(os.getpid()))
    time.sleep(60)
if what == "job":  # `debussy test` as it waits: a real job of the queue (its own supervisor, its own group), then waits for it
    from pathlib import Path
    from debussy.kernel.caller import DIRECTOR
    from debussy.kernel.settings import Settings
    from debussy.queue import wire
    from debussy.schema import open_ledger
    runtime = Path(rest[1])
    queue = wire(open_ledger(runtime / "debussy.sqlite"), Settings(home=None, runtime=runtime, instance=None, env={{}}))
    code = "import os, time; open(%r, 'w').write(str(os.getpid())); time.sleep(60)" % rest[0]
    queue.submit([sys.executable, "-c", code], str(runtime), DIRECTOR)
    time.sleep(60)
if what == "marker":
    open(rest[0], "w").write("it ran")
"""


def free_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return int(s.getsockname()[1])


def a_run(world, name="alpha"):
    told = world.sessions.tell(Tell(owner=f"ticket:{name}", role="lead", name=name, text="go", start=Start(cwd="/w", instructions="x")))
    return told.session, told.run, world.agent.launches[-1][0].token


class Launcher:
    """The launcher of a gateway at `port`, as `Work` writes it, and the way to run it as a command of the work does."""

    def __init__(self, tmp_path: Path, port: int):
        settings = Settings(home=None, runtime=tmp_path / "runtime", instance=None, env={"DEBUSSY_GATEWAY_PORT": str(port)})
        self.work = Work.of(settings, tmp=tmp_path / "tmp")
        self.path = self.work.bin / "debussy"
        self.work.env({})  # written

    def popen(self, *argv, token: str | None, cwd=None, path=None, env=None, **kw) -> subprocess.Popen[str]:
        env = {"PATH": path or os.environ["PATH"], "HOME": os.environ["HOME"], **({"DEBUSSY_TOKEN": token} if token else {}), **(env or {})}
        return subprocess.Popen([str(self.path), *argv], env=env, cwd=cwd, text=True, **kw)

    def run(self, *argv, token: str | None, cwd=None, stdin=subprocess.DEVNULL, input=None, path=None, env=None, timeout=30):
        kw = {"stdin": subprocess.PIPE} if input is not None else {"stdin": stdin}
        p = self.popen(*argv, token=token, cwd=cwd, path=path, env=env, stdout=subprocess.PIPE, stderr=subprocess.PIPE, **kw)
        out, err = p.communicate(input, timeout=timeout)
        return p.returncode, out, err


@pytest.fixture
def gate(file_world, tmp_path, monkeypatch):
    """A real gateway on a free port that runs the stand-in for `debussy`; yields the world and the launcher that reaches it."""
    stand_in = tmp_path / "stand-in"
    stand_in.write_text(STAND_IN.format(python=sys.executable))
    stand_in.chmod(0o755)
    monkeypatch.setattr(cli, "work_of", lambda settings: replace(Work.of(settings), debussy=stand_in))
    port = free_port()
    settings = Settings(home=None, runtime=tmp_path / "runtime", instance=None, env={"DEBUSSY_GATEWAY_PORT": str(port)})
    app = create_app(file_world.debussy_for(settings), sweep_every=0, update_every=0, repository_every=0, watch_every=0)
    server = uvicorn.Server(uvicorn.Config(app, host="127.0.0.1", port=port, log_level="error"))
    thread = threading.Thread(target=server.run, daemon=True)
    thread.start()
    while not server.started:
        time.sleep(0.01)
    yield file_world, Launcher(tmp_path, port)
    server.should_exit = True
    thread.join(5)


def test_the_launcher_gives_back_the_exact_codes(gate):
    world, launcher = gate
    _, _, token = a_run(world)
    for code in (0, 1, 2, 3, 7):
        assert launcher.run("exit", str(code), token=token)[0] == code
    assert launcher.run("exit", "3", token="not-a-token")[0] == 3  # the gateway's refusal is 3 too, said otherwise on stderr


def test_the_launcher_keeps_stdout_and_stderr_apart(gate):
    world, launcher = gate
    _, _, token = a_run(world)
    code, out, err = launcher.run("both", token=token)
    assert (code, out, err) == (0, "to stdout\n", "to stderr\n")


def test_the_launcher_reads_a_file_from_stdin_and_one_relative_to_its_cwd(gate, tmp_path):
    world, launcher = gate
    _, _, token = a_run(world)
    (tmp_path / "here.md").write_text("relative to the cwd")
    assert launcher.run("file", "here.md", token=token, cwd=tmp_path)[1] == "relative to the cwd"
    assert launcher.run("file", "/dev/stdin", token=token, input="piped in")[1] == "piped in"  # a pipe: read
    with (tmp_path / "here.md").open() as f:
        assert launcher.run("file", "/dev/stdin", token=token, stdin=f)[1] == "relative to the cwd"  # a file: read
    # a terminal or /dev/null is never waited for: the run ends, the command reads nothing
    code, out, _ = launcher.run("file", "/dev/stdin", token=token, stdin=subprocess.DEVNULL, timeout=15)
    assert (code, out) == (0, "")


def test_the_work_s_environment_is_the_gateway_s_to_complete(gate):
    """Who asks is the token's, whatever the work declares: the command is run as the session of its run."""
    world, launcher = gate
    session, _, token = a_run(world)
    assert launcher.run("who", token=token)[1] == session
    out = launcher.run("env", token=token)[1].split(",")
    assert "DEBUSSY_TOKEN" in out and "DEBUSSY_SESSION_ID" in out and "DEBUSSY_RUN_ID" in out


def test_the_launcher_of_an_ended_run_exits_3(gate, tmp_path):
    world, launcher = gate
    _, run, token = a_run(world)
    assert launcher.run("exit", "0", token=token)[0] == 0
    world.agent.finish(run)
    world.sessions.sweep()
    marker = tmp_path / "marker"
    code, out, err = launcher.run("marker", str(marker), token=token)
    assert code == 3 and not out and "token" in err and not marker.exists()  # refused at the door: nothing ran


def test_without_a_token_the_launcher_exits_3(gate, tmp_path):
    _, launcher = gate
    marker = tmp_path / "marker"
    code, _, err = launcher.run("marker", str(marker), token=None)
    assert code == 3 and "DEBUSSY_TOKEN" in err and not marker.exists()


def test_with_the_gateway_down_the_launcher_exits_1_and_falls_back_on_nothing(tmp_path):
    marker = tmp_path / "marker"
    launcher = Launcher(tmp_path, free_port())  # nothing listens there
    code, out, err = launcher.run("marker", str(marker), token="tok")
    assert code == 1 and not out and launcher.work.url in err and "not reached" in err
    assert not marker.exists()  # no ledger opened, no command run beside the gateway


def test_a_stream_cut_before_the_exit_is_exit_1_with_its_reason(tmp_path):
    class Cut(http.server.BaseHTTPRequestHandler):
        def do_POST(self):
            self.rfile.read(int(self.headers["content-length"]))
            self.send_response(200)
            self.send_header("content-type", "application/x-ndjson")
            self.send_header("content-length", "40")  # promises more than it sends
            self.end_headers()
            self.wfile.write(b'{"out": "c29tZQ=="}\n')

        def log_message(self, *a):
            pass

    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Cut)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    try:
        code, out, err = Launcher(tmp_path, server.server_address[1]).run("x", token="tok")
    finally:
        server.shutdown()
    assert code == 1 and out == "some" and "before the command's code" in err  # what came is kept, the cut is said


def test_without_python3_on_the_path_the_message_says_python3(gate):
    """`env python3` is all the launcher needs; when it is missing, the shell's own 127 names it."""
    _, launcher = gate
    code, _, err = launcher.run("exit", "0", token="tok", path="/nonexistent")
    assert code == 127 and "python3" in err


def test_the_launcher_names_no_interpreter_of_a_virtualenv(gate):
    _, launcher = gate
    first = launcher.path.read_text().splitlines()[0]
    assert first == "#!/usr/bin/env python3" and ".venv" not in launcher.path.read_text()


def alive(pid: int) -> bool:
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    return True


def until(condition, seconds: float, said: str):
    deadline = time.monotonic() + seconds
    while time.monotonic() < deadline:
        if found := condition():
            return found
        time.sleep(0.05)
    raise AssertionError(said)


@pytest.mark.slow
def test_a_launcher_killed_kills_its_command_and_spares_the_job_it_submitted(gate, tmp_path):
    """The command waits for a real job of the queue, submitted through `/cli`; its launcher is killed: the command goes, the job goes on."""
    world, launcher = gate
    _, _, token = a_run(world)
    jobpid = tmp_path / "job-pid"
    p = launcher.popen("job", str(jobpid), str(tmp_path / "runtime"), token=token, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    job = None
    try:
        job = int(until(lambda: jobpid.exists() and jobpid.read_text(), 30, "the job never started"))
        p.kill()
        p.communicate()
        time.sleep(1)  # the gateway sees the cut and stops the command; the job is in a group of its own
        assert alive(job), "the job died with the launcher"
    finally:
        if job and alive(job):
            os.kill(job, signal.SIGKILL)
        p.kill()


@pytest.mark.slow
def test_a_launcher_killed_kills_its_command(gate, tmp_path):
    world, launcher = gate
    _, _, token = a_run(world)
    pidfile = tmp_path / "pid"
    p = launcher.popen("sleep", str(pidfile), token=token, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    pid = int(until(lambda: pidfile.exists() and pidfile.read_text(), 15, "the command never started"))
    try:
        p.kill()
        p.communicate()
        until(lambda: not alive(pid), 10, "the command outlived its launcher")
    finally:
        with contextlib.suppress(ProcessLookupError):
            os.killpg(pid, signal.SIGKILL)


def test_the_launcher_ignores_an_http_proxy(gate):
    """The run token goes to 127.0.0.1 and nowhere else: a proxy in the environment is never asked."""
    world, launcher = gate
    _, _, token = a_run(world)
    seen: list[str] = []

    class Proxy(http.server.BaseHTTPRequestHandler):
        def do_POST(self):
            seen.append(self.headers.get("authorization", ""))
            self.send_response(502)
            self.end_headers()

        def log_message(self, *a):
            pass

    proxy = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Proxy)
    threading.Thread(target=proxy.serve_forever, daemon=True).start()
    try:
        url = f"http://127.0.0.1:{proxy.server_address[1]}"
        code, _, err = launcher.run("exit", "7", token=token, env={"HTTP_PROXY": url, "http_proxy": url, "ALL_PROXY": url})
    finally:
        proxy.shutdown()
    assert code == 7 and not seen, err


class Recorder(http.server.BaseHTTPRequestHandler):
    """A door that answers every command with an exit 0 and keeps what it was sent: `seen`, the (headers, body) of each request."""

    seen: ClassVar[list[tuple[dict[str, str], dict[str, Any]]]] = []

    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers["content-length"])))
        self.seen.append((dict(self.headers), body))
        self.send_response(200)
        self.send_header("content-type", "application/x-ndjson")
        self.end_headers()
        self.wfile.write(b'{"exit": 0}\n')

    def log_message(self, *a):
        pass


def a_door(tmp_path, tls: bool):
    """A recording door on a free port, in TLS with a self-signed certificate when `tls`: (the server, its url, its fingerprint)."""
    handler = type("Seen", (Recorder,), {"seen": []})
    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), handler)
    fingerprint = ""
    if tls:
        cert, key = tmp_path / "cert.pem", tmp_path / "key.pem"
        argv = ["openssl", "req", "-x509", "-newkey", "ec", "-pkeyopt", "ec_paramgen_curve:prime256v1", "-nodes", "-subj", "/CN=door"]
        subprocess.run([*argv, "-keyout", str(key), "-out", str(cert)], check=True, capture_output=True)
        context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
        context.load_cert_chain(cert, key)
        server.socket = context.wrap_socket(server.socket, server_side=True)
        fingerprint = hashlib.sha256(ssl.PEM_cert_to_DER_cert(cert.read_text())).hexdigest()
    threading.Thread(target=server.serve_forever, daemon=True).start()
    return server, f"{'https' if tls else 'http'}://127.0.0.1:{server.server_address[1]}", fingerprint


def runner_launcher(tmp_path, url, fingerprint) -> Launcher:
    launcher = Launcher.__new__(Launcher)
    launcher.work = Work.pinned(url, fingerprint, tmp=tmp_path / "tmp")
    launcher.path = launcher.work.bin / "debussy"
    launcher.work.env({})  # written
    return launcher


def test_the_launcher_refuses_a_hub_whose_fingerprint_changed(tmp_path):
    server, url, fingerprint = a_door(tmp_path, tls=True)
    try:
        (tmp_path / "brief.md").write_text("from the runner")
        right = runner_launcher(tmp_path, url, fingerprint)
        assert right.run("card", "show", "brief.md", token="secret", cwd=tmp_path)[0] == 0
        wrong = runner_launcher(tmp_path, url, "0" * 64)
        code, out, err = wrong.run("card", "show", "brief.md", token="secret", cwd=tmp_path)
    finally:
        server.shutdown()
    assert code == 1 and not out and "fingerprint" in err  # refused, and said why
    assert len(server.RequestHandlerClass.seen) == 1  # only the pinned one reached the door: the token never left for the other


def test_a_runner_launcher_sends_the_files_its_words_name_and_nothing_else(tmp_path):
    server, url, fingerprint = a_door(tmp_path, tls=True)
    try:
        (tmp_path / "sub").mkdir()
        (tmp_path / "sub" / "brief.md").write_text("from the runner")
        (tmp_path / "outside.txt").write_text("not under the cwd")
        launcher = runner_launcher(tmp_path, url, fingerprint)
        cwd = tmp_path / "sub"
        launcher.run("x", "brief.md", "missing.md", "../outside.txt", str(tmp_path / "outside.txt"), "--flag", token="secret", cwd=cwd)
    finally:
        server.shutdown()
    ((headers, body),) = server.RequestHandlerClass.seen
    assert headers["Authorization"] == "Bearer secret"
    assert body["files"] == {"brief.md": base64.b64encode(b"from the runner").decode()}  # a regular file, relative, under the cwd


def test_a_run_at_the_hub_sends_no_files(tmp_path):
    server, _, _ = a_door(tmp_path, tls=False)
    try:
        port = server.server_address[1]
        launcher = Launcher(tmp_path, port)
        (tmp_path / "brief.md").write_text("here")
        assert launcher.run("x", "brief.md", token="tok", cwd=tmp_path)[0] == 0
    finally:
        server.shutdown()
    ((_, body),) = server.RequestHandlerClass.seen
    assert "files" not in body and body["cwd"] == str(tmp_path)  # the Hub's launcher is as it was
