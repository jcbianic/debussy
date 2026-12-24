"""card: the noun of the Card brick. Each verb parses its options, calls `Cards`, prints the view.

    debussy card create [--title T] [--brief B | --brief-file F] [--board B] [--state S] [--type T] [--harness H] [--model M] [--effort E] [--blocked-by N …] [--parent M] [--ask TYPE[:optional] … [--for S]] [--json]
        a new card, with a title or a brief: what is asked, the board it sits on (fixed), its first state (a word). Prints `created <id> « <title> »`. --harness, --model, --effort: the tuning of its handler for this card alone, fixed at creation (ADR 0115); exit 2 on a type that does not offer it or a value that does not hold, 3 for a harness that cannot launch (its reason is printed), and says in the journal what the harness does not hold. --blocked-by (repeatable): a card of its board that blocks it (see `card block`);
        a link refused, no card is born. --parent: a card of its board it is born a sub-card of (see `card parent`), with that card's Director; its handler, the board's steward
        and the Director may; a link refused, no card is born. --ask:
        artifacts asked for its next step (or S, a step ahead), each required, or optional with `:optional` (see `card demand`)
    debussy card request TEXT [--from ORIGIN] [--json]
        a request for an evolution (ADR 0101): a card of the instance's own board, TEXT its brief, its handler started. ORIGIN says where it is
        asked from: `board:<id>`, `agent:<id>`, `card:<n>` or `instance` (the default). Prints `requested <id> « <title> » on <board>`; exit 3
        when the instance has no board `self`, exit 1 for an origin that does not exist, 2 for one of a wrong form
    debussy card split --id N --title T [--title T …] [--brief B …] [--type T …] [--json]
        the card cut into 2 to 20 sub-cards, born together on its board (ADR 0069): the n-th --brief and --type go with the n-th --title
        (none, or one per title; one --type is for all). Once, while the card is at its birth state; the Director's and its handler's
    debussy card stats --board B [--json]
        what a board has cost and delivered: the cost by window, the mean per card, the median delivery, the failure rate
    debussy card clone --board B [--repository R] [--json]
        the shape of the clone of one of the board's repositories (the default one), read from its refs, never fetched: its path, its trunk
        and its head, when it was last fetched, and its branches by side, at work (a worktree) then at rest, at most 15 drawn, each with its
        commits ahead of and behind the trunk, its upstream and its last commit, the others counted at the foot of each side; says when the
        board has no repository, its clone is not there or git does not answer. Exit 1 for a repository the board does not have
    debussy card waiting --board B [--json]
        what waits on a board, what waits for the Director first (asks, awaits, late or not), then what the machine holds, each card with
        its reason, its rank and since when
    debussy card issues --board B [--group G] [--json]
        the issues of one of the board's groups (default: its first), read on GitHub now, each with the card armed from it
    debussy card pulls --board B [--group G] [--json]
        the open pull requests of one of the board's pull groups (default: its first), read on GitHub now, each with the card that arms
        or holds it, or why it cannot be armed (FORK, ARMED, HELD…); arming one is `debussy card arm --pull`
    debussy card arm --board B --issue N [--group G] [--type T] [--why LINE] [--json]
        a card armed from the issue N of one of the board's groups: its title and text the issue's, which it keeps; from a routine's
        card (card 670), the group and type are its routine's `arms`, --why is required, and it arms one issue that never had a card;
        refused: ARMED, NOT_IN_GROUP, ROUTINE_ARMS, ARMED_ONCE, ALREADY_CARDED
    debussy card arm --board B --pull 42|#42|owner/name#42|URL [--type T] [--brief B] [--json]
        a card armed from a pull request that exists (card 442): its title and text the pull request's, followed by --brief; it keeps the pull
        request, declares its head and base as its branch (it pushes on that head), and is born at the state its type is born in;
        refused: ARMED, HELD, REPOSITORY, FORK, CLOSED, MERGED, HEAD
    debussy card show --id N [--json]
        a card: its board, state, what it is doing now (its activity, its last progress), brief, where it may go, the decisions it
        awaits and the lines of its journal that wait for an answer, its artifacts and decisions, its journal, and its assignments' sessions
        (its handler's among them)
    debussy card timeline --id N [--json]
        its journal told as time: a phase per state it went through, its time as work (its sessions' runs), the Director's wait (a
        decision only he takes, awaited) and system (the rest), what its runs cost, and what happened in each phase
    debussy card cost --id N [--json]
        what the card cost and how that splits, each way adding up to the total: by who worked (its handler, each agent it
        delegated to; the stewards of its board are not imputed to it), by model and family (estimated: the model asked for, as the run did
        not say which served it), and by phase of its timeline
    debussy card relations --id N [--json]
        who worked on the card, with whom, and what they said: the Director, its handler and each delegation in the order of their
        first exchange, one line each: its rank, name, persona · agent, state now, runs, cost, what went down (↓) and came back (↑)
        between it and the party above it, and when they first spoke
    debussy card instruments --id N [--party NAME] [--json]
        what a party used on the card, over its sessions: its tools most used first (Bash with its commands), its skills, its connectors (MCP servers, each with its tools);
        the party is the name or key of any mission of the card, an assignment (default: its handler). Read from their traces: dearer than the others
    debussy card list [--board B [--agent A] [--lot L]] [--state S] [-q TEXT] [--from ORIGIN] [--open] [-a] [--limit N] [--offset N] [--json]
        the cards not archived, newest first (-a: the archived ones too; --agent: those A serves on the board, as its count in `board show`;
        --from: the requests asked from that place; --open: neither archived nor at an end state of their board; --lot: with --board, those that
        carry that lot of the board)
    debussy card state --id N --to S [--json]
        the card's state becomes S, a word the core does not interpret; the journal says who and when
    debussy card type --id N --to T [--json]
        the card's type becomes T, one its board declares whose path holds the card's state (exit 3 otherwise); the journal says so
    debussy card lot --id N --to "<lot>" [--json]
        the lot of its board that carries the card (card 568): one of its open lots (exit 2 for another; exit 3 for a landed or abandoned one, or when
        the Director gave it and a session changes it); --to "" detaches it. Its handler is told, unless it changed it itself
    debussy card theme --id N --to "<theme>" [--json]
        the card's theme, the subject of the product it moved forward (one line, 40 characters at most; --to "" takes it away). The
        Director's theme is his alone to change (exit 3 from a session); an archived card takes one
    debussy card archive --id N [--reason R] [--json]
        out of the default lists and off its board, kept with its journal, which says who and why; its state no longer changes
    debussy card block --id N --by M [--off] [--json]
        card N waits for card M of its board (card 641), which blocks it; its own handler or the board's steward declares it, the
        Director any card, and a link the Director posed is his alone to take off; exit 3 for a link that would close a loop, exit 2
        for a card blocked by itself or by a card of another board. A link an agent posed becomes the Director's when he poses it again. `card show` says `blocked by M …`
        and `blocks N …`, and whose link is the Director's
    debussy card parent --id N (--to M | --off) [--json]
        card N becomes a sub-card of card M of its board, or changes its parent card (card 642), at any state, on one level; --off detaches
        it. The handlers of N, of its parent card and of M may, the board's steward and the Director any card; a link the Director posed is
        his alone to change (exit 3). Exit 3 too for a second level or a loop with a block; exit 2 for a card its own parent or of another
        board. The journal keeps the old one and says who
    debussy card follow --id N --on M [--off] [--json]
        card N follows card M (card 531): its handler is told, once, each passage of M (`La carte M « … » est passée de X à Y`), and its
        archiving; a message, never a barrier. Its own handler may subscribe it, the Director any card; exit 2 for a card that follows itself
        or an unknown one; `--off` ends it. `card show` says `follows M` and `followed by N`, the journal says who subscribed it
    debussy card pause --id N [--reason R] [--json]
        put the card aside (the Director's alone, exit 3 from a session): Debussy starts and tells nothing for it, what is told meanwhile is
        kept and told in one message when it resumes; a run under way finishes, and a message sent straight to its session still wakes it
    debussy card resume --id N [--json]
        back at work: its handler is told what was kept, and a card that waited takes its turn by its number
    debussy card recap --id N --file F | --show [--json]
        the recap of a finished (or archived) card: the file F, the words of whoever archives it, kept by Debussy with the figures it
        computes (cost, time, runs, artifacts) after them; the last one stands. --show: print the last one instead
    debussy card prune --id N [--json]
        the files of the card's earlier versions dropped, each type of artifact keeping its last (a link, and a deposit the Director
        commented, stay): irreversible, so only after its recap (exit 3 otherwise); unarchiving does not bring a file back. A manual
        gesture, free whatever the instance's `[archive] prune` says: that opt-in only tells the archivist to do it by itself
    debussy card unarchive --id N [--reason R] [--json]
        back in the lists and on its board, at its state, which may change again; the journal says who and why
    debussy card artifact --id N --type T --show [--version V] [--json]
        the last version (or the version V, from 1: the one a brief cites) of the type T as it was deposited: the text of each file (a header per file when there are several), where a
        capture is kept, the address of a link; refused with --file or --url; --version only with --show
    debussy card artifact --id N --type T --file F [--file F2 …] [--commit C] | --url U [--title X] | --commit C [--path P] [--interactive] [--json]
        the file F, or the https address U (a pull request, a ticket; X its title), or the commit C (a server: "ready to look at, at this
        commit", P the page it opens on, `/…`), deposited on the card as an artifact of type T (its board declares it, and its form says
        which): a file is kept by Debussy, an address stays in the journal, which says it. A server is deposited with neither file nor
        address; Debussy launches none, the Director does, in the console. A walkthrough is a file deposited with --commit, the head of the pushed
        branch: each anchor is checked against the diff there (exit 2 for one outside it, 3 for a commit that is not the branch's)
        --interactive: the deposit suspends the verdict until it is answered (exit 2 for a type its board does not declare interactive)
        T = free:<word>: a deliverable the board does not declare, a file or an address, never interactive; it opens no gate and the
        console shows it apart, « Hors déclaration ». A type without the prefix that the board does not declare is refused (exit 2)
    debussy card links --id N [--json]
        what GitHub says now of the links deposited on the card (open, merged, closed; none when it cannot say): read on demand
    debussy card decide --id N --seen S --decision D --option O [--note TEXT] [--ask TYPE[:optional] … [--for S]] [--json]
        a decision its board declares taken on the card; told to its handler. --ask: a demand written with it (see `card demand`),
        both or neither
    debussy card demand --id N --ask TYPE[:optional] … [--for S | --anytime] [--note TEXT] [--json]
        the Director's demand for a step ahead of the card (S; default: the next one of its type's path): artifacts of its type, each
        required (the board keeps the card out of the step until it is deposited after the demand) or `:optional` (asked, never in the
        way); the last demand of a step replaces the one before. --anytime: a wish, with no step and never in the way of a gate, for any
        type of the card, at any state; each --ask is optional, wishes add up. --note: a line on what you expect, told with it. Told to
        its handler (exit 3 for a session)
    debussy card write --id N --kind K [--to L] TEXT… | --file F [--json]
        a line of a kind its type declares written to its journal; told to its handler, or to whom asked when it answers a line. A kind that answers another (card show
        lists them: « answers question ») names the line it answers by its place: --to L (a line of that kind that waits for its answer)
    debussy card answer --id N --artifact L --question Q [--option O] [--note TEXT] [--closing TEXT] [--json]
    debussy card review --id N --path P [--line L] [--end-line E] [--side new|old] TEXT... [--json]
    debussy card review --id N --batch FILE [--json]
        a comment on a line of the diff of the card's branch (--side old: a removed line), on a range of consecutive lines of one side
        (--end-line: the last), or on the whole file (no --line, or --line 0: no --end-line, no --side old), or several in one go
        (--batch: a JSON file, a list of {path, line?, end_line?, side?, text}; not with --end-line), all or none, as the diff shows them now; the handler is told once, in one message, and
        nothing moves
    debussy card answer --id N --batch FILE [--closing TEXT] [--json]
        an answer to a question of the questionnaire deposited at line L of its journal (an option, a note, or both: a note alone is a
        free answer), or several in one go (--batch: a JSON file, a list of {artifact, question, option, note} or {answers, closing}), all or none, a
        journal line each; --closing: a word for the handler, a line of its own, ending the one message; it moves nothing
    debussy card tell --id N TEXT… | --prompt-file F [--json]
        a message to its handler (the first one makes it born, if it has none)
    debussy card talk --id N --with A [--conversation C] [--new] [--json] TEXT…
        a message to an agent, in one of its conversations (`debussy agent talk`), the card in its context: it is told where to read it
    debussy card relaunch --id N [--json]
        its handler asked where the card is, then to go on (born if it has none)
    debussy card progress --id N TEXT… [--json]
        where the card is, in a few words on one line: a line of its journal, the last one shown with its activity
    debussy card branch --id N [--repository R] --head H [--base B] [--json]
        the head and the base the diff of a repository is read on, when they are not `card-N` against the default branch

A card is its number (`--id 12`); its handler is an assignment it owns (`debussy assignment list --owner card:12`)."""

