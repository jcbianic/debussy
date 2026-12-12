"""model: the words and the pure rules of the Session brick. Nothing here touches a file, a process or the ledger.

A **session** is a thread of conversation with Claude Code: its uuid is the key, its `name` the handle callers use (unique among the
sessions not archived). It has a fixed **owner** (who it works for: the Director, a session, `external`, or something of another
brick, which Session holds as an opaque `<kind>:<ref>` and never reads), a **requester** (who asked for it, a fact of the trail) and a **role** (free text for now: the Agent brick will give it its meaning, a
role over a scope). It chains **runs** (one `claude -p` each, numbered from 1) that read the **messages** told to it, in order, one
batch per run. Its `status` is the roll-up of its runs (`held` while it has none). It can always be woken, archived or not:
**archiving** takes it out of the default lists and frees its name, nothing more."""

from __future__ import annotations

import hashlib
import json
import math
import mimetypes
import re
from collections.abc import Sequence
from dataclasses import dataclass, replace
from typing import TYPE_CHECKING, Literal, NamedTuple, get_args

from debussy.kernel.caller import DIRECTOR, KIND, OF_THE_DIRECTOR, Caller, Owner, is_director
from debussy.kernel.clock import seconds
from debussy.kernel.errors import invalid, not_found, refused

type RunStatus = Literal["starting", "running", "done", "failed", "stopped", "lost"]
type SessionStatus = Literal["held", "starting", "running", "done", "failed", "stopped", "lost"]
type MessageState = Literal["pending", "delivered"]
type Effort = Literal["", "low", "medium", "high", "xhigh", "max"]  # Claude Code's `--effort`; empty is Claude's own default

SESSION_STATUSES: tuple[SessionStatus, ...] = get_args(SessionStatus.__value__)
LIVE: tuple[RunStatus, ...] = ("starting", "running")
ENDED: tuple[RunStatus, ...] = ("done", "failed", "stopped", "lost")
# What a read can ask for besides one status: the sessions still going (or about to), and the ones that are over.
STATUS_GROUPS: dict[str, tuple[SessionStatus, ...]] = {"ongoing": ("held", *LIVE), "ended": ENDED}
# The owners Session itself knows. Any other kind names something of another brick, given by that brick: Session keeps it as it was
# given (`<kind>:<ref>`), shows it, filters on it, and never reads into it (ADR 0016).
OWN_OWNERS = ("director", "session", "external")
NAME = re.compile(r"[a-z0-9][a-z0-9._-]{0,63}")
FILE_MAX = 25 * 1024 * 1024  # a file attached to a message, in bytes
FILES_MAX = 5  # the files one message carries

if TYPE_CHECKING:
    from debussy.session.trace import Init


CAP_DEFAULT = 4  # the cap of a runner that has none set, and the Hub's when the environment says none
CAP_MIN, CAP_MAX = 1, 99  # the cap on the runs of the machine, the Director's to set (`session_ceilings`, ADR 0049)


BUDGET_MIN = 0.01  # the least a budget may be, in dollars: a cent
PERIODS = {
    "day": (1, "24 h"),
    "week": (7, "7 j"),
    "month": (30, "30 j"),
}  # the sliding windows of a budget: days, and how a person reads them
type Period = Literal["day", "week", "month"]


type CapSource = Literal["ledger", "env", "default"]  # where the cap in force comes from: the Director's, `DEBUSSY_CAP`, or 4


def env_cap(raw: str) -> int:
    """The cap `DEBUSSY_CAP` gives, held to the same bounds as the Director's, or an invalid start that names the variable."""
    if not raw.strip().lstrip("-").isdigit():
        raise invalid("CAP", f"DEBUSSY_CAP doit être un entier de {CAP_MIN} à {CAP_MAX}, pas {raw!r}")
    return checked_cap(int(raw), "DEBUSSY_CAP")


def checked_cap(cap: int, what: str = "le plafond de sessions") -> int:
    """The cap a caller (or the environment, `what` names it) gave, or an invalid request."""
    if not CAP_MIN <= cap <= CAP_MAX:
        raise invalid("CAP", f"{what} va de {CAP_MIN} à {CAP_MAX}, pas {cap}")
    return cap


