"""model: the words and the pure rules of the Board brick that are not its cycle's. Nothing here touches a file, a process or the ledger.

The board's ids and look, the posts it gives and the roles of its agents, its issue groups on GitHub, and the checks of what a request
names (`checked_repository`…; the form of a board's id and of a card's word are Card's, read from it: ADR 0065, D1). The words of
its cycles (its states, its card types, their conditions, the facts a card is
judged on, how its activity is weighed) are the module Cycle's; the definition they make up is `definition`'s; the file's grammar and
its reader, `grammar`'s; what the board tells its agents, `prompts`'s."""

from __future__ import annotations

import re
from collections.abc import Sequence
from dataclasses import dataclass
from typing import Literal

from debussy import card
from debussy.card import BOARD_ID as ID
from debussy.card import WORD
from debussy.cycle import Post
from debussy.kernel.errors import invalid, not_found

REPOSITORY = re.compile(r"[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+")  # a board's repository, owner/name (like the instance's Product)
LOGIN = re.compile(r"@me|[A-Za-z0-9](?:[A-Za-z0-9-]{0,38})")  # an issue group's assignee: a GitHub login, or the one gh runs as
EVERY = re.compile(r"(\d{1,4})([mhd])")  # a routine's interval: a number, then m (minutes), h (hours) or d (days)
EVERY_UNIT = {"m": 1, "h": 60, "d": 24 * 60}  # in minutes
EVERY_MAX = 7 * 24 * 60  # a routine's interval, in minutes: a week at most (a minute at least)
LEAD_MAX = 90 * 24 * 60  # a lead target (`[targets]`, ADR 0078), in minutes: 90 days at most (a minute at least)
ROUTINE_QUOTAS = ("ok", "warn")  # the levels of the account's quota a routine may ask at worst (`bad` would ask for nothing)
TEST_STEPS_MAX = 30  # the most test steps a board declares (`[[test]]`, ADR 0052)
SHELL_OPERATORS = frozenset(
    {"&&", "||", "|", "|&", ";", "&", ">", ">>", "<", "<<", "2>&1", ">&", "&>", "<&"}
)  # a step is run without a shell: these are refused
CAPACITY_MAX = 99  # the most a board's capacity may be (`SetCapacity`), so the most places a routine may ask
GROUP_KINDS = ("issues", "pulls")  # what a group reads
ISSUE_STATES = {"open": "ouvertes", "closed": "fermées", "all": "ouvertes ou fermées"}  # an issue group's state, in words
LABEL_MAX = 60
DESCRIPTION_MAX = 600  # what a type of artifact may say of what it holds
# How a recruit is held to read in a conversation of the board: declared, Bash staying whole (measured 2026-11-19).
READ_ONLY: Literal["declared", "real"] = "declared"
STEWARD_ROLE = "board-steward"
HANDLER_ROLE = "card-handler"  # the session a card of the board owns, started with it
ROLE = re.compile(r"[a-z][a-z0-9-]{0,31}")  # a role's name, as the Agent brick has it
BOARD_STEWARD, STAGE_STEWARD, TASK_STEWARD, LOT_STEWARD, HANDLER = (
    "board-steward",
    "stage-steward",
    "task-steward",
    "lot-steward",
    "handler",
)
RELIEVE_AFTER = "steward_relieve_after"  # a stage steward's relief after that many cards entered its state (ADR 0042, D5 amended)
STEWARD, STEWARD_AFTER = "steward", "steward_after"  # the key of a steward's post at each scope (ADR 0074), and of a stage steward's delay
FUNCTIONS = {
    BOARD_STEWARD: "Board Steward",
    STAGE_STEWARD: "Stage Steward",
    TASK_STEWARD: "Task Steward",
    LOT_STEWARD: "Lot Steward",
    HANDLER: "Handler",
}  # the posts a board gives, an agent's function among them (ADR 0042), each with the label a person reads
NAME_AN_AGENT = 'nommez un agent : {key} = "<id>", déclaré dans agents/<id>.toml de l\'instance'
CORE_KINDS = (
    "created",
    "type",
    "renamed",
    "theme",
    "lot",
    "split",
    "state",
    "archived",
    "unarchived",
    "paused",
    "resumed",
    "relieved",
    "merge",
    "publish",
    "recap",
    "pruned",
    "artifact",
    "decision",
    "demand",
    "reply",
    "closing",
    "comment",
    "progress",
    "measured",
    "watch",
    "staged",
    "branch",
    "follow",
    "walk",
    "told",
)  # the kinds the Card brick writes itself

LATE_MAX = 7 * 24 * 60  # `[activity] late`, in minutes: a week at most
TRIES_MAX = 5  # the most `[watch] tries` may be
POOL_MAX = 20  # the most cards `[watch] pool` may give a task steward

