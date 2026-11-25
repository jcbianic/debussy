"""personas: who plays each agent of the instance, read (ADR 0096). A persona is a file of the instance, `personas/<word>.toml`, whose
identity is its word (never an emitted id, ADR 0076); `cast.toml`, at the root of the instance beside `library.toml`, says which agent each
plays, a line `<agent id> = "<word>"` and nothing else. This is the only writer of both: the Director's verbs below, one
key of `cast.toml` at a time, and never an agent's file, an avatar or the lockfile.

    name = "Farrenc"                  # required: one line, 60 characters at most
    face = "avatars/farrenc.png"      # an image of the instance's repository, by a relative path
    personality = \"\"\"…\"\"\"            # a text

    Personas(instance)                over the instance's folder (None: no instance, nobody cast)
    .of(agents)                       the persona of the day of each agent: its line of `cast.toml` and the file that word names; with no
                                      line, the former block `[persona]` of its file (a version more); with a line the file does not give,
                                      none: the line is a choice, nothing replaces it. The only rule of resolution
    .miscast(agents)                  what is wrong in the cast, in words: lines of agents that are gone, words with no file, a persona
                                      two agents hold, a file that does not read (`Miscast`); reading stops nothing
    .list(); .write(word, name, face, personality, caller); .rename(word, to, caller); .drop(word, caller)
                                      the personas of the instance, each with who holds it; one written (an empty word: created, its word
                                      drawn from the name by `word_of`); renamed in one act, file and line; dropped unless an agent holds it
    .cast(agent, word, caller)        the one line of an agent set, or removed with an empty word; HELD when another agent plays the persona
    .stamp()                          when `cast.toml`, `personas/` and each of its files last changed: a `stat` each, nothing opened"""

from __future__ import annotations

import fcntl
import json
import os
import re
import tomllib
import unicodedata
from collections.abc import Callable, Collection, Iterable, Iterator, Mapping
from contextlib import contextmanager
from pathlib import Path

from debussy.agent.identity import Agent, Persona, persona_of
from debussy.agent.model import KIND
from debussy.agent.views import Miscast, PersonaView
from debussy.kernel.caller import Caller
from debussy.kernel.errors import DomainError, invalid, not_found, refused

CAST = "cast.toml"  # at the root of the instance
FOLDER = "personas"  # in the instance: one file each, `<word>.toml`


WORD_MAX = 32
_Views = list[PersonaView]  # `list` is a verb of `Personas`: the type is named here


def word_of(name: str, taken: Collection[str] = ()) -> str:
    """The word a persona's name gives: lowercase ASCII, what is not a letter or a digit a dash, 32 characters at most, `-2`, `-3`… on a
    double (`taken`)."""
    ascii_ = unicodedata.normalize("NFKD", name).encode("ascii", "ignore").decode().lower()
    base = re.sub(r"[^a-z0-9]+", "-", ascii_).strip("-")
    if not base:
        base = "persona"
    elif not base[0].isalpha():
        base = f"p-{base}"
    base = base[:WORD_MAX].rstrip("-")
    word, n = base, 1
    while word in taken:
        n += 1
        suffix = f"-{n}"
        word = base[: WORD_MAX - len(suffix)].rstrip("-") + suffix
    return word


def set_cast(text: str, id: str, word: str | None) -> str:
    """The file `text` of `cast.toml` with the line of `id` set to `word` (replaced where it is written, else added last) or removed
    (`word` None), the rest byte for byte. INVALID `BAD_CAST` when the result does not read as the same file with that one key changed."""
    line = re.search(rf'^{re.escape(id)}[ \t]*=[ \t]*"[^"\n]*"([ \t]*#[^\n]*)?[ \t]*(\n|\Z)', text, re.MULTILINE)
    if word is None:
        new = text[: line.start()] + text[line.end() :] if line else text
    elif line:
        new = text[: line.start()] + f'{id} = "{word}"' + (line.group(1) or "") + line.group(2) + text[line.end() :]
    else:
        new = text + ("" if not text or text.endswith("\n") else "\n") + f'{id} = "{word}"\n'
    try:
        before, after = tomllib.loads(text), tomllib.loads(new)
    except tomllib.TOMLDecodeError as e:
        raise invalid("BAD_CAST", f"{CAST} ne se lit pas : {e}") from None
    expected = {k: v for k, v in before.items() if k != id}
    if word is not None:
        expected[id] = word
    if after != expected:
        raise invalid("BAD_CAST", f"{CAST} ne s'écrit pas sans toucher à autre chose : éditez-le à la main")
    return new


def _director(caller: Caller) -> None:
    if caller.kind != "director":
        raise refused("DIRECTOR", "seul le Directeur compose la distribution")


