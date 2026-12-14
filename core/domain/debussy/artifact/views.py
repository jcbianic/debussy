"""views: what the module Artefact answers, as pydantic models (`kernel.views.View`): an artifact as its owner shows it, and what its
captures prove. Pure: what a view shows that is its owner's (the answers to a questionnaire's questions, the comments on an artifact:
events of the owner's journal, ADR 0060 D2) is handed in as these views, built by the owner; the module never reads them itself.

    ArtifactView.of(artifact, label, names, answers, comments, states, follow)   an artifact, each question with its answer, its comments; a
                                                                  dag's boxes as `dag_states` reads them, by level then in the file's order,
                                                                  each with its comments and how far its last send went
    proofs(version, deposits)                                     what a version's captures prove, key by key and config by config"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from math import isfinite
from typing import Literal

from pydantic import model_validator

from debussy.artifact.model import NODE_STATES, Artifact, Node, NodeState, Question, Shot, Version, applicable
from debussy.kernel.caller import key, shown
from debussy.kernel.views import View


class QuestionOption(View):
    id: str
    label: str


class AnswerView(View):
    """The last answer to a question: the option chosen (and its label), the note, when and by whom."""

    option: str = ""
    label: str = ""
    note: str = ""
    at: str
    actor: str
    actor_name: str


class QuestionAfter(View):
    """The condition of a question: the question it follows and the option of it that makes it asked."""

    question: str
    option: str


class QuestionView(View):
    """A question of a questionnaire, as its file asks it, and its last answer (None: open). `after`: the option it follows (None:
    always asked); `asked`: whether that condition is met by the answers so far, a question not asked is not open."""

    id: str
    text: str
    context: str = ""
    background: str = ""
    options: list[QuestionOption]
    recommend: str = ""
    why: str = ""
    after: QuestionAfter | None = None
    asked: bool = True
    answer: AnswerView | None = None


Mark = Literal["conform", "adjust"]  # the Director's appreciation of a capture's key and config at a commit: the one definition


class Zone(View):
    """A place on a capture or on the frame of a prototype, in proportions of the original image or of the frame as shown (0 to 1, four decimals): `x`, `y` the top-left corner, `w`, `h` the
    size, inside the image; `w = h = 0` is a point. The one definition and the one parser, of the request, the response and the journal's
    reading: it also reads the text form `x,y,w,h` (`text` writes it)."""

    x: float
    y: float
    w: float
    h: float

    @model_validator(mode="before")
    @classmethod
    def _from_text(cls, data: object) -> object:
        """The text form `x,y,w,h` read as the four numbers."""
        if isinstance(data, str):
            parts = data.split(",")
            if len(parts) != 4:
                raise ValueError("une zone s'écrit x,y,w,h : quatre nombres de 0 à 1")
            try:
                return dict(zip("xywh", (float(p) for p in parts), strict=True))
            except ValueError:
                raise ValueError("une zone s'écrit x,y,w,h : quatre nombres de 0 à 1") from None
        return data

    @model_validator(mode="after")
    def _inside(self) -> Zone:
        """Rounded to four decimals, each value in 0 to 1 and the zone inside the image."""
        for k in "xywh":
            v = getattr(self, k)
            if not isfinite(v) or not 0 <= v <= 1:
                raise ValueError(f"zone : {k} entre 0 et 1 (proportions de l'image)")
            object.__setattr__(self, k, round(v, 4))
        if self.x + self.w > 1 + 1e-9 or self.y + self.h > 1 + 1e-9:
            raise ValueError("zone : hors de l'image (x + w et y + h au plus 1)")
        return self

    @property
    def text(self) -> str:
        """The form `x,y,w,h`, four decimals each: what the journal keeps."""
        return f"{self.x:.4f},{self.y:.4f},{self.w:.4f},{self.h:.4f}"


class CommentView(View):
    """A comment on an artifact: its place in the journal (`id`, which orders them), its text (empty on a bare mark), its mark (None:
    none; a line written before marks as `validated` reads `conform`), the line of the
    file it is made on (`end_line`: the last of a range, `line` for one line, 0 with none) and the text of the first line when it was
    (`line` 0: the artifact as a whole), the words of that text it is on (`excerpt`, empty: the whole line) and their rank among their
    occurrences (`nth`, from 1), the zone of a capture it is made on (None: none), when and by whom."""

    id: int
    text: str
    mark: Mark | None = None
    zone: Zone | None = None
    line: int = 0
    end_line: int = 0
    anchor: str = ""
    excerpt: str = ""
    nth: int = 1
    at: str
    actor: str
    actor_name: str


class NodeView(View):
    """A box of a dag as its owner shows it: its id, label, the boxes it needs and those that need it (`unblocks`), what it decides
    (`context`), its level (0 with no need), its state (`dashed`, `blocked`, `ready`, `done` or `reopened`), its questions each with the
    answer kept on it, and the print of each question (`prints`: what makes it the same question from one version to the next). What its
    owner says of it: the comments made on the box in every version (`comments`), how far its last send went (`progress`: empty never sent,
    `sent`, `working` its owner has someone on it, `taken` a version came after) and that version's number (`taken`, 0: none)."""

    id: str
    label: str
    needs: list[str] = []
    unblocks: list[str] = []
    context: str = ""
    level: int = 0
    state: str
    questions: list[QuestionView] = []
    prints: dict[str, str] = {}
    comments: list[CommentView] = []
    progress: str = ""
    taken: int = 0