def checked_budget(usd: float, period: str | None) -> tuple[float, str]:
    """The budget a caller gave, rounded to the cent (the barrier and its `why` speak in cents), over a sliding `period` (`day` when none
    is said), or an invalid request."""
    if math.isfinite(usd):
        usd = round(usd, 2)
    if not math.isfinite(usd) or usd < BUDGET_MIN:
        raise invalid("BUDGET", f"le budget est d'au moins {BUDGET_MIN:.2f} $, pas {usd}".replace(".", ","))
    if (period := period or "day") not in PERIODS:
        raise invalid("PERIOD", f"période inconnue {period!r} : {'|'.join(PERIODS)}")
    return usd, period


def may_set_ceilings(caller: Caller, director: str) -> None:
    """The ceilings of a runner are its Director's alone, the Hub's (`director == ''`) any Director's (ADR 0106); the anonymous
    `DIRECTOR` sets the Hub's alone. A session that sets one is refused. A right against a mistake, never a boundary (ADR 0018)."""
    if caller.kind == "session":
        raise refused("DIRECTOR_ONLY", "seul le Directeur règle les plafonds")
    if director and (not is_director(caller) or caller.ref != director):
        raise refused("DIRECTOR_ONLY", f"seul {director} règle les plafonds de son atelier")


def valid_name(name: str) -> bool:
    return NAME.fullmatch(name) is not None


SEPARATOR = "\n\n---\n\n"  # between the messages of one batch, read by one run; after the instructions a start puts before the text


def parse_owner(text: str) -> Owner:
    """Who a session works for, fixed at its creation: `director`, `external` (a session started outside the model: nothing can be
    told to its owner), `session:<name>`, or `<kind>:<ref>` for something of another brick (`ticket:12`)."""
    kind, _, ref = text.partition(":")
    # the engine is a caller, never an owner; the Director and `external` name no one else
    if KIND.fullmatch(kind) is None or kind == "engine" or (is_director(kind) or kind == "external") != (ref == ""):
        raise ValueError(f"owner invalide {text!r} : director, external, session:<nom> ou <kind>:<ref> d'une autre brique")
    return Owner(kind, ref)


def default_owner(caller: Caller) -> Owner:
    """The owner of a session created without one: the calling session, the Director, or `external` for the engine."""
    if caller.kind == "session":
        return Owner("session", caller.ref)
    return Owner("director") if is_director(caller) else Owner("external")


@dataclass(frozen=True)
class Run:
    id: str
    session: str
    n: int
    status: RunStatus
    started_at: str
    requested_by: Caller = DIRECTOR
    ended_at: str | None = None
    cost_usd: float | None = None
    turns: int | None = None
    result: str = ""
    pid: int | None = None
    exit_code: int | None = None
    transcript: str | None = None
    stop_reason: str = ""
    rate_limits: str = ""  # the account's rate-limit windows Claude Code last reported in this run, as JSON (`RateWindow`s); "" none
    rate_limits_at: str | None = None  # when they were read
    expects: str = ""  # the tools its owner expected of it at launch, as a JSON list; "" none
    missing: str = ""  # those its `init` lacked, as a JSON list: the engine failed it for them; "" none
    debussy: str = ""  # the Debussy that launched it, `version` or `version@commit`; "" for a run of before it was kept
    servers: str = ""  # the MCP servers its Kit gave it, as a JSON list of names; "" when the Kit said nothing of them (the account's)
    instructions: str | None = (
        None  # the fingerprint of the text it was given (`digest`); "" nothing given; None not kept (before V21, or `args`)
    )
    resumed: bool | None = None  # whether it was a `send` (True) or a `launch` (False); None before V21
    token_hash: str | None = None  # the SHA-256 of the token the run was given (V23); None for a run of before it. The token is never kept
    sleep_cut: bool = (
        False  # whether the machine's sleep cut it (V27, `sleep_cut`), decided once when it settled; False for a run of before
    )

    @property
    def live(self) -> bool:
        return self.status in LIVE


CONTEXT_WARN, CONTEXT_BAD = 0.7, 0.85  # the share of the window from which the context is to watch, then bad: it will have to compact

WINDOWS = {  # the context window of the models Claude Code serves, by the prefix of the id it served
    "claude-opus-4-6": 1_000_000,
    "claude-sonnet-4-6": 1_000_000,
    "claude-opus-5": 1_000_000,
    "claude-sonnet-5": 1_000_000,
    "claude-haiku-5": 1_000_000,
    "claude-fable": 1_000_000,
    "claude-haiku-4-5": 200_000,
}


def window_of(model: str) -> int:
    """The window of the model served `model` (an id, like `claude-sonnet-5-5`), by the longest prefix of the table; 0 when unknown."""
    return next((WINDOWS[p] for p in sorted(WINDOWS, key=len, reverse=True) if model.startswith(p)), 0)


