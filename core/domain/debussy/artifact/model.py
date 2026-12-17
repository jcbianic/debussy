"""model: the words and the pure rules of the module Artefact (ADR 0060). Nothing here touches a file, a process or the ledger.

An **artifact** is a file or a link deposited on something it is told of only as an opaque owner, of a **type** whoever declares
the types gives it (`ArtifactType`: its id, label, category, **form**, whether it is optional or interactive, its axes). A form is one
of `FORMS`: a file shown as it is, a **questionnaire** (questions, each with its options), a **link** (an https address), **captures**
(screenshots, each a `Shot` of a key, a side and a config), a **prototype** (one HTML page) a **dag** (boxes joined by their needs,
each a small questionnaire: `Node`, `dag`, `graph`, `dag_states`; ADR 0025, D2 quater) or a **server** (what is deposited is only "ready to
look at, at this commit", `served`; the process is the Chantier's, ADR 0097). What one deposit holds is a `Deposit`;
each form is checked once, when it is deposited, by the rules below (`questionnaire`, `dag`, `manifest` and `configured`, `prototype`,
`is_image`, `checked_url`, and `criteria`, the contract a file promises when its type declares one), which `Artifacts.prepare` picks by form; a link's source is read from its address, `link_kind`. `applicable` says which questions of a questionnaire are asked,
given the options chosen; `versions`, how an owner's artifacts make versions of each type, and `shelves`, how they are shown, by
category and type."""

from __future__ import annotations

import hashlib
import json
import re
import tomllib
from collections.abc import Collection, Iterable, Iterator, Mapping, Sequence
from dataclasses import dataclass
from typing import Any, Literal, NamedTuple, Protocol
from urllib.parse import urlsplit

from debussy.kernel.caller import Caller
from debussy.kernel.errors import DomainError, invalid, refused
from debussy.kernel.text import TITLE_MAX, checked_title

INTERACTIVES = ("never", "optional", "always")  # an artifact type's `interactive`: whether a deposit of it may suspend the verdict
AXES_MAX = 4  # the most axes a captures artifact declares
AXIS_VALUES_MAX = 12  # the most values an axis has
URL_MAX = 2000  # the longest address of a link
PROOFS = (
    "test",
    "capture",
    "structure",
)  # what a criterion of a contract may promise, in canonical order; review is not promised, it contests


@dataclass(frozen=True)
class Form:
    """What a form allows (518): what a rule outside this module asks of it, never its name (`test_no_form_is_named_outside_artifact`)."""

    recipe: str = ""  # the use of the recipe it may cite: "produces" (it takes what the recipe writes), "serves" (the Director launches it), "merges" (the Director runs it on the address deposited); "": none
    deposit: str = "files"  # how it is deposited: "files", "address" (an https address, no file), "commit" (ready at a commit, no file)
    text: bool = (
        False  # a text read line by line: commented line by line, the one form a contract, a plan, a review or a walkthrough is declared on
    )
    shots: bool = False  # screenshots along axes, at the commit they were taken at: the one form with axes; its files are given by path
    frame: bool = False  # one page played in an isolated frame: commented on a zone of the frame
    boxes: bool = False  # boxes answered one by one: deposited again, it is checked against the version before (reopen, dropped)
    commented: bool = True  # its whole takes a comment (a questionnaire is answered, never commented)
    handed: bool = False  # a version of it may be what its owner hands on (handoff)
    interactives: tuple[str, ...] = INTERACTIVES  # the interactives a type of it may declare, its default first


FORMS: Mapping[str, Form] = {  # an artifact type's `form`, by name, and what each allows: the one place a form's rule is written
    "file": Form(recipe="produces", text=True, handed=True),
    "questionnaire": Form(commented=False, interactives=("always", "never", "optional")),
    "link": Form(recipe="merges", deposit="address", handed=True),
    "captures": Form(recipe="produces", shots=True, handed=True),
    "prototype": Form(frame=True),
    "dag": Form(boxes=True, interactives=("always",)),
    "server": Form(recipe="serves", deposit="commit"),
}


def undeclared(address: bool) -> str:
    """The form of a type no declarant gives: a link when it is deposited by an address, else a file."""
    return "link" if address else "file"


@dataclass(frozen=True)
class ArtifactType:
    """A type of artifact as its declarant gives it."""

    id: str
    label: str
    group: str = ""  # the category it is filed under, with the others of the same group; empty: none
    form: str = "file"  # FORMS: a file shown as it is, a questionnaire answered question by question, a link, captures (screenshots), or a prototype (one HTML page, played apart)
    optional: bool = False  # its owner may never carry it: it is shown from its first deposit, and nothing may require it
    interactive: str = "never"  # INTERACTIVES: "always" suspends the verdict at each deposit, "optional" when deposited with the flag
    description: str = ""  # what it must hold, in a few lines of free text: told to whoever deposits it when it is asked for
    axes: tuple[tuple[str, tuple[str, ...]], ...] = ()  # captures only: the axes a capture's config gives a value on, each with its values
    default: tuple[
        tuple[str, str], ...
    ] = ()  # captures only: the value of each axis a capture takes when it names none; empty: the first of each axis
    skill: str = (
        ""  # the recipe (ADR 0067): the name of the skill that knows how to produce and deposit this type; told to whoever deposits it
    )
    run: tuple[
        str, ...
    ] = ()  # server, captures or file, from its recipe: the command the Director's launch runs, already split; `{port}` is the port asked of the OS
    cwd: str = ""  # server, or its recipe: a folder of the repository, relative to its root; empty: the root
    repository: str = ""  # server, or its recipe: the id of one of the repositories its declarant gives; empty: the default one
    recipe: str = ""  # server, captures or file: the id of the recipe (ADR 0099) it takes its command from; empty: none
    publish: str = ""  # link: the id of the recipe (ADR 0099) that publishes the Director's review on the pull request; empty: none
    publish_run: tuple[str, ...] = ()  # link, from that recipe: the command, already split; `{review}` is the file of the review
    ready: int = 0  # server: the seconds its launch has to answer, from its recipe; 0: the Chantier's default
    contract: str = ""  # file: the title of the section where its markdown writes the criteria of a contract (ADR 0072); empty: none
    plan: bool = False  # file: its markdown holds the `toml contract` block, the tickets that carry the contract's criteria (ADR 0072)
    findings: bool = False  # file: its markdown is a review whose `[Rn: Cn]` bullets and headings are findings, read at the deposit
    walkthrough: bool = False  # file: its markdown is the walkthrough, read at the deposit as a preamble and steps (`walkthrough`), each anchored to lines of the diff
    cite: bool = True  # false: a thread that says its id or its label does not cite it (its address still does): a word of the language that it spells
    handoff: bool = False  # file, link or captures: what its owner hands to the team that follows it; the one cited by its last green version (ADR 0119)

    @property
    def answered(self) -> bool:
        """The Director answers it in the console: a form answered there (questionnaire, dag, prototype) or a type whose deposit may
        suspend the verdict. Not `interactive` alone, which only says a deposit suspends the verdict (ADR 0025, D4 ter)."""
        return self.form in ("questionnaire", "dag", "prototype") or self.interactive != "never"

    @property
    def reference(self) -> str:
        """The config of reference of a captures type, canonical (`axis=value,…`): the one a capture with no config is taken in, the one
        a page opens on. The declared default, an axis it leaves out on its first value; empty: no axis."""
        given = dict(self.default)
        return ",".join(f"{a}={given.get(a, v[0])}" for a, v in sorted(self.axes))


@dataclass(frozen=True)
class Question:
    """A question of a questionnaire: its id (a word), its text, its options (id, label), and what may come with it: its context, its
    background (the wider context, Markdown, folded in the console), the option whoever deposits it recommends and why, and the option of an earlier question it follows (`after`: (question, option); it is
    asked only when that option was chosen)."""

    id: str
    text: str
    options: tuple[tuple[str, str], ...]
    context: str = ""
    recommend: str = ""
    why: str = ""
    after: tuple[str, str] | None = None
    background: str = ""

    def option(self, id: str) -> str | None:
        """The label of the option `id`, or None."""
        return next((label for o, label in self.options if o == id), None)


@dataclass(frozen=True)
class Node:
    """A box of a dag: its id (a word), its one-line label, the boxes it needs (ids), what it decides (`context`, Markdown), its
    questions (none: the box is dashed) and whether its writer reopens it (`reopen`: its questions change though it was done)."""

    id: str
    label: str
    needs: tuple[str, ...] = ()
    context: str = ""
    questions: tuple[Question, ...] = ()
    reopen: bool = False


@dataclass(frozen=True)
class Proposal:
    """A proposal of a markdown file, to be settled: the bullet that opens with its marker `[Pn]` (`id`, `Pn`), the line it stands on
    (from 1) and what it says after the marker."""

    id: str
    line: int
    text: str


