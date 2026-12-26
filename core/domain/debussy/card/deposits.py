"""deposits: `Deposits`, a card's deposits, written and read back (card 515, the audit's first debt), what `Cards.deposits` is. Written:
the files or the link deposited as a version of a type its board declares, by hand or by the type's recipe, and the files of its earlier
versions dropped. Read back: the file of an artifact, its text line by line and against the version before, a version of a type as it
was deposited, the handoff a green decision closed. The rows and the journal's seals are read and written under the ledger's lock, git
and the files with it released; the files are the module Artefact's, kept in its media.

    deposit(key, type, files, caller, url=…)   files, or a link, deposited on the card as one version of a type; its artifacts
    recipe(key, type, caller)        what to submit to run the recipe of a type (ADR 0099): its command, its folder, its `{out}`
    produce(key, type, job, caller)  what the recipe's job wrote, deposited as a version of the type at the tree's commit
    prune(key, caller)               the files of its earlier versions dropped, once it is finished and has its recap (ADR 0055)
    artifact(key, n)                 where the file of the artifact at line `n` of the card's journal is kept, and its name
    source(key, n)                   its text, line by line, and its revision against the same file of the version just before
    deposited(key, type, version)    a version of a type as it was deposited (0: the last): each file's text, a link's addresses
    handoffs(ids)                    of each card whose type declares a handoff: the last version a green decision closed"""

from __future__ import annotations

import tempfile
from collections.abc import Callable, Iterable, Mapping, Sequence
from dataclasses import replace
from pathlib import Path
from typing import Any

from debussy.artifact import FORMS, Artifact, ArtifactFile, Artifacts, ArtifactSource, ArtifactView, revised, versions
from debussy.card import boxes, prune, recap
from debussy.card import contract as ct
from debussy.card import journal as j
from debussy.card import lines as ln
from debussy.card import model as d
from debussy.card import proposals as pr
from debussy.card import workplace as wp
from debussy.card.board import Board as Boards
from debussy.card.diffs import Diffs
from debussy.card.homes import Homes
from debussy.card.journal import Words, declared_type
from debussy.card.model import CardEntry
from debussy.card.reading import Reading
from debussy.card.store import CardStore
from debussy.card.views import Deposited, DepositedFile, Handoff, Produced, Pruned, RecipeRun
from debussy.cycle import ArtifactTypeView, Cycles, Facts
from debussy.journal import Entry, Journal
from debussy.kernel.caller import DIRECTOR, Caller
from debussy.kernel.errors import invalid, not_found, refused
from debussy.worksite import Worksites

RECIPES = "recipes"
REVISION_LINES_MAX = 5_000  # a text longer than this, either version, is served without its revision: a line diff is quadratic at worst


