"""edits: `Edits`, the one writing of an agent's file by the Director: what can be refused beforehand is, then each part is refused or
written in its order inside one gesture of the draft (a refusal stops the parts after it). Private to the brick.

    Edits(agents, folder, gestures, declarations, harnesses, connections, mcp, hooks, skills, upstream)   over the instance's `agents/` folder
    .write(id, req, caller)       the parts `req` gives written in the agent's file, and the persona that plays it (`Written`): `Assignments.edit`
    .instructions(id)             the instructions its file holds, the fingerprint they are written under and where its commit stands

It writes nothing in the ledger and never holds its lock. The text it changes is the one the draft holds, which the Director is editing."""

from __future__ import annotations

import hashlib
import tomllib
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Literal

from debussy.agent import identity
from debussy.agent.connections import Connections
from debussy.agent.connectors import Connectors
from debussy.agent.declarations import Declarations
from debussy.agent.folder import Folder
from debussy.agent.harnesses import Harnesses
from debussy.agent.hooks import Hooks
from debussy.agent.identity import AGENTS
from debussy.agent.installed import Installed
from debussy.agent.views import AgentEdit, AgentKey, Commit, Instructions
from debussy.kernel.caller import Caller, is_director
from debussy.kernel.draft import Gestures, Touched
from debussy.kernel.errors import DomainError, invalid, not_found, refused
from debussy.library import Upstream


@dataclass(frozen=True)
class Written:
    """What an edit did, as `AgentEdited` says it: what a switch of harness dropped, the instructions as the file holds them now (None: not
    asked), the skills it installs now (None: not asked), and why each skill just installed cannot be called."""

    dropped: list[AgentKey]
    instructions: Instructions | None
    skills: list[str] | None
    uncallable: dict[str, Literal["no_tool", "human_only"]]