from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Annotated, Any

import typer
from pydantic import TypeAdapter, ValidationError

from debussy.agent import Tuning
from debussy.artifact import Mark
from debussy.card import (
    Answer,
    Answered,
    Answers,
    Arm,
    ArmableIssue,
    ArmableIssues,
    ArmablePull,
    ArmablePulls,
    Ask,
    AwaitingCards,
    BoardStats,
    Branch,
    CardActivity,
    CardCost,
    CardDetail,
    CardHead,
    CardInstruments,
    CardListing,
    CardRelations,
    CardSplit,
    Change,
    CloneBranch,
    CloneTree,
    CloneWorktree,
    Comment,
    Commented,
    Comments,
    Decide,
    Decided,
    Deposited,
    NewCard,
    NewRequest,
    Progress,
    Pulled,
    QualityTrend,
    Review,
    ReviewComment,
    Reviewed,
    Split,
    SubCard,
    Timeline,
    TimelineRow,
    TimeSplit,
    WaitingCards,
    Write,
    Written,
)
from debussy.cycle import DIRECTOR_WORDS, GateView
from debussy.kernel.errors import invalid, not_found
from debussy.kernel.text import duration
from debussy.queue import inside_a_job
from debussy.session import SessionView
from debussy_cli import wiring
from debussy_cli.common import Json, caller_of, guarded, named, output, read_text, told_line
from debussy_cli.run import follow

app = typer.Typer(
    help=(
        "Cards: create one or arm one from an issue, read, list, change its state, archive, unarchive, deposit an artifact (a file or a link), take a"
        " decision, answer a question, write to its journal, tell or relaunch its handler, say where it is."
    ),
    no_args_is_help=True,
)

Id = Annotated[str, typer.Option("--id", help="A card: its number.")]
AskTypes = Annotated[
    list[str] | None,
    typer.Option("--ask", help="An artifact type asked for a step ahead, `TYPE` (required) or `TYPE:optional`; repeat it."),
]
AskFor = Annotated[str, typer.Option("--for", help="The step the demand aims at, a state ahead of the card (default: the next one).")]
AskAnytime = Annotated[bool, typer.Option("--anytime", help="A wish: no step, each --ask optional, in the way of no gate.")]
AskNote = Annotated[str, typer.Option("--note", help="A line on what you expect of the artifacts asked.")]


def asked(ask: list[str] | None, to: str, anytime: bool = False, note: str = "") -> Ask | None:
    """The demand `--ask TYPE[:optional]` (repeated) and `--for S` make, None when nothing is asked; `--for` and `--note` go with `--ask`.
    `--anytime` makes a wish: each type is optional, and no step is named."""
    if not ask:
        if to:
            raise invalid("ASK", "--for names the step of a demand: give --ask TYPE[:optional]")
        if note or anytime:
            raise invalid("ASK", "--anytime and --note go with --ask TYPE[:optional]")
        return None
    if anytime and to:
        raise invalid("ASK", "--anytime is a wish with no step: not with --for")
    required: list[str] = []
    optional: list[str] = []
    for x in ask:
        type, _, how = x.partition(":")
        if how not in ("", "optional"):
            raise invalid("ASK", f"--ask TYPE or TYPE:optional, not {x!r}")
        (optional if how or anytime else required).append(type)
    return Ask(to=to, required=required, optional=optional, anytime=anytime, note=note)


def line(c: CardHead) -> str:
    return f"{c.id:>4}  {c.state or '-':<14} {named(c.board, c.board_name) if c.board else '-':<12} {c.title}" + (
        "  archived" if c.archived_at else ""
    )


def split_lines(s: CardSplit, card: int, by_director: bool = False) -> list[str]:
    """A card's split as `card show` tells it (ADR 0069): the parent card says how many sub-cards ended and how many await the Director,
    then a line per sub-card; a sub-card says its parent card."""
    if card != s.parent:
        return [f"Parent: {s.parent} « {s.title} »" + (", posed by the Director" if by_director else "")]
    waiting = f", {s.waiting} {'awaits' if s.waiting == 1 else 'await'} the Director" if s.waiting else ""
    return [
        f"Sub-cards: {s.done} of {s.total} ended{waiting}",
        *(f"  {x.id}  « {x.title} »  {x.state or '-'}  {x.word}" + (f"  finished: {x.outcome}" if x.outcome else "") for x in s.cards),
    ]


TALLY = {
    "verified": "verified",
    "to_see": "to see",
    "contested": "contested",
    "unproven": "without proof",
    "unmeasured": "not measured",
    "promised": "promised",
}


WHY = {"fast": "fast suite", "unreadable": "unreadable report", "baseless": "no reference", "no_patch": "no patch line"}


def contract_line(d: CardDetail) -> list[str]:
    """What a card's contract promises, in one line (card 308): the criteria and the proofs promised. None, no line: no framing carries one."""
    c = d.contract
    if c is None:
        return []
    line = f"contract: {c.criteria} {'criterion' if c.criteria == 1 else 'criteria'} · {c.promised} {'proof' if c.promised == 1 else 'proofs'} promised"
    if c.promise is not None:
        p = c.promise
        line += (
            f" · {c.tickets} {'ticket' if c.tickets == 1 else 'tickets'}"
            f" · promise: {p.bricks} {'brick' if p.bricks == 1 else 'bricks'}, {p.edges} {'edge' if p.edges == 1 else 'edges'}, "
            f"{p.interfaces} {'interface' if p.interfaces == 1 else 'interfaces'}"
        )
    if c.structure:
        line += " · structure: " + ", ".join(f"{n} {x}" for x, n in c.structure.items())
    if c.judged and c.tally:  # the contract is judged at the validation: no count before
        line += " · rows: " + ", ".join(f"{c.tally[k]} {w}" for k, w in TALLY.items() if k in c.tally)
        if "off" in c.tally:
            line += f" · {c.tally['off']} off contract"
    return [line]


def measure_lines(d: CardDetail) -> list[str]:
    """A card's measure as `card show` tells it (ADR 0072): `not measured yet` when it has none, else where it comes from (when, which
    commit, the suite, the reference: `reference and suite not recorded` for a line written before) and a line per metric, in the fixed order, `card` (its delta) then `repo`, each
    `absent` when the measure does not give it, `unchanged` when it gives an empty reading (a structure that did not move)."""

    def reading(figures: list[Any] | None) -> str:
        if figures == []:
            return "unchanged"
        return "  ".join(f"{f.name} {f.value}" for f in figures) if figures else "absent"

    def named(files: list[str]) -> str:
        return f" ({', '.join(files)})" if files else ""

    def headline(r: Any) -> str:
        """The head the brick gave, as the CLI words it: the raw figure, `0`, `unchanged`, or `absent` and its cause."""
        if r.reads == "absent":
            return f"absent ({WHY[r.why]})" if r.why else "absent"
        return "unchanged" if r.reads == "unchanged" else str(r.head)

    if d.measure is None:
        return ["measure: not measured yet"]
    m = d.measure
    suite = f"{m.suite} suite" if m.suite else ""
    if not m.suite:
        provenance = "reference and suite not recorded"
    else:
        provenance = f"{suite} \u00b7 {f'against card {m.reference}' if m.reference is not None else 'no reference'}"
    head = f"measure: measured {m.at} \u00b7 {m.commit}{', uncommitted' if m.dirty else ''} \u00b7 {provenance}"
    rows = [f"  {r.metric:<13} {headline(r)}  card: {reading(r.card)}{named(r.files)}  repo: {reading(r.repo)}" for r in m.rows]
    if ranges := [
        f"{r.metric} {u.low:.1f}\u2013{u.high:.1f} (n {u.n})"
        if u.low is not None and u.high is not None
        else f"{r.metric}: insufficient history ({u.n}/{u.need})"
        for r in m.rows
        if (u := r.usual)
    ]:  # the ranges frozen when the line was written; none for a line before them or a board tracking nothing
        rows.append(f"  {'usual range':<13} " + " \u00b7 ".join(ranges))
    return [head, *rows]


def target_line(d: CardDetail) -> str:
    """A card's figures beside their targets in one line (`over` where a figure is above its target); empty when none applies."""
    parts = []
    for g in d.targets:
        if g.measure == "cost":
            figure = f"cost ${g.value:.2f} / ${g.target:.2f}"
        else:
            where = f" {g.state_label or g.state}" if g.measure == "stay" else ""
            figure = f"{g.measure}{where} {duration(round(g.value))} / {duration(round(g.target))}"
        parts.append(figure + (" over" if g.over else ""))
    return "targets  " + "  ".join(parts) if parts else ""


def type_lines(s: BoardStats) -> list[str]:
    """Each type of a board with a target: its medians beside its targets, `-` where there is none."""
    rows = []
    for t in s.by_type:
        if t.cost.kind != "target" and t.lead.kind != "target":
            continue
        cost = "-" if t.cost.median is None else f"${t.cost.median:.2f}"
        cost_target = "-" if t.cost.high is None else f"${t.cost.high:.2f}"
        lead = "-" if t.lead.median is None else duration(round(t.lead.median))
        lead_target = "-" if t.lead.high is None else duration(round(t.lead.high))
        rows.append(f"type {t.type}  {t.cards} card(s)  cost {cost} (target {cost_target})  lead {lead} (target {lead_target})")
    return rows