# A board's look, to tell it apart at a glance: its icon, a name of Lucide's (the icons the console draws), and its colour, a tint every
# palette of the console defines. Closed lists, like the rest of the grammar: a name out of them is a mistake refused, not a blank drawn.
ICONS = (
    *("kanban", "rocket", "package", "truck", "ship", "target", "flag", "trophy", "zap"),
    *("lightbulb", "sparkles", "puzzle", "gem"),
    *("code", "bug", "wrench", "hammer", "git-pull-request", "server", "database", "cloud", "layers", "shield", "lock"),
    *("flask-conical", "microscope", "search", "compass", "map", "globe"),
    *("book-open", "file-text", "feather", "pen-tool", "palette", "image"),
    *("users", "heart", "star", "megaphone", "message-circle", "headphones", "inbox"),
    *("calendar", "chart-line", "coins", "briefcase", "scale", "leaf", "music"),
)
DEFAULT_ICON = ICONS[0]
COLORS = ("red", "orange", "yellow", "green", "teal", "blue", "violet", "pink")


HANDOVER_MAX = 1500  # how much of the end of its last run a relief that leaves writes as its handover


THREADS = {"steward": "steward", "stage": "steward d'étape {}", "task": "steward de tâche {}", "lot": "steward du lot {}"}
"""What a person reads of a thread a board gives its agents (ADR 0076, H6): by the word before the colon of `steward`, `stage:<state>`,
`task:<n>`, `{}` standing for what follows it. Agent turns them into a session's label (87b); a thread not here says nothing."""


def handed_over(result: str) -> str:
    """The handover a relief that leaves writes in its owner's journal (ADR 0042, D5): the end of its last run, its last words."""
    said = result.strip()
    if len(said) > HANDOVER_MAX:
        said = "…" + said[-HANDOVER_MAX:]
    return said or "(son dernier run n'a rien dit)"


STEWARD_POST = Post(BOARD_STEWARD, STEWARD_ROLE)  # a board's Board Steward when its file names none: the agent of that name, the instance's


@dataclass(frozen=True)
class IssueGroup:
    """Issues of one of the board's repositories a card may be armed from, by their filters: their state (`ISSUE_STATES`), whom they are
    assigned to (a login, or `@me`; empty: anyone) and their milestone (its title; empty: any). Kept by the ledger, never by the board's
    file; GitHub reads the issues, the core keeps none. `repository`: the id of the board's repository it reads; empty: its default one."""

    id: str
    label: str
    state: str = "open"
    assignee: str = ""
    milestone: str = ""
    status: str = (
        ""  # a status on a GitHub Project (its column); empty: none. What the arming dialog first shows: a choice, not a filter of the read
    )
    repository: str = ""
    kind: str = "issues"  # what it reads: `issues`, or `pulls` (open pull requests that carry all its `labels`; card 442)
    labels: tuple[str, ...] = ()


def key(text: str) -> str:
    """A board's id from what a caller typed. Anything else answers to no board."""
    if not ID.fullmatch(text):
        raise not_found("UNKNOWN", f"pas de board {text!r}")
    return text


def checked_repository(text: str) -> str:
    """A repository a caller named (owner/name), or "" for none."""
    text = text.strip()
    if text and not REPOSITORY.fullmatch(text):
        raise invalid("REPOSITORY", f"un dépôt s'écrit owner/name, pas {text!r}")
    return text