@dataclass(frozen=True)
class Finding:
    """A finding of a review: the bullet or heading that opens with `[Rn]` or `[Rn: C3, C5]` (`id`, the line it stands on, from 1,
    the criteria it names, and what it says after the marker)."""

    id: str
    line: int
    criteria: tuple[str, ...]
    text: str


@dataclass(frozen=True)
class Anchor:
    """What a step of a walkthrough designates in the diff, without copying it: a file (`path`), a `side` (`new` or `old`) and the lines
    `line` to `end`. `text` is its print, the text of those lines when the deposit was made (empty until its owner reads the diff). `legend` is the one line its author says of it
    (optional, ADR 0120 amended, 2026-12-14; omitted from `_step` when empty)."""

    path: str
    side: str
    line: int
    end: int
    text: str = ""
    legend: str = ""


@dataclass(frozen=True)
class Context:
    """The code a step quotes to be understood: its language, the `path` and lines `line` to `end` it comes from, and its `body`."""

    lang: str
    path: str
    line: int
    end: int
    body: str


@dataclass(frozen=True)
class Step:
    """A step of a walkthrough: its `title`, the line (from 1) of its heading, its `why` (markdown), the `attention` it draws (empty:
    none), the `anchors` that designate its diff (one at least when written) and the `contexts` it quotes. Its `print` is what
    identifies it from one deposit to the next: the step as `content` keeps it, without its place (`line`). A field of a step or of
    an anchor added later is omitted from `_step` when empty, so that the print of a step that does not use it never moves."""

    title: str
    line: int
    why: str
    attention: str = ""
    anchors: tuple[Anchor, ...] = ()
    contexts: tuple[Context, ...] = ()

    @property
    def print(self) -> str:
        return _digest({k: v for k, v in _step(self).items() if k != "line"})


@dataclass(frozen=True)
class Criterion:
    """A criterion of a contract: the bullet `- [Cn: proofs] text` of the section a type names, its marker (`id`, `Cn`), the line it
    stands on (from 1), the proofs it promises (among `PROOFS`, once each, in canonical order) and what it says."""

    id: str
    line: int
    proofs: tuple[str, ...]
    text: str


@dataclass(frozen=True)
class Ticket:
    """A ticket of the plan's `toml contract` block (ADR 0072): its `id`, the criteria it carries (`Cn`), and the structure it promises, each
    optional: its `bricks`, its `edges` (`+a→b`, `-a→b`: `a` imports `b`) and its `interfaces` (`+brick:Name`, `-brick:Name`)."""

    id: str
    criteria: tuple[str, ...]
    bricks: tuple[str, ...] = ()
    edges: tuple[str, ...] = ()
    interfaces: tuple[str, ...] = ()


@dataclass(frozen=True)
class Proof:
    """A key of a proof plan: what a capture proves (a screen), what to expect of it, and the configs it is asked in (each canonical,
    `axis=value,…` by axis name; empty: the plan has no axes)."""

    id: str
    label: str
    expect: str
    configs: tuple[str, ...] = ("",)


@dataclass(frozen=True)
class Plan:
    """A proof plan, read from the manifest of a deposit: the axes a config varies on (each with its values) and the keys."""

    axes: tuple[tuple[str, tuple[str, ...]], ...] = ()
    keys: tuple[Proof, ...] = ()


@dataclass(frozen=True)
class Shot:
    """What makes a file a capture: the key it proves, its one-line description, its side (one of SIDES), and, optionally, its config
    (`axis=value,…`), what to expect of it, and the label of what it was taken from (`ref`: a branch, a commit; the commit of its
    version is `Deposit.commit`, given by the owner)."""

    key: str
    description: str
    side: str
    config: str = ""
    expect: str = ""
    ref: str = ""


@dataclass(frozen=True)
class Deposit:
    """What one deposit holds: its type (one its declarant gives), its file, the path in its owner's folder of the media where Debussy keeps it (`<type>/<uid>-<name>`, or `<uid>-<name>` on a line from before; empty for a link),
    its address when its type is a link, its questions when its type is a questionnaire, the capture it is when it is captures (read at
    the deposit; `plan`: the manifest's plan, on the lines from before), the `commit` the capture is tied to and its date `commit_at`
    (empty on a line from before), `set`, the token the files of one deposit share (empty on a line from before: it joins the
    version open, as it always did), and whether it is interactive: it suspends the verdict until it is answered."""

    type: str
    file: str
    questions: tuple[Question, ...] = ()
    set: str = ""
    url: str = ""
    plan: Plan | None = None
    shot: Shot | None = None
    interactive: bool = False
    commit: str = ""
    commit_at: str = ""
    nodes: tuple[Node, ...] = ()  # a dag: its boxes, in the order of its file (its questions are theirs, not `questions`)
    dropped: tuple[str, ...] = ()  # a dag: the boxes its writer drops
    path: str = ""  # a server: the page the Director's tab opens on (starts with `/`), kept in `content`; `commit` is its version
    proposals: tuple[Proposal, ...] = ()  # a markdown file: its bullets that open with `[Pn]`, read at the deposit and kept in `content`
    criteria: tuple[
        Criterion, ...
    ] = ()  # a file whose type declares a contract: the criteria of its section, read at the deposit and kept in `content`
    findings: tuple[Finding, ...] = ()  # a file whose type marks a review: its `[Rn]` findings, read at the deposit and kept in `content`
    preamble: str = ""  # a walkthrough: what its file says before its first step, kept in `content` (omitted when empty)
    steps: tuple[Step, ...] = ()  # a file whose type declares a walkthrough: its steps, read at the deposit and kept in `content`
    tickets: tuple[Ticket, ...] = ()  # a file whose type declares a plan: the tickets of its `toml contract` block, kept in `content`

    @property
    def every_question(self) -> tuple[Question, ...]:
        """The questions the deposit asks, whichever its form: a questionnaire's, or those of each box of a dag."""
        return self.questions or tuple(q for n in self.nodes for q in n.questions)


@dataclass(frozen=True)
class Artifact:
    """An artifact as its table keeps it (ADR 0060): its place, the place of its line in its owner's journal, which is also how it is
    known; when and by whom it was deposited, the name it was deposited with (a link's title), what it holds, and the place of the line
    that pruned its file (0: kept)."""

    place: int
    at: str
    actor: Caller
    name: str
    deposit: Deposit
    pruned: int = 0


@dataclass(frozen=True)
class Version:
    """A version of a type of artifact: its artifacts, in order, and the place of the last seal that closed it (0: still open)."""

    artifacts: tuple[Artifact, ...]
    closed: int = 0


def address(url: str) -> str:
    """A link's address as it is told apart: the fragment (`#…`) and the trailing slash left out. One rule, for a deposit as it is
    checked and for a line from before, read again."""
    return url.split("#", 1)[0].rstrip("/")


def versions(held: Iterable[Artifact], seals: Mapping[int, Collection[str]]) -> dict[str, list[Version]]:
    """The versions of each type its owner holds, in order. Artifacts and seals (a place, and the types it closes) are of one sequence,
    the places of the owner's journal, so a version closes where its owner says. A version is closed by a seal on its type; captures tied
    to a commit open a new one at a new commit (two deposits at one commit are one version); any other deposit joins the open version
    when it shares the token of the last (one from before the tokens has none: it joins, as it always did). A link is no version of
    the last: its version is its address (`address`), so two addresses are two versions, in the order of their first deposit, and one
    address deposited again joins its own (the last title is the last artifact's), unless a seal closed it since. A seal on a closed
    version closes it again, at its own place. The one rule the owner's page and its recap both count by."""
    found: dict[str, list[tuple[list[Artifact], int]]] = {}
    closed: dict[str, bool] = {}
    last: dict[str, tuple[str, str]] = {}  # the token and the commit of a type's last deposit
    open_link: dict[tuple[str, str], int] = {}  # the version a link's address is deposited into, while it is open
    events: list[tuple[int, Artifact | Collection[str]]] = [(a.place, a) for a in held] + list(seals.items())
    for place, x in sorted(events, key=lambda e: e[0]):
        if isinstance(x, Artifact):
            d, t = x.deposit, x.deposit.type
            if d.url:
                key = (t, address(d.url))
                if key not in open_link:
                    found.setdefault(t, []).append(([], 0))
                    open_link[key] = len(found[t]) - 1
                found[t][open_link[key]][0].append(x)
                continue
            token, commit = last.get(t, ("", ""))
            if closed.get(t, True) or (d.commit and d.commit != commit) or (not d.commit and d.set and d.set != token):
                found.setdefault(t, []).append(([], 0))
                closed[t] = False
            last[t] = (d.set, d.commit)
            found[t][-1][0].append(x)
        else:
            for t in x:
                if not found.get(t):
                    continue
                if any(k[0] == t for k in open_link):
                    for k in [k for k in open_link if k[0] == t]:
                        i = open_link.pop(k)
                        found[t][i] = (found[t][i][0], place)
                else:
                    found[t][-1] = (found[t][-1][0], place)
                    closed[t] = True
    return {t: [Version(tuple(a), c) for a, c in vs] for t, vs in found.items()}


