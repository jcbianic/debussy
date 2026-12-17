"""The module Artefact (ADR 0060): what may be deposited, in which form, checked once, kept in its table and its media, and shown. A
module of the domain, not a brick: it knows what an artifact is deposited on only as an opaque owner, and is reached by those that hold
artifacts and by those that declare their types (who read the vocabulary: `FORMS`, `INTERACTIVES`, the axes' bounds, `ArtifactType`).

    artifacts = Artifacts(ledger, media=root)   # its table, `artifacts` (SCHEMA_V1): a row per deposit, by owner and place; its files
                                                # in the media, a folder per owner under `root`, then one per type
    with artifacts.prepare("ticket:12", type, files) as ready:   # (1) checked by its form, copied, the lock released
        ...                                     # (2) in the owner's transaction, a line each, then:
        artifacts.add("ticket:12", place, at, actor, name, deposit)           # its row at that line's place; a failure drops the files
    artifacts.of("ticket:12"); artifacts.of_each([...])   # what it holds, by place
    artifacts.path("ticket:12", artifact)       # where its file is kept
    artifacts.prune("ticket:12", places, at)    # those files gone, said by the owner's line at `at`, in its transaction;
    artifacts.drop("ticket:12", places)         # then removed, the transaction over

    applicable(questions, chosen)  # the questions asked, given the options chosen
    link_kind(url)                 # a link's source, read from its address alone: notion, claude or link
    NODES_MAX, NODE_QUESTIONS_MAX  # a dag's bounds, which its grammar tells whoever writes one
    STEPS_MAX, WALKTHROUGH_MAX     # a walkthrough's bounds, which its grammar tells whoever writes one
    answers_kept(history, replies)   # the answers that stand on a type's last questions while each question keeps its print: a dag's and a questionnaire's rule
    dag_states(history, replies)   # a dag's boxes, each in its state (dashed, blocked, ready, done, reopened): one rule for the page, the file and the recap
    Step                           # a step of a walkthrough (a type its declarant marks `walkthrough`): a why, anchors that designate the diff, contexts; the deposit
                                   # (`Step.print` identifies a step from a deposit to the next: its content without its place) reads its text with the grammar of `model.walkthrough` (its preamble too, kept and shown by `ArtifactView.preamble`) (refused `WALKTHROUGH` with its line) and `ArtifactView.steps` shows them
    undeclared(address)            # the form of a type no declarant gives: a link when deposited by an address, else a file
    FORMS                          # each form and what it allows (`Form`: its recipe use, how it is deposited, text, shots, frame, boxes...): rules ask it, never a form's name
    revised(before, after, against)  # a text compared line by line with the version before it
    version_of(artifact, held, seals)  # the rank of the version an artifact stands in (0: not held), by the same rule
    versions(held, seals)          # the versions of each type, closed where the owner's seals say: one rule for a page and a recap
    shelves(held, seals, declared) # the same by category and type, as the declared types order them
    ArtifactView.of(artifact, label, names, answers, comments); proofs(version, deposits)   # its views: what an owner shows

Behind it: model.py (the words and the forms' rules, pure), views.py (its views, pure), revision.py (the line diff of two versions, pure), store.py (its table), service.py (`Artifacts`;
its files kept by `kernel.media`)."""

from debussy.artifact.model import (
    AXES_MAX,
    AXIS_VALUES_MAX,
    BACKGROUND_MAX,
    CONTEXT_MAX,
    FORMS,
    INTERACTIVES,
    NODE_QUESTIONS_MAX,
    NODES_MAX,
    STEPS_MAX,
    WALKTHROUGH_MAX,
    Artifact,
    ArtifactType,
    NodeState,
    Step,
    Version,
    address,
    answers_kept,
    applicable,
    dag_states,
    link_kind,
    shelves,
    undeclared,
    version_of,
    versions,
    video_named,
)
from debussy.artifact.revision import revised
from debussy.artifact.service import Artifacts
from debussy.artifact.store import SCHEMA_V1
from debussy.artifact.views import (
    AnswerView,
    ArtifactFile,
    ArtifactSource,
    ArtifactView,
    CommentView,
    Mark,
    ProofView,
    ProposalView,
    Zone,
    proofs,
)

__all__ = [
    "AXES_MAX",
    "AXIS_VALUES_MAX",
    "BACKGROUND_MAX",
    "CONTEXT_MAX",
    "FORMS",
    "INTERACTIVES",
    "NODES_MAX",
    "NODE_QUESTIONS_MAX",
    "SCHEMA_V1",
    "STEPS_MAX",
    "WALKTHROUGH_MAX",
    "AnswerView",
    "Artifact",
    "ArtifactFile",
    "ArtifactSource",
    "ArtifactType",
    "ArtifactView",
    "Artifacts",
    "CommentView",
    "Mark",
    "NodeState",
    "ProofView",
    "ProposalView",
    "Step",
    "Version",
    "Zone",
    "address",
    "answers_kept",
    "applicable",
    "dag_states",
    "link_kind",
    "proofs",
    "revised",
    "shelves",
    "undeclared",
    "version_of",
    "versions",
    "video_named",
]
