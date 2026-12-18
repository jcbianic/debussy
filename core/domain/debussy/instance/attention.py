"""attention: what waits for the Director about the instance, computed once here and drawn by the console's Instance page (pure).

    changes(running, defined)   the fields of `debussy.toml` that differ between the definition Debussy runs with and the file now
    attention(...)              the list of what waits, the most pressing first, each with its act (what the page offers to do):

        no_taker        bad    the `debussy start` that launched the gateway is dead: nothing takes an update, a restart or a
                               publication (`command`: the one that starts it again, which the console copies; `count`: the gestures
                               a publication already asked is holding)                                         —
        ledger_mismatch bad    the ledger is at another version than the code      —
                               reads: a newer Debussy migrated it, or an older copy replaced it
        unreadable      bad    debussy.toml does not read                      start (a session of the instance, to fix it)
        not_restarted   bad    the last restart or update failed               —
        session_failed  bad    a session of the instance ended failed or lost  open (its page: the attention names it, `session`)
        quota           bad    the quota is closed: a window Claude Code refused    —
                               has not started again (`window`, `until`: "" no end known, `count`: the cards
                               waiting in line for it); replaces `pace`
        mcp_failed      bad    a connector failed in the last run that judged it (`connectors`, with the agents it   connectors (the page of the connectors)
                               failed for; `status` `needs-auth`: a server of the instance only; the login command is for the page of the connectors)
        mcp_undeclared  bad    a connector seen in the last strict run of an agent that did not name it: a leak     —
        paused          warn   Debussy is paused (<runtime>/PAUSE)             —
        budget          warn   the sessions' budget is reached: nothing starts  —
        pace            warn   the quota's pace holds what would start (`why`)    —
        budget_recomputed warn the budget counts costs recomputed without the     —
                               sessions' cumulative, for one period
        queue_held      warn   the line of long commands is held: the Director's   —
                               pause or the machine
        mcp_undefined   warn   agents name connectors `mcp.toml` does not define (`why`: why it reads none, if it    —
                               does not read)
        no_product      warn   the instance has no Product                     start
        behind          warn   a newer Debussy is there to take                update (from a checkout, or pinned on a tag)
        repo_behind     warn   the instance's folder has commits to pull      — (`count`, `source`: the followed branch, `command`:
                               (card 343)                                       the module Git's, which the console copies)
        repo_ahead      info   the instance's folder has commits not pushed   — (`count`)
        changed         info   the file says something else than what runs     restart
        no_session      info   the instance has no session yet                 start
        unfilled        info   agents hold posts with no file: a template to pull —
        template_changed info  avatars and personas the instance pulled changed in their library    library (the tab Updates shows
                               (one line: their `count` and `names`)            them side by side, replace or keep)
        miscast         info   the cast (`cast.toml`) is wrong: a line of an agent    —
                               gone, a persona with no file, one two agents hold, a
                               file that does not read (the personas in `names`, the reading error in `why`; ADR 0096)
        mcp_unrestricted info  agents with no key `mcp` still get the account's connectors (`agents`, `count`)  agents (the table of agents)

An empty list: nothing waits. An attention carries facts, not sentences: the console words it in the reader's language from the `kind`
and the facts (`why` is the one text, written by another module, shown as it comes: a reading error, the cycle's `why`, the reason
the line is held). `kind` is what a test or an edge matches."""

from __future__ import annotations

from collections.abc import Sequence
from typing import TYPE_CHECKING, Literal

from pydantic import Field

from debussy.account import Closed
from debussy.agent import AgentLink, ConnectorTrouble, ConnectorTroubles, Unfilled
from debussy.kernel.instance import Instance, Ports
from debussy.kernel.views import View
from debussy.library import AvatarView, Miscast, PersonaView

if TYPE_CHECKING:
    from debussy.instance.repository import InstanceRepository
    from debussy.runtime import Phase, UpdateCheck
    from debussy.session import SessionView

# the fields of the definition a restart applies: `[instance]`'s, `ports`, which `[ports]` writes, and `extensions` (ADR 0057: loaded at start);
# `folder` is where it was found
FIELDS = ("id", "name", "version", "icon", "language", "product", "ports", "steward", "extensions")

# those a reload applies at once: the code reads them from the one `Instance` the bricks hold, at each ask. The others are captured when
# a brick is wired (`product`, `channel`, `ports`, the Instance Steward's post) or name the instance's state (`id`): a restart applies them
HOT = ("name", "version", "icon", "language")

Act = Literal["", "restart", "update", "start", "open", "library", "agents", "connectors"]


