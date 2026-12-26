"""board: the noun of the Board brick. Each verb parses its options, calls `Boards`, prints the view.

    debussy board create --name N [--brief B | --brief-file F] [--repository OWNER/NAME] [--clone PATH] [--json]
        a board initiated, in an instance only: the system emits its id (ADR 0076: none is typed, two boards may bear the same name),
        its Board Steward, the agent of the board, is born in the instance's repository and writes `boards/<id>.toml` from the brief;
        the pass then registers the board. Its repository is the instance's Product unless --repository names another; --clone
        designates the path of its clone. Prints `creating <id> « <name> »: <outcome> <session> run <n>`: the id is what every other
        command asks for (`--id`)
    debussy board check --file F [--json]
        F read as a board: its name and its states, or its first mistake with its place (exit 2)
    debussy board show --id ID [--definition | --workflow | --card-type TYPE] [--json]
        a board: its states (where a card is born, whence each is entered, what it takes), its columns, its clone, its steward, or
        why its active definition no longer reads, and its journal (what happened to it, oldest first, each line signed);
        --definition prints the active definition's text; --workflow its states (whence each is entered, what it takes) and its card
        types, in words; --card-type TYPE one card type in words (what its cards carry, what their journal takes; "" the first):
        what the handler of a card reads at the start of its assignment
    debussy board file --id ID [--json]
        its file beside its active definition: same, changed (adopted at the next pass), invalid (and why) or missing
    debussy board list [-q TEXT] [--limit N] [--offset N] [--json]
        the boards in the order of the instance's `[[groups]]` (by id without any; each row says its group `[name]` and `(self)` for
        the instance's own board; `unreadable`: its active definition no longer reads), then the files of the folder that are no
        board yet, and why
    debussy board edit --id ID --file F [--json]
        the board's definition becomes F's text: checked whole, written to its file and adopted; a mistake is refused (exit 2) with
        its place, and nothing changes
    debussy board type --id ID --type T [--label L] [--brief B | --brief-file F] [--json]
        a card type asked of the board: its steward is told to write it in the board's file, which the pass then adopts
    debussy board note --id ID (--file F | TEXT…) [--json]
        a line of the board's journal, signed by the session that writes it: what its steward sees or decides (never the Director)
    debussy board incident --id ID [--cause WORD] [--card N] (--file F | TEXT…) [--json]
        a snag of the frame (board, environment, instance) in the board's journal, signed by the session that met it, with its cause (one
        word) and the card it met it on (never the Director: he tells the steward, who records it); refused: exit 2 for a cause that is
        not one word or a card that is not a number from 1
    debussy board tell --id ID [--lot L] [--conversation N | --new] (--prompt-file F | TEXT…)
        say TEXT to the board's steward, the agent the board owns (`board:<id>`, of the role its file names); the first message makes it born;
        with --lot, to the steward of that lot (card 598): the agent of `[lots] steward`, in one of the lot's conversations (--new,
        --conversation: card 635); exit 1 for a lot the board has not or a conversation the lot has not, exit 3 for a board with no such post (NO_LOT_STEWARD) or a lot that is not open (LOT_NOT_OPEN)
    debussy board designate --id ID [--path PATH] [--repository RID] [--json]
        the path of the clone of the board's repository (--repository: its id in the board; default: the default one) on this machine,
        absolute; without --path, none: Debussy's, in the instance's runtime
    debussy board delete --id ID [--yes] [--json]
        the board deleted whole: its cards (journals, deposits and files with them), its file, its settings; its sessions are
        archived, never destroyed. Not undone, so without --yes it only says what would go (exit 2); the Director's; refused for a post's
        board
    debussy board queue-share --id ID [--value N] [--json]      how many of the board's jobs the queue lets run at once (0: none); the Director's
    debussy board capacity --id ID [--state S] [--value N] [--pause | --resume] [--json]
        how many of the board's cards may work at once: --value N sets it (0: no limit), without it only says it, with the cards at
        work and those that wait their turn; --pause holds the board (it starts no card in line and opens no routine, the cards at
        work finish, its capacity untouched) until --resume; with --state S, how many may be at that state, and --pause holds that
        state (no card is placed at it that was not there); this machine's, kept by the ledger, never in the board's file
    debussy board preset --id ID [--name N] [--json]
        the presets of pace the board's file declares (ADR 0054); with --name N, one applied at once: the capacity of the board and of
        its states and the states paused that it names (the others resumed), never the board's pause; says the turns like capacity
    debussy board stewards --id ID [--json]
        what watches the board: its task stewards and stage stewards, each with its post, status, cost, the steward of each (its session, cost, last words, the cards it keeps and the try each is at, n of N), the cards and the next due card
    debussy board steward on|off --id ID --post P [--json]
        the steward's post (`watch`, `stage:<state>`) switched on again, or off, on this machine: off, it is told nothing, and what is due
        is told once it is back on; kept by the ledger, never in the board's file; exit 1 for a post the board does not declare
    debussy board steward relieve --id ID --post P [--name N] --reason WHY [--json]
        the steward of the post relieved now (card 80): a new one told what its former kept; --name picks a task steward; the Director's,
        a reason required; exit 3 while it works (WORKING) or its post is off (OFF), 1 for a post or a steward not born
    debussy board routines --id ID [--json]
        the routines the board declares (ADR 0041), each where it is: its interval, the card it last opened and when, when it is due
        next, whether it is on, and what holds it back now (the pause, its card in flight, its interval, the board not empty, the quota, the places)
    debussy board routine run --id ID --routine R [--json]
        the routine's card opened now, whatever holds it back, written as who runs it (the Director outside a session)
    debussy board routine on --id ID --routine R [--json]
    debussy board routine off --id ID --routine R [--why LINE] [--json]
        the routine switched on again, or off, on this machine: off, the pass opens none of its cards; kept by the ledger, never in the
        board's file
    debussy board group --id ID --group G [--label L] [--state open|closed|all] [--assignee LOGIN] [--milestone M] [--status S]
                        [--labels A [--labels B …]] [--repository RID] [--json]
    debussy board group --id ID --group G --pulls [--labels A [--labels B …]] [--assignee LOGIN] [--repository RID] [--json]
        a pull request group instead (card 442): the open pull requests that carry all its labels (--labels is repeated; without --labels: every open pull request, 100 at most),
        assigned to anyone unless --assignee says; no milestone, no status, no state (exit 2); `debussy card pulls` lists them
        one of the board's issue groups set, a card may be armed from (`debussy card arm`): the issues of one of its repositories (--repository:
        its id in the board; default: the default one; exit 2 for one it does not have) by their
        filters (assignee: @me by default, "" for anyone; --labels: the issues carry all of them); this machine's, kept by the ledger, never in the board's file
    debussy board ungroup --id ID --group G [--json]
        one of the board's issue groups removed
    debussy board lot --id ID --name N [--goal TEXT] [--landed | --abandoned | --open] [--json]
        one of the board's lots set (card 568): a release target the board declares, by its name (40 characters at most, unique once
        folded: case and accents ignored) and its goal (600 at most; left out, kept). A new lot is born open. --landed lands it, --abandoned
        gives it up, --open reopens it, its cards staying on it: the Director's alone (exit 3 for a session; exit 2 for two of them). Kept by the ledger, never in the board's file
    debussy board rename-lot --id ID --name N --to M [--json]
        one of the board's lots renamed, whatever its state, its goal, cards (archived ones too) and conversations following: the Director's
        alone (exit 3 for a session); exit 1 when the board has no lot N, exit 3 when another lot holds M once folded (LOT_TAKEN), exit 2
        for a name that is no lot's. An open lot's steward is told both names (a message that did not go is said, exit 0); no card's
        handler is told, and the journals keep the former name
    debussy board unlot --id ID --name N [--json]
        one of the board's lots removed (exit 1 when it has none, exit 3 when it carries a card, an archived one too)
    debussy board sync
        the engine's pass over the boards' folder: a new valid file is registered, a valid edited one adopted

A card is put on a board at its creation (`debussy card create --board ID`) and moved with `debussy card state`: its board admits the
move or refuses it (exit 3; exit 2 for a state it does not declare)."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Annotated

import typer

from debussy.board import (
    FUNCTIONS,
    ApplyPreset,
    BoardDetail,
    BoardLineView,
    BoardListing,
    BoardView,
    CloneView,
    Describe,
    FileView,
    GroupIssues,
    IssueGroups,
    IssueGroupView,
    Lots,
    LotView,
    NewBoard,
    NewIncident,
    NewRecruit,
    NewType,
    PresetView,
    QueueShareView,
    Recruit,
    Removal,
    Routines,
    RoutineState,
    SetCapacity,
    SetLot,
    SetPause,
    SetQueueShare,
    Stewards,
)
from debussy.card import RoutineRun, StateLineView, TurnsView
from debussy.cycle import AWAITS, CardTypeView, StateView
from debussy.kernel.errors import invalid
from debussy_cli import wiring
from debussy_cli.common import Json, caller_of, guarded, named, output, read_text, titled, told_line

app = typer.Typer(
    help="Boards: ask for one, check a definition, read, list, edit, set its look, tell its steward, note its journal, its clone, its issue groups, its capacity, its routines.",
    no_args_is_help=True,
)

Id = Annotated[str, typer.Option("--id", help="A board: its id, the name of its file.")]
File = Annotated[Path | None, typer.Option("--file", help="The board's definition, a TOML file.")]


def state_line(s: StateView) -> str:
    line = f"  {'*' if s.start else ' '} {s.id:<16} {s.label}"
    if s.sources is not None:
        line += f"  ← {', '.join(s.sources) or 'nowhere'}"
    if s.when:
        line += f"  if {s.when}"
    if s.end:
        line += f"  (end: {s.end})"
    return line


def board_text(b: BoardView) -> str:
    lines = [f"{b.id}  « {b.name} »  by {b.requester_name}  updated {b.updated_at}"]
    if b.problem:
        lines += [f"unreadable: its active definition no longer reads ({b.problem})", "repair its file; its steward can help"]
        return "\n".join(lines)
    if b.description:
        lines.append(b.description)
    lines.append(f"icon {b.icon}, " + (f"color {b.color}" if b.color else "no color"))
    if b.is_self:
        lines.append("the instance's own board (self)")
    if b.group:
        lines.append(f"group {b.group}")
    lines += ["states (* where a card is born, ← whence it may come, (end) where it is done):", *(state_line(s) for s in b.states)]
    if [c.states for c in b.columns] != [[s.id] for s in b.states]:
        lines += [f"column {c.id} « {c.label} »: {', '.join(c.states)}" for c in b.columns]
    for t in b.types:
        lines += type_lines(t)
    if not b.types:
        lines.append("no card type yet: the board takes no card (debussy board type asks its steward for one)")
    if b.activity.first != AWAITS or b.activity.late:
        late = f", late after {b.activity.late} min awaiting the Director" if b.activity.late else ""
        lines.append(f"activity: {b.activity.first} first{late}")
    lines += [
        f"repository {r.repository} (the instance's Product)"
        if r.product
        else f"repository {r.id} {r.repository}" + (" (default)" if r.default else "") + (f": {r.role}" if r.role else "")
        for r in b.repositories
    ]
    if not b.repositories:
        lines.append("repository none")
    for r in b.recipes:
        where = f" ({r.repository + ':' if r.repository else ''}{r.cwd})" if r.cwd or r.repository else ""
        ready = f", ready {every_text(r.ready // 60)}" if r.ready else ""
        lines.append(
            f"recipe {r.id} « {r.label} »: {' '.join(r.argv)}{where}{ready}; cited by "
            + ", ".join(f"{u.type}/{u.artifact}" for u in r.cited_by)
        )
    lines += [f"issue group {g.id} « {g.label} »: {g.criteria}{group_repository(g)}" for g in b.issues]
    lines += [f"pull group {g.id} « {g.label} »: {g.criteria}{group_repository(g)}" for g in b.pulls]
    if b.lots_meaning:
        lines.append("what a lot means: " + b.lots_meaning.replace("\n", "\n  "))  # indented: not to read as lot lines
    lines += lot_lines(b.lots)
    lines += [f"routine {r.id} « {r.label} »: a card every {every_text(r.every)}" for r in b.routines]
    if b.watch:
        agents = named(b.watch.steward.agent, b.watch.steward.agent_name)
        lines.append(f"watch: {agents} keep {b.watch.pool} card(s) each, told of one stalled for {every_text(b.watch.stalled)}")
    if b.capacity:
        lines.append(f"capacity {b.capacity} card(s) at work at once")
    if b.paused:
        lines.append("paused: it starts no card in line and opens no routine (debussy board capacity --id ID --resume)")
    return "\n".join(lines)


def group_repository(g: IssueGroupView) -> str:
    """Whose issues a group reads, said when it is not the default repository's."""
    return f" (repository {g.repository})" if g.connected else ""


