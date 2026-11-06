"""proposal_flow: the whole life of a card of the console's board.

A card is an improvement proposal of the Guildery itself (memory/log/proposals/*.json, the session
improve-<id>, the land.* events of bin/land) or of a production context such as Tempo (contexts/<id>.json:
its workflow, its repository; its product issues and PRs read on GitHub). The Director drops an idea,
AIOps frames it, the Director answers (Go, later, reframe, close; on a « À valider » card, validate or
refuse), the governor builds, bin/land lands. This module reads that state and writes the Director's side
of it: the messages of bridge/inbox, runtime/land.valid, the improve.validated event.

    flow = ProposalFlow.for_tree(home, store, settings, wake=wake)
    flow.board()                          # the cards, newest first
    flow.decide("2026-11-02-d1", "go")    # the id of the message written
    flow.idea("une idée", context="")     # the id of the idea

Public interface: ProposalFlow with board, decide, idea, landings, contexts, read_context, its intakes (ContextIntakes:
items, go) and its modes (BoardModes: get, set, set_cards, set_focus, where a board's Go starts its session). A refusal that
writes nothing is a FlowRefused (kind invalid, conflict or unavailable); the caller turns it into HTTP.

Rules of the board's state machine live in guildery.domain.stage (one copy); the rules of the files
(what a framing, an answer, a session mean) are here, ported from the v1 console.
"""
from __future__ import annotations

import json
import os
import re
import secrets
import threading
from collections.abc import Mapping
from dataclasses import dataclass, replace
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Callable
from zoneinfo import ZoneInfo

from ..domain import episodes, moment, stage as stg
from ..domain.card_log import ORCHESTRATOR, SOURCES, Journal, board_mode, refusal
from ..domain.stage import CardFacts, PrFacts, RunFacts, Stage, UxFacts, Verdict
from ..repository.git import Git, GitError
from ..repository.github import GhCli, Github, GithubError
from ..repository.settings import Settings
from ..repository.state_store import StateStore
from .card_journal import DELIVERABLE_KINDS, CardJournal, CardRefused
from .switches import Switches

PARIS = ZoneInfo("Europe/Paris")
BOARD_KEEP_DAYS = 30   # landed (studies excepted) and closed cards stay this long
LAND_OK_SINCE = datetime(2026, 10, 3, 16, 38, tzinfo=PARIS)   # bin/land's first commit: no land.ok before
REPORT_RE = re.compile(r"departments/[^/]+/(?!(?:charter|roadmap)\.md$)[^/]+\.md$")
IDEA_TAIL = "\n\n— Idée déposée sur le tableau Auto-amélioration"   # the request to AIOps after the idea itself
LAND_KINDS = ("land.ok", "land.refused", "land.held", "land.approved")
ID_MAX = 40            # the v1 cuts a card id there: a longer one would name another card
IDEA_MAX = 4000
FRAMING_GRACE_S = 600  # an idea AIOps has not answered for this long, with no session of his on it, is stalled
FRAMING_AUTO_TRIES = 3  # how many times the tick re-sends a stalled idea by itself (the Director's « play » is not counted)
GO_GRACE_S = 600  # a Go with no session on it, and no word in its threads for this long, is stalled (the build never started: operating/NO_BUILD, a refusal)
GO_AUTO_TRIES = 2  # how many times the tick nudges the maestro for such a card by itself (the Director's « play » is not counted)
GO_AUTO_LEAD = "(Relancée par le tick : "  # opens the body of the tick's nudge; counted to cap it
SCOPE_MARK = "AWAITING-VERDICT:"  # how a context card's builder ends its run at the scope step (instance builder prompt): its scope waits for the Director
SCOPE_MAX = 6000
MODULE_OWNERS = ("guildery", "mauricio", "partagé")
WINDOW_DAYS = 14       # merged / closed PRs of a context: the last 14 days
MAX_CARDS = 60         # per context
CONTEXT_ID = re.compile(r"^[a-z0-9][a-z0-9-]{0,31}$")
REPO = re.compile(r"^[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+$")
BRANCH = re.compile(r"^[A-Za-z0-9._/-]{1,100}$")
TAG = re.compile(r"^[a-z0-9]{1,8}\Z")
LOGIN = re.compile(r"^[A-Za-z0-9](?:[A-Za-z0-9-]{0,38})$")
INTAKE_REF = re.compile(r"^([A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+)#(\d{1,7})$")   # an intake item: <owner>/<repo>#<n>, the repository in the id
INTAKE_MARK = "Entrée du contexte"   # the idea's line that ties its card to the intake item it came from
INTAKE_PAGES = 5       # 100 issues a page
STEP_ID = re.compile(r"^[a-z0-9][a-z0-9-]{0,63}$")
TRAIN_KINDS = ("work", "pr", "base", "promotion")
PR_STEP = {"review": "landing", "landing": "landing", "delivered": "delivered", "rejected": "rejected"}   # a PR row's step -> its native card's
_PR_STATE = {"landing": "open", "delivered": "merged", "rejected": "closed"}
WHERE = ("local", "cloud")                       # where a Go starts its session: this machine, or Claude Code's cloud
BOARD_MODES = ("local", "cloud", "both")          # a board's mode: one place only, or both (its default first)
CARD_MODES = ("classic", "orchestrated")           # how a new idea is run (BoardMode.cards, `card_mode` of workers.json)
WORKERS = "operating/workers.json"               # improve_where (the default, the engine's own: _improve_cloud) and improve_both
_WHERE_SAID = {"local": "en local, sur la machine (`bin/guildery spawn … --cwd \"$GUILDERY_HOME\"`)",
               "cloud": "dans le cloud de Claude Code (`bin/guildery spawn … --cloud`)"}

_ANSWERS = {"go": "**Go.** Fais-la appliquer (governor.md § Improvements) et dis-moi ce qui a changé.",
            "later": "**Pas maintenant.** Ne la repropose pas avant qu'elle expire.",
            "reframe": "**Recadrer.** Réécris son cadrage avec la note ci-dessous, même id "
                       "(charte AIOps § Reframe), puis dis-moi en trois lignes ce qui change.",
            "close": "**Fermer.** Ne la repropose pas.",
            "refuse": "**Refusée à la validation.** Son avant/après ne fait pas ce que je voulais : reprends sa "
                      "session improve (son worktree, sa branche) avec la note ci-dessous, puis redépose sa paire "
                      "avant/après et sa note : elle repasse « à valider », le tick ne la lande pas avant."}


class FlowRefused(Exception):
    """A request refused before anything was written. `kind`: invalid (the request is wrong), conflict (the card's
    state or a switch forbids it) or unavailable (the state could not be written); `field`: the argument at fault."""

    def __init__(self, kind: str, message: str, field: str | None = None):
        super().__init__(message)
        self.kind, self.field = kind, field


@dataclass(frozen=True)
class Card:
    """A card of the board. `data` is the v1 console's card (id, stage, why, who, done_at, context, source, origin,
    kind, title, idea, dropped_at, week, framed_at, since, age_h, problem…, reply, run, theme…) and is readable like a
    mapping (`card["stage"]`, `card.get("run")`). `step` is its step id in its workflow (a production-context card
    takes its PR's, once the context has been read); `verdicts` the answers it takes now."""
    data: dict
    step: str
    verdicts: frozenset[str]

    def __getitem__(self, key: str) -> Any:
        return self.data[key]

    def get(self, key: str, default: Any = None) -> Any:
        return self.data.get(key, default)

    @property
    def id(self) -> str:
        return self.data["id"]


@dataclass(frozen=True)
class Context:
    """A production context declared by the instance (contexts/<id>.json)."""
    id: str
    label: str
    repo: str | None
    pr_target: str | None
    steps: tuple[stg.Step, ...]
    wait_causes: dict[str, str]   # step id -> its waitCause
    train: tuple[dict, ...]       # [{id, label, kind, manual, reason}]
    merge: str | None
    repos: tuple[str, ...] = ()   # every repository of the context (`repo.github`, one or a list); `repo` is the first
    issues: bool = True           # its open issues are framing cards; False (`board.issues`): an issue enters only by the intake's Go
    mine: str | None = None       # `board.prs_of`: only the PRs this login authored or is assigned
    prs: bool = True              # its PRs are cards by themselves; False (`board.prs: false`): one is a card only through a native card (its branch)
    intake: "Intake | None" = None
    wired: bool = False           # `status: "wired"`: a session may work in its repository; any other status, the context is declared only
    never: tuple[str, ...] = ()   # `never`: the commands no session of the context may run (git push, gh pr merge...)
    tag: str = ""                 # `branches.tag`: the instance tag of its work branches (<card>-<tag>-<slug>), [a-z0-9]{1,8}, else empty


@dataclass(frozen=True)
class IntakeGroup:
    """A section of a context's intake: the project statuses it gathers (none without a project) and the label of its Go."""
    id: str
    label: str
    go: str
    statuses: tuple[str, ...]
    resume: bool = False   # the work has started (a branch, a PR): its Go asks to take it over, not to start again


@dataclass(frozen=True)
class Intake:
    """`intake` of a context file: the open issues of the context's repositories assigned to `assignee` on the GitHub project
    `owner`/`number`, gathered by their project status; an issue whose status no group names stays out. Without a project
    (`owner` None): every open issue of the repositories but a bot's (of `assignee` if it says one), in its one group."""
    owner: str | None
    number: int | None
    assignee: str | None
    groups: tuple[IntakeGroup, ...]

    @property
    def project(self) -> str:
        """<owner>/<number> of its GitHub project, "" without one."""
        return f"{self.owner}/{self.number}" if self.owner else ""


@dataclass(frozen=True)
class IntakeItem:
    """An issue the intake offers: `ref` (<owner>/<repo>#<n>) is its id; `card` the card its Go made, None before."""
    ref: str
    repo: str
    number: int
    title: str
    url: str | None
    status: str           # its project status, "" without a project
    group: str
    updated: str
    card: str | None = None


@dataclass(frozen=True)
class BoardMode:
    """Where a board's Go starts its session (proposal 2026-11-04-d16): `mode` local or cloud only, or both; `default` where a
    plain Go goes (the one place when the mode is not both). `choices`: the places a Go may name, the default first."""
    context: str
    mode: str
    default: str
    cards: str = "classic"   # how a new idea is run (BoardModes.get decides): classic (AIOps frames it, a builder builds) or orchestrated (one session, its journal)
    focus: bool = False      # Mode présence (`card_focus`): the engine holds the Go of the orchestrated cards until it is turned off

    @property
    def choices(self) -> tuple[str, ...]:
        return (self.default, *(w for w in WHERE if w != self.default)) if self.mode == "both" else (self.default,)


@dataclass(frozen=True)
class Pr:
    """A PR of the context read on GitHub, with its branch: what ties a native card to its PR."""
    task: str     # the card gh-<n> it also makes
    head: str     # its head branch
    step: str     # landing (open), delivered (merged) or rejected (closed)
    at: str       # ISO UTC « Z »
    url: str | None