def checked_group(
    id: str,
    label: str = "",
    state: str = "open",
    assignee: str = "",
    milestone: str = "",
    status: str = "",
    repository: str = "",
    kind: str = "issues",
    labels: Sequence[str] = (),
) -> IssueGroup:
    """An issue group as a caller set it, trimmed, or refused: its id a word, its label one line (default: the id), its state one of
    `ISSUE_STATES`, its assignee a GitHub login or @me (empty: anyone), its milestone one line (empty: any),
    its status one line (empty: none), its repository a repository's id in the board (empty: the default one). Its `kind` is `issues` or
    `pulls`: a group of pull requests reads the open ones that carry all its `labels` (none: every open one), has no milestone, no status and no
    other state than open."""
    if kind not in GROUP_KINDS:
        raise invalid("KIND", f"ce que lit un groupe : {', '.join(GROUP_KINDS)}, pas {kind!r}")
    pulls = kind == "pulls"
    id, label, assignee, milestone = id.strip(), label.strip() or id.strip(), assignee.strip(), milestone.strip()
    labels = tuple(dict.fromkeys(x.strip() for x in labels if x.strip()))
    status, repository = status.strip(), repository.strip()
    if not WORD.fullmatch(id):
        raise invalid("GROUP", f"id de groupe invalide {id!r} : un mot, minuscules, chiffres, _ - (40 au plus)")
    if len(label) > LABEL_MAX or "\n" in label:
        raise invalid("LABEL", f"le libellé d'un groupe : une ligne, {LABEL_MAX} caractères au plus")
    if state not in ISSUE_STATES:
        raise invalid("STATE", f"l'état des issues d'un groupe : {', '.join(ISSUE_STATES)}, pas {state!r}")
    if assignee and not LOGIN.fullmatch(assignee):
        raise invalid("ASSIGNEE", f"un login GitHub, ou @me (vide : n'importe qui), pas {assignee!r}")
    if len(milestone) > LABEL_MAX * 2 or "\n" in milestone:
        raise invalid("MILESTONE", f"le titre d'un milestone : une ligne, {LABEL_MAX * 2} caractères au plus")
    if len(status) > LABEL_MAX or "\n" in status:
        raise invalid("STATUS", f"le statut d'une issue sur son projet : une ligne, {LABEL_MAX} caractères au plus")
    if repository and not WORD.fullmatch(repository):
        raise invalid("REPOSITORY", f"l'id d'un dépôt du board : un mot, minuscules, chiffres, _ - (40 au plus), pas {repository!r}")
    if pulls:
        if state != "open" or milestone or status:
            raise invalid("KIND", "un groupe de PR lit les PR ouvertes, sans milestone ni statut : ses labels seuls les choisissent")
    elif labels:
        raise invalid("LABELS", "seul un groupe de PR se lit par ses labels")
    if any(len(x) > LABEL_MAX or "\n" in x for x in labels):
        raise invalid("LABELS", f"un label : une ligne, {LABEL_MAX} caractères au plus")
    return IssueGroup(id, label, state, assignee, milestone, status, repository, kind, labels)


LOT_GOAL_MAX = 600
LOT_STATES = ("open", "landed")


@dataclass(frozen=True)
class Lot:
    """A lot of a board (card 568): a release target the board declares, by its `name` (one line, `card.LOT_MAX` at most, unique on its board
    once folded), its `goal` and its `state`, `open` then `landed`. Kept by the ledger, never by the board's file."""

    name: str
    goal: str = ""
    state: str = "open"


def checked_lot(name: str, goal: str = "") -> tuple[str, str]:
    """A lot's name and goal as a caller set them, trimmed, or refused: the name one line of 1 to 40 characters, the goal at most `LOT_GOAL_MAX`."""
    name, goal = card.checked_lot(name), goal.strip()  # the rule of a name is Card's, written once
    if not name:
        raise invalid("LOT", "le nom d'un lot : une ligne, de 1 à 40 caractères")
    if len(goal) > LOT_GOAL_MAX:
        raise invalid("GOAL", f"l'objectif d'un lot : {LOT_GOAL_MAX} caractères au plus")
    return name, goal


def criteria(g: IssueGroup) -> str:
    """An issue group's criteria in words, for a person: `ouvertes · assignées à octocat · milestone « v5 »`."""
    who = {"": "", "@me": "assignées à vous (@me)"}.get(g.assignee, f"assignées à {g.assignee}")
    if g.kind == "pulls":
        what = f"PR ouvertes avec {', '.join(g.labels)}" if g.labels else "toutes les PR ouvertes (100 au plus)"
        return " · ".join(x for x in (what, who) if x)
    return " · ".join(
        x
        for x in (
            ISSUE_STATES[g.state],
            who,
            f"milestone « {g.milestone} »" if g.milestone else "",
            f"statut « {g.status} »" if g.status else "",
        )
        if x
    )


def steward_name(board: str, state: str = "", n: int = 1) -> str:
    """The name of the assignment a steward has on `board`, the one rule of the names: `stage-<board>-<state>` for a stage steward (`state`),
    `task-<board>-<n>` for the n-th task steward. Nothing else composes one."""
    return f"stage-{board}-{state}" if state else f"task-{board}-{n}"


def confined(thread: str) -> bool:
    """Whether a conversation born with this thread writes on a card as little as it can: a lot's steward (`lot:<name>`, card 598) sets
    a card's lot and tells it a message, nothing else (ADR 0123, D7). Board knows the word, Card is handed the rule."""
    return thread.startswith("lot:")


def post_of(thread: str) -> str | None:
    """The post a steward holds by the thread it was born with (ADR 0076, H6): `watch` for `task:<n>`, `stage:<state>` itself; None for
    the Board Steward's or a recruit's. A name is never cut."""
    return "watch" if thread.startswith("task:") else thread if thread.startswith("stage:") else None