@dataclass(frozen=True)
class Context:
    """How full a session's context is: what it held at a run's last turn (`used`, in tokens), the window of its model (0: not said),
    the model Claude Code served ("": not said). Its `share` of the window (the one said, else the model's; bounded to 1; None when neither is known) and its
    `level` ("unknown" then) judge it."""

    used: int = 0
    window: int = 0
    model: str = ""

    @property
    def shown_window(self) -> int:
        return self.window or window_of(self.model)

    @property
    def share(self) -> float | None:
        window = self.shown_window
        return min(1.0, self.used / window) if window else None

    @property
    def level(self) -> Literal["ok", "warn", "bad", "unknown"]:
        share = self.share
        if share is None:
            return "unknown"
        return "bad" if share >= CONTEXT_BAD else "warn" if share >= CONTEXT_WARN else "ok"


def filled(before: Context, used: int, window: int, served: str) -> Context:
    """How full the context is once a run reported `used` tokens at its last turn, in a `window` (0: not said) of the model `served`
    ("": not said). A run that reported nothing leaves it as it was; one without its window (still going, or lost before its `result`)
    keeps the window it had, if its model is the same. The one rule of the trace (`trace.digest`) and of a run's end (`Sessions`)."""
    if not used:
        return before
    model = served or before.model
    return Context(used, window or (before.window if model == before.model else 0), model)


def missing(expects: Sequence[str], init: Init) -> tuple[str, ...]:
    """The tools a run expected that its `init` lacks, in the order expected. None before the `init` was read: nothing is judged."""
    return tuple(t for t in expects if t not in init.tools) if init.seen else ()


def missing_why(tools: Sequence[str]) -> str:
    """Why a run was stopped for the tools it lacked: what its result says, and what its owner and the Director read."""
    return f"outils manquants : {', '.join(tools)}"


def renews(c: Context, at: float) -> bool:
    """Whether a session whose context is `c` gives way to a new one at the launch of a run, past the share `at` of its window: never
    a session that has said nothing of its context yet (ADR 0042, D5), nor one whose window is unknown (D6)."""
    share = c.share
    return c.used > 0 and share is not None and share >= at


def renewed(c: Context, at: float) -> str:
    """Why a session gave way to a new one: what is kept as its archiving's reason, and on its trail."""
    return (
        f"contexte rempli à {round(100 * (c.share or 0))} % de sa fenêtre (seuil {round(100 * at)} %) : une nouvelle session prend la suite"
    )


def succession_note(before: SessionEntry, last: Run | None) -> str:
    """What a session that takes over is told of the one it follows, after its own instructions: why, the end of its last run's result,
    and where to read all it did."""
    lines = [f"Tu prends la suite de la session {before.name} ({before.id}), dont le contexte s'est rempli."]
    result = last.result.strip() if last is not None else ""
    if len(result) > RESULT_TOLD:
        result = "…" + result[-RESULT_TOLD:]
    if result:
        lines += ["", "La fin de son dernier run :", "", result]
    lines += ["", f"Tout ce qu'elle a fait : `debussy session show --name {before.id}`."]
    return "\n".join(lines)


@dataclass(frozen=True)
class RateWindow:
    """A window of the account's rate limit, as Claude Code reports it in a run's stream (`rate_limit_event`): a fact a run saw,
    which Session keeps and never acts on."""

    kind: str  # five_hour, seven_day, seven_day_opus…
    used: float  # the share of the window used, 0 to 1
    resets_at: str  # when the window starts again (ISO, UTC); "" when Claude Code does not say
    status: str  # allowed, allowed_warning, rejected


def rate_limits_json(windows: Sequence[RateWindow]) -> str:
    """How a run keeps the windows it read: JSON, "" for none."""
    return json.dumps([w.__dict__ for w in windows], separators=(",", ":")) if windows else ""


def checked_harness(harness: str, known: Sequence[str]) -> str:
    """The harness a start names among those the runner runs (`known`; empty: the first, ADR 0090, D5), or INVALID `HARNESS` for one
    that is not known."""
    if harness and harness not in known:
        raise invalid("HARNESS", f"harnais inconnu {harness!r} : {' | '.join(known)}")
    return harness or known[0]


