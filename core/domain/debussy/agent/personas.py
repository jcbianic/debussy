"""personas: who plays each agent of the instance, read (ADR 0096). A persona is a file of the instance, `personas/<word>.toml`, whose
identity is its word (never an emitted id, ADR 0076); `cast.toml`, at the root of the instance beside `library.toml`, says which agent each
plays, a line `<agent id> = "<word>"` and nothing else. This is the only writer of both: the Director's verbs below, one
key of `cast.toml` at a time, and never an agent's file; of the lockfile it writes the lines `[[persona]]` of what the Director pulls.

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
    ._put(agent, word, caller)      the one line of an agent set, or removed with an empty word; HELD when another agent plays the persona
    .migrate(caller)                  the former block `[persona]` of each agent moved to a persona, a line and the agent's first level, in that
                                      order, so that a run that stopped resumes without a double; nothing to do, nothing opened for writing
    .offered(); .pull(words, caller, version=); .updates(); .replace(word, caller); .keep(word, caller)
                                      the kind `persona` of the library (ADR 0093): what the sources offer, with the name and the personality read
                                      before the pull; a persona pulled with its avatar, at the same version, its lines `[[persona]]` and
                                      `[[avatar]]` written and `cast.toml` never opened (EXISTS, MOVED, BAD_PERSONA when the face is not an avatar
                                      the same source offers); the ones that moved in their source, replaced (the file written over, the line
                                      moved) or kept (the line moved): the cast stays as it is
    .stamp()                          when `cast.toml`, `personas/` and each of its files last changed: a `stat` each, nothing opened"""

from __future__ import annotations

import contextvars
import fcntl
import json
import os
import re
import tomllib
import unicodedata
from collections.abc import Callable, Collection, Iterable, Iterator, Mapping
from contextlib import contextmanager
from dataclasses import replace
from pathlib import Path
from typing import Any

from debussy.agent import avatars
from debussy.agent.identity import Agent, Persona, persona_of, without_persona
from debussy.agent.views import Migrated, Miscast, PersonaView
from debussy.kernel.caller import DIRECTOR, KIND, Caller, is_director
from debussy.kernel.draft import Draft, Gestures
from debussy.kernel.errors import DomainError, invalid, not_found, refused
from debussy.library import FILE, SHORT, Declared, Line, Offer, Upstream

CAST = "cast.toml"  # at the root of the instance
FOLDER = "personas"  # in the instance: one file each, `<word>.toml`


LIMIT = 64 * 1024  # a persona's file in a source: a name, a face, a text
WORD_MAX = 32
_Done = list[Migrated]
_Views = list[PersonaView]  # `list` is a verb of `Personas`: the types are named here
_Lines = list[Line]
_Words = list[str]
_Faces = dict[
    str, tuple[Offer, bytes | None]
]  # the avatars to write: name -> (what the source offers, image; None: the instance has the file)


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


def _file(name: str, face: str, personality: str) -> str:
    """The text of a persona's file: the name, and the face and the personality when there are."""
    table = {"name": name.strip(), "face": face.strip(), "personality": personality.strip()}
    return "".join(f"{k} = {json.dumps(v, ensure_ascii=False)}\n" for k, v in table.items() if v or k == "name")


def checked(word: str) -> str:
    """`word` as a persona's word; INVALID (`BAD_PERSONA`) otherwise."""
    if KIND.fullmatch(word) is None:
        raise invalid("BAD_PERSONA", f"le mot d'une persona est en minuscules (farrenc), pas {word!r}")
    return word


def declared(up: Upstream) -> Declared:
    """The kind `persona` declared on `up`: what a source offers of it is counted there, whoever asks."""
    return up.declare(
        "persona",
        check=checked,
        only="seul le Directeur tire une persona dans l'instance (ADR 0096)",
        files=(FOLDER, KIND),
        looks_for="persona (personas/)",
        limit=LIMIT,
    )


def _director(caller: Caller) -> None:
    if not is_director(caller):
        raise refused("DIRECTOR", "seul le Directeur compose la distribution")