def gate_lines(gates: list[GateView]) -> list[str]:
    """A line per gate ahead of the card: open, or held by whom and what is missing (a hand each, `; `); the briefs of what is to
    be deposited, indented under it."""
    who = {"handler": "the handler", "children": "its sub-cards", "blockers": "other cards", "director": "the Director"}
    lines: list[str] = []
    for g in gates:
        held = "; ".join(f"held by {who[h.who]}: {h.what}" for h in g.holds)
        lines.append(f"gate {g.state} « {g.label} »: {held or 'open'}")
        lines += [f"  {b}" for h in g.holds for b in h.briefs]
    return lines


def activity_lines(a: CardActivity) -> list[str]:
    """What the card is doing now: its activity since when, late or stalled or not, its sessions at work and what they cost; its last progress."""
    working = f"  {a.active} session(s) at work" if a.active else ""
    waiting = f"  in line, n° {a.turn}" if a.turn else ""
    lines = [
        (f"waiting for {a.waits_for} : {a.waits_text}   since {a.since}" if a.waits_for else f"activity {a.word} since {a.since}")
        + waiting
        + ("  late" if a.late else "")
        + ("  stalled" if a.stalled else "")
        + working
        + f"  {a.cost_usd:.2f} $"
    ]
    if a.failure:
        lines.append(f"failure {a.failure}")
    if a.paused_since:
        lines.append(f"paused {a.paused_since}" + (f"  {a.paused_reason}" if a.paused_reason else ""))
    return lines + ([f"progress {a.progress_at}  {a.progress}"] if a.progress else [])


def party_cost(p: Any) -> str:
    """A party's cost as the console says it (`cardPartyCost`): a steward's runs counted apart are « board », alone when all of them are,
    else after its own cost."""
    own = f"${p.cost_usd:.2f}"
    if p.kind != "steward" or not p.board_runs:
        return own
    return "board" if p.board_runs >= len(p.runs) else f"{own} + board"


def party_post(p: Any) -> str:
    """The post a steward holds, as the console says it (`cardStewardPost`): its state's label, its id when the board no longer names it."""
    if p.kind != "steward":
        return ""
    return f"steward · {'task' if p.post == 'watch' else p.post_name or p.post.removeprefix('stage:')}"


@app.command()
@guarded
def create(
    title: Annotated[
        str, typer.Option(help="What is to be done, in a few words on one line (default: the first line of the brief, provisional).")
    ] = "",
    brief: Annotated[str, typer.Option(help="What is asked, in free text.")] = "",
    brief_file: Annotated[Path | None, typer.Option("--brief-file", help="Read the brief from this file.")] = None,
    board: Annotated[str, typer.Option(help="The board it sits on, by id (fixed at creation).")] = "",
    state: Annotated[str, typer.Option(help="Its first state, a word.")] = "",
    type: Annotated[str, typer.Option("--type", help="Its card type, one its board declares (default: the board's first).")] = "",
    harness: Annotated[
        str, typer.Option(help="The harness its handler's sessions run on (default: its agent's); a type that offers it.")
    ] = "",
    model: Annotated[str, typer.Option(help="The model its handler works with (default: its agent's); a type that offers it.")] = "",
    effort: Annotated[str, typer.Option(help="The effort its handler works with (default: its agent's); a type that offers it.")] = "",
    blocked_by: Annotated[
        list[int] | None, typer.Option("--blocked-by", help="A card of its board that blocks it, by its number (repeatable).")
    ] = None,
    parent: Annotated[int, typer.Option("--parent", help="The card of its board it is born a sub-card of, by its number.")] = 0,
    ask: AskTypes = None,
    to: AskFor = "",
    as_json: Json = False,
) -> None:
    """Create a card. `--harness`, `--model` and `--effort` tune its handler for this card alone, fixed at creation (exit 2 on a type that does not offer them)."""
    if brief_file is not None:
        brief = read_text(brief_file)
    tuning = {"harness": harness, "model": model, "effort": effort} if harness or model or effort else None
    req = NewCard.model_validate(
        {
            "title": title,
            "brief": brief,
            "board": board,
            "state": state,
            "type": type,
            "ask": asked(ask, to),
            "tuning": tuning,
            "blocked_by": blocked_by or [],
            "parent": parent,
        }
    )
    debussy = wiring.debussy()
    output(debussy.cards.create(req, caller_of(debussy)), as_json, lambda c: f"created {c.id} « {c.title} »")


@app.command()
@guarded
def request(
    text: Annotated[str, typer.Argument(help="What is asked, in free text: its first line is the card's provisional title.")],
    asked_from: Annotated[
        str, typer.Option("--from", help="Where it is asked from: `board:<id>`, `agent:<id>`, `card:<n>` or `instance`.")
    ] = "instance",
    as_json: Json = False,
) -> None:
    """Ask for an evolution: a card of the instance's own board, its handler started."""
    debussy = wiring.debussy()
    req = NewRequest(text=text, asked_from=asked_from)
    output(
        debussy.cards.create(req, caller_of(debussy)),
        as_json,
        lambda r: f"requested {r.card.id} « {r.card.title} » on {r.card.board}",
    )


Board = Annotated[str, typer.Option("--board", help="The board, by id.")]
Group = Annotated[str, typer.Option("--group", help="One of the board's issue groups (default: its first).")]


@app.command()
@guarded
def pulls(board: Board = "", group: Group = "", as_json: Json = False) -> None:
    """The pull requests of one of a board's pull groups, read on GitHub now, each with the card that arms or holds it, or its refusal."""
    if not board:
        raise invalid("BOARD", "give --board")

    def row(a: ArmablePull) -> str:
        card = f"card {a.card}" if a.card else "-"
        return f"#{a.number:<5} {card:<10} {a.refusal:<6} {a.title}"

    def text(x: ArmablePulls) -> str:
        head = f"group {x.group.id} « {x.group.label} » of {x.repository}: {x.group.criteria}"
        return "\n".join([head, *(row(a) for a in x.pulls), f"-- {len(x.pulls)} pull request(s)"])

    output(wiring.debussy().cards.pullables(board, group), as_json, text)


@app.command()
@guarded
def issues(board: Board = "", group: Group = "", as_json: Json = False) -> None:
    """The issues of one of a board's groups, read on GitHub now, each with the card armed from it (a card may be armed from the others)."""
    if not board:
        raise invalid("BOARD", "give --board")

    def row(a: ArmableIssue) -> str:
        card = f"card {a.card}" if a.card else f"had card {a.past}" if a.past else "-"
        labels = f"  [{', '.join(a.issue.labels)}]" if a.issue.labels else ""
        return f"#{a.issue.number:<5} {card:<10} {a.issue.title}{labels}"

    def text(x: ArmableIssues) -> str:
        head = f"group {x.group.id} « {x.group.label} » of {x.repository}: {x.group.criteria}"
        return "\n".join([head, *(row(a) for a in x.issues), f"-- {len(x.issues)} issue(s), {x.left} never had a card"])

    output(wiring.debussy().cards.armable(board, group), as_json, text)


@app.command()
@guarded
def arm(
    board: Board = "",
    issue: Annotated[int, typer.Option("--issue", help="The issue's number in the board's repository.")] = 0,
    pull: Annotated[
        str, typer.Option("--pull", help="A pull request that exists: its number (42, #42), owner/name#42 or its address.")
    ] = "",
    group: Group = "",
    type: Annotated[str, typer.Option("--type", help="Its card type, one its board declares (default: the board's first).")] = "",
    state: Annotated[
        str,
        typer.Option(
            "--state", help="With --pull: the state to take it up at, one of its type's path that is no end (default: the type's own)."
        ),
    ] = "",
    brief: Annotated[str, typer.Option("--brief", help="Written after the text of the issue or of the pull request.")] = "",
    why: Annotated[str, typer.Option("--why", help="From a routine's card: why this issue, one line.")] = "",
    as_json: Json = False,
) -> None:
    """Arm a card from an issue of one of its board's groups (its title and text become the card's, which keeps the issue), or
    from a pull request that exists (`--pull`: the card pushes on its head, and is born at the state its type is born in, or at `--state`)."""
    if pull and issue:
        raise invalid("ARM", "--pull et --issue ensemble : une carte est armée depuis une issue ou depuis une PR, pas les deux")
    if pull and group:
        raise invalid(
            "ARM", "--group ne va pas avec --pull : un groupe sert à armer depuis une issue ; une PR s'arme par son numéro ou son adresse"
        )
    if state and not pull:
        raise invalid("STATE", "--state ne va qu'avec --pull : une carte armée depuis une issue naît à l'état de son type")
    debussy = wiring.debussy()
    if pull:
        taken = Pulled.model_validate({"board": board, "pull": pull, "type": type, "state": state, "brief": brief})
        output(debussy.cards.create(taken, caller_of(debussy)), as_json, lambda c: f"armed {c.id} « {c.title} » from {c.pull}")
        return
    req = Arm.model_validate({"board": board, "group": group, "issue": issue, "type": type, "brief": brief, "why": why})
    output(debussy.cards.create(req, caller_of(debussy)), as_json, lambda c: f"armed {c.id} « {c.title} » from {c.issue}")


def tuned(t: Tuning) -> str:
    """What a card asked of its handler's agent, only the values it chose, on one line."""
    return "  ".join(f"{k} {v}" for k, v in (("harness", t.harness), ("model", t.model), ("effort", t.effort)) if v)


