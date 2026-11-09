"""upkeep: the instance kept from the console (ADR 0015), behind `Keeper.state`, `start` and `restart`. It acts on the instance through
the Agent and Session bricks' interfaces and the instance's state, and owns no table.

Three acts, one read:

    upkeep = Upkeep(sessions, agents, definition, runtime, paused=settings.paused)
    upkeep.state()              UpkeepState: the instance's sessions (newest first), the definition as its `debussy.toml` says it now
                                (`defined`, or `problem` when it does not read), whether it differs from the one Debussy runs with
                                (`changed`) and in which fields (`changes`), whether a restart is asked and not done yet (`restarting`),
                                how the last one went (`last`), and whether Debussy is paused (`paused`). `Keeper.state` adds the
                                Product's last check and what waits for the Director (`attention`)
    upkeep.start(text, caller)  a new subject: a sub-agent of the instance's master (ADR 0023), role `instance`, in its folder, its first
                                session told the brief (`brief`: what the instance is made of, what to set up, how to restart) followed by
                                the text, which may be empty. One agent per subject: the Director then speaks to it on its session page.
                                The master, `instance:<id>` its owner, is born with the first subject, with no session of its own yet
    upkeep.restart(caller)      ask the `debussy start` that runs to restart (the gateway and the console), so that it reads the
                                definition again: a file in the instance's state, `RESTART`, which `debussy start` watches and removes once
                                everything is up again. Refused to a session other than the instance's; invalid while the definition
                                does not read (the restart would come back with the former one)
    upkeep.update(caller)       ask the `debussy start` that runs to update Debussy, then restart on the new code: a file in the
                                instance's state, `UPDATE` (`Keeper.update` refuses it to an installed Debussy). The Director's act
                                alone (ADR 0015 D7): refused to every session, the instance's too

How the last restart went is a file of the state too, `RESTARTED`, which `debussy start` writes as it goes: `taken` when it takes a
restart or an update, `failed` when a step fails (Debussy then keeps the former code, or restarts on the former definition), `settled` once everything is
up again. A restart asked of a `start` that is not running leaves no record.

The instance's sessions are the sessions not archived whose role is `instance`, its subjects': the right to restart goes with the role. They may edit
the instance's repository (the instance "may edit itself", docs/GLOSSARY.md), never its state, which changes only through Debussy."""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, ValidationError

from debussy.agent import Agents, AgentTell, Birth
from debussy.instance.attention import Attention, Change, changes
from debussy.instance.product import ProductCheck
from debussy.kernel.caller import DIRECTOR, Caller
from debussy.kernel.clock import now
from debussy.kernel.errors import DomainError, not_found, refused
from debussy.kernel.instance import FILE, Instance, read
from debussy.kernel.text import clipped_title
from debussy.session import Sessions, SessionView, Told

ROLE = "instance"  # a subject's: a sub-agent of the instance's master
MASTER = "instance-master"  # the role of the instance's master, and its name
RESTART = "RESTART"  # in the instance's state: a restart asked, removed by `debussy start` once it is done
UPDATE = "UPDATE"  # in the instance's state: an update asked, removed by `debussy start` once it has run it
SHOWN = 50  # the instance's sessions a state lists, newest first
RESTARTED = "RESTARTED"  # in the instance's state: how the last restart or update went, written by `debussy start`


class Restarted(BaseModel):
    """The last restart or update `debussy start` took: asked when, done when (None: not up again yet), whether it went through."""

    kind: Literal["restart", "update"]
    asked_at: str
    done_at: str | None = None
    ok: bool | None = None  # None: going on; False: a step failed and Debussy kept the former code or definition
    why: str = ""
    debussy: str = ""  # the version of Debussy that came up


