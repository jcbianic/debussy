"""upkeep: the instance kept from the console (ADR 0015), behind `Keeper.state`, `tell` and `restart`. It acts on the instance through
the Session brick's interface and the instance's state, and owns no table.

Two acts, one read:

    upkeep = Upkeep(sessions, definition, runtime)
    upkeep.state()              UpkeepState: the instance's session (or None), the definition as its `debussy.toml` says it now
                                (`defined`, or `problem` when it does not read), whether it differs from the one Debussy runs with
                                (`changed`), and whether a restart is asked and not done yet (`restarting`)
    upkeep.tell(text, caller)   speak to the instance's session. The first time, it is started in the instance's folder, role `instance`,
                                owned by the Director, and its first message is the brief (`brief`: what the instance is made of, what to
                                set up, how to restart), followed by the text, which may then be empty
    upkeep.restart(caller)      ask the `debussy start` that runs to restart (the gateway and the console), so that it reads the
                                definition again: a file in the instance's state, `RESTART`, which `debussy start` watches and removes once
                                everything is up again. Refused to a session other than the instance's; invalid while the definition
                                does not read (the restart would come back with the former one)
    upkeep.update(caller)       ask the `debussy start` that runs to update Debussy, then restart on the new code: a file in the
                                instance's state, `UPDATE` (`Keeper.update` refuses it to an installed Debussy). The Director's act
                                alone (ADR 0015 D7): refused to every session, the instance's too

The instance's session is the newest session not archived whose role is `instance`. It may edit the instance's repository (the
instance "may edit itself", docs/GLOSSARY.md), never its state, which changes only through Debussy."""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path

from pydantic import BaseModel

from debussy.kernel.caller import DIRECTOR, Caller
from debussy.kernel.clock import now
from debussy.kernel.errors import DomainError, invalid, not_found, refused
from debussy.kernel.instance import FILE, Instance, read
from debussy.session import Sessions, SessionView, Start, Tell, Told

ROLE = "instance"
NAME = "instance"  # the name its session is given, when no other session holds it
RESTART = "RESTART"  # in the instance's state: a restart asked, removed by `debussy start` once it is done
UPDATE = "UPDATE"  # in the instance's state: an update asked, removed by `debussy start` once it has run it


class UpkeepState(BaseModel):
    session: SessionView | None = None
    defined: Instance | None = None  # the definition as its file says it now; None: no instance, or a file that does not read
    problem: str = ""  # why the file does not read
    changed: bool = False  # the file says something else than the definition Debussy runs with: a restart applies it
    restarting: bool = False
    updating: bool = False  # an update is asked and not done yet


class Restart(BaseModel):
    asked_at: str


def restart_file(runtime: Path) -> Path:
    return runtime / RESTART


def update_file(runtime: Path) -> Path:
    return runtime / UPDATE


def brief(i: Instance, runtime: Path) -> str:
    """What the instance's session is told before anything else: what it works on, what to set up, what not to touch, how to restart."""
    product = i.product or "(aucun : à demander au Directeur)"
    return f"""Tu es la session de l'instance « {i.name} » de Debussy (rôle `{ROLE}`). Le Directeur te parle depuis la page Instance de la console.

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
    def __init__(self, sessions: Sessions, instance: Instance | None, runtime: Path, *, clock: Callable[[], str] = now):
        self._sessions, self._instance, self._runtime, self._clock = sessions, instance, runtime, clock

    def state(self) -> UpkeepState:
        rt = self._runtime
        st = UpkeepState(session=self._session(), restarting=restart_file(rt).is_file(), updating=update_file(rt).is_file())
        if self._instance is None:
            return st
        try:
            defined = read(self._instance.folder)
        except DomainError as e:
            return st.model_copy(update={"problem": str(e)})
        return st.model_copy(update={"defined": defined, "changed": defined != self._instance})

    def tell(self, text: str, caller: Caller = DIRECTOR) -> Told:
        text = text.strip()
        s = self._session()
        if s is not None:
            if not text:
                raise invalid("EMPTY", "rien à dire à la session de l'instance")
            return self._sessions.tell(Tell(name=s.id, text=text), caller)
        i = self._need()
        first = brief(i, self._runtime) + (f"\n\n---\n\n{text}" if text else "")
        start = Start(cwd=str(i.folder), role=ROLE, title=f"L'instance {i.name}", owner="director")
        return self._sessions.tell(Tell(name=self._free_name(), text=first, start=start), caller)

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

    def _session(self) -> SessionView | None:
        found = self._sessions.list(role=ROLE, limit=1).sessions
        return found[0] if found else None

    def _is_instance_session(self, ref: str) -> bool:
        try:
            return self._sessions.get(ref).session.role == ROLE
        except DomainError:
            return False

    def _free_name(self) -> str:
        """NAME, unless a session not archived holds it (then the brick names the new one)."""
        held = self._sessions.list(query=NAME).sessions
        return "" if any(s.name == NAME for s in held) else NAME