@app.command()
@guarded
def show(id: Id = "", as_json: Json = False) -> None:
    """A card: its board, state, brief, journal, its assignments' sessions, and on a board where it may move (and why not)."""

    def text(d: CardDetail) -> str:
        c = d.card
        kind = f"  type {c.type}" if c.type else ""
        lines = [
            f"{c.id}  « {c.title} »",
            f"board {named(c.board, c.board_name) if c.board else '-'}{kind}  state {c.state or '-'}  by {c.requester_name}  created {c.created_at}  theme {c.theme or '-'}",
            f"director {c.director or '- (shared)'}",
            *([f"lot {d.lot.name} ({d.lot.state})" + (f": {d.lot.goal}" if d.lot.goal else "")] if d.lot else []),
            *([f"tuning {tuned(c.tuning) if c.tuning else 'agent defaults'}"] if c.tuning or d.tuned else []),
            f"seen {d.seen}",
            *activity_lines(d.activity),
            *gate_lines(d.gates),
        ]
        if c.issue:
            lines.append(f"armed from {c.issue}  {c.issue_url}")
        if p := d.picked:
            lines.append(f"picked by card {p.card} (routine « {p.routine_label} »): {p.why}")
        if c.pull:
            lines.append(f"resumes {c.pull}  {c.pull_url}")
        if c.learns:
            lines.append(f"learns {c.learns_name} ({c.learns})")
        if c.asked_from:
            lines.append(f"asked from {named(c.asked_from, c.asked_from_name)}")
        if c.archived_at:
            lines.append(f"archived {c.archived_at}")
        if d.follows or d.followed_by:
            lines.append(
                "  ".join(
                    x
                    for x in (
                        f"follows {' '.join(map(str, d.follows))}" if d.follows else "",
                        f"followed by {' '.join(map(str, d.followed_by))}" if d.followed_by else "",
                    )
                    if x
                )
            )
        for said, linked in (("blocked by", d.blocked_by), ("blocks", d.blocks)):
            lines += [f"{said} {x.id} « {x.title} » ({x.state or '-'}){', posed by the Director' if x.by_director else ''}" for x in linked]
        if d.targets:
            lines.append(target_line(d))
        if d.split:
            lines += split_lines(d.split, c.id, d.parent_by_director)
        if d.outcome:
            lines.append(f"finished: {d.outcome}")
        if d.stray:
            lines.append("stray: off its type's path; its board's steward puts it back")
        lines += [f"may not become {t.type}: {t.refused}" if t.refused else f"may become {t.type}" for t in d.retypes]
        for g in d.course:
            states = "  ".join(f"{s.state}{'*' if s.status == 'current' else ''} {len(s.visits)}x" for s in g.steps)
            lines.append(f"course {g.stage}{'*' if g.status == 'current' else ''}{' [result]' if g.result else ''}: {states}")
            for y in g.decisions:
                said = f"taken {y.option}{' (green)' if y.green else ''}" if y.status == "taken" else y.status
                lines.append(f"  decision {y.decision} « {y.label} » before {y.before}: {said}")
        for x in d.awaited:
            options = ", ".join(f"{o.id} ({o.label})" + (" with a note" if o.note else "") for o in x.options)
            lines.append(f"awaits the decision {x.id} « {x.label} » of the Director: {options}")
        for w in d.waiting:
            who = {"director": "the Director", "session": "a session"}.get(w.by, "the Director or a session")
            lines.append(f"waits for an answer to the line {w.id} « {w.label} » from {who}: {w.text}")
        if d.handler:
            lines.append(f"handler {d.handler.name} {d.handler.status}")
        if d.type and d.type.journal:
            kinds = ", ".join(
                k.id
                + (
                    f" ({', '.join(x for x in (f'by {k.by}' if k.by else '', f'answers {k.answers}' if k.answers else '') if x)})"
                    if k.by or k.answers
                    else ""
                )
                for k in d.type.journal
            )
            lines.append(f"its journal takes (card write): {kinds}")
        if c.brief:
            lines += ["", c.brief.rstrip(), ""]
        lines += [f"shelf {t.type}  {t.label}: {t.description}" for g in d.groups for t in g.types if t.description and not t.count]
        for a in d.artifacts:
            lines.append(
                f"artifact {a.id}  {a.label}: {a.name}" + (f"  {a.url}" if a.url and a.url != a.name else "") + f"  by {a.actor_name}"
            )
            for q in a.questions:
                lines.append(question_text(q, "  "))
            if a.nodes:
                lines.append(f"  boxes {len(a.nodes)}: " + ", ".join(f"{s} {n}" for s, n in a.tally.items()))
                for n in a.nodes:
                    lines.append(f"  box {n.id} « {n.label} »  {n.state}  needs {', '.join(n.needs) or '-'}")
                    lines += [question_text(q, "    ") for q in n.questions]
        lines += [f"decision {x.text}" + (" (green)" if x.green else "") + (f": {x.note}" if x.note else "") for x in d.decisions]
        for want in d.demands:
            lines.append(
                f"demand {want.state or 'anytime'}: {want.type_label} {'required' if want.required else 'optional'}, {'deposited' if want.deposited else 'missing'}"
                + ("  (the board asks it anyway)" if want.always else "")
            )
            if want.description:
                lines.append(f"  {want.description}")
        lines += [
            f"{e.at}  {e.actor_name:<20} {e.kind:<8} "
            + (f"{e.label}: " if e.label else "")
            + e.text
            + (f"  (answers line {e.to})" if e.to else "")
            for e in d.journal
        ]
        lines += [f"session {s.name} {s.status}" + ("  archived" if s.archived else "") for s in d.sessions]
        lines += contract_line(d) + measure_lines(d)
        return "\n".join(lines)

    output(wiring.debussy().cards.get(_needed(id)), as_json, text)


@app.command()
@guarded
def timeline(id: Id = "", as_json: Json = False) -> None:
    """A card's journal told as time: a phase per state, its time as work, the Director's wait and system, what happened in each."""

    def text(t: Timeline) -> str:
        head = f"card {t.card}  {'live' if t.live else 'ended'}  {duration(t.total_s)}  {split_text(t.split)}  ${t.cost_usd:.2f}"
        head += f"  after its end {duration(t.after_s)}" if t.after_s else ""
        lines = [head + (f"  awaiting the Director for {duration(t.waiting_s)}" if t.waiting_s else "")]
        if t.friction:
            lines.append("friction: " + ", ".join(f"{f.kind} {f.count}" for f in t.friction))
        for p in t.phases:
            by = f"  by {p.by_name}" if p.by_name else ""
            lines.append(
                f"{p.label or '(no state)'}  {p.start} → {'now' if p.open else p.end}  {duration(p.total_s)}  {split_text(p.split)}  ${p.cost_usd:.2f}{by}"
            )
            lines += [f"  {row_text(r)}" for r in p.rows]
        return "\n".join(lines)

    output(wiring.debussy().cards.timeline(_needed(id)), as_json, text)


@app.command()
@guarded
def cost(id: Id = "", as_json: Json = False) -> None:
    """What a card cost and how that splits: by who worked, by model and by phase, each adding up to its total."""

    def text(c: CardCost) -> str:
        def line(name: str, usd: float, note: str = "") -> str:
            return f"  {name}  ${usd:.2f}{note}"

        lines = [f"card {c.card}  ${c.total_usd:.2f}", "by who worked:"]
        lines += [line(f"{p.part} {p.agent}".strip(), p.cost_usd, f"  ({p.count})" if p.count > 1 else "") for p in c.parts]
        lines.append("by model:")
        lines += [line(f.family, f.cost_usd, "  (estimated)" if f.estimated else "") for f in c.families]
        lines.append("by phase:")
        lines += [line(p.label or "(no state)", p.cost_usd) for p in c.phases]
        return "\n".join(lines)

    output(wiring.debussy().cards.cost(_needed(id)), as_json, text)


@app.command()
@guarded
def relations(id: Id = "", as_json: Json = False) -> None:
    """Who worked on a card, with whom, and what they said: one line a party, the Director first, then its handler and the delegations in order of entry."""

    def text(r: CardRelations) -> str:
        exchange = {(e.a, e.b): e for e in r.exchanges}
        parent = {p.key: p.owner if p.depth > 0 else r.root for p in r.parties}
        lines = [
            f"card {r.card}  {'live' if r.live else 'ended'}  root {r.root_name or '-'}  {len(r.parties)} part(ies)  {len(r.messages)} message(s)"
        ]
        for p in r.parties:
            above = parent[p.key]
            e = exchange.get((p.key, above)) or exchange.get((above, p.key)) or next((x for x in r.exchanges if p.key in (x.a, x.b)), None)
            down, up = (e.down, e.up) if e and e.b == p.key else (e.up, e.down) if e else (0, 0)
            who = " · ".join(x for x in (p.persona, p.agent) if x)
            state = p.states[-1].state if p.states else "-"
            off = sum(1 for m in r.messages if m.lateral and m.sender == p.key)
            worked = p.kind in ("assignment", "steward")
            post, cost = party_post(p), party_cost(p)
            lines.append(
                "  ".join(
                    x
                    for x in (
                        f"{p.entered or '·':>2}",
                        p.name,
                        who,
                        f"{len(p.missions)} missions" if len(p.missions) > 1 else "",
                        post,
                        state if worked else "",
                        f"{len(p.runs)} run(s)" if worked else "",
                        cost if worked else "",
                        ", ".join(f"{a.label} v{a.version}" for a in p.artifacts),
                        f"↓{down} ↑{up}" if e else "",
                        f"{off} off-handler" if off else "",
                        p.first_at[11:16] if p.first_at else "",
                    )
                    if x
                )
            )
        return "\n".join(lines)

    output(wiring.debussy().cards.relations(_needed(id)), as_json, text)


Party = Annotated[
    str,
    typer.Option(
        "--party",
        help="A party of the card, by the name or key of any of its missions (an assignment) or of a steward of the board; default: its handler.",
    ),
]


@app.command()
@guarded
def instruments(id: Id = "", party: Party = "", as_json: Json = False) -> None:
    """What a party used on a card: its tools (Bash by command), skills and connectors, added up over its sessions. A steward of the
    board counts what it did on the card alone; its runs shared with the board's other work are told apart, not counted."""

    def text(i: CardInstruments) -> str:
        lines = [f"card {i.card}  {i.party_name}" + ("" if i.readable else "  (a trace did not read)")]
        for t in i.tools:
            top = ", ".join(f"{c.name} {c.uses}" for c in t.commands[:4]) + ("…" if len(t.commands) > 4 else "")
            lines.append(f"{t.name} {t.uses}" + (f" : {top}" if top else ""))
        lines += [f"skill {s.name} {s.uses}" for s in i.skills] or ["no skill"]
        for c in i.connectors:
            lines.append(f"connector {c.name} {c.status} {c.calls}")
            lines += [f"  {t.name} {t.uses}" for t in c.tools]
        if i.board_runs:
            lines.append(f"(+ {i.board_runs} run(s) on the board)")  # a steward's runs shared with the board's other work: not counted
        return "\n".join(lines)

    output(wiring.debussy().cards.instruments(_needed(id), party), as_json, text)


def split_text(x: TimeSplit) -> str:
    return (
        f"work {duration(x.work_s)} · job run {duration(x.job_run_s)} · job queue {duration(x.job_queued_s)}"
        f" · wait {duration(x.wait_s)} · system {duration(x.system_s)}"
    )


def row_text(r: TimelineRow) -> str:
    """A row of a phase on one line: when, what, its length and cost, `!` when it is friction (a job: how it ended, its two durations)."""
    if r.kind == "run":
        what = f"run {r.session_name} #{r.run} {r.status}  {duration(r.seconds)}" + (f"  ${r.cost_usd:.2f}" if r.cost_usd else "")
    elif r.kind == "wait":
        what = f"wait {r.text}  {duration(r.seconds)}" + ("  (open)" if r.open else "")
    elif r.kind == "job":
        code = f" ({r.code})" if r.status == "failed" and r.code is not None else ""
        ran = f"  ran {duration(r.seconds)}" if r.seconds or r.status == "running" else ""
        what = f"job {r.job} {r.text} {r.status}{code}  queued {duration(r.queued_s)}{ran}"
    else:
        what = f"{r.kind}  {r.actor_name}  {' '.join(r.text.split())}"
    return f"{r.at}  {what}".rstrip() + ("  !" if r.friction or r.long_queue else "")


