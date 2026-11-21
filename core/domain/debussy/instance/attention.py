"""attention: what waits for the Director about the instance, computed once here and drawn by the console's Instance page (pure).

    changes(running, defined)   the fields of `debussy.toml` that differ between the definition Debussy runs with and the file now
    attention(...)              the list of what waits, the most pressing first, each with its act (what the page offers to do):

        ledger_mismatch bad    the ledger is at another version than the code      —
                               reads: a newer Debussy migrated it, or an older copy replaced it
        unreadable      bad    debussy.toml does not read                      start (a session of the instance, to fix it)
        not_restarted   bad    the last restart or update failed               —
        session_failed  bad    a session of the instance ended failed or lost  open (its page: the attention names it, `session`)
        paused          warn   Debussy is paused (<runtime>/PAUSE)             —
        budget          warn   the sessions' budget is reached: nothing starts  —
        budget_recomputed warn the budget counts costs recomputed without the     —
                               sessions' cumulative, for one period
        queue_held      warn   the line of long commands is held: the Director's   —
                               pause or the machine
        no_product      warn   the instance has no Product                     start
        behind          warn   a newer Debussy is there to take                update (from a checkout, or pinned on a tag)
        changed         info   the file says something else than what runs     restart
        no_session      info   the instance has no session yet                 start
        unfilled        info   agents hold posts with no file: a template to pull —

An empty list: nothing waits. The texts are for a person; `kind` is what a test or an edge matches."""

from __future__ import annotations

from collections.abc import Sequence
from typing import TYPE_CHECKING, Literal

from debussy.kernel.instance import FILE, Instance, Ports
from debussy.kernel.views import View

if TYPE_CHECKING:
    from debussy.agent import Unfilled
    from debussy.runtime import Phase, UpdateCheck
    from debussy.session import SessionView

# the fields of the definition a restart applies: `[instance]`'s, `ports`, which `[ports]` writes, and `extensions` (ADR 0057: loaded at start);
# `folder` is where it was found
FIELDS = ("id", "name", "version", "icon", "product", "ports", "steward", "extensions")

# those a reload applies at once: the code reads them from the one `Instance` the bricks hold, at each ask. The others are captured when
# a brick is wired (`product`, `channel`, `ports`, the Instance Steward's post) or name the instance's state (`id`): a restart applies them
HOT = ("name", "version", "icon")

Act = Literal["", "restart", "update", "start", "open"]


class Change(View):
    field: str
    running: str | None  # the value Debussy runs with; None: not set
    defined: str | None  # the value the file says now


class Attention(View):
    kind: Literal[
        "ledger_mismatch",
        "unreadable",
        "not_restarted",
        "session_failed",
        "paused",
        "budget",
        "budget_recomputed",
        "queue_held",
        "no_product",
        "behind",
        "changed",
        "no_session",
        "unfilled",
    ]
    tone: Literal["bad", "warn", "info"]
    text: str
    detail: str = ""
    act: Act = ""
    session: str = ""  # the session an act `open` opens: its id, and its name for a person (a party, as every view shows one)
    session_name: str = ""


def _value(v: object) -> str | None:
    if v is None:
        return None
    if isinstance(v, Ports):
        return f"gateway {v.gateway} · console {v.console}"
    return str(v).lower() if isinstance(v, bool) else str(v)


def _declared(table: object) -> str | None:
    """The extensions a definition declares, by name (an extension's configuration may hold a secret: it is never shown)."""
    if not isinstance(table, dict):
        return _value(table) if table else None
    names = [f"{n} (éteinte)" if isinstance(t, dict) and t.get("enabled") is False else str(n) for n, t in table.items()]
    return ", ".join(names) or None


def changes(running: Instance, defined: Instance) -> list[Change]:
    found = []
    for f in FIELDS:
        a, b = getattr(running, f), getattr(defined, f)
        if a == b:
            continue
        if f == "extensions":
            was, now = _declared(a), _declared(b)
            found.append(Change(field=f, running=was, defined=f"{now} (configuration modifiée)" if was == now and now else now))
        else:
            found.append(Change(field=f, running=_value(a), defined=_value(b)))
    return found


def _shown(cs: list[Change]) -> str:
    return " · ".join(f"{c.field} : {c.running or '—'} → {c.defined or '—'}" for c in cs)


def _behind(u: UpdateCheck, updatable: bool) -> Attention:
    n = len(u.behind)
    if u.by == "commit":
        text, detail = f"{n} commit{'s' if n > 1 else ''} de Debussy à tirer sur {u.source}", f"dernier : {u.latest}"
    else:
        text, detail = f"Debussy {u.latest} est publié", f"{n} version{'s' if n > 1 else ''} au-dessus de {u.running}"
    if not updatable:
        detail += " ; un Debussy installé sans épingle de tag (pyproject.toml de l'instance) ne se met pas à jour d'ici"
    return Attention(kind="behind", tone="warn", text=text, detail=detail, act="update" if updatable else "")