@dataclass(frozen=True)
class ExternalCard:
    """An issue or a PR of the context's repository, as a card (`task`: gh-<n>, gh-<repo>-<n> when the context has several repositories)."""
    number: int
    title: str
    step: str
    since: str    # ISO UTC « Z »
    url: str | None
    pr: bool
    repo: str = ""
    task: str = ""


@dataclass(frozen=True)
class ContextRead:
    cards: tuple[ExternalCard, ...]
    prs: tuple[Pr, ...]


@dataclass
class _Msg:
    who: str
    inbound: bool
    at: str
    mtime: float
    idea: str
    proposal: str
    answer: str
    thread: str
    sender: str
    screen_context: str
    screen_context_drawer: str
    card_context: str
    body: str
    handled: bool = False
    scope: str = ""   # the Director's verdict on a builder's scope (approved, changes, rejected), written by decide()


class ProposalFlow:
    """`home`: the Guildery's checkout whose state is read and written; `github(repo)` a Github for a context's
    repository; `wake()` asks the tick to run now (never an error); `warn(what, **fields)` says once that a context
    file is unusable; `clock()` the aware now (default: Paris)."""

    def __init__(self, home: Path | str, store: StateStore, settings: Settings, git: Git, github: Callable[[str], Github], *,
                 wake: Callable[[], None] = lambda: None, warn: Callable[..., None] = lambda what, **fields: None,
                 clock: Callable[[], datetime] | None = None):
        self._home, self._store, self._settings, self._git, self._github = Path(home), store, settings, git, github
        self._wake, self._warn = wake, warn
        self._switches = Switches(self._home, settings)
        self._clock = clock or (lambda: datetime.now(PARIS))
        self._journal = CardJournal(self._home, store, settings, git, clock=self._clock)   # an orchestrated card's journal
        self._lock = threading.RLock()   # one answer or idea at a time: the guard and the write do not cross
        self._landed: dict[str, str] = {}                  # improve run id -> its landing time (final)
        self._unlanded: dict[str, datetime] = {}           # improve run id -> when git last found nothing
        self._patches: dict[str, tuple[str, str]] = {}     # slug -> (main's and the branch's heads, patch id)
        self._events: dict[Path, tuple[tuple[int, int], dict[str, list[dict]]]] = {}
        self._prs: dict[str, tuple[Pr, ...]] = {}          # context id -> its PRs, from the last read_context
        self._said: set[str] = set()

    @classmethod
    def for_tree(cls, home: Path | str, store: StateStore | None = None, settings: Settings | None = None, *, wake: Callable[[], None] = lambda: None,
                 warn: Callable[..., None] = lambda what, **fields: None, gh_timeout_s: float = 30,
                 environ: Mapping[str, str] | None = None) -> "ProposalFlow":
        """The flow on the real adapters of the state `home` (the caller's `store` and `settings`, already built; absent: `home` is the
        tree, its guildery.conf read with `environ`, this process's by default, and the state its GUILDERY_HOME), its git, and for a
        context's repository the `gh` of the PATH, never cached, `gh_timeout_s` at most per call. `wake` and `warn` are the caller's."""
        if settings is None:
            settings = Settings.load(home, dict(os.environ if environ is None else environ))
            home = settings.get("GUILDERY_HOME") or home
        return cls(home, store or StateStore(home), settings, Git(home), lambda repo: GhCli(repo, timeout=gh_timeout_s, ttl=0), wake=wake, warn=warn)

    # ------------------------------------------------------------------ board

    def board(self, context: str | None = None) -> list[Card]:
        """The cards, the latest landed or closed and the newest first. `context`: "" or "self" the Guildery's own,
        a context id that context's, None all."""
        want = None if context is None else ("" if context == "self" else context)
        return [c for c, _ in self._cards() if want is None or c["context"] == want]

    @property
    def journal(self) -> CardJournal:
        """The journal of the orchestrated cards of the home (memory/log/cards): where the Director's gestures on such a card are written."""
        return self._journal

    def contexts(self) -> list[Context]:
        """The production contexts declared by `$INSTANCE_DIR/contexts/*.json` (file name order). A file that is not
        usable is ignored and said once through `warn`; no folder: none."""
        root = self._instance_dir() / "contexts"
        try:
            files = sorted(p for p in root.iterdir() if p.suffix == ".json" and p.is_file())
        except OSError:
            return []
        out: list[Context] = []
        for p in files:
            try:
                ctx = self._context_of(p, json.loads(p.read_text(encoding="utf-8")))
            except (OSError, ValueError) as e:
                self._once(f"{p}:read", "context-ignored", file=p.name, why=f"illisible ({type(e).__name__})")
                continue
            if ctx and all(ctx.id != x.id for x in out):
                out.append(ctx)
        return out

    def read_context(self, context: str) -> ContextRead:
        """What GitHub says of a declared context now (read only), for each of its repositories: its open issues (framing,
        unless the context says `board.issues: false`: they enter by the intake), its open PRs to the delivery base
        (landing, else review), the merged and closed ones of the last 14 days (delivered, rejected); with `board.prs_of`,
        only the PRs that login authored or is assigned; with `board.prs: false`, none is a card (they are still kept, below). A step the context's workflow lacks gets nothing. The PRs are
        kept: a native card of the context takes its step from its PR (board). No repository: nothing and no call.
        GithubError (gh missing, offline…) goes up as FlowRefused("unavailable")."""
        ctx = next((c for c in self.contexts() if c.id == context), None)
        if ctx is None:
            raise FlowRefused("invalid", "contexte inconnu", "context")
        if not ctx.repos:
            return ContextRead((), ())
        steps = {s.id for s in ctx.steps}
        since = (self._clock().astimezone(timezone.utc) - timedelta(days=WINDOW_DAYS)).strftime("%Y-%m-%d")
        out: list[ExternalCard] = []
        prs: list[Pr] = []

        def add(repo: str, step: str, rows, stamp: str, pr: bool) -> None:
            if step not in steps:
                return
            for r in rows or []:
                if not isinstance(r, dict):
                    continue
                at, n, title = moment.z_of(r.get(stamp)), r.get("number"), r.get("title")
                if not at or not isinstance(n, int) or isinstance(n, bool):
                    continue
                if pr and ctx.mine and not _involves(r, ctx.mine):
                    continue
                task = _gh_task(ctx, repo, n)
                if isinstance(title, str) and (ctx.prs or not pr):
                    url = r.get("url") if isinstance(r.get("url"), str) and r["url"].startswith("https://") else None
                    out.append(ExternalCard(n, title.strip()[:200] or f"#{n}", step, at, url, pr, repo, task))
                # The branch of a PR ties to it the native card it made; the target step must be in the workflow.
                if pr and PR_STEP[step] in steps and isinstance(r.get("headRefName"), str):
                    prs.append(Pr(task, r["headRefName"], PR_STEP[step], at, r.get("url")))

        try:
            for repo in ctx.repos:
                gh = self._github(repo)
                if ctx.issues:
                    issues = [{**r, "url": r.get("html_url"), "createdAt": r.get("created_at")}
                              for r in (gh.api(f"repos/{repo}/issues?state=open&per_page={MAX_CARDS}") or []) if isinstance(r, dict) and "pull_request" not in r]
                    add(repo, "framing", issues, "createdAt", False)
                base = ctx.pr_target
                f = "number,title,url,headRefName," + ("author,assignees," if ctx.mine else "")
                limit = 100 if ctx.mine else MAX_CARDS   # filtered after the read: read wider
                add(repo, "landing" if "landing" in steps else "review", gh.prs(base=base, state="open", fields=f + "createdAt", limit=limit), "createdAt", True)
                for state, step, stamp in (("merged", "delivered", "mergedAt"), ("closed", "rejected", "closedAt")):
                    rows = [r for r in gh.prs(base=base, state=state, fields=f + stamp, limit=limit) or []
                            if isinstance(r, dict) and str(r.get(stamp) or "")[:10] >= since]
                    add(repo, step, rows, stamp, True)
        except GithubError as e:
            raise FlowRefused("unavailable", f"{type(e).__name__}: {e}"[:160]) from e
        seen: set[str] = set()
        uniq = [c for c in out if not (c.task in seen or seen.add(c.task))]   # one card per task, the first read
        with self._lock:
            self._prs[ctx.id] = tuple(prs)
        return ContextRead(tuple(sorted(uniq, key=lambda c: c.since, reverse=True)[:MAX_CARDS]), tuple(prs))

    @property
    def intakes(self) -> "ContextIntakes":
        """The intakes of the declared contexts (ContextIntakes): what each offers now, and the Go that makes an item an idea."""
        return ContextIntakes(self, self._github)

    @property
    def modes(self) -> "BoardModes":
        """The boards' modes (BoardModes): where a Go starts its session, read and set from the board's header."""
        return BoardModes(self)

    # ---------------------------------------------------------------- writing

    def decide(self, card_id: str, verdict: str, note: str = "", where: str | None = None) -> str:
        """The Director's answer to a card: `verdict` go, later, reframe or close (a Go on an « À valider » card
        validates it; a reframe there refuses it with the note). An orchestrated card takes it as an `answer` line of its journal
        (from director; the engine delivers it to its session, `where` cloud refused) and the tick is woken: no message at all,
        and the id returned is `card-<id>@<instant>`. Writes a message in bridge/inbox for the governor
        (AIOps for a reframe) in the card's conversation, and returns its id; a validation writes
        runtime/land.valid/improve-<id> and the event improve.validated instead, and returns the branch's slug.
        A Go on a card of the Guildery's own board says where its session starts (`where: local|cloud` in the message,
        and a line of its body): `where`, one of the board mode's choices, or its default when None.
        FlowRefused when the card is unknown, already decided, delivered or closed, the note missing, `where` not
        allowed (on another verdict, or by the board's mode), or improvement paused (later and close stay allowed)."""
        note = _clean(note, 3000)
        try:
            v = Verdict(_one_line(verdict, 20))
        except ValueError:
            raise FlowRefused("invalid", "réponse inconnue", "verdict") from None
        if where is not None and v is not Verdict.GO:
            raise FlowRefused("invalid", "« où » ne va qu'avec un Go", "where")
        with self._lock:
            found = next(((c, f) for c, f in self._cards() if c.id == card_id), None) if len(card_id) <= ID_MAX else None
            if found is None:
                raise FlowRefused("invalid", "amélioration introuvable", "task")
            card, facts = found
            to = stg.next(facts, v, note)
            if isinstance(to, stg.Refused):
                # Only a missing note is « invalid »: the v1 console answers every other refusal (no pair, no branch…) as a conflict.
                needs_note = "note est requise" in to.reason
                raise FlowRefused("invalid" if needs_note else "conflict",
                                  self._off_msg() if facts.paused and to.reason.startswith("auto-amélioration en pause") else to.reason,
                                  "note" if needs_note else None)
            if facts.scope and v is not Verdict.LATER:
                if where is not None:
                    raise FlowRefused("invalid", "« où » ne vaut que pour le Go d'une carte du board Auto-amélioration", "where")
                try:
                    return self._post_scope(card, v, note)
                except OSError as e:
                    raise FlowRefused("unavailable", f"écriture impossible dans l'état de Guildery : {e.strerror or e}") from e
            answer = stg.v1_answer(facts, v)
            if facts.mode == "orchestrated":   # its journal is the truth: the answer is written there, never to bridge/inbox
                return self._answer(card, facts, answer, note, where)
            if where is not None and (answer != "go" or card["context"]):
                raise FlowRefused("invalid", "« où » ne vaut que pour le Go d'une carte du board Auto-amélioration", "where")
            if answer == "go" and not card["context"]:
                mode = self.modes.get("self")
                where = where or mode.default
                if where not in mode.choices:
                    raise FlowRefused("invalid", f"le board est en mode {_MODE_SAID[mode.mode]} : pas de Go {where}", "where")
            try:
                if answer == "validate":
                    return self._validate(card, note)
                return self._post(card, answer, note, where)
            except OSError as e:
                raise FlowRefused("unavailable", f"écriture impossible dans l'état de Guildery : {e.strerror or e}") from e

    def idea(self, text: str, context: str = "", mode: str | None = None, screen: str = "", *, source: str = "", parent: str = "") -> str:
        """Drop an idea on the board: AIOps frames it in its own conversation (proposal-<id>), then it waits for the
        Director's verdict. `context`: "" (the Guildery) or a production context id (the card then belongs to that
        product). Returns the idea's id (<Paris day>-d<n>). FlowRefused: empty text, an invalid context, improvement
        paused, or the same idea dropped less than 5 minutes ago (a double click, a stale tab). With the Guildery's board in
        card_mode orchestrated (absent: orchestrated if the prompt is installed), an idea without context is not sent to AIOps: it arms a card (`armed` in its journal) and
        wakes the tick, which starts the card's session. `mode` (None: the board's card_mode; "classic" or "orchestrated": the
        idea's own choice, which wins over the board's; orchestrated needs no context, or a wired one, whose card mode is its own
        BoardModes.get(context).cards, classic by default and for an unwired context): anything else is invalid.
        `screen` (orchestrated only): the page the Director was on, carried by the `armed` line as context for the framer; invalid if it breaks card_log's rule.
        `source`: who proposed it when not the Director ("" or one of card_log.SOURCES, the Board Master), written on the armed line: only on the
        orchestrated path, with no context; `screen` and `source` are refused on a wired context's card. `parent`: the id of the mother card this idea is split from (a child card, always orchestrated, no
        context or classic mode): refused (conflict) when the mother cannot split (card_log.refusal); the mother's journal then lists the child."""
        if mode not in (None, "classic", "orchestrated"):
            raise FlowRefused("invalid", "mode : classic ou orchestrated", "mode")
        if source and source not in SOURCES:
            raise FlowRefused("invalid", f"source : {' ou '.join(SOURCES)}", "source")
        board = self.modes.get(context) if context and context != "self" else None   # a wired context's board mode; None: the Guildery's own or not wired
        if mode == "orchestrated" and context and board is None:
            raise FlowRefused("invalid", "orchestrée : Auto-amélioration ou un contexte câblé seulement", "mode")
        if parent and (context or mode == "classic"):
            raise FlowRefused("invalid", "une sous-carte : orchestrée, Auto-amélioration seulement", "parent")
        wanted = _clean(text, IDEA_MAX)
        if not wanted:
            raise FlowRefused("invalid", "idée vide", "description")
        if context and (context == "self" or not re.fullmatch(r"[a-z0-9][a-z0-9-]{0,39}", context)):
            raise FlowRefused("invalid", "contexte invalide", "context")
        if self._paused():
            raise FlowRefused("conflict", self._off_msg())
        with self._lock:
            msgs, now = self._messages(), self._clock()
            for m in msgs:   # the v1 lets the same idea be dropped twice: refused here
                at = moment.parse(m.at)
                if m.inbound and m.idea and m.body.split(IDEA_TAIL)[0].strip() == wanted and at and (now - at).total_seconds() < self.DUPLICATE_S:
                    raise FlowRefused("conflict", f"idée déjà déposée à l'instant ({m.idea}) : elle est en cours de cadrage")
            journals = self._journal.journals()
            for cid, j in journals.items():
                if j.idea == wanted and j.armed_at and 0 <= (now - j.armed_at).total_seconds() < self.DUPLICATE_S:
                    raise FlowRefused("conflict", f"idée déjà déposée à l'instant ({cid}) : elle est en cours de cadrage")
            if parent and (why := refusal(journals.get(parent, Journal()), "split")):
                raise FlowRefused("conflict", f"{parent} : {why}")
            pid = self._next_idea_id(msgs, set(journals))
            try:
                if parent or ((mode or (board or self.modes.get("self")).cards) == "orchestrated" and (board or not context)):
                    if context and (screen or source):
                        raise FlowRefused("invalid", "une carte de produit : ni page ni source", "screen" if screen else "source")
                    self._arm(pid, wanted, screen, source, context, parent)
                elif source:
                    raise FlowRefused("invalid", "une source : carte orchestrée d'Auto-amélioration seulement", "source")
                else:
                    self._send_idea(pid, wanted, context)
            except OSError as e:
                raise FlowRefused("unavailable", f"écriture impossible dans l'état de Guildery : {e.strerror or e}") from e
        return pid

    DUPLICATE_S = 300

    def _arm(self, pid: str, wanted: str, screen: str = "", source: str = "", context: str = "", parent: str = "") -> str:
        """Arm the orchestrated card `pid` on idea `wanted` (`source`: who proposed it, when not the Director; `context`: the wired
        production context it belongs to, "" for the Guildery; `parent`: the mother card, which then lists `pid` as its child): its
        journal's first line, then the tick is woken to start its session."""
        try:
            self._journal.record(pid, "armed", "engine", mode="orchestrated", idea=wanted, context=context,
                                 **({"screen": screen} if screen else {}), **({"source": source} if source else {}),
                                 **({"parent": parent} if parent else {}))
            if parent:
                self._journal.record(parent, "child", "engine", id=pid)
        except CardRefused as e:
            raise FlowRefused({4: "unavailable", 3: "conflict"}.get(e.code, "invalid"), str(e)) from e
        self._wake()
        return pid

    def _send_idea(self, pid: str, wanted: str, context: str, lead: str = "") -> str:
        """The request to AIOps to frame idea `pid` in its conversation (a first send, or a re-send: the same thread)."""
        meta: dict[str, Any] = {"to": "ops", "channel": "console"}
        where = ""
        if context:
            meta["card_context"] = context
            where = (f"\n\nCette idée vise le produit du contexte « {context} » (`contexts/{context}.json` de l'instance), "
                     f"pas le Guildery : cadre-la pour ce produit et écris `\"context\": \"{context}\"` dans la proposition.")
        body = (f"{lead}{wanted}{IDEA_TAIL} ({pid}). Cadre-la (charte AIOps § Frame an idea) : si elle n'est pas claire, "
                f"pose-moi tes questions ici ; sinon écris `memory/log/proposals/{pid}.json` et dis-moi en trois "
                "lignes ce que tu proposes." + where)
        return self._write_inbox(meta | {"thread": f"proposal-{pid}", "idea": pid}, body)

    def advance(self, card_id: str, *, auto: bool = False) -> str:
        """The Director wants this card to move (« play »; `auto`: the tick says so for a stalled idea). Idea not framed and nobody framing it: re-sent to AIOps. Go given,
        no session on it (a failed run, a branch held): the maestro is told in the card's unblock thread. Returns the
        message id; each restart is an incident.card event (_incident). FlowRefused when the card is unknown, paused, or has
        nothing to advance (waits for his verdict, a session runs, queued for the pool, a production-context card, over)."""
        with self._lock:
            found = next(((c, f) for c, f in self._cards() if c.id == card_id), None) if len(card_id) <= ID_MAX else None
            if found is None:
                raise FlowRefused("invalid", "amélioration introuvable", "task")
            card, facts = found
            if facts.paused:
                raise FlowRefused("conflict", self._off_msg())
            st = stg.stage_of(facts)
            if facts.mode == "orchestrated":   # its session is the engine's: ask the tick to resume it, never the maestro
                return self._resume(card, facts, st, auto)
            try:
                if st is Stage.DROPPED:
                    if self._framing_runs(card_id):
                        raise FlowRefused("conflict", "AIOps cadre déjà cette idée : une session y travaille")
                    mid = self._send_idea(card_id, card["idea"], card["context"], lead=f"(Relancée par {'le tick' if auto else 'le Directeur'} : aucune session de cadrage n'a abouti.)\n\n")
                    stall = card.get("framing_stall")
                    self._incident(card, (stall or {}).get("since") or card.get("dropped_at") or card["since"], auto, "idea re-sent to AIOps", mid,
                                   **({"tries": stall["tries"] + 1} if stall else {}))
                    return mid
                ctx = card["context"]
                # A production-context card is nudged only while no session ever ran for it (a done run waits for its PR, a running one works).
                if st is Stage.GO_SENT and not facts.queued and (not ctx or facts.run is None or facts.run.status not in ("running", "done")):
                    if ctx and self._switches.on("NO_BUILD"):
                        raise FlowRefused("conflict", "l'orchestre est à l'arrêt (operating/NO_BUILD) : relance-le d'abord, aucun chantier ne démarre sinon")
                    lead = f"{GO_AUTO_LEAD}le Go date de plus de {GO_GRACE_S // 60} min et aucune session n'y travaille.) " if auto else ""
                    where = f" (contexte « {ctx} » : relance son build)" if ctx else ""
                    mid = self._write_inbox({"to": "governor", "channel": "console", "thread": f"unblock-card-proposal-{card_id}"},
                                            f"[Débloquer · {card_id}] {lead}Je veux que cette carte{where} avance : elle a son Go et aucune session n'y travaille. "
                                            "Regarde ce qui la retient et relance-la, ou dis-moi le geste qui est à moi.")
                    since = max(filter(None, (facts.answer_at, facts.run and facts.run.ended_at)), default=None)   # its last move
                    self._incident(card, since.isoformat(timespec="seconds") if since else None, auto, "maestro told", mid)
                    return mid
            except OSError as e:
                raise FlowRefused("unavailable", f"écriture impossible dans l'état de Guildery : {e.strerror or e}") from e
            raise FlowRefused("conflict", {
                Stage.FRAMED: "elle attend ton verdict", Stage.VALIDATE: "elle attend ton verdict",
                Stage.BUILDING: "une session y travaille déjà", Stage.GO_SENT: "elle est dans la file d'attente du pool, ou sa session a déjà tourné et attend sa PR : rien à relancer ici",
            }.get(st, "elle n'a plus rien à avancer"))

    def _resume(self, card: Card, facts: CardFacts, st: Stage, auto: bool) -> str:
        """« Relancer » on an orchestrated card: runtime/cards/<id>.retry, JSON {at, by, run} (the tick's chore zeroes its tries and
        resumes the session card-<id>, a stopped last run too when `run` names it), one line of the action ledger
        runtime/supervision/actions.jsonl {at, by, verb: retry, card, run} and a wake. No v1 incident (SUP-2): the gesture is a
        remedy of the card's episode, whose incident the tick writes when it closes (outcome director-acted). Refused while its
        session runs, while it waits for the Director, once ready, delivered, closed or put off. Returns `card-<id>`."""
        why = ("elle est livrée ou fermée : rien à relancer" if st in (Stage.LANDED, Stage.CLOSED)
               else "elle attend ton verdict" if facts.awaiting
               else "sa session tourne déjà" if facts.orchestrator is not None and facts.orchestrator.status == "running"
               else "elle est prête : le tick la lande" if facts.ready
               else "elle est remise à plus tard" if facts.answer == "later" else "")
        if why:
            raise FlowRefused("conflict", why)
        role = f"card-{card.id}"
        o = facts.orchestrator
        by, now = ("tick" if auto else "director"), self._clock()
        try:
            self._store.write(f"runtime/cards/{card.id}.retry", {"at": now.isoformat(timespec="seconds"), "by": by, "run": o.id if o else None})
        except OSError as e:
            raise FlowRefused("unavailable", f"écriture impossible dans l'état de Guildery : {e.strerror or e}") from e
        try:
            self._store.append(episodes.ACTIONS, episodes.action(now, by, "retry", card.id, run=o.id if o else None))
        except OSError as e:   # the ledger is the incident's remedy: a line lost never undoes the retry already asked
            self._warn("supervision action not written", card=card.id, error=str(e.strerror or e))
        self._wake()
        return role

    def _incident(self, card: Card, since: str | None, auto: bool, unblocked: str, mid: str, **extra: Any) -> None:
        """The event incident.card of a stalled card set moving again (proposal 2026-11-03-d14): the card, its step, how long it
        waited (`wait_s` from `since`, its last move), who restarted it (`by`: tick or director) and how (`unblocked`), the message
        written. The weekly retro reads incident.*; an event that cannot be written never undoes the message already sent."""
        at = moment.parse(since) if since else None
        wait = max(0, int((self._clock() - at).total_seconds())) if at else None
        try:
            self._store.log("incident.card", card=card.id, step=card.step, since=since, wait_s=wait, by="tick" if auto else "director",
                            unblocked=unblocked, message=mid, **extra)
        except (OSError, TypeError, ValueError) as e:
            self._warn("incident.card not written", card=card.id, error=str(getattr(e, "strerror", None) or e))

    def landings(self, card_id: str | None = None) -> dict[str, list[dict]]:
        """The land.* events of bin/land (land.ok, land.refused, land.held, land.approved), oldest first, by branch
        slug (improve-<id of the card>): all of them, or the card's alone. Rien n'est deviné: an event is as written."""
        out: dict[str, list[dict]] = {}
        for f in sorted((self._home / "memory/log/events").glob("*.jsonl")):
            try:
                st = f.stat()
            except OSError:
                continue
            key = (st.st_mtime_ns, st.st_size)
            hit = self._events.get(f)
            if not hit or hit[0] != key:
                self._events[f] = hit = (key, self._scan(f))
            for slug, evs in hit[1].items():
                out.setdefault(slug, []).extend(evs)
        epoch = datetime.min.replace(tzinfo=timezone.utc)
        for evs in out.values():
            evs.sort(key=lambda e: moment.parse(e["ts"]) or epoch)
        if card_id is not None:
            slug = f"improve-{card_id}"
            return {slug: out.get(slug, [])}
        return out

    # ------------------------------------------------------------- the board

    def _cards(self) -> list[tuple[Card, CardFacts]]:
        now = self._clock()
        msgs, sess = self._messages(), self._sessions()
        answers, ideas = {}, {}
        for m in msgs:   # oldest first: his latest answer counts
            if m.who == "director" and m.proposal:
                answers[m.proposal] = {"answer": m.answer, "at": m.at, "handled": m.handled, "note": m.body}
            if m.inbound and m.idea:   # his, or relayed by the maestro or a department
                ideas.setdefault(m.idea, {"text": m.body.split(IDEA_TAIL)[0].strip(), "at": m.at, "from": m.sender or "director",
                                          "screen_context": m.screen_context, "screen_context_drawer": m.screen_context_drawer,
                                          "card_context": m.card_context})
        last, tries, nudges = {}, {}, {}   # the latest message of each thread; how many times each idea was sent to AIOps; the tick's nudges of the maestro, by card
        for m in msgs:
            last[m.thread] = m
            if m.inbound and m.thread.startswith("unblock-card-proposal-") and GO_AUTO_LEAD in m.body:
                nudges[m.thread.removeprefix("unblock-card-proposal-")] = nudges.get(m.thread.removeprefix("unblock-card-proposal-"), 0) + 1
            if m.inbound and m.idea:
                tries[m.idea] = tries.get(m.idea, 0) + 1
        dept_ids = {d.get("id") for d in self._roster() if isinstance(d, dict)}
        framed = {}
        for f in (self._home / "memory/log/proposals").glob("*.json"):
            try:
                mtime = f.stat().st_mtime
            except OSError:
                continue
            doc = self._store.read(f)
            if not isinstance(doc, dict):
                continue
            week = str(doc.get("week_ending") or doc.get("framed_at") or f.stem)[:10]
            for p in doc.get("proposals") or []:
                if isinstance(p, dict) and p.get("id"):
                    framed[str(p["id"])] = p | {"source": doc.get("source") or "retro", "week": week, "framed_at": moment.paris_epoch(mtime)}
        runs, builds, orchs = {}, {}, {}
        for s in sess:   # newest first: the latest run of each
            if (m := re.match(r"improve-(.+)$", s.get("role") or "")):
                runs.setdefault(m[1], s)
            if (m := re.match(r"card-(.+)$", s.get("role") or "")):   # an orchestrated card's orchestrator
                orchs.setdefault(m[1], s)
            if (m := re.match(r"build-(\d+)$", s.get("role") or "")):   # a context card's builder: bin/build, by its issue
                builds.setdefault(int(m[1]), s)
        themes, assign = self._themes()
        theme_ids = {t["id"] for t in themes}
        module_ids = {m["id"] for m in self._modules()}
        lands = {slug: [e for e in evs if e["kind"] == "land.ok"][-1] for slug, evs in self.landings().items() if any(e["kind"] == "land.ok" for e in evs)}
        paused = self._paused()
        ctxs = {c.id: c for c in self.contexts()}
        journals = {k: j for k, j in self._journal.journals().items() if j.mode == "orchestrated"}   # the cards run through their journal
        def landed_ts(cid: str, j: Journal) -> str | None:   # an orchestrated card's land.ok: improve-<id>'s, after its build
            t = moment.parse((lands.get(f"improve-{cid}") or {}).get("ts"))
            return lands[f"improve-{cid}"]["ts"] if t and j.built_at and t >= j.built_at else None

        out: list[tuple[Card, CardFacts]] = []
        for pid in framed.keys() | ideas.keys() | journals.keys():
            p, idea, a, run = framed.get(pid) or {}, ideas.get(pid), answers.get(pid), runs.get(pid)
            j = journals.get(pid)
            if j:   # its idea, its context, its Go and its run come from the journal: the inbox's words about it are not read
                idea = {"text": j.idea, "at": moment.paris_epoch(j.armed_at.timestamp()), "from": "director", "screen_context": "",
                        "screen_context_drawer": "", "card_context": j.context}
                a = {"answer": j.verdict, "at": moment.paris_epoch(j.verdict_at.timestamp()), "handled": True, "note": ""} if j.verdict else None
                run = orchs.get(pid)
            # The production context the card belongs to: the idea's, else its framing's; "" = the Guildery itself.
            ctx = (idea or {}).get("card_context") or (p.get("context") if isinstance(p.get("context"), str) else "") or ""
            if ctx and not run and type(p.get("issue")) is int:
                run = builds.get(p["issue"])
            ans = (a or {}).get("answer")
            a_at = moment.parse((a or {}).get("at"))
            if run and ans == "go" and (a_at or now) > (moment.parse(run["started_at"]) or now) and not j:
                run = None   # a new Go since that run: the governor applies it again
            # A context card's builder that ended on AWAITING-VERDICT, with no verdict of the Director on its scope since: the scope waits.
            scope = None
            if ctx and run and run.get("status") == "done" and (run.get("result") or "").startswith(SCOPE_MARK):
                ended = moment.parse(run.get("ended_at"))
                given = max((m.mtime for m in msgs if m.scope and m.thread == f"proposal-{pid}"), default=0)
                if ended and given < ended.timestamp():
                    scope = {"session": run["id"], "at": run["ended_at"], "text": run["result"]}
            files = [str(x) for x in p.get("files") or [] if isinstance(x, str)]
            since = idea["at"] if idea else p.get("week", "")[:10] + "T23:59:00"
            queued = (self._home / "runtime/improve-queue" / pid).is_file()
            status = run["status"] if run else None
            # What only a finished, not yet landed improve run of the Guildery needs: its landing, its ux gate.
            landed_at = None
            ux = UxFacts()
            if j:   # landed: bin/land's land.ok of improve-<id> after the build; « à valider » looks at the proof of a ux card
                landed_at = landed_ts(pid, j)
                if j.children and j.validated:   # a mother card: the Director's validation delivers it
                    landed_at = moment.paris_epoch(j.last_at.timestamp())
                if p.get("kind") == "ux" and j.validating:
                    ux = self._ux_facts(pid)
            elif status == "done" and not ctx and ans != "close" and not queued:
                landed_at = self._landed_at(pid, run, files, lands)
                if not landed_at and p.get("kind") == "ux":
                    ux = self._ux_facts(pid)
            seen = RunFacts(status, moment.parse(run.get("started_at")), moment.parse(run.get("ended_at")), str(run.get("id") or "")) if run else None
            facts = CardFacts(
                id=pid, now=now, context=ctx, framed=bool(p), kind=str(p.get("kind") or ""), source=str(p.get("source") or ""),
                framed_week_end=moment.parse(p["week"] + "T23:59:00") if p else None, answer=ans or None, answer_at=a_at,
                run=None if j else seen, queued=queued, landed=bool(landed_at), ux=ux, paused=paused, scope=scope is not None,
                **({"mode": "orchestrated", "awaiting": j.awaiting, "validating": j.validating, "ready": j.ready, "orchestrator": seen, "children": len(j.children),
                      "children_done": sum(c in journals and (journals[c].verdict == "close" or bool(landed_ts(c, journals[c]))) for c in j.children)} if j else {}))
            st = stg.stage_of(facts)
            # An idea whose latest message in its thread is still the Director's, or the maestro's « I could not reach AIOps »
            # (AIOps has not answered, not even to ask him something), with no session of AIOps on it: stalled. `tries`: the sends beyond the first.
            m = last.get(f"proposal-{pid}")
            stall = {"since": m.at, "tries": tries.get(pid, 1) - 1} if st is Stage.DROPPED and not j and m and (m.inbound or m.sender == "governor") \
                and now.timestamp() - m.mtime >= FRAMING_GRACE_S and not self._framing_runs(pid, sess) else None
            why, who, done_at = self._orch_why(st, facts, j) if j else self._why(st, facts, run, a, p, landed_at)
            if j and st is Stage.LANDED:
                done_at = landed_at
            report = next((f for f in files if REPORT_RE.fullmatch(f)), None)
            if st in (Stage.LANDED, Stage.CLOSED) and not (st is Stage.LANDED and report) \
                    and (moment.parse(done_at) or now) < now - timedelta(days=BOARD_KEEP_DAYS):
                continue
            text, source = (idea or {}).get("text", ""), (j.source if j and j.source else None) or p.get("source") or "director"
            orig = p.get("origin") if isinstance(p.get("origin"), str) else ""
            origin = "instance" if source == "instance" else "auto" if source in ("retro", "production", "ux", "boardmaster") \
                else orig if orig in dept_ids else idea["from"] if idea and idea["from"] != "director" else "director"
            if scope:
                why, who = "périmètre à valider : le builder attend ton verdict avant de coder", "director"
            data = {"id": pid, "stage": "building" if st in (Stage.GO_SENT, Stage.BUILDING) else st.value, "why": why, "who": who,
                    "done_at": done_at, "context": ctx, "source": source, "origin": origin, "kind": p.get("kind") or "process",
                    **({"mode": "orchestrated"} if j else {}),
                    "title": p.get("title") or re.sub(r"[*#>_`]", "", text).strip().split("\n")[0][:90] or pid,
                    "idea": text, "dropped_at": idea and idea["at"], "week": p.get("week") or since[:10],
                    "screen_context": (idea or {}).get("screen_context", ""),
                    "screen_context_drawer": (idea or {}).get("screen_context_drawer", ""),
                    "framed_at": p.get("framed_at"), "since": since, "framing_stall": stall,
                    "age_h": int((now - (moment.parse(since) or now)).total_seconds() // 3600),
                    **{k: p.get(k) for k in ("problem", "evidence", "change", "files", "expected_effect", "size", "risk")},
                    "reply": a, "report": report, **self._proof(pid, p.get("proof"), lands),
                    **({"pairs": ux.pairs} if st is Stage.VALIDATE else {}),
                    **({"series": p["series"].strip()[:40]} if isinstance(p.get("series"), str) and p["series"].strip() else {}),
                    "theme": p["theme"] if isinstance(p.get("theme"), str) and p["theme"] in theme_ids else assign.get(pid, ""),
                    **_scope(p.get("scope"), module_ids),
                    "run": run and {k: run.get(k) for k in ("id", "status", "started_at", "ended_at", "cost_usd")},
                    **self._instance_pr(p.get("pr"))}
            c = ctxs.get(ctx)
            # With a tag, only `<card>-<tag>-…` heads are this card's (the Guildery's own branches carry the same card ids in the same checkout).
            pr_facts = tuple(PrFacts(r.head, _PR_STATE[r.step], moment.parse(r.at) or now) for r in self._prs.get(ctx, ())
                             if not (c and c.tag) or r.head.startswith(f"{pid}-{c.tag}-")) if ctx else ()
            full = replace(facts, prs=pr_facts)
            # A production-context card's Go the maestro never started (no session, not queued, no PR; the Guildery's own cards have « play »): quiet for GO_GRACE_S in the card's threads, it is stalled.
            quiet = max([x.mtime for x in (last.get(f"proposal-{pid}"), last.get(f"unblock-card-proposal-{pid}")) if x] + [a_at.timestamp() if a_at else 0])
            go_stall = {"since": a_at.isoformat(timespec="seconds"), "tries": nudges.get(pid, 0)} if ctx and a_at and ans == "go" and not run and not queued and not j \
                and not paused and not pr_facts and stg.stage_of(full) is Stage.GO_SENT and now.timestamp() - quiet >= GO_GRACE_S else None
            data["go_stall"] = go_stall
            data["scope_wait"] = scope
            out.append((Card(data, self._step_id(stg.stage_of(full), c), frozenset(v.value for v in stg.allowed_verdicts(full))), facts))
        out.sort(key=lambda cf: cf[0]["done_at"] or cf[0]["since"] or "", reverse=True)
        return out

    @staticmethod
    def _step_id(stage: Stage, ctx: Context | None) -> str:
        try:
            return stg.step_of(stage, ctx.steps if ctx else stg.SELF_WORKFLOW).id
        except ValueError:
            return stg.step_of(stage).id

    @staticmethod
    def _orch_why(st: Stage, f: CardFacts, j: Journal) -> tuple[str, str, str | None]:
        """(why, who, done_at) of an orchestrated card: what its journal and its orchestrator say of its stage."""
        alive = f.orchestrator is not None and f.orchestrator.status == "running"
        if st is Stage.CLOSED:
            return "fermée", "", moment.paris_epoch(j.verdict_at.timestamp()) if j.verdict_at else None
        if st is Stage.LANDED:
            return "livrée", "", None
        if st is Stage.DROPPED:
            if f.awaiting:
                return "question posée", "director", None
            return ("Cadrage : l'orchestrateur la cadre", "guildery", None) if alive else ("cadrage calé : l'orchestrateur ne tourne plus", "governor", None)
        if st is Stage.FRAMED:
            if f.awaiting:
                return "à décider", "director", None
            return ("pas maintenant", "", None) if j.verdict == "later" else ("recadrage demandé à l'orchestrateur", "guildery", None)
        if st is Stage.VALIDATE:
            return ("à valider : les sous-cartes sont livrées ou fermées" if f.children else "à valider : le changement livré, sa preuve"), "director", None
        if st is Stage.BUILDING:
            if f.children:
                return f"méta : {f.children_done}/{f.children} livrées", "", None
            if f.awaiting:
                return "question posée", "director", None
            return "construction : " + j.phase if j.phase else "construction", "guildery", None
        if f.ready:
            return "prête : le tick la lande (bin/land)", "guildery", None
        if f.awaiting:
            return "question posée", "director", None
        if j.validated and not j.blocked:
            return "validée : l'orchestrateur la prépare pour l'atterrissage", "guildery", None
        return "calée : l'orchestrateur ne tourne plus" + (f" ({j.blocked})" if j.blocked else ""), "governor", None

    @staticmethod
    def _why(st: Stage, f: CardFacts, run: dict | None, a: dict | None, p: dict, landed_at: str | None) -> tuple[str, str, str | None]:
        """(why, who, done_at): what the board says of the card's stage."""
        ans = f.answer
        if st is Stage.CLOSED:
            return ("fermée", "", a["at"]) if ans == "close" else ("expirée sans Go", "", p["week"])
        if st is Stage.BUILDING:
            return f"application en cours depuis {(run.get('started_at') or '')[11:16]}", "guildery", None
        if st is Stage.LANDED:
            return "livrée", "", landed_at
        if st is Stage.VALIDATE:
            return "à valider : regarde son avant/après", "director", None
        if st is Stage.GO_SENT:
            status = run["status"] if run else None
            if f.queued:
                return "Go en file : pool plein", "guildery", None
            if status == "done" and f.context:
                return "construction terminée : la PR vers la base n'est pas ouverte", "governor", None
            if status == "done":
                if f.kind == "ux":   # « À valider »'s gate, seen from its other side
                    asked, ended = f.answer_at, f.run.ended_at or f.run.started_at
                    if ans == "refuse" and asked and ended and asked > ended:
                        return "refusée : le maestro la renvoie à sa session avec ta note", "governor", None
                    if not f.ux.proof:
                        return "appliquée, preuve pas encore déposée : le maestro la demande", "governor", None
                    if f.ux.patch and f.ux.validated_patch:
                        return "validée : le tick la lande", "guildery", None
                return "appliquée, pas encore dans main (bin/land) : le maestro vérifie", "governor", None
            if run:
                word = {"failed": "échouée", "lost": "perdue", "stopped": "arrêtée"}.get(status, status)
                return f"application {word} : le maestro reprend", "governor", None
            return "Go " + ("transmis : le maestro la fait appliquer" if a.get("handled") else "en attente du maestro"), "governor", None
        if st is Stage.DROPPED:
            return "AIOps la cadre", "ops", None
        if ans == "reframe" and (f.answer_at or f.now) >= (moment.parse(p["framed_at"]) or f.now):
            return "recadrage demandé à AIOps", "ops", None
        if ans == "later":
            return "pas maintenant", "", None
        return "à décider", "director", None

    # ------------------------------------------------------------ the files

    def _messages(self) -> list[_Msg]:
        """Every conversation message, oldest first: the Director's (inbox) and the Guildery's (outbox). An inbox message
        `from:` a department is the Guildery's; `inbound` marks what waits for a turn until handled."""
        files = []
        inbox, outbox = self._home / "bridge/inbox", self._home / "bridge/outbox"
        boxes = [(inbox, "director", False), (inbox / "processed", "director", True), (outbox, "guildery", False), (outbox / "sent", "guildery", True)]
        boxes += [(d, "director", False) for d in sorted(inbox.glob("to-*"))]
        for d, who, handled in boxes:
            if d.is_dir():
                files += [(p, who, handled) for p in d.glob("*.md")]
        out = []
        for p, who, handled in files:
            try:
                mtime = p.stat().st_mtime
            except OSError:
                continue
            meta, body = self._store.frontmatter(self._store.read(p) or "")
            at = moment.parse(meta["at"]) if meta.get("at") else None
            inbound = who == "director"
            if inbound and meta.get("from", "director") != "director":
                who = "guildery"
            out.append(_Msg(who, inbound, moment.paris_epoch(at.timestamp()) if at else moment.paris_epoch(mtime), mtime, meta.get("idea", ""),
                            meta.get("proposal", ""), meta.get("answer", ""), meta.get("thread", "") or "dept-governor",
                            meta.get("from", ""), meta.get("screen_context", ""), meta.get("screen_context_drawer", ""),
                            meta.get("card_context", ""), body.strip(), handled, meta.get("scope_verdict", "")))
        out.sort(key=lambda m: m.mtime)
        return out

    def _framing_runs(self, pid: str, sess: list[dict] | None = None) -> bool:
        """A session of AIOps is running in the idea's conversation."""
        return any(s.get("thread") == f"proposal-{pid}" and s.get("status") == "running" for s in (self._sessions() if sess is None else sess))

    def _sessions(self) -> list[dict]:
        """bin/guildery's records, newest first (what the board reads of them: id, role, status, times, cost)."""
        rows = []
        for f in (self._home / "runtime/sessions").glob("*.json"):
            s = self._store.read(f)
            if isinstance(s, dict):
                row = {k: s.get(k) for k in ("id", "role", "status", "started_at", "ended_at", "cost_usd", "thread")}
                if isinstance(res := s.get("result"), str) and res.startswith(SCOPE_MARK):   # a builder's scope waits for his verdict
                    row["result"] = res[:SCOPE_MAX]
                rows.append(row)
        rows.sort(key=lambda s: s.get("started_at") or "", reverse=True)
        return rows

    def _scan(self, path: Path) -> dict[str, list[dict]]:
        found: dict[str, list[dict]] = {}
        for line in (self._store.read(path) or "").splitlines():
            if '"land.' not in line:
                continue
            try:
                e = json.loads(line)
            except ValueError:
                continue
            if isinstance(e, dict) and e.get("kind") in LAND_KINDS and isinstance(e.get("slug"), str) and e.get("ts"):
                found.setdefault(e["slug"], []).append(e)
        return found

    def _roster(self) -> list:
        p = self._instance_dir() / "departments/roster.json"
        doc = self._store.read(p if p.is_file() else self._home / "departments/roster.json")
        try:
            return doc["departments"]
        except (TypeError, KeyError):
            return []

    def _instance_dir(self) -> Path:
        return Path(self._settings.get("INSTANCE_DIR") or self._home)

    def _themes(self) -> tuple[list[dict], dict[str, str]]:
        """operating/improvement-themes.json: the themes well formed in their order, and `assign` kept to the listed ids."""
        d = self._store.read("operating/improvement-themes.json")
        if not isinstance(d, dict):
            return [], {}
        themes, seen = [], set()
        for t in d.get("themes") if isinstance(d.get("themes"), list) else []:
            if isinstance(t, dict) and isinstance(t.get("id"), str) and t["id"] and t["id"] not in seen \
                    and isinstance(t.get("label"), str) and t["label"].strip():
                seen.add(t["id"])
                themes.append({"id": t["id"], "label": t["label"].strip(), "scope": t["scope"].strip() if isinstance(t.get("scope"), str) else ""})
        a = d.get("assign") if isinstance(d.get("assign"), dict) else {}
        return themes, {k: v for k, v in a.items() if isinstance(v, str) and v in seen}

    def _modules(self) -> list[dict]:
        """operating/modules.json v1: the modules well formed; [] when absent, not JSON or not v1."""
        d = self._store.read("operating/modules.json")
        if not isinstance(d, dict) or d.get("v") != 1 or not isinstance(d.get("modules"), list):
            return []
        out, seen = [], set()
        for m in d["modules"]:
            if isinstance(m, dict) and isinstance(m.get("id"), str) and re.fullmatch(r"[a-z0-9][a-z0-9-]*", m["id"]) \
                    and m["id"] not in seen and isinstance(m.get("label"), str) and m["label"].strip() \
                    and m.get("owner") in MODULE_OWNERS and isinstance(m.get("files"), list) \
                    and all(isinstance(f, str) for f in m["files"]) and (m.get("switch") is None or isinstance(m["switch"], str)):
                seen.add(m["id"])
                out.append({"id": m["id"]})
        return out

    def _proof(self, pid: str, proof, lands: dict) -> dict:
        """A card's proof: the `proof` it was framed with, what its session delivered in bridge/review (improve-<id>.md and
        improve-<id>-*), the commits and checks of its last land.ok."""
        out = {}
        types = [t for t in proof.get("types") or [] if isinstance(t, str)][:12] if isinstance(proof, dict) else []
        if types:
            out["proof"] = {"types": types, "screens": [s for s in proof.get("screens") or [] if isinstance(s, str)][:12]}
        if re.fullmatch(r"[\w-]+", pid):
            root, files = self._home / "bridge/review", []
            for p in [root / f"improve-{pid}.md", *sorted(root.glob(f"improve-{pid}-*"))]:
                kind = DELIVERABLE_KINDS.get(p.suffix.lower())
                try:
                    if kind and p.is_file():
                        files.append({"path": str(p.relative_to(self._home)), "name": p.name, "kind": kind, "mtime": moment.paris_epoch(p.stat().st_mtime)})
                except OSError:
                    continue
            out["proof_files"] = files
        e = lands.get(f"improve-{pid}")
        if e:
            out["land"] = {"at": e.get("ts"), "commits": [str(c) for c in e.get("commits") or []][:10],
                           "checks": [str(c) for c in e.get("checks") or []][:30]}
        return out

    def _instance_pr(self, n) -> dict:
        """An instance's PR a card reviews (its framing's `pr`): {pr, pr_url, instance}; {} without a positive integer."""
        if type(n) is not int or n <= 0:
            return {}
        repo = self._settings.get("ENGINE_REPO")
        out = {"pr": n, "pr_url": f"https://github.com/{repo}/pull/{n}" if REPO.fullmatch(repo) else ""}
        branch = (self._store.read(f"runtime/instance-prs/{n}") or "").strip()
        name, slash, _ = branch.partition("/")
        if slash and re.fullmatch(r"[a-z0-9_.-]+", name):
            out["instance"] = name
        return out

    # ------------------------------------------------- landing and ux facts

    def _landed_at(self, pid: str, run: dict, files: list[str], lands: dict) -> str | None:
        """When the card's improve run landed: the land.ok of improve-<pid> at or after the run's start. A held, refused or
        abandoned branch has none. Before LAND_OK_SINCE there is no land.ok: the first commit on main touching its files
        since the run started, else the run's end for a card without files."""
        rid = run["id"]
        if rid in self._landed:
            return self._landed[rid]
        since = moment.parse(run.get("started_at"))
        if since and since >= LAND_OK_SINCE:
            ts = (lands.get(f"improve-{pid}") or {}).get("ts")
            t = moment.parse(ts)
            if t and t >= since:
                self._landed[rid] = ts
            return self._landed.get(rid)
        if not files:
            return run.get("ended_at")
        now = self._clock()
        if (last := self._unlanded.get(rid)) and (now - last).total_seconds() < 60:
            return None
        try:
            out = since and self._git.read("log", "--format=%cI", f"--since={run['started_at']}", "--", *files)
        except GitError:
            out = None
        if out and out.strip():
            self._landed[rid] = out.split()[-1]
            return self._landed[rid]
        self._unlanded[rid] = now
        return None

    def _ux_facts(self, pid: str) -> UxFacts:
        proof = (self._home / f"bridge/review/improve-{pid}.md").is_file()
        patch = self._branch_patch(f"improve-{pid}") if proof else ""
        valid = (self._store.read(f"runtime/land.valid/improve-{pid}") or "").strip()
        root = self._home / "bridge/review"
        try:
            pairs = sum((root / (p.name[:-len(f"-avant{p.suffix}")] + f"-apres{p.suffix}")).is_file()
                        for p in root.glob(f"improve-{pid}-*-avant.*") if p.suffix.lower() in DELIVERABLE_KINDS)
        except OSError:
            pairs = 0
        return UxFacts(proof=proof, patch=patch, validated_patch=valid, pairs=pairs)

    def _branch_patch(self, slug: str) -> str:
        """The patch id of improve-<id>'s change, the one bin/tick compares; "" without a branch or a change."""
        try:
            heads = self._git.read("rev-parse", "main", f"refs/heads/{slug}")
        except GitError:
            return ""
        if len(heads.split()) != 2:
            return ""
        hit = self._patches.get(slug)
        if hit and hit[0] == heads:
            return hit[1]
        out = self._git.read("patch-id", f"main...{slug}")
        self._patches[slug] = (heads, out)
        return out

    # -------------------------------------------------------------- writing

    def _validate(self, card: Card, note: str) -> str:
        slug = f"improve-{card.id}"
        patch = self._branch_patch(slug)
        self._store.write(f"runtime/land.valid/{slug}", patch + "\n")
        self._store.log("improve.validated", slug=slug, patch=patch, pairs=card.get("pairs", 0), **({"note": note[:500]} if note else {}))
        return slug

    def _answer(self, card: Card, facts: CardFacts, answer: str, note: str, where: str | None) -> str:
        """The Director's verdict on an orchestrated card, written in its journal (`answer`, from director, the note as `text`) and the
        tick woken to deliver it; on a ux card's validation, runtime/land.valid is written first (the gate bin/land reads). `where`:
        its session runs here, in local: cloud is refused. Returns `card-<id>@<instant>`."""
        if where not in (None, "local"):
            raise FlowRefused("invalid", "carte orchestrée : la session tourne en local", "where")
        try:
            if answer == "validate" and facts.kind == "ux" and not facts.children:
                self._validate(card, note)
            entry = self._journal.record(card.id, "answer", "director", verdict=answer, **({"text": note} if note else {}))
        except CardRefused as e:
            raise FlowRefused({1: "invalid", 2: "invalid", 4: "unavailable"}.get(e.code, "conflict"), str(e)) from e
        except OSError as e:
            raise FlowRefused("unavailable", f"écriture impossible dans l'état de Guildery : {e.strerror or e}") from e
        self._wake()
        return f"card-{card.id}@{entry['at']}"

    def _post(self, card: Card, answer: str, note: str, where: str | None = None) -> str:
        pid = card.id
        origin = {"retro": f"rétro de la semaine du {card['week']}", "ux": f"usage de la console, {card['week']}",
                  "production": f"analyse de production du {card['week']}",
                  "instance": f"PR #{card.get('pr', '?')} d'une instance, revue du {card['week']}"}.get(card["source"], f"ton idée du {card['week']}")
        body = (f"Amélioration {pid} ({origin}) : « {_one_line(card['title'], 200)} »\n\n"
                + _ANSWERS[answer] + (f"\n\n**Où :** {_WHERE_SAID[where]}." if where else "") + (f"\n\nNote : {note}" if note else ""))
        meta = {"proposal": pid, "answer": answer, "thread": f"proposal-{pid}", "channel": "console"}
        if where:
            meta["where"] = where
        if answer == "reframe":
            meta["to"] = "ops"
        return self._write_inbox(meta, body)

    _SCOPE_SAID = {Verdict.GO: ("approved", "**approuvé**. Reprends la session du builder avec `approved`."),
                   Verdict.REFRAME: ("changes", "**à modifier**. Reprends la session du builder avec `changes: <la note ci-dessous>`."),
                   Verdict.CLOSE: ("rejected", "**rejeté** (la carte est fermée). Reprends la session du builder avec `rejected`.")}

    def _post_scope(self, card: Card, v: Verdict, note: str) -> str:
        """The Director's verdict on the scope its builder wrote (`card["scope_wait"]`): a message for the governor, who resumes that
        builder session with `approved`, `changes: <note>` or `rejected` (instance builder prompt, step 3). Not an `answer`:
        a Go here opens no issue and starts no build; only a rejection closes the card (answer close, as any close)."""
        pid, scope = card.id, card["scope_wait"]
        word, said = self._SCOPE_SAID[v]
        body = (f"Périmètre de la carte {pid} (« {_one_line(card['title'], 200)} »), écrit par la session `{scope['session']}` : {said}"
                + (f"\n\nNote : {note}" if note else ""))
        meta = {"scope_verdict": word, "session": scope["session"], "thread": f"proposal-{pid}", "channel": "console"}
        if v is Verdict.CLOSE:
            meta |= {"proposal": pid, "answer": "close"}
        return self._write_inbox(meta, body)

    def _write_inbox(self, meta: dict, body: str) -> str:
        """A message of the Director in bridge/inbox, as the console writes it (bin/tick reads *.md only: it is renamed into
        place whole), then the tick is woken. Returns the message id."""
        now = self._clock().astimezone(timezone.utc)
        stamp = now.strftime("%Y%m%dT%H%M%S")
        mid = f"console-{stamp}-{secrets.token_hex(2)}"
        head = {"from": "director", "via": "console", "to": "governor", "message_id": mid, "at": now.strftime("%Y-%m-%dT%H:%M:%SZ")} | meta
        text = "---\n" + "".join(f"{k}: {v}\n" for k, v in head.items() if v not in (None, "")) + "---\n" + body.strip() + "\n"
        inbox = self._home / "bridge/inbox"
        final, i = inbox / f"{stamp}-director.md", 1
        while final.exists():
            final, i = inbox / f"{stamp}-{i}-director.md", i + 1
        self._store.write(final, text)
        self._wake()
        return mid

    def _next_idea_id(self, msgs: list[_Msg], armed: set[str] = frozenset()) -> str:
        day = self._clock().astimezone(PARIS).date().isoformat()
        taken = {m.idea for m in msgs if m.idea} | set(armed) | {f.stem for f in (self._home / "memory/log/proposals").glob(f"{day}-d*.json")}
        n = 1 + max((int(x[len(day) + 2:]) for x in taken if re.fullmatch(rf"{day}-d\d+", x)), default=0)
        return f"{day}-d{n}"

    def _paused(self) -> bool:
        return self._switches.on("NO_IMPROVE")

    def _off_msg(self) -> str:
        """The refusal while operating/NO_IMPROVE holds: its motif is the file's first line."""
        return self._switches.refusal("NO_IMPROVE")

    # ------------------------------------------------------------- contexts

    def _once(self, key: str, what: str, **fields) -> None:
        with self._lock:
            if key in self._said:
                return
            self._said.add(key)
        self._warn(what, **fields)

    def _context_of(self, path: Path, doc) -> Context | None:
        def bad(why: str):
            self._once(f"{path}:{why}", "context-ignored", file=path.name, why=why)
        if not isinstance(doc, dict):
            return bad("objet attendu")
        cid, label = doc.get("id"), doc.get("label")
        if not isinstance(cid, str) or not CONTEXT_ID.match(cid) or cid == "self":
            return bad("id invalide")
        if not isinstance(label, str) or not label.strip():
            return bad("label manquant")
        wf = doc.get("workflow")
        raw_steps = wf.get("steps") if isinstance(wf, dict) else None
        if not isinstance(raw_steps, list) or not raw_steps:
            return bad("workflow.steps manquant")
        steps: list[stg.Step] = []
        waits: dict[str, str] = {}
        for s in raw_steps:
            if not isinstance(s, dict) or not isinstance(s.get("id"), str) or not STEP_ID.match(s["id"]) or not isinstance(s.get("label"), str) or not s["label"].strip():
                return bad("étape invalide")
            wc = s.get("waitCause")
            if wc is not None and not isinstance(wc, str):
                return bad("waitCause invalide")
            if any(x.id == s["id"] for x in steps):
                return bad("étape en double")
            steps.append(stg.Step(s["id"], s["label"].strip()))
            if wc:
                waits[s["id"]] = wc
        raw = (doc.get("repo") or {}).get("github") if isinstance(doc.get("repo"), dict) else None
        repos = tuple(dict.fromkeys(r for r in (raw if isinstance(raw, list) else [raw]) if isinstance(r, str) and REPO.match(r)))
        target = (doc.get("branches") or {}).get("pr_target") if isinstance(doc.get("branches"), dict) else None
        target = target if isinstance(target, str) and BRANCH.match(target) and not target.startswith("-") else None
        board = doc.get("board") if isinstance(doc.get("board"), dict) else {}
        mine = board.get("prs_of") if isinstance(board.get("prs_of"), str) and LOGIN.match(board["prs_of"]) else None
        return Context(cid, label.strip(), repos[0] if repos else None, target, tuple(steps), waits, self._train(path, target, doc.get("train")),
                       doc["merge"] if isinstance(doc.get("merge"), str) else None, repos, board.get("issues") is not False, mine,
                       board.get("prs") is not False, self._intake(path, doc.get("intake")), doc.get("status") == "wired",
                       tuple(x for x in doc["never"] if isinstance(x, str) and x.strip()) if isinstance(doc.get("never"), list) else (),
                       tag if isinstance(tag := (doc.get("branches") or {}).get("tag") if isinstance(doc.get("branches"), dict) else None, str) and TAG.match(tag) else "")

    def _intake(self, path: Path, raw) -> Intake | None:
        """`intake` of a context file: {project: "<owner>/<number>", assignee, groups: [{id, label, go, statuses: [..], resume?}]} (1 to 4 groups,
        a status in one group only), or without a project {assignee?, groups: [{id, label, go, resume?}]} (one group, no status).
        Absent: None; invalid: None, said once."""
        if raw is None:
            return None
        try:
            project = "project" in raw   # without one: every open issue of the repositories, one group, no status
            owner, num = str(raw["project"]).split("/") if project else (None, None)
            who = raw.get("assignee")
            groups, taken = [], set()
            for g in raw["groups"]:
                assert project or "statuses" not in g
                sts = tuple(str(x).strip() for x in g["statuses"]) if project else ()
                assert STEP_ID.match(g["id"]) and all(sts) and not taken & set(sts) and all(isinstance(g[k], str) and g[k].strip() for k in ("label", "go"))
                taken |= set(sts)
                groups.append(IntakeGroup(g["id"], g["label"].strip()[:40], g["go"].strip()[:40], sts, g.get("resume") is True))
            assert (LOGIN.match(owner) and num.isdigit() and 1 <= len(groups) <= 4) if project else len(groups) == 1
            assert (who is None and not project) or (isinstance(who, str) and LOGIN.match(who))
            assert len({g.id for g in groups}) == len(groups)
            return Intake(owner, int(num) if project else None, who, tuple(groups))
        except (AssertionError, KeyError, TypeError, ValueError, AttributeError):
            self._once(f"{path}:intake", "intake-ignored", file=path.name, why="intake invalide : pas d'entrées")
            return None

    def _train(self, path: Path, target: str | None, raw) -> tuple[dict, ...]:
        """The context's train: `train` of the file, an ordered list of {id, label, kind: work|pr|base|promotion, manual?, reason?};
        absent or invalid (said once), a default train without promotion: work, PR to the base, base."""
        base = target or "base"
        default = ({"id": "work", "label": "Travail", "kind": "work"}, {"id": "pr", "label": f"PR vers {base}", "kind": "pr"},
                   {"id": "base", "label": base, "kind": "base"})
        if raw is None:
            return default
        ok = isinstance(raw, list) and raw
        out: list[dict] = []
        for x in raw if ok else []:
            if not (isinstance(x, dict) and isinstance(x.get("id"), str) and STEP_ID.match(x["id"]) and isinstance(x.get("label"), str) and x["label"].strip()
                    and x.get("kind") in TRAIN_KINDS and all(x["id"] != y["id"] for y in out)):
                ok = False
                break
            out.append({"id": x["id"], "label": x["label"].strip(), "kind": x["kind"], "manual": x.get("manual") is True,
                        "reason": x["reason"].strip()[:300] if isinstance(x.get("reason"), str) and x["reason"].strip() else None})
        if not ok:
            self._once(f"{path}:train", "train-ignored", file=path.name, why="train invalide : train par défaut")
            return default
        return tuple(out)


_MODE_SAID = {"local": "« Local seulement »", "cloud": "« Cloud seulement »", "both": "« Les deux »"}


class BoardModes:
    """The boards' modes (ProposalFlow.modes): where a board's Go starts its session. A first slice: the Guildery's own board
    (`self`), kept in operating/workers.json as the engine reads it, `improve_where` (the default: where a session the Go does
    not place goes, `bin/guildery improve-where`) and `improve_both` (true: a Go may name the other place), and how a new idea
    is run, `card_mode` (`bin/guildery card-mode`: classic, or orchestrated, absent: orchestrated if the prompt is installed: BoardMode.cards). The production
    contexts have no place choice (local only) but a **wired** one has its own card mode, `context_card_mode.<id>` (classic by
    default); a declared-only or unknown context has no mode (None)."""

    def __init__(self, flow: ProposalFlow):
        self._o = flow

    def _wired(self, context: str) -> bool:
        return any(c.id == context and c.wired for c in self._o.contexts())

    def get(self, context: str = "self") -> BoardMode | None:
        """The mode of board `context` ("self" or "": the Guildery's own; a wired context: local only, its own card mode); None
        for any other. A missing file or key reads « Local seulement », as the engine does."""
        if context not in ("self", ""):
            if not self._wired(context):
                return None
            by = self._doc().get("context_card_mode")
            cards = by.get(context) if isinstance(by, dict) else None
            return BoardMode(context, "local", "local", cards if cards in CARD_MODES else "classic")
        doc = self._doc()
        default = "cloud" if doc.get("improve_where") == "cloud" else "local"
        cards = board_mode(doc.get("card_mode"), (self._o._home / ORCHESTRATOR).is_file())
        return BoardMode("self", "both" if doc.get("improve_both") is True else default, default, cards, doc.get("card_focus") is True)

    def set(self, context: str, mode: str, default: str | None = None) -> BoardMode:
        """Board `context`'s mode set: `mode` local or cloud (that place only) or both, with its `default` (local when None);
        every other key of the file kept. Returns the mode in force. FlowRefused: another board, an unknown mode or default, a
        default with a single place that is not that place (invalid), the file unwritable (unavailable)."""
        if context not in ("self", ""):
            raise FlowRefused("invalid", "seul le board Auto-amélioration a un mode pour l'instant", "context")
        if mode not in BOARD_MODES:
            raise FlowRefused("invalid", "mode : local, cloud ou both", "mode")
        if default is not None and (default not in WHERE or (mode != "both" and default != mode)):
            raise FlowRefused("invalid", "défaut : local ou cloud, le lieu même du mode quand il n'y en a qu'un", "default")
        where = mode if mode != "both" else (default or "local")
        with self._o._lock:
            doc = self._doc()
            doc["improve_where"], doc["improve_both"] = where, mode == "both"
            try:
                self._o._store.write(self._o._home / WORKERS, doc)
            except OSError as e:
                raise FlowRefused("unavailable", f"écriture impossible dans l'état de Guildery : {e.strerror or e}") from e
        return self.get("self")

    def set_cards(self, context: str, cards: str) -> BoardMode:
        """Board `context`'s card mode set: `cards` classic or orchestrated (`card_mode` of the file, as `bin/guildery card-mode`
        writes it); every other key kept. A wired context's own is `context_card_mode.<id>`. Returns the mode in force.
        FlowRefused: an unknown board or mode (invalid), a declared context not wired (conflict), orchestrated while the
        orchestrator's prompt is not installed (conflict, the Guildery's board), the file unwritable (unavailable)."""
        if context not in ("self", ""):
            if not any(c.id == context for c in self._o.contexts()):
                raise FlowRefused("invalid", "ce board n'existe pas", "context")
            if not self._wired(context):
                raise FlowRefused("conflict", "ce contexte n'est pas câblé : pas de mode des cartes", "context")
            if cards not in CARD_MODES:
                raise FlowRefused("invalid", "mode des cartes : classic ou orchestrated", "cards")
            with self._o._lock:
                doc = self._doc()
                by = doc.get("context_card_mode")
                doc["context_card_mode"] = {**(by if isinstance(by, dict) else {}), context: cards}
                try:
                    self._o._store.write(self._o._home / WORKERS, doc)
                except OSError as e:
                    raise FlowRefused("unavailable", f"écriture impossible dans l'état de Guildery : {e.strerror or e}") from e
            return self.get(context)
        if cards not in CARD_MODES:
            raise FlowRefused("invalid", "mode des cartes : classic ou orchestrated", "cards")
        if cards == "orchestrated" and not (self._o._home / ORCHESTRATOR).is_file():
            raise FlowRefused("conflict", f"le moteur orchestré n'est pas installé ({ORCHESTRATOR} absent)", "cards")
        with self._o._lock:
            doc = self._doc()
            doc["card_mode"] = cards
            try:
                self._o._store.write(self._o._home / WORKERS, doc)
            except OSError as e:
                raise FlowRefused("unavailable", f"écriture impossible dans l'état de Guildery : {e.strerror or e}") from e
        return self.get("self")

    def set_focus(self, context: str, on: bool) -> BoardMode:
        """Board `context`'s Mode présence set: `on` true or false (`card_focus` of the file); every other key kept. Returns the mode
        in force. FlowRefused: another board or a non-boolean (invalid), the file unwritable (unavailable)."""
        if context not in ("self", ""):
            raise FlowRefused("invalid", "seul le board Auto-amélioration a un mode pour l'instant", "context")
        if not isinstance(on, bool):
            raise FlowRefused("invalid", "mode présence : vrai ou faux", "focus")
        with self._o._lock:
            doc = self._doc()
            doc["card_focus"] = on
            try:
                self._o._store.write(self._o._home / WORKERS, doc)
            except OSError as e:
                raise FlowRefused("unavailable", f"écriture impossible dans l'état de Guildery : {e.strerror or e}") from e
        return self.get("self")

    def _doc(self) -> dict:
        doc = self._o._store.read(self._o._home / WORKERS)
        return doc if isinstance(doc, dict) else {}


class ContextIntakes:
    """The intakes of a flow's contexts (`intake` of a context file, ProposalFlow.intakes): the issues that enter the flow only by
    the Director's Go. `items` reads what a context offers now (read only), `go` makes one an idea of the context."""

    def __init__(self, flow: ProposalFlow, github: Callable[[str], Github]):
        self._o, self._github = flow, github

    def items(self, context: str) -> tuple[IntakeItem, ...]:
        """The intake of a declared context, read on GitHub now (read only): the open issues of its repositories assigned to
        `intake.assignee` on the project `intake.owner`/`intake.number`, each in the group its project status names (an issue
        whose status no group names, or without status, stays out), the newest updated first; `card` is the card a Go already
        made of it. Without a project: every open issue of its repositories (of `intake.assignee` if it names one) but a bot's,
        in its one group, without status (and without the read:project scope). FlowRefused: unknown context or one without
        intake (invalid), GitHub unreadable (unavailable: gh missing, offline, or a token without the read:project scope)."""
        ctx = self._intake_ctx(context)
        it = ctx.intake
        group = {st: g.id for g in it.groups for st in g.statuses} if it.owner else {"": it.groups[0].id}
        q = " ".join(["is:issue is:open", *([f"assignee:{it.assignee}"] if it.assignee else []), *([f"project:{it.project}"] if it.owner else []),
                      *(f"repo:{r}" for r in ctx.repos)])
        query = ("query($q: String!, $after: String) { search(query: $q, type: ISSUE, first: 100, after: $after) { "
                 "pageInfo { hasNextPage endCursor } nodes { ... on Issue { number title url updatedAt repository { nameWithOwner } "
                 "author { __typename login } "
                 + ("projectItems(first: 20) { nodes { project { number owner { ... on Organization { login } ... on User { login } } } "
                    "status: fieldValueByName(name: \"Status\") { ... on ProjectV2ItemFieldSingleSelectValue { name } } } } " if it.owner else "")
                 + "} } } }")
        gh = self._github(ctx.repos[0])
        nodes: list = []
        after: str | None = None
        try:
            for _ in range(INTAKE_PAGES):
                doc = gh.graphql(query, q=q, **({"after": after} if after else {}))
                found = ((doc or {}).get("data") or {}).get("search") if isinstance(doc, dict) else None
                if not isinstance(found, dict):
                    raise GithubError(f"gh api graphql: unreadable answer ({str((doc or {}).get('errors') if isinstance(doc, dict) else doc)[:120]})")
                nodes += [n for n in found.get("nodes") or [] if isinstance(n, dict)]
                page = found.get("pageInfo") or {}
                if not page.get("hasNextPage") or not isinstance(page.get("endCursor"), str):
                    break
                after = page["endCursor"]
        except GithubError as e:
            raise FlowRefused("unavailable", f"{type(e).__name__}: {e}"[:300]) from e
        launched = self._launched(ctx.id)
        own = self._build_issues(ctx)
        out: dict[str, IntakeItem] = {}
        for n in nodes:
            repo, num, title = (n.get("repository") or {}).get("nameWithOwner"), n.get("number"), n.get("title")
            if not isinstance(repo, str) or repo not in ctx.repos or not isinstance(num, int) or isinstance(num, bool) or not isinstance(title, str):
                continue
            if not it.owner and _bot(n.get("author")):   # a project's issues are chosen (assigned): a bot's included
                continue
            status = "" if not it.owner else next((((x.get("status") or {}).get("name")) for x in (n.get("projectItems") or {}).get("nodes") or []
                           if isinstance(x, dict) and (x.get("project") or {}).get("number") == it.number
                           and ((x.get("project") or {}).get("owner") or {}).get("login", "").lower() == it.owner.lower()), None)
            if status not in group:
                continue
            ref = f"{repo}#{num}"
            if ref in own:   # the issue the governor opened for a card of this context: that card's own, never an entry
                continue
            url = n.get("url") if isinstance(n.get("url"), str) and n["url"].startswith("https://") else None
            out[ref] = IntakeItem(ref, repo, num, title.strip()[:200] or f"#{num}", url, status, group[status],
                                  moment.z_of(n.get("updatedAt")) or "", launched.get(ref))
        return tuple(sorted(out.values(), key=lambda i: i.updated, reverse=True))

    def go(self, context: str, ref: str) -> str:
        """The Director's Go on an intake item: the issue becomes an idea of the context (ProposalFlow.idea, the same flow as
        the Guildery's own: AIOps frames it, then the verdict), its text naming the issue and, for a group whose statuses say
        the work has started, asking to take it over rather than start again. Returns the idea's id. FlowRefused: an
        unknown context or one without intake, a ref the intake does not offer now (invalid), an item already launched
        (conflict), GitHub unreadable (unavailable), and whatever idea() refuses (paused, duplicate)."""
        if not isinstance(ref, str) or not INTAKE_REF.match(ref):
            raise FlowRefused("invalid", "entrée invalide : <propriétaire>/<dépôt>#<numéro>", "description")
        ctx = self._intake_ctx(context)
        item = next((i for i in self.items(context) if i.ref == ref), None)
        if item is None:
            raise FlowRefused("invalid", f"{ref} n'est pas une entrée de {ctx.label} (fermée, réassignée ou d'un autre statut ?) : recharge la liste", "description")
        if item.card:
            raise FlowRefused("conflict", f"{ref} est déjà lancée : carte {item.card}")
        g = next(g for g in ctx.intake.groups if g.id == item.group)
        where = f"{item.status} au projet {ctx.intake.project}, " if ctx.intake.owner else ""
        text = (f"{item.title}\n\n{INTAKE_MARK} {ctx.id} : {item.ref} ({where}« {g.label} », Go « {g.go} »)" + (f" · {item.url}" if item.url else "") + "\n\n"
                + ("Ce travail est déjà commencé : récupère-le (l'issue, sa branche et sa PR s'il y en a) plutôt que de repartir de zéro, "
                   "et cadre ce qui reste à faire." if g.resume else
                   "Lis l'issue (gh issue view) et cadre ce travail pour ce produit."))
        return self._o.idea(text, ctx.id)

    def _intake_ctx(self, context: str) -> Context:
        ctx = next((c for c in self._o.contexts() if c.id == context), None)
        if ctx is None:
            raise FlowRefused("invalid", "contexte inconnu", "context")
        if ctx.intake is None or not ctx.repos:
            raise FlowRefused("invalid", f"le contexte {ctx.label} n'a pas d'entrées (intake)", "context")
        return ctx

    def _build_issues(self, ctx: Context) -> set[str]:
        """The refs of the issues the governor opened (or took) for the framed cards of this context: the proposal's `issue`, in the context's repository."""
        out: set[str] = set()
        for f in (self._o._home / "memory/log/proposals").glob("*.json"):
            doc = self._o._store.read(f)
            for p in (doc.get("proposals") or []) if isinstance(doc, dict) else []:
                if isinstance(p, dict) and p.get("context") == ctx.id and type(p.get("issue")) is int:
                    out.add(f"{ctx.repos[0]}#{p['issue']}")
        return out

    def _launched(self, context: str) -> dict[str, str]:
        """The intake items a Go already made a card of: ref -> the idea's id (the first)."""
        mark = re.compile(rf"^{re.escape(INTAKE_MARK)} {re.escape(context)} : (\S+#\d+) ", re.M)
        out: dict[str, str] = {}
        for m in self._o._messages():
            if m.inbound and m.idea and m.card_context == context and (x := mark.search(m.body)):
                out.setdefault(x[1], m.idea)
        return out


# -------------------------------------------------------------------- helpers

def _clean(s, n: int = 4000) -> str:
    return str(s or "").replace("\r", "").strip()[:n]


def _bot(author) -> bool:
    """An issue a bot opened (Renovate's Dependency Dashboard, Dependabot…): GraphQL says Bot, or the login ends in [bot]."""
    return isinstance(author, dict) and (author.get("__typename") == "Bot" or str(author.get("login") or "").endswith("[bot]"))


def _gh_task(ctx: Context, repo: str, n: int) -> str:
    """The card of issue or PR `n` of `repo`: gh-<n>, or gh-<repo>-<n> when the context has several repositories (the same number in two of them)."""
    if len(ctx.repos) <= 1:
        return f"gh-{n}"
    name = re.sub(r"[^a-z0-9-]+", "-", repo.split("/")[-1].lower()).strip("-")[:48] or "repo"
    return f"gh-{name}-{n}"


def _involves(pr: dict, login: str) -> bool:
    """The PR was opened by `login` or is assigned to it."""
    who = (pr.get("author") or {}).get("login") if isinstance(pr.get("author"), dict) else None
    return who == login or any(isinstance(a, dict) and a.get("login") == login for a in pr.get("assignees") or [])


def _one_line(s, n: int = 160) -> str:
    return re.sub(r"\s+", " ", str(s or "")).strip()[:n]


def _scope(s, module_ids: set[str]) -> dict:
    """{"scope": ...} for a framing's `scope` (instance, core, module:<id> of a listed module), {} when not passed on."""
    if s in ("instance", "core"):
        return {"scope": s}
    if isinstance(s, str) and s.startswith("module:"):
        return {"scope": s if s[7:] in module_ids else "instance"}
    return {}