@app.command("list")
@guarded
def list_(
    board: Annotated[str, typer.Option(help="Only this board.")] = "",
    state: Annotated[str, typer.Option(help="Only this state.")] = "",
    agent: Annotated[str, typer.Option(help="With --board: only the cards this agent serves there.")] = "",
    lot: Annotated[str, typer.Option(help="With --board: only the cards that carry this lot of the board.")] = "",
    query: Annotated[str, typer.Option("--query", "-q", help="Only the cards whose title or brief contains this text.")] = "",
    asked_from: Annotated[
        str, typer.Option("--from", help="Only the requests asked from this place: `board:<id>`, `agent:<id>`, `card:<n>` or `instance`.")
    ] = "",
    open_: Annotated[bool, typer.Option("--open", help="Only the cards neither archived nor at an end state of their board.")] = False,
    every: Annotated[bool, typer.Option("-a", "--all", help="Archived cards too.")] = False,
    limit: Annotated[int, typer.Option(min=0, help="At most N cards (0: all).")] = 0,
    offset: Annotated[int, typer.Option(min=0, help="Skip the first N cards.")] = 0,
    as_json: Json = False,
) -> None:
    """The cards not archived, newest first."""

    def text(listing: CardListing) -> str:
        rows = [line(c) for c in listing.cards]
        return "\n".join([*rows, f"-- {len(listing.cards)} of {listing.total} card(s)"])

    listing = wiring.debussy().cards.list(
        board=board,
        state=state,
        query=query,
        agent=agent,
        lot=lot,
        asked_from=asked_from,
        open=open_,
        archived=None if every else False,
        limit=limit,
        offset=offset,
    )
    output(listing, as_json, text)


@app.command()
@guarded
def awaiting(as_json: Json = False) -> None:
    """The cards that wait for the Director, on every board: those that ask an answer first, then those that await a verdict, in each the one that frees the most cards, then the longest wait, then those whose handler was stopped for a missing tool."""

    def text(waits: AwaitingCards) -> str:
        rows = [
            f"{line(a.card)}  {a.word} since {a.since}" + ("  late" if a.late else "") + (f"  {a.why}" if a.why else "")
            for a in waits.cards
        ]
        return "\n".join([*rows, f"-- {len(waits.cards)} card(s) await the Director"])

    debussy = wiring.debussy()
    output(debussy.cards.reads.awaiting(caller=caller_of(debussy)), as_json, text)


@app.command()
@guarded
def stats(board: Board = "", as_json: Json = False) -> None:
    """What a board has cost and delivered: the cost of its runs over 24 h, 7 d and for ever, the mean cost of a finished card, the median delivery and the failure rate over 30 d, the cards delivered, failed and under way, and each type that has a target, its medians beside it (`-` where there is nothing to draw it from)."""
    if not board:
        raise invalid("BOARD", "give --board")

    def text(s: BoardStats) -> str:
        delivery = "-" if s.delivery_median_s is None else f"{s.delivery_median_s // 60} min"
        budget = "-" if s.budget_per_card_usd is None else f"${s.budget_per_card_usd:.2f}"
        failure = "-" if s.failure_rate is None else f"{s.failure_rate:.0%}"
        return "\n".join(
            [
                f"cost       ${s.cost_24h_usd:.2f} (24 h)  ${s.cost_7d_usd:.2f} (7 d)  ${s.cost_usd:.2f} (all)",
                f"per card   {budget}",
                f"delivery   {delivery} (median, 30 d)",
                f"failures   {failure} (30 d)",
                f"cards      {s.delivered} delivered, {s.failed} failed, {s.running} under way",
                *type_lines(s),
            ]
        )

    output(wiring.debussy().cards.reads.stats(board), as_json, text)


def upstream_word(b: CloneBranch) -> str:
    return "upstream gone" if b.gone else f"{b.unpushed} to push" if b.unpushed else b.upstream or "no upstream"


def off_action(b: CloneBranch, why: str) -> str:
    """What the Director does with a branch off circuit: its pull request (and who holds it, if a card does), else the way to get one."""
    if b.armable is None:
        return f"PR unknown ({why})" if why else "no PR: push it, open a draft PR, then arm it"
    p = b.armable
    if p.refusal == "HELD":
        return f"PR #{p.number} held by #{p.card}"
    return f"PR #{p.number}" + (f" ({p.refusal})" if p.refusal else "")


def shown(s: SessionView) -> str:
    return s.label or s.name


def worktree_glyph(w: CloneWorktree | None) -> str:
    """● and the files modified, ✓ clean, ⚠ a conflict or an operation under way, ⊘ the folder is gone, ? git did not answer there."""
    if w is None:
        return ""
    if w.missing:
        return "⊘"
    if not w.answered:
        return "?"
    if w.conflict or w.operation:
        return f"⚠ {w.operation or 'conflict'}"
    return f"● {w.modified}" if w.modified else "✓"


def clone_lines(t: CloneTree) -> list[str]:
    if t.state == "absent":
        return [f"board {t.board}: no repository"]
    where = f"{t.repository} at {t.path}"
    if t.state == "missing":
        return [f"clone of {where}: not there"]
    if t.state == "mute":
        return [f"clone of {where}: no answer"]
    fetched = f"fetched {t.fetched_at}" if t.fetched_at else "never fetched"
    lines = [
        f"clone  {where}",
        f"trunk  {t.trunk}  {t.head}  {fetched}" + ("  (the branch of the root: no default branch)" if t.trunk_from == "head" else ""),
    ]
    if t.root is not None:
        lines.append(f"root   {worktree_glyph(t.root)}  {t.root.path}")
    for side, word, count in (("work", "at work", t.at_work), ("off", "off circuit", len(t.off)), ("rest", "at rest", t.at_rest)):
        if side == "rest" and t.at_spent:
            lines.append(f"to clean  {t.at_spent}")
        if side == "off" and not t.off:
            continue
        lines.append(f"{word}  {count}")
        for b in t.off if side == "off" else (x for x in t.branches if x.side == side):
            if side == "off":
                up = f"{b.unpushed} to push" if b.own and b.unpushed else b.upstream if b.own else f"◌ {b.upstream}"
                lines.append(
                    f"    {b.name}  ↑{b.ahead} ↓{b.behind}  {up}  {b.commit} {b.committed_at}  {b.subject}"
                    f"  {worktree_glyph(b.state)}  {off_action(b, t.pulls_why)}"
                )
                continue
            lines.append(
                f"  {'*' if b.current else ' '} {b.name}  ↑{b.ahead} ↓{b.behind}  {upstream_word(b)}  {b.commit} {b.committed_at}  {b.subject}"
                + (f"  {worktree_glyph(b.state)}" if b.state is not None else "")
                + (f"  #{b.card} {' '.join(shown(x) for x in b.sessions)}".rstrip() if b.card else "")
            )
        if n := sum(x.side == side for x in t.others) if side != "off" else 0:
            lines.append(f"  + {n} others")
    lines += [f"detached  ⌀ {d.commit}  {d.path}" for d in t.detached]
    return lines


@app.command()
@guarded
def clone(
    board: Board = "",
    repository: Annotated[
        str, typer.Option("--repository", help="One of the board's repositories, by id (default: its default one).")
    ] = "",
    as_json: Json = False,
) -> None:
    """The shape of the clone of a board's repository: its trunk, and its branches at work (a worktree), those off circuit (a worktree no card owns, work in advance on a remote branch: all of them, each with its pull request or the gesture to get one) then at rest, at most 15 drawn and the others counted; read from the refs, never fetched, and from GitHub only for the branches off circuit."""
    if not board:
        raise invalid("BOARD", "give --board")
    output(wiring.debussy().cards.clone(board, repository), as_json, lambda t: "\n".join(clone_lines(t)))


def tracked_lines(t: QualityTrend) -> list[str]:
    """One line per figure the board tracks: its suite, its band (the fixed target, or the range the next measure will freeze, or what
    history is missing) and how many of its points were counted. The cost, the lead and the stay have no trend here."""

    lines = []
    for u in t.usual:
        head = f"{u.name} ({u.side})"
        if u.range is None:
            lines.append(f"{head} \u00b7 no trend here")
            continue
        r, counted = u.range, sum(p.counted for p in u.points)
        if r.low is None and r.high is None:
            band = f"insufficient history ({r.n}/{r.need})"
        elif r.n == 0:
            band = f"target {'-' if r.low is None else f'{r.low:g}'}\u2013{'-' if r.high is None else f'{r.high:g}'}"
        else:
            band = f"{r.low:.1f}\u2013{r.high:.1f} (n {r.n})"
        suite = [f"{u.suite} suite"] if u.suite else []
        lines.append(" \u00b7 ".join([head, *suite, band, f"{len(u.points)} points, {counted} counted"]))
    return lines


@app.command()
@guarded
def trend(board: Board = "", as_json: Json = False) -> None:
    """What the board's repository did over its cards: for each card that ended in success and was measured, in the order of its end, the repository's figures (lines, concentration, coverage, tests, complexity, debts) as that card's last measure read them; then the five hot spots of the last one and their share, and the median seconds `debussy test` took over the last 7 d (`-` where there is nothing to draw it from)."""
    if not board:
        raise invalid("BOARD", "give --board")

    def text(t: QualityTrend) -> str:
        rows = [f"{p.at}  card {p.card:>4}  {p.commit}  " + "  ".join(f"{n}={v}" for n, v in p.values.items()) for p in t.points]
        spots = [f"  {h.path}  {h.cards} card(s) x {h.lines} lines" for h in t.hot]
        median = "-" if t.time_median_s is None else f"{t.time_median_s:g} s"
        return "\n".join(
            [
                *rows,
                f"-- {len(t.points)} point(s) on {t.board}",
                *tracked_lines(t),
                *([f"hot spots ({t.hot_share:.0%} of the weight)", *spots] if t.hot else []),
                f"debussy test   {median} (median, 7 d)",
            ]
        )

    output(wiring.debussy().cards.reads.trend(board), as_json, text)


@app.command()
@guarded
def waiting(board: Board = "", as_json: Json = False) -> None:
    """The cards of a board that wait, whatever the reason: what waits for the Director first (`asks`, then `awaits`, what frees the most first, then the longest wait,
    `late` when it has waited as long as the board's threshold; none on a paused board), then what the machine holds (`capacity`, `start`,
    `state`, `paused`, `barrier`): those in the board's queue first, by rank, then the oldest."""
    if not board:
        raise invalid("BOARD", "give --board")

    def text(waits: WaitingCards) -> str:
        rows = [
            f"{w.card:>4}  {w.reason:<9} {'n° ' + str(w.rank) if w.rank else '-':<5} since {w.since}  {w.title}"
            + ("  late" if w.late else "")
            for w in waits.cards
        ]
        yours = sum(w.reason in DIRECTOR_WORDS for w in waits.cards)
        note = ["board paused: what waits for the Director is not listed"] if waits.paused else []
        return "\n".join(
            [*note, *rows, f"-- {len(waits.cards)} card(s) wait on {waits.board}" + (f", {yours} for the Director" if yours else "")]
        )

    output(wiring.debussy().cards.reads.waiting(board), as_json, text)