def lot_lines(lots: list[LotView]) -> list[str]:
    return [
        f"lot {x.name} ({x.state})"
        + (f": {x.goal}" if x.goal else "")
        + (f"{', ' if x.goal else ': '}{x.cards} card{'s' * (x.cards > 1)}" if x.cards else "")
        for x in lots
    ]


def lots_text(x: Lots) -> str:
    untold = [f"the lot's steward was not told: {x.untold}"] if x.untold else []
    return "\n".join((lot_lines(x.lots) or [f"{x.board}: no lot"]) + untold)


def groups_text(x: IssueGroups) -> str:
    return "\n".join([f"{g.id} « {g.label} »: {g.criteria}{group_repository(g)}" for g in x.groups] or [f"{x.board}: no issue group"])


def type_lines(t: CardTypeView) -> list[str]:
    """A card type: what a card of it carries (artifacts, decisions, journal kinds) and its handler, a line each."""
    own = "".join(f"; {s} ← {', '.join(w) or 'nowhere'}" for s, w in t.sources.items())
    lines = [f"type {t.id} « {t.label} »: {' → '.join(t.states)}{own}"]
    if t.artifacts:
        lines.append("  artifacts: " + ", ".join(a.id for a in t.artifacts))
    for x in t.decisions:
        options = ", ".join(o.id + (" (green)" if o.green else "") + (" (note)" if o.note else "") for o in x.options)
        on = f" on {', '.join(x.on)}" if x.on else ""
        lines.append(f"  decision {x.id} « {x.label} »{on}: {options}")
    for k in t.journal:
        lines.append(f"  journal {k.id} « {k.label} »" + (f" (by {k.by})" if k.by else ""))
    if t.handler:
        lines.append(f"  handler: each card is given one, its agent {named(t.handler.agent, t.handler.agent_name)}")
    return lines