class UpkeepState(BaseModel):
    sessions: list[SessionView] = []  # the instance's sessions not archived, newest first
    defined: Instance | None = None  # the definition as its file says it now; None: no instance, or a file that does not read
    problem: str = ""  # why the file does not read
    changed: bool = False  # the file says something else than the definition Debussy runs with: a restart applies it
    changes: list[Change] = []  # the fields that differ
    restarting: bool = False
    updating: bool = False  # an update is asked and not done yet
    last: Restarted | None = None  # how the last restart or update went
    paused: bool = False  # <runtime>/PAUSE: nothing new starts
    product: ProductCheck | None = None  # the Product's last check (`Keeper.product`)
    attention: list[Attention] = []  # what waits for the Director, the most pressing first (`Keeper.state`)


class Restart(BaseModel):
    asked_at: str


def restart_file(runtime: Path) -> Path:
    return runtime / RESTART


def update_file(runtime: Path) -> Path:
    return runtime / UPDATE


def restarted_file(runtime: Path) -> Path:
    return runtime / RESTARTED


def last_restart(runtime: Path) -> Restarted | None:
    try:
        return Restarted.model_validate_json(restarted_file(runtime).read_text())
    except OSError, ValidationError:
        return None


def _keep(runtime: Path, r: Restarted) -> None:
    restarted_file(runtime).parent.mkdir(parents=True, exist_ok=True)
    restarted_file(runtime).write_text(r.model_dump_json())


def taken(runtime: Path, kind: Literal["restart", "update"], *, clock: Callable[[], str] = now) -> None:
    """`debussy start` takes a restart or an update: asked when its file says (or now)."""
    asked = restart_file(runtime) if kind == "restart" else update_file(runtime)
    try:
        at = asked.read_text().strip() or clock()
    except OSError:
        at = clock()
    _keep(runtime, Restarted(kind=kind, asked_at=at))


def failed(runtime: Path, why: str) -> None:
    """A step of the restart or update taken failed: Debussy keeps the former code, or restarts on the former definition."""
    if (r := last_restart(runtime)) is not None and r.done_at is None:
        _keep(runtime, r.model_copy(update={"ok": False, "why": why}))


def settled(runtime: Path, debussy: str, *, clock: Callable[[], str] = now) -> None:
    """Everything is up again: the restart or update taken is done (it went through unless a step failed)."""
    if (r := last_restart(runtime)) is not None and r.done_at is None:
        _keep(runtime, r.model_copy(update={"done_at": clock(), "ok": r.ok is not False, "debussy": debussy}))


def title(i: Instance, text: str) -> str:
    """The new session's title: the first line of what the Director says, cut to fit, or the instance's name."""
    line = text.splitlines()[0].strip() if text else ""
    return clipped_title(line or f"L'instance {i.name}")


def brief(i: Instance, runtime: Path) -> str:
    """What the instance's session is told before anything else: what it works on, what to set up, what not to touch, how to restart."""
    product = i.product or "(aucun : à demander au Directeur)"
    return f"""Tu es la session de l'instance « {i.name} » de Debussy (rôle `{ROLE}`). Le Directeur t'a ouverte depuis la page Instance de la console, pour un sujet : celui de son message, après cette consigne.

L'instance, c'est son dépôt, le dossier où tu travailles ({i.folder}) :
- `{FILE}`, sa définition, table `[instance]` : `id` (« {i.id} », stable : il nomme le dossier de son état, ne le change pas), `name` (ce que montre la console), `version` (X.Y.Z, la version de l'instance elle-même), `icon` (facultatif : le chemin relatif d'un fichier du dépôt), `product` (le Product, le dépôt `owner/name` que l'instance fait avancer ; aujourd'hui : {product}), `dev` (facultatif : `true` pour une instance de dev, qui fait tourner Debussy depuis son checkout et se met à jour par ses commits{" ; c'est le cas ici" if i.dev else ""}).
- `pyproject.toml` : la version de Debussy qu'elle fait tourner, épinglée par un tag (une instance de dev : le checkout de Debussy). N'y touche pas : mettre Debussy à jour est un acte du Directeur.
- `README.md` (ce qu'est l'instance, pour un humain) et `CLAUDE.md` (pour les sessions qui y travailleront) : à écrire s'ils manquent.
Son état (le registre, les journaux des sessions) vit hors du dépôt, dans {runtime} : n'y touche jamais, il ne change que par la commande `debussy`.

Ton travail : mettre l'instance en place, puis la tenir à jour avec le Directeur.
1. Lis sa définition (`debussy instance show`) et dis au Directeur ce qui manque ou paraît faux ; ne devine pas ce qu'il n'a pas dit.
2. Vérifie que le Product est accessible (`gh repo view {i.product or "<owner/name>"}`, ou `git ls-remote https://github.com/{i.product or "<owner/name>"}`) et dis ce qui bloque.
3. Écris ou complète `README.md` et `CLAUDE.md`.
4. Committe chaque changement dans le dépôt de l'instance, un message d'une ligne par changement.

Un changement de `{FILE}` ne prend effet qu'au redémarrage de Debussy. Après l'avoir vérifié (`debussy instance show` relit le fichier, et refuse un fichier faux), redémarre-le avec `debussy instance restart`, ou dis au Directeur qu'il peut le faire depuis la console : la passerelle et la console reviennent en quelques secondes, et ta session continue.

Réponds en français, brièvement : ce que tu as fait, ce qui reste à décider par le Directeur."""