class AnchorView(View):
    """What a step designates in the diff: a file, a side (`new` or `old`) and lines `line` to `end`. Its print is the domain's."""

    path: str
    side: str
    line: int
    end: int
    legend: str = ""


class StepContextView(View):
    """The code a step quotes: its language, where it comes from (`path`, lines `line` to `end`) and its `body`."""

    lang: str
    path: str
    line: int
    end: int
    body: str


class StepView(View):
    """A step of a walkthrough: its title, the line of its heading, its why (markdown), its point of attention (empty: none), the
    anchors that designate its diff and the contexts it quotes."""

    title: str
    line: int
    why: str
    attention: str = ""
    anchors: list[AnchorView] = []
    contexts: list[StepContextView] = []
    print: str = ""  # what identifies it from one deposit to the next (`Step.print`): the key of its validation


class ProposalView(View):
    """A proposal of a markdown text as its owner shows it: its marker (`id`, `Pn`), the line it stands on, what it says and the mark
    that settles it (None: open), the last one made on its line. From a version to the next it is followed (by its owner): `version`,
    the version a mark comes from (0: none); `was` and `note`, when the text was reworded, the mark it had and the reason given."""

    id: str
    line: int
    text: str
    mark: Mark | None = None
    version: int = 0
    was: Mark | None = None
    note: str = ""


