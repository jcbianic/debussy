"""model: the words and the pure rules of the Card brick. Nothing here touches a file, a process or the ledger.

A **card** carries a piece of work that will be delivered: what is asked (`title`, `brief`), the **board** it sits on (a name, fixed
at creation), its current **state** (one word the core keeps without understanding it), and its **journal** (the ordered, append-only
list of what happened to it, the only truth, kept by the module Journal for its owner `card:<id>`: Card writes its lines, of its
kinds, and reads them back, ADR 0062). The sessions that work on it are those whose owner it is (`card:<id>`); nothing about
them is stored on the card; its board may give it one, its **handler** (`card-<id>`), started with it, which makes it move
forward. Its **artifacts** (files deposited on it) and the **decisions** taken on it are lines of its journal, with their data; the
board says which types and which decisions exist, and what they open. A card is never destroyed: **archiving** takes it out of the
default lists and off its board, keeps it and its journal (whose line says who archived it and why), and freezes its state;
**unarchiving** brings it back, at its state, and its journal says who and why. Its **progress** is a line of its journal in which who
works on it says where it is. Its **activity** is what it is doing now, one word computed and never kept (ADR 0023). A card may be
**armed** from an issue of one of its board's issue groups: the issue's title and text become its own, and it keeps the issue it comes
from (`owner/name#12`), fixed. An **intervention** of the Director is a line of its journal he wrote on its work (`interventions`):
what the agents of its handler's post are compared on, with its outcome (ADR 0042, D9).

The core gives a state no meaning: which states exist, which one comes first and what it takes to enter one are the board's, declared
by the instance (the Board brick, which the service asks). On no board, any word is a state. The form of a state and of a board's
id are the Board brick's words, a title's is the kernel's (`kernel.text`): the service applies them, the card copies none."""

from __future__ import annotations

import mimetypes
import re
import shlex
import unicodedata
from collections.abc import Callable, Collection, Container, Iterable, Mapping, Sequence
from dataclasses import dataclass
from functools import lru_cache
from typing import Literal, NamedTuple, Protocol, get_args

from debussy.git import Issue, Pull, pulled
from debussy.journal import Entry, FileRef
from debussy.kernel.caller import DIRECTOR, Caller, is_director
from debussy.kernel.clock import instant, shifted
from debussy.kernel.errors import invalid, not_found, refused
from debussy.kernel.text import TITLE_MAX
from debussy.session import with_files

PROVISIONAL_MAX = 60

type EntryKind = Literal[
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
    "block",
    "parent",
    "walk",
    "publish",
    "told",
]

ENTRY_KINDS: tuple[EntryKind, ...] = get_args(EntryKind.__value__)
LIFE: tuple[EntryKind, ...] = (
    "created",
    "renamed",
    "theme",
    "lot",
    "archived",
    "unarchived",
    "paused",
    "resumed",
    "recap",
    "pruned",
    "follow",
    "block",
    "parent",
    "walk",  # the Director's reading of a walkthrough's step, not an intervention
)  # lines of its life, not of its work: no intervention


class Known(NamedTuple):
    """What the ledger holds of a card, for a brick below that names no Card (`Cards.known`): no journal, no activity."""

    title: str
    board: str
    state: str
    aside: bool


@dataclass(frozen=True)
class CardEntry:
    """A card as the ledger holds it. `id` is the ledger's number (0 before it is added); `state` is the last word written in its
    journal (empty: none yet), `state_at` when it was; `archived_at` set means it is archived (its journal says by whom and why, and
    who brought it back)."""

    title: str
    created_at: str
    id: int = 0
    brief: str = ""
    board: str = ""
    state: str = ""
    updated_at: str = ""
    requester: Caller = DIRECTOR
    archived_at: str | None = None
    type: str = (
        ""  # its card type on its board, which framing may change; empty: the board's first (a card of before types, or on no board)
    )
    state_at: str = ""
    issue: str = ""  # the issue it was armed from, `owner/name#12`, fixed at creation; empty: none
    pull: str = ""  # the pull request it takes up, `owner/name#42`, fixed at creation; empty: none
    routine: str = ""  # the routine of its board it was opened by (ADR 0041), fixed at creation; empty: none
    parent: int = 0  # its parent card, when it is a sub-card (ADR 0069, 0125); 0: none
    brief_files: str = ""  # the names its media keeps the files of its brief under, one per line (ADR 0080), fixed at birth
    learns: str = ""  # the agent it makes learn (ADR 0042, D8), the id, fixed at birth; empty: none
    asked_from: str = (
        ""  # where a request for an evolution was asked from (ADR 0101), a key (`asked_from_key`), fixed at birth; empty: none
    )
    director: str = ""  # the login of the Director of the card (ADR 0102), fixed at birth; empty: a shared card
    theme: str = ""  # the subject of the product it moved forward (ADR 0111), one short line; empty: none
    tuning: str = ""  # what it asked of its handler's agent at its creation (ADR 0115), the JSON of the values chosen alone, fixed at birth; empty: none
    lot: str = ""  # the lot of its board that carries it, a name; empty: none
    picked_by: int = 0  # the routine's card that armed it (card 670), fixed at birth; 0: none. Such a card keeps its `routine` too


@dataclass(frozen=True)
class Reply:
    """What an answer's line holds: the questionnaire it answers (its line in the journal), the question, the option chosen (empty:
    none, the note says it all) and the note."""

    artifact: int
    question: str
    option: str = ""
    note: str = ""


@dataclass(frozen=True)
class Choice:
    """What a decision's line holds: which decision, the option chosen, its note, and whether that option was green when taken."""

    decision: str
    option: str
    note: str = ""
    green: bool = False


TEXT_MAX = 1000  # a comment's text, and the anchor of an artifact's line: a review is published whole on GitHub
LINE_MAX = 4000
ANCHOR_MAX = 2000
DENIED = ("Bash(debussy card decide *)",)  # what no agent ever runs (ADR 0065, D6): a decision is the Director's, an agent asks for it.
# A permission handed to Claude Code at an assignment's birth, never a word to the agent: the whole verb, its options in any order.
REVIEW_MAX = 100
MAX_DELEGATION_DEPTH = 8  # how many levels of assignments are read as a card's work: its own, then the delegations below them
COMMENT_MAX = 100


def fold(text: str) -> str:
    """A text as a search reads it: accents removed, case ignored (`Évolution` is `evolution`, `ß` is `ss`). By mark, not by letter: a
    search folds the brief of every card."""
    plain = unicodedata.normalize("NFKD", text)
    if not plain.isascii():
        for mark in filter(unicodedata.combining, set(plain)):
            plain = plain.replace(mark, "")
    return plain.casefold()


def key(text: str) -> int:
    """A card's id from what a caller typed (`12`). Anything else answers to no card."""
    if not text.isdigit() or text.startswith("0"):
        raise not_found("UNKNOWN", f"pas de carte {text!r} : une carte se désigne par son numéro")
    return int(text)


def director_only(caller: Caller, act: str) -> None:
    """An act that is the Director's: a session is refused, its own card's included. Declared, never proven (ADR 0018): it guards
    against a mistake."""
    if not is_director(caller):
        raise refused("DIRECTOR_ONLY", f"{act} : le Directeur seul le décide")


_ORIGIN = re.compile(r"(?P<kind>board|agent|card):(?P<ref>[^\s:]{1,64})")


def asked_from(text: str) -> tuple[str, str]:
    """Where a request is asked from, as a caller typed it, read into its kind and its reference: `instance` (no reference), `board:<id>`,
    `agent:<id>`, `card:<n>` (a number of 18 digits at most, which a ledger's integer holds); INVALID (ORIGIN) for any other form. Its form only: that the place exists is for the brick that
    knows it (ADR 0101)."""
    if text == "instance":
        return "instance", ""
    found = _ORIGIN.fullmatch(text)
    if found is None or (
        found["kind"] == "card" and (not found["ref"].isdigit() or found["ref"].startswith("0") or len(found["ref"]) > 18)
    ):
        raise invalid("ORIGIN", f"origine invalide {text!r} : `board:<id>`, `agent:<id>`, `card:<n>` ou `instance`")
    return found["kind"], found["ref"]


