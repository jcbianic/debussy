"""work: the environment of the work Debussy launches for an agent, a session's process, a job's command, a step `debussy test` or
`debussy run` runs in line (ADR 0075, amended by card 221).

The work knows a URL and a run token, and nothing else of Debussy: no variable `DEBUSSY_*` but `DEBUSSY_TOKEN` (who it is, proved by the
gateway) and `DEBUSSY_JOB_ID` (the job it runs under), and none of `CONTEXT` (where the instance is, its Data, the checkout Debussy runs
from, this machine's settings for it). The code an agent builds, Debussy's own on a branch among it, finds no instance. The instance is
reached through the launcher, `<tmp>/debussy-<uid>-<port>/debussy`, first on the work's PATH: a script of Python's standard library
whose constants are the gateway's URL and, for a runner's, the fingerprint of the door's certificate (`Work.pinned`): the work of a runner
reaches the Hub over TLS, pinned, and sends the files its command names. It sends each command to `POST /cli`, and the gateway runs the real Debussy for it.

    work = Work.of(settings)     # the instance's context and the gateway's URL, read once from the settings
    work.env(os.environ)         # an environment for the work: only its token and job, the launcher first on its PATH (written if it must be)
    work.apart(os.environ)       # one for a card's server: no `DEBUSSY_*` at all, no launcher, nothing written"""

from __future__ import annotations

import hashlib
import json
import os
import sys
import tempfile
import uuid
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path

from debussy.kernel.caller import Bearer
from debussy.kernel.instance import LOCAL_KEYS, port
from debussy.kernel.settings import Settings

CONTEXT = ("DEBUSSY_HOME", "DEBUSSY_INSTANCE", "DEBUSSY_RUNTIME", "VIRTUAL_ENV", *LOCAL_KEYS)
LAUNCHER = "debussy"
KEPT = ("DEBUSSY_TOKEN", "DEBUSSY_JOB_ID")  # the `DEBUSSY_*` of a client that the gateway relays: its token, and the job it runs under
CODE = ("PYTHONPATH", "PYTHONHOME", "UV_PROJECT_ENVIRONMENT")  # which code runs the seat's CLI: the work never chooses it
WHO = ("DEBUSSY_SESSION_ID", "DEBUSSY_RUN_ID")  # who asks: told by a token alone


def carried(base: Mapping[str, str]) -> dict[str, str]:
    """`base` as the work carries it: no `DEBUSSY_*` but the token and the job, none of the context."""
    return {k: v for k, v in base.items() if k in KEPT or (not k.startswith("DEBUSSY_") and k not in CONTEXT)}