class ArtifactView(View):
    """An artifact as its owner shows it: its place in the owner's journal (`id`, what fetches it), its type and the type's label as
    declared now, the name it was deposited with (a link's title), its address when it is a link, when and by whom (`actor_kind`: the
    kind of who deposited it, which tells whether there is an author to talk to); a questionnaire's questions, each with its last
    answer; a proof plan (`plan`), or a capture: its key, description, config, side, what to expect, ref, the commit it is tied to (and
    its date), and the comments on it."""

    id: int
    type: str
    label: str
    name: str
    url: str = ""
    at: str
    actor: str
    actor_name: str = ""
    actor_kind: str = ""
    questions: list[QuestionView] = []
    plan: bool = False
    key: str = ""
    config: str = ""
    side: str = ""
    ref: str = ""
    description: str = ""
    expect: str = ""
    commit: str = ""
    commit_at: str = ""
    path: str = ""  # a server: the page its tab opens on
    comments: list[CommentView] = []
    proposals: list[ProposalView] = []  # a markdown text: its `[Pn]` bullets, each with the mark made on its line; empty with none
    preamble: str = ""  # a walkthrough: what it says before its first step, markdown
    steps: list[StepView] = []  # a walkthrough: its steps, in the order of its file
    nodes: list[NodeView] = []  # a dag's boxes, by level then in the file's order; those of its last version only
    tally: dict[str, int] = {}  # a dag's boxes by state, every state counted; empty for the other forms
    pruned: bool = False  # its file was dropped by pruning (`Artifacts.prune`): its line stays, there is nothing to open
    recipe: str = ""  # the recipe that produced it (ADR 0099), its id; empty for a deposit by hand
    recipe_label: str = ""  # that recipe's label as its owner names it now, its id when it is gone
    job: int = 0  # the job of the queue that ran the recipe; 0: none

    @classmethod
    def of(
        cls,
        a: Artifact,
        label: str,
        names: Mapping[str, str],
        answers: Mapping[str, AnswerView],
        comments: Sequence[CommentView],
        states: Mapping[str, NodeState] | None = None,
        follow: Mapping[str, tuple[Sequence[CommentView], str, int]] | None = None,
        made: Mapping[str, str] | None = None,
        recipe_label: str = "",
        proposals: Sequence[ProposalView] = (),
    ) -> ArtifactView:
        """`a` as its owner shows it: `label`, its type's; `answers`, the last answer to each of its questions (by question id);
        `comments`, those made on it; a question is asked as `applicable` says, given the options chosen in `answers`; `states`, what
        `dag_states` says of the boxes of a dag, which are shown by level and counted by state; `follow`, by box, the comments on it, its
        progress and the version that took it; `made`, what the line of a deposit made by a recipe says of it (`recipe`, `job`, `commit`),
        and `recipe_label`, that recipe's label now; `proposals`, those of its text, each as the marks made settle it."""
        d = a.deposit
        made = made or {}
        questions = question_views(d.questions, answers)
        nodes = node_views(d.nodes, states, follow or {}) if states else []
        shot = d.shot or Shot("", "", "")
        return cls(
            id=a.place,
            type=d.type,
            label=label,
            name=a.name,
            url=d.url,
            at=a.at,
            actor=key(a.actor),
            actor_name=shown(a.actor, names),
            actor_kind=a.actor.kind,
            questions=questions,
            plan=d.plan is not None,
            key=shot.key,
            config=shot.config,
            side=shot.side,
            ref=shot.ref,
            description=shot.description,
            expect=shot.expect,
            commit=d.commit or made.get("commit", ""),
            commit_at=d.commit_at,
            path=d.path,
            comments=list(comments),
            proposals=list(proposals),
            preamble=d.preamble,
            steps=[
                StepView(
                    title=t.title,
                    line=t.line,
                    print=t.print,
                    why=t.why,
                    attention=t.attention,
                    anchors=[AnchorView(path=x.path, side=x.side, line=x.line, end=x.end, legend=x.legend) for x in t.anchors],
                    contexts=[StepContextView(lang=c.lang, path=c.path, line=c.line, end=c.end, body=c.body) for c in t.contexts],
                )
                for t in d.steps
            ],
            nodes=nodes,
            tally={s: sum(n.state == s for n in nodes) for s in NODE_STATES} if nodes else {},
            pruned=bool(a.pruned),
            recipe=made.get("recipe", ""),
            recipe_label=(recipe_label or made.get("recipe", "")) if made.get("recipe") else "",
            job=int(made.get("job") or 0),
        )


def question_views(questions: Sequence[Question], answers: Mapping[str, AnswerView]) -> list[QuestionView]:
    """`questions` each with its answer in `answers` (by question id); one is asked as `applicable` says, given the options chosen."""
    chosen = {q.id: x.option for q in questions if (x := answers.get(q.id))}
    asked = {q.id for q in applicable(questions, chosen)}
    return [
        QuestionView(
            id=q.id,
            text=q.text,
            context=q.context,
            background=q.background,
            options=[QuestionOption(id=o, label=label) for o, label in q.options],
            recommend=q.recommend,
            why=q.why,
            after=QuestionAfter(question=q.after[0], option=q.after[1]) if q.after else None,
            asked=q.id in asked,
            answer=answers.get(q.id),
        )
        for q in questions
    ]


