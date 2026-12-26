"""templates: `BoardTemplates`, the board templates a library offers, shown before they are pulled as boards of the instance (ADR 0093, D5),
what `Boards.templates` is. The library's kind `board` is declared here.

    offered()                                   every board the plugged libraries offer, pulled or not
    preview(word, source)                       the screen of trust of one, at the version its copy holds, written nowhere
    pull(word, caller, source, version, versions, repositories)    one pulled with its tree, at an emitted id: the Director's

No lock is taken here. A pull is checked whole before its first write; then come the skills, the avatars and the agents, each by the verb of
its owner, and last the board's file with its line in the lockfile, one gesture of the draft."""

from __future__ import annotations

import re
from collections.abc import Mapping, Sequence

from debussy.agent import Answers, Assignments, FromTemplate
from debussy.board import grammar
from debussy.board import model as d
from debussy.board import preview as screens
from debussy.board.definitions import Definitions
from debussy.board.files import FOLDER, SUFFIX
from debussy.board.views import BoardOffer, BoardPreview
from debussy.ids import Ids
from debussy.kernel.caller import Caller
from debussy.kernel.draft import Draft, Gestures
from debussy.kernel.errors import DomainError, invalid, not_found, refused
from debussy.library import SHORT, Declared, Offer, Upstream
from debussy.library import Line as Pulled

SOURCE = "boards"
LIMIT = 256 * 1024
WORD = re.compile(r"[a-z0-9][a-z0-9_-]{0,39}")


def declared(up: Upstream) -> Declared:
    """The kind `board` declared on `up`: what a source offers of it is counted there, whoever asks (copied, never pinned in place)."""
    return up.declare(
        "board",
        check=lambda name: name,  # a line names the board by its emitted id, not a word
        only="seul le Directeur tire un board dans l'instance (ADR 0093, D5)",
        files=(SOURCE, WORD),
        looks_for="board (boards/)",
        limit=LIMIT,
    )


def _moved(source: str, shown: str, now: str) -> DomainError:
    return refused(
        "MOVED",
        f"{source} est passée de {shown} à {now} depuis l'écran : ce qui a été montré n'est plus ce que la source tient, rien n'est tiré",
    )


def _filled(text: str, slots: Sequence[str], values: Mapping[str, str]) -> str:
    """The text of a board template with its repository slots (`slots`, their ids) named by `values`, read again as a board of the instance
    (ADR 0093, D5 b). INVALID SLOT for a slot left empty or named wrong and for a key no slot has; INVALID DEFINITION when it no longer reads."""
    if unknown := [k for k in values if k not in slots]:
        raise invalid("SLOT", f"le board n'a pas d'emplacement de dépôt {unknown[0]!r} ; ses emplacements : {', '.join(slots) or 'aucun'}")
    for id in slots:
        if not d.REPOSITORY.fullmatch(values.get(id, "").strip()):
            raise invalid("SLOT", f"l'emplacement {id!r} attend un dépôt owner/name, pas {values.get(id, '')!r} : rien n'est tiré")
    filled = grammar.slots_filled(text, {k: v.strip() for k, v in values.items()})
    grammar.parse(filled)
    return filled


