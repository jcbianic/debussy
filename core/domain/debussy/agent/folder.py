"""folder: the instance's `agents/` folder, read once until it changes. The console reads the agents again and again (the page
Organisation, the names of the agents its other pages show), and each read named the files and parsed them all, some several times: the
folder now lists its files again only when its own mtime moved, and a file is parsed again only when its mtime or its size did. What
changed in the last seconds is read every time: a file system stamps coarsely, and an edit in the same tick as the read before must not
be missed.

    Folder(path, runtime, written)  over `agents/` (None: no instance) and the runtime, where its lock is
    .stems()                      the names of its `*.toml` files, sorted
    .read(stem, parse)            what `parse(path, text)` makes of `<stem>.toml` (None: no such file), its result or its error kept
    .write(stem, keys)            the one door that writes an agent's file: its `keys` set in one write (`identity.with_keys`), under the
                                  `flock` of `<runtime>/agents.lock`, read back by the grammar, then by a temporary file and a `replace`"""

from __future__ import annotations

import builtins
import contextlib
import contextvars
import fcntl
import os
import stat
import time
import tomllib
from collections.abc import Callable, Iterable, Iterator, Mapping, Sequence
from pathlib import Path
from typing import Any

from debussy.agent import identity
from debussy.agent.identity import AGENTS, template_of
from debussy.ids import Ids
from debussy.kernel.errors import DomainError, invalid, not_found
from debussy.library import Line

type Value = str | Sequence[str] | None

RACY_NS = 2_000_000_000  # what changed less than this ago is read again: the file system's tick is coarser than its stamp


class Folder:
    def __init__(self, path: Path | None, runtime: Path | None = None, written: Callable[[Path], Path] = lambda path: path):
        self._path = path
        self._written = written  # where a write goes: the draft's copy of `path` (the same folder when there is no draft)
        self._runtime = runtime
        self._stems: tuple[int, list[str]] | None = None
        self._read: dict[tuple[str, Callable[[Path, str], Any]], tuple[tuple[int, int], Any, BaseException | None]] = {}

    def stems(self) -> list[str]:
        """The names of the folder's `*.toml` files, sorted; listed again when the folder's mtime moved (a file added, removed, renamed)."""
        if self._path is None:
            return []
        try:
            at = self._path.stat().st_mtime_ns
        except OSError:
            self._stems = None
            return []
        if self._stems is not None and self._stems[0] == at:
            return list(self._stems[1])
        stems = sorted(f.stem for f in self._path.glob("*.toml"))
        self._stems = (at, stems) if _settled(at) else None
        return list(stems)

    def read[T](self, stem: str, parse: Callable[[Path, str], T]) -> T | None:
        """What `parse` makes of `<stem>.toml`, given its path and its text; None when there is no such file. Its result, or the error
        it raised, is kept while the file's mtime and size stay; an error kept is raised again, its traceback dropped."""
        if self._path is None:
            return None
        path = self._path / f"{stem}.toml"
        try:
            st = path.stat()
        except OSError:
            st = None
        if st is None or not stat.S_ISREG(st.st_mode):
            self._forget(stem)
            return None
        seen, key = (st.st_mtime_ns, st.st_size), (stem, parse)
        kept = self._read.get(key)
        if kept is None or kept[0] != seen:
            try:
                kept = (seen, parse(path, path.read_text()), None)
            except FileNotFoundError:
                self._forget(stem)
                return None
            except Exception as e:
                kept = (seen, None, e)
            if _settled(st.st_mtime_ns):
                self._read[key] = kept
            else:
                self._read.pop(key, None)
        if kept[2] is not None:
            raise kept[2].with_traceback(None)
        result: T = kept[1]
        return result

    def write(self, stem: str, keys: Mapping[str, Value | Callable[[str], Value]]) -> None:
        """Sets `keys` in `<stem>.toml` in one write, under the agents' lock (two processes write these files: the gateway and a CLI, and
        two writers lose no key). The text is read, changed (`identity.with_keys`) and read back by `identity.parse` before anything is
        written: a file the grammar refuses never reaches the disk (INVALID `BAD_AGENT`). It is written to `.<stem>.toml.tmp` of the same
        folder, removed when anything fails, then replaced; the file is read again at once. NOT_FOUND (`NO_FILE`) when there is none.
        A value may be a function of the text read under the lock (`skills_of(text)` completed): a change of what the file holds is
        then made on what it holds now, not on what it held when the caller looked."""
        if self._path is None or self._runtime is None:
            raise not_found("NO_FILE", f"agents/{stem}.toml n'existe pas")
        self._runtime.mkdir(parents=True, exist_ok=True)
        path = self._written(self._path) / f"{stem}.toml"
        with (self._runtime / "agents.lock").open("w") as lock:
            fcntl.flock(lock, fcntl.LOCK_EX)
            try:
                text = path.read_text()
            except FileNotFoundError:
                raise not_found(
                    "NO_FILE", f"agents/{stem}.toml n'existe pas : tirez d'abord le template de l'agent, ou écrivez son fichier"
                ) from None
            new = identity.with_keys(text, {k: v(text) if callable(v) else v for k, v in keys.items()})
            try:
                identity.parse(stem, tomllib.loads(new), str(path))
            except tomllib.TOMLDecodeError as e:
                raise invalid("BAD_AGENT", f"{path} : {e}") from None
            tmp = path.with_name(f".{stem}.toml.tmp")
            try:
                tmp.write_text(new)
                os.replace(tmp, path)
            except BaseException:
                tmp.unlink(missing_ok=True)
                raise
            self._forget(stem)
            self._stems = None

    def _forget(self, stem: str) -> None:
        for key in [k for k in self._read if k[0] == stem]:
            del self._read[key]