def line_text(x: BoardLineView) -> str:
    """A line of the journal on one line: a text written on several is joined."""
    tags = ", ".join(f"{k} {v}" for k, v in (("cause", x.cause), ("card", x.card)) if v)
    return f"{x.at}  {x.actor_name:<20} {x.kind:<8} {' '.join(x.text.split())}{f' ({tags})' if tags else ''}".rstrip()


def clone_text(c: CloneView, named: bool = False) -> str:
    """A clone on a line; `named`: it says whose repository it is (a board with several)."""
    of = f" {c.repository}" if named and c.repository else ""
    if not c.path:
        return f"clone{of}: nowhere (no instance, no path designated)"
    whose = "designated" if c.designated else "in the runtime"
    return f"clone{of} {c.path} ({whose}): {'there' if c.present else 'not there yet'}"


@app.command()
@guarded
def create(
    name: Annotated[str, typer.Option(help="Its name, what the console shows: the system emits its id.")],
    brief: Annotated[str, typer.Option(help="What the board is for: its states, what it takes to enter them…")] = "",
    brief_file: Annotated[Path | None, typer.Option("--brief-file", help="Read the brief from this file.")] = None,
    repository: Annotated[
        str,
        typer.Option(
            help="The repository its cards move forward, owner/name (default: the Product); its file gets it as its default `[\\[repositories]]`."
        ),
    ] = "",
    clone: Annotated[str, typer.Option(help="The path of its clone, absolute (default: in the runtime).")] = "",
    as_json: Json = False,
) -> None:
    """Initiate a board: its id is emitted, its Board Steward, an agent of the board, is born and writes its file in the instance's repository."""
    brief = read_text(brief_file) if brief_file else brief
    req = NewBoard.model_validate({"name": name, "brief": brief, "repository": repository, "clone": clone})
    debussy = wiring.debussy()
    made = debussy.boards.create(req, caller_of(debussy))
    output(
        made,
        as_json,
        lambda t: f"creating {t.board} « {req.name.strip()} »: {t.outcome} {t.name}" + (f" run {t.n}" if t.n else ""),
    )


def recruit_text(r: Recruit) -> str:
    """A line of the team `board show` lists: the agent, whether it is at work, its cards in progress (the reliefs it holds are not said),
    then its posts, or its department when it holds none (nothing if it says none)."""
    what = "; ".join(f"{FUNCTIONS[p.function]} {p.post}".strip() for p in r.posts) or r.department
    progress = f", {r.cards} card{'s' if r.cards > 1 else ''} in progress" if r.cards else ""
    return f"  {titled(r.agent_name, r.title)} ({r.agent}){', at work' if r.working else ''}{progress}{f': {what}' if what else ''}"


@app.command()
@guarded
def check(file: File = None, as_json: Json = False) -> None:
    """Read a file as a board: its name and states, or its first mistake (exit 2)."""
    if file is None:
        raise invalid("FILE", "give --file")
    text = read_text(file)
    output(
        wiring.debussy().boards.check(text),
        as_json,
        lambda c: f"ok « {c.name} »: {' → '.join(c.states)} (born in {c.start})",
    )


