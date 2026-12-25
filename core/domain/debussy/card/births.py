"""births: what `Cards.create` is asked, the birth of a card, one type per way of being born (`views.Born`). Pure.

    NewCard(title="Le tableau", board="self")        a card created by hand: its title or its brief, its board, its type, its files
    Arm(board="self", group="backlog", issue=12)     a card armed from an issue of one of its board's groups
    Learn("lead", Learning(among="all"))             an agent made to learn: a card of the instance's own board (ADR 0042, D8)
    NewRequest(text="…", asked_from="board:self")    a request for an evolution: a card of the instance's own board (ADR 0101)
    RoutineRun("self", "hygiene")                    a routine's card opened now, whatever holds the routine back (ADR 0041)

A `NewCard` or an `Arm` may carry the login of the Director it is born in the name of (`director`; a session may not: `permitted`); the
entry keeps it and `Cards._add` hands it to `d.born_director`, which holds the rule once (card 424).

The five share a tail and not a head: each has its own rule, held here, and all end as a `Newborn`, the entry `Cards.create` writes
in one transaction before it starts its handler. `permitted(birth, caller)` says who may ask one (a learning is the Director's
alone); then each birth's rule makes its entry from what the service read first, the lock released: `plain` (nothing read),
`armed` (its group's issues on GitHub now), `learning` (the instance's own board, the brief Agent composes, the agent's name),
`origin` then `requested` (the place a request is asked from, its form; the own board), `of_routine` (the routine its board
declares). The reads and the write are the service's. A sub-card is no birth of its own: it is a `plain` one whose `NewCard` names its `parent`."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass, field

from debussy.agent import Learning, Tuned
from debussy.card import model as d
from debussy.card.board import Routine, checked_id, checked_state
from debussy.card.board import Source as IssueSource
from debussy.card.model import CardEntry
from debussy.card.views import Arm, Ask, Born, CardView, NewCard, NewRequest, Pulled
from debussy.git import Issue, Pull
from debussy.kernel.caller import Caller, is_director
from debussy.kernel.clock import seconds
from debussy.kernel.errors import invalid, refused
from debussy.kernel.text import checked_title, clipped_title, duration, opening_title
from debussy.session import Attachment, check_files


@dataclass(frozen=True)
class Learn(Born[CardView]):
    """An agent (its id) made to learn from the assignments `learning` chooses (ADR 0042, D8): the Director's act alone."""

    agent: str
    learning: Learning = field(default_factory=Learning)


@dataclass(frozen=True)
class RoutineRun(Born[CardView]):
    """The card of a routine its board declares (`routine`, its id), opened now (ADR 0041): nothing holds it back, neither its
    interval, its card in flight, the quota, the places, the switch nor the pause. The interval counts from it."""

    board: str
    routine: str


@dataclass(frozen=True)
class Chooser:
    """A card a routine opened, whose session arms (card 670): its number, its board, its routine's id, and that routine as the
    board declares it now (None: it does no more)."""

    card: int
    board: str
    routine: str
    declared: Routine | None


@dataclass(frozen=True)
class Newborn:
    """A card about to be born, what every birth comes to: its entry (no number yet), the type asked of its board (empty: its
    first), what the Director asks for its next step, whether its title is derived from its brief, the files kept with its brief."""

    entry: CardEntry
    type: str = ""
    ask: Ask | None = None
    provisional: bool = False
    files: Sequence[Attachment] = ()
    branch: tuple[str, str, str] | None = None
    state: str = ""
    warning: str = ""
    blocked_by: Sequence[int] = ()
    parent: int = 0
    why: str = ""


def picking(req: Arm, by: Chooser) -> Arm:
    """What the card of a routine may arm: an issue of the group its routine's `arms` names, into its type, on its board, its reason
    said in one line. The group and type left unsaid are the routine's. ROUTINE_ARMS for anything else, WHY for the reason."""
    arms = by.declared.arms if by.declared else None
    if arms is None:
        raise refused("ROUTINE_ARMS", f"la routine {by.routine} n'arme rien : son board ne lui donne pas `arms`")
    group, type, why = req.group.strip() or arms.group, req.type.strip() or arms.type, req.why.strip()
    if (req.board.strip(), group, type) != (by.board, arms.group, arms.type):
        raise refused(
            "ROUTINE_ARMS",
            f"la routine {by.routine} arme une issue du groupe « {arms.group} » du board {by.board}, en carte « {arms.type} »",
        )
    if not why or len(why.splitlines()) > 1 or len(why) > d.LINE_MAX:
        raise invalid("WHY", f"une carte de routine dit pourquoi elle arme une issue : une ligne, {d.LINE_MAX} caractères au plus")
    return req.model_copy(update={"group": group, "type": type, "why": why})


