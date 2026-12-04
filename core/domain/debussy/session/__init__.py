"""session: the Session brick. A session is a thread of conversation with Claude Code that Debussy runs for an owner: told, run,
read, stopped, archived, always wakeable. It is the brick every other one stands on, so it names none of them (ADR 0016): an owner
from another brick is an opaque `<kind>:<ref>` it keeps and never reads, and a brick learns what happened here by reading this
interface, never by being called from here.

Its interface is this package, and nothing else may be imported from outside the brick (the CLI, the gateway, `debussy.build`,
another brick, an extension):

    from debussy.session import Sessions, Tell, Start
    sessions.tell(Tell(name="demo", text="bonjour", start=Start(cwd=".")), caller)     # started | resumed | queued | held
    sessions.tell(Tell(owner="ticket:12", role="reviewer", name="review-12", text="où en es-tu ?", start=Start(instructions="Tu relis…")), caller)
                               # to the session ticket:12 holds as reviewer; started by this tell, with its start options, if none
    sessions.held("ticket:12", "reviewer")   # that session (SessionView), the one not archived first, or None
    sessions.get("demo", steps=5); sessions.list(owner="ticket:12"); sessions.stop("demo", caller, reason="assez")
    sessions.trace("demo")     # what its runs did: their words and tools, the files changed, skills, connectors, context, its folder
    sessions.archive("demo", caller); sessions.sweep()   # sweep(rank=): the order a brick above gives to what waits; what an owner says at each launch
                               # (when its session gives way to a new one, the tools it expects: `LaunchTerms`) is `terms`, given at `wire`; so is `labels`, how the sessions of an
                               # owner are read (`SessionView.label`, and `names` and every `x_name`): the owner's label, else the name, which stays the address
    sessions.annotate("demo", "Un titre", caller)    # the title only
    sessions.trail("demo", limit=20)   # its trail, newest first: every act on it, who declared it, how it went (a refusal too)
    sessions.tree("demo")      # the family of a session: its root, every sub-session below, the messages between them, its links
    sessions.find(owner="ticket:12", role="lead")    # the sessions a brick above asks for, no more (no count, no capacity)
    sessions.states(ids)       # what works and what waits among these sessions, by id (SessionState): their status, messages and trees, in one read
    sessions.capacity()        # the runs going, the cap, what waits, the pause, the budget and what it holds, why the pace holds
    sessions.ceilings()        # the cap on the runs and where it comes from, the budget (`set_ceilings`, the Director's: ADR 0049)
    sessions.ended(cursor)     # the runs that ended (done, failed, lost) after a cursor a brick above keeps, and the next one
    sessions.names(ids)        # session ids to names: how a brick above shows a session among its parties (`kernel.caller.shown`)
    sessions.by_model(["ticket:12"])   # what the sessions it holds cost with theirs below, by model and family (CostByModel)
    sessions.sent(ids)         # the messages these sessions told, each with the session it went to and its name (SentView): what a brick above shows of the contacts its sessions had outside its own
    sessions.server_usage(server, days)  # what the runs of the last `days` called of one MCP server: its days, its tools, where the detail starts (`run_tools`, V26; ADR 0098, D11)
    sessions.servers_seen(roles, days)  # what the runs of each role that ended in the last `days` said of each MCP server, kept at the end of each run (`run_servers`, V20; ADR 0098); a read of the ledger alone
    sessions.skill_calls(role)   # the skills the runs of all sessions (or of a role) called, archived ones too, each read once after its run's end and kept (`run_skills`, V19); a live run read at each call
    sessions.harnesses()       # the harnesses a session may run on, as its adapter says it (HarnessView): its name, the default one, the model it gets when none is named, what it does not hold, why it cannot launch
    sessions.rate_limits()     # what the last run that read them saw of the account's rate limits (RateLimits), or None
    sessions.names(["id-1"])   # the name of each session by id: a party shown by a brick above (`kernel.caller.shown`)
    rate_windows_of(lines)     # the windows a stream of Claude Code reports (its last `rate_limit_event`), for a run Debussy did not start
    SessionLimits()            # the most a caller may type where the console asks it: a title's length

    performer(folder, env, work)    the runs of a runner, at the runner (ADR 0106): what `runners.serve` is given as the family `run`
    wire(ledger, settings, runners=…)    the brick on its real adapters (Claude Code and Mistral Vibe on this machine, Claude Managed Agents by its pump, routed by `Harnesses`), its variables read from `settings.env`;
                              a new harness is a new adapter given here, and nothing else: each says what it is (`runner.Traits`), which the rules ask instead of its name
    FakeAgent                 the runner that runs nothing, for tests (it writes the stream-json a run would; the same parse reads it): Sessions(open_ledger(":memory:"), FakeAgent(), media=tmp_path)
    SCHEMA_V1…SCHEMA_V26     its tables, entries of the one ledger's migrations (`debussy.schema`)

Behind it, the brick's own files: model.py and barriers.py (the words and the rules, pure), store.py (its tables), runner.py (the seam
to a harness: `AgentRunner`, `Launch`, in the words of no harness) and claude.py (`ClaudeLocal`: Claude Code, where the Kit is translated
into its command line), vibe.py (`VibeLocal`: Mistral Vibe, the Kit in its flags and its profile; its stream is read by vibe_stream.py, pure), managed_stream.py (what the events of a Claude Managed Agents session say of a run, pure; ADR 0115), managed.py (`ManagedCloud`: the platform's sessions, the Kit as its agent, driven by the pump) with _pump.py (the process that talks to the platform for a run: the standard library alone, it imports nothing of Debussy) and
harnesses.py (`Harnesses`, the router: a run goes to the adapter of its session's harness, and a run of a session at a runner to `Remote`) and remote.py (`Remote`: what writes the orders a runner takes, ADR 0106), performer.py (`RunPerformer`: what a runner does of those orders, `performer(folder, env, work)` wires it) with local.py (what a run on this machine is whatever its harness: its supervised process, its files, its skill set) and _supervise.py (the process that waits for the CLI), stream.py (what a stream-json
says of a run: one parse for both adapters, pure), fake.py (it writes stream-json too), service.py
(`Sessions`), views.py (what crosses the interface), tree.py (a session's family and its links, pure), trace.py (what runs did, pure), places.py (the keys of a place: a run's folder crosses the seam as `runtime:work/224`, never an absolute path, pure).
Refusals are `kernel.errors.DomainError`s.

DEBUSSY_CLAUDE            the `claude` executable (default: claude)
DEBUSSY_MODEL             the model of a session started without one (default: sonnet)
DEBUSSY_CAP               the most runs live at once (default: 4)
DEBUSSY_PERMISSION_MODE   Claude Code's `--permission-mode` (default: bypassPermissions, as the sessions are autonomous)
DEBUSSY_CLAUDE_DIR        Claude Code's folder of the instance, its login and its transcripts (`Settings.claude_dir`: `.claude-instance/` of the instance)
DEBUSSY_VIBE              the `vibe` executable (default: vibe)
DEBUSSY_MANAGED_CAP       the most Claude Managed Agents runs live at once, counted apart from `DEBUSSY_CAP` (default: 1; ADR 0115)
DEBUSSY_MANAGED_BUDGET    what a Claude Managed Agents session may cost in all, in dollars (`ManagedCloud`): no default, and with none nothing starts (ADR 0115)
DEBUSSY_ANTHROPIC_API     the platform's address the pump calls (the tests: a played Anthropic; Account reads it for the key's probe)
DEBUSSY_VIBE_DIR          Mistral Vibe's folder of the instance, its key in `.env`, its profiles and its session logs, given to its runs as VIBE_HOME
                          (`Settings.vibe_dir`: `.vibe-instance/` of the instance; never `~/.vibe`). Until the account page (ADR 0090, D9) the key is
                          put there by hand: `MISTRAL_API_KEY=...` in `<vibe_dir>/.env`"""