class Change(View):
    field: str
    running: str | None  # the value Debussy runs with; None: not set
    defined: str | None  # the value the file says now
    running_off: list[str] = Field(default_factory=list)  # `extensions`: those the running definition turns off, among its names
    defined_off: list[str] = Field(default_factory=list)  # `extensions`: those the file turns off, among its names
    reconfigured: bool = False  # `extensions`: the same names, but a configuration moved (never shown: it may hold a secret)


class ConnectorToFix(ConnectorTrouble):
    """A connector of the attention: what Agent says of it, and `command`, the one that logs in to it ("" none: only a remote server
    that needs its login has one; Agent cannot say it, Account being above it)."""

    command: str = ""


def _to_fix(t: ConnectorTrouble) -> ConnectorToFix:
    return ConnectorToFix(**t.model_dump(), command=f"debussy account login --mcp {t.server}" if t.connectable else "")


class Attention(View):
    kind: Literal[
        "no_taker",
        "ledger_mismatch",
        "unreadable",
        "not_restarted",
        "session_failed",
        "quota",
        "paused",
        "budget",
        "pace",
        "budget_recomputed",
        "queue_held",
        "no_product",
        "behind",
        "repo_behind",
        "repo_ahead",
        "changed",
        "no_session",
        "unfilled",
        "template_changed",
        "miscast",
        "mcp_failed",
        "mcp_undeclared",
        "mcp_undefined",
        "mcp_unrestricted",
    ]
    tone: Literal["bad", "warn", "info"]
    act: Act = ""
    session: str = ""  # the session an act `open` opens: its id, and its name for a person (a party, as every view shows one)
    session_name: str = ""
    session_title: str = ""  # session_failed: what the session was about
    status: Literal["", "failed", "lost"] = ""  # session_failed: how it ended
    why: str = ""  # a text another module wrote, shown as it comes: unreadable (the reading error), not_restarted (the cycle's), queue_held
    cycle: Literal["", "update", "restart"] = ""  # not_restarted: which cycle failed
    count: int = 0  # quota: how many cards wait in line for it; behind: how many commits or versions; no_taker: the gestures a publication asked holds; unfilled: how many agents; template_changed: how many avatars and personas
    by: Literal["", "commit", "tag"] = ""  # behind: counted in commits (a dev instance) or in tags
    latest: str = ""  # behind: the newest
    running: str = ""  # behind: the version that runs
    source: str = ""  # behind: where a dev instance's commits come from
    command: str = ""  # repo_behind: the command that pulls, composed by the module Git; no_taker: the one that starts again
    updatable: bool = False  # behind: the console may update it
    changes: list[Change] = Field(default_factory=list)  # changed: the fields that differ
    unfilled: list[Unfilled] = Field(default_factory=list)  # unfilled: the agents, with their posts
    names: list[str] = Field(
        default_factory=list
    )  # template_changed: the avatars' file names and the personas' words; miscast: the personas in cause (words, never an id); miscast: the personas in cause
    window: str = ""  # quota: the window that reopens last (five_hour, seven_day…)
    until: str = ""  # quota: when it does; "" no end is known
    connectors: list[ConnectorToFix] = Field(
        default_factory=list
    )  # mcp_failed, mcp_undeclared, mcp_undefined: the servers, each with its agents
    agents: list[AgentLink] = Field(default_factory=list)  # mcp_unrestricted: the agents that name no connector (`count` of them)
    ledger: int = 0  # ledger_mismatch: the ledger's version, and the version this code reads
    reads: int = 0


def _value(v: object) -> str | None:
    if v is None:
        return None
    if isinstance(v, Ports):
        return f"gateway {v.gateway} · console {v.console}"
    return str(v).lower() if isinstance(v, bool) else str(v)


def _declared(table: object) -> tuple[str | None, list[str]]:
    """The extensions a definition declares, by name, and those it turns off (an extension's configuration may hold a secret: it is never shown)."""
    if not isinstance(table, dict):
        return (_value(table) if table else None), []
    off = [str(n) for n, t in table.items() if isinstance(t, dict) and t.get("enabled") is False]
    return (", ".join(str(n) for n in table) or None), off


def changes(running: Instance, defined: Instance) -> list[Change]:
    found = []
    for f in FIELDS:
        a, b = getattr(running, f), getattr(defined, f)
        if a == b:
            continue
        if f == "extensions":
            (was, was_off), (now, now_off) = _declared(a), _declared(b)
            found.append(
                Change(
                    field=f,
                    running=was,
                    defined=now,
                    running_off=was_off,
                    defined_off=now_off,
                    reconfigured=bool(was == now and now and was_off == now_off),
                )
            )
        else:
            found.append(Change(field=f, running=_value(a), defined=_value(b)))
    return found