@dataclass(frozen=True)
class Work:
    """`url`: the gateway's; `bin`: the launcher's folder, outside the runtime and the instance; `context`: what the gateway's command
    gets, resolved; `debussy`: the Debussy it runs."""

    url: str
    bin: Path
    context: Mapping[str, str]
    debussy: Path
    fingerprint: str = ""  # the sha256 of the certificate of a Hub's door: set for the work of a runner (`pinned`), `''` for the Hub's own

    @classmethod
    def of(cls, settings: Settings, python: Path | None = None, tmp: Path | None = None) -> Work:
        """The work of the instance `settings` name, its gateway at the port `kernel.instance.port` resolves, its launcher in `tmp`
        (default: the machine's) and the Debussy it runs the one beside `python` (default: this interpreter, so the Debussy that
        launches the work is the one its agents reach)."""
        number, _ = port(settings.env, "gateway", settings.instance)
        context = {
            "DEBUSSY_RUNTIME": str(settings.runtime.resolve()),
            "DEBUSSY_CLAUDE_DIR": str(settings.claude_dir.resolve()),
            "DEBUSSY_VIBE_DIR": str(settings.vibe_dir.resolve()),
            "DEBUSSY_MANAGED_DIR": str(settings.managed_dir.resolve()),
            "DEBUSSY_GATEWAY_PORT": str(number),  # a command the gateway runs starts runs whose launcher must find it again
            **({"DEBUSSY_INSTANCE": str(settings.instance.folder.resolve())} if settings.instance else {}),
            **({"DEBUSSY_HOME": str(settings.home.resolve())} if settings.home else {}),
        }
        folder = (tmp or Path(tempfile.gettempdir())) / f"debussy-{os.getuid()}-{number}"
        return cls(f"http://127.0.0.1:{number}", folder, context, (python or Path(sys.executable)).parent / LAUNCHER)

    @classmethod
    def pinned(cls, url: str, fingerprint: str, tmp: Path | None = None) -> Work:
        """The work of a runner (ADR 0106 D12): its launcher speaks to the Hub's door at `url`, in TLS, and compares the sha256 of the
        certificate the door shows with `fingerprint` before a byte leaves, the run's token and the files of a command included. It has
        no context to hand on (the Hub's `/cli` has it) and no Debussy of its own to run. Its folder is the launcher's alone, named by the
        door, so that two Hubs never share one."""
        folder = (tmp or Path(tempfile.gettempdir())) / f"debussy-{os.getuid()}-{hashlib.sha256(url.encode()).hexdigest()[:12]}"
        return cls(url, folder, {}, Path(LAUNCHER), fingerprint.lower())

    def env(self, base: Mapping[str, str]) -> dict[str, str]:
        """`base` carried by the work (`carried`), the launcher's folder first on its PATH (once), and without the `bin` of the
        virtualenv `base` names (that one entry: the work installs nothing into the Debussy that launched it); the launcher written
        first when it is not there or says something else."""
        self._ready()
        here = str(self.bin)
        venv = f"{base['VIRTUAL_ENV']}/bin" if base.get("VIRTUAL_ENV") else None
        rest = [p for p in base["PATH"].split(os.pathsep) if p not in (here, venv)] if base.get("PATH") else []
        return {**carried(base), "PATH": os.pathsep.join([here, *rest])}

    def relayed(self, client: Mapping[str, str], base: Mapping[str, str], bearer: Bearer) -> dict[str, str]:
        """The environment of a command the gateway runs for a client (`POST /cli`): what the old launcher gave Debussy. The client's
        own but for its `DEBUSSY_*`, the context and the variables of `CODE` (`DEBUSSY_TOKEN` and `DEBUSSY_JOB_ID` stay), then the gateway's `DEBUSSY_*` that are
        no context and tell nobody (`base`), then the instance's `context`; last, who asks, from the `bearer` the token proved and
        never from the client, whatever it declares. Pure."""
        own = {k: v for k, v in carried(client).items() if k not in CODE}
        gateway = {k: v for k, v in base.items() if k.startswith("DEBUSSY_") and k not in CONTEXT and k not in (*KEPT, *WHO)}
        return {**own, **gateway, **self.context, "DEBUSSY_SESSION_ID": bearer.session, "DEBUSSY_RUN_ID": bearer.run}

    def apart(self, base: Mapping[str, str]) -> dict[str, str]:
        """`base` for a process that is no agent's work, a server of a card (ADR 0097): no variable `DEBUSSY_*` at all, none of `CONTEXT`,
        and a PATH with neither the launcher's folder nor the `bin` of the virtualenv `base` names. Stricter than `env`, which keeps who
        asks and gives the launcher: a server launched from the gateway that ran `debussy` would be the Director. Nothing is written."""
        here = str(self.bin)
        venv = f"{base['VIRTUAL_ENV']}/bin" if base.get("VIRTUAL_ENV") else None
        env = {k: v for k, v in base.items() if k not in CONTEXT and not k.startswith("DEBUSSY_")}
        if "PATH" in env:
            env["PATH"] = os.pathsep.join(p for p in env["PATH"].split(os.pathsep) if p not in (here, venv))
        return env

    def launcher(self) -> str:
        """The launcher's text: a script of Python's standard library (`env python3`, never an interpreter of a virtualenv) whose one
        constant is the gateway's URL. It sends the command, its cwd and its environment to `POST /cli` with the run token, and gives
        back what comes: stdout and stderr apart, then the command's own code. 3: no token, or the gateway refuses it; 1: the gateway
        is not reached or the stream ends before the code, the reason on stderr."""
        return LAUNCHER_SOURCE.replace("@URL@", json.dumps(self.url)).replace("@FINGERPRINT@", json.dumps(self.fingerprint))

    def _ready(self) -> None:
        """The launcher in place: written only when it is missing or says something else (every launch asks), replaced whole, so that a
        process that runs it reads the former text or the new one, never half of it."""
        path, text = self.bin / LAUNCHER, self.launcher()
        try:
            if path.read_text() == text and os.access(path, os.X_OK):
                return
        except OSError:
            pass
        self.bin.mkdir(mode=0o700, parents=True, exist_ok=True)
        mine = self.bin.stat()
        if mine.st_uid != os.getuid() or mine.st_mode & 0o077:
            raise OSError(f"{self.bin} is not the user's alone (owner, mode 0700): refusing to put the launcher there")
        building = self.bin / f".{LAUNCHER}.{uuid.uuid4().hex}"
        building.write_text(text)
        building.chmod(0o755)
        building.replace(path)