class BoardTemplates:
    def __init__(self, definitions: Definitions, agents: Assignments, ids: Ids, draft: Draft, upstream: Upstream | None):
        """`upstream`: the instance's library, on which the kind `board` is declared now (None: Debussy runs for no instance)."""
        self._definitions, self._agents, self._ids, self._draft = definitions, agents, ids, draft
        self._lib: Declared | None = declared(upstream) if upstream is not None else None
        self._upstream = upstream

    def offered(self) -> list[BoardOffer]:
        """Every board the plugged libraries offer in `boards/`, pulled or not (a read of the copies, never polled)."""
        lib = self._library()
        found = []
        for o in lib.offered():
            made = o.pulled
            found.append(
                BoardOffer(
                    word=o.name,
                    source=o.source,
                    state="pulled" if made else "to_pull",
                    board=made.name if made else "",
                    update=lib.moved(made) if made else "",
                )
            )
        return found

    def preview(self, word: str, source: str) -> BoardPreview:
        """The screen of trust of the board `word` of `source`, at the version its copy holds, written nowhere. NOT_FOUND (NO_SOURCE,
        NO_BOARD); INVALID (DEFINITION) for a file the grammar refuses, the agents not checked."""
        return self._load(word, source)[3]

    def pull(
        self,
        word: str,
        caller: Caller,
        source: str,
        version: str = "",
        versions: Mapping[str, str] = {},
        repositories: Mapping[str, str] = {},
    ) -> BoardOffer:
        """The board `word` of `source` pulled with its tree (ADR 0093, D5 c). The tree is computed again here, never taken from the
        caller, and checked whole before anything is written: refused to a session (DIRECTOR), when the board or a node to pull is at
        another version than the one given for its source (`version` for the board's, else `versions`, by source: MOVED), for a board
        already pulled (EXISTS), an unknown agent (MISSING_AGENT, saying why), a word two agents come from (BAD_AGENT) and a command
        an agent to pull cites that the CLI lacks (BAD_COMMAND), for a repository slot `repositories` (a slot's id to its owner/name)
        leaves empty, names wrong, or a key no slot has (INVALID SLOT, naming it), and for a text filled that no longer reads as a board
        (INVALID DEFINITION). A board with no slot works on the instance's Product. Then written from the bottom up through the verbs of Agent: the
        skills to pull, the avatars, each agent, then `boards/<id>.toml` at an id emitted now, byte for byte, and its line `[[board]]`
        (the whole commit). What the instance has already answers `instance` and is not written again: a pull broken halfway is
        done again and writes only what is left; an unknown skill or avatar is reported and blocks nothing."""
        lib = self._library()
        lib.director(caller)
        lib.writable()
        offer, commit, text, shown, told = self._load(word, source)
        if (given := version or versions.get(source, "")) and not commit.startswith(given):
            raise _moved(source, given, commit[:SHORT])
        tree = [n for n in shown.dependencies if n.answer == "à tirer"]
        for n in tree:
            if (given := versions.get(n.source, "")) and given[:SHORT] != n.version:
                raise _moved(n.source, given[:SHORT], n.version)
        if made := offer.pulled:
            raise refused("EXISTS", f"le board {made.name} ({FOLDER}/{made.name}{SUFFIX}) vient déjà de ce fichier : le fichier fait foi")
        unknown = [n for n in shown.dependencies if n.kind == "agent" and n.answer == "inconnu"]
        two = {a.word for a in told.agents if a.state == "two"}
        if lacking := [n for n in unknown if n.word not in two]:
            raise refused(
                "MISSING_AGENT", f"{word} ne se tire pas, rien n'est écrit : " + " ; ".join(f"{n.word} : {n.problem}" for n in lacking)
            )
        if unknown:
            raise invalid("BAD_AGENT", " ; ".join(n.problem for n in unknown))
        agents = [n for n in tree if n.kind == "agent"]
        if bad := [f"{n.word} : {c.command} ({c.wrong})" for n in agents if n.grants for c in n.grants.commands if c.wrong]:
            raise invalid("BAD_COMMAND", f"des commandes citées n'existent pas dans cette CLI, rien n'est tiré : {' ; '.join(bad)}")
        text = _filled(text, [s.id for s in shown.slots], repositories)
        if skills := [n.word for n in tree if n.kind == "skill"]:
            assert self._upstream is not None
            self._upstream.skills.pull(skills, caller)
        if faces := [n.word for n in tree if n.kind == "avatar"]:
            assert self._upstream is not None
            self._upstream.avatars.pull(faces, caller)
        for n in agents:
            self._agents.create(FromTemplate(word=n.word, source=n.source, version=versions.get(n.source, "")), caller)
        files = self._definitions.drafted()
        id = self._ids.emit("board", avoid=set(files.ids()) | set(self._definitions.folder().ids()))
        with Gestures(self._draft).gesture(f"board pull {id}", caller) as touched:  # the file and the lockfile's line are one gesture
            files.write(id, text)
            touched(f"{FOLDER}/{id}{SUFFIX}")
            lib.record(Pulled(id, source, offer.path, commit))
        return BoardOffer(word=word, source=source, state="pulled", board=id)

    def _library(self) -> Declared:
        if self._lib is None:
            raise refused("NO_INSTANCE", "Debussy tourne sans instance : aucune bibliothèque d'où tirer un board")
        return self._lib

    def _load(self, word: str, source: str) -> tuple[Offer, str, str, BoardPreview, Answers]:
        """(offer, version, text, screen, what Agent answered) of the board `word` of `source` at the version its copy holds."""
        offer, version, data = self._library().take(
            word,
            source,
            lambda has: not_found("NO_BOARD", f"{source} n'offre pas de board {word!r} ; elle offre : {', '.join(has) or 'aucun'}"),
        )
        try:
            text = data.decode()
        except UnicodeDecodeError:
            raise invalid("DEFINITION", f"{source} : {offer.path} n'est pas du texte UTF-8") from None
        x = grammar.parse(text, template=True)  # the agents are answered apart, by Agent; its slots are named at the pull
        told = self._agents.answers(*screens.asked(x))
        return offer, version, text, screens.screen(word, source, version[:SHORT], text, x, told, self._library().commit), told