@app.command()
@guarded
def show(
    id: Id = "",
    definition: Annotated[bool, typer.Option("--definition", help="Print the active definition's text.")] = False,
    workflow: Annotated[bool, typer.Option("--workflow", help="Print the board's states and card types, in words.")] = False,
    card_type: Annotated[
        str | None,
        typer.Option("--card-type", help='Print one card type in words: what its cards carry, what their journal takes ("": the first).'),
    ] = None,
    as_json: Json = False,
) -> None:
    """A board: its states, columns, clone, steward and journal; or its workflow, or one card type, in words."""
    if definition + workflow + (card_type is not None) > 1:
        raise invalid("SHOW", "give one of --definition, --workflow, --card-type")
    boards = wiring.debussy().boards
    if workflow:
        output(boards.workflow(_needed(id)), as_json, lambda w: w.text)
        return
    if card_type is not None:
        output(boards.card_type(_needed(id), card_type), as_json, lambda g: g.text)
        return

    def text(d: BoardDetail) -> str:
        if definition:
            return d.definition.rstrip()
        lines = [board_text(d.board), *(clone_text(c, len(d.clones) > 1) for c in d.clones)]
        if d.board.steward is None:
            lines.append("steward: no steward (steward = false)")
        else:
            lines.append(f"steward {d.steward.name} {d.steward.status}" if d.steward else "steward: none yet (debussy board tell)")
        talks = boards.steward_conversations(d.board.id)
        if len(talks) > 1 or any(c.archived for c in talks):
            lines += ["conversations:", *(f"  {c.name}{' (archived)' if c.archived else ''}" for c in talks)]
        if recruits := boards.recruits.on_board(d.board.id):
            lines += [
                "recruits:",
                *(recruit_text(r) for r in recruits),
            ]
        scope = f"board:{d.board.id}"
        page = wiring.debussy().journal.page(scope)
        lines += [
            "journal:",
            *(
                f"  {x.at}  {x.actor_name:<20} {x.kind:<8} {' '.join(x.text.split())}".rstrip()
                + (f": {x.note}" if x.note else "")
                + (f" ({x.about})" if x.about else "")
                for x in page.lines
                if x.owner == scope
            ),
        ]
        return "\n".join(lines)

    output(boards.get(_needed(id)), as_json, text)


@app.command("file")
@guarded
def file_(id: Id = "", as_json: Json = False) -> None:
    """A board's file beside its active definition: same, changed (adopted at the next pass), invalid (and why) or missing."""

    def text(f: FileView) -> str:
        return f"file {f.path or '-'}: {f.status}" + (f" ({f.problem})" if f.problem else "")

    output(wiring.debussy().boards.file(_needed(id)), as_json, text)


@app.command("list")
@guarded
def list_(
    query: Annotated[str, typer.Option("--query", "-q", help="Only the boards whose id or name contains this text.")] = "",
    limit: Annotated[int, typer.Option(min=0, help="At most N boards (0: all).")] = 0,
    offset: Annotated[int, typer.Option(min=0, help="Skip the first N boards.")] = 0,
    as_json: Json = False,
) -> None:
    """The boards, in the instance's order of groups (by id without any), and the files that are no board yet; `board show` says a board whole."""

    def text(listing: BoardListing) -> str:
        rows = [
            f"{b.id:<20} {'unreadable' if b.problem else f'{len(b.states)} state(s)':>11}  {b.name}"
            + (f"  [{b.group}]" if b.group else "")
            + ("  (self)" if b.is_self else "")
            + (f"  [model {b.model}]" if b.model else "")
            for b in listing.boards
        ]
        rows += [f"-- {len(listing.boards)} of {listing.total} board(s)"]
        rows += [f"not a board: {u.path}: {u.problem}" for u in listing.unloaded]
        return "\n".join(rows)

    output(wiring.debussy().boards.list(query=query, limit=limit, offset=offset), as_json, text)


@app.command()
@guarded
def edit(id: Id = "", file: File = None, as_json: Json = False) -> None:
    """Replace a board's definition with a file's text, checked whole; a mistake changes nothing."""
    if file is None:
        raise invalid("FILE", "give --file")
    debussy = wiring.debussy()
    output(debussy.boards.edit(_needed(id), read_text(file), caller_of(debussy)), as_json, lambda b: f"edited {b.id} « {b.name} »")


@app.command()
@guarded
def recruit(
    id: Id = "",
    agent: Annotated[
        str, typer.Option(help="An agent the instance declares that is not of the team (without: list those it could recruit.)")
    ] = "",
    as_json: Json = False,
) -> None:
    """List the agents a board could recruit, or with `--agent` add one to its team (`[board] recruits`) (checked whole: a refusal changes nothing)."""
    debussy = wiring.debussy()
    key = _needed(id)
    if not agent:
        found = debussy.boards.recruits.recruitable(key)
        text = "\n".join(
            titled(r.agent_name, r.title) if r.agent_name == r.agent else f"{titled(r.agent_name, r.title)} ({r.agent})" for r in found
        )
        typer.echo(json.dumps([r.model_dump() for r in found], indent=2) if as_json else text)
        return
    output(
        debussy.boards.recruits.recruit(key, NewRecruit(agent=agent), caller_of(debussy)),
        as_json,
        lambda b: f"recruited {agent} into {b.id}",
    )


@app.command()
@guarded
def dismiss(
    id: Id = "",
    agent: Annotated[
        str, typer.Option(help="A recruit of the team, listed in `[board] recruits` (a holder of a post is not dismissed.)")
    ] = "",
    as_json: Json = False,
) -> None:
    """Remove an agent from a board's team (`[board] recruits`), as an edit is: checked whole, a refusal changes nothing."""
    if not agent:
        raise invalid("AGENT", "give --agent")
    debussy = wiring.debussy()
    output(
        debussy.boards.recruits.dismiss(_needed(id), agent, caller_of(debussy)),
        as_json,
        lambda b: f"dismissed {agent} from {b.id}",
    )