def _behind(u: UpdateCheck, updatable: bool) -> Attention:
    return Attention(
        kind="behind",
        tone="warn",
        act="update" if updatable else "",
        by=u.by,
        count=len(u.behind),
        latest=u.latest or "",
        running=u.running,
        source=u.source,
        updatable=updatable,
    )


def attention(
    *,
    instance: Instance | None,
    updatable: bool,
    problem: str,
    changed: list[Change],
    sessions: list[SessionView],
    cycle: Phase,
    paused: bool,
    budget_held: bool,
    budget_recomputed: bool,
    queue_held: str,
    update: UpdateCheck | None,
    unfilled: Sequence[Unfilled] = (),
    avatars: Sequence[AvatarView] = (),
    personas: Sequence[PersonaView] = (),
    miscast: Miscast | None = None,
    ledger: int = 0,
    reads: int = 0,
    pace_held: str = "",
    closed: Closed | None = None,
    queued: int = 0,
    connectors: ConnectorTroubles | None = None,
    repository: InstanceRepository | None = None,
    taker: bool = True,
    asked: int = 0,
) -> list[Attention]:
    if instance is None:
        return []
    out: list[Attention] = []
    if not taker:  # before all: while it lasts no act of the page succeeds, not even the restart `ledger_mismatch` would ask
        out.append(Attention(kind="no_taker", tone="bad", command="debussy start", count=asked))
    if ledger != reads:  # then: a ledger this code reads wrongly skews everything else; no act, a restart may not mend it
        out.append(Attention(kind="ledger_mismatch", tone="bad", ledger=ledger, reads=reads))
    if problem:
        out.append(Attention(kind="unreadable", tone="bad", why=problem, act="start"))
    if cycle.state == "failed":
        out.append(Attention(kind="not_restarted", tone="bad", cycle="update" if cycle.kind == "update" else "restart", why=cycle.why))
    if broken := next((s for s in sessions if s.status in ("failed", "lost")), None):
        out.append(
            Attention(
                kind="session_failed",
                tone="bad",
                act="open",
                session=broken.id,
                session_name=broken.label,
                session_title=broken.title,
                status="failed" if broken.status == "failed" else "lost",
            )
        )
    if closed is not None:  # the quota's reason is what `pace_held` then says: one line, not two
        out.append(Attention(kind="quota", tone="bad", window=closed.kind, until=closed.until, count=queued))
    c = connectors or ConnectorTroubles()
    if c.failed:
        out.append(Attention(kind="mcp_failed", tone="bad", act="connectors", connectors=[_to_fix(t) for t in c.failed]))
    if c.undeclared:
        out.append(Attention(kind="mcp_undeclared", tone="bad", connectors=[_to_fix(t) for t in c.undeclared]))
    if paused:
        out.append(Attention(kind="paused", tone="warn"))
    if budget_held:
        out.append(Attention(kind="budget", tone="warn"))
    if pace_held and closed is None:
        out.append(Attention(kind="pace", tone="warn", why=pace_held))
    if budget_recomputed:
        out.append(Attention(kind="budget_recomputed", tone="warn"))
    if queue_held:
        out.append(Attention(kind="queue_held", tone="warn", why=queue_held))
    if c.undefined:
        out.append(Attention(kind="mcp_undefined", tone="warn", connectors=[_to_fix(t) for t in c.undefined], why=c.unreadable))
    if instance.product is None:
        out.append(Attention(kind="no_product", tone="warn", act="start"))
    if update is not None and update.behind:
        out.append(_behind(update, updatable))
    if repository is not None and repository.gap:  # a gap is a followed branch's: no line for a detached HEAD, no upstream or a gone one
        if repository.behind:
            out.append(
                Attention(kind="repo_behind", tone="warn", count=repository.behind, source=repository.upstream, command=repository.command)
            )
        if repository.ahead:
            out.append(Attention(kind="repo_ahead", tone="info", count=repository.ahead))
    if changed:
        out.append(Attention(kind="changed", tone="info", act="restart", changes=changed))
    if not sessions:
        out.append(Attention(kind="no_session", tone="info", act="start"))
    if unfilled:
        out.append(Attention(kind="unfilled", tone="info", count=len(unfilled), unfilled=list(unfilled)))
    if moved := [*(a.name for a in avatars), *(p.word for p in personas)]:
        out.append(Attention(kind="template_changed", tone="info", act="library", count=len(moved), names=moved))
    if miscast is not None and not miscast.empty:
        words = sorted({*miscast.orphans, *miscast.unknown, *miscast.doubles})
        out.append(Attention(kind="miscast", tone="info", names=words, why=miscast.unreadable))
    if c.unrestricted:
        out.append(Attention(kind="mcp_unrestricted", tone="info", act="agents", count=len(c.unrestricted), agents=c.unrestricted))
    return out