@app.command()
@guarded
def state(id: Id = "", to: Annotated[str, typer.Option("--to", help="The new state, a word.")] = "", as_json: Json = False) -> None:
    """Change a card's state; the journal says who and when."""
    debussy = wiring.debussy()
    output(debussy.cards.set(_needed(id), Change.to_state(to), caller_of(debussy)), as_json, lambda c: f"state {c.id} {c.state}")


@app.command("type")
@guarded
def type_(
    id: Id = "", to: Annotated[str, typer.Option("--to", help="The new type, one of its board's.")] = "", as_json: Json = False
) -> None:
    """Change a card's type: one of its board's whose path holds its state; the journal says who and when."""
    debussy = wiring.debussy()
    output(debussy.cards.set(_needed(id), Change.to_type(to), caller_of(debussy)), as_json, lambda c: f"type {c.id} {c.type}")


@app.command()
@guarded
def lot(
    id: Id = "",
    to: Annotated[str, typer.Option("--to", help="The lot, one of its board's open lots; empty detaches the card.")] = "",
    as_json: Json = False,
) -> None:
    """Carry a card by one of its board's open lots; the journal keeps the old one and says who, and its handler is told."""
    debussy = wiring.debussy()
    output(debussy.cards.set(_needed(id), Change.lotted(to), caller_of(debussy)), as_json, lambda c: f"lot {c.id} {c.lot or '-'}")


@app.command()
@guarded
def theme(
    id: Id = "",
    to: Annotated[str, typer.Option("--to", help="The theme: one line, 40 characters at most; empty takes it away.")] = "",
    as_json: Json = False,
) -> None:
    """Give a card its theme, the subject of the product it moved forward; the journal keeps the old one and says who."""
    debussy = wiring.debussy()
    output(debussy.cards.set(_needed(id), Change.themed(to), caller_of(debussy)), as_json, lambda c: f"theme {c.id} {c.theme or '-'}")


@app.command()
@guarded
def rename(
    id: Id = "",
    title: Annotated[str, typer.Option("--title", help="The new title: one line, 120 characters at most.")] = "",
    as_json: Json = False,
) -> None:
    """Change a card's title; the journal keeps the old one and says who renamed it. Its number, branch and handler stay."""
    debussy = wiring.debussy()
    output(debussy.cards.set(_needed(id), Change.titled(title), caller_of(debussy)), as_json, lambda c: f"renamed {c.id} « {c.title} »")


@app.command()
@guarded
def split(
    id: Id = "",
    title: Annotated[list[str] | None, typer.Option("--title", help="A sub-card's title; repeat it, 2 to 20 times.")] = None,
    brief: Annotated[
        list[str] | None, typer.Option("--brief", help="The brief of the sub-card whose --title is at the same place.")
    ] = None,
    type: Annotated[list[str] | None, typer.Option("--type", help="Its card type: one for all, or one per --title.")] = None,
    as_json: Json = False,
) -> None:
    """Cut a card into 2 to 20 sub-cards, in one transaction: each has the card as its parent for good. Once, at its birth state."""
    titles, briefs, types = title or [], brief or [], type or []
    if briefs and len(briefs) != len(titles):
        raise invalid("SPLIT_PAIRS", f"{len(briefs)} --brief pour {len(titles)} --title : un par sous-carte, ou aucun")
    if len(types) > 1 and len(types) != len(titles):
        raise invalid("SPLIT_PAIRS", f"{len(types)} --type pour {len(titles)} --title : un pour toutes, un par sous-carte, ou aucun")
    types = types * len(titles) if len(types) == 1 else types
    req = Split(cards=[SubCard(title=t, brief=briefs[i] if briefs else "", type=types[i] if types else "") for i, t in enumerate(titles)])
    debussy = wiring.debussy()
    made = debussy.cards.split(_needed(id), req, caller_of(debussy))
    if as_json:
        typer.echo(json.dumps([c.model_dump() for c in made], indent=2))
    else:
        typer.echo("\n".join([f"split {_needed(id)} into {len(made)} sub-cards", *(f"{c.id:>4}  {c.title}" for c in made)]))


@app.command()
@guarded
def archive(id: Id = "", reason: Annotated[str, typer.Option(help="Why, for the journal.")] = "", as_json: Json = False) -> None:
    """Archive a card: out of the default lists and off its board, kept with its journal, which says who and why."""
    debussy = wiring.debussy()
    output(
        debussy.cards.set(_needed(id), Change.archived(reason=reason), caller_of(debussy)),
        as_json,
        lambda c: f"archived {c.id} « {c.title} »",
    )


@app.command("follow")
@guarded
def follow_card(
    id: Id = "",
    on: Annotated[int, typer.Option("--on", help="The card to follow, by its number.")] = 0,
    off: Annotated[bool, typer.Option("--off", help="Stop following it.")] = False,
    as_json: Json = False,
) -> None:
    """Follow another card: your handler is told each passage of it, once. A message, never a barrier; `--off` ends it."""
    debussy = wiring.debussy()
    other = _wanted(on, "--on")
    output(
        debussy.cards.set(_needed(id), Change.following(str(other), on=not off), caller_of(debussy)),
        as_json,
        lambda c: f"{c.id} no longer follows {other}" if off else f"{c.id} follows {other}",
    )


@app.command("parent")
@guarded
def parent_card(
    id: Id = "",
    to: Annotated[int, typer.Option("--to", help="Its parent card, by its number.")] = 0,
    off: Annotated[bool, typer.Option("--off", help="Detach it.")] = False,
    as_json: Json = False,
) -> None:
    """Make a card a sub-card of another of its board, or change its parent card; `--off` detaches it. The journal keeps the old one
    and says who; both handlers are told."""
    debussy = wiring.debussy()
    if bool(to) == off:
        raise invalid("ID", "give --to or --off, not both")
    mother = "" if off else str(_wanted(to, "--to"))
    output(
        debussy.cards.set(_needed(id), Change.parented(mother, on=not off), caller_of(debussy)),
        as_json,
        lambda c: f"{c.id} has no parent card" if off else f"{c.id} is a sub-card of {mother}",
    )


@app.command("block")
@guarded
def block_card(
    id: Id = "",
    by: Annotated[int, typer.Option("--by", help="The card that blocks it, by its number.")] = 0,
    off: Annotated[bool, typer.Option("--off", help="Take the link off.")] = False,
    as_json: Json = False,
) -> None:
    """Declare that a card waits for another of its board; `--off` takes the link off."""
    debussy = wiring.debussy()
    other = _wanted(by, "--by")
    output(
        debussy.cards.set(_needed(id), Change.blocked(str(other), on=not off), caller_of(debussy)),
        as_json,
        lambda c: f"{c.id} no longer waits for {other}" if off else f"{c.id} waits for {other}",
    )


@app.command()
@guarded
def pause(id: Id = "", reason: Annotated[str, typer.Option(help="Why, for the journal.")] = "", as_json: Json = False) -> None:
    """Put a card aside, the Director's alone: nothing is started or told for it until it resumes (a run under way finishes)."""
    debussy = wiring.debussy()
    output(
        debussy.cards.set(_needed(id), Change.aside(reason=reason), caller_of(debussy)), as_json, lambda c: f"paused {c.id} « {c.title} »"
    )


@app.command()
@guarded
def merge(
    id: Id = "",
    pull: Annotated[int, typer.Option("--pull", help="The pull request, by the number `card show` prints for its deposit.")] = 0,
    as_json: Json = False,
) -> None:
    """Merge a pull request of the card with the recipe its board names, the Director's alone: run in the card's bench for 2 minutes at most, the pull request read again on the forge, the card's journal and its handler told."""
    debussy = wiring.debussy()
    run = debussy.cards.merges.merge(_needed(id), _wanted(pull, "--pull"), caller_of(debussy))
    if run.outcome != "merged":
        output(run, as_json, lambda r: "")
        typer.echo(
            f"MERGE: #{run.number} not merged ({run.outcome}, exit {run.code if run.code is not None else 'none'}, forge: {run.forge or 'unknown'})",
            err=True,
        )
        typer.echo(run.tail.rstrip(), err=True)
        raise typer.Exit(1)
    output(run, as_json, lambda r: f"merged #{r.number} (exit {r.code if r.code is not None else 'none'})")


@app.command()
@guarded
def publish(
    id: Id = "",
    pull: Annotated[int, typer.Option("--pull", help="The pull request, by the number `card show` prints for its deposit.")] = 0,
    settle: Annotated[
        str,
        typer.Option("--settle", help="End a publication whose end was lost: `published` (it is on GitHub) or `unpublished` (it is not)."),
    ] = "",
    as_json: Json = False,
) -> None:
    """Publish on a pull request of the card, as one review, the comments the Director sent on lines of its diff and no publication carried yet, with the recipe its board names: the Director's alone; run in the card's bench for 2 minutes at most."""
    debussy = wiring.debussy()
    run = debussy.cards.merges.publish(_needed(id), _wanted(pull, "--pull"), caller_of(debussy), settle)
    if run.outcome in ("failed", "timeout"):
        output(run, as_json, lambda r: "")
        typer.echo(f"PUBLISH: #{run.number} not published ({run.outcome}, exit {run.code if run.code is not None else 'none'})", err=True)
        typer.echo(run.tail.rstrip(), err=True)
        raise typer.Exit(1)
    output(
        run,
        as_json,
        lambda r: (
            f"{r.outcome} #{r.number}: {r.lines} on their lines, {r.body} in the body"
            if r.outcome == "published"
            else f"settled #{r.number}: {r.outcome}"
        ),
    )


@app.command()
@guarded
def relieve(id: Id = "", reason: Annotated[str, typer.Option(help="Why, for the journal.")] = "", as_json: Json = False) -> None:
    """Relieve a card's handler, the Director's alone: a new one of its agent's file as it is now, told what waited; refused while it works."""
    debussy = wiring.debussy()
    output(debussy.cards.relieve(_needed(id), reason, caller_of(debussy)), as_json, lambda t: f"relieved {t.name} (session {t.session})")


@app.command()
@guarded
def resume(id: Id = "", as_json: Json = False) -> None:
    """Resume a card put aside: its handler is told, in one message, what was kept for it; the Director's alone."""
    debussy = wiring.debussy()
    output(debussy.cards.set(_needed(id), Change.aside(on=False), caller_of(debussy)), as_json, lambda c: f"resumed {c.id} « {c.title} »")


@app.command()
@guarded
def recap(
    id: Id = "",
    file: Annotated[
        Path | None, typer.Option("--file", help="The recap's words, a text file: Debussy adds its figures after them.")
    ] = None,
    show: Annotated[bool, typer.Option("--show", help="Print the last recap instead of writing one.")] = False,
    as_json: Json = False,
) -> None:
    """Write the recap of a finished card from a file, Debussy adding its figures; or print the last one (--show)."""
    if show == (file is not None):
        raise invalid("RECAP", "give --file to write a recap, or --show to read the last one")
    debussy = wiring.debussy()
    if show:
        last = debussy.cards.recap_of(_needed(id))
        if last is None:
            raise not_found("RECAP", f"card {id} has no recap")
        output(last, as_json, lambda r: r.text)
    else:
        assert file is not None
        done = debussy.cards.recap(_needed(id), read_text(file), caller_of(debussy))
        output(done, as_json, lambda r: f"recapped {r.card} « {r.text.splitlines()[0]} »")