def version_of(artifact: Artifact, held: Iterable[Artifact], seals: Mapping[int, Collection[str]]) -> int:
    """The rank (from 1) of the version of its type `artifact` stands in, as `versions` counts them; 0 when `held` does not hold it."""
    shelf = versions([a for a in held if a.deposit.type == artifact.deposit.type], seals).get(artifact.deposit.type, [])
    return next((n for n, v in enumerate(shelf, 1) if any(a.place == artifact.place for a in v.artifacts)), 0)


class Declared(Protocol):
    """A type of artifact as its declarant gives it, whatever carries it (an `ArtifactType`, or a view of one): what a shelf reads."""

    @property
    def id(self) -> str: ...
    @property
    def group(self) -> str: ...
    @property
    def optional(self) -> bool: ...


def shelves(
    held: Iterable[Artifact], seals: Mapping[int, Collection[str]], declared: Sequence[Declared], named: Collection[str] = ()
) -> dict[str, list[tuple[str, list[Version]]]]:
    """What an owner holds, by category (its type's `group`, in the order it first comes; empty: none) and type (the order `declared`
    gives; a type no longer declared after, in the order it came), each type with its `versions`: every type declared, even with
    nothing deposited, but an optional one, which comes with its first deposit or once its owner names it (`named`); a category left with
    no type is omitted."""
    found = sorted(held, key=lambda a: a.place)
    shelved = versions(found, seals)
    known = {t.id: t for t in declared}
    seen = list(known)
    seen += [t for t in dict.fromkeys(a.deposit.type for a in found) if t not in known]
    out: dict[str, list[tuple[str, list[Version]]]] = {}
    for t in seen:
        a = known.get(t)
        if a and a.optional and not shelved.get(t) and t not in named:
            continue
        out.setdefault(a.group if a else "", []).append((t, shelved.get(t, [])))
    return out


def content(d: Deposit) -> str:
    """What only its form carries, as the table keeps it (JSON): a questionnaire's questions, a capture's shot, a plan from before."""
    found: dict[str, Any] = {}
    if d.questions:
        found["questions"] = [_question_data(q) for q in d.questions]
    if d.nodes:
        found["nodes"] = [
            {
                "id": n.id,
                "label": n.label,
                "needs": list(n.needs),
                "context": n.context,
                "reopen": n.reopen,
                "questions": [_question_data(q) for q in n.questions],
            }
            for n in d.nodes
        ]
    if d.dropped:
        found["dropped"] = list(d.dropped)
    if d.path:
        found["path"] = d.path
    if d.proposals:
        found["proposals"] = [{"id": p.id, "line": p.line, "text": p.text} for p in d.proposals]
    if d.criteria:
        found["criteria"] = [{"id": c.id, "line": c.line, "proofs": list(c.proofs), "text": c.text} for c in d.criteria]
    if d.findings:
        found["findings"] = [{"id": f.id, "line": f.line, "criteria": list(f.criteria), "text": f.text} for f in d.findings]
    if d.preamble:
        found["preamble"] = d.preamble
    if d.steps:
        found["steps"] = [_step(t) for t in d.steps]
    if d.tickets:
        found["tickets"] = [
            {"id": t.id, "criteria": list(t.criteria), "bricks": list(t.bricks), "edges": list(t.edges), "interfaces": list(t.interfaces)}
            for t in d.tickets
        ]
    if d.plan:
        found["plan"] = {
            "axes": {a: list(v) for a, v in d.plan.axes},
            "keys": [{"id": k.id, "label": k.label, "expect": k.expect, "configs": list(k.configs)} for k in d.plan.keys],
        }
    if d.shot:
        s = d.shot
        found["shot"] = {"key": s.key, "description": s.description, "side": s.side, "config": s.config, "expect": s.expect, "ref": s.ref}
    return json.dumps(found, ensure_ascii=False)


def _step(t: Step) -> dict[str, Any]:
    """A step as the table keeps it, and as its print is taken."""
    return {
        "title": t.title,
        "line": t.line,
        "why": t.why,
        "attention": t.attention,
        "anchors": [
            {"path": a.path, "side": a.side, "line": a.line, "end": a.end, "text": a.text, **({"legend": a.legend} if a.legend else {})}
            for a in t.anchors
        ],
        "contexts": [{"lang": c.lang, "path": c.path, "line": c.line, "end": c.end, "body": c.body} for c in t.contexts],
    }


def held(type: str, file: str, url: str, token: str, interactive: bool, text: str, commit: str, commit_at: str) -> Deposit:
    """A deposit read back from its row: `text`, its `content`."""
    x = json.loads(text)
    plan = x.get("plan")
    shot = x.get("shot")
    return Deposit(
        type=type,
        file=file,
        questions=tuple(_question_of(q) for q in x.get("questions", ())),
        set=token,
        url=url,
        plan=Plan(
            tuple((a, tuple(v)) for a, v in plan["axes"].items()),
            tuple(Proof(k["id"], k["label"], k["expect"], tuple(k["configs"])) for k in plan["keys"]),
        )
        if plan
        else None,
        shot=Shot(shot["key"], shot["description"], shot["side"], shot["config"], shot["expect"], shot["ref"]) if shot else None,
        interactive=interactive,
        commit=commit,
        commit_at=commit_at,
        nodes=tuple(
            Node(n["id"], n["label"], tuple(n["needs"]), n["context"], tuple(_question_of(q) for q in n["questions"]), n["reopen"])
            for n in x.get("nodes", ())
        ),
        dropped=tuple(x.get("dropped", ())),
        path=x.get("path", ""),
        proposals=tuple(Proposal(p["id"], p["line"], p["text"]) for p in x.get("proposals", ())),
        criteria=tuple(Criterion(c["id"], c["line"], tuple(c["proofs"]), c["text"]) for c in x.get("criteria", ())),
        findings=tuple(Finding(f["id"], f["line"], tuple(f["criteria"]), f["text"]) for f in x.get("findings", ())),
        preamble=x.get("preamble", ""),
        steps=tuple(
            Step(
                t["title"],
                t["line"],
                t["why"],
                t["attention"],
                tuple(Anchor(a["path"], a["side"], a["line"], a["end"], a["text"], a.get("legend", "")) for a in t["anchors"]),
                tuple(Context(c["lang"], c["path"], c["line"], c["end"], c["body"]) for c in t["contexts"]),
            )
            for t in x.get("steps", ())
        ),
        tickets=tuple(
            Ticket(t["id"], tuple(t["criteria"]), tuple(t["bricks"]), tuple(t["edges"]), tuple(t["interfaces"]))
            for t in x.get("tickets", ())
        ),
    )


_PROPOSAL = re.compile(r"[-*] \[(P\d+)\]\s+(.*\S)\s*")
_FENCE = re.compile(r"(```|~~~)")


def _unfenced(text: str) -> Iterator[tuple[int, str]]:
    """The lines of a markdown text (from 1) that stand outside a fenced block (``` or ~~~), the fences themselves left out: the walk
    that `proposals` and `criteria` share."""
    fenced = ""
    for n, line in enumerate(text.splitlines(), 1):
        if m := _FENCE.match(line.lstrip()):
            fenced = "" if fenced == m.group(1) else fenced or m.group(1)
        elif not fenced:
            yield n, line


def proposals(text: str) -> tuple[Proposal, ...]:
    """The proposals of a markdown text: its bullets (`-` or `*`) whose first word is `[P<n>]`, outside a fenced block, in the order
    of the file. A `Pn` that stands twice is refused (`PROPOSAL`) with both lines: its identity is what makes it a marker."""
    found: dict[str, Proposal] = {}
    for n, line in _unfenced(text):
        if m := _PROPOSAL.fullmatch(line.strip()):
            if m.group(1) in found:
                raise invalid(
                    "PROPOSAL",
                    f"{m.group(1)} est posé deux fois, aux lignes {found[m.group(1)].line} et {n} : un repère ne se réemploie pas",
                )
            found[m.group(1)] = Proposal(m.group(1), n, m.group(2))
    return tuple(found.values())


_FINDING = re.compile(r"(?:[-*]|#{1,6})[ \t]+\[(R\d+)(?::\s*(C\d+(?:\s*,\s*C\d+)*))?\]\s+(.*\S)\s*")


