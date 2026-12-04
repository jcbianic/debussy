"""managed: Claude Managed Agents as a harness, the adapter of `AgentRunner` for the platform's sessions, driven by a pump (ADR 0115, D1, D3).

The platform has no CLI: `_pump.py` is its stand-in, started detached and supervised by `local.py` as `claude -p` is (a run's process, its
files, whether it is alive, its exit code, its stop). Its text arrives on stdin, the platform's events leave on stdout (the run's `.jsonl`).

  launch(l)          a new session of the platform: its id is the native id, the first line of the stream
  send(native, l)    a new run of an existing session of the platform (the pump resumes `native`)
  observe(ref, n)    where the run stands: alive, exit code, cost, steps, trace (`managed_stream.parse_managed` on the stream), and once it
                     has ended, the session's own transcript `<managed_dir>/sessions/<native>.jsonl`, which holds all its runs
  kill(ref)          SIGTERM the pump, which interrupts the platform's session, waits for its rest and ends (143)

The Kit is translated into the platform's agent (`translate`): the instructions (`Kit.prompt()`), the model (Debussy's alias as Anthropic's
id), the platform's tools in Claude Code's names (`managed_stream.TOOLS`) with the web cut, and the custom tool `debussy`. The pump makes
the agent once for the digest of this content. Not held: a denial by pattern, the connectors, the context fill (`unheld`), the hooks and
the skills of the instance, and the effort (the platform's agent has none to give).

A launch needs a key in `<managed_dir>/.env` and a session budget (`DEBUSSY_MANAGED_BUDGET`, dollars, no default); with either missing
`ready` says so and the launch is refused. The key is not in the pump's environment (the shell's own is taken out of it, ADR 0115 D7).
`DEBUSSY_ANTHROPIC_API` replaces the platform's address (the tests: a played Anthropic).

The run's files are <logs>/<run>.prompt, .pump for the pump's configuration, .jsonl for the stream, .err for stderr, .rc for the exit code."""

from __future__ import annotations

import functools
import hashlib
import json
import sys
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any

from debussy.kernel import dotenv
from debussy.kernel.errors import invalid
from debussy.kernel.work import Work
from debussy.session._pump import GITHUB_TOKEN, KEY
from debussy.session.local import Supervised, stamp
from debussy.session.managed_stream import TOOLS as PLATFORM_TOOLS
from debussy.session.managed_stream import ManagedRead, parse_managed
from debussy.session.places import PlaceKey, keyed
from debussy.session.runner import Events, Launch, LaunchError, Ref, Traits
from debussy.session.views import Kit

PUMP = Path(__file__).with_name("_pump.py")
API = "https://api.anthropic.com"
WATCHDOG = 60.0  # seconds without a new event after which the pump opens the stream again
# Debussy's model aliases as the platform's ids (the Claude 5 family); an id that is already one passes.
MODELS = {"sonnet": "claude-sonnet-5-5", "opus": "claude-opus-5-5", "haiku": "claude-haiku-5-5", "fable": "claude-fable-5-2"}
CUT = ("web_fetch", "web_search")  # the platform's tools that never leave: the web is not given (ADR 0115)
AGENT_TOOLSET = "agent_toolset_20260401"
DEBUSSY_TOOL = {
    "type": "custom",
    "name": "debussy",
    "description": "Run a `debussy` command at the headquarters (the work, its artifacts, the messages). `argv`: the arguments after `debussy`. "
    "`files`: texts the command reads, by relative path.",
    "input_schema": {
        "type": "object",
        "properties": {
            "argv": {"type": "array", "items": {"type": "string"}},
            "files": {"type": "object", "additionalProperties": {"type": "string"}},
            "stdin": {"type": "string"},
        },
        "required": ["argv"],
        "additionalProperties": False,
    },
}

TRAITS = Traits(
    "managed",
    "Claude Managed Agents",
    own_id=True,  # the platform's id of the session, in the first line of the stream
    models=False,  # the platform's models are Anthropic's ids: the instance's default alias is translated, not offered
    unheld=("pattern", "connector", "relief"),
    cloud=True,  # its work is on the platform: away at the door, counted by the cloud cap, born at the seat
)


def env_budget(raw: str | None) -> float | None:
    """The session budget `DEBUSSY_MANAGED_BUDGET` gives in dollars, None when it is not set, or an invalid start that names the variable."""
    if raw is None or not raw.strip():
        return None
    try:
        usd = float(raw)
    except ValueError:
        usd = 0.0
    if not 0 < usd < float("inf"):
        raise invalid("BUDGET", f"DEBUSSY_MANAGED_BUDGET doit être un nombre de dollars supérieur à 0, pas {raw!r}")
    return usd


