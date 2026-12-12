"""views: the requests and the views of the Session brick, as pydantic models: what crosses its interface. The CLI prints them,
the gateway serves them as JSON, the console reads them through the types generated from the gateway's OpenAPI. A malformed request
is a `pydantic.ValidationError` (the edges make it exit 2, HTTP 422), before the brick is reached.

A party (an owner, a requester, a message's sender) is two fields everywhere, `x` and `x_name`: its key, what a link follows and a
filter matches (`kernel.caller.key`: a session by its id, `director`, `ticket:12`…), and what a person reads (`shown`)."""

from __future__ import annotations

import json
import re
from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, StrictFloat, StrictInt, field_validator

from debussy.kernel.caller import key, shown
from debussy.kernel.text import TITLE_MAX
from debussy.kernel.views import View
from debussy.session import model as d
from debussy.session.model import Effort, Event, Listed, Message, MessageState, RunStatus, SessionStatus, Working
from debussy.session.places import PlaceKey, is_key, well_formed

_VARIABLE = re.compile(r"\$\{([A-Z_][A-Z0-9_]*)\}")


class McpServer(BaseModel):
    """An MCP server an agent is given (ADR 0097, ADR 0098 T1c), of one kind: `local` (a `command` that starts it, its `args`) or `remote` (a
    `url`, reached by `transport`, `http` or `sse`, with `headers` as templates holding `${VAR}`). `env` names the variables it is given,
    never their values: those are read from the instance's `.env.local` at each launch, and `config` is the one place that fills them."""

    command: str = ""
    args: tuple[str, ...] = ()
    env: tuple[str, ...] = ()
    url: str = ""
    transport: str = "http"
    headers: dict[str, str] = {}

    @property
    def kind(self) -> str:
        return "remote" if self.url else "local"

    def config(self, values: Mapping[str, str]) -> dict[str, Any]:
        """The entry of `mcpServers` for this server, `values` the variables `.env.local` gives: a variable it lacks is left out, and a
        header that needs one with it."""
        if self.kind == "local":
            entry: dict[str, Any] = {"command": self.command, "args": list(self.args)}
            if found := {n: values[n] for n in self.env if values.get(n)}:
                entry["env"] = found
            return entry
        entry = {"type": self.transport, "url": self.url}
        filled = {}
        for header, template in self.headers.items():
            used = _VARIABLE.findall(template)
            if all(values.get(n) for n in used):
                filled[header] = _VARIABLE.sub(lambda m: values[m.group(1)], template)
        if filled:
            entry["headers"] = filled
        return entry


class Hook(BaseModel):
    """A hook an agent is given (ADR 0118): the `event` it answers (`PreToolUse`, `PostToolUse`), the tools it watches (`matcher`) and its
    `command`, the key of a place (`instance:hooks/x.py`) of an executable script, never a path: the adapter resolves it."""

    event: str
    matcher: str
    command: str

    @field_validator("command")
    @classmethod
    def _command(cls, v: str) -> str:
        if not is_key(v) or not well_formed(v):
            raise ValueError(f"{v!r} n'est pas une clé de lieu")
        return v


class Kit(BaseModel):
    """What a session is given to run on, in the words of no harness (ADR 0090, D3): the Agent brick works it out at each launch and
    each harness's adapter translates it. Tools are named as Claude Code names them (D4).

    `agent`: its id. `persona`: who plays the agent, in Agent's words, kept apart so that it can be shown apart; each harness puts it before
    `instructions` (`prompt`). `instructions`: what the agent is, added to the harness's own. `tools`: the only tools it has, None for all (a
    read-only agent's already folded by Agent). `denied`: the tools it never has, whole ones and patterns (`Bash(rm *)`) together.
    `skills`: the names of its skills, when it is not isolated (None: not said). `folders`: the skills installed on it, by name, each at
    the key of its folder (a place, never a path: Session keys it at each launch, the adapter resolves it), when it is `isolated` (its own
    skills alone, the repository's out). `plugins`: the plugins installed on it whole, by name, each at the key of its folder, when it is
    isolated (a kit kept before them reads with none). `context`: the text of the repository's context, given back as instructions; empty for none (a kit
    kept with its former `context_file` is read without it). `model`, `effort`: as the agent declares them.
    `mcp`: the MCP servers it is given, by name (ADR 0097): None, not said (the harness passes nothing: the account's connectors stay);
    `{}`, strict with no server; the values of the variables are never in it. `hooks`: the hooks it is given, those of the instance not among
    them (ADR 0118); none for a kit kept before."""

    agent: str = ""
    persona: str = ""
    instructions: str = ""
    tools: tuple[str, ...] | None = None
    denied: tuple[str, ...] = ()
    skills: tuple[str, ...] | None = None
    folders: dict[str, PlaceKey] = {}
    plugins: dict[str, PlaceKey] = {}
    isolated: bool = False
    context: str = ""
    model: str = ""
    effort: str = ""
    mcp: dict[str, McpServer] | None = None
    hooks: tuple[Hook, ...] = ()

    def prompt(self) -> str:
        """What the harness adds to its own instructions: the persona, then the instructions, a blank line between, empty parts left out."""
        return "\n\n".join(x for x in (self.persona, self.instructions) if x)