def attention(
    *,
    instance: Instance | None,
    updatable: bool,
    problem: str,
    changed: list[Change],
    sessions: list[SessionView],
    cycle: Phase,
    paused: bool,
    budget_held: bool,
    budget_recomputed: bool,
    queue_held: str,
    update: UpdateCheck | None,
    unfilled: Sequence[Unfilled] = (),
    ledger: int = 0,
    reads: int = 0,
) -> list[Attention]:
    if instance is None:
        return []
    out: list[Attention] = []
    if ledger != reads:  # first: a ledger this code reads wrongly skews everything else; no act, a restart may not mend it
        why = "un Debussy plus récent l'a migré" if ledger > reads else "il a été remplacé par une copie plus ancienne"
        out.append(
            Attention(
                kind="ledger_mismatch",
                tone="bad",
                text=f"Le ledger est en v{ledger}, ce Debussy lit jusqu'à v{reads} : {why}",
                detail="redémarrer sur ce Debussy-là avant de laisser travailler l'instance" if ledger > reads else "",
            )
        )
    if problem:
        out.append(Attention(kind="unreadable", tone="bad", text=f"{FILE} ne se lit pas", detail=problem, act="start"))
    if cycle.state == "failed":
        what, kept = (
            ("mise à jour", "Debussy tourne toujours sur l'ancien code")
            if cycle.kind == "update"
            else ("redémarrage", "Debussy est reparti sur l'ancienne définition")
        )
        detail = f"{cycle.why} ; {kept}" if cycle.why else kept
        out.append(
            Attention(
                kind="not_restarted",
                tone="bad",
                text=f"La dernière {what} a échoué" if cycle.kind == "update" else f"Le dernier {what} a échoué",
                detail=detail,
            )
        )
    if broken := next((s for s in sessions if s.status in ("failed", "lost")), None):
        how = "s'est arrêtée en erreur" if broken.status == "failed" else "a été perdue (son processus a disparu)"
        text = f"La session de l'instance {broken.label} {how}"
        out.append(
            Attention(
                kind="session_failed", tone="bad", text=text, detail=broken.title, act="open", session=broken.id, session_name=broken.label
            )
        )
    if paused:
        out.append(
            Attention(
                kind="paused",
                tone="warn",
                text="Debussy est en pause",
                detail="rien de nouveau ne démarre tant que le fichier PAUSE est dans son état",
            )
        )
    if budget_held:
        out.append(
            Attention(
                kind="budget",
                tone="warn",
                text="Budget atteint : rien de nouveau ne démarre",
                detail="dépensé = runs terminés ; relevez ou levez le budget dans le rail des Sessions",
            )
        )
    if budget_recomputed:
        out.append(
            Attention(
                kind="budget_recomputed",
                tone="warn",
                text="Dépense recalculée : les coûts des runs sont désormais comptés sans le cumul de la session",
                detail="la dépense du budget a baissé d'un coup, son montant n'a pas bougé ; à revoir dans le rail des Sessions",
            )
        )
    if queue_held:
        out.append(
            Attention(
                kind="queue_held",
                tone="warn",
                text="La file des commandes longues est retenue",
                detail=queue_held,
            )
        )
    if instance.product is None:
        detail = f'le dépôt qu\'elle fait avancer : product = "owner/name" dans {FILE}'
        out.append(Attention(kind="no_product", tone="warn", text="L'instance n'a pas de Product", detail=detail, act="start"))
    if update is not None and update.behind:
        out.append(_behind(update, updatable))
    if changed:
        out.append(
            Attention(kind="changed", tone="info", text="La définition a changé depuis le démarrage", detail=_shown(changed), act="restart")
        )
    if not sessions:
        detail = (
            "une session dans son dossier, qui la met en place avec vous : sa définition, son README, son CLAUDE.md, l'accès au Product"
        )
        out.append(Attention(kind="no_session", tone="info", text="L'instance n'a pas encore de session", detail=detail, act="start"))
    if unfilled:
        who = " · ".join(f"{u.agent} ({', '.join(u.posts)}) : debussy instance agents pull --template {u.agent}" for u in unfilled)
        out.append(
            Attention(
                kind="unfilled",
                tone="info",
                text=f"{len(unfilled)} agent{'s' if len(unfilled) > 1 else ''} sans fichier tenant un poste : générique{'s' if len(unfilled) > 1 else ''}",
                detail=who,
            )
        )
    return out