@app.command("set")
@guarded
def set_(
    id: Id = "",
    name: Annotated[str | None, typer.Option(help="Its name.")] = None,
    description: Annotated[str | None, typer.Option(help="What it is for, as the board's page shows it.")] = None,
    icon: Annotated[str | None, typer.Option(help="Its icon, one Debussy knows (empty: the default).")] = None,
    color: Annotated[str | None, typer.Option(help="Its colour, one Debussy knows (empty: none).")] = None,
    as_json: Json = False,
) -> None:
    """Change a board's name, description, icon or colour alone, in its file; what is not given stays as it is."""
    debussy = wiring.debussy()
    req = Describe(name=name, description=description, icon=icon, color=color)
    output(debussy.boards.describe(_needed(id), req, caller_of(debussy)), as_json, lambda b: f"set {b.id} « {b.name} »")


@app.command("type")
@guarded
def type_(
    id: Id = "",
    type: Annotated[str, typer.Option("--type", help="The card type: its id, a word.")] = "",
    label: Annotated[str, typer.Option(help="Its label (default: its id).")] = "",
    brief: Annotated[str, typer.Option(help="What the type is for: its path, when to choose it…")] = "",
    brief_file: Annotated[Path | None, typer.Option("--brief-file", help="Read the brief from this file.")] = None,
    as_json: Json = False,
) -> None:
    """Ask the board for a card type: its steward writes it in the board's file."""
    req = NewType.model_validate({"id": type, "label": label, "brief": read_text(brief_file) if brief_file else brief})
    debussy = wiring.debussy()
    told = debussy.boards.ask_type(_needed(id), req, caller_of(debussy))
    output(told, as_json, lambda t: f"type {req.id.strip()}: {t.outcome} {t.name}" + (f" run {t.n}" if t.n else ""))


@app.command()
@guarded
def tell(
    text: Annotated[list[str] | None, typer.Argument(help="What to say (words joined); or --prompt-file.")] = None,
    id: Id = "",
    prompt_file: Annotated[Path | None, typer.Option("--prompt-file", help="Read what to say from this file.")] = None,
    conversation: Annotated[str, typer.Option("--conversation", help="The conversation to speak in, by its name (archived or not).")] = "",
    new: Annotated[bool, typer.Option("--new", help="Begin another conversation with the steward.")] = False,
    lot: Annotated[
        str, typer.Option("--lot", help="Speak to the steward of this lot of the board instead, in one of its conversations.")
    ] = "",
    as_json: Json = False,
) -> None:
    """Say something to the board's steward, an agent the board owns, in one of its conversations (by default the newest not archived;
    the first message makes it born); with --lot, to the steward of a lot, in one of its own."""
    body = read_text(prompt_file) if prompt_file else " ".join(text or [])
    debussy = wiring.debussy()
    told = debussy.boards.tell(_needed(id), body, caller_of(debussy), conversation=conversation, new=new, lot=lot)
    output(told, as_json, told_line)


@app.command()
@guarded
def talk(
    text: Annotated[list[str] | None, typer.Argument(help="What to say (words joined).")] = None,
    id: Id = "",
    agent: Annotated[str, typer.Option(help="A recruit of the team, as `board show` lists it.")] = "",
    conversation: Annotated[str, typer.Option("--conversation", help="The conversation to speak in, by its name (archived or not).")] = "",
    new: Annotated[bool, typer.Option("--new", help="Begin another conversation with the recruit.")] = False,
    as_json: Json = False,
) -> None:
    """Say something to a recruit of a board, in one of its conversations about it (by default the newest not archived; the first
    message opens it): it reads the board, held to read only. The Director's act: refused inside a session, and for an agent that is not
    of the team (its own page talks to it: `agent talk`)."""
    if not agent:
        raise invalid("AGENT", "give --agent")
    debussy = wiring.debussy()
    body = " ".join(text or [])
    told = debussy.boards.recruits.talk(_needed(id), agent, body, caller_of(debussy), conversation=conversation, new=new)
    output(told, as_json, told_line)


@app.command()
@guarded
def note(
    text: Annotated[list[str] | None, typer.Argument(help="What to note (words joined); or --file.")] = None,
    id: Id = "",
    file: Annotated[Path | None, typer.Option("--file", help="Read the note from this file.")] = None,
    as_json: Json = False,
) -> None:
    """Write a line in the board's journal, signed by who writes it."""
    body = read_text(file) if file else " ".join(text or [])
    debussy = wiring.debussy()
    output(debussy.boards.note(_needed(id), body, caller_of(debussy)), as_json, lambda x: f"noted {x.id}: {line_text(x)}")


@app.command()
@guarded
def incident(
    text: Annotated[list[str] | None, typer.Argument(help="What happened (words joined); or --file.")] = None,
    id: Id = "",
    cause: Annotated[str, typer.Option("--cause", help="Its cause: one word (a-z, 0-9, hyphens).")] = "",
    card: Annotated[str, typer.Option("--card", help="The card it was met on (a number from 1).")] = "",
    file: Annotated[Path | None, typer.Option("--file", help="Read the text from this file.")] = None,
    as_json: Json = False,
) -> None:
    """Write an incident in the board's journal, signed by the session that met it."""
    body = read_text(file) if file else " ".join(text or [])
    debussy = wiring.debussy()
    req = NewIncident(text=body, cause=cause, card=card)
    output(debussy.boards.incident(_needed(id), req, caller_of(debussy)), as_json, lambda x: f"flagged {x.id}: {line_text(x)}")


@app.command()
@guarded
def designate(
    id: Id = "",
    path: Annotated[str, typer.Option(help="The path of its clone, absolute (without: in the runtime).")] = "",
    repository: Annotated[str, typer.Option(help="The id of the repository (default: the board's default one).")] = "",
    as_json: Json = False,
) -> None:
    """Designate the path of the clone of a board's repository on this machine."""
    debussy = wiring.debussy()
    output(
        debussy.boards.designate(_needed(id), path, caller_of(debussy), repository),
        as_json,
        lambda c: clone_text(c, bool(repository)),
    )