def born_director(caller: Caller, home: str, mother: str | None, routine: str = "", given: str = "") -> str:
    """The Director a new card is born with (ADR 0102): its mother's, whoever asks (`mother` None: it has none); else the login of a named
    Director who creates it, or the one named (`given`, card 424: never a session's, refused before); a card of a routine (`routine`) is born shared, whoever runs it; else, for a session, the Director of its card (`home`, empty when it belongs to none); any other caller
    (the anonymous Director, the engine, a routine) leaves it shared, empty."""
    if mother is not None:
        return mother
    if routine:
        return ""
    if given:
        return given
    if caller.kind == "session":
        return home
    return caller.ref if is_director(caller) else ""


def counts_for(director: str, caller: Caller) -> bool:
    """Whether a card of this Director counts for the caller: always, but for a named Director, for whom only his own and the shared
    ones do. The anonymous Director, a session and the engine see every card."""
    return not (is_director(caller) and caller.ref) or director in (caller.ref, "")


def unarchived(c: CardEntry) -> CardEntry:
    """The card, unless it is archived: nothing is deposited, decided or changed on one that is."""
    if c.archived_at is not None:
        raise refused("ARCHIVED", f"carte {c.id} archivée : plus rien ne s'y dépose ni ne s'y décide")
    return c


def own_card(home: int, card: int, kin: tuple[int, int] | None = None, linked: bool = False) -> None:
    """A session whose home is the card `home` writes on that card alone (`home` 0: it belongs to no card, so nothing holds it); any other
    is refused. A message alone (`kin` given: the parent cards of `home` and of `card`, 0 for none) also passes between a parent card and
    its sub-cards, either way, never between sisters: those go through their parent card (ADR 0109); and between two cards directly linked
    (`linked`: one blocks the other, sisters or not; card 641). Declared, never proven (ADR 0018): it guards against a mistake, not against a session that means to leave its card."""
    if not home or home == card or linked:
        return
    if kin is not None:
        mine, theirs = kin
        if theirs == home or mine == card:
            return
        if mine and mine == theirs:
            raise refused(
                "NOT_YOURS",
                f"cette session est celle de la carte {home} : elle n'écrit pas à la carte {card}, sa sœur ; "
                f"son message passe par la carte mère {mine}",
            )
    raise refused(
        "NOT_YOURS",
        f"cette session est celle de la carte {home} : elle n'écrit que sur sa carte, pas sur la carte {card} "
        "(le Directeur, ou le steward du board, peut le faire)",
    )


def issue_ref(repository: str, number: int) -> str:
    """An issue's reference, what a card armed from it keeps: `owner/name#12`."""
    return f"{repository}#{number}"


def pull_ref(repository: str, number: int) -> str:
    """A pull request's reference, what a card that takes it up keeps: `owner/name#42`, the repository as its board declares it."""
    return f"{repository}#{number}"


def pull_url(ref: str) -> str:
    """Where a pull request a card takes up is read on GitHub (`owner/name#42`: `https://github.com/owner/name/pull/42`)."""
    repository, _, number = ref.partition("#")
    return f"https://github.com/{repository}/pull/{number}" if number else ""


def pull_address(text: str) -> tuple[str, int]:
    """The pull request a typed address names, `(repository, number)`, the repository empty when none is said (the board's default): `42`,
    `#42`, `owner/name#42` or the address of a pull request (its files, its commits). INVALID `PULL` when it is none of those."""
    t = text.strip()
    if (found := pulled(t)) is not None and found[1] >= 1:
        return found
    m = re.fullmatch(r"(?:([\w.-]+/[\w.-]+)#|#)?(\d+)", t)
    if m is None or int(m[2]) < 1:
        raise invalid("PULL", f"{t or '(vide)'} n'est pas une pull request : un numéro (42, #42), owner/name#42 ou son adresse")
    return (m[1] or "").casefold(), int(m[2])


def statuses(issues: Iterable[Issue]) -> list[str]:
    """The statuses the issues have on their projects, each once, in the order they are met: what the arming dialog may filter on."""
    return list(dict.fromkeys(p.status for i in issues for p in i.projects if p.status))


def issue_url(ref: str) -> str:
    """Where an issue a card was armed from is read on GitHub (`owner/name#12`: `https://github.com/owner/name/issues/12`)."""
    repository, _, number = ref.partition("#")
    return f"https://github.com/{repository}/issues/{number}" if number else ""


def owner(card: int) -> str:
    """The owner a card is to what it holds below it (its journal, its artifacts, its assignments, its sessions): `card:<n>`."""
    return f"card:{card}"


def number(e: Entry) -> int:
    """The card whose journal holds the line `e` (its owner, `card:<n>`)."""
    return int(e.owner.removeprefix("card:"))


def branch(card: int) -> str:
    """The name a card's branch takes in each repository it touches, `card-<n>` (or `card-<n>-…`): its diff is read on it."""
    return f"card-{card}"


def handler(card: int) -> str:
    """The name of a card's handler."""
    return f"card-{card}"


REF_MAX = 200


def checked_ref(name: str) -> str:
    """A branch name a card declares, trimmed, or refused: one line, no space or control character, no `..`, no leading `-`, no trailing
    `/`, `REF_MAX` characters at most. It is only ever compared with the clone's list of refs, never given to git."""
    name = name.strip()
    if (
        not name
        or len(name) > REF_MAX
        or name.startswith("-")
        or name.endswith("/")
        or ".." in name
        or any(ch.isspace() or ord(ch) < 32 or ord(ch) == 127 for ch in name)
    ):
        raise invalid(
            "BRANCH",
            f"nom de branche invalide : {name[:40]!r} (une ligne, sans espace, ni `..`, ni `-` en tête, {REF_MAX} caractères au plus)",
        )
    return name


def checked_progress(text: str) -> str:
    """A card's progress, trimmed, or refused: a few words on one line, `TITLE_MAX` characters at most (a title's rules)."""
    text = text.strip()
    if not text:
        raise invalid("PROGRESS", "avancement vide : dites en quelques mots où en est la carte")
    if len(text) > TITLE_MAX or "\n" in text or "\r" in text:
        raise invalid("PROGRESS", f"avancement invalide : une ligne, {TITLE_MAX} caractères au plus")
    return text


def resumed(c: CardEntry, held: Sequence[str]) -> str:
    """What a card's handler is told when the card resumes: the messages that came while it was put aside (ADR 0059), in the order
    they came, in one message. Empty when none came."""
    if not held:
        return ""
    return f"Ta carte {c.id} « {c.title} » reprend après une pause. Ce qui t'a été dit pendant ce temps :\n" + "\n---\n".join(held)


def recipe_out(template: Sequence[str], command: str) -> str | None:
    """The value of `{out}` in the `command` a job ran, when that command is the recipe's `template` (its words, `{out}` in some of
    them) with one non-empty value in place of every `{out}`: the same number of words, each equal to the recipe's or reproducing it
    around `{out}`. None otherwise (ADR 0099)."""
    try:
        words = shlex.split(command)
    except ValueError:
        return None
    if len(words) != len(template):
        return None
    found: set[str] = set()
    for t, w in zip(template, words, strict=True):
        if "{out}" not in t:
            if t != w:
                return None
            continue
        head, _, tail = t.partition("{out}")
        if "{out}" in tail:
            return None
        if not (w.startswith(head) and w.endswith(tail) and len(w) > len(head) + len(tail)):
            return None
        found.add(w[len(head) : len(w) - len(tail)])
    return found.pop() if len(found) == 1 else None