class Start(BaseModel):
    """What a session is started with. Given only for a name that does not exist yet (or whose session is archived)."""

    cwd: str = ""
    model: str = ""  # empty: the instance's default model
    effort: Effort = ""  # empty: Claude's own default
    role: str = ""  # free text until the Agent brick defines roles
    title: str = ""  # what the session is for, in a few words, for a human: one line, trimmed, `TITLE_MAX` at most (checked by `tell`)
    thread: str = ""
    owner: str = ""  # director | external | session:<name> | <kind>:<ref> of another brick; empty: derived from the caller
    instructions: str = ""  # what it is told first, before the message, by the tell that starts it (joined with `SEPARATOR`)
    harness: str = ""  # the CLI of agent it runs on, for good (ADR 0090, D5): `claude` or `vibe`; empty: `claude`
    runner: str = ""  # the runner it is born at, for good (ADR 0106): its id; empty: the Hub's, where runs happen on this machine
    kit: Kit | None = None  # what the session is given to run on (ADR 0090): kept, given to each run
    args: list[
        str
    ] = []  # of before the kit: what a starter added to each run's command line in Claude Code's words; read, no longer written

    @field_validator("owner")
    @classmethod
    def _owner(cls, v: str) -> str:
        if v:
            d.parse_owner(v)
        return v


class Attachment(BaseModel):
    """A file told with a message: its name and its bytes, which a JSON body carries in base64 (the gateway's contract, ADR 0080)."""

    model_config = ConfigDict(val_json_bytes="base64", ser_json_bytes="base64")

    name: str
    data: bytes


class LaunchTerms(BaseModel):
    """What the owner of a session says at each launch of one of its runs, as a brick above gives it to Session once, at its wiring
    (`terms`), read before every act that may launch (ADR 0042, D5): the session whose context reached `at` (a share of its window, read
    at the end of its last run) starts instead on a new session of the same owner, role, name and options, told `instructions` first,
    then where its predecessor stopped, then what waited for it; the old one is archived. Never during a run: a run going ends as it
    is, and the next one is the new session's. With `hold`, past `at` what waits is held instead, no run and no new session: the brick
    above relieves it (`Sessions.hand_over`). `paused`: the owner is put aside (a work the Director paused, ADR 0059): no run launches for it, a message
    is held (`ASIDE`) and the pass delivers nothing until it resumes, a session the quota cut included; a run under way finishes. `refused`: why the owner refuses a launch now (a hook it names is missing, say): no run launches, the message is held (`REFUSED`) and the reason
    told to whoever spoke; the pass launches when it is empty again. A field
    apart from `hold`, which means waiting for a relief (ADR 0094, D5). `expects`: the tools the run must have when it starts, as Claude Code's `init` lists them;
    one missing, the run fails naming it and stops (empty: none expected). `kit`: what every run of the owner's sessions is given to run
    on, worked out again by the owner at each launch; None, the session's own as its starter gave it."""

    at: float = Field(gt=0, le=1)
    instructions: str = ""
    hold: bool = False
    paused: bool = False
    refused: str = ""
    expects: tuple[str, ...] = ()
    kit: Kit | None = None