from __future__ import annotations

from collections.abc import Callable, Mapping
from pathlib import Path

from debussy.kernel.settings import Settings
from debussy.kernel.sqlite import Ledger
from debussy.kernel.work import Work
from debussy.runners import Runners
from debussy.session.claude import TRAITS as CLAUDE
from debussy.session.claude import ClaudeLocal, read_stream
from debussy.session.fake import FakeAgent
from debussy.session.harnesses import Harnesses
from debussy.session.managed import API as MANAGED_API
from debussy.session.managed import ManagedCloud, env_budget
from debussy.session.model import SESSION_STATUSES as STATUSES
from debussy.session.model import Effort, check_files, env_cap, with_files
from debussy.session.performer import RunPerformer
from debussy.session.remote import Remote
from debussy.session.service import LabelsFor, Rank, Sessions, TermsFor
from debussy.session.store import (
    SCHEMA_V1,
    SCHEMA_V2,
    SCHEMA_V3,
    SCHEMA_V4,
    SCHEMA_V5,
    SCHEMA_V6,
    SCHEMA_V7,
    SCHEMA_V8,
    SCHEMA_V9,
    SCHEMA_V10,
    SCHEMA_V11,
    SCHEMA_V12,
    SCHEMA_V13,
    SCHEMA_V14,
    SCHEMA_V15,
    SCHEMA_V16,
    SCHEMA_V17,
    SCHEMA_V18,
    SCHEMA_V19,
    SCHEMA_V20,
    SCHEMA_V21,
    SCHEMA_V22,
    SCHEMA_V23,
    SCHEMA_V24,
    SCHEMA_V25,
    SCHEMA_V26,
)
from debussy.session.stream import parse_stream
from debussy.session.vibe import VibeLocal
from debussy.session.views import (
    Archived,
    Attachment,
    Ceilings,
    CostByModel,
    Detail,
    HarnessView,
    Kit,
    LaunchTerms,
    Listing,
    McpServer,
    RateWindowView,
    ServerSeen,
    ServerUsage,
    SessionLimits,
    SessionState,
    SessionView,
    SetCeilings,
    Start,
    Stopped,
    Swept,
    Tell,
    Told,
    Trace,
    TrailLine,
    Tree,
    TreeNode,
)


