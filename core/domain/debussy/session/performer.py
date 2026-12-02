"""performer: the runs of a runner, at the runner (ADR 0106, D1: the family `run`). `RunPerformer(folder, local)` performs the orders `run.launch`,
`run.send` and `run.kill` that `remote.Remote` wrote at the Hub: it starts the run with its own harness (`local`), under the secret of the take
as the run's token, pushes its stream from where it left off, and reports its end (its code, its native id, the key of its transcript).

What it keeps is in `<folder>`: `runs.json`, a run for each order it started (its `Ref` and how much of its stream is pushed), so a runner that
restarts goes on pushing where it was."""

from __future__ import annotations

import json
from dataclasses import asdict, replace
from pathlib import Path
from typing import Any, Protocol

from pydantic import TypeAdapter

from debussy.kernel.errors import DomainError
from debussy.runners import Hub, Order, Report
from debussy.session.runner import AgentRunner, Launch, LaunchError, Ref, at

LAUNCH, SEND, KILL = "run.launch", "run.send", "run.kill"
_BODY = TypeAdapter(Launch)


class Local(AgentRunner, Protocol):
    def stream(self, run: str) -> Path: ...


class RunPerformer:
    def __init__(self, folder: Path, local: Local):
        """`local`: the runner's own harness (an adapter of this machine), whose runs this performs."""
        self._folder, self._local = folder, local
        self._roots = {"runtime": str(folder), "instance": str(folder / "instance")}
        self._file = folder / "runs.json"

    def perform(self, order: Order, secret: str, hub: Hub) -> Report | None:
        if order.kind == KILL:
            run = self._runs().get(str(json.loads(order.body)["order"]))
            if run is not None:
                self._local.kill(Ref(**run["ref"]))
            return Report(code=0)
        launch = replace(_BODY.validate_python(json.loads(order.body)), token=secret, runner="")
        try:
            cwd = at(launch.cwd, self._roots)
            if cwd:
                Path(cwd).mkdir(parents=True, exist_ok=True)
            for _, keys in launch.told:
                for key in keys:
                    self._fetch(hub, key)
            ref = self._local.launch(launch) if order.kind == LAUNCH else self._local.send(launch.session, launch)
        except LaunchError as e:
            return Report(code=1, why=e.why)
        self._save({**self._runs(), str(order.id): {"ref": asdict(ref), "pushed": 0}})
        return None

    def _fetch(self, hub: Hub, key: str) -> None:
        """A file the run is told of, fetched from the Hub by its key and kept at the path the key has here: the run reads it there."""
        try:
            data, _ = hub.file(key)
        except DomainError as e:
            raise LaunchError(f"fichier {key!r} introuvable au siège : {e.why}") from e
        path = Path(at(key, self._roots))
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)

    def pump(self, hub: Hub) -> None:
        runs = self._runs()
        for order, run in list(runs.items()):
            ref = Ref(**run["ref"])
            ev = self._local.observe(ref)
            path = self._local.stream(ref.run)
            data = path.read_bytes()[run["pushed"] :] if path.exists() else b""
            if data:
                run["pushed"] = hub.push(int(order), run["pushed"], data)
            if not ev.alive:
                hub.report(int(order), Report(code=ev.exit_code, native=ev.native, transcript=ev.transcript or ""))
                del runs[order]
        self._save(runs)

    def _runs(self) -> dict[str, dict[str, Any]]:
        try:
            return dict(json.loads(self._file.read_text()))
        except OSError, ValueError:
            return {}

    def _save(self, runs: dict[str, dict[str, Any]]) -> None:
        self._folder.mkdir(parents=True, exist_ok=True)
        tmp = self._file.with_suffix(".tmp")
        tmp.write_text(json.dumps(runs))
        tmp.rename(self._file)