@app.command()
@guarded
def prune(id: Id = "", as_json: Json = False) -> None:
    """Drop the files of a finished card's earlier versions, keeping the last of each type; irreversible, it needs the card's recap.
    A manual gesture: `[archive] prune` only tells the archivist to prune by itself, it does not allow or forbid this."""
    debussy = wiring.debussy()
    output(
        debussy.cards.deposits.prune(_needed(id), caller_of(debussy)),
        as_json,
        lambda p: f"pruned {p.card}: {len(p.dropped)} file(s) dropped, {len(p.kept)} kept",
    )


@app.command()
@guarded
def unarchive(id: Id = "", reason: Annotated[str, typer.Option(help="Why, for the journal.")] = "", as_json: Json = False) -> None:
    """Unarchive a card: back in the lists and on its board, at its state, which may change again; the journal says who and why."""
    debussy = wiring.debussy()
    output(
        debussy.cards.set(_needed(id), Change.archived(on=False, reason=reason), caller_of(debussy)),
        as_json,
        lambda c: f"unarchived {c.id} « {c.title} »",
    )


@app.command()
@guarded
def artifact(
    id: Id = "",
    type: Annotated[
        str,
        typer.Option(
            "--type", help="Its type, which the card's board declares, or `free:<word>` for a deliverable the board does not declare."
        ),
    ] = "",
    file: Annotated[
        list[Path] | None, typer.Option("--file", help="The file to deposit (Debussy keeps a copy); repeat it: the files make one version.")
    ] = None,
    url: Annotated[str, typer.Option("--url", help="The https address to deposit, for a type that is a link.")] = "",
    title: Annotated[str, typer.Option("--title", help="The title of a link, on one line (default: its address).")] = "",
    commit: Annotated[
        str,
        typer.Option(
            "--commit", help="A server, or a walkthrough: the commit the work is ready to be looked at, or the one the walkthrough tells."
        ),
    ] = "",
    path: Annotated[str, typer.Option("--path", help="For a server, with --commit: the page the application opens on (`/…`).")] = "",
    interactive: Annotated[
        bool,
        typer.Option(
            "--interactive",
            help="The deposit waits for an answer: the verdict is not asked until it is answered and the pieces are deposited again.",
        ),
    ] = False,
    show: Annotated[
        bool, typer.Option("--show", help="Print the last version of --type as it was deposited, instead of depositing.")
    ] = False,
    version: Annotated[
        int, typer.Option("--version", help="With --show: the version to print, from 1 (0: the last), for the one a brief cites.")
    ] = 0,
    recipe: Annotated[
        bool,
        typer.Option(
            "--run",
            help="For a type its board gives a recipe: run it as a job of the queue, here, and deposit what it wrote at the commit Debussy reads; nothing if it fails.",
        ),
    ] = False,
    detach: Annotated[
        bool, typer.Option("--detach", help="With --run: queue the recipe, print the job's id and leave; deposit later with --job.")
    ] = False,
    job: Annotated[
        int | None,
        typer.Option("--job", help="Wait for this job (the id --run --detach printed), then deposit what its recipe wrote."),
    ] = None,
    as_json: Json = False,
) -> None:
    """Deposit files, a link or a server's commit on a card, as one version of an artifact type its board declares; or --show the last one as deposited; or --run the recipe of the type, which produces it."""
    if recipe or detach or job is not None:
        if file or url or title or commit or path or show or interactive or version:
            raise invalid(
                "ARTIFACT",
                "--run, --detach and --job say a recipe's deposit: with no --file, --url, --title, --commit, --path, --show nor --interactive",
            )
        if not type or (recipe and job is not None) or (detach and not recipe) or not (recipe or job is not None):
            raise invalid("ARTIFACT", "give --type and --run (with --detach if you leave) or --job N, not both")
        if recipe and inside_a_job(os.environ):
            raise invalid("INLINE", "une recette est un job de la file : sa preuve est son job, on ne la lance pas depuis un job")
        _recipe(_needed(id), type, recipe, detach, job, as_json)
        return
    if show:
        if file or url or title or commit or path:
            raise invalid("ARTIFACT", "--show lit ce qui est déposé : sans --file, --url, --title, --commit ni --path")
        if not type:
            raise invalid("ARTIFACT", "--show : donnez --type")
        output(wiring.debussy().cards.deposits.deposited(_needed(id), type, version), as_json, deposited_text)
        return
    if version:
        raise invalid("ARTIFACT", "--version choisit la version que --show lit : donnez --show")
    if not type or not (file or url or commit or path):
        raise invalid("ARTIFACT", "give --type, and --file, --url or --commit")
    if ((commit or path) and url) or (path and file):
        raise invalid(
            "ARTIFACT", "--path says a server's deposit and --commit a server's or a walkthrough's: no --url, and --path with no --file"
        )
    debussy = wiring.debussy()
    for a in debussy.cards.deposits.deposit(
        _needed(id), type, file or [], caller_of(debussy), url=url, title=title, interactive=interactive, commit=commit, path=path
    ):
        output(a, as_json, lambda a: f"deposited {a.id} {a.type} « {a.name} »")


def _recipe(card: str, type: str, run: bool, detach: bool, job: int | None, as_json: bool) -> None:
    """The recipe of `type`: asked of Card, submitted to the queue here and followed like a heavy step of `debussy test` (or the job of an
    earlier `--detach`, waited for), then what it wrote deposited by Card, which checks the job and the tree."""
    debussy = wiring.debussy()
    caller = caller_of(debussy)
    if run:
        r = debussy.cards.deposits.recipe(card, type, caller)
        queued = debussy.queue.submit(r.argv, r.cwd, caller, None, os.environ, detached=detach)
        if detach:
            typer.echo(queued.id)
            return
        code = follow(debussy.queue, queued)
        if code:
            typer.echo(f"RECIPE: {r.recipe} failed (exit {code}): nothing deposited", err=True)
            raise typer.Exit(1)
        job = queued.id
    else:
        assert job is not None
        follow(debussy.queue, debussy.queue.get(job))
    made = debussy.cards.deposits.produce(card, type, job, caller)
    output(made, as_json, lambda p: f"deposited {p.type} v{p.version} at {p.commit} by recipe {p.recipe} (job #{p.job})")
    if made.ignored:
        typer.echo(f"ignored: {', '.join(made.ignored)}", err=True)


def question_text(q: Any, indent: str) -> str:
    answered = f"answered {q.answer.label or '-'}" + (f": {q.answer.note}" if q.answer.note else "") if q.answer else "open"
    return f"{indent}question {q.id}  {q.text}  [{', '.join(o.id for o in q.options)}]  {answered}"


def deposited_text(d: Deposited) -> str:
    """What a deposit holds, as it is read back: each file's text (a capture: its path; a link: its address), a header per file when
    there are several."""
    lines: list[str] = []
    for f in d.files:
        if len(d.files) > 1:
            lines.append(f"== {f.name} ==")
        lines.append((f.text or f.path or f.url).rstrip("\n"))
    return "\n".join(lines)


@app.command()
@guarded
def links(id: Id = "", as_json: Json = False) -> None:
    """What GitHub says now of the links deposited on a card."""
    output(
        wiring.debussy().cards.links(_needed(id)),
        as_json,
        lambda c: "\n".join(f"link {x.id}  {x.state or '-'}  {x.title}".rstrip() for x in c.links) or "no link",
    )


@app.command()
@guarded
def decide(
    id: Id = "",
    decision: Annotated[str, typer.Option("--decision", help="The decision, which the card's board declares.")] = "",
    option: Annotated[str, typer.Option("--option", help="The option chosen.")] = "",
    note: Annotated[str, typer.Option("--note", help="A note, for the handler (some options ask for one).")] = "",
    seen: Annotated[
        int, typer.Option("--seen", help="The `seen` of `card show` when you read the card: refused (3) if a line changed its gate since.")
    ] = 0,
    ask: AskTypes = None,
    to: AskFor = "",
    as_json: Json = False,
) -> None:
    """Take a decision on a card, the Director's alone (a session asks for one), with a demand for its next step if asked; it is told
    to its handler."""
    req = Decide.model_validate({"decision": decision, "option": option, "note": note, "seen": seen, "ask": asked(ask, to)})
    debussy = wiring.debussy()

    def text(x: Decided) -> str:
        told = handler_told(x)
        return f"decided {x.taken.text}" + (" (green)" if x.taken.green else "") + (f"  {told}" if told else "")

    output(debussy.cards.write(_needed(id), req, caller_of(debussy)), as_json, text)


@app.command()
@guarded
def demand(
    id: Id = "", ask: AskTypes = None, to: AskFor = "", anytime: AskAnytime = False, note: AskNote = "", as_json: Json = False
) -> None:
    """Ask for artifacts for a step ahead of a card, each required or optional, or wish for them with no step (`--anytime`); it is told
    to its handler. The Director alone."""
    req = asked(ask, to, anytime, note)
    if req is None:
        raise invalid("ASK", "give --ask TYPE[:optional]")
    debussy = wiring.debussy()

    def shown(w: Written) -> str:
        told = handler_told(w)
        return f"demanded {w.entry.id} {w.entry.text}" + (f"  {told}" if told else "")

    output(debussy.cards.write(_needed(id), req, caller_of(debussy)), as_json, shown)


@app.command()
@guarded
def write(
    text: Annotated[list[str] | None, typer.Argument(help="What to write (words joined); or --file.")] = None,
    id: Id = "",
    kind: Annotated[str, typer.Option("--kind", help="Its kind, one the card's type declares (card show lists them).")] = "",
    to: Annotated[
        int, typer.Option("--to", min=0, help="The line it answers, by its place in the journal (a kind that answers another needs it).")
    ] = 0,
    file: Annotated[Path | None, typer.Option("--file", help="Read what to write from this file.")] = None,
    as_json: Json = False,
) -> None:
    """Write a line to a card's journal, of a kind its type declares; it is told to its handler, an answer to whom asked. An answer names its line (--to)."""
    body = read_text(file) if file else " ".join(text or [])
    if not kind:
        raise invalid("KIND", "give --kind")
    req = Write.model_validate({"kind": kind, "text": body, "to": to})
    debussy = wiring.debussy()

    def shown(w: Written) -> str:
        told = handler_told(w)
        return f"written {w.entry.id} {w.entry.kind}" + (f"  {told}" if told else "")

    output(debussy.cards.write(_needed(id), req, caller_of(debussy)), as_json, shown)