class Upkeep:
    def __init__(
        self,
        sessions: Sessions,
        agents: Agents,
        instance: Instance | None,
        runtime: Path,
        *,
        clock: Callable[[], str] = now,
        paused: Callable[[], bool] = lambda: False,
    ):
        self._sessions, self._agents, self._instance, self._runtime = sessions, agents, instance, runtime
        self._clock, self._paused = clock, paused

    def state(self) -> UpkeepState:
        rt = self._runtime
        st = UpkeepState(
            sessions=self._sessions.list(role=ROLE, limit=SHOWN).sessions,
            restarting=restart_file(rt).is_file(),
            updating=update_file(rt).is_file(),
            last=last_restart(rt),
            paused=self._paused(),
        )
        if self._instance is None:
            return st
        try:
            defined = read(self._instance.folder)
        except DomainError as e:
            return st.model_copy(update={"problem": str(e)})
        return st.model_copy(update={"defined": defined, "changed": defined != self._instance, "changes": changes(self._instance, defined)})

    def start(self, text: str, caller: Caller = DIRECTOR) -> Told:
        i, text = self._need(), text.strip()
        master = Birth(role=MASTER, owner=f"instance:{i.id}", title=clipped_title(f"Master de l'instance {i.name}"), cwd=str(i.folder))
        owner = self._agents.birth(MASTER, master, caller).key
        subject = Birth(role=ROLE, owner=owner, title=title(i, text), cwd=str(i.folder), brief=brief(i, self._runtime))
        return self._agents.tell(AgentTell(text=text, birth=subject), caller)

    def restart(self, caller: Caller = DIRECTOR) -> Restart:
        i = self._need()
        if caller.kind == "session" and not self._is_instance_session(caller.ref):
            raise refused("NOT_YOURS", "seuls le Directeur et la session de l'instance redémarrent Debussy")
        read(i.folder)  # INVALID while the file does not read: fix it first
        at = self._clock()
        restart_file(self._runtime).parent.mkdir(parents=True, exist_ok=True)
        restart_file(self._runtime).write_text(at)
        return Restart(asked_at=at)

    def update(self, caller: Caller = DIRECTOR) -> Restart:
        i = self._need()
        if caller.kind == "session":
            raise refused("DIRECTOR_ONLY", "seul le Directeur met Debussy à jour")
        read(i.folder)  # INVALID while the file does not read: the restart after the update would keep the former one
        at = self._clock()
        update_file(self._runtime).parent.mkdir(parents=True, exist_ok=True)
        update_file(self._runtime).write_text(at)
        return Restart(asked_at=at)

    # ------------------------------------------------------------------------------------------------------------------ internals

    def _need(self) -> Instance:
        if self._instance is None:
            raise not_found("NO_INSTANCE", "Debussy tourne nu : aucune instance n'est définie (debussy.toml)")
        return self._instance

    def _is_instance_session(self, ref: str) -> bool:
        try:
            return self._sessions.get(ref).session.role == ROLE
        except DomainError:
            return False