@dataclass(frozen=True)
class Job:
    """A live job of the queue, as Card is handed it (`build.py`: Card names no Queue): `owner`, the bare id of the session that asked
    for it; `requested` and `started`, its two stamps (`started` is empty while it waits its place, `place`, 1 the next to start). It
    carries data alone: whether it runs and since when are the brick's to say (`running`, `job_since`). Card attaches it to the card
    its session belongs to."""

    id: int
    owner: str
    command: str
    requested: str
    started: str = ""
    place: int = 0
    ended: str = ""
    ending: str = ""
    code: int | None = None
    detached: bool = False  # asked with `--detach`: it blocks no session
    cwd: str = ""


def running(job: Job) -> bool:
    """Whether a job runs: it has started and not ended."""
    return bool(job.started) and not job.ended


def job_since(job: Job) -> str:
    """Since when a job is where it is: when it started if it runs, else when it was asked."""
    return job.started if running(job) else job.requested


JOB_WORDS = 60


def clipped(command: str) -> str:
    return command if len(command) <= JOB_WORDS else command[: JOB_WORDS - 1] + "…"


def in_order(jobs: Iterable[Job]) -> list[Job]:
    """A card's live jobs as it says them: those that run first, the oldest asked first, then those in line, by place."""
    live = list(jobs)
    return sorted((j for j in live if running(j)), key=lambda j: (j.requested, j.id)) + sorted(
        (j for j in live if not running(j)), key=lambda j: (j.place, j.id)
    )


@dataclass(frozen=True)
class Turns:
    """A board's capacity held against its cards: how many may work at once (`capacity`, 0: no limit), the cards whose handler
    works (`active`: a run, a barrier, a sub-session or a message to read; a card whose handler rests holds no place, even awaiting the Director) and those that need theirs
    started (`waiting`), both by card number, oldest first. A card waits its turn, in the order of their numbers: `starts` are the
    waiting ones a free place is left for, `queue` the others, whose place is their `rank`. A board `paused` (ADR 0048) leaves no
    place: the cards at work finish, those that wait queue, and its capacity, whatever it is, is untouched."""

    capacity: int
    active: tuple[int, ...] = ()
    waiting: tuple[int, ...] = ()
    paused: bool = False

    @property
    def free(self) -> int:
        """The places left: all the waiting cards' when the board has no limit; none when it is full, over it or paused."""
        if self.paused:
            return 0
        return len(self.waiting) if not self.capacity else max(0, self.capacity - len(self.active))

    @property
    def starts(self) -> tuple[int, ...]:
        return self.waiting[: self.free]

    @property
    def queue(self) -> tuple[int, ...]:
        return self.waiting[self.free :]

    def rank(self, card: int) -> int:
        """The card's place in the queue, from 1 (the next to start); 0: not in it."""
        return self.queue.index(card) + 1 if card in self.queue else 0


@dataclass(frozen=True)
class StateLine:
    """A board's capacity for one of its states held against the cards at it: how many may be at it at once (`capacity`), those that
    have a place (`placed`) and those in line (`queue`), by card number, in the order they entered the state."""

    capacity: int
    placed: tuple[int, ...] = ()
    queue: tuple[int, ...] = ()
    paused: bool = False

    def rank(self, card: int) -> int:
        """The card's place in the line, from 1 (the next to be placed); 0: not in it."""
        return self.queue.index(card) + 1 if card in self.queue else 0


def lined(capacity: int, entered: Iterable[tuple[int, str]], paused_since: str = "") -> StateLine:
    """`capacity` (0: no limit) held against the cards at a state, each `(number, when it entered)`: the oldest entries take the places,
    the others queue, in order. Nobody is moved out: a capacity lowered under the cards that hold places leaves them there. A state
    paused since `paused_since` (ADR 0037) places no card that entered after: those that were there keep their places, and the
    others queue behind, in order, until the pause is lifted."""
    order = sorted(entered, key=lambda x: (x[1], x[0]))
    before = [n for n, at in order if not paused_since or at < paused_since]
    held = [n for n, at in order if paused_since and at >= paused_since]
    room = capacity or len(before)
    return StateLine(capacity, tuple(before[:room]), tuple(before[room:] + held), bool(paused_since))


def relieving(c: CardEntry, since: str) -> str:
    """What a card's new handler is told first when the Director relieves the former one: whose place it takes (data, no order),
    then what a relaunched handler is told."""
    return f"Tu prends la relève du handler précédent de la carte {c.id}. {relaunched(c, since)}"


MERGE_WITHIN = 120.0  # the seconds the command that merges a pull request is given: fixed, no key of a recipe sets it (ADR 0099)
MERGE_STALE = 60.0  # the seconds past `MERGE_WITHIN` after which a beginning with no end is an interrupted merge (the gateway fell)


def merge_argv(template: Sequence[str], url: str, number: int, repository: str, card: int, review: str = "") -> list[str]:
    """The command of the recipe a link cites with its four variables put where it says, a word or inside one: `{url}` the address of the pull
    request, `{number}`, `{repository}` (`owner/name`), `{card}`; `{review}`, the file of a review, for a recipe that publishes (card 545)."""
    values = {"{url}": url, "{number}": str(number), "{repository}": repository, "{card}": str(card), "{review}": review}
    out = []
    for word in template:
        for name, value in values.items():
            word = word.replace(name, value)
        out.append(word)
    return out


def merge_outcome(code: int | None, timed_out: bool, forge: str) -> Literal["merged", "timeout", "failed", "unmerged"]:
    """How a merge ended, as the forge says it (`forge`: the pull request's state read after): merged whatever the code, else `timeout` for a
    command ended at its delay, `failed` for a code that is not 0, `unmerged` for a command that went well and left the pull request open."""
    if forge == "merged":
        return "merged"
    return "timeout" if timed_out else "failed" if code != 0 else "unmerged"


def merge_state(entries: Sequence[Entry], artifact: int, now: float) -> Literal["ready", "running", "failed", "interrupted", "merged"]:
    """Where the merge of the pull request an artifact holds stands, read from the lines `merge` of a card's journal (`now`: seconds since the
    epoch): its last line says it. A beginning with no end is `running`, and `interrupted` once past the delay and a minute."""
    last = next((e for e in reversed(entries) if e.kind == "merge" and e.data.get("artifact") == str(artifact)), None)
    if last is None:
        return "ready"
    if last.data.get("phase") == "end":
        return "merged" if last.data.get("outcome") == "merged" else "failed"
    return "interrupted" if now - instant(last.at).timestamp() > MERGE_WITHIN + MERGE_STALE else "running"


def merge_begun(number: int) -> str:
    """The line that says a merge began."""
    return f"fusion de la PR #{number} lancée"


def merge_ended(number: int, outcome: str, code: int | None, by: str) -> str:
    """The line that says how a merge ended, by whom it was asked; the exit is told from how it ended, not from `code` alone."""
    exit_ = "délai dépassé" if outcome == "timeout" else "sans code de sortie" if code is None else f"code {code}"
    return (
        f"PR #{number} fusionnée par {by} ({exit_})"
        if outcome == "merged"
        else f"PR #{number} non fusionnée, demandée par {by} : {outcome} ({exit_})"
    )


PUBLISH_BEGIN, PUBLISH_END = "begin", "end"


def unpublished(entries: Sequence[Entry], prefix: str, others: Collection[str], artifact: int, named: Callable[[int], int]) -> list[Entry]:
    """The comments on lines of the diff the Director sent and no publication has carried yet, for the pull request `artifact`
    (card 545): lines `comment` with a `path`, written by a Director, on a file of this repository (`prefix` leads its paths, empty
    for the default repository's, which owns every path no prefix of `others` leads), written on this pull request (`on_pull`, named
    through `named`) or on none, and whose id no `publish` line that ended `published` holds. The one rule the verb and the view share."""
    done = {
        int(i) for e in entries if e.kind == "publish" and e.data.get("outcome") == "published" for i in e.data["comments"].split(",") if i
    }
    found = []
    for e in entries:
        path = e.data.get("path", "")
        if e.kind != "comment" or not path or not is_director(e.actor) or e.id is None or e.id in done:
            continue
        mine = path.startswith(f"{prefix}/") if prefix else not any(path.startswith(f"{o}/") for o in others)
        if not mine:
            continue
        if "on_pull" in e.data and named(int(e.data["on_pull"])) != artifact:
            continue
        found.append(e)
    return found