class Tell(BaseModel):
    """One message to a session, addressed by `name` (a name, a uuid or a prefix; empty with `start`: the brick names the session) or
    by `owner` and `role` together: the session that owner holds in that role (`Sessions.held`), started by this tell when there is
    none, which then needs `start`, and `name` is only a preferred name. Its start options (and instructions) apply only to a session
    this tell starts. `text` may be empty when, and only when, the tell starts a session with instructions."""

    name: str = ""
    text: str = ""
    start: Start | None = None
    owner: str = ""  # the address by owner and role: both or neither, same words as `Start.owner`
    role: str = ""
    files: list[Attachment] = []  # kept with the message, which then needs no text; `FILES_MAX` at most, none over `FILE_MAX`

    @field_validator("owner")
    @classmethod
    def _owner(cls, v: str) -> str:
        if v:
            d.parse_owner(v)
        return v


class ToolView(View):
    name: str
    arg: str = ""
    output: str = ""
    ok: bool = True
    at: str = ""  # when the call was made (its event's stamp); empty when the stream did not say
    server: str = ""  # the MCP server it belongs to; empty for a tool of none
    server_tool: str = ""  # its name within that server
    input_size: int = 0  # characters of what it was given, whole (its JSON)
    input_cut: bool = False  # `arg` does not show all of it
    output_size: int = 0  # characters of what it answered, whole
    output_cut: bool = False  # `output` is only an extract


class RunModelView(View):
    """What a model cost of a run: its name and family (opus, sonnet, haiku, other), its cost and tokens. `estimated`: the run did not
    say which model served it, so this is the model its session asked for."""

    model: str
    family: str
    cost_usd: float
    input_tokens: int = 0
    output_tokens: int = 0
    estimated: bool = False


class FamilyCostView(View):
    family: str
    cost_usd: float
    estimated: bool = False


class CostByModel(View):
    """What a set of sessions cost, with the sessions below them, split by the model that served it and by its family."""

    total_usd: float
    models: list[RunModelView]
    families: list[FamilyCostView]


class RunView(View):
    id: str
    n: int
    status: RunStatus
    started_at: str
    ended_at: str | None = None
    cost_usd: float | None = None
    turns: int | None = None
    result: str = ""
    stop_reason: str = ""
    expects: list[str] = []  # the tools its owner expected of it when it was launched
    missing: list[str] = []  # those its `init` lacked: why the engine failed it
    debussy: str = ""  # the Debussy that launched it, `version` or `version@commit`; "" for a run of before it was kept
    models: list[RunModelView] = []  # its cost by model, the dearest first (`Sessions.get` reads it)
    instructions: str | None = None  # the fingerprint of the text it was given; "" none; None not kept
    applied: bool | None = None  # whether the text it was given is the one in force; None when not kept (`Sessions.get` reads it)
    cut: Literal["quota", "sleep", ""] = (
        ""  # why a failed run is a wait (`model.cut`): the quota, the machine's sleep; empty: it is an end (`Sessions.get` reads it)
    )

    @field_validator("expects", "missing", mode="before")
    @classmethod
    def _tools(cls, v: object) -> object:
        return json.loads(v) if isinstance(v, str) and v else [] if isinstance(v, str) else v


class RateWindowView(View):
    """A window of the account's rate limit, as a run read it: its kind (five_hour, seven_day…), the share used (0 to 1), when it starts
    again, and Claude Code's word on it (allowed, allowed_warning, rejected)."""

    kind: str
    used: float
    resets_at: str
    status: str


class RateLimits(View):
    """What the last run that read them saw of the account's rate limits, and when: Session keeps this fact of its runs, never acts on
    it."""

    seen_at: str
    session: str  # the session of the run that saw them (its id), and its name
    session_name: str
    run: str
    windows: list[RateWindowView]


class AttachmentView(View):
    """A file attached to a message: `name` is what the session keeps it under (what its route asks), `label` what it was called,
    `kind` how to show it (`image`, `video`, `text`, `other`)."""

    name: str
    label: str
    type: str
    kind: str

    @classmethod
    def of(cls, name: str) -> AttachmentView:
        return cls(name=name, label=name.split("-", 1)[-1], type=d.file_type(name), kind=d.file_kind(name))


