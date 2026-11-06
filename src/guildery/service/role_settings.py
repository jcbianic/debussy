"""role_settings: the table of the session roles, read from the files of a tree (the Rôles et modèles page), read-only.

    table = RoleSettings.for_tree(code_root, environ).table()

One verb, nothing written. It reads what a spawn reads, so the page and `Sessions.open` cannot disagree:
- operating/model-policy.json and operating/workflows.json of the code tree (`Settings.operating`);
- the values of guildery.conf (`Settings`, workers.json already applied to BUILD_* by the reader, as Sessions' own template
  is built: the builders' source reads « guildery.conf BUILD_MODEL », never a second reading of workers.json that could differ);
- `$INSTANCE_DIR/contexts/<id>.json` (the boards: label, `status`, the `roles` block): only the files `ProposalFlow.contexts()`
  accepts, named by their stem (an id as `CONTEXT_ID`, never `self`); a file it ignores is no board, as no launch can name it;
- the folder names under `.claude/skills/`.
The rules (the template, the board layer, its faults) are domain/role_settings.py's. `Self` has no file: it is the template.
A board whose `roles` block is invalid is a fault of that board (refused whole, its roles inherit), never an error of the table.
No live launch passes a board yet (`LAUNCH_PASSES_BOARD`): the table says so, a board's overrides are shown `applied` False.
"""
from __future__ import annotations

import os
from dataclasses import dataclass, replace
from pathlib import Path
from typing import Mapping, Optional, Tuple

from guildery.domain import role_settings
from guildery.domain.role_settings import BoardRole, RoleSetting
from guildery.repository.settings import Settings
from guildery.repository.state_store import StateStore
from guildery.service.proposal_flow import CONTEXT_ID, ProposalFlow

NOT_WIRED = "declared-not-wired"   # the `status` of a board file whose spawns do not pass it as their context yet
SELF = "self"
# Does a live launch pass a board (`Sessions.open(context=)`)? `open(context=)` applies a board's overrides and is tested, but no
# caller passes a context today (only the tests do): so nothing applies a board override in production. While False, every
# board's overrides are shown, not applied (`applied` False, `Board.why`); flip it when a real caller passes a context. A board
# file whose `status` is `declared-not-wired` stays without effect even then.
LAUNCH_PASSES_BOARD = False
NO_LAUNCH_WHY = "aucun lancement ne passe encore ce board"
NOT_WIRED_WHY = "board déclaré non câblé (status declared-not-wired)"


@dataclass(frozen=True)
class Board:
    """One board: `file` is relative to the instance ("" for Self), `status` the file's own (None: none said), `faults` the
    texts of an unreadable file or an invalid `roles` block (then `roles` are the template's, no override kept). `wired`: a
    launch applies the board's overrides; not, `why` says why and the overrides in `roles` are `applied` False."""
    id: str
    label: str
    status: Optional[str]
    file: str
    faults: Tuple[str, ...]
    roles: Tuple[BoardRole, ...]
    wired: bool = True
    why: Optional[str] = None


@dataclass(frozen=True)
class Table:
    roles: Tuple[RoleSetting, ...]      # the template, in model-policy.json order
    boards: Tuple[Board, ...]           # Self first, then the files by name
    skills: Tuple[str, ...]             # folder names of .claude/skills/, sorted
    models: Mapping[str, str]           # scout | default | slow -> MODEL_<name> of guildery.conf ("" when unset)


class RoleSettings:
    def __init__(self, settings: Settings, code_root: Path | str, instance_dir: Path | str):
        self._settings = settings
        self._code = Path(code_root)
        self._instance = Path(instance_dir)
        self._store = StateStore(self._instance)

    @classmethod
    def for_tree(cls, code_root: Path | str, environ: Mapping[str, str] | None = None) -> "RoleSettings":
        """The reader of the tree `code_root` (guildery.conf, operating/, .claude/skills/ of it); the boards are those of its
        INSTANCE_DIR, else of its GUILDERY_HOME, else of the tree itself (as `Sessions` resolves a context)."""
        settings = Settings.load(code_root, dict(os.environ if environ is None else environ))
        return cls(settings, code_root, settings.get("INSTANCE_DIR") or settings.get("GUILDERY_HOME") or code_root)

    def table(self) -> Table:
        """The 14 roles' template and every board's view of them. ValueError: model-policy.json is absent or malformed."""
        doc = self._settings.operating("model-policy")
        if not isinstance(doc, dict):
            raise ValueError("operating/model-policy.json: absent or not an object")
        conf = {key: self._settings.get(key) for key in role_settings.CONF_KEYS}
        tpl = role_settings.template(doc, conf, workflows=self._settings.operating("workflows"))
        skills = self._skills()
        own = role_settings.BoardRoles(SELF, "", {})
        boards = [Board(SELF, "Self", None, "", (), tpl.on_board(own))]
        known = self._contexts()
        for path in sorted((self._instance / "contexts").glob("*.json")):
            if CONTEXT_ID.match(path.stem) and path.stem != SELF and path.stem in known:
                boards.append(self._board(path, tpl, skills))
        return Table(tpl.roles, tuple(boards), skills, {m: conf[f"MODEL_{m}"] for m in role_settings.MODELS})

    def _contexts(self) -> frozenset:
        """The ids of the contexts ProposalFlow accepts (`contexts()`: the ones the console and a launch can name); a file it
        ignores (unreadable, no label, no workflow step, an invalid id) is no board."""
        home = self._settings.get("GUILDERY_HOME") or self._code
        return frozenset(c.id for c in ProposalFlow.for_tree(home, self._store, self._settings).contexts())

    def _board(self, path: Path, tpl: role_settings.Template, skills: Tuple[str, ...]) -> Board:
        doc = self._store.read(path)
        roles = role_settings.board_roles(path.stem, doc, tpl, skills)
        label = doc.get("label") if isinstance(doc, dict) else None
        status = doc.get("status") if isinstance(doc, dict) else None
        status = status if isinstance(status, str) and status else None
        why = NO_LAUNCH_WHY if not LAUNCH_PASSES_BOARD else NOT_WIRED_WHY if status == NOT_WIRED else None
        on = tpl.on_board(roles)
        if why:
            on = tuple(_unapplied(r) for r in on)
        return Board(path.stem, label.strip() if isinstance(label, str) and label.strip() else path.stem, status, roles.file,
                     roles.faults, on, why is None, why)

    def _skills(self) -> Tuple[str, ...]:
        folder = self._code / ".claude/skills"
        try:
            return tuple(sorted(p.name for p in folder.iterdir() if p.is_dir()))
        except OSError:
            return ()


def _unapplied(role: BoardRole) -> BoardRole:
    """The role of a board no launch passes: what the board overrides is shown, not applied."""
    def field(f):
        return replace(f, applied=False) if f.state == "over" else f
    return replace(role, model=field(role.model), effort=field(role.effort), budget=field(role.budget), skill=field(role.skill),
                   enabled=field(role.enabled))