LAUNCHER_SOURCE = r'''#!/usr/bin/env python3
# The instance's `debussy` for the work Debussy launches (ADR 0075): it knows the gateway's URL and reads the run token, and sends each
# command to the gateway, which runs it. Standard library only. Written by Debussy.
import base64
import hashlib
import http.client
import json
import os
import ssl
import stat
import sys
import urllib.error
import urllib.parse
import urllib.request

URL = @URL@
FINGERPRINT = @FINGERPRINT@  # set: the door of a Hub, in TLS, whose certificate must be this one's sha256 (a runner's work)


def say(text):
    sys.stderr.write("debussy: " + text + "\n")


def stdin_of():
    """What stdin holds, base64, when it is a pipe or a file; None for a terminal, /dev/null or none (nothing waits for those)."""
    try:
        mode = os.fstat(0).st_mode
        if stat.S_ISFIFO(mode) or stat.S_ISREG(mode):
            return base64.b64encode(sys.stdin.buffer.read()).decode()
    except (OSError, ValueError):
        pass
    return None


def files_of(argv):
    """The words of the argv that name a regular file under the cwd, relative and climbing nowhere: path -> base64 of its content."""
    here, found = os.path.realpath(os.getcwd()), {}
    for word in argv:
        if not word or os.path.isabs(word):
            continue
        path = os.path.realpath(os.path.join(here, word))
        if os.path.commonpath([here, path]) == here and os.path.isfile(path):
            with open(path, "rb") as f:
                found[word] = base64.b64encode(f.read()).decode()
    return found


class Refused(Exception):
    pass


def pinned(request_url, body, headers):
    """The response of a POST to a door in TLS whose certificate is the pinned one: compared before the first byte of the request."""
    parts = urllib.parse.urlsplit(request_url)
    context = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
    context.check_hostname, context.verify_mode = False, ssl.CERT_NONE  # the pin below is the check, as a self-signed door has no other
    conn = http.client.HTTPSConnection(parts.hostname, parts.port, context=context, timeout=30)
    conn.connect()  # the handshake only: no request has left
    shown = conn.sock.getpeercert(binary_form=True)
    if not shown or hashlib.sha256(shown).hexdigest() != FINGERPRINT:
        conn.close()
        raise Refused("the fingerprint of the Hub's door is not the one pinned at join: the Hub changed or is not the one joined; nothing was sent")
    conn.timeout = None  # a command may run long
    conn.sock.settimeout(None)
    conn.request("POST", parts.path, body=body, headers=headers)
    return conn.getresponse()


def main():
    token = os.environ.get("DEBUSSY_TOKEN", "")
    if not token:
        say("no run token (DEBUSSY_TOKEN): this command works inside a run only")
        return 3
    sent = {"argv": sys.argv[1:], "cwd": os.getcwd(), "env": dict(os.environ), "stdin": stdin_of()}
    if FINGERPRINT:
        sent["files"] = files_of(sys.argv[1:])
    body = json.dumps(sent).encode()
    headers = {"Authorization": "Bearer " + token, "Content-Type": "application/json"}
    try:
        if FINGERPRINT:
            response = pinned(URL + "/cli", body, headers)
            if response.status != 200:
                e = urllib.error.HTTPError(URL, response.status, "", response.headers, response)
                raise e
        else:
            request = urllib.request.Request(URL + "/cli", data=body, headers=headers)
            response = urllib.request.build_opener(urllib.request.ProxyHandler({})).open(request)  # never a proxy: the token stays on 127.0.0.1
    except Refused as e:
        say(str(e))
        return 1
    except urllib.error.HTTPError as e:
        if e.code == 401:
            say("the gateway refuses this token: the run it belongs to is over")
            return 3
        say("the gateway answers " + str(e.code) + ": " + e.read().decode("utf-8", "replace").strip())
        return 1
    except OSError as e:
        say("the gateway at " + URL + " is not reached (" + str(getattr(e, "reason", e)) + ")")
        return 1
    try:
        with response:
            for raw in response:
                item = json.loads(raw)
                if "exit" in item:
                    return int(item["exit"])
                stream = sys.stdout if "out" in item else sys.stderr
                stream.buffer.write(base64.b64decode(item.get("out") or item.get("err")))
                stream.buffer.flush()
    except BrokenPipeError:
        return 1
    except (OSError, ValueError) as e:
        say("the stream from the gateway broke before the command's code (" + str(e) + "); a restart of the instance does this: run the command again")
        return 1
    say("the stream from the gateway ended before the command's code")
    return 1


sys.exit(main())
'''