class MessageView(View):
    id: int | None
    at: str
    sender: str  # its key: a session's id, `director`, `engine:sweep`
    sender_name: str
    body: str
    state: MessageState
    run: str = ""
    files: list[AttachmentView] = []
    preamble: str = ""  # what its start put before the text (the instructions): part of `body`, shown apart; empty when none
    text: str = ""  # what was written: `body` without the preamble

    @classmethod
    def of(cls, m: Message, names: Mapping[str, str]) -> MessageView:
        return cls(
            preamble=m.body[: m.lead],
            text=m.body[m.lead + len(d.SEPARATOR) :] if m.lead else m.body,
            id=m.id,
            at=m.at,
            sender=key(m.by),
            sender_name=shown(m.by, names),
            body=m.body,
            state=m.state,
            run=m.run,
            files=[AttachmentView.of(n) for n in m.names],
        )


class SentView(View):
    """A message a session told, word for word, with the session it went to (`to`, its id, and `to_name`)."""

    id: int
    at: str
    to: str
    to_name: str
    body: str
    preamble: str = ""
    text: str = ""

    @classmethod
    def of(cls, m: Message, to_name: str) -> SentView:
        return cls(
            id=m.id or 0,
            at=m.at,
            to=m.session,
            to_name=to_name,
            body=m.body,
            preamble=m.body[: m.lead],
            text=m.body[m.lead + len(d.SEPARATOR) :] if m.lead else m.body,
        )


class TrailLine(View):
    """One act on the trail of a session: who declared it (`actor`, its key, and `actor_name`), which verb, on which run, how it went."""

    at: str
    actor: str
    actor_name: str
    verb: str
    session: str = ""
    run: str = ""
    outcome: str  # `ok`, `refused`, `failed`, or the status a run settled in
    detail: str = ""

    @classmethod
    def of(cls, e: Event, names: Mapping[str, str]) -> TrailLine:
        return cls(
            at=e.at,
            actor=key(e.actor),
            actor_name=shown(e.actor, names),
            verb=e.verb,
            session=e.session,
            run=e.run,
            outcome=e.outcome,
            detail=e.detail,
        )


class StepView(View):
    kind: str
    text: str
    at: str = ""
    line: str = ""


@dataclass(frozen=True)
class SessionState:
    """What a brick above reads of a session to know what works and what waits (`Sessions.states`): its status, its messages, its tree,
    and why its last run failed or was cut. A dataclass, not a view: nothing crosses the gateway. `label` is its name until the owner
    gives one."""

    id: str
    name: str
    owner: str
    role: str
    status: SessionStatus
    started_at: str
    ended_at: str | None
    archived: bool
    pending: int
    pending_since: str
    tree_active: int
    tree_pending: int
    tree_cost_usd: float
    failure: str
    cut_at: str
    label: str
    said: str = ""  # the last sentence of its last run, one line of 200 characters at most
    awaits: bool = False  # it spoke last (`model.awaits`, as `SessionView.awaits`)
    heard: str = ""  # who sent the last message delivered to it (`director`, a session's id, `engine`…): whom it speaks to when it awaits
    held: str = ""  # the barrier that holds its messages now (`barriers.Held.code`: CAPACITY, BUDGET, PACE), empty when none does
    held_why: str = ""  # its reason, in words
    held_at: str = ""  # the stamp the barrier gave its admission, when it has one (empty when nothing holds it)
    run_started_at: str = ""  # when its last run began (empty: it had none)
    run_ended_at: str | None = None  # when that run ended, None while it goes

    @property
    def live(self) -> bool:
        """A run of it is going."""
        return self.status in d.LIVE

    @property
    def busy(self) -> bool:
        """It is at work: going or held, or a session below it runs or has a message waiting (`model.busy`)."""
        return d.busy(self.status, self.tree_active, self.tree_pending)

    @classmethod
    def of(cls, x: Working) -> SessionState:
        return cls(
            id=x.id,
            name=x.name,
            owner=x.owner,
            role=x.role,
            status=x.status,
            started_at=x.started_at,
            ended_at=x.ended_at,
            archived=x.archived,
            pending=x.pending,
            pending_since=x.pending_since,
            tree_active=x.tree_active,
            tree_pending=x.tree_pending,
            tree_cost_usd=x.tree_cost,
            failure=x.failure,
            cut_at=x.cut_at,
            label=x.name,
            said=x.said,
            awaits=d.awaits(x.status, x.pending, x.said != ""),
            heard=x.heard,
            held=x.held,
            held_why=x.held_why,
            held_at=x.held_at,
            run_started_at=x.run_started_at,
            run_ended_at=x.run_ended_at,
        )