def findings(text: str) -> tuple[Finding, ...]:
    """The findings of a markdown text: its bullets (`-` or `*`) and headings whose first word is `[R<n>]` or `[R<n>: C<m>, …]`, outside a
    fenced block, in the order of the file. An `Rn` that stands twice is refused (`FINDING`) with both lines."""
    found: dict[str, Finding] = {}
    for n, line in _unfenced(text):
        if m := _FINDING.fullmatch(line.strip()):
            if m.group(1) in found:
                raise invalid(
                    "FINDING",
                    f"{m.group(1)} est posé deux fois, aux lignes {found[m.group(1)].line} et {n} : un constat ne se réemploie pas",
                )
            named = tuple(c.strip() for c in m.group(2).split(",")) if m.group(2) else ()
            found[m.group(1)] = Finding(m.group(1), n, named, m.group(3))
    return tuple(found.values())


WALKTHROUGH_MAX = 64 * 1024  # bytes: the size of a walkthrough's file
STEPS_MAX = 40
_STEP = re.compile(r"##[ \t]+(.*\S)\s*")
_OPEN = re.compile(r"(```+|~~~+)(.*)")
_RANGE = r"(\S+):(\d+)(?:-(\d+))?"
_ANCHOR = re.compile(rf"diff {_RANGE}( old)?(?: : (\S.*))?")
_CONTEXT = re.compile(rf"(\S+) {_RANGE}")
_ATTENTION = re.compile(r">[ \t]*\[!WARNING\][ \t]*(.*)")


def _refused(line: int, why: str) -> DomainError:
    return invalid("WALKTHROUGH", f"ligne {line} : {why}" if line else why)


def walkthrough(text: str) -> tuple[str, tuple[Step, ...]]:
    """The preamble and the steps of a walkthrough. Each step opens on a level-2 heading outside a fenced block; what comes before the
    first is the preamble (trimmed; a first level-1 heading, the title of the file, is not part of it; a fenced block stays whole). A step holds its **why** (the markdown that is none of the following, required), its **anchors** (one at least; a fenced block
    `diff <path>:<from>[-<to>] [old] [: <legend>]` with no body: it designates lines of the diff, never copies them; side `new` unless `old`), its
    **contexts** (a fenced block `<lang> <path>:<from>[-<to>]` with a body; one with no `path:lines` stays code in the why) and at most
    one **point of attention** (a quote that opens with `> [!WARNING]`). Refused `WALKTHROUGH`, with its line, on the first fault."""
    if len(text.encode()) > WALKTHROUGH_MAX:
        raise _refused(0, f"la visite dépasse {WALKTHROUGH_MAX // 1024} Ko")
    lines = text.splitlines()
    out: list[dict[str, Any]] = []
    before: list[str] = []
    i = 0
    while i < len(lines):
        n, line = i + 1, lines[i]
        if m := _OPEN.match(line.lstrip()):
            fence, info = m.group(1), m.group(2).strip()
            j = i + 1
            while j < len(lines) and lines[j].strip() != fence:
                j += 1
            if j == len(lines):
                raise _refused(n, "un bloc de code n'est pas fermé")
            body = lines[i + 1 : j]
            i = j + 1
            if not out:
                before.extend(lines[n - 1 : j + 1])
                continue
            step = out[-1]
            if info.startswith("diff "):
                a = _ANCHOR.fullmatch(info)
                if not a:
                    raise _refused(
                        n, f"une ancre s'écrit `diff chemin:début-fin` (`old` après, puis `: légende` si on en veut une), pas `{info}`"
                    )
                if any(b.strip() for b in body):
                    raise _refused(n, "une ancre n'a pas de corps : elle désigne la diff, elle ne la recopie pas")
                path, a_from, a_to = a.group(1), int(a.group(2)), int(a.group(3) or a.group(2))
                if a_from < 1 or a_to < a_from:
                    raise _refused(n, f"les lignes d'une ancre vont de 1 à la fin, dans l'ordre : {a_from}-{a_to}")
                step["anchors"].append(Anchor(path, "old" if a.group(4) else "new", a_from, a_to, legend=a.group(5) or ""))
            elif (c := _CONTEXT.fullmatch(info)) and c.group(1) != "diff":
                c_from, c_to = int(c.group(3)), int(c.group(4) or c.group(3))
                if c_from < 1 or c_to < c_from:
                    raise _refused(n, f"les lignes d'un contexte vont de 1 à la fin, dans l'ordre : {c_from}-{c_to}")
                if not any(b.strip() for b in body):
                    raise _refused(n, "un contexte n'est pas vide : il cite le code qu'il désigne")
                step["contexts"].append(Context(c.group(1), c.group(2), c_from, c_to, "\n".join(body)))
            else:
                step["why"].extend(lines[n - 1 : j + 1])
            continue
        if m := _STEP.fullmatch(line.strip()) if not line.startswith("###") else None:
            out.append({"title": m.group(1), "line": n, "why": [], "attention": None, "anchors": [], "contexts": []})
        elif out and (a := _ATTENTION.fullmatch(line.strip())):
            if out[-1]["attention"] is not None:
                raise _refused(n, "une étape n'a qu'un point d'attention")
            quoted = [a.group(1)] if a.group(1) else []
            while i + 1 < len(lines) and lines[i + 1].lstrip().startswith(">"):
                i += 1
                quoted.append(lines[i].lstrip()[1:].strip())
            out[-1]["attention"] = "\n".join(quoted).strip()
        elif out:
            out[-1]["why"].append(line)
        else:
            before.append(line)
        i += 1
    if not out:
        raise _refused(0, "aucune étape : une étape s'ouvre sur un titre de niveau 2 (`## …`)")
    if len(out) > STEPS_MAX:
        raise _refused(out[STEPS_MAX]["line"], f"{STEPS_MAX} étapes au plus")
    found: list[Step] = []
    for s in out:
        why = "\n".join(s["why"]).strip()
        if not why:
            raise _refused(s["line"], f"l'étape « {s['title']} » n'a pas de pourquoi")
        if not s["anchors"]:
            raise _refused(
                s["line"],
                f"l'étape « {s['title']} » ne désigne aucune ligne de la diff : une étape porte au moins une ancre, un bloc `diff chemin:début-fin` sans corps",
            )
        found.append(Step(s["title"], s["line"], why, s["attention"] or "", tuple(s["anchors"]), tuple(s["contexts"])))
    while before and not before[0].strip():
        before = before[1:]
    if before and re.fullmatch(r"#[ \t]+.*", before[0].strip()):
        before = before[1:]
    return "\n".join(before).strip(), tuple(found)


_HEADING = re.compile(r"(#{1,6})[ \t]+(.*\S)\s*")
_BULLET = re.compile(r"[-*] ")
_CRITERION = re.compile(r"[-*] \[(C\d+):([^\]]*)\]\s+(.*\S)\s*")
_SHAPE = "un critère s'écrit `- [Cn: preuves] intitulé` (preuves : test, capture, structure)"


def criteria(text: str, section: str) -> tuple[Criterion, ...]:
    """The criteria of a markdown text: each top-level bullet (`-` or `*` in column 0, outside a fenced block) of its `section`, the
    first heading whose text is exactly `section`, up to the next heading of the same level or higher. A bullet reads
    `- [C<n>: proofs] text`: proofs among `PROOFS`, at least one, each once, kept in canonical order. Refused `CONTRACT`, with its
    line, on the first fault: a bullet that is not so written, a `Cn` that stands twice, a proof that is unknown (review included),
    missing or repeated, a section that is absent or holds no criterion."""
    found: dict[str, Criterion] = {}
    level = 0
    for n, line in _unfenced(text):
        if m := _HEADING.fullmatch(line):
            if level and len(m.group(1)) <= level:
                break
            if not level and m.group(2) == section:
                level = len(m.group(1))
        elif level and _BULLET.match(line):
            m = _CRITERION.fullmatch(line)
            if not m:
                raise invalid("CONTRACT", f"ligne {n} : {_SHAPE}")
            names = [p.strip() for p in m.group(2).split(",")]
            for name in names:
                if name not in PROOFS or names.count(name) > 1:
                    raise invalid(
                        "CONTRACT", f"ligne {n} : {m.group(1)} promet « {name} », qui ne se promet pas (preuves : {', '.join(PROOFS)})"
                    )
            if m.group(1) in found:
                raise invalid(
                    "CONTRACT",
                    f"{m.group(1)} est posé deux fois, aux lignes {found[m.group(1)].line} et {n} : un critère ne se réemploie pas",
                )
            found[m.group(1)] = Criterion(m.group(1), n, tuple(p for p in PROOFS if p in names), m.group(3))
    if not found:
        raise invalid("CONTRACT", f"la section « {section} » est absente : chaque critère s'y écrit en puce")
    return tuple(found.values())


_BLOCK = "toml contract"
_TICKET_KEYS = ("id", "criteria", "bricks", "edges", "interfaces")
_TICKET_ID = re.compile(r"[\w.-]+")
_CRITERION_ID = re.compile(r"C\d+")
_EDGE = re.compile(r"([+-])([\w.-]+)→([\w.-]+)")
_INTERFACE = re.compile(r"([+-])([\w.-]+):(\S+)")