def resumes(own_id: bool, native: str, launched: bool) -> bool:
    """Whether a run is a resume: a run of the session reached its harness before (a launch that failed is no birth: a harness fails
    the resume of an id it never saw), and the harness can find it again. A harness that gives its own id (`own_id`) resumes by it, so
    a session that never learned it opens a new session of the harness (ADR 0090, D6)."""
    return launched and (not own_id or bool(native))


def digest(text: str) -> str:
    """The fingerprint of the text a run was given: 16 hex digits of its sha256, empty for no text."""
    return hashlib.sha256(text.encode()).hexdigest()[:16] if text else ""


class InForce(NamedTuple):
    """The text in force at a run: its fingerprint (None not kept), the run that gave it (0 none) and whether this run's own was applied."""

    digest: str | None
    run: int
    applied: bool | None


NOT_KEPT = InForce(None, 0, None)


def in_force(runs: Sequence[Run], holds_birth: bool) -> list[InForce]:
    """What is in force at each run, in order: a birth (or a harness that applies what a resume is given: not `holds_birth`) is what it
    gave; a resume keeps the previous run's text, and its own is applied only if it is the same."""
    out: list[InForce] = []
    for r in runs:
        if r.instructions is None:
            now = NOT_KEPT
        elif not r.resumed or not holds_birth:
            now = InForce(r.instructions, r.n, True)
        else:
            before = out[-1] if out else NOT_KEPT
            now = NOT_KEPT if before.digest is None else InForce(before.digest, before.run, r.instructions == before.digest)
        out.append(now)
    return out


@dataclass(frozen=True)
class SessionEntry:
    """A session as the ledger holds it. `status`, `ended_at` and `cost_usd` are the roll-up of its runs (`rollup`); `archived_at`
    set means it is archived."""

    id: str
    name: str
    started_at: str
    owner: Owner = OF_THE_DIRECTOR
    requester: Caller = DIRECTOR
    status: SessionStatus = "held"
    cwd: str = ""
    model: str = ""
    effort: Effort = ""
    role: str = ""
    title: str = ""  # what it is for, in a few words, for a human: the one thing about a session that `annotate` can change
    thread: str = ""
    ended_at: str | None = None
    cost_usd: float = 0.0
    archived_at: str | None = None
    archived_reason: str = ""
    args: str = (
        ""  # of before the kit: its runs' launch arguments as its starter gave them, a JSON list ("" for none): read, no longer written
    )
    kit: str = ""  # what it is given to run on (`Kit`), as JSON ("" for none): given to each run, translated by the harness's adapter
    harness: str = ""  # the CLI of agent it runs on, fixed at its birth (one of the runner's `traits`, ADR 0090, D5)
    runner: str = ""  # the runner it was born at, fixed at its birth (ADR 0106): its id, `''` the Hub's
    native: str = ""  # the id its harness gave it, when the harness does not let it choose (Vibe): what a resume goes by (D6)
    context_used: int = 0  # how full its context was at the end of its last run that said so (`filled`), kept for a cheap read
    context_window: int = 0
    context_model: str = ""
    cost_base_usd: float = (
        0.0  # the last cumulative cost Claude Code reported at the end of one of its runs (`run_cost`): what the next one subtracts
    )
    hold_code: str = ""  # the barrier that last held a message of it (`barriers.Held`), empty once it launched: why it waits, kept so that a read does not weigh the barriers again
    hold_why: str = ""
    hold_at: str = ""

    @property
    def archived(self) -> bool:
        return self.archived_at is not None

    @property
    def context(self) -> Context:
        return Context(self.context_used, self.context_window, self.context_model)

    @property
    def launch_args(self) -> tuple[str, ...]:
        return tuple(json.loads(self.args)) if self.args else ()


class Working(NamedTuple):
    """What `SessionStore.states` reads of a session, the narrow shape a brick above needs (`SessionState`): no entry, no counts."""

    id: str
    name: str
    owner: str  # its owner as `kernel.caller.key` says it
    role: str
    status: SessionStatus
    started_at: str
    ended_at: str | None
    archived: bool
    pending: int
    pending_since: str
    tree_active: int
    tree_pending: int
    tree_cost: float
    failure: str
    cut_at: str
    said: str  # the last sentence of its last run, on one line (`kernel.text.clipped_title`); empty when that run failed for want of a tool
    heard: str = ""  # who sent the last message delivered to it, as `kernel.caller.key` says (empty: none was)
    held: str = ""  # the code of the barrier that holds it, from its row (`SessionEntry.hold_code`)
    held_why: str = ""
    held_at: str = ""
    run_started_at: str = ""  # when its last run began (empty: it had none)
    run_ended_at: str | None = None  # when it ended, None while it goes