def publish_open(entries: Sequence[Entry], artifact: int) -> Entry | None:
    """The beginning of a publication of the pull request `artifact` that has no end: the last line `publish` of it, when it begins. There is
    no delay after which it stops counting: an end is missing only if its process died, and the Director says so (`settle`)."""
    last = next((e for e in reversed(entries) if e.kind == "publish" and e.data.get("artifact") == str(artifact)), None)
    return last if last is not None and last.data.get("phase") == PUBLISH_BEGIN else None


def publish_begun(number: int, count: int) -> str:
    """The line that says a publication began."""
    return f"publication de {count} commentaire{'s' if count > 1 else ''} sur la PR #{number} lancée"


def publish_ended(number: int, outcome: str, lines: int, body: int, code: int | None, by: str) -> str:
    """The line that says how a publication ended, by whom it was asked."""
    if outcome == "published":
        return f"revue publiée sur la PR #{number} par {by} : {lines} sur leurs lignes, {body} dans le corps"
    exit_ = "délai dépassé" if outcome == "timeout" else "sans code de sortie" if code is None else f"code {code}"
    return f"revue non publiée sur la PR #{number}, demandée par {by} : {outcome} ({exit_})"


def merged_told(card: int, number: int, by: str, code: int | None) -> str:
    """What the card's handler is told when its pull request is merged: data and a pointer, no instruction (ADR 0017 A12)."""
    return f"PR #{number} fusionnée par {by} (code {'aucun' if code is None else code}). Relis la carte : `debussy card show --id {card}`."


def readable(at: str) -> str:
    """A stamp of the ledger (UTC, ISO) as a person reads it: `08/11/2026 à 10:30 UTC`; what does not parse is left as it is."""
    try:
        return f"{instant(at):%d/%m/%Y à %H:%M} UTC"
    except ValueError:
        return at


def relaunched(c: CardEntry, since: str) -> str:
    """What a card's handler is told when the card is relaunched: since when its journal is silent (`since`: the stamp of its last line,
    which `updated_at` is not: that one moves with the card's state, not with what is written), and where to read it."""
    return f"Ta carte {c.id} « {c.title} » est relancée ; son journal est silencieux depuis le {readable(since)}. Relis-la : `debussy card show --id {c.id}`."


def stop_told(key: tuple[str, ...] | None, since: str) -> bool:
    """Whether the stop that began at `since` was told to a task steward: the key of what the card was last told (`card_told`, `watch`)
    ends with this stop's stamp (a try's key is its state, its count, then the stamp)."""
    return key is not None and key[-1:] == (since,)


class GitHub(Protocol):
    """What Card asks of GitHub, as `git.Gh` answers it (`fresh`: anew, not from memory): the issues of a repository by a group's filters,
    the state of a pull request at an address, the open pull requests that carry labels, the merge commit of each merged pull request."""

    def issues(
        self, repository: str, state: str, assignee: str = "", milestone: str = "", fresh: bool = False, labels: tuple[str, ...] = ()
    ) -> tuple[Issue, ...]: ...

    def pull(self, url: str, fresh: bool = False) -> Pull | None: ...

    def pulls(self, repository: str, labels: tuple[str, ...], assignee: str = "", fresh: bool = False) -> tuple[Pull, ...]: ...

    def merges(self, repository: str, fresh: bool = False) -> Mapping[int, str]: ...


class Cloned(Protocol):
    """A repository of the card's board with its clone, as the Board brick says it (`Boards.repositories`)."""

    id: str
    repository: str
    role: str
    default: bool
    path: str
    present: bool


def diff_brief(n: int, pulled: bool = False) -> str:
    """What a handler is told of the diff of its card, as data (ADR 0103, ADR 0017 A12): no command, its file has it. A card that takes up
    a pull request has its head and base declared: it is never told of `card-<n>`, which does not exist for it."""
    if pulled:
        return "Debussy lit la diff de la carte, dans chaque dépôt, sur la tête et la base que la carte déclare pour ce dépôt, celles de la PR."
    return (
        f"Debussy lit la diff de la carte, dans chaque dépôt, sur la tête et la base que la carte déclare pour ce dépôt, "
        f"sinon sur la tête et la base de la PR déposée pour ce dépôt, sinon sur `card-{n}` contre la branche par défaut du dépôt distant."
    )


def clone_at_runner(r: Cloned) -> str:
    """Where a repository's clone is at a runner, said relative to a card's folder: its default place `<runtime>/clones/<name>` (ADR 0106,
    D9), never a path of the Hub."""
    return f"../../clones/{r.repository.rsplit('/', 1)[-1]}"


def repositories_brief(c: CardEntry, repositories: Sequence[Cloned], at_runner: bool = False) -> str:
    """What a handler is told of the repositories of its card's board, when it has several (ADR 0056): where each one's clone is,
    and the branch Debussy reads the card's diff on in each, `card-<n>`. How to make it is the agent's (ADR 0063). Empty for one
    repository: its brief is what it always was. `at_runner`: the handler works at a runner, told the clone's default place there, and
    nothing the Hub knows of it (its path, whether it is there)."""
    if len(repositories) < 2:
        return ""
    n = c.id
    lines = [
        "## Les dépôts du board",
        (
            "Une carte qui reprend une PR touche le dépôt de cette PR, sur sa tête ; aucune branche `card-<n>` n'existe pour elle."
            if c.pull
            else f"Une carte touche les dépôts où sa branche `card-{n}` existe, dans leur clone ; une carte qui touche deux dépôts a une branche "
            f"`card-{n}` dans chacun. L'ordre de fusion des PR est à toi : dis-le au journal."
        ),
        diff_brief(n, bool(c.pull)),
    ]
    for r in repositories:
        where = (
            clone_at_runner(r)
            if at_runner
            else f"{r.path} (présent)"
            if r.present
            else f"{r.path or 'nulle part'} (absent : pas encore cloné)"
        )
        lines.append(
            f"- `{r.id}`{' (par défaut)' if r.default else ''} : {r.repository}{', ' + r.role if r.role else ''} ; clone : {where}"
        )
    return "\n".join(lines)


def bench_brief(path: str) -> str:
    """What a card's handler is told of its bench (card 296): where it is, absolute, and what it is. Data only, never a command and never
    the folder it works in. Empty when the card has none."""
    if not path:
        return ""
    return f"## Son établi\n`{path}` : un dossier à la carte seule, dans le runtime de l'instance, hors de tout dépôt, qui part avec elle."


def workplaces_brief(c: CardEntry, places: Sequence[tuple[Cloned, str]], at_runner: bool = False) -> str:
    """What a card's handler is told of the card's work folders (ADR 0075, D4): one per repository of its board, its own, out of the
    board's clone, empty at its birth, with the clone it is made from. Data only: what to do with them is the handler's file. `at_runner`:
    each folder is said relative to the card's, and the clone at its default place there (ADR 0106, D9): nothing of the Hub."""
    if not places:
        return ""
    lines = [
        "## Ses dossiers de travail",
        f"Un par dépôt, à la carte {c.id} seule, hors du clone du board, vides à sa naissance ; "
        + (
            "elle reprend une PR : sa branche est celle de la PR, déclarée à Debussy, et aucune branche `card-<n>` n'existe."
            if c.pull
            else f"sa branche `card-{c.id}` est dans le clone."
        ),
        diff_brief(c.id, bool(c.pull)),
    ]
    for r, work in places:
        clone = (
            clone_at_runner(r)
            if at_runner
            else f"{r.path} (présent)"
            if r.present
            else f"{r.path or 'nulle part'} (absent : pas encore cloné)"
        )
        lines.append(f"- `{r.id}`{' (par défaut)' if r.default else ''} : {r.repository} ; dossier de travail : {work} ; clone : {clone}")
    return "\n".join(lines)