def _contract_blocks(text: str) -> list[str]:
    """The bodies of the fenced blocks of a markdown text whose info string is exactly `toml contract`; a block of any other kind, and what
    stands inside it, is left alone."""
    blocks: list[list[str]] = []
    fence = ""
    for line in text.splitlines():
        s = line.strip()
        if not fence:
            if m := re.match(r"(```+|~~~+)[ \t]*(.*)", s):
                fence = m.group(1)
                blocks.append([] if m.group(2).strip() == _BLOCK else None)  # type: ignore[arg-type]
        elif s.startswith(fence) and s.strip(fence[0]) == "":
            fence = ""
        elif blocks[-1] is not None:
            blocks[-1].append(line)
    return ["\n".join(b) for b in blocks if b is not None]


def tickets(text: str) -> tuple[Ticket, ...]:
    """The tickets of a plan's `toml contract` block (ADR 0072): `[[tickets]]` with `id` (one word, once), `criteria` (`Cn`, at least one) and,
    optionally, `bricks`, `edges` (`±a→b`) and `interfaces` (`±brick:Name`). The form is closed: another key, the table's too, is refused.
    Empty when the text has no such block; refused `CONTRACT`, naming the ticket, when the block is malformed, or twice."""
    blocks = _contract_blocks(text)
    if not blocks:
        return ()
    if len(blocks) > 1:
        raise invalid("CONTRACT", f"le plan a {len(blocks)} blocs ```{_BLOCK} : un seul porte les tickets")
    try:
        data = tomllib.loads(blocks[0])
    except tomllib.TOMLDecodeError as e:
        raise invalid("CONTRACT", f"le bloc ```{_BLOCK} n'est pas du TOML : {e}") from None
    if set(data) - {"tickets"}:
        raise invalid("CONTRACT", f"le bloc ```{_BLOCK} ne contient que [[tickets]] (pas « {sorted(set(data) - {'tickets'})[0]} »)")
    rows = data.get("tickets")
    if not isinstance(rows, list) or not rows:
        raise invalid("CONTRACT", f"le bloc ```{_BLOCK} ne porte aucun [[tickets]]")
    found: dict[str, Ticket] = {}
    for n, row in enumerate(rows, 1):
        name = row.get("id") if isinstance(row, dict) else None
        where = name if isinstance(name, str) and _TICKET_ID.fullmatch(name) else f"le ticket n°{n}"

        def bad(why: str, where: str = where) -> DomainError:
            return invalid("CONTRACT", f"{where} : {why}")

        if not isinstance(row, dict):
            raise bad("un ticket est une table [[tickets]]")
        if unknown := [k for k in row if k not in _TICKET_KEYS]:
            raise bad(
                f"la clé « {unknown[0]} » n'existe pas (clés : {', '.join(_TICKET_KEYS)}) ; un ticket ne cite jamais de test, la preuve déclare son critère"
            )
        if where != name:
            raise bad("`id` est un mot, écrit une fois")
        if name in found:
            raise bad("`id` est déjà celui d'un autre ticket")
        lists = {k: _words(row.get(k, []), k, bad) for k in _TICKET_KEYS[1:]}
        if not lists["criteria"]:
            raise bad("`criteria` cite au moins un critère du cadrage")
        for c in lists["criteria"]:
            if not _CRITERION_ID.fullmatch(c):
                raise bad(f"« {c} » n'est pas un critère (`Cn`, par exemple C1)")
        for edge in lists["edges"]:
            if not _EDGE.fullmatch(edge):
                raise bad(f"l'arête « {edge} » s'écrit `+a→b` ou `-a→b` (a importe b)")
        for i in lists["interfaces"]:
            if not _INTERFACE.fullmatch(i):
                raise bad(f"l'interface « {i} » s'écrit `+brique:Nom` ou `-brique:Nom`")
        found[name] = Ticket(name, *(tuple(lists[k]) for k in _TICKET_KEYS[1:]))
    return tuple(found.values())


def _words(value: Any, key: str, bad: Any) -> list[str]:
    if not isinstance(value, list) or not all(isinstance(x, str) and x.strip() for x in value):
        raise bad(f"`{key}` est une liste de textes")
    return value


def _question_data(q: Question) -> dict[str, Any]:
    return {
        "id": q.id,
        "text": q.text,
        "options": [list(o) for o in q.options],
        "context": q.context,
        "recommend": q.recommend,
        "why": q.why,
        "after": list(q.after) if q.after else None,
        "background": q.background,
    }


def _question_of(x: dict[str, Any]) -> Question:
    options = tuple((str(o), str(label)) for o, label in x["options"])
    after = x.get("after")
    return Question(
        x["id"],
        x["text"],
        options,
        x.get("context", ""),
        x.get("recommend", ""),
        x.get("why", ""),
        (after[0], after[1]) if after else None,
        background=x.get("background", ""),
    )


# ---------------------------------------------------------------------------------------------------------------- the forms' rules

TEXT_MAX = 300  # a question's text, a capture's `expect`: one line
QUESTIONS_MAX = 20
CONTEXT_MAX = 600  # a question's context: its description, always shown under its title, 2 to 3 lines
BACKGROUND_MAX = 4000  # a question's background: the wider context, Markdown, folded under its description
SIDES = ("before", "after")
_REF = re.compile(r"[A-Za-z0-9._/@+-]{1,100}")
_IMAGES = (b"\x89PNG\r\n\x1a\n", b"\xff\xd8\xff", b"GIF87a", b"GIF89a")  # what an image starts with (WebP: RIFF…WEBP, below)
_NUMBERED = re.compile(
    r"\s*[A-Za-z]{0,2}\d{1,2}\s*[.):\u2013-]"
)  # « Q1. », « 2) », « S1 - » (and its en dash): a title that reads only next to another
_WORD = re.compile(r"[a-z0-9][a-z0-9_-]{0,39}")


def questionnaire(text: str) -> tuple[Question, ...]:
    """The questions of a questionnaire's file, checked whole (a mistake is refused with its place): TOML, a `[[questions]]` table per
    question, each with `id` (a word), `text` (one line), `context` (`CONTEXT_MAX` characters at most, not blank), `options` (two at
    least, `{ id, label }`), and, optionally, `background` (Markdown, `BACKGROUND_MAX` characters at most), `recommend` (one of its options), `why`, and
    `after = { question, option }` (an option of an earlier question: it is asked only when that one was
    chosen)."""
    try:
        data = tomllib.loads(text)
    except tomllib.TOMLDecodeError as e:
        raise invalid("QUESTIONNAIRE", f"un questionnaire est un fichier TOML : {e}") from None
    if set(data) - {"questions"}:
        raise invalid("QUESTIONNAIRE", f"clé inconnue {sorted(set(data) - {'questions'})[0]!r} (connue : questions)")
    raw = data.get("questions")
    if not isinstance(raw, list) or not raw or not all(isinstance(q, dict) for q in raw):
        raise invalid("QUESTIONNAIRE", "un questionnaire pose au moins une question ([[questions]])")
    if len(raw) > QUESTIONS_MAX:
        raise invalid("QUESTIONNAIRE", f"{QUESTIONS_MAX} questions au plus, pas {len(raw)}")
    found = tuple(_question(q, f"questions[{i}]") for i, q in enumerate(raw))
    ids = [q.id for q in found]
    if twice := sorted({x for x in ids if ids.count(x) > 1}):
        raise invalid("QUESTIONNAIRE", f"questions : {twice[0]} est posée deux fois")
    for i, q in enumerate(found):
        if q.after:
            _checked_after(q, found, i)
    return found


def _checked_after(
    q: Question, found: tuple[Question, ...], i: int, at: str = "", code: str = "QUESTIONNAIRE", elsewhere: Collection[str] = ()
) -> None:
    """A condition names an earlier question and one of its options: a question after itself or a later one is refused, so no cycle.
    `elsewhere`: the questions of the other boxes of a dag, which a condition does not reach (it stays in its box)."""
    at = (at or f"questions[{i}]") + ".after"
    parent, option = q.after or ("", "")
    names = [x.id for x in found]
    if parent in elsewhere:
        raise invalid(code, f"{at}.question : {parent} est dans une autre boîte, une condition reste dans sa boîte")
    if parent not in names:
        raise invalid(code, f"{at}.question : {parent} n'existe pas ({', '.join(names)})")
    if parent == q.id:
        raise invalid(code, f"{at}.question : {parent} ne peut pas dépendre d'elle-même")
    if names.index(parent) > i:
        raise invalid(code, f"{at}.question : {parent} vient après, une condition porte sur une question d'avant")
    if found[names.index(parent)].option(option) is None:
        raise invalid(code, f"{at}.option : {option} n'est pas une option de {parent}")