class Personas:
    def __init__(
        self,
        instance: Path | None,
        runtime: Path | None = None,
        *,
        names: Callable[[Iterable[str]], Mapping[str, str]] = lambda ids: {},
        has_file: Callable[[str], bool] = lambda id: True,
    ):
        """`runtime`: where the lock of the writes is; `names`: what a person reads of agents (`Assignments.agent_names`); `has_file`:
        whether an agent has a file, both given by the service."""
        self._root = instance
        self._home = runtime
        self._names = names
        self._has_file = has_file
        self._listed: tuple[tuple[int, int] | None, list[Path]] | None = None  # the files of `personas/`, listed again when it moved

    def of(self, agents: Mapping[str, Agent]) -> dict[str, Persona | None]:
        cast, _ = self._cast()
        found: dict[str, Persona | None] = {}
        for id, agent in agents.items():
            if id not in cast:
                found[id] = agent.persona
                continue
            try:
                found[id] = self._persona(cast[id])
            except DomainError:
                found[id] = None
        return found

    def miscast(self, agents: Collection[str]) -> Miscast:
        cast, why = self._cast()
        orphans = sorted({w for id, w in cast.items() if id not in agents})
        held = [w for id, w in cast.items() if id in agents]
        unknown: set[str] = set()
        for word in set(held):
            try:
                self._persona(word)
            except DomainError as e:
                if e.code == "NO_PERSONA":
                    unknown.add(word)
                else:
                    why = why or e.why
        return Miscast(
            orphans=orphans,
            unknown=sorted(unknown),
            doubles=sorted({w for w in held if held.count(w) > 1}),
            unreadable=why,
        )

    def list(self) -> _Views:
        """Every persona of the instance by its word, each with the agent that plays it (an agent with no file is not one)."""
        cast, _ = self._cast()
        holder = {w: id for id, w in cast.items() if self._has_file(id)}
        shown = self._names(set(holder.values())) if holder else {}
        found: _Views = []
        folder = self._root / FOLDER if self._root is not None else None
        for f in sorted(folder.glob("*.toml")) if folder is not None and folder.is_dir() else []:
            try:
                p = self._persona(f.stem)
            except DomainError:
                continue
            id = holder.get(p.word, "")
            found.append(
                PersonaView(
                    word=p.word, name=p.name, face=p.face or "", personality=p.personality or "", agent=id, agent_name=shown.get(id, "")
                )
            )
        return found

    def write(self, word: str, name: str, face: str, personality: str, caller: Caller) -> PersonaView:
        """The persona `word` written; with an empty `word`, a persona created, its word drawn from `name`. INVALID `BAD_PERSONA` for a
        file that would not read (name, face, personality), NOT_FOUND `NO_PERSONA` for a word with no file, DIRECTOR for a session."""
        _director(caller)
        root = self._writable()
        table = {"name": name.strip(), "face": face.strip(), "personality": personality.strip()}
        text = "".join(f"{k} = {json.dumps(v, ensure_ascii=False)}\n" for k, v in table.items() if v or k == "name")
        with self._locked():
            folder = root / FOLDER
            if word:
                self._persona(word)
            else:
                word = word_of(name, {f.stem for f in folder.glob("*.toml")} if folder.is_dir() else ())
            self._checked(word, text)
            folder.mkdir(exist_ok=True)
            self._replace(folder / f"{word}.toml", text)
        return self._view(word)

    def rename(self, word: str, to: str, caller: Caller) -> PersonaView:
        """One act: the file of `word` renamed `to` and the line of its agent rewritten. REFUSED `EXISTS` when `to` is taken (nothing is
        changed), INVALID `BAD_PERSONA` for a word that is not one, NOT_FOUND `NO_PERSONA` for an unknown `word`."""
        _director(caller)
        root = self._writable()
        if KIND.fullmatch(to) is None:
            raise invalid("BAD_PERSONA", f"le mot d'une persona est en minuscules (farrenc), pas {to!r}")
        with self._locked():
            self._persona(word)
            old, new = root / FOLDER / f"{word}.toml", root / FOLDER / f"{to}.toml"
            if to != word and new.exists():
                raise refused("EXISTS", f"{FOLDER}/{to}.toml existe déjà : choisissez un autre mot")
            if to != word:
                cast, why = self._cast()
                if why:
                    raise invalid("BAD_CAST", why)
                holders = [id for id, w in cast.items() if w == word]
                text = (root / CAST).read_text() if holders else ""
                for id in holders:
                    text = set_cast(text, id, to)
                self._replace(new, old.read_text())
                try:
                    if holders:
                        self._replace(root / CAST, text)
                except BaseException:
                    new.unlink(missing_ok=True)
                    raise
                old.unlink()
        return self._view(to)

    def drop(self, word: str, caller: Caller) -> None:
        """The file of `word` removed. REFUSED `HELD` while an agent plays it, naming the agent; NOT_FOUND `NO_PERSONA`."""
        _director(caller)
        root = self._writable()
        with self._locked():
            self._persona(word)
            if holder := self._holder(word):
                raise refused("HELD", f"{self._names([holder]).get(holder, holder)} joue cette persona : associez-lui-en une autre d'abord")
            (root / FOLDER / f"{word}.toml").unlink()

    def cast(self, agent: str, word: str | None, caller: Caller) -> None:
        """The line of `agent` in `cast.toml` set to `word`, or removed when it is empty. REFUSED `HELD` when another agent plays the persona
        (named), NOT_FOUND `NO_PERSONA` for a word with no file and `NO_FILE` for an agent with no file; only that key moves."""
        _director(caller)
        root = self._writable()
        if not self._has_file(agent):
            raise not_found("NO_FILE", f"agents/{agent}.toml n'existe pas : une persona ne se donne qu'à un agent qui a un fichier")
        with self._locked():
            if word:
                self._persona(word)
                if (holder := self._holder(word)) and holder != agent:
                    raise refused(
                        "HELD", f"{self._names([holder]).get(holder, holder)} joue déjà cette persona : une persona ne tient qu'un agent"
                    )
            path = root / CAST
            _, why = self._cast()
            if why:
                raise invalid("BAD_CAST", why)
            text = set_cast(path.read_text() if path.is_file() else "", agent, word or None)
            if path.is_file() or text:
                self._replace(path, text)

    def stamp(self) -> tuple[tuple[str, tuple[int, int] | None], ...]:
        if self._root is None:
            return ()
        folder = self._root / FOLDER
        seen = _stat(folder)
        if self._listed is None or self._listed[0] != seen:
            self._listed = (seen, sorted(folder.glob("*.toml")) if seen is not None else [])
        files = self._listed[1]
        return tuple((f.name if f.parent == folder else CAST, _stat(f)) for f in [self._root / CAST, folder, *files])

    def _writable(self) -> Path:
        if self._root is None:
            raise refused("NO_INSTANCE", "Debussy tourne sans instance : aucun dépôt où écrire")
        return self._root

    def _holder(self, word: str) -> str:
        """The agent with a file that plays `word`, or ''."""
        cast, _ = self._cast()
        return next((id for id, w in cast.items() if w == word and self._has_file(id)), "")

    def _view(self, word: str) -> PersonaView:
        return next(p for p in self.list() if p.word == word)

    def _checked(self, word: str, text: str) -> None:
        def bad(at: str, why: str) -> DomainError:
            return invalid("BAD_PERSONA", f"{FOLDER}/{word}.toml{at} : {why}")

        persona_of(word, tomllib.loads(text), bad)

    @contextmanager
    def _locked(self) -> Iterator[None]:
        """Two processes write these files (the gateway and a CLI): each read-modify-write is under a lock of the runtime, as the lockfile's."""
        home = self._home or self._writable() / "runtime"
        home.mkdir(parents=True, exist_ok=True)
        with (home / "cast.lock").open("w") as lock:
            fcntl.flock(lock, fcntl.LOCK_EX)
            yield

    @staticmethod
    def _replace(path: Path, text: str) -> None:
        tmp = path.with_name(path.name + ".tmp")
        tmp.write_text(text)
        os.replace(tmp, path)

    def _cast(self) -> tuple[dict[str, str], str]:
        """The lines of `cast.toml` (agent id to word), and why it does not read: an unreadable file casts nobody."""
        path = self._root / CAST if self._root is not None else None
        if path is None or not path.is_file():
            return {}, ""
        try:
            data = tomllib.loads(path.read_text())
            for id, word in data.items():
                if not isinstance(word, str) or KIND.fullmatch(word) is None:
                    raise invalid("BAD_CAST", f"{CAST}.{id} : le mot d'une persona est attendu, en minuscules (farrenc), pas {word!r}")
        except (tomllib.TOMLDecodeError, OSError) as e:
            return {}, f"{CAST} : {e}"
        except DomainError as e:
            return {}, e.why
        return data, ""

    def _persona(self, word: str) -> Persona:
        """The persona of the file `personas/<word>.toml`; NOT_FOUND (`NO_PERSONA`) when there is none, INVALID (`BAD_PERSONA`) when it does
        not read."""
        path = self._root / FOLDER / f"{word}.toml" if self._root is not None else None
        if path is None or KIND.fullmatch(word) is None or not path.is_file():
            raise not_found("NO_PERSONA", f"{FOLDER}/{word}.toml n'existe pas")
        where = f"{FOLDER}/{word}.toml"

        def bad(at: str, why: str) -> DomainError:
            return invalid("BAD_PERSONA", f"{where}{at} : {why}")

        try:
            return persona_of(word, tomllib.loads(path.read_text()), bad)
        except (tomllib.TOMLDecodeError, OSError) as e:
            raise bad("", str(e)) from None


def _stat(path: Path) -> tuple[int, int] | None:
    try:
        st = path.stat()
    except OSError:
        return None
    return st.st_mtime_ns, st.st_size