@app.command()
@guarded
def answer(
    id: Id = "",
    artifact: Annotated[
        int, typer.Option("--artifact", help="The questionnaire: its line in the card's journal (card show lists it).")
    ] = 0,
    question: Annotated[str, typer.Option("--question", help="The question, by its id.")] = "",
    option: Annotated[str, typer.Option("--option", help="The option chosen.")] = "",
    note: Annotated[str, typer.Option("--note", help="A note, for the handler (with an option, or alone: a free answer).")] = "",
    batch: Annotated[
        Path | None,
        typer.Option(
            "--batch", help="Several answers in one go: a JSON file, a list of {artifact, question, option, note} or {answers, closing}."
        ),
    ] = None,
    closing: Annotated[str, typer.Option("--closing", help="A closing word for the handler, written after the answers.")] = "",
    as_json: Json = False,
) -> None:
    """Answer questions of a questionnaire deposited on a card (one, or a --batch); the handler is told once, and nothing moves."""
    req: Answers
    if batch is not None:
        try:
            parsed = TypeAdapter(list[Answer] | Answers).validate_json(read_text(batch))
        except ValidationError as e:
            raise invalid(
                "BATCH",
                f"--batch : une liste JSON de {{artifact, question, option, note}}, ou {{answers, closing}} : {e.errors()[0]['msg']}",
            ) from None
        if isinstance(parsed, Answers):
            req = Answers(answers=parsed.answers, closing=closing or parsed.closing)
        else:
            req = Answers(answers=parsed, closing=closing)
    else:
        one = Answer.model_validate({"artifact": artifact, "question": question, "option": option, "note": note})
        req = Answers(answers=[one], closing=closing)
    debussy = wiring.debussy()

    def text(x: Answered) -> str:
        told = handler_told(x)
        if x.count == 1:
            return f"answered {x.text}" + (f"  {told}" if told else "")
        return "\n".join([f"answered {x.count}:", *(f"  {t}" for t in x.text.split("\n")), *([told] if told else [])])

    output(debussy.cards.write(_needed(id), req, caller_of(debussy)), as_json, text)


@app.command()
@guarded
def review(
    text: Annotated[
        list[str] | None, typer.Argument(help="The comment (words joined), with --path (and --line, unless it is on the whole file).")
    ] = None,
    id: Id = "",
    path: Annotated[
        str,
        typer.Option(
            "--path", help="The file of the diff of the card's branch (a connected repository's file is led by its id: api/src/x.py)."
        ),
    ] = "",
    line: Annotated[
        int, typer.Option("--line", min=0, help="The line's number on its side (card diff shows the rows); 0 or none: the whole file.")
    ] = 0,
    end_line: Annotated[
        int,
        typer.Option(
            "--end-line", min=0, help="The last line of a range of consecutive lines on the same side, from --line (default: --line alone)."
        ),
    ] = 0,
    side: Annotated[str, typer.Option("--side", help="new: a line added or kept (default); old: a line removed.")] = "new",
    batch: Annotated[
        Path | None,
        typer.Option(
            "--batch", help="Several comments in one go: a JSON file, a list of {path, line?, end_line?, side?, text} (no line: the file)."
        ),
    ] = None,
    as_json: Json = False,
) -> None:
    """Comment lines, or a whole file, of the diff of a card's branch (one, or a --batch), all or none; the handler is told once, and nothing moves."""
    req: ReviewComment | Review
    if batch is not None:
        if text or path or line or end_line:
            raise invalid("BATCH", "--batch : seul, les commentaires sont dans le fichier")
        try:
            req = Review(comments=TypeAdapter(list[ReviewComment]).validate_json(read_text(batch)))
        except ValidationError as e:
            raise invalid(
                "BATCH", f"--batch : une liste JSON de {{path, line?, end_line?, side?, text}} : {e.errors()[0]['msg']}"
            ) from None
    else:
        req = ReviewComment.model_validate(
            {"path": path, "line": line, "end_line": end_line or None, "side": side, "text": " ".join(text or [])}
        )
    debussy = wiring.debussy()

    def lines(x: Reviewed) -> str:
        told = handler_told(x)
        return f"reviewed {x.count}" + (f"  {told}" if told else "")

    output(debussy.cards.write(_needed(id), req, caller_of(debussy)), as_json, lines)


@app.command()
@guarded
def comment(
    text: Annotated[list[str] | None, typer.Argument(help="The comment (words joined).")] = None,
    id: Id = "",
    artifact: Annotated[int, typer.Option("--artifact", help="The artifact: its line in the card's journal (card show lists it).")] = 0,
    on_line: Annotated[
        int,
        typer.Option(
            "--line",
            help="The line of the artifact's text the comment is on, from 1 (0: the artifact as a whole, a capture or any form but a questionnaire).",
        ),
    ] = 0,
    end_line: Annotated[
        int | None,
        typer.Option("--end-line", help="With --line, the last line of a range of lines of the artifact's text (not before --line)."),
    ] = None,
    mark: Annotated[
        Mark | None,
        typer.Option(
            "--mark",
            help="Mark a capture's key and config at its commit (conform, adjust), or a line of a text (read: validée, invalidée); the Director alone.",
        ),
    ] = None,
    box: Annotated[
        str, typer.Option("--box", help="The id of a box of a dag the comment is on: it sends nothing and settles nothing.")
    ] = "",
    zone: Annotated[
        str,
        typer.Option(
            "--zone",
            help="A zone of a capture or of a prototype's frame, X,Y,W,H: proportions from 0 to 1, W = H = 0: a point; a text, no mark.",
        ),
    ] = "",
    batch: Annotated[
        Path | None,
        typer.Option(
            "--batch",
            help="Several comments in one go: a JSON file, a list of {artifact, text, mark, line, end_line, excerpt, nth, box, zone, frame} (frame: {w, h} pixels, with a zone of a prototype).",
        ),
    ] = None,
    as_json: Json = False,
) -> None:
    """Comment an artifact deposited on a card: a capture, and mark it (a text, --mark conform|adjust, or both), or a line or a range of lines of a file's text (--line, --end-line; a text, --mark conform|adjust read "validée"|"invalidée", or both), or a box of a dag (--box), or a zone of a capture or of a prototype (--zone, with a text and no mark); one, or a --batch; the handler is told once, and nothing moves."""
    req: Comment | Comments
    if batch is not None:
        try:
            req = Comments(comments=TypeAdapter(list[Comment]).validate_json(read_text(batch)))
        except ValidationError as e:
            raise invalid(
                "BATCH",
                f"--batch : une liste JSON de {{artifact, text, mark, line, end_line, excerpt, nth, box, zone, frame}} : {e.errors()[0]['msg']}",
            ) from None
    else:
        try:
            req = Comment.model_validate(
                {
                    "artifact": artifact,
                    "text": " ".join(text or []),
                    "mark": mark,
                    "line": on_line,
                    "end_line": end_line,
                    "box": box,
                    **({"zone": zone} if zone else {}),
                }
            )
        except ValidationError as e:
            raise invalid("ZONE", f"--zone : {e.errors()[0]['msg']}") from None
    debussy = wiring.debussy()

    def line(x: Commented) -> str:
        told = handler_told(x)
        head = f"commented {x.text}" if x.count == 1 else "\n".join([f"commented {x.count}:", *(f"  {t}" for t in x.text.split("\n"))])
        return head + (f"  {told}" if told and x.count == 1 else f"\n{told}" if told else "")

    output(debussy.cards.write(_needed(id), req, caller_of(debussy)), as_json, line)


@app.command()
@guarded
def tell(
    text: Annotated[list[str] | None, typer.Argument(help="What to say (words joined); or --prompt-file.")] = None,
    id: Id = "",
    prompt_file: Annotated[Path | None, typer.Option("--prompt-file", help="Read what to say from this file.")] = None,
    as_json: Json = False,
) -> None:
    """Say something to the card's handler; when it has none, the message makes it born, an agent the card owns."""
    body = read_text(prompt_file) if prompt_file else " ".join(text or [])
    debussy = wiring.debussy()
    told = debussy.cards.tell(_needed(id), body, caller_of(debussy))
    output(told, as_json, told_line)


@app.command()
@guarded
def talk(
    text: Annotated[list[str] | None, typer.Argument(help="What to say (words joined).")] = None,
    id: Id = "",
    agent: Annotated[str, typer.Option("--with", help="The agent to talk to: its id.")] = "",
    conversation: Annotated[str, typer.Option("--conversation", help="The conversation to speak in, by its name (archived or not).")] = "",
    new: Annotated[bool, typer.Option("--new", help="Begin another conversation with the agent.")] = False,
    as_json: Json = False,
) -> None:
    """Say something to an agent, as `debussy agent talk` does, with the card in its context: the message opens with where to read it.
    The Director's act: refused inside a session."""
    if not agent.strip():
        raise invalid("AGENT", "donnez un agent : --with <id>")
    debussy = wiring.debussy()
    told = debussy.cards.converse(_needed(id), agent.strip(), " ".join(text or []), caller_of(debussy), conversation=conversation, new=new)
    output(told, as_json, told_line)


@app.command()
@guarded
def relaunch(id: Id = "", as_json: Json = False) -> None:
    """Ask the card's handler where the card is, then to go on; when it has none, the handler its type gives is started."""
    debussy = wiring.debussy()
    told = debussy.cards.relaunch(_needed(id), caller_of(debussy))
    output(told, as_json, told_line)


@app.command()
@guarded
def progress(
    text: Annotated[list[str] | None, typer.Argument(help="Where the card is, in a few words on one line (words joined).")] = None,
    id: Id = "",
    as_json: Json = False,
) -> None:
    """Say where the card is, in a line of its journal; the last one is shown with its activity, on its board too."""
    debussy = wiring.debussy()
    said = debussy.cards.write(_needed(id), Progress(text=" ".join(text or [])), caller_of(debussy))
    output(said, as_json, lambda e: f"progress {id}: {e.text}")


@app.command()
@guarded
def branch(
    id: Id = "",
    head: Annotated[str, typer.Option(help="The branch the diff is read on (its exact name, pushed or not yet).")] = "",
    base: Annotated[str, typer.Option(help="The branch it is compared with; omitted: the repository's default branch.")] = "",
    repository: Annotated[str, typer.Option(help="The repository's id on the card's board; omitted: the default one.")] = "",
    as_json: Json = False,
) -> None:
    """Declare the head and the base the card's diff is read on in a repository (the last declaration of a repository wins); says how it reads now."""
    debussy = wiring.debussy()
    said = debussy.cards.write(_needed(id), Branch(head=head, base=base, repository=repository), caller_of(debussy))
    s = said.source

    def show(b: Any) -> str:
        out = f"branch {id}{' ' + s.repository if s.repository else ''}: {s.base} ← {s.head} ({s.source})"
        if s.missing:
            what = {"clone": s.clone, "base": s.base, "head": s.head}[s.missing]
            out += f"\n  {s.missing} missing: {what} (looked: {', '.join(s.looked)})"
        return out

    output(said, as_json, show)


def _wanted(n: int, flag: str) -> int:
    if n < 1:
        raise invalid("ID", f"give {flag}")
    return n


def handler_told(x: Any) -> str:
    """Whether a gesture reached the card's handler, or why not; empty when there is neither."""
    return f"told to the handler ({x.told})" if x.told else (f"not told: {x.why}" if x.why else "")


def _needed(id: str) -> str:
    if not id:
        raise invalid("ID", "give --id")
    return id