def permitted(birth: Born[object], caller: Caller) -> None:
    """Making an agent learn is the Director's; fixing the Director of a new card (`director`) is not a session's: a session's card is born
    in its own card's name (card 424). Every other birth is free to any caller (creating a card is free: ADR 0047, D4)."""
    if isinstance(birth, Learn) and not is_director(caller):
        raise refused("DIRECTOR", "seul le Directeur fait apprendre un agent, depuis sa page (ADR 0042, D8)")
    if isinstance(birth, NewCard | Arm | Pulled) and birth.director.strip() and caller.kind == "session":
        raise refused("DIRECTOR", "une session ne fixe pas le Directeur d'une carte : elle naît au nom de la sienne")


def plain(req: NewCard, caller: Caller, tuned: Tuned | None = None) -> Newborn:
    """A card created by hand: a title, or one derived from its brief (provisional); a well-formed board and state; a type only on a
    board; files within Session's bounds, refused before anything is written. `tuned`: what Agent retained of its tuning (the form's
    values), of which only what holds is kept on the card; what its harness does not hold is a line of its journal."""
    title = checked_title(req.title)
    derived = not title
    if derived and not (title := opening_title(req.brief, at=d.PROVISIONAL_MAX)):
        raise invalid("TITLE", "une carte se crée avec un titre ou une demande")
    board = checked_id(req.board) if req.board.strip() else ""
    state = checked_state(req.state) if req.state.strip() else ""
    if req.type.strip() and not board:
        raise invalid("TYPE", "une carte sur aucun board n'a pas de type : c'est son board qui déclare ses types de carte")
    check_files([len(f.data) for f in req.files])
    kept = req.tuning.model_copy(update={k.key: "" for k in tuned.cleared}) if req.tuning and tuned else req.tuning
    entry = CardEntry(
        title,
        "",
        brief=req.brief.strip(),
        board=board,
        state=state,
        requester=caller,
        director=req.director.strip(),
        tuning=kept.model_dump_json(exclude_defaults=True) if kept else "",
    )
    warning = unheld(tuned) if tuned else ""
    return Newborn(entry, req.type, req.ask, derived, req.files, warning=warning, blocked_by=req.blocked_by, parent=req.parent)


def unheld(tuned: Tuned) -> str:
    """The line of a card's journal that says what the harness of its tuning does not hold of its agent's file (card 353); empty when it holds it all."""
    words = {
        "pattern": "motif refusé {}",
        "connector": "connecteur {}",
        "hook": "hook {}",
        "relief": "relève au seuil de contexte",
        "plugin": "plugin {}",
    }
    said = [words[u.kind].format(u.name) for u in tuned.unheld]
    name = next((h.name or h.harness for h in tuned.harnesses if h.harness == tuned.harness), tuned.harness)
    return f"⚠ non tenu par {name} : {', '.join(said)}" if said else ""


def _joined(text: str, added: str) -> str:
    return "\n\n".join(x for x in (text, added) if x)


def armed(req: Arm, board: str, source: IssueSource, issues: Sequence[Issue], caller: Caller, by: Chooser | None = None) -> Newborn:
    """A card armed from an issue: the issue must be in its group now (`issues`, just read on GitHub); its title (one line, clipped)
    and its text, followed by the `brief` the arming adds, become the card's, which keeps the issue it comes from. Armed by a
    routine's card (`by`, `req` held by `picking`), it keeps that card, its routine and the reason."""
    found = next((i for i in issues if i.number == req.issue), None)
    if found is None:
        g = source.group
        raise refused(
            "NOT_IN_GROUP",
            f"l'issue #{req.issue} de {source.repository} n'est pas dans le groupe « {g.label} » ({g.criteria}) : fermée, réassignée ?",
        )
    ref = d.issue_ref(source.repository, found.number)
    title = clipped_title(found.title) or ref
    return Newborn(
        CardEntry(
            title,
            "",
            brief=_joined(found.body.strip(), req.brief.strip()),
            board=board,
            requester=caller,
            issue=ref,
            director=req.director.strip(),
            routine=by.routine if by else "",
            picked_by=by.card if by else 0,
        ),
        req.type,
        why=req.why if by else "",
    )


def located(address: str, repositories: Sequence[tuple[str, str]]) -> tuple[str, str, int]:
    """The pull request a typed address names, in a repository of the board (`repositories`: each its id and its `owner/name`): the
    repository's id, its name as the board declares it, and the number. No repository said: the default (the first). INVALID `PULL` for
    an address that is none, INVALID `REPOSITORY` for a repository the board does not have."""
    said, number = d.pull_address(address)
    found = next((r for r in repositories if r[1].casefold() == said), None) if said else next(iter(repositories), None)
    if found is None:
        held = ", ".join(r[1] for r in repositories) or "aucun"
        raise invalid("REPOSITORY", f"la PR {address.strip()} n'est pas d'un dépôt du board ({held})")
    return found[0], found[1], number


