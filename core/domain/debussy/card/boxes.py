"""boxes: what a card says of the boxes of a dag it holds (ADR 0025, D2 quater): their states from its deposits and its answers, what may be
sent and rewritten, how a box sent is followed, and the one message the orchestrator is told. Pure: the journal's lines are read by
`journal.py`, which hands in what they say; `service.py` writes. The rule of a box's state is the module Artefact's (`dag_states`); this is
what the card does with it.

A dag is deposited again whole, and its answers are the card's: an answer is written on the place of the deposit it was given on, and
counts again on a later version where its box has the same fingerprint (`dag_states`). So what a card needs to know of a box is read from
its history of deposits, its answers, and the replies' places, nothing else."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass

from debussy.artifact import AnswerView, Artifact, CommentView, NodeState, applicable, dag_states, versions
from debussy.kernel.errors import invalid, refused

Given = Sequence[tuple[int, str, AnswerView]]  # what was answered: the place of the deposit, the question, the answer (journal order)
BOX_STATES = ("ready", "reopened")  # a box the Director may send now


def places(held: Mapping[int, Artifact]) -> dict[str, list[int]]:
    """The places of the deposits of each dag type a card holds, oldest first."""
    out: dict[str, list[int]] = {}
    for n, a in sorted(held.items()):
        if a.deposit.nodes:
            out.setdefault(a.deposit.type, []).append(n)
    return out


def states(held: Mapping[int, Artifact], seen: Sequence[int], given: Given) -> dict[str, NodeState]:
    """The boxes of the last of the deposits at `seen` (a dag type's, oldest first), each in its state: the last answer to each question
    stands, whichever deposit it was given on."""
    on = set(seen)
    replies = {q: (p, a.option, a) for p, q, a in given if p in on}
    return dag_states([(p, held[p].deposit.nodes) for p in seen], replies)


def posed(states: Mapping[str, NodeState]) -> int:
    """How many boxes wait for the Director: ready or reopened."""
    return sum(s.state in BOX_STATES for s in states.values())


def undone(states: Mapping[str, NodeState]) -> bool:
    """Whether a box is not done yet, a dashed one included."""
    return any(s.state != "done" for s in states.values())


def _names(ids: Sequence[str]) -> str:
    quoted = [f"`{i}`" for i in ids]
    return quoted[0] if len(quoted) == 1 else f"{', '.join(quoted[:-1])} et {quoted[-1]}"


def rewrites(held: Mapping[int, Artifact], given: Given, new: Artifact) -> None:
    """A dag deposited again (`new`, not yet written) is checked against the current version of its type, under the lock: a done box whose
    questions change needs `reopen = true` on it, one that disappears needs its id in `dropped`; a `reopen` or a `dropped` that has no
    such box to reopen or drop is refused too (code `REOPEN` or `DROPPED`, naming every box at fault). A first deposit has neither."""
    seen = places(held).get(new.deposit.type, [])
    now = states(held, seen, given) if seen else {}
    done = {b for b, s in now.items() if s.state == "done"}
    after = dag_states(
        [*((p, held[p].deposit.nodes) for p in seen), (max(held, default=0) + 1, new.deposit.nodes)],
        {q: (p, a.option, a) for p, q, a in given if p in set(seen)},
    )
    changed = sorted(b for b in done if b in after and after[b].state != "done")
    gone = sorted(b for b in done if b not in after)
    reopened = {n.id for n in new.deposit.nodes if n.reopen}
    dropped = set(new.deposit.dropped)
    if lacking := [b for b in changed if b not in reopened]:
        if len(lacking) > 1:
            raise refused(
                "REOPEN",
                f"{_names(lacking)} sont traitées par le Directeur : les réécrire les rouvre ; ajoute `reopen = true` sur chacune si c'est voulu",
            )
        raise refused(
            "REOPEN", f"{_names(lacking)} est traitée par le Directeur : la réécrire la rouvre ; ajoute `reopen = true` si c'est voulu"
        )
    if lacking := [b for b in gone if b not in dropped]:
        ids = ", ".join(f'"{b}"' for b in lacking)
        raise refused(
            "DROPPED",
            f"{_names(lacking)} {'sont traitées' if len(lacking) > 1 else 'est traitée'} par le Directeur : retirer du fichier ce qu'il a "
            f"traité demande `dropped = [{ids}]` en tête du fichier, si c'est voulu",
        )
    if pointless := sorted(reopened - set(changed)):
        raise refused(
            "REOPEN", f"{_names(pointless)} : `reopen = true` sans objet, la boîte n'est pas traitée ou ses questions n'ont pas changé"
        )
    if pointless := sorted(dropped - set(gone)):
        raise refused("DROPPED", f"{_names(pointless)} : `dropped` sans objet, ce n'est pas une boîte traitée qui a disparu du fichier")


@dataclass(frozen=True)
class Sent:
    """A box checked for sending: the place of the last deposit of its type (where its answers are written), its id and label, that type,
    and whether it was done already (a resend)."""

    place: int
    id: str
    label: str
    type: str
    resent: bool


def sendable(held: Mapping[int, Artifact], given: Given, batch: Sequence[tuple[int, str, str]], director: bool) -> Sent:
    """A batch of answers `(place, question, option)` on a dag, checked as the send of one box, in this order: the Director's alone
    (`DIRECTOR_ONLY`); one deposit and one box (`BOX`); the box unchanged since the version seen, else `STALE`; ready, reopened or done (a
    resend), else `BLOCKED`; every question it poses answered, the options of the send given (`BOX`). It returns where the box stands now."""
    if not director:
        raise refused("DIRECTOR_ONLY", "seul le Directeur envoie une boîte")
    boxes: dict[int, str] = {}
    for i, (place, question, _) in enumerate(batch):
        node = next((n for n in held[place].deposit.nodes if any(q.id == question for q in n.questions)), None) if place in held else None
        if node is None:
            raise invalid(
                "QUESTION", f"le DAG n'a pas de question {question!r} dans l'envoi {i + 1} : un envoi de boîte porte ses questions"
            )
        boxes[i] = node.id
    seen = {p for p, _, _ in batch}
    if len(seen) > 1:
        raise invalid("BOX", "un envoi porte sur un seul dépôt du DAG, pas " + " et ".join(f"le {p}" for p in sorted(seen)))
    if len(set(boxes.values())) > 1:
        raise invalid("BOX", f"un envoi porte sur une seule boîte : {_names(sorted(set(boxes.values())))}")
    (place,), id = tuple(seen), boxes[0]
    type = held[place].deposit.type
    history = places(held)[type]
    now = states(held, history, given)
    current = history[-1]
    if (s := now.get(id)) is None or sorted(s.prints) != sorted(dag_states([(place, held[place].deposit.nodes)], {})[id].prints):
        raise refused("STALE", f"la boîte `{id}` a été réécrite depuis, relisez-la")
    node = next(n for n in held[current].deposit.nodes if n.id == id)
    if s.state == "dashed":
        raise refused("BLOCKED", f"la boîte `{id}` est en pointillé : l'agent n'y a pas encore mis de questions")
    if s.state == "blocked":
        first = [n for n in node.needs if now[n].state != "done"]
        raise refused("BLOCKED", f"la boîte `{id}` est bloquée : envoyez d'abord {_names(first)}")
    chosen = {q: o for _, q, o in batch}
    asked = applicable(node.questions, chosen)
    if any(q.id not in chosen for q in asked):
        raise invalid("BOX", f"la boîte `{id}` attend {len(asked)} réponse{'s' * (len(asked) > 1)}, l'envoi en porte {len(batch)}")
    return Sent(current, id, node.label, type, s.state == "done")


def message(
    card: int,
    title: str,
    sent: Sent,
    said: Sequence[tuple[str, str]],
    word: str,
    before: Mapping[str, NodeState],
    after: Mapping[str, NodeState],
) -> str:
    """What the orchestrator is told of a box sent, once: the box (« renvoyée » when it was done already), each answer in words with its
    note, the Director's word, then what the box unblocks, by comparing the states `before` and `after` (the boxes that need it and had
    a need still undone before it, none now)."""
    head = f"Boîte traitée sur ta carte {card} « {title} » : `{sent.id}` « {sent.label} »" + (" (renvoyée)" if sent.resent else "")
    lines = [head, *(f"- {t}" + (f"\n  Note : {n}" if n else "") for t, n in said)]
    if word:
        lines.append(f"Message du Directeur : {word}")
    shown = {"ready": "prête", "reopened": "rouverte", "dashed": "en pointillé, à remplir"}
    freed = []
    for b in after[sent.id].unblocks:
        needs = [n for n, s in after.items() if b in s.unblocks]
        unlocked = all(after[n].state == "done" for n in needs) and not all(before[n].state == "done" for n in needs if n in before)
        if unlocked and after[b].state in shown:
            freed.append(f"`{b}` ({shown[after[b].state]})")
    if freed:
        lines.append("Débloque : " + ", ".join(freed))
    return "\n".join(lines)


def follow(
    held: Mapping[int, Artifact],
    sends: Sequence[tuple[int, int, str]],
    comments: Mapping[tuple[str, str], Sequence[CommentView]],
    working: bool,
) -> dict[int, dict[str, tuple[Sequence[CommentView], str, int]]]:
    """For the last deposit of each dag type (by its place), each of its boxes: the comments on it in every version, how far its last send
    went and the number of the version that took it. `sends`: each reply line `(its place, the place of the deposit it was written on, its
    question)`. A box is `sent` from its last send, `working` while its orchestrator has a run (`working`), `taken` by the first version of
    its type deposited after it (`taken`: its number)."""
    out: dict[int, dict[str, tuple[Sequence[CommentView], str, int]]] = {}
    for type, seen in places(held).items():
        every = versions([held[p] for p in seen], {})[type]
        ever: dict[str, set[str]] = {}
        for p in seen:
            for n in held[p].deposit.nodes:
                ever.setdefault(n.id, set()).update(q.id for q in n.questions)
        boxes: dict[str, tuple[Sequence[CommentView], str, int]] = {}
        for n in held[seen[-1]].deposit.nodes:
            last = max((at for at, p, q in sends if p in seen and q in ever[n.id]), default=0)
            first = next((i for i, v in enumerate(every, 1) if v.artifacts[0].place > last), 0) if last else 0
            progress = "" if not last else "taken" if first else "working" if working else "sent"
            boxes[n.id] = (list(comments.get((type, n.id), ())), progress, first)
        out[seen[-1]] = boxes
    return out