class SessionView(View):
    id: str
    name: str
    label: str = ""  # what a person reads of it: the label its owner gives (« Verdi · steward d'étape landing · Debussy »), else its name
    status: SessionStatus
    started_at: str
    ended_at: str | None = None
    owner: str = "director"
    owner_name: str = "director"
    requester: str = "director"
    requester_name: str = "director"
    role: str = ""
    title: str = ""
    thread: str = ""
    cwd: str = ""
    model: str = ""
    effort: Effort = ""
    harness: str = ""  # the CLI of agent it runs on (`Sessions.harnesses`), fixed at its birth
    runner: str = ""  # the runner it works at (ADR 0106), fixed at its birth: `''` is the Hub's
    cost_usd: float = 0.0
    runs: int = 0
    pending: int = 0
    awaits: bool = False  # it spoke last: its run ended on something said and nothing is left for it to read (`model.awaits`)
    pending_since: str = ""  # when its oldest message that waits came (empty: none waits)
    held: str = ""  # the barrier that holds its messages now (CAPACITY, BUDGET, PACE), empty when none does (`SessionState.held`)
    held_why: str = ""
    held_at: str = ""
    sub_sessions: int = 0  # its sub-sessions not archived
    tree_active: int = 0  # the sessions below it, at any depth, in a run now (archived ones too)
    tree_pending: int = 0  # the sessions below it, at any depth, with a message waiting (archived ones too)
    tree_cost_usd: float = 0.0  # what its whole tree cost, itself included
    archived: bool = False
    archived_reason: str = ""
    context: ContextView | None = None  # how full its context was at the end of its last run that said so; None before
    failure: str = ""  # why the engine stopped its last run, a tool missing at launch (its result); "" when it did not
    cut_at: str = ""  # when the quota cut its last run (the session is `held` for it, ADR 0094); "" when it did not
    heard: str = ""  # who sent the last message delivered to it (`director`, a session's id, `engine`…): whom it speaks to when it awaits
    said: str = (
        ""  # the last sentence of its last run, one line of 200 characters at most; "" when that run said nothing or failed for a tool
    )
    archived_at: str | None = None  # when it was archived; None while it is not

    @property
    def live(self) -> bool:
        """A run of it is going."""
        return self.status in d.LIVE

    @property
    def busy(self) -> bool:
        """It is at work: going or held, or a session below it runs or has a message waiting (`model.busy`)."""
        return d.busy(self.status, self.tree_active, self.tree_pending)

    @classmethod
    def of(cls, x: Listed) -> SessionView:
        s = x.entry
        return cls(
            id=s.id,
            name=s.name,
            label=s.name,
            status=s.status,
            started_at=s.started_at,
            ended_at=s.ended_at,
            owner=key(s.owner),
            owner_name=shown(s.owner, {s.owner.ref: x.owner_name} if x.owner_name else {}),
            requester=key(s.requester),
            requester_name=shown(s.requester, {s.requester.ref: x.requester_name} if x.requester_name else {}),
            role=s.role,
            title=s.title,
            thread=s.thread,
            cwd=s.cwd,
            model=s.model,
            effort=s.effort,
            harness=s.harness,
            runner=s.runner,
            cost_usd=s.cost_usd,
            runs=x.runs,
            pending=x.pending,
            awaits=d.awaits(s.status, x.pending, x.said),
            pending_since=x.pending_since,
            held=s.hold_code,
            held_why=s.hold_why,
            held_at=s.hold_at,
            sub_sessions=x.sub_sessions,
            tree_active=x.tree_active,
            tree_pending=x.tree_pending,
            tree_cost_usd=x.tree_cost,
            archived=s.archived,
            archived_reason=s.archived_reason,
            context=ContextView.of(s.context) if s.context.used else None,
            failure=x.failure,
            cut_at=x.cut_at,
            heard=x.heard,
            said=x.last_said,
            archived_at=s.archived_at,
        )


