"""merges: `Merges`, the merge of a card's pull requests (card 471, ADR 0099 amended), what `Cards.merges` is. Card's part of a merge is a rule,
not a process: which pull request the Director means (the deposit that names it), which recipe its artifact type cites, who may launch it,
what blocks it, how it is read after, and the two lines `merge` of the journal that say it began and how it ended. The command, its group
and its delay are the module Chantier's (`once`), called with the ledger's lock released.

    merge(key, pull, caller)   the pull request `pull` (the artifact of its deposit) of the card merged by the Director: the beginning written,
                               the recipe run in the card's bench, the pull request read again on the forge, the end written (what the forge
                               says before the code), the handler told when it is merged
    publish(key, pull, caller, settle="")
                               the comments the Director sent on lines of the diff and no publication carried, published as one review `COMMENT`
                               by the recipe the type cites under `publish`: those that sit in the diff of the pull request on their lines, the others
                               in the body; `settle` ("published" or "unpublished") ends a publication whose end was lost"""

from __future__ import annotations

import json
from collections.abc import Callable, Mapping
from contextlib import AbstractContextManager
from pathlib import Path
from typing import Any, Literal

from debussy.artifact import FORMS, Artifact
from debussy.card import branches as bs
from debussy.card import journal as j
from debussy.card import model as d
from debussy.card.model import CardEntry
from debussy.card.views import MergeRun, PublishRun
from debussy.cycle import ArtifactTypeView, Cycles, Facts
from debussy.git import FilePatch, Pull, is_pull, pulled, review_payload
from debussy.journal import Entry
from debussy.kernel.caller import Caller, key
from debussy.kernel.clock import instant
from debussy.kernel.errors import invalid, refused
from debussy.worksite import Ran, Worksites