@app.command()
@guarded
def capacity(
    id: Id = "",
    value: Annotated[int | None, typer.Option(help="How many cards may work at once, 0 for no limit (without: only say it).")] = None,
    state: Annotated[
        str, typer.Option(help="A state of the board: its capacity is how many cards may be at it at once, the others queue.")
    ] = "",
    paused: Annotated[
        bool | None, typer.Option("--pause/--resume", help="Hold the board, or with --state that state, until resumed.")
    ] = None,
    as_json: Json = False,
) -> None:
    """Set a board's capacity, or say it with the cards at work and those that wait their turn; `--pause` holds the board (it starts
    nothing new, its capacity untouched) until `--resume`. With `--state`, that state's capacity and pause (no card is placed at it
    that was not there)."""
    debussy = wiring.debussy()
    key = _needed(id)
    if paused is not None:
        debussy.boards.pace.set_pause(key, SetPause(state=state, paused=paused), caller_of(debussy))
    if value is not None:
        debussy.boards.pace.set_capacity(key, SetCapacity(value=value, state=state), caller_of(debussy))
    on = debussy.cards.reads.on_board(key)
    if state:
        output(on.state_lines.get(state, StateLineView()), as_json, lambda x: state_line_text(key, state, x))
    else:
        output(on.turns, as_json, lambda t: turns_text(key, t))


@app.command()
@guarded
def preset(
    id: Id = "",
    name: Annotated[str, typer.Option(help="One of the board's presets: applied at once (without: list them).")] = "",
    as_json: Json = False,
) -> None:
    """List a board's presets (ADR 0054), or with `--name` apply one at once: it sets the capacity of the board and of its states and
    the states paused that it names, never the board's pause. Says the turns, as `capacity` does."""
    debussy = wiring.debussy()
    key = _needed(id)
    if not name:
        output(debussy.boards.get(key).board, as_json, presets_text)
        return
    debussy.boards.pace.apply_preset(key, ApplyPreset(preset=name), caller_of(debussy))
    output(debussy.cards.reads.on_board(key).turns, as_json, lambda t: turns_text(key, t))


def preset_line(p: PresetView, b: BoardView) -> str:
    applied = f"  (applied{', then changed' if b.modified else ''})" if p.id == b.preset else ""
    return f"{p.id}  « {p.label} »{applied}"


def presets_text(b: BoardView) -> str:
    return "\n".join(preset_line(p, b) for p in b.presets) or f"{b.id}: no preset"


def share_text(x: QueueShareView) -> str:
    return f"queue share {x.board}: " + (f"{x.share} job(s) at once" if x.share else "none (only the instance's cap)")


@app.command("queue-share")
@guarded
def queue_share(
    id: Id = "",
    value: Annotated[
        int | None, typer.Option(help="How many of the board's jobs the queue lets run at once, 0 for none (without: only say it).")
    ] = None,
    as_json: Json = False,
) -> None:
    """Set a board's share of the queue (the most of its sessions' `debussy run` jobs that run at once; the instance's cap holds besides),
    or say it. The Director's: a session is refused."""
    debussy = wiring.debussy()
    key = _needed(id)
    if value is not None:
        view = debussy.boards.pace.set_queue_share(key, SetQueueShare(value=value), caller_of(debussy))
    else:
        view = QueueShareView(board=key, share=debussy.boards.pace.queue_share(key))
    output(view, as_json, share_text)


def removal_text(x: Removal) -> str:
    kept = "".join(f"\nkept, work not pushed: {path}" for path in x.kept)
    return f"deleted board {x.board}: {x.cards} card(s){kept}"


@app.command("delete")
@guarded
def delete(
    id: Id = "",
    yes: Annotated[bool, typer.Option("--yes", help="Delete it for good: without it, only say what would go.")] = False,
    as_json: Json = False,
) -> None:
    """Delete a board, its cards with it (their journals, deposits and files too), and its file; its sessions are archived.
    Not undone: without --yes it says what would go and stops. The Director's: a session is refused."""
    debussy = wiring.debussy()
    key = _needed(id)
    if not yes:
        x = debussy.boards.removal(key)
        raise invalid("YES", f"supprimer le board {x.board} emporte {x.cards} carte(s), sans retour : relancez avec --yes")
    output(debussy.boards.delete(key, caller_of(debussy)), as_json, removal_text)


def state_line_text(id: str, state: str, x: StateLineView) -> str:
    limit = f"{x.capacity} card(s) at it at once" if x.capacity else "no limit"
    line = f" in line: {', '.join(map(str, x.queue))}" if x.queue else " none in line"
    limit += ", paused" if x.paused else ""
    return f"capacity {id} {state}: {limit}; placed: {', '.join(map(str, x.placed)) or 'none'};{line}"


def turns_text(id: str, t: TurnsView) -> str:
    limit = f"{t.capacity} card(s) at work at once" if t.capacity else "no limit"
    limit += ", paused" if t.paused else ""
    line = f" in line: {', '.join(map(str, t.queue))}" if t.queue else ""
    return f"capacity {id}: {limit}; at work: {', '.join(map(str, t.active)) or 'none'};{line or ' none in line'}"


def every_text(minutes: int) -> str:
    for unit, size in (("d", 24 * 60), ("h", 60)):
        if minutes % size == 0:
            return f"{minutes // size}{unit}"
    return f"{minutes}m"