def pull_refusal(pull: Pull, ref: str) -> tuple[str, str] | None:
    """Why a pull request cannot be taken up, as a code and its words: from a fork, closed, merged, with no head; None when it may (a draft may)."""
    if pull.cross:
        return "FORK", f"la PR {ref} vient d'un fork : pousser sur un fork demande des droits que Debussy ne gère pas"
    if pull.state == "merged":
        return "MERGED", f"la PR {ref} est fusionnée : on n'arme pas une carte depuis une PR fermée"
    if pull.state != "open":
        return "CLOSED", f"la PR {ref} est fermée : la rouvrir se fait sur GitHub, ce n'est pas un armement"
    if not pull.head:
        return "HEAD", f"la PR {ref} ne dit pas sa branche de tête : la carte n'aurait rien où pousser"
    return None


def pulled(req: Pulled, board: str, repo: tuple[str, str], number: int, pull: Pull, caller: Caller) -> Newborn:
    """A card armed from a pull request, read on GitHub now (`pull`, at `number` of the board's repository `repo`: its id and its
    `owner/name` as the board declares it): refused when `pull_refusal` says so. Its title (one line, clipped) and its text, followed
    by the `brief` the arming adds, become the card's, which keeps the pull request and declares its head and base in that repository
    as its branch (`Newborn.branch`)."""
    ref = d.pull_ref(repo[1], number)
    if (refused_by := pull_refusal(pull, ref)) is not None:
        raise refused(*refused_by)
    entry = CardEntry(
        clipped_title(pull.title) or ref,
        "",
        brief=_joined(pull.body.strip(), req.brief.strip()),
        board=board,
        requester=caller,
        pull=ref,
        director=req.director.strip(),
    )
    return Newborn(entry, req.type, branch=(repo[0], pull.head, pull.base), state=req.state.strip())


def learning(req: Learn, board: str, brief: str, name: str, caller: Caller) -> Newborn:
    """A learning's card: on the instance's own board, its brief Agent's (`brief`, data only), titled with the agent's `name`, the
    agent kept on it (`learns`) and the card asked from it (`agent:<id>`, as a request is: ADR 0101)."""
    title = clipped_title(f"Apprendre : {name}")
    return Newborn(CardEntry(title, "", brief=brief, board=board, requester=caller, learns=req.agent, asked_from=f"agent:{req.agent}"))


def origin(req: NewRequest) -> tuple[str, str]:
    """A request as it may be made, before anything is read: a text (or cards to review, of a board), and the place it is asked from
    read into its kind and its reference (its form only: that the place exists is for the brick that knows it)."""
    if not req.text.strip() and not req.last:
        raise invalid("TEXT", "une demande d'évolution se dit en quelques mots : son texte est vide")
    kind, ref = d.asked_from(req.asked_from)
    if req.last and kind != "board":
        raise invalid("ORIGIN", f"les dernières cartes sont celles d'un board : « {req.asked_from} » n'en est pas un")
    return kind, ref


@dataclass(frozen=True)
class Ended:
    """An ended card a request has reviewed: how it ended (`outcome`, and its state's `label`), from when to when, at what cost."""

    id: int
    title: str
    type: str
    outcome: str
    label: str
    born: str
    ended: str
    cost_usd: float


@dataclass(frozen=True)
class Review:
    """What a request has reviewed: a board (its id and name) and its last ended cards, the latest first."""

    board: str
    name: str
    cards: Sequence[Ended]


def requested(req: NewRequest, board: str, caller: Caller, review: Review | None = None) -> Newborn:
    """A request's card: on the instance's own board, its text its brief, its title provisional, from the text, its files kept, where
    it was asked from kept on it. A `review` follows the text in the brief, and without a text gives the title; refused (NOTHING)
    when it has no card."""
    brief = req.text.strip()
    title, derived = opening_title(brief, at=d.PROVISIONAL_MAX), bool(brief)
    if review is not None:
        if not review.cards:
            raise refused("NOTHING", f"le board « {review.name} » n'a terminé aucune carte : rien à relire")
        if not derived:
            n = len(review.cards)
            many = "sa dernière carte" if n == 1 else f"ses {n} dernières cartes"
            title = clipped_title(f"Apprendre de {many} : {review.name}")
        brief = _joined(brief, _reviewed(review))
    entry = CardEntry(title, "", brief=brief, board=board, requester=caller, asked_from=req.asked_from)
    return Newborn(entry, provisional=derived, files=req.files)


def _reviewed(review: Review) -> str:
    """The part of a brief that lists a review's cards: data and a path, never a command (ADR 0017, A12)."""
    lines = [
        f"- carte {c.id} « {c.title} » : {c.type}, {'réussie' if c.outcome == 'success' else 'en échec'} ({c.label}), "
        f"{duration(int(seconds(c.born, c.ended)))}, ${c.cost_usd:.2f}"
        for c in review.cards
    ]
    return "\n".join([f"Le board à relire : « {review.name} » (`boards/{review.board}.toml`)", "", *lines])


def of_routine(board: str, r: Routine, caller: Caller) -> Newborn:
    """A routine's card: born as any card of its board, of the routine's type, title and brief, the routine kept on it."""
    return Newborn(CardEntry(r.title, "", brief=r.brief, board=board, requester=caller, routine=r.id), r.type)
