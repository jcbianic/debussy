"""merges: `Merges`, the merge of a card's pull requests (card 471, ADR 0099 amended), what `Cards.merges` is. Card's part of a merge is a rule,
not a process: which pull request the Director means (the deposit that names it), which recipe its artifact type cites, who may launch it,
what blocks it, how it is read after, and the two lines `merge` of the journal that say it began and how it ended. The command, its group
and its delay are the module Chantier's (`once`), called with the ledger's lock released.

    merge(key, pull, caller)   the pull request `pull` (the artifact of its deposit) of the card merged by the Director: the beginning written,
                               the recipe run in the card's bench, the pull request read again on the forge, the end written (what the forge
                               says before the code), the handler told when it is merged"""

from __future__ import annotations

from collections.abc import Callable, Mapping
from contextlib import AbstractContextManager
from typing import Any

from debussy.artifact import FORMS, Artifact
from debussy.card import branches as bs
from debussy.card import model as d
from debussy.card.model import CardEntry
from debussy.card.views import MergeRun
from debussy.cycle import ArtifactTypeView, Cycles, Facts
from debussy.git import Pull, is_pull, pulled
from debussy.journal import Entry
from debussy.kernel.caller import Caller, key
from debussy.kernel.clock import instant
from debussy.kernel.errors import refused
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
    ):
        """What `Cards` hands it, the first five read under the lock: `card`, a card of a key (refused when archived); `held`, its deposits by place;
        `names`, the GitHub name of each repository of its board; `entries`, its journal; `write`, a line of it, in the transaction `transaction` opens. With the
        lock released: `pull`, a pull request as the forge says it now; `at_work`, whether its handler or a delegation works; `tell`, the handler told."""
        self._lock, self._transaction, self._worksite, self._cycle_for = lock, transaction, worksite, cycle_for
        self._card, self._held, self._names, self._entries, self._write = card, held, names, entries, write
        self._pull, self._at_work, self._tell, self._clock = pull, at_work, tell, clock

    def merge(self, key_: str, pull: int, caller: Caller) -> MergeRun:
        """The pull request `pull` of the card merged, by the Director alone. Refused, in this order: `DIRECTOR_ONLY`; a card that is archived; `PR` when `pull` is
        no pull request of a repository of the board; `RECIPE` when its type cites none; `WORKING` while an agent works on the card; `MERGED`
        or `CLOSED` as the forge says it now; `MERGING` when a merge of it is under way (checked where its beginning is written). A refusal before the merge begins writes nothing; `BENCH`, from the bench, comes after the line of the beginning and leaves a beginning and an end `failed`."""
        d.director_only(caller, "fusionner une PR")
        with self._lock:
            c = self._card(key_)
            held = self._held(c.id)
            names = self._names(c)
            deposits = [(n, a.deposit.url) for n, a in sorted(held.items()) if is_pull(a.deposit.url)]
            artifact = bs.pull_named(deposits, names, pull)
            if not artifact:
                raise refused("PR", f"carte {c.id} : cette PR n'est pas l'une de celles que la carte a déposées dans un dépôt du board")
            deposit = held[artifact].deposit
            a = self._type(c, deposit.type)
        url = next(u for n, u in deposits if n == artifact)
        number = (pulled(url) or ("", 0))[1]
        repository = next((v for v in names.values() if (pulled(url) or ("",))[0] == v.casefold()), "")
        if self._at_work(c):
            raise refused("WORKING", f"carte {c.id} : un agent y travaille et peut encore pousser, arrête d'abord son run")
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

    def _type(self, c: CardEntry, type: str) -> ArtifactTypeView:
        """The artifact type of a deposit, which must be a link that cites a recipe (`RECIPE`)."""
        a = self._cycle_for(c.board).cards.artifact(Facts(type=c.type), type) if c.board else None
        if a is None or FORMS[a.form].recipe != "merges" or not a.run:
            label = a.label if a else type
            raise refused("RECIPE", f'« {label} » ne cite aucune recette de fusion : le board déclare un lien avec recipe = "<id>"')
        return a

    def _line(self, c: CardEntry, caller: Caller, text: str, data: dict[str, str]) -> None:
        self._write(Entry(d.owner(c.id), self._clock(), caller, "merge", text, data=data, state=c.state))