def stewards_text(x: Stewards) -> str:
    out = []
    for m in x.stewards:
        post = named(m.post.agent, m.post.agent_name)
        if m.kind == "task":
            head = f"{m.id}: task steward, post {post}, stalled {every_text(m.stalled)}, pool {m.pool}"
        else:
            who = f"archivist of {m.state} (stage steward)" if m.archiving else f"stage steward of {m.state}"
            head = f"{m.id}: {who}, post {post}, " + (f"after {every_text(m.after)}" if m.after else "on entry")
        out.append(f"{head}: {m.status}" + (f" since {m.off_since}" if m.status == "off" else ""))
        if m.agents:
            seen = (f"{a.name} ({f'session {a.current.id}, {a.current.status}' if a.current else 'no session'})" for a in m.agents)
            out.append(f"  agents: {', '.join(seen)}")
        if m.cost_usd:
            out.append(f"  cost: {m.cost_usd:.2f} USD")
        if m.held:
            out.append(f"  held back: {m.held} notice(s), told once the post is on again")
        for k in m.keepers:
            out.append(f"  steward {k.name} ({k.status + ' ' + k.session if k.session else 'no session'}), {k.cost_usd:.2f} USD")
            if k.last_said:
                out.append(f"    last said: {k.last_said.splitlines()[0][:100]}")
            for w in k.cards:
                ask = ", asks the Director" if w.asks else ""
                out.append(
                    f"    card {w.id} « {w.title} » at {w.state}: try {w.n}/{w.tries}, told {w.told_at or 'never'},"
                    f" stopped since {w.since}{ask}"
                )
        for c in m.cards:
            when = f"stalled since {c.since}" if m.kind == "task" else f"in the state since {c.since}"
            when = when if c.told else f"due at {c.at}"
            kept = f", kept by {c.kept_by}" if c.kept_by else ""
            out.append(f"  card {c.card} « {c.title} » {when}, {'told' if c.told else 'not told'}{kept}")
        if m.next_card:
            out.append(f"  next: card {m.next_card} at {m.next_at}")
    out = out or [f"{x.board}: no steward (no [watch], no stage steward)"]
    return "\n".join([*out, *([f"at work: {', '.join(x.at_work)}"] if x.at_work else [])])


def routine_text(x: RoutineState) -> str:
    r = x.routine
    asks = ", ".join(
        [*([f"quota {r.quota}"] if r.quota else []), *([f"{r.places} place(s)"] if r.places else []), *(["empty board"] if r.empty else [])]
    )
    arms = f", arms an issue of group {r.arms.group} as {r.arms.type}" if r.arms else ""
    line = f"{r.id} « {r.label} »: every {every_text(r.every)}, {'on' if x.on else 'off'}" + (f", asks {asks}" if asks else "") + arms
    line += f"; last card {x.card} at {x.last_at}, next {x.next_at}" if x.card else "; never opened a card"
    return line + (f"; held: {x.held} ({x.why})" if x.held else "; nothing holds it")


def routines_text(x: Routines) -> str:
    return "\n".join([routine_text(r) for r in x.routines] or [f"{x.board}: no routine"])


routine_app = typer.Typer(help="A board's routines: the cards it opens by itself. Run one now, switch one off or on.", no_args_is_help=True)
app.add_typer(routine_app, name="routine")
Routine = Annotated[str, typer.Option("--routine", help="The routine, by id (a word of the board's file).")]
steward_app = typer.Typer(help="A board's stewards: switch a post off or on again, on this machine.", no_args_is_help=True)
app.add_typer(steward_app, name="steward")
Post = Annotated[str, typer.Option("--post", help="The steward's post: watch, or stage:<state>.")]


@app.command()
@guarded
def stewards(id: Id = "", as_json: Json = False) -> None:
    """Say what watches a board: its task stewards and stage stewards, each with its post, status, cards and next due card."""
    output(wiring.debussy().boards.stewards.on_board(_needed(id)), as_json, stewards_text)


@steward_app.command("on")
@guarded
def steward_on(id: Id = "", post: Post = "", as_json: Json = False) -> None:
    """Switch a steward on again, on this machine: what was due while it was off is told once."""
    debussy = wiring.debussy()
    output(debussy.boards.stewards.switch(_needed(id), _post(post), True, caller_of(debussy)), as_json, stewards_text)


@steward_app.command("off")
@guarded
def steward_off(id: Id = "", post: Post = "", as_json: Json = False) -> None:
    """Switch a steward off on this machine: it is told nothing; what is due is told once it is back on. The board's file is not touched."""
    debussy = wiring.debussy()
    output(debussy.boards.stewards.switch(_needed(id), _post(post), False, caller_of(debussy)), as_json, stewards_text)


@steward_app.command("relieve")
@guarded
def steward_relieve(
    id: Id = "",
    post: Post = "",
    reason: Annotated[
        str, typer.Option("--reason", help="Why: told to the successor, and what the former session is archived with; required.")
    ] = "",
    name: Annotated[str, typer.Option("--name", help="The task steward to relieve (default: the first).")] = "",
    as_json: Json = False,
) -> None:
    """Relieve a steward now: a new one of its post takes the hand, told what its former kept, which is archived with the reason."""
    debussy = wiring.debussy()
    told = debussy.boards.stewards.relieve(_needed(id), _post(post), reason, name, caller_of(debussy))
    output(told, as_json, told_line)


@app.command()
@guarded
def routines(id: Id = "", as_json: Json = False) -> None:
    """Say a board's routines, each where it is: its last card, when it is due, what holds it back."""
    output(wiring.debussy().boards.routines.on_board(_needed(id)), as_json, routines_text)


@routine_app.command("run")
@guarded
def routine_run(id: Id = "", routine: Routine = "", as_json: Json = False) -> None:
    """Open a routine's card now, whatever holds it back (its interval, the quota, the places, the pause)."""
    debussy = wiring.debussy()
    card = debussy.cards.create(RoutineRun(_needed(id), _routine(routine)), caller_of(debussy))
    output(card, as_json, lambda c: f"opened card {c.id} « {c.title} » of the routine {c.routine}")


@routine_app.command("on")
@guarded
def routine_on(id: Id = "", routine: Routine = "", as_json: Json = False) -> None:
    """Switch a routine on again, on this machine."""
    debussy = wiring.debussy()
    output(debussy.boards.routines.switch(_needed(id), _routine(routine), True, caller_of(debussy)), as_json, routine_text)