def rate_windows_of(lines: list[str]) -> list[RateWindowView]:
    """The windows of the account's rate limit a stream of Claude Code (`--output-format stream-json`) reports last; [] for none."""
    summary, _, _ = parse_stream(lines)
    return [RateWindowView(**w.__dict__) for w in summary.rate_limits]


def wire(
    ledger: Ledger,
    settings: Settings,
    terms: TermsFor | None = None,
    labels: LabelsFor | None = None,
    pace: Callable[[str], str] = lambda runner: "",
    runners: Runners | None = None,
) -> Sessions:
    """The brick on the ledger and on Claude Code on this machine, as the environment says."""
    env = settings.env
    work = Work.of(settings)
    roots = {"runtime": settings.runtime, **({"instance": settings.instance.folder} if settings.instance else {})}
    claude = ClaudeLocal(
        settings.logs,
        work=work,
        claude=env.get("DEBUSSY_CLAUDE", "claude"),
        claude_dir=settings.claude_dir,
        permission_mode=env.get("DEBUSSY_PERMISSION_MODE", "bypassPermissions"),
        plugins=settings.runtime / "skills" / "plugins",
        mcp=settings.runtime / "mcp",
        env_local=settings.instance.folder / ".env.local" if settings.instance else None,
        roots=roots,
    )
    vibe = VibeLocal(settings.logs, work=work, vibe=env.get("DEBUSSY_VIBE", "vibe"), vibe_dir=settings.vibe_dir, roots=roots)
    managed = ManagedCloud(
        settings.logs,
        work=work,
        managed_dir=settings.managed_dir,
        api=env.get("DEBUSSY_ANTHROPIC_API", MANAGED_API),
        budget=env_budget(env.get("DEBUSSY_MANAGED_BUDGET")),
        roots=roots,
    )
    return Sessions(
        ledger,
        # the first is the harness of a session that names none; a session at a runner goes to `Remote`, which reads a stream as Claude Code's
        Harnesses([claude, vibe, managed], remote=Remote(runners, {CLAUDE.harness: read_stream}) if runners is not None else None),
        media=settings.runtime / "media" / "sessions",
        roots=roots,
        model=env.get("DEBUSSY_MODEL", "sonnet"),
        cap=env_cap(env.get("DEBUSSY_CAP", "4")),
        cap_from_env="DEBUSSY_CAP" in env,
        managed_cap=env_cap(env.get("DEBUSSY_MANAGED_CAP", "1"), "DEBUSSY_MANAGED_CAP"),
        paused=settings.paused,
        terms=terms,
        labels=labels,
        pace=pace,
        runners=runners,
    )


def performer(folder: Path, env: Mapping[str, str], work: Work | None = None) -> RunPerformer:
    """The runs of a runner, at the runner (ADR 0106): Claude Code on this machine, everything under `folder`, its variables read from `env`.
    `work`: the environment its runs get; that of a runner joined to a Hub is `Work.pinned`, whose launcher reaches the Hub's door
    (default: the work of a gateway on this machine, which a test of the seam uses). Given to `runners.serve` as the family `run`."""
    settings = Settings(home=None, runtime=folder, env=env)
    roots = {"runtime": settings.runtime, "instance": settings.runtime / "instance"}
    claude = ClaudeLocal(
        settings.logs,
        work=work or Work.of(settings),
        claude=env.get("DEBUSSY_CLAUDE", "claude"),
        claude_dir=settings.claude_dir,
        permission_mode=env.get("DEBUSSY_PERMISSION_MODE", "bypassPermissions"),
        roots=roots,
    )
    return RunPerformer(folder, claude)


__all__ = [
    "SCHEMA_V1",
    "SCHEMA_V2",
    "SCHEMA_V3",
    "SCHEMA_V4",
    "SCHEMA_V5",
    "SCHEMA_V6",
    "SCHEMA_V7",
    "SCHEMA_V8",
    "SCHEMA_V9",
    "SCHEMA_V10",
    "SCHEMA_V11",
    "SCHEMA_V12",
    "SCHEMA_V13",
    "SCHEMA_V14",
    "SCHEMA_V15",
    "SCHEMA_V16",
    "SCHEMA_V17",
    "SCHEMA_V18",
    "SCHEMA_V19",
    "SCHEMA_V20",
    "SCHEMA_V21",
    "SCHEMA_V22",
    "SCHEMA_V23",
    "SCHEMA_V24",
    "SCHEMA_V25",
    "SCHEMA_V26",
    "STATUSES",
    "Archived",
    "Attachment",
    "Ceilings",
    "CostByModel",
    "Detail",
    "Effort",
    "FakeAgent",
    "HarnessView",
    "Kit",
    "LaunchTerms",
    "Listing",
    "McpServer",
    "Rank",
    "RateWindowView",
    "ServerSeen",
    "ServerUsage",
    "SessionLimits",
    "SessionState",
    "SessionView",
    "Sessions",
    "SetCeilings",
    "Start",
    "Stopped",
    "Swept",
    "Tell",
    "Told",
    "Trace",
    "TrailLine",
    "Tree",
    "TreeNode",
    "check_files",
    "performer",
    "rate_windows_of",
    "wire",
    "with_files",
]