@dataclass(frozen=True)
class Listed:
    """A session as a read shows it: the entry, its counts (runs, pending messages, sub-sessions), the names of the sessions its owner
    and requester point to, and what its tree does and costs."""

    entry: SessionEntry
    runs: int = 0
    pending: int = 0
    said: bool = False  # its last run ended with something said (a result)
    pending_since: str = ""  # when its oldest message that waits came (empty: none waits)
    sub_sessions: int = 0  # its sub-sessions not archived
    owner_name: str = ""
    requester_name: str = ""
    tree_active: int = 0  # the sessions below it in a run now, archived ones too
    tree_pending: int = 0  # the sessions below it with a message waiting, archived ones too
    tree_cost: float = 0.0  # what its whole tree cost, itself included
    failure: str = ""  # the result of its last run when the engine failed it for a tool missing at launch; "" otherwise
    cut_at: str = ""  # when the quota cut its last run; "" when it did not
    heard: str = ""  # who sent the last message delivered to it, as `kernel.caller.key` says (empty: none was)
    last_said: str = (
        ""  # the last sentence of its last run, one line (`SAID_MAX` characters); empty when that run failed for want of a tool
    )


@dataclass(frozen=True)
class Message:
    """Something told to a session: `pending` until a run reads it (`run` is that run), then `delivered`. `by` is its sender, the
    caller who told it, derived and never claimed (a session by its id: what a link follows; its name is read when it is shown).
    `id` is the ledger's order (None before it is added)."""

    session: str
    at: str
    body: str
    state: MessageState = "pending"
    id: int | None = None
    run: str = ""
    delivered_at: str | None = None
    by: Caller = DIRECTOR
    files: str = ""  # the names the media keeps its attached files under, one per line
    lead: int = 0  # the characters of `body` that are instructions put before the text (then a separator): 0 when none

    @property
    def names(self) -> list[str]:
        return self.files.split("\n") if self.files else []


def awaits(status: SessionStatus, pending: int, said: bool) -> bool:
    """Whether a session waits for whoever it speaks to: its last run is over and ended on something said, and no message is left for
    it to read: the last word is its own. A message told since makes it run again, so the wait ends with the answer."""
    return status == "done" and pending == 0 and said


def busy(status: SessionStatus, tree_active: int, tree_pending: int) -> bool:
    """Whether a session is at work for whoever it works for: it is going or about to (a barrier holds its messages, it starts, it runs),
    or a session below it, at any depth, runs or has a message waiting. Wider than a run going (`LIVE`): a held session has no run to
    cut and still holds its place."""
    return status in STATUS_GROUPS["ongoing"] or tree_active > 0 or tree_pending > 0


def check_files(sizes: Sequence[int]) -> None:
    """The files a message may carry, by their sizes: `FILES_MAX` at most, none empty, none over `FILE_MAX`."""
    if len(sizes) > FILES_MAX:
        raise invalid("FILES", f"trop de fichiers : {FILES_MAX} au plus par message")
    if any(n == 0 for n in sizes) or any(n > FILE_MAX for n in sizes):
        raise invalid("FILES", f"fichier vide ou trop gros : {FILE_MAX // 1024 // 1024} Mo au plus")


def file_type(name: str) -> str:
    """What a file is, by its name's extension (`image/png`); `application/octet-stream` when the extension says nothing."""
    return mimetypes.guess_type(name)[0] or "application/octet-stream"


def file_kind(name: str) -> str:
    """How a person is shown a file: `image`, `video`, `text`, or `other` (offered to download)."""
    major = file_type(name).split("/")[0]
    return major if major in ("image", "video", "text") else "other"


def with_files(body: str, paths: Sequence[str]) -> str:
    """What a run reads of a message: its text, then where its attached files are and what they are."""
    if not paths:
        return body
    listed = "\n".join(f"- {p} ({file_type(p)})" for p in paths)
    return "\n\n".join(x for x in (body, f"Fichiers joints (à lire à leur chemin) :\n{listed}") if x)


@dataclass(frozen=True)
class Event:
    """One line of the trail: who declared what, which verb, on which session or run, and how it went."""

    at: str
    actor: Caller
    verb: str
    session: str = ""
    run: str = ""
    outcome: str = "ok"
    detail: str = ""


# ---------------------------------------------------------------------------------------------------------------- the rules