@routine_app.command("off")
@guarded
def routine_off(
    id: Id = "",
    routine: Routine = "",
    why: Annotated[str, typer.Option("--why", help="Why, one line: kept with who switched it off, and said where the routine is.")] = "",
    as_json: Json = False,
) -> None:
    """Switch a routine off, on this machine: the pass opens none of its cards until it is switched on."""
    debussy = wiring.debussy()
    off = debussy.boards.routines.switch(_needed(id), _routine(routine), False, caller_of(debussy), why)
    output(off, as_json, routine_text)


Group = Annotated[str, typer.Option("--group", help="The issue group, by id (a word).")]


@app.command()
@guarded
def group(
    id: Id = "",
    group: Group = "",
    label: Annotated[str, typer.Option(help="What the console calls it (default: its id).")] = "",
    state: Annotated[str, typer.Option(help="The issues' state: open, closed or all.")] = "open",
    assignee: Annotated[
        str | None,
        typer.Option(help='Whom they are assigned to: a GitHub login, @me, or "" for anyone (default: @me; for pull requests, anyone).'),
    ] = None,
    milestone: Annotated[str, typer.Option(help="Their milestone's title (default: any).")] = "",
    status: Annotated[
        str, typer.Option(help="The status their GitHub Project gives them, shown first in the arming dialog (default: none).")
    ] = "",
    repository: Annotated[
        str, typer.Option(help="The id of the board's repository whose issues it reads (default: the default one).")
    ] = "",
    pulls: Annotated[
        bool, typer.Option("--pulls", help="A group of open pull requests, read by --labels (without: all of them), instead of issues.")
    ] = False,
    labels: Annotated[
        list[str] | None, typer.Option("--labels", help="A label the issues, or the pull requests, all carry (repeat it).")
    ] = None,
    as_json: Json = False,
) -> None:
    """Set one of a board's issue groups, or with --pulls one of its pull request groups (a new one, or its filters): a card may be armed from them."""
    req = GroupIssues.model_validate(
        {
            "id": group,
            "label": label,
            "state": state,
            "assignee": assignee,
            "milestone": milestone,
            "status": status,
            "repository": repository,
            "kind": "pulls" if pulls else "issues",
            "labels": labels or [],
        }
    )
    debussy = wiring.debussy()
    output(debussy.boards.issue_groups.set(_needed(id), req, caller_of(debussy)), as_json, groups_text)


@app.command()
@guarded
def lot(
    id: Id = "",
    name: Annotated[str, typer.Option(help="The lot's name, 40 characters at most (e.g. 1.9.0).")] = "",
    goal: Annotated[str | None, typer.Option(help="What the lot is for, 600 characters at most (default: kept).")] = None,
    landed: Annotated[bool, typer.Option("--landed", help="Land the lot: the Director's alone.")] = False,
    abandoned: Annotated[bool, typer.Option("--abandoned", help="Abandon the lot, its cards kept: the Director's alone.")] = False,
    reopen: Annotated[bool, typer.Option("--open", help="Reopen a landed or abandoned lot: the Director's alone.")] = False,
    as_json: Json = False,
) -> None:
    """Set one of a board's lots: a new one, its goal, or its state."""
    states = [s for s, said in (("landed", landed), ("abandoned", abandoned), ("open", reopen)) if said]
    if len(states) > 1:
        raise invalid("STATE", "one of --landed, --abandoned or --open")
    req = SetLot.model_validate({"name": name, "goal": goal, "state": next(iter(states), None)})
    debussy = wiring.debussy()
    output(debussy.boards.lots.set(_needed(id), req, caller_of(debussy)), as_json, lots_text)


@app.command()
@guarded
def rename_lot(
    id: Id = "",
    name: Annotated[str, typer.Option(help="The lot's name.")] = "",
    to: Annotated[str, typer.Option(help="Its new name, 40 characters at most, held by no other lot of the board.")] = "",
    as_json: Json = False,
) -> None:
    """Rename one of a board's lots, its cards and conversations following, an open lot's steward told to align: the Director's alone."""
    if not name:
        raise invalid("LOT", "give --name")
    debussy = wiring.debussy()
    output(debussy.boards.lots.rename(_needed(id), name, to, caller_of(debussy)), as_json, lots_text)


@app.command()
@guarded
def unlot(id: Id = "", name: Annotated[str, typer.Option(help="The lot's name.")] = "", as_json: Json = False) -> None:
    """Remove one of a board's lots."""
    if not name:
        raise invalid("LOT", "give --name")
    debussy = wiring.debussy()
    output(debussy.boards.lots.remove(_needed(id), name, caller_of(debussy)), as_json, lots_text)


@app.command()
@guarded
def ungroup(id: Id = "", group: Group = "", as_json: Json = False) -> None:
    """Remove one of a board's issue groups."""
    if not group:
        raise invalid("GROUP", "give --group")
    debussy = wiring.debussy()
    output(debussy.boards.issue_groups.remove(_needed(id), group, caller_of(debussy)), as_json, groups_text)


@app.command()
@guarded
def sync(as_json: Json = False) -> None:
    """The engine's pass over the boards' folder, and over the reliefs of their posts: one at its threshold, with messages waiting, is
    relieved (its handover in the board's journal)."""
    out = wiring.debussy().boards.sync()
    output(
        out,
        as_json,
        lambda s: (
            f"registered {', '.join(s.registered) or '-'}; adopted {', '.join(s.adopted) or '-'}"
            + (f"; relieved {', '.join(s.relieved)}" if s.relieved else "")
        ),
    )


def _needed(id: str) -> str:
    if not id:
        raise invalid("ID", "give --id")
    return id


def _post(post: str) -> str:
    if not post:
        raise invalid("STEWARD", "give --post")
    return post


def _routine(routine: str) -> str:
    if not routine:
        raise invalid("ROUTINE", "give --routine")
    return routine