class Deposits:
    def __init__(
        self,
        reading: Reading,
        lock: Any,
        artifacts: Artifacts,
        worksite: Worksites,
        store: CardStore,
        journals: Journal,
        boards: Boards,
        homes: Homes,
        diffs: Diffs,
        *,
        cycle_for: Callable[[str], Cycles],
        clock: Callable[[], str],
    ):
        """The objects `Cards` holds: `reading`, `store`, `artifacts` and `journals`, read and written under the lock, in one transaction; with the
        lock released, `homes`, a session refused the card of another (ADR 0047), `boards`, asked the repositories of the card's board, and `diffs`,
        what the card's branch holds as git says it now."""
        self._reading, self._lock, self._artifacts, self._worksite = reading, lock, artifacts, worksite
        self._store, self._journals, self._boards, self._homes, self._diffs = store, journals, boards, homes, diffs
        self._cycle_for, self._clock = cycle_for, clock

    def deposit(
        self,
        key: str,
        type: str,
        files: Sequence[Path] = (),
        caller: Caller = DIRECTOR,
        *,
        url: str = "",
        title: str = "",
        interactive: bool = False,
        commit: str = "",
        path: str = "",
    ) -> list[ArtifactView]:
        """`files`, or the link `url`, deposited on the card as artifacts of `type`, which its board declares, or which is free (`free:<word>`, ADR 0021 amended, card 340): one version of that type.
        The type's form says which: a link takes an address (https, `URL_MAX` characters at most) and a title for its line (default:
        the address), a server (ADR 0097) a `commit` it is ready at and a `path` it opens on, no file, the other forms files. The module Artefact checks them by the form and copies each file into its media (with the
        lock released, `Artifacts.prepare`), then all are written, a line in the journal and a row in its table each, or none. A deposit
        replaces nothing; the last version of a type is the one the card shows. `interactive`: the deposit suspends the verdict until it
        is answered, which its type allows (`interactive` optional or always; an always type is interactive with no flag), or it is
        refused."""
        self._homes.own(key, caller)
        with self._lock:
            c = self._reading.live(key)
        if not c.board:
            raise invalid("NO_BOARD", f"carte {c.id} : sur aucun board, pas d'artefact (son board en déclare les types)")
        a = j.free_type(type, link=bool(url.strip())) or self._cycle_for(c.board).cards.artifact(Facts(type=c.type), type)
        if (
            a.recipe and FORMS[a.form].recipe == "produces"
        ):  # a link that cites a recipe is deposited by hand: the recipe merges what it names
            raise refused(
                "RECIPE",
                f"« {a.label} » est produit par sa recette : Debussy la lance et dépose ce qu'elle écrit, il ne se dépose pas à la main",
            )
        interactive = self._interactive(a, interactive)
        walk = a.walkthrough
        if walk and len(commit.strip()) < 7:
            raise invalid(
                "COMMIT",
                f"« {a.label} » raconte un commit : donnez --commit, au moins 7 caractères (celui de la tête poussée de la branche)",
            )
        if FORMS[a.form].deposit == "address" and (files or not url.strip()):
            raise invalid("ARTIFACT", f"« {a.label} » est un lien : donnez --url, pas --file")
        if FORMS[a.form].deposit == "files" and (url.strip() or title.strip()):
            raise invalid("ARTIFACT", f"« {a.label} » se dépose comme un fichier : donnez --file, ni --url ni --title")
        with self._artifacts.prepare(
            f"card:{c.id}", declared_type(a), files, url=url, title=title, interactive=interactive, commit="" if walk else commit, path=path
        ) as ready:
            if a.plan:
                self._cross(c, ready)
            if walk:
                sha, ready = self._toured(c, ready, commit.strip())
                return self._put(key, a, ready, caller, {"commit": sha})
            return self._put(key, a, ready, caller)

    def _interactive(self, a: ArtifactTypeView, flag: bool) -> bool:
        """Whether a deposit of type `a` is interactive: always for an `always` type, when flagged for an `optional` one, and the flag is
        refused on a type that is never interactive."""
        if flag and a.interactive == "never":
            raise invalid(
                "INTERACTIVE", f"« {a.label} » n'est pas interactif : le board ne le déclare pas (interactive = optional ou always)"
            )
        return a.interactive == "always" or flag

    def _toured(self, c: CardEntry, ready: Sequence[tuple[str, Any]], commit: str) -> tuple[str, list[tuple[str, Any]]]:
        """A walkthrough prepared for deposit, read against the diff of the card's branch as git says it now, the lock released: `commit` is
        the branch's last one (refused `COMMIT`: it moved, or nothing is pushed) and each anchor falls in the diff (`lines.told`, refused
        `DIFF_FILE` or `DIFF_LINE`). Returns the commit read and the deposits with their anchors printed."""
        with self._lock:
            journal, held = self._reading.journal(c.id)
        changes, gap = self._diffs._changes(c, journal, held)
        if changes.branch and not (changes.commit and (commit.startswith(changes.commit) or changes.commit.startswith(commit))):
            raise refused(
                "COMMIT",
                f"carte {c.id} : la branche {changes.branch} est au commit {changes.commit[:12] or '(rien de poussé)'}, pas à {commit}",
            )
        told = [(name, replace(x, steps=ln.told(c.id, x.steps, changes.branch, changes.files, gap))) for name, x in ready]
        return changes.commit, told

    def _cross(self, c: CardEntry, ready: Sequence[tuple[str, Any]]) -> None:
        """A plan prepared for deposit, crossed with the criteria the card's last framing promises (card 311); a framing that promises none
        (none yet, or deposited before the contract) leaves nothing to cross. Refused `CONTRACT`, nothing written."""
        with self._lock:
            held = self._reading.held(c.id)
        found = ct.promised(held, self._cycle_for(c.board).cards.type_of(Facts(type=c.type)).artifacts)
        if found is not None:
            ct.crossed(found[1], [t for _, deposit in ready for t in deposit.tickets])

    def _put(
        self, key: str, a: ArtifactTypeView, ready: Sequence[tuple[str, Any]], caller: Caller, made: Mapping[str, str] = {}
    ) -> list[ArtifactView]:
        """What a deposit prepared (`ready`) writes, in one transaction: a line of the journal and a row of the table each, or none. The one
        write of a deposit, by hand (`deposit`) or by a recipe (`produce`, whose `made` the lines carry)."""
        added = []
        with self._lock, self._store.transaction():
            c = self._reading.live(key)
            if FORMS[
                a.form
            ].boxes:  # `reopen` and `dropped` against the version current under the lock, not the one a send has just changed
                lines, rows = self._reading.journal(c.id)
                for name, what in ready:
                    boxes.rewrites(rows, j.box_given(lines, rows), Artifact(0, "", caller, name, what))
            for name, what in ready:
                e = self._journals.write(j.deposit(c.id, self._clock(), caller, name, a.id, c.state, made))
                assert e.id is not None
                added.append(self._artifacts.add(f"card:{c.id}", e.id, e.at, e.actor, e.text, what))
        return j.artifacts([], {x.place: x for x in added}, Words(types=(a,)), self._reading.names([caller]))

    def recipe(self, key: str, type: str, caller: Caller = DIRECTOR) -> RecipeRun:
        """What to submit to run the recipe of the artifact `type` (ADR 0099): its command with `{out}` replaced by a folder made for this
        run in the card's worksite, out of the repository's tree (it does not dirty it, and goes with the card), the folder it runs in. The
        queue is the CLI's to ask: the recipe takes minutes. Refused `RECIPE` on a type with no recipe or a server, which the Director
        launches; `NO_BOARD`; not found without a worksite or a folder (`RECIPE_CWD`)."""
        self._homes.own(key, caller)
        c, a = self._recipe_of(key, type)
        home, _, folder = self._where(c, a, "RECIPE_CWD")
        parent = Path(home) / RECIPES
        parent.mkdir(parents=True, exist_ok=True)
        out = tempfile.mkdtemp(prefix=f"{a.id}-", dir=parent)
        return RecipeRun(recipe=a.recipe, label=a.label, argv=[w.replace("{out}", out) for w in a.run], cwd=str(folder), out=out)

    def _recipe_of(self, key: str, type: str) -> tuple[CardEntry, ArtifactTypeView]:
        """The live card and its artifact type `type`, which has a recipe and is captures or a file, read under the lock."""
        with self._lock:
            c = self._reading.live(key)
            if not c.board:
                raise invalid("NO_BOARD", f"carte {c.id} : sur aucun board, pas de recette (son board en déclare les types)")
            a = self._cycle_for(c.board).cards.artifact(Facts(type=c.type), type)
        if not a.recipe or FORMS[a.form].recipe != "produces":
            why = "c'est le Directeur qui le lance" if FORMS[a.form].recipe == "serves" else "il n'a pas de recette qui produise"
            raise refused("RECIPE", f"« {a.label} » : {why}")
        return c, a

    def _where(self, c: CardEntry, a: ArtifactTypeView, code: str) -> tuple[str, Path, Path]:
        """Where the command of artifact type `a` runs on card `c`: the home of its worksite, the work folder of the type's repository (the
        tree's root) and its `cwd` in it. Not found: `WORKSITE` with no worksite, `code` when the repository is gone from the board or the
        folder is not there (a server's `SERVER_CWD`, a recipe's `RECIPE_CWD`). Called with the lock released."""
        home, work = wp.folder(self._worksite, self._boards, c, a)
        if not home:
            raise not_found("WORKSITE", f"carte {c.id} : pas de dossier de travail, rien n'y tourne")
        if work is None:
            raise not_found(code, f"« {a.label} » tourne dans le dépôt {a.repository!r}, que le board ne déclare plus")
        folder = work / a.cwd if a.cwd else work
        if not folder.is_dir():
            raise not_found(code, f"le dossier {folder} n'existe pas : le worktree de la carte est-il là ?")
        return home, work, folder

    def produce(self, key: str, type: str, job: int, caller: Caller = DIRECTOR) -> Produced:
        """What the recipe of `type` wrote, deposited (ADR 0099): a version of the type at the commit Debussy reads of the tree now, with the
        recipe and the job on its line. Checks, in order, each refused with nothing written: the job is one of the sessions of the card and
        its delegations and has ended (`JOB`), with 0 (`FAILED`); its command is the recipe's as the board says it now, its `{out}` under the
        card's recipes and its folder the recipe's (`MOVED`); the tree is read (`TREE`) and clean (`DIRTY`); then the form's checks, which
        include the manifest's commit (`COMMIT`). Git and the media are read with the lock released."""
        self._homes.own(key, caller)
        c, a = self._recipe_of(key, type)
        _, jobs = self._reading.work(self._reading.reach(c.id).sessions)
        ran = next((x for x in jobs if x.id == job), None)
        if ran is None:
            raise refused("JOB", f"carte {c.id} : pas de job {job} parmi ceux de ses sessions")
        if not ran.ended:
            raise refused("JOB", f"le job {job} n'est pas fini : attendez-le")
        if ran.ending != "ok" or ran.code != 0:
            raise refused("FAILED", f"le job {job} a échoué ({ran.ending}, code {ran.code}) : rien n'est déposé")
        home, work, folder = self._where(c, a, "RECIPE_CWD")
        out = d.recipe_out(a.run, ran.command)
        if out is None or Path(out).parent != Path(home) / RECIPES or ran.cwd != str(folder):
            raise refused("MOVED", f"le job {job} n'est pas la recette « {a.label} » telle que le board la dit : relancez-la")
        found = self._worksite.tree(work)
        if found is None:
            raise not_found("TREE", f"{work} : git ne répond pas, rien à déposer")
        if found.dirty:
            raise refused("DIRTY", f"{work} a des modifications non commitées : commitez, puis relancez la recette")
        made = {"recipe": a.recipe, "job": str(job), "commit": found.commit}
        with self._artifacts.prepare(
            f"card:{c.id}", declared_type(a), url="", title="", commit=found.commit if FORMS[a.form].shots else "", folder=Path(out)
        ) as ready:
            added = self._put(key, a, ready, caller, made)
            taken = {n for n, _ in ready}
        with self._lock:
            version = len({x.deposit.set for x in self._reading.held(c.id).values() if x.deposit.type == a.id})
        aside = sorted(f.name for f in Path(out).iterdir() if f.name not in taken and f.suffix != ".toml")
        return Produced(type=a.id, version=version, commit=found.commit, recipe=a.recipe, job=job, artifacts=len(added), ignored=aside)

    def prune(self, key: str, caller: Caller = DIRECTOR) -> Pruned:
        """The files of the card's earlier versions dropped, each type of artifact keeping its last version (`card.prune`: a link has no
        file, and a deposit the Director commented is kept). Irreversible, so it takes a card finished or archived, and its recap. A line
        `pruned` of the journal says which, by whom and when; pruning again drops nothing and writes nothing. The files go once the line
        is written, the lock released. A gesture free of the instance's `[archive] prune`, which only says whether the archivist is told
        to do it by itself (ADR 0056, D4)."""
        self._homes.own(key, caller)
        with self._lock, self._store.transaction():
            c = self._reading.need(key)
            journal, held = self._reading.journal(c.id)
            cycles = self._reading.cycles(c)
            if c.archived_at is None and not (cycles and cycles.cards.outcome(c.state)):
                raise refused("NOT_FINISHED", f"carte {c.id} en cours : on n'élague que les artefacts d'une carte finie, ou archivée")
            if recap.last(journal) is None:
                raise refused(
                    "NO_RECAP", f"carte {c.id} sans récap : il se garde d'abord (`debussy card recap`), l'élagage ne se défait pas"
                )
            words = self._reading.words_of(c)
            plan = prune.droppable([t for g in j.groups(journal, held, words, {}) for t in g.types])
            if plan.dropped:
                text = f"{len(plan.dropped)} fichier{'s' * (len(plan.dropped) > 1)} retiré{'s' * (len(plan.dropped) > 1)}"
                text += f", {len(plan.kept)} gardé{'s' * (len(plan.kept) > 1)} : commenté{'s' * (len(plan.kept) > 1)}" if plan.kept else ""
                data = {"lines": ",".join(map(str, plan.dropped))}
                said = self._journals.write(Entry(d.owner(c.id), self._clock(), caller, "pruned", text, data=data, state=c.state))
                self._artifacts.prune(f"card:{c.id}", plan.dropped, said.id or 0)
        self._artifacts.drop(f"card:{c.id}", plan.dropped)
        return Pruned(card=c.id, dropped=plan.dropped, kept=plan.kept)

    def artifact(self, key: str, n: str) -> ArtifactFile:
        """Where the file of the artifact at line `n` of the card's journal is kept, and the name it was deposited with."""
        with self._lock:
            c = self._reading.need(key)
            a = self._reading.held(c.id).get(int(n)) if n.isdigit() else None
        if a is None:
            raise not_found("ARTIFACT", f"carte {c.id} : pas d'artefact {n!r}")
        if a.pruned:
            raise not_found("ARTIFACT", f"carte {c.id} : le fichier de l'artefact {n} a été retiré par l'élagage")
        if not a.deposit.file:
            raise not_found("ARTIFACT", f"carte {c.id} : l'artefact {n} est un lien, pas un fichier")
        path = self._artifacts.path(f"card:{c.id}", a)
        if not path.is_file():
            raise not_found("ARTIFACT", f"carte {c.id} : le fichier de l'artefact {n} n'est plus là ({path})")
        return ArtifactFile(path=str(path), name=a.name, form=self._reading.form(c, a.deposit.type))

    def source(self, key: str, n: str) -> ArtifactSource:
        """The text of the file of the artifact at line `n` of the card's journal, line by line (what a comment's `line` counts), read
        with the lock released. Only a file of the form `file` has one, and only a text. With it, `revision`: that text compared with the
        same file of the version just before (`previous`), None when there is none, or it is pruned or no text."""
        lines, card, back = self._source(key, int(n) if n.isdigit() else -1)
        before = self._lines_before(card, back)
        if before and max(len(before[1]), len(lines)) > REVISION_LINES_MAX:
            before = None
        return ArtifactSource(lines=lines, revision=None if before is None else revised(before[1], lines, before[0]))

    def _source(self, key: str, n: int) -> tuple[list[str], int, tuple[int, Artifact] | None]:
        """The lines of artifact `n`, its card, and the artifact of the version just before it with that version's number (`previous`).
        The journal's seals are read under the lock, as `deposited` does, the file with it released."""
        with self._lock:
            c = self._reading.need(key)
            journal, held = self._reading.journal(c.id)
            a = held.get(n)
            words = self._reading.words_of(c)
            back = None if a is None else pr.previous(a, held.values(), j.seals(journal, words))
        if a is None:
            raise not_found("ARTIFACT", f"carte {c.id} : pas d'artefact {n}")
        dep = a.deposit
        if dep.url or dep.shot or not FORMS[self._reading.form(c, dep.type)].text:
            raise invalid("COMMENT_FORM", f"carte {c.id} : l'artefact {n} n'est pas un fichier de texte, il n'a pas de ligne à commenter")
        f = self.artifact(key, str(n))
        try:
            lines = j.source_lines(Path(f.path).read_text(encoding="utf-8"))
        except UnicodeDecodeError:
            raise invalid("COMMENT_FORM", f"carte {c.id} : l'artefact {n} n'est pas du texte") from None
        return lines, c.id, back

    def _lines_before(self, card: int, back: tuple[int, Artifact] | None) -> tuple[int, list[str]] | None:
        """The lines of the artifact `back` (a version and its file), None when it is no more there or not a text."""
        if back is None or back[1].pruned or not back[1].deposit.file:
            return None
        path = self._artifacts.path(f"card:{card}", back[1])
        try:
            return back[0], j.source_lines(path.read_text(encoding="utf-8"))
        except OSError, UnicodeDecodeError:
            return None

    def deposited(self, key: str, type: str, version: int = 0) -> Deposited:
        """The version `version` of the type `type` as it was deposited (0: the last): the text of each of its files (a capture: where it is kept). A link has
        no last version: each of its addresses is one, and all of them are given, a line each (`versions`). The rows are read under the lock, the files with it released. Nothing deposited, or a file gone (pruned, removed
        by hand), is not found."""
        with self._lock:
            c = self._reading.need(key)
            journal, held = self._reading.journal(c.id)
            words = self._reading.words_of(c)
        if version < 0:
            raise invalid("VERSION", f"la version se compte à partir de 1 (0 : la dernière), pas {version}")
        found = versions([a for a in held.values() if a.deposit.type == type], j.seals(journal, words)).get(type, [])
        if not found:
            raise not_found("ARTIFACT", f"carte {c.id} : rien n'est déposé sous le type {type!r}")
        if version and version > len(found):
            raise not_found("ARTIFACT", f"carte {c.id} : pas de version {version} sous le type {type!r} ({len(found)} en tout)")
        form = self._reading.form(c, type)
        files = []
        for a in (
            [v.artifacts[-1] for v in found]
            if FORMS[form].deposit == "address" and not version
            else found[(version or len(found)) - 1].artifacts
        ):
            if not a.deposit.file:
                files.append(DepositedFile(name=a.name, url=a.deposit.url))
                continue
            path = self._artifacts.path(f"card:{c.id}", a)
            if a.pruned or not path.is_file():
                raise not_found("ARTIFACT", f"carte {c.id} : le fichier {a.name} n'est plus là (élagué ou retiré)")
            if FORMS[form].shots:
                files.append(DepositedFile(name=a.name, path=str(path)))
                continue
            try:
                files.append(DepositedFile(name=a.name, text=path.read_text(encoding="utf-8")))
            except UnicodeDecodeError:
                files.append(DepositedFile(name=a.name, path=str(path)))
            except OSError as e:
                raise not_found("ARTIFACT", f"carte {c.id} : le fichier {a.name} ne se lit pas ({e.strerror})") from None
        return Deposited(
            card=c.id, type=type, label=j.type_label(words.artifacts, type), form=form, version=version or len(found), files=files
        )

    def handoffs(self, ids: Iterable[int]) -> list[Handoff]:
        """The handoff of each of these cards whose type declares one: its type, its label, and `version`, the number of the last version a
        green decision closed (0: none yet; a version still waiting for its verdict does not count). A card that is gone, or whose type
        declares none, is left out. Read from the ledger alone, in one pass under the lock."""
        out: list[Handoff] = []
        with self._lock:
            for n in ids:
                c = self._store.card(n)
                if c is None:
                    continue
                words = self._reading.words_of(c)
                kind = next((t for t in words.types if t.handoff), None)
                if kind is None:
                    continue
                journal, held = self._reading.journal(c.id)
                by = {e.id: e for e in journal}
                found = versions([a for a in held.values() if a.deposit.type == kind.id], j.seals(journal, words)).get(kind.id, [])
                green = [i for i, v in enumerate(found, 1) if v.closed and j.chosen(by[v.closed]).green]
                out.append(Handoff(card=c.id, type=kind.id, label=kind.label, version=green[-1] if green else 0))
        return out