def target(name: str, found: SessionEntry | None, starting: bool) -> SessionEntry | None:
    """The session a `tell` speaks to: `found` (by name, uuid or prefix; an archived one is woken), or None for a new one. Creation is
    explicit, so a typo never starts a session: a new session needs start options, and start options are for a new session only (a
    name whose session is archived is free again)."""
    if not name:
        raise invalid("NAME", "donnez un nom (--name), ou de quoi démarrer une session (--create)")
    if found is not None and not (starting and found.archived and found.name == name):
        if starting:
            raise refused("EXISTS", f"{name!r} existe déjà : les options de démarrage ne valent qu'à la création")
        return found
    if not starting:
        raise not_found("UNKNOWN", f"pas de session {name!r} : donnez de quoi la démarrer (--create, --cwd, --model…)")
    if not valid_name(name):
        raise invalid("NAME", f"nom invalide {name!r} : minuscules, chiffres, . _ - (64 au plus)")
    return None


def serves(root: Owner) -> bool:
    """Whether the root of a session's family works for something of a brick above (`<kind>:<ref>`): not the Director, not `external`."""
    return not (is_director(root) or root.kind in ("external", "session"))


def free_session_why(name: str) -> str:
    return f"la session {name} sert un propriétaire : elle ne crée aucune session libre ; ses instructions disent comment déléguer"


def directors_title(trail: Sequence[Event]) -> bool:
    """Whether the title of a session is the Director's: the latest `annotate` line the ledger accepted (the trail is newest first) is
    his. A refused line, and every other verb, says nothing of the title."""
    latest = next((e for e in trail if e.verb == "annotate" and e.outcome == "ok"), None)
    return latest is not None and is_director(latest.actor)


def may_annotate(entry: SessionEntry, caller: Caller, directors: bool = False) -> bool:
    """Who may retitle a session: the Director, always; its owner (a session) and the session itself, unless `directors` (the title is
    the Director's, `directors_title`); not another session, not the engine."""
    if is_director(caller):
        return True
    return (
        not directors
        and caller.kind == "session"
        and (caller.ref == entry.id or (entry.owner.kind == "session" and entry.owner.ref == caller.ref))
    )


def archive(entry: SessionEntry, at: str, reason: str = "") -> SessionEntry:
    """The session archived. Idempotent: an archived session keeps its first archiving."""
    return entry if entry.archived else replace(entry, archived_at=at, archived_reason=reason)


def cut_by_quota(status: str, rate_limits: str, missing: str = "") -> bool:
    """Whether a run was cut by the account's quota (ADR 0094, D4): it failed and the last reading of the rate limits it kept has a
    window Claude Code refused (`rejected`). A run the engine failed for a missing tool, or any failure with no refused window, is a
    failure. The fact is already on the run: no status of its own."""
    if status != "failed" or missing or not rate_limits:
        return False
    try:
        return any(w.get("status") == "rejected" for w in json.loads(rate_limits))
    except ValueError, AttributeError:
        return False


def run_cut_by_quota(r: Run) -> bool:
    """`cut_by_quota` of a run."""
    return cut_by_quota(r.status, r.rate_limits, r.missing)


type Cut = Literal[
    "quota", "sleep", ""
]  # why a failed run is a wait and not an end: the quota (ADR 0094, D4), the machine's sleep; "" it is an end

QUOTA_NOTE = "Ton run a été interrompu par le quota, reprends."  # what the pass tells a session it re-arms when the quota reopens
SLEEP_NOTE = "Ton run a été interrompu par la mise en veille, reprends."
CUT_NOTES: dict[Cut, str] = {"quota": QUOTA_NOTE, "sleep": SLEEP_NOTE}  # what the pass tells a session it re-arms, by the cut
CUT_SETTLED: dict[Cut, str] = {
    "quota": "coupé par le quota : retenu",
    "sleep": "coupé par la veille : retenu",
}  # the journal's word, by the cut

SLEEP_SAID = ("your computer went to sleep", "while your computer was asleep")  # what Claude Code says of a sleep, lower-cased
TIMED_OUT = "request timed out"  # what it says of a timeout: a sleep only if the machine slept during the run
SLEPT_S = 1  # below this many seconds of sleep measured during a run: noise, not a sleep
SLEEP_CUTS = 3  # the sleep cuts in a row a session resumes from; the next one is a failure
SLEEP_RESUME_S = 60  # how long after its end a sleep-cut run is resumed: the network comes back after the wake