class InForceView(View):
    """The text in force for a session, the one its harness session was born with: `kept` false when it was not kept, `agent` the Kit's
    agent ('' without a Kit), `run` the n of the run that gave it (0 none), its `persona` and `text`, and the `brief` that opened the
    first message."""

    kept: bool
    agent: str
    run: int
    persona: str
    text: str
    brief: str


class Detail(View):
    session: SessionView
    runs: list[RunView]
    messages: list[MessageView]
    steps: list[StepView] = []
    instructions: InForceView


class ChangeView(View):
    path: str
    kind: Literal["edit", "write"]
    added: int
    removed: int
    run: int
    diff: list[str]


class SkillView(View):
    name: str
    count: int
    runs: list[int]


class SkillCalls(View):
    """A skill the runs of a scope called: its name as Claude Code wrote it, how many times, and the start of the run of the last call."""

    name: str
    calls: int
    last: str


class ServerSeen(View):
    """What the ended runs of a role said of an MCP server, over a window (ADR 0098, D10): under its key, for the runs that were `given` it
    (None: those whose Kit said nothing of servers; False: those whose Kit did not give it). `ok` and `ko`: the calls that worked and
    failed. `session` and `n`: the last run that said anything of it (`at`, its start). `verdict`: that of the last run that has one,
    `connected` or `failed` (empty: none); `status`: what `init` said in that run. `latest`: seen, not given, in the role's last
    strict run (the run whose Kit named its servers). `last_given`: the role's last ended run was given it."""

    server: str
    given: bool | None
    ok: int
    ko: int
    session: str
    n: int
    at: str
    verdict: str
    status: str
    latest: bool
    last_given: bool = False


class ServerDay(View):
    """The calls of an MCP server on one day (`YYYY-MM-DD`, the day its run started): `ok` worked, `ko` failed."""

    day: str
    ok: int
    ko: int


class ServerCalls(View):
    """Calls that worked (`ok`) and failed (`ko`)."""

    ok: int
    ko: int


class ServerTool(View):
    """A tool of an MCP server, by its name without the prefix: its calls, the roles of the sessions that called it, and the start of the
    run of the last call."""

    tool: str
    ok: int
    ko: int
    roles: list[str]
    last: str


class ServerUsage(View):
    """What the ended runs of a window called of an MCP server (ADR 0098, D11): `days`, one entry a day with the zeros; `tools`, from the runs
    that kept the detail; `since`, the end of the first run that did (empty: none yet); `before`, the calls of the runs that did not."""

    days: list[ServerDay]
    tools: list[ServerTool]
    since: str
    before: ServerCalls


class ConnectorView(View):
    name: str
    status: str
    calls: int


class ToolCount(View):
    name: str
    uses: int


class AccessView(View):
    mode: str
    tools: list[ToolCount]


class ContextView(View):
    """How full the context is (`model.Context`): what it holds, the window (0 when unknown: the stream said none, and the model is not known), `share` the
    first over the second, from 0 to 1 (None when the window is unknown), and `level`, which judges it."""

    used: int
    window: int
    model: str = ""  # the model Claude Code served (its `init`), whose window it is: the full id, not the alias asked
    share: float | None = 0.0
    level: Literal["ok", "warn", "bad", "unknown"] = "ok"

    @classmethod
    def of(cls, c: d.Context) -> ContextView:
        return cls(used=c.used, window=c.shown_window, model=c.model, share=c.share, level=c.level)


class TraceStep(View):
    """One step of a run: something it said on the way (`say`), or a tool it called (`tool`, with what it answered)."""

    say: str = ""
    say_size: int = 0  # characters of what it said, whole
    say_cut: bool = False  # `say` is only an extract
    tool: ToolView | None = None


class TracedRun(View):
    """What one run did on the way, in the order it happened: what it said, and the tools it called."""

    id: str
    n: int
    steps: list[TraceStep]


class VerbatimTool(View):
    """A tool call in full: what it was given (`input`, in Claude Code's keys: Vibe's are translated) and what it answered."""

    name: str
    input: dict[str, Any]
    output: str  # an image is written `[image]`
    ok: bool = True
    at: str = ""


