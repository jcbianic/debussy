"""work: the environment of the work Debussy launches for an agent, a session's process, a job's command, a step `debussy test` or
`debussy run` runs in line (ADR 0075).

The work never carries the instance's context (`CONTEXT`: where the instance is, its Data, the checkout Debussy runs from, this machine's
settings for it), so that the code an agent builds, Debussy's own on a branch among it, finds no instance and works on Data of its own.
Who asks stays (DEBUSSY_SESSION_ID, DEBUSSY_RUN_ID, DEBUSSY_JOB_ID), and so do the other settings, which name no Data. The instance is
reached through the launcher, `<Data>/bin/debussy`, first on the work's PATH: it runs the Debussy that launched the work (the `debussy`
beside its interpreter) with the instance's context, resolved.

    work = Work.of(settings)     # the instance's context, read once from the settings
    work.env(os.environ)         # an environment for the work: its context out, the launcher first on its PATH (written if it must be)
    work.apart(os.environ)       # one for a card's server: no `DEBUSSY_*` at all, no launcher, nothing written"""

from __future__ import annotations

import os
import shlex
import sys
import uuid
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path

from debussy.kernel.caller import Bearer
from debussy.kernel.instance import LOCAL_KEYS
from debussy.kernel.settings import Settings

CONTEXT = ("DEBUSSY_HOME", "DEBUSSY_INSTANCE", "DEBUSSY_RUNTIME", "VIRTUAL_ENV", *LOCAL_KEYS)
LAUNCHER = "debussy"
KEPT = ("DEBUSSY_TOKEN", "DEBUSSY_JOB_ID")  # the `DEBUSSY_*` of a client that the gateway relays: its token, and the job it runs under
WHO = ("DEBUSSY_SESSION_ID", "DEBUSSY_RUN_ID")  # who asks: told by a token alone


@dataclass(frozen=True)
class Work:
    """`bin`: the launcher's folder, in the Data; `context`: what the launcher sets, resolved; `debussy`: the Debussy it runs."""

    bin: Path
    context: Mapping[str, str]
    debussy: Path

    @classmethod
    def of(cls, settings: Settings, python: Path | None = None) -> Work:
        """The work of the instance `settings` name, its launcher running the `debussy` beside `python` (default: this interpreter, so
        the Debussy that launches the work is the one its agents reach)."""
        context = {
            "DEBUSSY_RUNTIME": str(settings.runtime.resolve()),
            "DEBUSSY_CLAUDE_DIR": str(settings.claude_dir.resolve()),
            "DEBUSSY_VIBE_DIR": str(settings.vibe_dir.resolve()),
            **({"DEBUSSY_INSTANCE": str(settings.instance.folder.resolve())} if settings.instance else {}),
            **({"DEBUSSY_HOME": str(settings.home.resolve())} if settings.home else {}),
        }
        return cls(settings.runtime / "bin", context, (python or Path(sys.executable)).parent / LAUNCHER)

    def env(self, base: Mapping[str, str]) -> dict[str, str]:
        """`base` without the instance's context, the launcher's folder first on its PATH (once), and without the `bin` of the virtualenv
        `base` names (that one entry: the work installs nothing into the Debussy that launched it); the launcher written first when it
        is not there or says something else."""
        self._ready()
        here = str(self.bin)
        venv = f"{base['VIRTUAL_ENV']}/bin" if base.get("VIRTUAL_ENV") else None
        rest = [p for p in base["PATH"].split(os.pathsep) if p not in (here, venv)] if base.get("PATH") else []
        return {**{k: v for k, v in base.items() if k not in CONTEXT}, "PATH": os.pathsep.join([here, *rest])}

    def relayed(self, client: Mapping[str, str], base: Mapping[str, str], bearer: Bearer) -> dict[str, str]:
        """The environment of a command the gateway runs for a client (`POST /cli`): what the old launcher gave Debussy. The client's
        own but for its `DEBUSSY_*` and the context (`DEBUSSY_TOKEN` and `DEBUSSY_JOB_ID` stay), then the gateway's `DEBUSSY_*` that are
        no context and tell nobody (`base`), then the instance's `context`; last, who asks, from the `bearer` the token proved and
        never from the client, whatever it declares. Pure."""
        own = {k: v for k, v in client.items() if k in KEPT or (not k.startswith("DEBUSSY_") and k not in CONTEXT)}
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
        """The launcher's text: a shell script that sets the instance's context, then runs Debussy with its arguments."""
        lines = [f"export {k}={shlex.quote(v)}" for k, v in sorted(self.context.items())]
        return "\n".join(
            [
                "#!/bin/sh",
                "# The instance's `debussy` for the work Debussy launches (ADR 0075): first on its PATH, it runs the Debussy that runs the",
                "# instance with the instance's context, which the work's own environment does not carry. Written by Debussy.",
                *lines,
                f'exec {shlex.quote(str(self.debussy))} "$@"',
                "",
            ]
        )

    def _ready(self) -> None:
        """The launcher in place: written only when it is missing or says something else (every launch asks), replaced whole, so that a
        process that runs it reads the former text or the new one, never half of it."""
        path, text = self.bin / LAUNCHER, self.launcher()
        try:
            if path.read_text() == text and os.access(path, os.X_OK):
                return
        except OSError:
            pass
        self.bin.mkdir(parents=True, exist_ok=True)
        building = self.bin / f".{LAUNCHER}.{uuid.uuid4().hex}"
        building.write_text(text)
        building.chmod(0o755)
        building.replace(path)