def cut(r: Run) -> Cut:
    """Why a run is a wait: the one question the roll-up, the end, the journal and the pass ask of a failed run."""
    if run_cut_by_quota(r):
        return "quota"
    return "sleep" if r.sleep_cut and r.status == "failed" else ""


def resumable(r: Run, at: str) -> bool:
    """Whether the pass may re-arm the session whose latest run is `r`, at the stamp `at`: a cut run, and its wait is over. The quota's
    is the barrier's to decide, so at once; the sleep's is `SLEEP_RESUME_S` after the run's end."""
    kind = cut(r)
    if kind == "sleep" and r.ended_at:
        return seconds(r.ended_at, at) >= SLEEP_RESUME_S
    return kind != ""


def sleep_cut(ended: Run, slept_s: float | None, before: Sequence[Run]) -> bool | None:
    """Whether the machine's sleep cut the run that just `ended`, given the seconds the machine slept during it (None: not measured) and
    the runs of its session before it. None: nothing to do with sleep. True: a wait. False: one cut too many (`SLEEP_CUTS` in a row
    came before), an ordinary failure."""
    if ended.status != "failed" or ended.exit_code != 1 or ended.missing:
        return None
    text = ended.result.lower()
    if not (any(p in text for p in SLEEP_SAID) or (TIMED_OUT in text and slept_s is not None and slept_s >= SLEPT_S)):
        return None
    streak = 0
    for r in sorted(before, key=lambda r: r.n, reverse=True):
        if not r.sleep_cut:  # any other run, a quota cut included, starts the count again
            break
        streak += 1
    return streak < SLEEP_CUTS


def rollup(runs: Sequence[Run]) -> tuple[SessionStatus, str | None, float]:
    """(status, ended_at, cost) of a session from its runs: the status and the end are the latest run's; the cost is the sum.
    A latest run cut by the quota (`cut_by_quota`) is `held`, not failed, and has no end: it waits for the quota. No run yet: `held`,
    no end, no cost."""
    if not runs:
        return "held", None, 0.0
    last = max(runs, key=lambda r: r.n)
    cost = round(sum(r.cost_usd or 0.0 for r in runs), 6)
    if cut(last):
        return "held", None, cost
    return last.status, last.ended_at if last.status in ENDED else None, cost


@dataclass(frozen=True)
class RunCost:
    """What a run cost, read from the cumulative total its `result` gave: `cost` is the run's own, `base` the cumulative to subtract from
    the next run's, `dropped` that the total went below the base (another account, a session made again): a new cumulative."""

    cost: float
    base: float
    dropped: bool = False


def run_cost(total: float, base: float) -> RunCost:
    """A run's cost from the cumulative `total` its `result` reports (Claude Code counts over the whole session, not the run) and the
    `base` the session's last run ended on. A total below the base is a new cumulative: it is the cost, and the new base."""
    if total < base:
        return RunCost(round(total, COST_DIGITS), total, dropped=True)
    return RunCost(round(total - base, COST_DIGITS), total)


COST_DIGITS = 7  # the digits Claude Code reports a cost with


@dataclass(frozen=True)
class ModelUsage:
    """What one model served of a run, as its `result` says it (`modelUsage`): its cost and its tokens."""

    model: str
    cost_usd: float
    input_tokens: int = 0
    output_tokens: int = 0


@dataclass(frozen=True)
class ModelCost:
    """A model's share of a cost. `estimated`: the run did not say which model served it, so the model asked for stands in."""

    model: str
    cost_usd: float
    input_tokens: int = 0
    output_tokens: int = 0
    estimated: bool = False

    @property
    def family(self) -> str:
        return family(self.model)


FAMILIES = ("opus", "sonnet", "haiku")


def family(model: str) -> str:
    """The family a model belongs to, by its name (`claude-opus-5-5` is opus): opus, sonnet, haiku, else `other`."""
    name = model.lower()
    return next((f for f in FAMILIES if f in name), "other")