class VerbatimStep(View):
    """One step of a run, whole: `i` is its place among the steps of its run, the same as in `Trace`."""

    i: int
    say: str = ""
    tool: VerbatimTool | None = None


class VerbatimRun(View):
    """What one run said and did, whole. `read` is False when its stream was not read (absent at the Hub, or a harness with no reader):
    then it has no steps, which does not mean it did nothing. With a `step` asked for, `told` and `result` are left empty."""

    n: int
    id: str
    read: bool
    told: list[MessageView] = []
    steps: list[VerbatimStep] = []
    result: str = ""


class Verbatim(View):
    """The whole of what a session's runs said and did (`Sessions.verbatim`), read again from their streams on demand."""

    session: str
    runs: list[VerbatimRun]


class Trace(View):
    """What a session's runs did, read from their streams (`Sessions.trace`): each run's words and tools, and what they add up to:
    where it works, the files changed, the skills, the connectors, the permission mode and the tools, how full the context is."""

    session: str
    runs: list[TracedRun]
    cwd: str  # the folder it works in
    changes: list[ChangeView] = []
    skills: list[SkillView] = []
    connectors: list[ConnectorView] = []
    servers_read: bool = False  # the `init` of one of its runs was read: the servers it lists (none, maybe) are known
    access: AccessView | None = None
    context: ContextView | None = None


class Capacity(View):
    runner: str = ""  # the runner these numbers are of: `''`, the Hub's
    running: int
    cap: int
    waiting: int
    paused: bool = False
    budget_usd: float | None = None  # the budget over `period`, none when none is set
    period: d.Period = "day"
    spent: float = 0.0  # what the runs started within `period` cost: those that ended (a run says its cost at its end); 0 with no budget
    budget_held: bool = False  # the BUDGET barrier holds what would start
    pace_held: str = ""  # why the PACE barrier holds what would start, as the brick above said it ("" it holds nothing)
    budget_recomputed: bool = (
        False  # the budget still counts costs that the migration recomputed without the sessions' cumulative (SCHEMA_V11)
    )


class Ceilings(View):
    """The ceilings on this machine's runs: the cap that governs the CAPACITY barrier, where it comes from (`ledger`: the Director set it;
    `env`: `DEBUSSY_CAP`; `default`: 4), the budget that governs the BUDGET barrier, and the bounds a caller may set them within, so the
    console never copies them."""

    cap: int
    cap_source: d.CapSource
    cap_min: int = d.CAP_MIN
    cap_max: int = d.CAP_MAX
    budget_usd: float | None = None  # dollars over `period` that the BUDGET barrier lets the runs cost; none: no budget
    period: d.Period = "day"  # the sliding window of the budget: 24 h, 7 d, 30 d
    spent: float = 0.0  # what the runs started within `period` cost (0 with no budget)
    budget_min: float = d.BUDGET_MIN
    runner: str = ""  # the runner these ceilings are of: `''`, the Hub's
    set_by: str = ""  # the login that last set them, `''` the anonymous Director or never
    set_at: str = ""  # and when


class SetCeilings(BaseModel):
    """A ceiling set. The cap: `cap`, from `CAP_MIN` to `CAP_MAX`, or `reset_cap` to hand it back to the environment's. The budget:
    `budget_usd` (at least `BUDGET_MIN`) over a `period` (`day` when none is said), or `no_budget` to lift it. Each pair is one or the
    other, and at least one thing is set."""

    cap: StrictInt | None = None  # strict: `true` is not a cap of 1
    reset_cap: bool = False
    budget_usd: StrictFloat | None = None
    period: str | None = None
    no_budget: bool = False
    runner: str = ""  # the runner whose ceilings are set: `''`, the Hub's


class Summary(View):
    """The state of the sessions, whatever a list narrows: how many not archived are in each status, what the runs of the last day
    and of the last week cost."""

    statuses: dict[str, int] = {}
    spent_day: float = 0.0
    spent_week: float = 0.0


class Listing(View):
    sessions: list[SessionView]  # the page asked for
    capacity: Capacity
    total: int = 0  # how many sessions match, whatever the page
    summary: Summary = Summary()


class Told(View):
    outcome: Literal["started", "resumed", "queued", "held"]
    session: str
    name: str
    run: str = ""
    n: int = 0
    why: str = ""