def applicable(questions: Sequence[Question], chosen: Mapping[str, str]) -> list[Question]:
    """The questions that are asked, in order, given the option chosen for each question (`chosen`: question id → option id; a question
    with no entry or a free answer has none): one that follows an option is asked only when that question is asked and chose it."""
    asked: list[Question] = []
    for q in questions:
        if q.after is None or (any(a.id == q.after[0] for a in asked) and chosen.get(q.after[0]) == q.after[1]):
            asked.append(q)
    return asked


def _question(q: dict[str, Any], at: str, code: str = "QUESTIONNAIRE") -> Question:
    def bad(where: str, why: str) -> DomainError:
        return invalid(code, f"{at}.{where} : {why}")

    if unknown := sorted(set(q) - {"id", "text", "options", "context", "background", "recommend", "why", "after"}):
        raise bad(unknown[0], "clé inconnue (connues : after, background, context, id, options, recommend, text, why)")
    id = q.get("id")
    if not isinstance(id, str) or not _WORD.fullmatch(id):
        raise bad("id", f"un mot est attendu (minuscules, chiffres, _ -), pas {id!r}")
    text = q.get("text")
    if not isinstance(text, str) or not text.strip() or "\n" in text.strip() or len(text) > TEXT_MAX:
        raise bad("text", f"une ligne, {TEXT_MAX} caractères au plus")
    if _NUMBERED.match(text):
        raise bad("text", "pas de numéro en tête (« Q1. », « 2) ») : le titre se lit seul")
    options = q.get("options")
    if not isinstance(options, list) or len(options) < 2 or not all(isinstance(o, dict) for o in options):
        raise bad("options", 'deux options au moins, { id = "…", label = "…" }')
    pairs: list[tuple[str, str]] = []
    for i, o in enumerate(options):
        oid, label = o.get("id"), o.get("label")
        if (
            set(o) - {"id", "label"}
            or not isinstance(oid, str)
            or not _WORD.fullmatch(oid)
            or not isinstance(label, str)
            or not label.strip()
        ):
            raise bad(f"options[{i}]", '{ id = "<un mot>", label = "<un texte>" }')
        pairs.append((oid, label.strip()))
    if len({p[0] for p in pairs}) < len(pairs):
        raise bad("options", "deux options ont le même id")
    extra = {k: q.get(k, "") for k in ("context", "background", "recommend", "why")}
    for k, v in extra.items():
        if not isinstance(v, str):
            raise bad(k, "un texte est attendu")
    if extra["recommend"] and extra["recommend"] not in {p[0] for p in pairs}:
        raise bad("recommend", f"{extra['recommend']!r} n'est pas une de ses options")
    if not extra["context"].strip() or len(extra["context"].strip()) > CONTEXT_MAX:
        raise bad(
            "context",
            f"obligatoire, {CONTEXT_MAX} caractères au plus : 2 à 3 lignes qui disent ce qui est demandé et ce qu'engage chaque option",
        )
    if len(extra["background"].strip()) > BACKGROUND_MAX:
        raise bad("background", f"{BACKGROUND_MAX} caractères au plus")
    after = q.get("after")
    cond: tuple[str, str] | None = None
    if after is not None:
        if not isinstance(after, dict) or set(after) != {"question", "option"} or not all(isinstance(v, str) and v for v in after.values()):
            raise bad("after", '{ question = "<id>", option = "<id>" }')
        cond = (after["question"], after["option"])
    return Question(
        id,
        text.strip(),
        tuple(pairs),
        extra["context"].strip(),
        extra["recommend"],
        extra["why"].strip(),
        cond,
        background=extra["background"].strip(),
    )


# ---------------------------------------------------------------------------------------------------------------- the dag

NODES_MAX = 16  # the most boxes a dag has
NODE_QUESTIONS_MAX = 6  # the most questions a box asks
CONTEXT_MAX = 600  # what a box's `context` may hold (characters), as short as a question's
NODE_STATES = ("dashed", "blocked", "ready", "done", "reopened")  # a box's state, by `dag_states`


def dag(text: str) -> tuple[tuple[Node, ...], tuple[str, ...]]:
    """The boxes of a dag's file and the boxes it drops, checked whole (a mistake is refused, code `DAG`, with its place): TOML, an
    optional `dropped` (ids), and a `[[nodes]]` table per box (`NODES_MAX` at most), each with `id` (a word), `label` (one line),
    `needs` (ids of boxes), optionally `context` and `reopen`, and its `[[nodes.questions]]` (`NODE_QUESTIONS_MAX` at most, none: the
    box is dashed), each as a questionnaire's question: its `after` names a question of its own box. Question ids are unique in the
    file; the graph is checked apart (`graph`)."""

    def bad(where: str, why: str) -> DomainError:
        return invalid("DAG", f"{where} : {why}" if where else why)

    try:
        data = tomllib.loads(text)
    except tomllib.TOMLDecodeError as e:
        raise bad("", f"un DAG est un fichier TOML : {e}") from None
    if unknown := sorted(set(data) - {"nodes", "dropped"}):
        raise bad("", f"clé inconnue {unknown[0]!r} (connues : dropped, nodes)")
    raw = data.get("nodes")
    if not isinstance(raw, list) or not raw or not all(isinstance(n, dict) for n in raw):
        raise bad("", "un DAG pose au moins une boîte ([[nodes]])")
    if len(raw) > NODES_MAX:
        raise bad("", f"{NODES_MAX} boîtes au plus, pas {len(raw)}")
    dropped = data.get("dropped", [])
    if not isinstance(dropped, list):
        raise bad("dropped", "une liste d'ids de boîtes est attendue")
    for i, x in enumerate(dropped):
        if not isinstance(x, str) or not _WORD.fullmatch(x):
            raise bad(f"dropped[{i}]", f"un mot est attendu (minuscules, chiffres, _ -), pas {x!r}")
    nodes = tuple(_node(n, f"nodes[{i}]") for i, n in enumerate(raw))
    graph([(n.id, n.needs) for n in nodes])
    seen: dict[str, str] = {}
    for i, n in enumerate(nodes):
        for j, q in enumerate(n.questions):
            if q.id in seen:
                raise bad(f"nodes[{i}].questions[{j}].id", f"{q.id} est déjà posée dans la boîte {seen[q.id]}")
            seen[q.id] = n.id
    for i, n in enumerate(nodes):
        elsewhere = {q: b for q, b in seen.items() if b != n.id}
        for j, q in enumerate(n.questions):
            if q.after:
                _checked_after(q, n.questions, j, f"nodes[{i}].questions[{j}]", "DAG", elsewhere)
    return nodes, tuple(dropped)


def _node(n: dict[str, Any], at: str) -> Node:
    def bad(where: str, why: str) -> DomainError:
        return invalid("DAG", f"{at}.{where} : {why}" if where else f"{at} : {why}")

    if unknown := sorted(set(n) - {"id", "label", "needs", "context", "reopen", "questions"}):
        raise bad(unknown[0], "clé inconnue (connues : context, id, label, needs, questions, reopen)")
    id = n.get("id")
    if not isinstance(id, str) or not _WORD.fullmatch(id):
        raise bad("id", f"un mot est attendu (minuscules, chiffres, _ -), pas {id!r}")
    label = n.get("label")
    if not isinstance(label, str) or not label.strip() or "\n" in label.strip() or len(label.strip()) > TITLE_MAX:
        raise bad("label", f"une ligne, {TITLE_MAX} caractères au plus")
    needs = n.get("needs", [])
    if not isinstance(needs, list) or not all(isinstance(x, str) for x in needs):
        raise bad("needs", "une liste d'ids de boîtes est attendue")
    context = n.get("context", "")
    if not isinstance(context, str):
        raise bad("context", "un texte est attendu")
    if len(context.strip()) > CONTEXT_MAX:
        raise bad("context", f"{CONTEXT_MAX} caractères au plus : ce que la boîte décide, en 2 ou 3 lignes")
    reopen = n.get("reopen", False)
    if not isinstance(reopen, bool):
        raise bad("reopen", "true ou false est attendu")
    asked = n.get("questions", [])
    if not isinstance(asked, list) or not all(isinstance(q, dict) for q in asked):
        raise bad("questions", "une liste de tables est attendue ([[nodes.questions]])")
    if len(asked) > NODE_QUESTIONS_MAX:
        raise bad("", f"{NODE_QUESTIONS_MAX} questions au plus, pas {len(asked)}")
    questions = tuple(_question(q, f"{at}.questions[{j}]", "DAG") for j, q in enumerate(asked))
    return Node(id, label.strip(), tuple(needs), context.strip(), questions, reopen)