def file_refs(names: str) -> list[FileRef]:
    """The files named in `names`, one per line, as the media keeps them (a card's brief, a line's `attached`): each with whether it is an image."""
    return [FileRef(name=n, image=pictured(n)) for n in names.splitlines()]


@lru_cache(maxsize=1024)
def pictured(name: str) -> bool:
    """Whether a file of this name is an image. Kept: the deposits of a board bear a few names over and over, and a digest reads a thousand."""
    return (mimetypes.guess_type(name)[0] or "").startswith("image/")


def brief_files(c: CardEntry) -> list[FileRef]:
    """The files a card was created with, each a name its media keeps it under, and whether it is an image."""
    return file_refs(c.brief_files)


def briefed(
    c: CardEntry,
    board: str,
    repositories: str = "",
    mother: CardEntry | None = None,
    provisional: bool = False,
    files: Sequence[str] = (),
    heads: Mapping[str, tuple[str, str]] | None = None,
    declared: Mapping[str, tuple[str, str]] | None = None,
    chosen: str = "",
) -> str:
    """What a card's handler is told first, its opening message (ADR 0032, D7 bis): what its board says (its rules' `handler`),
    the repositories it works in when it has several (`repositories_brief`), then the data of its card and where to read it again, and
    when the card is a sub-card its parent card (`mother`): her number, title and brief, and where to read her (ADR 0069). What to do
    with it is its agent's instructions, never here (ADR 0017, A12). `heads`: what the parent card declared, repository by repository, that
    the sub-card is told as data (ADR 0109). `declared`: what the card itself declared (the head and base of the pull request it takes up). `files`: where the files of its brief are, said under it (ADR 0080)."""
    n = c.id
    return "\n".join(
        [
            board,
            *(["", repositories] if repositories else []),
            "",
            f"## Ta carte : {n} « {c.title} »",
            *(["Son titre est provisoire : la première ligne de la demande."] if provisional else []),
            with_files(c.brief or "(pas de brief : le titre dit ce qui est demandé)", files),
            *_armed(c),
            *_pulled(c, declared or {}, chosen),
            *_mothered(mother, heads or {}),
            "",
            f"Relis-la, avec ses artefacts, ses décisions, où elle peut aller et ce qu'elle attend : `debussy card show --id {n}`.",
        ]
    )


def _mothered(m: CardEntry | None, heads: Mapping[str, tuple[str, str]]) -> list[str]:
    """The parent card of a sub-card, for its handler: what she is and where to read her, and the branch she declared in each repository
    (ADR 0109), as data: what to do with it is the agent's."""
    if m is None:
        return []
    named = [(r, h) for r, (h, _) in heads.items() if h]
    return [
        "",
        f"## Ta carte mère : {m.id} « {m.title} »",
        "Ta carte est une sous-carte de cette carte mère.",
        m.brief or "(pas de brief : le titre dit ce qui est demandé)",
        f"Relis-la : `debussy card show --id {m.id}`.",
        *(f"Sa branche : `{h}`{f' (dépôt `{r}`)' if r else ''}." for r, h in named),
    ]


def _pulled(c: CardEntry, declared: Mapping[str, tuple[str, str]], chosen: str = "") -> list[str]:
    """The pull request a card takes up, for its handler: where it is, the head and base declared for it (its branch is the pull request's, no
    `card-<n>` exists), and that no pull request is to be opened: this one is its own. Data and what is forbidden; how to push is the agent's (ADR 0063)."""
    if not c.pull:
        return []
    named = [(r, h, b) for r, (h, b) in declared.items() if h]
    return [
        "",
        f"Elle reprend la PR {c.pull} : {pull_url(c.pull)}.",
        *(
            f"Sa branche est celle de la PR : `{h}` contre `{b}`{f' (dépôt `{r}`)' if r else ''}, déjà déclarée à Debussy."
            for r, h, b in named
        ),
        *(
            [
                f"Elle est née à l'état « {chosen} », choisi à l'armement ; les états d'avant sont sautés : ce que la porte suivante attend, relis-le dans `debussy card show --id {c.id}`."
            ]
            if chosen
            else []
        ),
        "Aucune branche `card-<n>` n'existe : n'en crée pas, pousse sur la tête de la PR, n'ouvre aucune autre PR ; dépose l'adresse de celle-ci en artefact `pr` si ton type en demande un.",
    ]


def _armed(c: CardEntry) -> list[str]:
    """The issue a card was armed from, for its handler: where it is (how to read it is the agent's, ADR 0063)."""
    if not c.issue:
        return []
    return ["", f"Elle est armée depuis l'issue {c.issue} : {issue_url(c.issue)}."]


def interventions(journal: Sequence[Entry]) -> int:
    """How many times the Director stepped in on a card's work: the lines of its journal he wrote (a move, a decision, an answer, a
    comment, a deposit, a line of its type), but those of its life (its creation and the state it is born at, its archiving)."""
    birth = next((e.id for e in journal if e.kind == "state"), None)
    return sum(1 for e in journal if is_director(e.actor) and e.kind not in LIFE and e.id != birth)


type Part = Literal["handler", "delegation", "direct", "sub-cards"]
PARTS: tuple[Part, ...] = get_args(Part.__value__)


@dataclass(frozen=True)
class Spend:
    """What one assignment working for a card cost, its sessions and their sub-sessions together. `depth`: 0 for an assignment the card
    owns, 1 for one its handler delegated to, 2 for one that one delegated to…; None for a session given to the card by hand
    (outside an agent), which has no agent."""

    depth: int | None
    agent: str
    cost: float


@dataclass(frozen=True)
class Intervener:
    """What an agent, in one part, cost a card: how many assignments of it, and their cost together."""

    part: Part
    agent: str
    count: int
    cost: float


def part_of(depth: int | None) -> Part:
    """The part a spend plays on a card: its handler (the assignments it owns), a delegation (those below them, at any depth: the
    stewards of its board and its states are no part of it, they belong to the board), or a session given to it by hand (the part
    `sub-cards` is not a spend: `interveners` adds it)."""
    return "direct" if depth is None else "handler" if depth == 0 else "delegation"


def interveners(spends: Iterable[Spend], sub_cards: Sequence[float] = ()) -> list[Intervener]:
    """The spends by part then by agent (a delegation to each agent delegated to has a line of its own), the handler's first, then
    the delegations', then the hand's; the dearest first within a part. A parent card adds one last part, its `sub_cards` (what each
    cost, one level: ADR 0069), none for a card with none. Their costs add up to the spends' and the sub-cards'."""
    by: dict[tuple[Part, str], list[float]] = {}
    for s in spends:
        by.setdefault((part_of(s.depth), s.agent), []).append(s.cost)
    if sub_cards:
        by[("sub-cards", "")] = list(sub_cards)
    rows = [Intervener(part, agent, len(c), round(sum(c), 6)) for (part, agent), c in by.items()]
    return sorted(rows, key=lambda i: (PARTS.index(i.part), -i.cost, i.agent))


@dataclass(frozen=True)
class Served:
    """A session of an agent that worked on a card: the agent (its role), the session, its status and when it started."""

    agent: str
    session: str
    status: str
    started_at: str


