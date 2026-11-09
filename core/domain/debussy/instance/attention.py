"""attention: what waits for the Director about the instance, computed once here and drawn by the console's Instance page (pure).

    changes(running, defined)   the fields of `debussy.toml` that differ between the definition Debussy runs with and the file now
    attention(...)              the list of what waits, the most pressing first, each with its act (what the page offers to do):

        unreadable      bad    debussy.toml does not read                      start (a session of the instance, to fix it)
        not_restarted   bad    the last restart or update failed               —
        session_failed  bad    a session of the instance ended failed or lost  open (its page)
        paused          warn   Debussy is paused (<runtime>/PAUSE)             —
        unreachable     warn   the Product does not answer                     check (again)
        no_product      warn   the instance has no Product                     start
        behind          warn   a newer Debussy is there to take                update (from a checkout; installed: none yet)
        changed         info   the file says something else than what runs     restart
        no_session      info   the instance has no session yet                 start

An empty list: nothing waits. The texts are for a person; `kind` is what a test or an edge matches."""

from __future__ import annotations

from typing import TYPE_CHECKING, Literal

from pydantic import BaseModel

from debussy.kernel.instance import FILE, Instance

if TYPE_CHECKING:
    from debussy.instance.product import ProductCheck
    from debussy.instance.update import UpdateCheck
    from debussy.instance.upkeep import Restarted
    from debussy.session import SessionView

FIELDS = ("id", "name", "version", "icon", "product", "dev", "shortcuts")  # what a person writes; `folder` is where it was found

Act = Literal["", "restart", "update", "start", "open", "check"]


class Change(BaseModel):
    field: str
    running: str | None  # the value Debussy runs with; None: not set
    defined: str | None  # the value the file says now


class Attention(BaseModel):
    kind: Literal["unreadable", "not_restarted", "session_failed", "paused", "unreachable", "no_product", "behind", "changed", "no_session"]
    tone: Literal["bad", "warn", "info"]
    text: str
    detail: str = ""
    act: Act = ""


def _value(v: object) -> str | None:
    if v is None or v == {}:
        return None
    if isinstance(v, dict):  # the shortcuts: `go.sessions = g s, palette = meta+k | ?, sidebar = false`
        return ", ".join(f"{k} = {' | '.join(keys) or 'false'}" for k, keys in v.items())
    return str(v).lower() if isinstance(v, bool) else str(v)


def changes(running: Instance, defined: Instance) -> list[Change]:
    return [
        Change(field=f, running=_value(getattr(running, f)), defined=_value(getattr(defined, f)))
        for f in FIELDS
        if getattr(running, f) != getattr(defined, f)
    ]


def _shown(cs: list[Change]) -> str:
    return " · ".join(f"{c.field} : {c.running or '—'} → {c.defined or '—'}" for c in cs)


def _behind(u: UpdateCheck, updatable: bool) -> Attention:
    n = len(u.behind)
    if u.by == "commit":
        text, detail = f"{n} commit{'s' if n > 1 else ''} de Debussy à tirer sur {u.source}", f"dernier : {u.latest}"
    else:
        text, detail = f"Debussy {u.latest} est publié", f"{n} version{'s' if n > 1 else ''} au-dessus de {u.running}"
    if not updatable:
        detail += " ; un Debussy installé se met à jour en changeant son épingle (à venir)"
    return Attention(kind="behind", tone="warn", text=text, detail=detail, act="update" if updatable else "")


def attention(
    *,
    instance: Instance | None,
    updatable: bool,
    problem: str,
    changed: list[Change],
    sessions: list[SessionView],
    last: Restarted | None,
    paused: bool,
    update: UpdateCheck | None,
    product: ProductCheck | None,
) -> list[Attention]:
    if instance is None:
        return []
    out: list[Attention] = []
    if problem:
        out.append(Attention(kind="unreadable", tone="bad", text=f"{FILE} ne se lit pas", detail=problem, act="start"))
    if last is not None and last.ok is False:
        what, kept = (
            ("mise à jour", "Debussy tourne toujours sur l'ancien code")
            if last.kind == "update"
            else ("redémarrage", "Debussy est reparti sur l'ancienne définition")
        )
        detail = f"{last.why} ; {kept}" if last.why else kept
        out.append(
            Attention(
                kind="not_restarted",
                tone="bad",
                text=f"La dernière {what} a échoué" if last.kind == "update" else f"Le dernier {what} a échoué",
                detail=detail,
            )
        )
    if broken := next((s for s in sessions if s.status in ("failed", "lost")), None):
        how = "s'est arrêtée en erreur" if broken.status == "failed" else "a été perdue (son processus a disparu)"
        text = f"La session de l'instance {broken.name} {how}"
        out.append(Attention(kind="session_failed", tone="bad", text=text, detail=broken.title, act="open"))
    if paused:
        out.append(
            Attention(
                kind="paused",
                tone="warn",
                text="Debussy est en pause",
                detail="rien de nouveau ne démarre tant que le fichier PAUSE est dans son état",
            )
        )
    if instance.product is None:
        detail = f'le dépôt qu\'elle fait avancer : product = "owner/name" dans {FILE}'
        out.append(Attention(kind="no_product", tone="warn", text="L'instance n'a pas de Product", detail=detail, act="start"))
    elif product is not None and product.product == instance.product and not product.reachable:
        out.append(
            Attention(kind="unreachable", tone="warn", text=f"Le Product {product.product} ne répond pas", detail=product.why, act="check")
        )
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
    return out