def _settled(mtime_ns: int) -> bool:
    """Whether a stamp is old enough to trust: nothing written since can share its tick."""
    return time.time_ns() - mtime_ns > RACY_NS


class Referents:
    """To which agent a word refers (ADR 0076, D10), on the files of the instance's `agents/`, the registry and the words of the templates.
    `Templates` builds it on its own ports and holds it as `.referents`: what resolves is what that `Templates` reads.

        Referents(agents, folder, ids, templates, lines)   `templates`: the words of the package's templates; `lines`: the `[[agent]]` lines of `library.toml`
        .issue()                      a new id, emitted, drawn again while a file or a template word has it
        .adopted(stem) / .refusal(stem)   whether the file `stem` is an agent / why it is none
        .agents()                     the files that are agents
        .origins() / .reading()       each agent file and the template it comes from / one read of them
        .makers(word) / .one(word)    the agents that come from a template word / the only one
        .resolve(ref)                 the agent a reference names
        .words()                      the words the agents pulled from a source answer to"""

    def __init__(
        self,
        agents: Path | None,
        folder: Folder,
        ids: Ids,
        templates: Callable[[], Sequence[str]],
        lines: Callable[[], Iterable[Line]],
    ):
        self._agents, self._folder, self._ids, self._templates, self._lines = agents, folder, ids, templates, lines
        self._emitted: set[str] = set()  # the ids known emitted: the registry never forgets one, so they are asked once
        self._one_read: contextvars.ContextVar[list[dict[str, str | None]] | None] = contextvars.ContextVar(
            f"origins-{id(self)}", default=None
        )  # `reading`

    def issue(self) -> str:
        """A new id for an agent, emitted (ADR 0076) and in the registry from now: drawn again while it is a file of the instance's
        `agents/` or a word of a template."""
        files = {f.stem for f in self._agents.glob("*.toml")} if self._agents is not None and self._agents.is_dir() else set()
        return self._ids.emit("agent", avoid={*files, *self._templates()})

    def adopted(self, stem: str) -> bool:
        """Whether the file `stem` is an agent: an id the registry holds, or a file at the form of an emitted id, adopted now.
        A word is not. One admitted is kept: the console asks it of every file at every read."""
        if stem in self._emitted:
            return True
        carried = self._agents is not None and (self._agents / f"{stem}.toml").is_file()
        # a word typed (`answers`) that no file carries is only looked up: asking never writes the registry
        if admitted := self._ids.admits(stem, "agent") if carried else self._ids.known(stem, "agent"):
            self._emitted.add(stem)
        return admitted

    def refusal(self, stem: str) -> str:
        """Why the file `stem` is no agent (empty when it is one)."""
        if self.adopted(stem):
            return ""
        return (
            f"{AGENTS}/{stem}.toml : Debussy n'a pas émis cet id : l'id d'un agent est émis à sa "
            "création (par son nom, ou en tirant un template) ; un fichier au format d'un id émis est adopté, un mot ne l'est pas"
        )

    def resolve(self, ref: str, origins: Mapping[str, str | None] | None = None) -> str:
        """The agent a reference names (ADR 0076): an id the registry emitted is that agent; a template's word is the agent that comes from
        it, or, when none does, itself (the generic agent served under that word). INVALID when two agents come from the word, and for a
        reference that is neither. `origins`: the files' (`_origins`), read once by a caller that resolves many references, else now."""
        if self.adopted(ref):
            return ref
        if (one := self.one(ref, origins)) is not None:
            return one
        if ref in self._templates():
            return ref
        raise invalid(
            "BAD_AGENT", f"{ref!r} n'est ni l'id d'un agent ni le mot d'un template : un agent se désigne par son id (`debussy agent list`)"
        )

    def words(self) -> builtins.list[str]:
        """The words the agents pulled from a source answer to."""
        return sorted({w for w in self.origins().values() if w})

    def agents(self) -> builtins.list[str]:
        """The files of the instance's `agents/` that are agents (`adopted`), by name."""
        return [stem for stem in self._folder.stems() if self.adopted(stem)]

    @contextlib.contextmanager
    def reading(self) -> Iterator[None]:
        """One read (`Assignments.naming`, which opens it once): the files' origins are read at its first ask and not again until it ends;
        a file changed during it is seen at the next."""
        token = self._one_read.set([])
        try:
            yield
        finally:
            self._one_read.reset(token)

    def origins(self) -> dict[str, str | None]:
        """Each agent file of the instance and the template it comes from: its `template` line, else, for an agent pulled from a
        source, the word of the file it was pulled from (`agents/<word>.toml`); None for one that comes from none (or that does not read).
        Inside `_reading`, as its first ask found them."""
        held = self._one_read.get()
        if held:
            return held[0]
        found = self._origins_now()
        if held is not None:
            held.append(found)
        return found

    def _origins_now(self) -> dict[str, str | None]:
        pulled = {p.name: Path(p.path).stem for p in self._lines() if not p.own}
        found = {}
        for stem in self.agents():
            try:
                word = self._folder.read(stem, _origin)
            except DomainError, tomllib.TOMLDecodeError:
                word = None
            found[stem] = word or pulled.get(stem)
        return found

    def makers(self, word: str, origins: Mapping[str, str | None] | None = None) -> builtins.list[str]:
        """The agents of the instance that come from the template `word`, by id (`origins`: the files' as read, else read now)."""
        return [id for id, w in (self.origins() if origins is None else origins).items() if w == word]

    def one(self, word: str, origins: Mapping[str, str | None] | None = None) -> str | None:
        """The agent that comes from the template `word` (None: none does); INVALID when two do, saying to name one by its id."""
        made = self.makers(word, origins)
        if len(made) > 1:
            raise invalid(
                "BAD_AGENT",
                f"{len(made)} agents viennent du template {word!r} ({', '.join(made)}) : nommez l'un des deux par son id, pas par le mot du template",
            )
        return made[0] if made else None


def _origin(path: Path, text: str) -> str | None:
    """The template a file says it comes from (`identity.template_of`)."""
    return template_of(tomllib.loads(text), path.stem)