class Lent(Protocol):
    """A session of a card or of one of its delegations, as the card's activity and its turns read it: `SessionView` and
    `SessionState` both are."""

    @property
    def id(self) -> str: ...
    @property
    def name(self) -> str: ...
    @property
    def label(self) -> str: ...
    @property
    def title(self) -> str: ...
    @property
    def owner(self) -> str: ...
    @property
    def role(self) -> str: ...
    @property
    def status(self) -> str: ...
    @property
    def started_at(self) -> str: ...
    @property
    def ended_at(self) -> str | None: ...
    @property
    def pending(self) -> int: ...
    @property
    def pending_since(self) -> str: ...
    @property
    def held_why(self) -> str: ...
    @property
    def held_at(self) -> str: ...
    @property
    def tree_active(self) -> int: ...
    @property
    def tree_pending(self) -> int: ...
    @property
    def busy(self) -> bool: ...
    @property
    def tree_cost_usd(self) -> float: ...
    @property
    def failure(self) -> str: ...
    @property
    def cut_at(self) -> str: ...


def _assigned(sessions: Iterable[Lent], handler_agent: str, only_working: bool) -> list[tuple[str, str]]:
    """`(agent, session)` of the roles of the sessions an assignment owns (not one given to the card by hand) besides the handler, each agent
    once on its newest session, the first to come first (its first session, then its id); `only_working` keeps the sessions that start or
    run, or whose tree works."""
    first: dict[str, Lent] = {}
    newest: dict[str, Lent] = {}
    for s in sorted(sessions, key=lambda s: (s.started_at, s.id)):
        if s.owner.partition(":")[0] != "assignment" or not s.role or s.role == handler_agent:
            continue
        if only_working and not (s.status in ("starting", "running") or s.tree_active > 0):
            continue
        first.setdefault(s.role, s)
        newest[s.role] = s
    return [(a, newest[a].id) for a in first]


def agents_at_work(sessions: Iterable[Lent], handler_agent: str) -> list[tuple[str, str]]:
    """The agents at work on a card besides its handler, as `(agent, session)`: a session an assignment owns that starts or runs, or whose
    tree works, puts its role at work. Each agent once, on its newest session at work."""
    return _assigned(sessions, handler_agent, True)


def participants(sessions: Iterable[Lent], handler_agent: str) -> list[tuple[str, str]]:
    """Every agent that took part in a card besides its handler, as `(agent, session)`, at work or finished: the roles of all the sessions
    its assignments own, each once on its newest session, the first to come first."""
    return _assigned(sessions, handler_agent, False)


@dataclass(frozen=True)
class Worker:
    """An agent that intervened on a card: its newest session there, that session's status, and how many sessions of it worked."""

    agent: str
    session: str
    status: str
    interventions: int


def workers(served: Iterable[Served]) -> list[Worker]:
    """The agents that intervened on a card, one each, the first to come first: the status and the session are its newest's, and its
    interventions are its sessions that worked there (a session rotated or restarted counts again; its lines do not)."""
    by: dict[str, list[Served]] = {}
    for s in sorted(served, key=lambda s: (s.started_at, s.session)):
        by.setdefault(s.agent, []).append(s)
    return [Worker(agent, mine[-1].session, mine[-1].status, len(mine)) for agent, mine in by.items()]


def served(links: Iterable[tuple[int, str, bool]]) -> dict[str, tuple[list[int], bool]]:
    """What each agent serves, from the links `(card, agent, working)` of live cards: its cards, each once and in order, and whether any
    of its links works (a session of it runs). An agent that serves nothing is not there."""
    cards: dict[str, set[int]] = {}
    at_work: set[str] = set()
    for card, agent, working in links:
        cards.setdefault(agent, set()).add(card)
        if working:
            at_work.add(agent)
    return {agent: (sorted(found), agent in at_work) for agent, found in cards.items()}


class Held(Protocol):
    """An assignment reached below an owner, as the lines of an agent's work read it: `Reached` is one."""

    @property
    def key(self) -> str: ...
    @property
    def parent(self) -> str: ...
    @property
    def depth(self) -> int: ...
    @property
    def role(self) -> str: ...
    @property
    def thread(self) -> str: ...
    @property
    def sessions(self) -> Sequence[Lent]: ...


@dataclass(frozen=True)
class WorkLine:
    """A session of an agent on a board, as the work of the agent reads it (card 171): `kind` is `card` (under a live card), `post`
    (a steward's relief, `post` its label: the thread it was born with) or `talk` (a conversation); `card` the number, 0 when none."""

    session: str
    kind: Literal["card", "post", "talk"]
    card: int
    post: str
    delegated: bool
    working: bool
    awaits: bool
    since: str
    said: str


def work_lines(found: Iterable[tuple[str, Sequence[Held]]], agent: str, busy: Callable[[Lent], bool]) -> list[WorkLine]:
    """The sessions `agent` holds for these owners (`card:<n>` or `board:<id>`, each with every assignment it reaches, of any role, so
    that a delegation finds its root), not archived. A line under a card is a `card` one, delegated below depth 0; under a board, a thread
    `talk` is a `talk`, any other a `post`, and a delegation below it takes its root's post. The work first, the conversations last; in
    each, what works, the most recent, the card's number. A thread is read, a name never."""
    lines: list[tuple[bool, WorkLine]] = []
    for owner, reached in found:
        by_key = {a.key: a for a in reached}
        for a in reached:
            if a.role != agent:
                continue
            root = a
            while root.parent and root.parent in by_key:
                root = by_key[root.parent]
            ref = owner.partition(":")[2]
            on_card = owner.startswith("card:")
            kind: Literal["card", "post", "talk"] = "card" if on_card else "talk" if root.thread == "talk" else "post"
            for s in (x for x in a.sessions if not getattr(x, "archived", False)):
                lines.append(
                    (
                        kind == "talk",
                        WorkLine(
                            session=s.id,
                            kind=kind,
                            card=int(ref) if on_card else 0,
                            post=root.thread if kind == "post" else "",
                            delegated=a.depth > 0,
                            working=busy(s),
                            awaits=bool(getattr(s, "awaits", False)),
                            since=str(getattr(s, "started_at", "")),
                            said=str(getattr(s, "said", "")),
                        ),
                    )
                )
    lines.sort(key=lambda x: (x[1].card, x[1].session))
    lines.sort(key=lambda x: x[1].since, reverse=True)
    lines.sort(key=lambda x: (x[0], not x[1].working))
    return [w for _, w in lines]


TargetKind = Literal["target-cost", "target-lead", "target-stay"]
TARGET_PROOF: dict[str, TargetKind] = {"cost": "target-cost", "lead": "target-lead", "stay": "target-stay"}


@dataclass(frozen=True)
class Proof:
    """What says a summons was told, once it was: the entry told (`key`: a state and its `state_at`; None: a card told it waits is told its turn, no
    more told it waits) under its `kind`: `line`, `wake`, `children` (the mother's `state_at` and the states of the gates open that read her
    sub-cards), `lost` (the numbers of the blockers said lost). The task stewards' proofs (`watch`, `target-*`) are Board's (card 410, T3)."""

    kind: Literal["line", "wake", "children", "lost", "owed", "follow"]
    key: tuple[str, ...] | None


Wake = Callable[[str, Caller], bool]  # text, caller -> told: whom a card entering a state is told to (a post: the composition root's)


@dataclass(frozen=True)
class Summons:
    """What the pass tells about a card, once per entry: `text`, to its handler or by `wake`, and the `proof` kept when it was told."""

    card: CardEntry
    text: str
    proof: Proof
    wake: Wake | None = None