class Edits:
    def __init__(
        self,
        agents: Path | None,
        folder: Folder,
        gestures: Gestures,
        declarations: Declarations,
        harnesses: Harnesses,
        connections: Connections,
        mcp: Connectors,
        hooks: Hooks,
        skills: Installed,
        upstream: Upstream,
    ):
        """`folder`: the one door that writes an agent's file; `gestures`: the draft it is written in; `harnesses`: what a switch drops and refuses;
        `mcp`, `hooks`: the names a file may give; `connections`: what the agent would lose by a strict key; `skills`: those it installs; `upstream`:
        the cast, which says who plays it."""
        self._agents, self._folder, self._w = agents, folder, gestures
        self._declarations, self._harnesses, self._connections = declarations, harnesses, connections
        self._mcp, self._hooks, self._skills, self._upstream = mcp, hooks, skills, upstream

    def write(self, id: str, req: AgentEdit, caller: Caller) -> Written:
        """The Director changes the agent `id`, a field of `req` left out untouched: the one write verb of an agent. Refused before anything
        is written: DIRECTOR for anyone else, NOT_FOUND (`NO_FILE`) for an agent with no file, REFUSED (`CHANGED`) for instructions whose
        `fingerprint` no longer names the file, and the refusals of the harness (`Harnesses.switch`). Then each part is written in this order,
        each refused before it writes (a refusal stops the parts after it): its instructions (`_write_instructions`), its harness, model,
        effort, title and description (`Folder.write`, one key each, the rest of the file as it was: INVALID `BAD_AGENT` when it cannot be
        done so), its MCP servers (`_mcp_key`: `connect`, `disconnect`, `strict`, `account`; the key `mcp` alone, in the same write), the skills it installs and uninstalls (`Installed.install`, `uninstall`: NOT_FOUND `NO_SKILL`, `NOT_INSTALLED`), and the
        persona that plays it (`Upstream.personas.cast`: one line of `cast.toml`, HELD, NO_PERSONA). No version is made but by the instructions:
        the next assignment is born of the new one, one under way keeps its own. Files are written with the lock released."""
        if not is_director(caller):
            raise refused("DIRECTOR", "seul le Directeur modifie un agent")
        path, raw = self._kept_file(id)
        sets = req.model_fields_set
        if req.instructions is not None and hashlib.sha256(raw).hexdigest() != req.fingerprint:
            raise refused("CHANGED", f"{AGENTS}/{id}.toml a changé depuis que vous l'avez ouvert : rien n'a été écrit")
        try:  # a read of its own: a file that does not read is refused just below, after the refusals of the harness
            mine = self._folder.read(id, lambda p, text: identity.parse(id, tomllib.loads(text), str(p)))
        except DomainError, tomllib.TOMLDecodeError:
            mine = None
        keys, dropped = self._harnesses.switch(id, mine, req)
        self._harnesses.refuse_plugins(id, self._declarations.read(id), req)
        keys.update({k: getattr(req, k) for k in ("title", "description") if k in sets})
        keys.update(self._mcp_key(id, raw, req))
        keys.update(self._hooks_key(id, raw, req))
        instructions = None
        skills, uncallable = None, {}
        with self._w.gesture(req.message.strip() or f"agent edit {id}", caller) as touched:
            if req.instructions is not None:
                instructions = self._write_instructions(id, path, raw, req.instructions, touched)
            if keys:
                self._folder.write(id, keys)
                touched(f"{AGENTS}/{id}.toml")
            if req.install:
                skills = self._skills.install(id, req.install, caller)
                why = self._skills.uncallable(id)
                uncallable = {n: why[n] for n in dict.fromkeys(req.install) if n in why}
            if req.uninstall:
                skills = self._skills.uninstall(id, req.uninstall, caller)
            if req.persona is not None:
                self._upstream.personas.cast(id, req.persona, caller)
        if instructions is not None and (keys or skills is not None):
            instructions = self.instructions(id)
        return Written(dropped, instructions, skills, uncallable)

    def instructions(self, id: str) -> Instructions:
        """The text of the instructions of the agent `id`, the fingerprint of its whole file and where its commit stands, read with the lock
        released. NOT_FOUND (`NO_FILE`) for an agent with no file, INVALID (`BAD_AGENT`) for a file that does not read."""
        path, raw = self._kept_file(id)
        return self._instructions(id, path, raw)

    def _kept_file(self, id: str) -> tuple[Path, bytes]:
        """The file of the agent `id` as the draft holds it (what the Director is editing), and its bytes."""
        path = self._w.at(self._agents) / f"{id}.toml" if self._agents is not None else None
        if path is None or not path.is_file():
            raise not_found("NO_FILE", f"{AGENTS}/{id}.toml n'existe pas : tirez d'abord le template de l'agent, ou écrivez son fichier")
        return path, path.read_bytes()

    def _instructions(self, id: str, path: Path, raw: bytes) -> Instructions:
        try:
            table = tomllib.loads(raw.decode())
        except tomllib.TOMLDecodeError, UnicodeDecodeError:
            raise invalid("BAD_AGENT", "le fichier de l'agent ne se lit pas : éditez-le à la main") from None
        text = table.get("instructions")
        return Instructions(
            text=text if isinstance(text, str) else "",
            fingerprint=hashlib.sha256(raw).hexdigest(),
            commit=self._commit_of(id),
        )

    def _commit_of(self, id: str) -> Commit | None:
        """Where the file of `id` stands: `published` (with its short id), or `written` while something of it waits in the draft; None when the
        draft keeps no account (a folder that is no repository of its own)."""
        found = self._w.draft.published(f"{AGENTS}/{id}.toml")
        return None if found is None else Commit(state="published", hash=found) if found else Commit(state="written")

    def _mcp_key(self, id: str, raw: bytes, req: AgentEdit) -> dict[str, Callable[[str], list[str] | None] | None]:
        """The key `mcp` `req` writes, none when it leaves it as it is. Refused before anything is written, in this order: INVALID `MCP`
        (`account` with a `connect`, a `disconnect` or `strict`), NOT_FOUND `NO_SERVER` (a `connect` that `mcp.toml` does
        not define: it says those it does, or why it reads none), NOT_FOUND `NOT_CONNECTED` (a `disconnect` the key does not hold), REFUSED
        `STRICT` (a `connect` on an agent with no key, without `strict`: it says what the agent would lose). The write is a function of the
        text read under the lock, so two attaches lose none. `strict` alone writes `mcp = []` on an agent with no key (its sessions get no
        connector) and nothing on one that has a key."""
        if not (req.connect or req.disconnect or req.strict or req.account):
            return {}
        if req.account and (req.connect or req.disconnect or req.strict):
            raise invalid("MCP", "retirer la clé mcp (account) ne se combine ni avec connect, ni avec disconnect, ni avec strict")
        try:
            held = identity.mcp_of(raw.decode())
        except tomllib.TOMLDecodeError:
            raise invalid("BAD_AGENT", f"{AGENTS}/{id}.toml ne se lit pas : éditez-le à la main") from None
        if req.account:
            return {} if held is None else {"mcp": None}
        if req.strict and not (req.connect or req.disconnect):
            return {"mcp": lambda _: []} if held is None else {}
        defined, unreadable = self._mcp.read()
        if unknown := [n for n in req.connect if n not in defined]:
            known = f"il définit : {', '.join(sorted(defined))}" if defined else "il ne définit aucun serveur"
            raise not_found("NO_SERVER", f"{', '.join(unknown)} : mcp.toml n'en définit pas ({unreadable or known})")
        if gone := [n for n in req.disconnect if n not in (held or ())]:
            raise not_found(
                "NOT_CONNECTED", f"{', '.join(gone)} n'est pas dans la clé mcp de {id} : {', '.join(held or ()) or 'aucune clé'}"
            )
        if held is None and req.connect and not req.strict:
            raise refused("STRICT", self._loss(id, req.connect))
        made = list(dict.fromkeys([*(n for n in held or () if n not in req.disconnect), *req.connect]))
        if held is not None and made == held:
            return {}

        def servers(text: str) -> list[str]:
            current = identity.mcp_of(text) or []
            return list(dict.fromkeys([*(n for n in current if n not in req.disconnect), *req.connect]))

        return {"mcp": servers}

    def _hooks_key(self, id: str, raw: bytes, req: AgentEdit) -> dict[str, Callable[[str], list[str] | None]]:
        """The key `hooks` `req` writes, none when it leaves it as it is. Refused before anything is written: NOT_FOUND `NO_HOOK` (a `hook`
        that `hooks.toml` does not define: it says those it does, or why it reads none), NOT_FOUND `NOT_HOOKED` (an `unhook` the key does
        not hold). The write is a function of the text read under the lock; the order is kept, a name twice is one, the last one out
        removes the key."""
        if not (req.hook or req.unhook):
            return {}
        try:
            held = identity.hooks_of(raw.decode())
        except tomllib.TOMLDecodeError:
            raise invalid("BAD_AGENT", f"{AGENTS}/{id}.toml ne se lit pas : éditez-le à la main") from None
        defined, unreadable = self._hooks.read()
        if unknown := [n for n in req.hook if n not in defined]:
            known = f"il définit : {', '.join(sorted(defined))}" if defined else "il ne définit aucun hook"
            raise not_found("NO_HOOK", f"{', '.join(unknown)} : hooks.toml n'en définit pas ({unreadable or known})")
        if gone := [n for n in req.unhook if n not in held]:
            raise not_found("NOT_HOOKED", f"{', '.join(gone)} n'est pas dans la clé hooks de {id} : {', '.join(held) or 'aucune clé'}")

        def made(text: str) -> list[str] | None:
            names = list(dict.fromkeys([*(n for n in identity.hooks_of(text) if n not in req.unhook), *req.hook]))
            return names or None

        return {"hooks": made} if made(raw.decode()) != (held or None) else {}

    def _loss(self, id: str, asked: Sequence[str]) -> str:
        """What `id` would lose if `asked` were attached: the account's connectors its runs saw, those it called first."""
        plan = self._connections.strict_plan(id, asked)
        lost = list(plan.loses) if plan is not None else []
        said = ", ".join(f"{x.server} ({x.ok + x.ko} appels)" for x in lost) or "aucun connecteur appelé"
        never = f", et {plan.never_called} jamais appelés" if plan is not None and plan.never_called else ""
        return (
            f"{id} n'a pas de clé mcp : ses sessions reçoivent les connecteurs du compte. Attacher {', '.join(asked)} la passe en mode "
            f"strict, et elle ne recevrait plus que ses serveurs. Elle perd : {said}{never}. Confirmez avec strict."
        )

    def _write_instructions(self, id: str, path: Path, raw: bytes, text: str, touched: Touched) -> Instructions:
        """The instructions of `id` written in its file, the key alone (`identity.with_instructions`: INVALID `BAD_AGENT` when it cannot be
        done so), in the draft: the gesture's commit is `message`, `agent edit <id>` by default (`write` makes it). The same text again writes nothing."""
        if self._instructions(id, path, raw).text != text:
            raw = identity.with_instructions(raw.decode(), text).encode()
            path.write_bytes(raw)
            touched(f"{AGENTS}/{id}.toml")
        return self._instructions(id, path, raw)