def node_views(
    nodes: Sequence[Node], states: Mapping[str, NodeState], follow: Mapping[str, tuple[Sequence[CommentView], str, int]]
) -> list[NodeView]:
    """The boxes of a dag as `dag_states` read them: by level, then in the order of the file; each question with the answer kept on it."""
    return sorted(
        (
            NodeView(
                id=n.id,
                label=n.label,
                needs=list(n.needs),
                unblocks=list(s.unblocks),
                context=n.context,
                level=s.level,
                state=s.state,
                questions=question_views(n.questions, s.answers),
                prints=dict(s.prints),
                comments=list(follow.get(n.id, ((), "", 0))[0]),
                progress=follow.get(n.id, ((), "", 0))[1],
                taken=follow.get(n.id, ((), "", 0))[2],
            )
            for n in nodes
            if (s := states.get(n.id))
        ),
        key=lambda v: v.level,
    )


class ProofView(View):
    """What a version proves, for one key in one config: the key's label (the description of its latest capture) and what to expect of
    it, its config (`axis=value,…`), the last capture of each side (None: missing), and the Director's last mark of it at this commit
    (None: none)."""

    key: str
    label: str
    expect: str
    config: str = ""
    reference: bool = False  # its config is the type's config of reference: the one a page opens on, the others apart
    mark: Mark | None = None
    before: ArtifactView | None = None
    after: ArtifactView | None = None


def proofs(v: Version, deposits: Sequence[ArtifactView], reference: str = "") -> list[ProofView]:
    """What a version's captures prove (`deposits`, its artifacts as shown), key by key and config by config, with the last capture of
    each side. A plan from before (its manifest's, the last of the version that has one) asks first (what it asks and nothing shows is
    missing); the keys the captures bring follow, in the order they came, each labelled and told what to expect by its latest capture. A
    key and config hold the last mark given on a capture of theirs, on either side, in the order of the journal (`CommentView.id`). `reference` is the type's config of
    reference: the proofs taken in it say so."""
    plan = next((a.deposit.plan for a in reversed(v.artifacts) if a.deposit.plan), None)
    last = {(d.key, d.config, d.side): d for d in deposits if d.side}
    latest = {(d.key, d.config): d for d in deposits if d.side}
    asked = [(k.id, c, k.label, k.expect) for k in plan.keys for c in k.configs] if plan else []
    seen = {(k, c) for k, c, _, _ in asked}
    asked += [(k, c, d.description, d.expect) for (k, c), d in latest.items() if (k, c) not in seen]
    marked: dict[tuple[str, str], CommentView] = {}
    for d in deposits:
        for c in d.comments:
            if d.side and c.mark and ((d.key, d.config) not in marked or c.id > marked[(d.key, d.config)].id):
                marked[(d.key, d.config)] = c
    return [
        ProofView(
            key=k,
            label=label,
            expect=expect,
            config=c,
            reference=c == reference,
            mark=m.mark if (m := marked.get((k, c))) else None,
            before=last.get((k, c, "before")),
            after=last.get((k, c, "after")),
        )
        for k, c, label, expect in asked
    ]


class ArtifactFile(View):
    """Where an artifact's file is kept, the name it was deposited with, and the form of its type (what it is: the gateway says how
    it is served)."""

    path: str
    name: str
    form: str


class RevisedLine(View):
    """A line of a text compared with the version before it: kept (`ctx`), added or removed. `old` is its number in that version (None:
    added), `new` its number in this one (None: removed), the one a comment anchors on."""

    kind: Literal["add", "del", "ctx"]
    old: int | None
    new: int | None
    text: str
    words: list[tuple[int, int]] = []  # the changed spans of a removed/added pair, [start, end) in `text`


class Revision(View):
    """A text compared with version `against`, the one before it: how many lines were added and removed, and every line of both, the
    unchanged ones too (the console folds them)."""

    against: int
    added: int
    removed: int
    rows: list[RevisedLine]


class ArtifactSource(View):
    """The text of a file deposited as an artifact, line by line: a comment's `line` counts them from 1. `revision`: that text compared
    with the version before it, None when there is none to compare with."""

    lines: list[str]
    revision: Revision | None = None