def announced(
    by_id: Mapping[int, CardEntry],
    lines: Mapping[str, StateLine],
    told: Mapping[int, tuple[str, ...]],
    aside: Iterable[int],
) -> list[Summons]:
    """What each card in line at a state is told once, its rank and who holds the place, and what a card that waited and has a place
    now is told (its turn): `told`, where each was last told it waits; `aside`, the cards put aside, told nothing."""
    away = set(aside)
    out: list[Summons] = []
    for state, line in lines.items():
        for id in line.queue:
            c = by_id[id]
            if id in away or told.get(id) == (state, c.state_at):
                continue
            holders = ", ".join(map(str, line.placed))
            why = "l'état est en pause" if line.paused else f"la carte {holders} y a sa place"
            text = (
                f"Ta carte {id} « {c.title} » est en file à l'état {state} : {why}, tu es n° {line.rank(id)}. "
                "Ne rebase rien, ne lance rien de long : tu seras prévenue quand ce sera ton tour."
            )
            out.append(Summons(c, text, Proof("line", (state, c.state_at))))
        for id in line.placed:
            if id in told and id not in away and told[id] == (state, by_id[id].state_at):
                c = by_id[id]
                text = f"À toi : la place de ta carte {id} « {c.title} » à l'état {state} est libre. L'état a avancé pendant que tu attendais : mets ta branche à jour avant de continuer."
                out.append(Summons(c, text, Proof("line", None)))
    return out


@dataclass(frozen=True)
class Route:
    """To whom an answer is told: `kind` `handler` (the card's), `post` (the stage steward of `state`, whoever holds it) or `assignment`
    (`name`, an agent that holds no stage post). `key`: the author's assignment, empty for the handler (what the answer line keeps as `for`)."""

    kind: Literal["handler", "post", "assignment"] = "handler"
    state: str = ""
    name: str = ""
    key: str = ""


def answer_route(session: str, reach: Collection[str], held: tuple[str, str, str, str] | None, board: str) -> Route:
    """To whom the answer to a line written by `session` goes (an answer is told to whom asked): to the stage steward's post when the
    author holds one of `board` (`stage:<state>`), to its assignment when it holds another, and to the handler when the author is in its
    reach (`reach`: the sessions of the handler and its delegations) or is not known (`held` None: key, name, owner and thread of its
    assignment)."""
    if held is None or session in reach:
        return Route()
    key, name, owner, thread = held
    if owner == f"board:{board}" and thread.startswith("stage:"):
        return Route("post", thread.removeprefix("stage:"), name, key)
    return Route("assignment", "", name, key)


def line_told(label: str, to: int, text: str) -> str:
    """What a line written to a card's journal says to whoever it is told to: its kind's `label`, the place it answers (`to`, 0: none),
    and its `text`. What `Cards.write` composes, and what an answer not received is told again as."""
    return f"{label}{f', ligne {to}' if to else ''} : {text}"


RECEIPT_S = 300
"""How long an answer waits to be taken up before the Director is told it was not received, and how long a receipt stays once it was."""


@dataclass(frozen=True)
class Receipt:
    """Where an answer stands: `step` (`sent`, `read`, `resumed`), when it is lost (`lost_at`, empty when it cannot be) and until when its
    receipt is shown after the resumption (`until`, empty before it)."""

    step: Literal["sent", "read", "resumed"]
    lost_at: str = ""
    until: str = ""


def receipt(at: str, read_at: str, resumed_at: str, running: bool) -> Receipt:
    """The receipt of the answer given at `at` to a recipient: `sent` once it is written and routed, `read` when a run of the recipient
    started at `read_at` (at or after `at`; empty: none did), `resumed` when the recipient wrote on the card at `resumed_at`. An answer
    is lost `RECEIPT_S` after it was given, unless it was resumed or the recipient is in a run (it may be reading it); a resumed one is
    shown `RECEIPT_S` more."""
    if resumed_at:
        return Receipt("resumed", "", shifted(resumed_at, RECEIPT_S))
    return Receipt("read" if read_at else "sent", "" if running else shifted(at, RECEIPT_S))


def woken(
    board: str,
    live: Sequence[CardEntry],
    told: Mapping[int, tuple[str, ...]],
    wake: Callable[[str], Wake | None],
    aside: Iterable[int] = (),
) -> list[Summons]:
    """What each card that entered a state that wakes someone (`wake`: a post, for the request that enters its board's `cadrage`) is
    told to them once per entry, in the order they entered, with how to read it; none for a card put aside (`aside`), due once it resumes."""
    out: list[Summons] = []
    away = set(aside)
    tellers: dict[str, Wake | None] = {}
    for c in sorted(live, key=lambda c: (c.state_at, c.id)):
        if c.id in away or told.get(c.id) == (c.state, c.state_at):
            continue
        if c.state not in tellers:
            tellers[c.state] = wake(c.state)
        if (tell := tellers[c.state]) is not None:
            text = f"La requête {c.id} « {c.title} » t'attend sur le board {board}. Relis-la : `debussy card show --id {c.id}`."
            out.append(Summons(c, text, Proof("wake", (c.state, c.state_at)), wake=tell))
    return out


def position(c: CardEntry) -> tuple[str, str, str]:
    """Where a followed card stands, as a follower is told of it: its state, when it entered it, when it was archived (empty: it is not)."""
    return (c.state, c.state_at, c.archived_at or "")


def followed(pairs: Iterable[tuple[CardEntry, CardEntry, tuple[str, str, str]]], aside: Iterable[int]) -> list[Summons]:
    """What each follower is told, once, of the card it follows (card 531): to its handler, the passage from where it was last told (`told`,
    a position) to where the card is, a fact and a pointer. `pairs`: (follower, followed, told), in the order of (follower, followed); none
    for a follower archived or put aside (`aside`: told by the pass after its resumption, from the first position to the last) nor for a
    position told already."""
    away = set(aside)
    out: list[Summons] = []
    for follower, card, told in pairs:
        now = position(card)
        if follower.archived_at is not None or follower.id in away or now == told:
            continue
        state = card.state or "-"
        was = told[0] or "-"
        head = f"La carte {card.id} « {card.title} » "
        if now[2] != told[2]:
            what = f"a été archivée, à l'état {state}" if now[2] else f"est sortie des archives, à l'état {state}"
        elif was == state:
            what = f"a changé d'état et est revenue à {state}"
        else:
            what = f"est passée de {was} à {state}"
        text = f"{head}{what} : `debussy card show --id {card.id}`."
        out.append(Summons(follower, text, Proof("follow", (str(card.id), *now))))
    return out


def still_followed(followed: Iterable[tuple[CardEntry, str, int]]) -> list[tuple[CardEntry, Literal["", "failed", "archived"]]]:
    """The followed cards a follower's tile still says (card 640), each with how it was lost: none once done with success; `failed` when
    it ended otherwise, `archived` when it was put away before any end. The lost first, then the least advanced, then the lowest number.
    `followed`: (card, how it finished, the rank of its state on its own board)."""
    kept: list[tuple[bool, int, int, CardEntry, Literal["", "failed", "archived"]]] = []
    for card, outcome, rank in followed:
        if outcome == "success":
            continue
        lost: Literal["", "failed", "archived"] = "failed" if outcome == "failure" else "archived" if card.archived_at else ""
        kept.append((not lost, rank, card.id, card, lost))
    return [(card, lost) for *_, card, lost in sorted(kept, key=lambda k: k[:3])]


def reunited(
    mothers: Sequence[tuple[CardEntry, Sequence[tuple[str, str, str]]]],
    told: Mapping[int, tuple[str, ...]],
    aside: Iterable[int],
) -> list[Summons]:
    """What each parent or blocked card alive is told, once, when a gate that reads its linked cards opens (ADR 0069, D7 bis; card 641): to
    its handler, the data and where to read it, no verdict. `mothers`: each with the gates open now that read them (`CycleRules.reunion`:
    state, label, what it asks); one message per card names those not told yet, the proof (`state_at`, each state told with its `Pass._opened` mark, sorted) keeping every
    one, so a gate is told once in an entry (a new sub-card makes those of the sub-cards news again, card 642); `told`: where each was told; `aside`: the cards put aside, told nothing (a later pass tells it
    once it resumes)."""
    away = set(aside)
    out: list[Summons] = []
    for mother, gates in sorted(mothers, key=lambda m: m[0].id):
        if not gates or mother.id in away:
            continue
        before = told.get(mother.id, ())
        said = before[1:] if before[:1] == (mother.state_at,) else ()
        # each gate once per entry, whatever else opens or stops being news: so a blocker reopened, then back, wakes nobody again
        # (accepted limit, card 641); a link posed since marks the gate anew (`Pass._opened`)
        ordered = sorted(g for g in gates if g[0] not in said)
        if not ordered:
            continue
        key = (mother.state_at, *sorted({*said, *(g[0] for g in ordered)}))
        names = " et ".join(f"« {label} »" for _, label, _ in ordered)
        one = len(ordered) == 1
        what = ordered[0][2] if one else " ; ".join(f"« {label} » : {what}" for _, label, what in ordered)
        text = (
            f"{'La gate' if one else 'Les gates'} {names} de ta carte {mother.id} « {mother.title} » "
            f"{'est ouverte' if one else 'sont ouvertes'} : {what}. Relis-la : `debussy card show --id {mother.id}`."
        )
        out.append(Summons(mother, text, Proof("children", key)))
    return out