def model_deltas(read: Sequence[ModelUsage], bases: dict[str, ModelUsage], cost: float, base: float) -> list[ModelUsage]:
    """What each model served of one run, from the cumulative `modelUsage` it read and the cumulative `bases` the session's last run
    left, per model (cost and tokens each: one that went down is a new cumulative, as in `run_cost`). A model the run did not name adds
    nothing. A session that never kept a base per model but already cost something (`base`: runs from before it was kept) reads its
    whole past in this first reading: its models are scaled so that they add up to the run's `cost`, an approximation."""
    served = [
        ModelUsage(
            u.model,
            round(_since(u.cost_usd, (b := bases.get(u.model, ModelUsage(u.model, 0.0))).cost_usd), COST_DIGITS),
            int(_since(u.input_tokens, b.input_tokens)),
            int(_since(u.output_tokens, b.output_tokens)),
        )
        for u in read
    ]
    whole = sum(u.cost_usd for u in served)
    if bases or base <= 0 or whole <= 0:
        return served
    k = cost / whole
    return [ModelUsage(u.model, round(u.cost_usd * k, COST_DIGITS), round(u.input_tokens * k), round(u.output_tokens * k)) for u in served]


def _since(read: float, base: float) -> float:
    return read - base if read >= base else read


def run_costs(run: Run, served: Sequence[ModelUsage], asked: str) -> list[ModelCost]:
    """A run's cost by model, the dearest first: what each model served when the run said so, else the whole cost to the model its
    session asked for, estimated. A run with no cost yet has none."""
    if served:
        found = [ModelCost(u.model, u.cost_usd, u.input_tokens, u.output_tokens) for u in served]
    elif run.cost_usd is not None:
        found = [ModelCost(asked, run.cost_usd, estimated=True)]
    else:
        found = []
    return sorted(found, key=lambda m: (-m.cost_usd, m.model))


def costs_by_model(costs: Sequence[ModelCost]) -> list[ModelCost]:
    """These shares added up by model, the dearest first; a model is estimated when any of its shares is."""
    sums: dict[str, ModelCost] = {}
    for c in costs:
        before = sums.get(c.model)
        sums[c.model] = (
            c
            if before is None
            else ModelCost(
                c.model,
                before.cost_usd + c.cost_usd,
                before.input_tokens + c.input_tokens,
                before.output_tokens + c.output_tokens,
                before.estimated or c.estimated,
            )
        )
    return sorted(sums.values(), key=lambda m: (-m.cost_usd, m.model))


RESULT_TOLD = 1500  # how much of a sub-session's result its owner is told; the rest is in its run


def result_end(run: Run) -> str:
    """The end of a run's result, what its owner is told of it (`RESULT_TOLD` characters at most); the rest is in its run."""
    result = run.result.strip()
    return "…" + result[-RESULT_TOLD:] if len(result) > RESULT_TOLD else result


def ended_note(name: str, run: Run) -> str:
    """What the owner of a sub-session is told when one of its runs ends: which, how, the end of its result, and where to read it all."""
    result = result_end(run)
    lines = [f"La sous-session {name} a fini son run {run.n} : {run.status}."]
    if result:
        lines += ["", result]
    lines += ["", f"Tout ce qu'elle a fait : `debussy session show --name {name}`."]
    return "\n".join(lines)


LAUNCH_S = 30  # how long a run may wait for its process before the pass calls it lost: a launch takes a moment, not this


def reached(pid: int | None, taken: bool) -> bool:
    """Whether a run reached its harness: a local one has a pid; one at a runner, its order was taken."""
    return pid is not None or taken


def launching(r: Run, at: str) -> bool:
    """Whether the run is still being launched at `at`: written `starting` with no pid yet, its launcher (a thread of this process or
    another process) about to write its pid or its failure. The pass leaves it to its launcher, `LAUNCH_S` at most: no process to
    observe is not a lost one yet."""
    return r.status == "starting" and r.pid is None and seconds(r.started_at, at) <= LAUNCH_S


def settled(alive: bool, exit_code: int | None, error: bool) -> RunStatus:
    """The status of a run from what was observed of its process: alive → running; gone with no exit code → lost;
    exit 0 and no error in its result → done; else failed."""
    if alive:
        return "running"
    if exit_code is None:
        return "lost"
    return "done" if exit_code == 0 and not error else "failed"


def skills_added(kept: Sequence[tuple[str, int, str]], live: Sequence[tuple[str, dict[str, int]]]) -> list[tuple[str, int, str]]:
    """The skills called, from those kept (`(name, calls, last)`) and from the live runs read now (each the start of the run and what
    it called): calls added, the last being the latest start among the runs that called the skill."""
    calls = {name: n for name, n, _ in kept}
    last = {name: at for name, _, at in kept}
    for started, called in live:
        for name, n in called.items():
            calls[name] = calls.get(name, 0) + n
            last[name] = max(last.get(name, ""), started)
    return sorted((name, n, last[name]) for name, n in calls.items())
