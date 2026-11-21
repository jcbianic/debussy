"""model: the words and the pure rules of the Board brick that are not its cycle's. Nothing here touches a file, a process or the ledger.

The board's ids and look, the posts it gives and the roles of its agents, its issue groups on GitHub, and the checks of what a request
names (`checked_id`, `checked_state`…). The words of its cycles (its states, its card types, their conditions, the facts a card is
judged on, how its activity is weighed) are the module Cycle's; the definition they make up is `definition`'s; the file's grammar and
its reader, `grammar`'s; what the board tells its agents, `prompts`'s."""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Literal

from debussy.cycle import Post
from debussy.kernel.errors import invalid, not_found

ID_MAX = 40
ID = re.compile(rf"[a-z0-9][a-z0-9._-]{{0,{ID_MAX - 1}}}")  # a board: its file's name, `board:<id>` as an owner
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
ISSUE_STATES = {"open": "ouvertes", "closed": "fermées", "all": "ouvertes ou fermées"}  # an issue group's state, in words
WORD = re.compile(r"[a-z0-9][a-z0-9_-]{0,39}")  # a state, a column, an artifact type, a decision, an option (a card's word)
LABEL_MAX = 60
DESCRIPTION_MAX = 600  # what a type of artifact may say of what it holds
# How a recruit is held to read in a conversation of the board: declared, Bash staying whole (measured 2026-11-19).
READ_ONLY: Literal["declared", "real"] = "declared"
STEWARD_ROLE = "board-steward"
STEWARD_TALK = "steward"  # the head of the names of a board steward's conversations: `steward-<board>`, `steward-<board>.2`…
HANDLER_ROLE = "card-handler"  # the session a card of the board owns, started with it
ROLE = re.compile(r"[a-z][a-z0-9-]{0,31}")  # a role's name, as the Agent brick has it
FORMER_ORCHESTRATOR = (
    "orchestrator"  # the former word of the handler's post, read for a version (ADR 0073): a card type's key, a priority's function
)
BOARD_STEWARD, STAGE_STEWARD, TASK_STEWARD, HANDLER = (
    "board-steward",
    "stage-steward",
    "task-steward",
    "handler",
)
STEWARD, STEWARD_AFTER = "steward", "steward_after"  # the key of a steward's post at each scope (ADR 0074), and of a stage steward's delay
FORMER_MASTER, FORMER_MASTER_AFTER = "master", "master_after"  # their former keys, read for a version and said (ADR 0074)
FUNCTIONS = {
    BOARD_STEWARD: "Board Steward",
    STAGE_STEWARD: "Stage Steward",
    TASK_STEWARD: "Task Steward",
    HANDLER: "Handler",
}  # the posts a board gives, an agent's function among them (ADR 0042), each with the label a person reads
WEIGHT_MAX = 99  # the most an agent may weigh at a post
NAME_AN_AGENT = 'nommez un agent : {key} = "<id>", déclaré dans [agents.<id>] ou dans agents/<id>.toml de l\'instance'
CORE_KINDS = (
    "created",
    "type",
    "renamed",
    "split",
    "state",
    "archived",
    "unarchived",
    "paused",
    "resumed",
    "relieved",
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


def steward_name(board: str, state: str = "", n: int = 1) -> str:
    """The name of the assignment a steward has on `board`, the one rule of the names: `stage-<board>-<state>` for a stage steward (`state`),
    `task-<board>-<n>` for the n-th task steward. Nothing else composes one (Card reads it from Board)."""
    return f"stage-{board}-{state}" if state else f"task-{board}-{n}"


def post_of(thread: str) -> str | None:
    """The post a steward holds by the thread it was born with (ADR 0076, H6): `watch` for `task:<n>`, `stage:<state>` itself; None for
    the Board Steward's or a recruit's. A name is never cut (Card reads it from Board)."""
    return "watch" if thread.startswith("task:") else thread if thread.startswith("stage:") else None


THREADS = {"steward": "steward", "stage": "steward d'étape {}", "task": "steward de tâche {}"}
"""What a person reads of a thread a board gives its agents (ADR 0076, H6): by the word before the colon of `steward`, `stage:<state>`,
`task:<n>`, `{}` standing for what follows it. Agent turns them into a session's label (87b); a thread not here says nothing."""


def handed_over(result: str) -> str:
    """The handover a relief that leaves writes in its owner's journal (ADR 0042, D5): the end of its last run, its last words."""
    said = result.strip()
    if len(said) > HANDOVER_MAX:
        said = "…" + said[-HANDOVER_MAX:]
    return said or "(son dernier run n'a rien dit)"


STEWARD_POST = Post(
    BOARD_STEWARD, ((STEWARD_ROLE, 1),)
)  # a board's Board Steward when its file names none: the agent of that name, the instance's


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


def key(text: str) -> str:
    """A board's id from what a caller typed. Anything else answers to no board."""
    if not ID.fullmatch(text):
        raise not_found("UNKNOWN", f"pas de board {text!r}")
    return text


def checked_id(text: str) -> str:
    """A new board's id, or refused: it names its file and its owner (`board:<id>`)."""
    text = text.strip()
    if not ID.fullmatch(text):
        raise invalid("ID", f"id de board invalide {text!r} : minuscules, chiffres, . _ - ({ID_MAX} au plus)")
    return text


def checked_state(text: str) -> str:
    """A card's state by its form, trimmed, or refused: one word (`WORD`). Which states exist is each board's; on no board, any word."""
    text = text.strip()
    if not WORD.fullmatch(text):
        raise invalid("STATE", f"état invalide {text!r} : un mot, minuscules, chiffres, _ - (40 au plus)")
    return text


def checked_repository(text: str) -> str:
    """A repository a caller named (owner/name), or "" for none."""
    text = text.strip()
    if text and not REPOSITORY.fullmatch(text):
        raise invalid("REPOSITORY", f"un dépôt s'écrit owner/name, pas {text!r}")
    return text


def checked_group(
    id: str, label: str = "", state: str = "open", assignee: str = "", milestone: str = "", status: str = "", repository: str = ""
) -> IssueGroup:
    """An issue group as a caller set it, trimmed, or refused: its id a word, its label one line (default: the id), its state one of
    `ISSUE_STATES`, its assignee a GitHub login or @me (empty: anyone), its milestone one line (empty: any),
    its status one line (empty: none), its repository a repository's id in the board (empty: the default one)."""
    id, label, assignee, milestone = id.strip(), label.strip() or id.strip(), assignee.strip(), milestone.strip()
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
    return IssueGroup(id, label, state, assignee, milestone, status, repository)


def criteria(g: IssueGroup) -> str:
    """An issue group's criteria in words, for a person: `ouvertes · assignées à octocat · milestone « v5 »`."""
    who = {"": "", "@me": "assignées à vous (@me)"}.get(g.assignee, f"assignées à {g.assignee}")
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