def linked_told(child: CardEntry, old: CardEntry | None, new: CardEntry | None) -> list[tuple[CardEntry, str]]:
    """What a change of parent card tells (card 642), each card with its message: `child`, the parent card it had (`old`) and the one
    it has now (`new`), None when it has none."""

    def show(card: CardEntry) -> str:
        return f"`debussy card show --id {card.id}`."

    said, mine = f"Ta carte {child.id} « {child.title} »", f"La carte {child.id} « {child.title} »"
    if new:
        out = [(child, f"{said} est désormais une sous-carte de la carte {new.id} « {new.title} » : {show(child)}")]
        out.append((new, f"{mine} est désormais une sous-carte de ta carte {new.id} « {new.title} » : {show(new)}"))
    else:
        assert old
        out = [(child, f"{said} n'est plus une sous-carte de la carte {old.id} : {show(child)}")]
    if old:
        out.append((old, f"{mine} n'est plus une sous-carte de ta carte {old.id} « {old.title} » : {show(old)}"))
    return out


def orphaned(cards: Sequence[tuple[CardEntry, Sequence[int]]], said: Mapping[int, tuple[str, ...]], aside: Iterable[int]) -> list[Summons]:
    """What each blocked card alive is told when a card that blocks it will not arrive (card 641), once per blocker: the proof keeps every
    one ever said. `cards`: each with those lost now (`CycleRules.lost`); `aside`: told nothing, as in `reunited`."""
    away = set(aside)
    out: list[Summons] = []
    for card, lost in sorted(cards, key=lambda m: m[0].id):
        known = said.get(card.id, ())
        new = [str(n) for n in lost if str(n) not in known]
        if not new or card.id in away:
            continue
        who = f"la carte {new[0]} qui la bloque est fermée ou archivée, elle n'arrivera pas"
        if len(new) > 1:
            who = f"les cartes {', '.join(new)} qui la bloquent sont fermées ou archivées, elles n'arriveront pas"
        text = f"Carte {card.id} « {card.title} » : {who}. Relis-la : `debussy card show --id {card.id}`."
        out.append(Summons(card, text, Proof("lost", (*known, *new))))
    return out


def arrived_since(own: Iterable[Entry], theirs: Iterable[Sequence[Entry]], lifts: Callable[[str], bool]) -> bool:
    """Whether the cards that block a card opened its gate (card 641): one of them arrived after the card's last own line, `own`. `theirs`:
    the `state` lines of each, in order; it arrived at the first of the last run of states that `lifts`. So a Go given, or a link taken off,
    once they had arrived tells nothing."""
    last = max((e.id or 0 for e in own), default=0)
    for lines in theirs:
        arrived = 0
        for e in reversed(lines):
            if not lifts(e.text):
                break
            arrived = e.id or 0
        if arrived > last:
            return True
    return False


def owed_key(c: CardEntry, pieces: Sequence[tuple[str, str, int]]) -> tuple[str, ...]:
    """The key a card at rest is told what it owes at (card 461): when it entered its state, then `line:label` of each piece, sorted;
    it moves only when the card's journal does. `owing` and what reads the cards owed (`Pass._owing`) hold it alike."""
    return (c.state_at, *sorted(f"{after}:{label}" for _, label, after in pieces))


def owing(
    resting: Sequence[tuple[CardEntry, Sequence[tuple[str, str, int]]]],
    told: Mapping[int, tuple[str, ...]],
    aside: Iterable[int],
) -> list[Summons]:
    """What each card at rest that owes a piece is told, once, to its handler: what waits for each piece and the line it must follow, a
    fact and a pointer, no order (ADR 0017, A12). `resting`: each with its pieces (`CycleRules.owed`: what waits, label, line); the key
    (`owed_key`) moves only when the card's journal does, so it cannot loop; `told`: where each was told; `aside`: the cards put aside,
    told nothing."""
    away = set(aside)
    out: list[Summons] = []
    for c, pieces in sorted(resting, key=lambda m: m[0].id):
        if not pieces or c.id in away:
            continue
        key = owed_key(c, pieces)
        if told.get(c.id) == key:
            continue
        what = " ; ".join(
            f"« {awaits} » attend « {label} »" + (f" déposé après la ligne {after}" if after else "")
            for awaits, label, after in sorted(pieces)
        )
        out.append(
            Summons(
                c, f"Ta carte {c.id} « {c.title} » est au repos : {what}. Relis-la : `debussy card show --id {c.id}`.", Proof("owed", key)
            )
        )
    return out


class Keyed(Protocol):
    """What a figure's key reads of a card: its type, its state and when it entered it (a `CardEntry`, or Board's `SignalCard`)."""

    @property
    def type(self) -> str: ...
    @property
    def state(self) -> str: ...
    @property
    def state_at(self) -> str: ...


def target_key(measure: str, c: Keyed) -> tuple[str, ...]:
    """What a figure over its target is told by (ADR 0078): the card's type for its cost and its lead, which the type that changes
    rearms; its state and `state_at` for its stay, which each entry in a state rearms."""
    return (c.state, c.state_at) if measure == "stay" else (c.type,)


def missed(c: CardEntry, told: Mapping[str, tuple[str, ...]]) -> list[str]:
    """The measures (`cost`, `lead`, `stay`) the pass judged `c` over their target and whose proof still holds (`told`: its keys, by proof
    kind): a type changed or a state entered again is no more the entry judged."""
    return [m for m, kind in TARGET_PROOF.items() if told.get(kind) == target_key(m, c)]


def waits_for_the_director(word: str, failure: str) -> bool:
    """Whether a card waits for the Director, from its activity (ADR 0023): it `asks` an answer, `awaits` a verdict, or `failed` with a
    `failure` (its handler's run was stopped for a tool it lacks; no other failure is his). The one rule of « what waits for you »: the
    sidebar's badge, a board's header and a card's page all count by it."""
    return word in ("asks", "awaits") or (word == "failed" and bool(failure))


def split_counts(pieces: Iterable[tuple[str, str]]) -> tuple[int, int, int]:
    """What a split's bar says (ADR 0069), from its sub-cards not archived, each as (its outcome, its activity word): how many are done
    (at an end state, whatever its outcome: a closed card counts), how many in all, and how many wait for the Director (`asks` or
    `awaits`). An archived sub-card is left out by the caller: it is out of the split's counts."""
    seen = list(pieces)
    return sum(1 for o, _ in seen if o), len(seen), sum(1 for _, w in seen if w in ("asks", "awaits"))


def split_drawn(mother_open: bool, members: Iterable[int], read: Container[int]) -> bool:
    """Whether a board draws a split (ADR 0069): its parent card is neither archived nor at an end state (`mother_open`), and one of its
    sub-cards (`members`, not archived) is among the cards read."""
    return mother_open and any(m in read for m in members)


def grouped(on_path: bool, ended: bool) -> bool:
    """Whether a sub-card of a drawn split is shown in its group (ADR 0069): it stands on its type's path and not at an end state; the
    others are drawn as any card."""
    return on_path and not ended