class Merges:
    def __init__(
        self,
        lock: Any,
        transaction: Callable[[], AbstractContextManager[Any]],
        worksite: Worksites,
        *,
        cycle_for: Callable[[str], Cycles],
        card: Callable[[str], CardEntry],
        held: Callable[[int], Mapping[int, Artifact]],
        names: Callable[[CardEntry], Mapping[str, str]],
        entries: Callable[[int], list[Entry]],
        write: Callable[[Entry], object],
        pull: Callable[[str], Pull | None],
        at_work: Callable[[CardEntry], bool],
        tell: Callable[[CardEntry, str, Caller], object],
        clock: Callable[[], str],
        read: Callable[[CardEntry, int], tuple[tuple[FilePatch, ...], str, str, tuple[str, ...]]],
        named: Callable[[CardEntry, Mapping[int, Artifact]], Callable[[int], int]],
    ):
        """What `Cards` hands it, the first five read under the lock: `card`, a card of a key (refused when archived); `held`, its deposits by place;
        `names`, the GitHub name of each repository of its board; `entries`, its journal; `write`, a line of it, in the transaction `transaction` opens. With the
        lock released: `pull`, a pull request as the forge says it now; `at_work`, whether its handler or a delegation works; `tell`, the handler told;
        `read`, the diff of a pull request's repository as the card's worksite reads it `(files, commit, prefix, the other repositories' prefixes)`; `named`, what
        names the pull request a deposit holds (the last deposit of its address)."""
        self._lock, self._transaction, self._worksite, self._cycle_for = lock, transaction, worksite, cycle_for
        self._card, self._held, self._names, self._entries, self._write = card, held, names, entries, write
        self._pull, self._at_work, self._tell, self._clock = pull, at_work, tell, clock
        self._read, self._named = read, named

    def merge(self, key_: str, pull: int, caller: Caller) -> MergeRun:
        """The pull request `pull` of the card merged, by the Director alone. Refused, in this order: `DIRECTOR_ONLY`; a card that is archived; `PR` when `pull` is
        no pull request of a repository of the board; `RECIPE` when its type cites none; `WORKING` while an agent works on the card; `MERGED`
        or `CLOSED` as the forge says it now; `MERGING` when a merge of it is under way (checked where its beginning is written). A refusal before the merge begins writes nothing; `BENCH`, from the bench, comes after the line of the beginning and leaves a beginning and an end `failed`."""
        d.director_only(caller, "fusionner une PR")
        c, held, artifact, url, number, repository = self._pull_of(key_, pull)
        with self._lock:
            a = self._type(c, held[artifact].deposit.type)
        if self._at_work(c):
            raise refused("WORKING", f"carte {c.id} : un agent y travaille et peut encore pousser, arrêtez d'abord son run")
        if (found := self._pull(url)) is not None and found.state in ("merged", "closed"):
            raise refused(found.state.upper(), f"la PR #{number} est déjà {'fusionnée' if found.state == 'merged' else 'fermée'}")
        with self._lock, self._transaction():
            if d.merge_state(self._entries(c.id), artifact, instant(self._clock()).timestamp()) == "running":
                raise refused("MERGING", f"la PR #{number} est en cours de fusion")
            self._line(c, caller, d.merge_begun(number), {"phase": "begin", "artifact": str(artifact), "number": str(number)})
        run: Ran | None = None
        outcome, forge = "failed", ""
        try:
            run = self._worksite.once(
                str(c.id), d.merge_argv(a.run, f"https://github.com/{repository}/pull/{number}", number, repository, c.id), d.MERGE_WITHIN
            )
            now = self._pull(url)
            forge = now.state if now else ""
            outcome = d.merge_outcome(run.code, run.timed_out, forge)
        finally:
            code, tail = (run.code, run.tail) if run else (None, "")
            data = {"phase": "end", "artifact": str(artifact), "number": str(number), "outcome": outcome, "tail": tail}
            if code is not None:
                data["code"] = str(code)
            with self._lock, self._transaction():
                self._line(c, caller, d.merge_ended(number, outcome, code, key(caller)), data)
        if outcome == "merged":
            self._tell(c, d.merged_told(c.id, number, key(caller), run.code), caller)
        return MergeRun(
            card=c.id, artifact=artifact, number=number, url=url, outcome=outcome, code=run.code, state="merged" if outcome == "merged" else "failed",
            tail=run.tail, seconds=run.seconds, forge=forge,
        )  # fmt: skip

    def publish(self, key_: str, pull: int, caller: Caller, settle: str = "") -> PublishRun:
        """The comments the Director sent on lines of the diff and no publication carried yet, published on the pull request `pull` as one review
        `COMMENT`, by the Director alone. Refused, in this order: `DIRECTOR_ONLY`; `PR`; `RECIPE` when its type cites no recipe under `publish`;
        with `settle`, `SETTLE` when no publication is open; else `PUBLISHING` while one is, `MOVED` when the head the diff was read at is not the pull
        request's on the forge (nothing is written), `NOTHING` when every comment is published. `settle` is "published" (the Director saw the review
        on GitHub: the open publication's comments count as published) or "unpublished" (they stay to publish); it ends the open publication and
        does no more. A refusal before the beginning writes nothing; the command's failure leaves a beginning and an end `failed` or `timeout`, the comments still to publish."""
        d.director_only(caller, "publier une revue sur une PR")
        if settle and settle not in ("published", "unpublished"):
            raise invalid("SETTLE", "settle : published ou unpublished")
        c, held, artifact, url, number, repository = self._pull_of(key_, pull)
        if settle:  # before the recipe: a beginning lost must still be settled when the board no longer cites one
            with self._lock, self._transaction():
                begun = d.publish_open(self._entries(c.id), artifact)
                if begun is None:
                    raise refused("SETTLE", f"la PR #{number} n'a aucune publication en cours")
                on_lines, in_body = int(begun.data.get("lines", 0)), int(begun.data.get("body", 0))
                text = d.publish_ended(number, settle, on_lines, in_body, None, key(caller))
                self._line_of(c, caller, "publish", text, self._ended(begun.data, settle, on_lines, in_body, None, ""))
            return PublishRun(card=c.id, artifact=artifact, number=number, url=url, outcome=settle, lines=on_lines, body=in_body)  # type: ignore[arg-type]
        with self._lock:
            a = self._type(c, held[artifact].deposit.type, publish=True)
        with self._lock:
            if d.publish_open(self._entries(c.id), artifact) is not None:
                raise refused("PUBLISHING", f"la PR #{number} est en cours de publication : `--settle` dit ce qu'il en est")
            named = self._named(c, held)
        files, commit, prefix, others = self._read(c, artifact)
        found = self._pull(url)
        if found is None or not commit or not found.sha.startswith(commit):
            raise refused(
                "MOVED", f"la PR #{number} n'est pas à la tête lue ({commit or 'inconnue'}) : poussez ou relisez la diff, puis publiez"
            )
        with self._lock, self._transaction():
            entries = self._entries(c.id)
            if d.publish_open(entries, artifact) is not None:
                raise refused("PUBLISHING", f"la PR #{number} est en cours de publication : `--settle` dit ce qu'il en est")
            todo = d.unpublished(entries, prefix, others, artifact, named)
            if not todo:
                raise refused("NOTHING", f"la PR #{number} : aucun commentaire à publier")
            placed, body = j.for_review(c.id, todo, files, prefix)
            ids = ",".join(str(e.id) for e in todo)
            begin = {
                "phase": d.PUBLISH_BEGIN,
                "artifact": str(artifact),
                "number": str(number),
                "comments": ids,
                "lines": str(len(placed)),
                "body": str(len(todo) - len(placed)),
            }
            self._line_of(c, caller, "publish", d.publish_begun(number, len(todo)), begin)
        run: Ran | None = None
        outcome: Literal["published", "failed", "timeout"] = "failed"
        try:
            path = Path(self._worksite.bench(str(c.id))) / f"review-{artifact}.json"
            path.write_text(json.dumps(review_payload(found.sha, body, placed, prefix), ensure_ascii=False), encoding="utf-8")
            run = self._worksite.once(str(c.id), d.merge_argv(a.publish_run, url, number, repository, c.id, str(path)), d.MERGE_WITHIN)
            outcome = "timeout" if run.timed_out else "published" if run.code == 0 else "failed"
        finally:
            code, tail = (run.code, run.tail) if run else (None, "")
            with self._lock, self._transaction():
                data = self._ended(begin, outcome, len(placed), len(todo) - len(placed), code, tail)
                self._line_of(
                    c, caller, "publish", d.publish_ended(number, outcome, len(placed), len(todo) - len(placed), code, key(caller)), data
                )
        return PublishRun(
            card=c.id, artifact=artifact, number=number, url=url, outcome=outcome, code=run.code, lines=len(placed), body=len(todo) - len(placed),
            tail=run.tail, seconds=run.seconds,
        )  # fmt: skip

    def _pull_of(self, key_: str, pull: int) -> tuple[CardEntry, Mapping[int, Artifact], int, str, int, str]:
        """The card and the pull request `pull` names (`PR` when it is none of a repository of the board): its deposit, address, number and repository."""
        with self._lock:
            c = self._card(key_)
            held = self._held(c.id)
            names = self._names(c)
            deposits = [(n, a.deposit.url) for n, a in sorted(held.items()) if is_pull(a.deposit.url)]
            artifact = bs.pull_named(deposits, names, pull)
            if not artifact:
                raise refused("PR", f"carte {c.id} : cette PR n'est pas l'une de celles que la carte a déposées dans un dépôt du board")
        url = next(u for n, u in deposits if n == artifact)
        number = (pulled(url) or ("", 0))[1]
        repository = next((v for v in names.values() if (pulled(url) or ("",))[0] == v.casefold()), "")
        return c, held, artifact, url, number, repository

    @staticmethod
    def _ended(begun: Mapping[str, str], outcome: str, lines: int, body: int, code: int | None, tail: str) -> dict[str, str]:
        """The data of the end of a publication: its beginning's, the outcome, what went on lines and in the body, the command's end."""
        data = {**begun, "phase": d.PUBLISH_END, "outcome": outcome, "lines": str(lines), "body": str(body), "tail": tail}
        if code is not None:
            data["code"] = str(code)
        return data

    def _type(self, c: CardEntry, type: str, publish: bool = False) -> ArtifactTypeView:
        """The artifact type of a deposit, which must be a link that cites a recipe (`RECIPE`): the one that merges, or with `publish` the one that publishes."""
        a = self._cycle_for(c.board).cards.artifact(Facts(type=c.type), type) if c.board else None
        if a is None or FORMS[a.form].recipe != "merges" or not (a.publish_run if publish else a.run):
            label = a.label if a else type
            key = "publish" if publish else "recipe"
            raise refused(
                "RECIPE",
                f'« {label} » ne cite aucune recette de {"publication" if publish else "fusion"} : le board déclare un lien avec {key} = "<id>"',
            )
        return a

    def _line(self, c: CardEntry, caller: Caller, text: str, data: dict[str, str]) -> None:
        self._line_of(c, caller, "merge", text, data)

    def _line_of(self, c: CardEntry, caller: Caller, kind: str, text: str, data: dict[str, str]) -> None:
        self._write(Entry(d.owner(c.id), self._clock(), caller, kind, text, data=data, state=c.state))