class Personas:
    def __init__(
        self,
        instance: Path | None,
        runtime: Path | None = None,
        *,
        names: Callable[[Iterable[str]], Mapping[str, str]] = lambda ids: {},
        has_file: Callable[[str], bool] = lambda id: True,
        fetch: Callable[[str, Path], None] | None = None,
        refresh: Callable[[Path], None] | None = None,
        upstream: Upstream | None = None,
        draft: Draft | None = None,
    ):
        """`draft`: where the verbs write (ADR 0063, D3), the instance's folder itself when none; `runtime`: where the lock of the writes is; `names`: what a person reads of agents (`Assignments.agent_names`); `has_file`:
        whether an agent has a file, both given by the service; `upstream`: the instance's, shared by every kind (on its own, one over the
        lockfile of `instance`)."""
        shared = upstream or Upstream(
            instance / FILE if instance is not None else None, (runtime or Path("runtime")) / "library", fetch=fetch, refresh=refresh
        )
        self._up = declared(shared)
        self._avatars = avatars.declared(shared)  # a persona pulled brings its avatar, at the same version
        self._root = instance
        self._w = Gestures(draft, instance)
        self._drafting: contextvars.ContextVar[bool] = contextvars.ContextVar(
            f"drafting-{id(self)}", default=False
        )  # inside a write: read what the draft holds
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
        folder = self._base() / FOLDER if self._root is not None else None
        pulled = {p.name: p for p in self._lines()}
        for f in sorted(folder.glob("*.toml")) if folder is not None and folder.is_dir() else []:
            try:
                p = self._persona(f.stem)
            except DomainError:
                continue
            id, line = holder.get(p.word, ""), pulled.get(p.word)
            found.append(
                PersonaView(
                    word=p.word,
                    name=p.name,
                    face=p.face or "",
                    personality=p.personality or "",
                    agent=id,
                    agent_name=shown.get(id, ""),
                    state="pulled" if line else "own",
                    source=line.source if line else "",
                    version=line.version[:SHORT] if line else "",
                    update=self._up.moved(line) if line else "",
                )
            )
        return found

    def write(self, word: str, name: str, face: str, personality: str, caller: Caller) -> PersonaView:
        """The persona `word` written; with an empty `word`, a persona created, its word drawn from `name`. INVALID `BAD_PERSONA` for a
        file that would not read (name, face, personality), NOT_FOUND `NO_PERSONA` for a word with no file, DIRECTOR for a session."""
        _director(caller)
        root = self._writable()
        text = _file(name, face, personality)
        with self._w.gesture(f"persona write {word or name}", caller) as touched, self._locked():
            folder = root / FOLDER
            if word:
                self._persona(word)
            else:
                word = word_of(name, {f.stem for f in folder.glob("*.toml")} if folder.is_dir() else ())
            self._checked(word, text)
            folder.mkdir(exist_ok=True)
            self._replace(folder / f"{word}.toml", text)
            touched(f"{FOLDER}/{word}.toml")
        return self._view(word)

    def rename(self, word: str, to: str, caller: Caller) -> PersonaView:
        """One act: the file of `word` renamed `to` and the line of its agent rewritten. REFUSED `EXISTS` when `to` is taken (nothing is
        changed), INVALID `BAD_PERSONA` for a word that is not one, NOT_FOUND `NO_PERSONA` for an unknown `word`."""
        _director(caller)
        root = self._writable()
        if KIND.fullmatch(to) is None:
            raise invalid("BAD_PERSONA", f"le mot d'une persona est en minuscules (farrenc), pas {to!r}")
        with self._w.gesture(f"persona rename {word}", caller) as touched, self._locked():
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
                touched(f"{FOLDER}/{word}.toml")
                touched(f"{FOLDER}/{to}.toml")
                if holders:
                    touched(CAST)
                self._edit(lambda lines: [replace(p, name=to) if p.name == word else p for p in lines])
        return self._view(to)

    def drop(self, word: str, caller: Caller) -> None:
        """The file of `word` removed. REFUSED `HELD` while an agent plays it, naming the agent; NOT_FOUND `NO_PERSONA`."""
        _director(caller)
        root = self._writable()
        with self._w.gesture(f"persona drop {word}", caller) as touched, self._locked():
            self._persona(word)
            if holder := self._holder(word):
                raise refused("HELD", f"{self._names([holder]).get(holder, holder)} joue cette persona : associez-lui-en une autre d'abord")
            (root / FOLDER / f"{word}.toml").unlink()
            touched(f"{FOLDER}/{word}.toml")
            self._edit(lambda lines: [p for p in lines if p.name != word])

    # ------------------------------------------------------------------------------------------------------------------ the library

    def offered(self) -> _Views:
        """Each persona a plugged source offers, by word, with its name, face and personality read in the copy (what the Director reads
        before a pull: the personality enters an agent's instructions); `pulled` (with its version and `update`) or `own` when the instance has one of that word."""
        here = {p.word: p for p in self.list()}
        found: _Views = []
        for word, o in self._offered().items():
            ref = o.source
            try:
                p = persona_of(word, tomllib.loads(o.file.read_text()), self._bad(word))
            except DomainError, tomllib.TOMLDecodeError, OSError:
                continue  # a pull would refuse it
            mine = here.get(word)
            found.append(
                PersonaView(
                    word=word,
                    name=p.name,
                    face=p.face or "",
                    personality=p.personality or "",
                    state=mine.state if mine else "offered",
                    source=ref,
                    version=mine.version if mine else "",
                    update=mine.update if mine else "",
                )
            )
        return found

    def pull(self, words: _Words, caller: Caller, version: str = "") -> _Words:
        """Each persona of `words` written at `personas/<word>.toml` as its source holds it, with the avatar its face names (kept when the
        instance has the file), and the lines `[[persona]]` and `[[avatar]]`, at one version; `cast.toml` is not opened. NOT_FOUND
        (`NO_PERSONA`) for a word no source offers, INVALID (`BAD_PERSONA`) for a file that does not read or whose face is not an avatar the same
        source offers, REFUSED `EXISTS` for a word the instance has, REFUSED `MOVED` when `version` (the one shown) is no longer the source's.
        Every check comes before the first write."""
        self._up.director(caller)
        self._up.writable()
        root = self._writable()
        offered = self._offered()
        if unknown := [w for w in words if w not in offered]:
            raise not_found(
                "NO_PERSONA", f"{', '.join(unknown)} : aucune persona de ce nom ; offertes : {', '.join(sorted(offered)) or 'aucune'}"
            )
        wanted = list(dict.fromkeys(words))
        for w in wanted:
            if (root / FOLDER / f"{w}.toml").exists():
                raise refused("EXISTS", f"{FOLDER}/{w}.toml existe déjà dans le dépôt de l'instance : une persona tirée n'écrase rien")
        files: dict[str, bytes] = {}
        faces: _Faces = {}
        lines: _Lines = []
        for w in wanted:
            o = offered[w]
            ref = o.source
            at, data = self._up.read(o)
            if version and not at.startswith(version):
                raise refused(
                    "MOVED",
                    f"{ref} est passée de {version} à {at[:SHORT]} depuis l'écran : ce qui a été montré n'est plus ce que la source tient, rien n'est tiré",
                )
            files[w] = data
            lines.append(Line(w, ref, o.path, at))
            if face := self._face(ref, w, data):
                faces.setdefault(face.name, (face, self._image(face)))
        with self._w.gesture(f"persona pull {', '.join(wanted)}", caller):
            with self._locked():
                written = self._write_all(files, faces)
            at_of = {p.source: p.version for p in lines}
            new = [Line(n, o.source, o.path, at_of[o.source]) for n, (o, _) in faces.items() if n in written]
            self._up.record(*lines)
            if new:
                self._avatars.record(*new)
        return wanted

    def updates(self) -> _Views:
        return [v for v in self.list() if v.update]

    def upstream(self, word: str) -> str:
        """The file of `word` as its source holds it (to set beside the instance's); the first source that offers it when it is not pulled."""
        line = next((p for p in self._lines() if p.name == word), None)
        if line is not None:
            return self._up.read(line)[1].decode(errors="replace")
        missing = not_found("NO_PERSONA", f"{word} : aucune source n'offre cette persona")
        return self._up.take(word, None, lambda _: missing)[2].decode(errors="replace")

    def replace(self, word: str, caller: Caller) -> str:
        """The file of `word` written over by its source's, the avatar its new face names pulled at that version when the instance lacks it,
        and the line moved. REFUSED `CURRENT` when the source holds no other file, NOT_FOUND `NO_PERSONA` for a word not pulled. The cast is
        not read."""
        faces: list[Offer] = []  # the avatar written with the file, to say in its own line

        def write(line: Line, data: bytes) -> None:
            face = self._face(line.source, word, data)
            image = self._image(face) if face else None
            with self._w.gesture(f"persona replace {word}", caller) as touched, self._locked():
                self._replace(self._writable() / FOLDER / f"{word}.toml", data.decode())
                touched(f"{FOLDER}/{word}.toml")
                if face and self._write_all({}, {face.name: (face, image)} if image is not None else {}):
                    faces.append(face)

        with self._w.gesture(f"persona replace {word}", caller):  # the file, its avatar and the lines are one gesture
            version = self._up.renew(word, caller, write).version
            if faces:
                self._avatars.record(*(Line(face.name, face.source, face.path, version) for face in faces))
        return word

    def keep(self, word: str, caller: Caller) -> str:
        """The line of `word` moved to its source's version and the file left as it is: the version the Director last saw."""
        self._up.renew(word, caller)
        return word

    def _lines(self) -> _Lines:
        try:
            return self._up.lines()
        except DomainError:
            return []  # a lockfile that does not read says so elsewhere; the personas are shown all the same

    def _edit(self, change: Callable[[_Lines], _Lines]) -> None:
        """The lines `[[persona]]` changed, when there are some to change (a file with none is not written)."""
        if self._lines():
            self._up.edit(lambda refs, now: (refs, change(now)))

    def _bad(self, word: str) -> Callable[[str, str], DomainError]:
        return lambda at, why: invalid("BAD_PERSONA", f"{FOLDER}/{word}.toml{at} : {why}")

    def _face(self, ref: str, word: str, data: bytes) -> Offer | None:
        """The avatar the persona file `data` cites as its face (None when it has none); INVALID (`BAD_PERSONA`) when the file does not
        read, or when the face is not an `avatars/<name>` that the same source `ref` offers, or is no raster image."""
        bad = self._bad(word)
        try:
            p = persona_of(word, tomllib.loads(data.decode()), bad)
        except (tomllib.TOMLDecodeError, UnicodeDecodeError) as e:
            raise bad("", str(e)) from None
        if not p.face:
            return None
        found = None
        if p.face.startswith(f"{avatars.FOLDER}/"):
            found = next((o for o in self._avatars.offered(source=ref) if o.path == p.face or o.path.endswith(f"/{p.face}")), None)
        if found is None:
            raise bad(".face", f"une persona tirée cite un avatar de la même source ({avatars.FOLDER}/…), que {ref} n'offre pas")
        if not found.name.lower().endswith(avatars.SUFFIXES):
            raise invalid(
                "BAD_AVATAR", f"{found.name} : un avatar est une image {', '.join(avatars.SUFFIXES)} (un .svg peut porter du script)"
            )
        return found

    def _image(self, face: Offer) -> bytes | None:
        """The image of the avatar `face` at the source's version, None when the instance has the file (it is kept as it is)."""
        if (self._writable() / avatars.FOLDER / face.name).exists():
            return None
        return self._avatars.read(face)[1]

    def _write_all(self, files: dict[str, bytes], faces: _Faces) -> set[str]:
        """The persona files and the avatars written (an image of None is kept); the avatars written. The caller holds the lock."""
        root = self._writable()
        with self._w.gesture("persona write", DIRECTOR) as touched:  # joins the verb's gesture
            if files:
                (root / FOLDER).mkdir(exist_ok=True)
            for w, data in files.items():
                self._replace(root / FOLDER / f"{w}.toml", data.decode())
                touched(f"{FOLDER}/{w}.toml")
            written: set[str] = set()
            for name, (_, image) in faces.items():
                if image is not None:
                    (root / avatars.FOLDER).mkdir(exist_ok=True)
                    (root / avatars.FOLDER / name).write_bytes(image)
                    touched(f"{avatars.FOLDER}/{name}")
                    written.add(name)
        return written

    def _offered(self) -> dict[str, Offer]:
        """Each word a plugged source offers and what offers it, the first plugged winning."""
        return {o.file.stem: o for o in self._up.offered(first=True)}

    def _put(self, agent: str, word: str | None, caller: Caller) -> None:
        """The line of `agent` in `cast.toml` set to `word`, or removed when it is empty. REFUSED `HELD` when another agent plays the persona
        (named), NOT_FOUND `NO_PERSONA` for a word with no file and `NO_FILE` for an agent with no file; only that key moves."""
        _director(caller)
        root = self._writable()
        if not self._has_file(agent):
            raise not_found("NO_FILE", f"agents/{agent}.toml n'existe pas : une persona ne se donne qu'à un agent qui a un fichier")
        with self._w.gesture(f"persona cast {agent}", caller) as touched, self._locked():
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
                touched(CAST)

    def migrate(self, caller: Caller) -> _Done:
        """The agents that still carry the former `[persona]`, each moved to the distribution (ADR 0096): the persona file (its word drawn from
        the name, `-2` on a double; a file of that word with the same content that no agent plays is taken again), its line, then the agent's
        file without the block, `title` and `description` raised. An agent that cannot be (an inline table, no name, a face or a file that does not
        read) is reported `manual: <why>` and nothing of it is touched. DIRECTOR for a session; an agent with no block is not reported."""
        _director(caller)
        root = self._writable()
        found: _Done = []
        with self._w.gesture("persona migrate", caller) as touched, self._in_draft():
            for path in sorted((root / "agents").glob("*.toml")):
                try:
                    data = tomllib.loads(path.read_text())
                except tomllib.TOMLDecodeError, OSError:
                    continue
                if "persona" not in data:
                    continue
                found.append(self._migrated(path, data, caller))
                touched(f"agents/{path.name}")
        return found

    def _migrated(self, path: Path, data: dict[str, Any], caller: Caller) -> Migrated:
        id, block = path.stem, data["persona"]
        name = (block.get("name") or "").strip() if isinstance(block, dict) else ""
        shown = name or self._names([id]).get(id, "")

        def manual(why: str) -> Migrated:
            return Migrated(agent=id, name=shown, word="", did=f"manual: {why}")

        try:
            new = without_persona(path.read_text())
        except DomainError as e:
            return manual(e.why)
        cast, why = self._cast()
        if why:
            return manual(why)
        word, did = "", "agent"
        if id in cast:
            word = cast[id]
        elif any(block.get(k) for k in ("name", "face", "personality")):
            if not name:
                return manual("la persona n'a pas de nom : donnez-lui en un, puis migrez-la à la main")
            text = _file(name, str(block.get("face") or ""), str(block.get("personality") or ""))
            try:
                self._checked("x", text)
            except DomainError as e:
                return manual(e.why)
            with self._locked():
                word, did = self._place(name, text)
            self._put(id, word, caller)
        self._replace(path, new)
        return Migrated(agent=id, name=shown, word=word, did=did)

    def _place(self, name: str, text: str) -> tuple[str, str]:
        """The file of a persona written under a word drawn from `name`, or the file of that word taken again when it holds the same text and
        no agent plays it (a run that stopped): its word and `persona` or `cast`. The caller holds the lock."""
        folder = self._writable() / FOLDER
        held = set(self._cast()[0].values())
        taken: set[str] = set()
        while True:
            word = word_of(name, taken)
            file = folder / f"{word}.toml"
            if not file.exists():
                folder.mkdir(exist_ok=True)
                self._replace(file, text)
                with self._w.gesture("persona write", DIRECTOR) as touched:  # joins the verb's gesture
                    touched(f"{FOLDER}/{word}.toml")
                return word, "persona"
            if file.read_text() == text and word not in held:
                return word, "cast"
            taken.add(word)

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
        return self._w.at(self._root)

    def _holder(self, word: str) -> str:
        """The agent with a file that plays `word`, or ''."""
        cast, _ = self._cast()
        return next((id for id, w in cast.items() if w == word and self._has_file(id)), "")

    def _view(self, word: str) -> PersonaView:
        with self._in_draft():  # what a verb just wrote is in the draft until it is published
            return next(p for p in self.list() if p.word == word)

    def _base(self) -> Path:
        """The folder the personas are read in: the instance's, and the draft's inside a write (it reads what it is about to change)."""
        assert self._root is not None
        return self._w.at(self._root) if self._drafting.get() else self._root

    @contextmanager
    def _in_draft(self) -> Iterator[None]:
        token = self._drafting.set(True)
        try:
            yield
        finally:
            self._drafting.reset(token)

    def _checked(self, word: str, text: str) -> None:
        def bad(at: str, why: str) -> DomainError:
            return invalid("BAD_PERSONA", f"{FOLDER}/{word}.toml{at} : {why}")

        persona_of(word, tomllib.loads(text), bad)

    @contextmanager
    def _locked(self) -> Iterator[None]:
        """Two processes write these files (the gateway and a CLI): each read-modify-write is under a lock of the runtime, as the lockfile's."""
        home = self._home or self._writable() / "runtime"
        home.mkdir(parents=True, exist_ok=True)
        with (home / "cast.lock").open("w") as lock, self._in_draft():
            fcntl.flock(lock, fcntl.LOCK_EX)
            yield

    @staticmethod
    def _replace(path: Path, text: str) -> None:
        tmp = path.with_name(path.name + ".tmp")
        tmp.write_text(text)
        os.replace(tmp, path)

    def _cast(self) -> tuple[dict[str, str], str]:
        """The lines of `cast.toml` (agent id to word), and why it does not read: an unreadable file casts nobody."""
        path = self._base() / CAST if self._root is not None else None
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
        path = self._base() / FOLDER / f"{word}.toml" if self._root is not None else None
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