def graph(boxes: Sequence[tuple[str, Sequence[str]]]) -> dict[str, int]:
    """The level of each box (`(id, needs)`, in the order of the file): 0 with no need, else 1 and the highest level of its needs. A mistake
    is refused (code `DAG`, with the place of the box): `NODES_MAX` boxes at most, an id twice, a need unknown or on itself, a cycle (named,
    `a → b → a`). It reads no question: a graph is a graph whatever hangs on its boxes."""
    if len(boxes) > NODES_MAX:
        raise invalid("DAG", f"{NODES_MAX} boîtes au plus, pas {len(boxes)}")
    ids = [b for b, _ in boxes]
    for i, (b, _) in enumerate(boxes):
        if b in ids[:i]:
            raise invalid("DAG", f"nodes[{i}].id : {b} est déjà une boîte")
    for i, (b, needs) in enumerate(boxes):
        for x in needs:
            if x == b:
                raise invalid("DAG", f"nodes[{i}].needs : {x} ne peut pas dépendre de lui-même")
            if x not in ids:
                raise invalid("DAG", f"nodes[{i}].needs : {x} n'existe pas ({', '.join(ids)})")
    wanted = dict(boxes)
    levels: dict[str, int] = {}

    def level(b: str, path: tuple[str, ...]) -> int:
        if b in path:
            raise invalid("DAG", f"le graphe a un cycle : {' → '.join((*path[path.index(b) :], b))}")
        if b not in levels:
            levels[b] = max((level(x, (*path, b)) + 1 for x in wanted[b]), default=0)
        return levels[b]

    for b in ids:
        level(b, ())
    return {b: levels[b] for b in ids}


def question_print(q: Question) -> str:
    """What identifies a question across versions: its id, its text, its options and its condition. Its order and its helps (`context`,
    `why`, `recommend`) are not in it: they change without making it another question."""
    return _digest([q.id, q.text, [list(o) for o in q.options], list(q.after) if q.after else None])


def fingerprint(n: Node) -> str:
    """What identifies a box across versions: the prints of its questions, by id. Its order, label, needs and helps change without
    making it another box."""
    return _digest(sorted([q.id, question_print(q)] for q in n.questions))


def _digest(x: Any) -> str:
    return hashlib.sha256(json.dumps(x, ensure_ascii=False, sort_keys=True).encode()).hexdigest()[:16]


class Given(NamedTuple):
    """What was answered to a question: the `place` of the deposit it was answered on, the option chosen (empty: a note alone), and
    `answer`, whatever the owner shows of it. An owner hands it in as a plain tuple."""

    place: int
    option: str
    answer: Any = None


@dataclass(frozen=True)
class NodeState:
    """A box as `dag_states` reads it: its `state` (one of `NODE_STATES`), its `level`, the boxes that need it (`unblocks`), the print
    of each of its questions, and the answers kept on the questions whose own print did not change since they were answered."""

    id: str
    state: Literal["dashed", "blocked", "ready", "done", "reopened"]
    level: int
    unblocks: tuple[str, ...]
    prints: tuple[tuple[str, str], ...]
    answers: Mapping[str, Any]


def answers_kept(history: Sequence[tuple[int, Sequence[Question]]], replies: Mapping[str, tuple[int, str, Any]]) -> dict[str, Any]:
    """The answers that stand on the last version of a type's questions, by question id. `history`: its versions, oldest first, each its
    place and its questions; `replies`: the last answer to each question, whichever version it was given on. An answer stands while its
    question has, on the version it was given on, the print it has now (`question_print`): one rule for a dag's boxes and a questionnaire."""
    if not history:
        return {}
    prints = {place: {q.id: question_print(q) for q in qs} for place, qs in history}
    return {q.id: g[2] for q in history[-1][1] if (g := replies.get(q.id)) and prints.get(g[0], {}).get(q.id) == question_print(q)}


def dag_states(history: Sequence[tuple[int, Sequence[Node]]], replies: Mapping[str, tuple[int, str, Any]]) -> dict[str, NodeState]:
    """The state of each box of a dag's last version, by id and in the order of its file. `history`: its versions, oldest first, each
    its place and its boxes; `replies`: the last answer to each question, whichever version it was given on (by question id).

    A question counts if its last answer was given on a version where its box had the same fingerprint; a box is done when each of
    its questions posed (`applicable`) counts. States, in this order: dashed (no question), done, blocked (a need is not done),
    reopened (answered once, no longer done), ready. A done box stays done when a need is reopened: no cascade."""
    if not history:
        return {}
    given = {q: Given(*g) for q, g in replies.items()}
    current = history[-1][1]
    levels = graph([(n.id, n.needs) for n in current])
    boxes = {place: {n.id: n for n in nodes} for place, nodes in history}
    homes: dict[str, set[str]] = {}  # the boxes each question was ever asked in
    for _, nodes in history:
        for n in nodes:
            for q in n.questions:
                homes.setdefault(q.id, set()).add(n.id)
    every = answers_kept([(p, [q for n in nodes for q in n.questions]) for p, nodes in history], replies)
    done: set[str] = set()
    for n in current:
        then = {
            q.id: g
            for q in n.questions
            if (g := given.get(q.id)) and (b := boxes.get(g.place, {}).get(n.id)) and fingerprint(b) == fingerprint(n)
        }
        if n.questions and all(q.id in then for q in applicable(n.questions, {k: g.option for k, g in then.items()})):
            done.add(n.id)
    found: dict[str, NodeState] = {}
    for n in current:
        sent = any(g.place in boxes and n.id in homes.get(q, ()) for q, g in given.items())
        if not n.questions:
            state: Literal["dashed", "blocked", "ready", "done", "reopened"] = "dashed"
        elif n.id in done:
            state = "done"
        elif any(x not in done for x in n.needs):
            state = "blocked"
        else:
            state = "reopened" if sent else "ready"
        now = {q.id: question_print(q) for q in n.questions}
        kept = {q: a for q, a in every.items() if q in now}
        found[n.id] = NodeState(n.id, state, levels[n.id], tuple(x.id for x in current if n.id in x.needs), tuple(now.items()), kept)
    return found


PROTOTYPE_MAX = 200_000  # bytes: a page with everything inline, no library


PATH_MAX = 200  # the longest path of a server's deposit


def served(commit: str, path: str) -> tuple[str, str]:
    """What a server's deposit says, checked: the `commit` it is ready at (required, as a manifest's: no space, 100 characters at most) and,
    optionally, the `path` its page opens on (it starts with `/`, no space, 200 characters at most). Declared, never read (ADR 0018)."""
    if not _REF.fullmatch(commit):
        raise invalid("SERVER", "commit : le commit où le travail est prêt à être regardé, sans espace, 100 caractères au plus")
    if path and (not path.startswith("/") or re.search(r"\s", path) or len(path) > PATH_MAX):
        raise invalid("SERVER", f"path : la page où s'ouvre l'application, elle commence par /, sans espace, {PATH_MAX} caractères au plus")
    return commit, path


def prototype(name: str, data: bytes) -> None:
    """A prototype's file is checked: an HTML page (`.html`), UTF-8, `PROTOTYPE_MAX` bytes at most. Refused with its place otherwise."""
    if not name.lower().endswith(".html"):
        raise invalid("PROTOTYPE", f"{name} : un prototype est un fichier .html")
    if len(data) > PROTOTYPE_MAX:
        raise invalid(
            "PROTOTYPE", f"{name} : un prototype fait {PROTOTYPE_MAX // 1000} Ko au plus (tout est dedans : script, style, images)"
        )
    try:
        data.decode("utf-8")
    except UnicodeDecodeError:
        raise invalid("PROTOTYPE", f"{name} : un prototype est en UTF-8") from None


MERMAID_MAX = 50_000  # bytes: a diagram's source, read as text
SVG_MAX = 1_000_000  # bytes: a diagram drawn, shown as an image


def diagram(name: str, size: int) -> None:
    """A diagram's file is bounded: a Mermaid source (`.mmd`) `MERMAID_MAX` bytes at most, an SVG `SVG_MAX`. Other files have no limit."""
    low = name.lower()
    if low.endswith(".mmd") and size > MERMAID_MAX:
        raise invalid("DIAGRAM", f"{name} : un diagramme Mermaid fait {MERMAID_MAX // 1000} Ko au plus")
    if low.endswith(".svg") and size > SVG_MAX:
        raise invalid("DIAGRAM", f"{name} : un SVG fait {SVG_MAX // 1_000_000} Mo au plus")


VIDEO_MAX = 50_000_000  # bytes: a video, a capture's clip or a file the console plays
_VIDEOS = (".mp4", ".webm", ".mov", ".m4v", ".ogv")  # what the console reads as a video by its name (`cardArtifactIsVideo`)


def video_named(name: str) -> bool:
    """Whether the console plays a file of this name as a video."""
    return name.lower().endswith(_VIDEOS)


def video(name: str, size: int) -> None:
    """A video's file is bounded: a name the console plays (`_VIDEOS`) is `VIDEO_MAX` bytes at most. Other files have no limit."""
    if video_named(name) and size > VIDEO_MAX:
        raise invalid("VIDEO", f"{name} : une vidéo fait {VIDEO_MAX // 1_000_000} Mo au plus")