class ManagedCloud:
    """The platform's sessions, run by a pump on this machine. `logs`: where the run's files go; `managed_dir`: the instance's folder of the
    harness (the key in `.env`, the agents' ids, the sessions' files); `api`: the platform's address; `budget`: what a session may cost, in
    dollars (None: none, nothing starts); `work`: the environment a run gets; `watchdog`: seconds of silence the pump bears."""

    def __init__(
        self,
        logs: Path | str,
        *,
        work: Work,
        managed_dir: Path | str,
        api: str = API,
        budget: float | None = None,
        roots: Mapping[str, Path] | None = None,
        watchdog: float = WATCHDOG,
    ):
        self._logs = Path(logs)
        self._roots = {k: str(Path(v).absolute()) for k, v in (roots or {}).items()}
        self._runs = Supervised(self._logs, work, self._roots)
        self._url = work.url
        self._home = Path(managed_dir)
        self._api = api
        self._budget = budget
        self._watchdog = watchdog

    def launch(self, launch: Launch) -> Ref:
        return self._run(launch, native="")

    def send(self, session: str, launch: Launch) -> Ref:
        return self._run(launch, native=session)

    def observe(self, ref: Ref, steps: int = 0) -> Events:
        alive = self._runs.alive(ref)
        read = read_run(self._runs.file(ref.run, "jsonl"))
        native = read.native or ref.native
        return Events(
            alive=alive,
            exit_code=self._runs.exit_code(ref.run),
            summary=read.summary,
            steps=read.steps[-steps:] if steps else (),
            transcript=None if alive else ref.transcript or self._transcript(native),
            trace=read.trace,
            native=native,
        )

    def kill(self, ref: Ref) -> None:
        self._runs.stop(ref)

    def ready(self, harness: str, runner: str = "") -> str:
        """Why the platform cannot be launched on, or "": no key in `<managed_dir>/.env`, or no session budget. The words are the Director's."""
        if not dotenv.read(self._home / ".env", KEY):
            return "Claude Managed Agents n'est pas connecté : la clé Anthropic manque."
        if self._budget is None:
            return "aucun budget de session n'est réglé pour Claude Managed Agents (DEBUSSY_MANAGED_BUDGET, en dollars) : rien ne part sans borne."
        return ""

    def traits(self) -> Sequence[Traits]:
        return (TRAITS,)

    def translate(self, launch: Launch) -> dict[str, Any]:
        """The platform's agent for the launch's kit, and the digest of its content: what the pump makes once, by that digest."""
        kit = launch.kit or Kit()
        model = kit.model or launch.model
        body = {
            "name": f"debussy-{_slug(kit.agent)}",
            "model": MODELS.get(model, model),
            "system": kit.prompt(),
            "tools": [{"type": AGENT_TOOLSET, "configs": [{"name": n, "enabled": False} for n in _cut(kit)]}, DEBUSSY_TOOL],
        }
        digest = hashlib.sha256(json.dumps(body, sort_keys=True).encode()).hexdigest()
        return {"agent": {**body, "name": f"{body['name']}-{digest[:8]}"}, "digest": digest}

    # --------------------------------------------------------------- internal

    def _run(self, launch: Launch, *, native: str) -> Ref:
        if why := self.ready(TRAITS.harness):
            raise LaunchError(why)
        outgoing = (launch.kit or Kit()).outgoing
        if not outgoing:
            raise LaunchError("aucun dépôt n'est autorisé à partir chez Anthropic (outgoing = true sur un [[repositories]]) : rien ne part")
        if len(outgoing) > 1:
            raise LaunchError("un seul dépôt part chez Anthropic par session : un seul [[repositories]] porte outgoing = true")
        if not native and not dotenv.read(self._home / ".env", GITHUB_TOKEN):
            raise LaunchError(
                f"le jeton GitHub manque ({GITHUB_TOKEN} dans {self._home / '.env'}) : les dépôts partants ne se montent pas sans lui"
            )
        try:
            self._logs.mkdir(parents=True, exist_ok=True)
            cfg = {
                **self.translate(launch),
                "api": self._api,
                "url": self._url,
                "dir": str(self._home),
                "budget": self._budget,
                "native": native,
                "repositories": [f"https://github.com/{r}" for r in outgoing],
                "watchdog": self._watchdog,
            }
            path = self._runs.file(launch.run, "pump")
            path.write_text(json.dumps(cfg))
        except OSError as e:
            raise LaunchError(str(e)) from e
        pid = self._runs.start(launch, exe=sys.executable, args=["-I", str(PUMP), str(path)], env=_env)
        return Ref(launch.run, pid, launch.session, harness=TRAITS.harness, native=native)

    def _transcript(self, native: str) -> PlaceKey | None:
        """The session's own file, which holds every run of it, once the run has ended."""
        file = self._home / "sessions" / f"{native}.jsonl"
        return keyed(str(file.absolute()), self._roots) if native and file.is_file() else None


def _env(work: dict[str, str]) -> dict[str, str]:
    """The work's environment as the pump gets it: not the shell's Anthropic key (the instance runs under its own account alone)."""
    return {k: v for k, v in work.items() if k != KEY}


def _slug(agent: str) -> str:
    return "".join(c if c.isalnum() or c in "-_" else "-" for c in agent) or "agent"


def _cut(kit: Kit) -> list[str]:
    """The platform's tools the agent does not have: the web, those Claude Code's names of the kit leave out, and the denied ones whole."""
    denied = {t for t in kit.denied if "(" not in t}
    return sorted({*CUT, *(p for p, cc in PLATFORM_TOOLS.items() if cc in denied or (kit.tools is not None and cc not in kit.tools))})


def read_run(stream: Path) -> ManagedRead:
    """What a run's stream says, parsed again only when the file changed."""
    return _parsed(str(stream), stamp(stream))


@functools.lru_cache(maxsize=256)
def _parsed(stream: str, _s: tuple[int, int]) -> ManagedRead:
    """The parse of one version of the file (`_s` says which)."""
    try:
        lines = Path(stream).read_text(errors="replace").splitlines()
    except OSError:
        lines = []
    return parse_managed(lines)