class RunEnded(View):
    """A run that ended (done, failed or lost; a run stopped on purpose is not one), as a brick above reads it: its session, whose owner
    and role say whose it is, its number, how it ended, and the end of its result (`model.result_end`)."""

    session: str
    name: str
    owner: str  # its session's owner, as a key (`assignment:3`)
    owner_name: str
    role: str
    n: int
    status: RunStatus
    result: str = ""


class Ended(View):
    """The runs that ended after a cursor, in the order they did, and the cursor to read after them next time."""

    cursor: int
    runs: list[RunEnded] = []


class HarnessView(View):
    """A harness a session may run on, as its adapter says it (`runner.Traits`). `name`: what a person calls its CLI; `default`: the one of
    a session that names none. `models`: its models and efforts are those Debussy names; `model`: what its sessions get when nothing names
    one (the instance's when `models`, else ""). `unheld`: what an agent may declare that it does not hold (`pattern`, `connector`,
    `relief`). `why`: the one line that says why it cannot launch (the runner's `ready`), "" when it can."""

    harness: str
    name: str = ""
    default: bool = False
    models: bool = True
    model: str = ""
    unheld: list[str] = []
    why: str = ""


class Stopped(View):
    session: str
    name: str
    killed: str = ""  # the run stopped, if one was going


class Archived(View):
    session: str
    name: str
    archived_at: str


class Swept(View):
    settled: int = 0
    delivered: int = 0


class TreeRun(View):
    n: int
    status: RunStatus
    started_at: str
    ended_at: str | None = None
    cost_usd: float | None = None
    result: str = ""


class TreeNode(View):
    """A session of the tree. `owner` is its owner's key (the owner session's id, `director`…), `owner_name` what to show; `link` the
    index in `Tree.links` of the link to its owner, when its owner is in the tree."""

    id: str
    name: str
    label: str = ""  # what a person reads of it (its owner's label, else its name); `name` stays its address
    title: str = ""
    role: str = ""
    status: SessionStatus
    archived: bool = False
    owner: str
    owner_name: str
    depth: int
    started_at: str
    ended_at: str | None = None
    cost_usd: float = 0.0
    tree_cost_usd: float = 0.0  # what this session and everything below it in the tree cost
    runs: list[TreeRun] = []
    link: int | None = None


class TreeMessage(View):
    """Something told to a session of the tree, word for word. `sender` is its sender's key (a session's id, `director`, an engine
    entry); `sender_run` the run of that session live when it was said (deduced, not stored); `run` the run that read it (None while
    pending); `link` the index in `Tree.links` of the link it belongs to (None: said outside any link)."""

    id: int
    at: str
    sender: str
    sender_name: str
    sender_run: int | None = None
    session: str
    run: int | None = None
    state: MessageState
    delivered_at: str | None = None
    body: str
    link: int | None = None


class TreeLinkStep(View):
    """One step of a link: a message (`message`, its id in `Tree.messages`) or the result of a run of the sub-session (`run`, its n)."""

    at: str
    message: int | None = None
    run: int | None = None


class TreeLink(View):
    """What a sub-session (`session`) and its owner (`owner`) said to each other, in order: the messages both ways and the results of
    the sub-session's runs. `down` counts the messages from the owner, `up` those to it, `results` the runs that ended with a result."""

    owner: str
    owner_name: str
    session: str
    steps: list[TreeLinkStep]
    down: int
    up: int
    results: int


class TreeCounts(View):
    """What the tree holds, in all: its sessions, their runs, what they cost, and those running (starting or running)."""

    sessions: int
    runs: int
    running: int
    cost_usd: float


class Tree(View):
    """The tree of a session, from its root, depth first; `focus` is the session asked for; `partial` when the bound cut it; `links`
    in the tree's order, one per sub-session whose owner is in the tree."""

    root: str
    focus: str
    sessions: list[TreeNode]
    messages: list[TreeMessage]
    links: list[TreeLink]
    counts: TreeCounts
    partial: bool = False


class SessionLimits(View):
    """The most a caller may type where the console asks it, the rules' own numbers: a session's title (`kernel.text`). The gateway
    serves them, so the console never copies them."""

    title: int = TITLE_MAX
    file_bytes: int = d.FILE_MAX
    files: int = d.FILES_MAX