def is_video(head: bytes) -> bool:
    """Whether a file that starts with `head` (twelve bytes) is an MP4 (an ISO `ftyp` box, QuickTime's brand `qt  ` left out) or a WebM (EBML)."""
    return (head[4:8] == b"ftyp" and head[8:12] != b"qt  ") or head.startswith(b"\x1a\x45\xdf\xa3")


def is_image(head: bytes) -> bool:
    """Whether a file that starts with `head` (twelve bytes) is a PNG, a JPEG, a GIF or a WebP."""
    return head.startswith(_IMAGES) or (head[:4] == b"RIFF" and head[8:12] == b"WEBP")


def manifest(text: str, files: Sequence[str]) -> tuple[str, tuple[tuple[str, Shot], ...]]:
    """The commit the captures were taken at and the captures a manifest describes, by the name of their file, checked whole (a
    mistake is refused with its place) against the names of the files deposited with it: TOML with, optionally, a `commit` (declared
    by whoever deposits, never read: empty, each deposit is its own version) and a `[[shots]]` table per image (`file`, one of the
    files; `key`, a word; `description`, one line; `side`, before or after; optionally `config`, `expect`, `ref`). Every file is a
    capture; the keys are born of the captures, the axes are those its type declares."""

    def bad(where: str, why: str) -> DomainError:
        return invalid("PLAN", f"{where} : {why}" if where else why)

    try:
        data = tomllib.loads(text)
    except tomllib.TOMLDecodeError as e:
        raise invalid("PLAN", f"un manifeste de captures est un fichier TOML : {e}") from None
    if old := sorted(set(data) & {"axes", "keys"}):
        raise bad(old[0], "plus déclaré ici : les clés naissent des captures, les axes sont ceux de la déclaration du type")
    if unknown := sorted(set(data) - {"commit", "shots"}):
        raise bad("", f"clé inconnue {unknown[0]!r} (connues : commit, shots)")
    commit = data.get("commit", "")
    if not isinstance(commit, str) or (commit and not _REF.fullmatch(commit)):
        raise invalid("COMMIT", "commit : le commit où les captures sont prises, sans espace, 100 caractères au plus")
    raw = data.get("shots", [])
    if not isinstance(raw, list) or not all(isinstance(x, dict) for x in raw):
        raise bad("shots", "une liste de tables est attendue ([[shots]])")
    if not raw:
        raise invalid("SHOT", "un manifeste sans capture ne dit rien : un [[shots]] par image")
    shots = tuple(_shot(x, f"shots[{i}]", files) for i, x in enumerate(raw))
    named = [f for f, _ in shots]
    if twice := sorted({x for x in named if named.count(x) > 1}):
        raise bad("shots", f"le fichier {twice[0]} est décrit deux fois")
    if loose := [f for f in files if f not in named]:
        raise bad(
            "shots", f"le fichier {loose[0]} n'est décrit par aucune capture : un dépôt de captures n'a que des captures et son manifeste"
        )
    return commit, shots


def named_files(text: str) -> list[str]:
    """The files a manifest's `[[shots]]` name, in its order; none when it does not read (`manifest` then says why)."""
    try:
        raw = tomllib.loads(text).get("shots", [])
    except tomllib.TOMLDecodeError:
        return []
    return [x["file"] for x in raw if isinstance(raw, list) and isinstance(x, dict) and isinstance(x.get("file"), str)]


def commit_read(given: str, declared: str) -> str:
    """The commit captures are tied to when their depositor read it (`given`): a manifest that declares its own must say the same one,
    the one a prefix of the other, else refused `COMMIT` (ADR 0099)."""
    if not _REF.fullmatch(given) or (declared and not (given.startswith(declared) or declared.startswith(given))):
        raise refused("COMMIT", f"le manifeste dit le commit {declared or given!r}, lu : {given!r}")
    return given


def _shot(x: dict[str, Any], at: str, files: Sequence[str]) -> tuple[str, Shot]:
    def bad(where: str, code: str, why: str) -> DomainError:
        return invalid(code, f"{at}.{where} : {why}")

    if unknown := sorted(set(x) - {"file", "key", "description", "side", "config", "expect", "ref"}):
        raise bad(unknown[0], "PLAN", "clé inconnue (connues : config, description, expect, file, key, ref, side)")
    got = {k: x.get(k, "") for k in ("file", "key", "description", "side", "config", "expect", "ref")}
    if not all(isinstance(v, str) for v in got.values()):
        raise bad("file", "PLAN", "des textes sont attendus")
    if got["file"] not in files:
        raise bad("file", "SHOT", f"{got['file']!r} n'est pas un des fichiers déposés : {', '.join(files)}")
    if not _WORD.fullmatch(got["key"]):
        raise bad("key", "KEY", f"un mot est attendu (minuscules, chiffres, _ -), pas {got['key']!r}")
    try:
        description = checked_title(got["description"], required=True)
    except DomainError:
        raise bad("description", "DESCRIPTION", f"une ligne, {TITLE_MAX} caractères au plus, ce que la capture montre") from None
    if got["side"] not in SIDES:
        raise bad("side", "SIDE", f"avant ou après, pas {got['side']!r} : {' ou '.join(SIDES)}")
    expect = got["expect"].strip()
    if "\n" in expect or len(expect) > TEXT_MAX:
        raise bad("expect", "EXPECT", f"une ligne, {TEXT_MAX} caractères au plus")
    try:
        cfg = config(got["config"])
    except DomainError as e:
        raise bad("config", e.code, e.why) from None
    if got["ref"] and not _REF.fullmatch(got["ref"]):
        raise bad("ref", "REF", "le commit ou la branche dont la capture est tirée, sans espace, 100 caractères au plus")
    return got["file"], Shot(got["key"], description, got["side"], cfg, expect, got["ref"])


def configured(shots: Sequence[tuple[str, Shot]], axes: Mapping[str, Sequence[str]]) -> None:
    """Every capture's config checked against the axes its type declares, or refused (`CONFIG`) with what is allowed: a capture
    may carry none; one that does gives a value for each axis, none for an axis or a value undeclared (no axis declared, no config)."""
    for file, s in shots:
        if not s.config:
            continue
        given = dict(p.split("=", 1) for p in s.config.split(","))
        if not axes:
            raise invalid("CONFIG", f"{file} : le type ne déclare aucun axe pour cet artefact, une capture n'y a pas de config")
        allowed = "; ".join(f"{a} ({', '.join(v)})" for a, v in axes.items())
        if bad := [f"{a}={v}" for a, v in given.items() if v not in axes.get(a, ())]:
            raise invalid("CONFIG", f"{file} : {bad[0]} n'est pas permis ; permis : {allowed}")
        if missing := [a for a in axes if a not in given]:
            raise invalid(
                "CONFIG", f"{file} : la config donne une valeur pour chaque axe, il manque {', '.join(missing)} ; permis : {allowed}"
            )


def config(text: str) -> str:
    """A config in its canonical form (`axis=value,…`, by axis name, each a word), or refused; empty: a capture with no axis."""
    pairs = [p.strip().split("=", 1) for p in text.split(",") if p.strip()]
    given = {a.strip(): v.strip() for a, v in (p for p in pairs if len(p) == 2)}
    if len(given) != len(pairs) or not all(_WORD.fullmatch(x) for x in (*given, *given.values())):
        raise invalid("CONFIG", f"une config est `axe=valeur,…`, des mots (minuscules, chiffres, _ -), pas {text!r}")
    return ",".join(f"{a}={given[a]}" for a in sorted(given))


def checked_url(text: str) -> str:
    """A link's address, trimmed and normalised (`address`), or refused: https, no blank in it, `URL_MAX` characters at most."""
    url = text.strip()
    try:
        ok = urlsplit(url).scheme == "https" and bool(urlsplit(url).netloc) and not any(c.isspace() for c in url)
    except ValueError:
        ok = False
    if not ok or len(url) > URL_MAX:
        raise invalid("URL", f"une adresse https d'au plus {URL_MAX} caractères, sans espace")
    return address(url)


LinkKind = Literal["notion", "claude", "link"]


def link_kind(url: str) -> LinkKind:
    """The source of a checked address, read from it alone, no network: `notion` a page of Notion (`notion.so`, a subdomain of it or of
    `notion.site`), `claude` an artifact Claude published (`claude.ai/public/artifacts/…`, `claude.site` or a subdomain of it),
    `link` anything else. The host's end decides: `notion.so.evil.org` is a link."""
    parts = urlsplit(url)
    host = (parts.hostname or "").removeprefix("www.")
    if host == "notion.so" or host.endswith((".notion.so", ".notion.site")):
        return "notion"
    if (host == "claude.ai" and parts.path.startswith("/public/artifacts/")) or host == "claude.site" or host.endswith(".claude.site"):
        return "claude"
    return "link"
