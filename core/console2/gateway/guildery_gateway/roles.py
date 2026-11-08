"""Rôles et modèles (GET /api/roles, capacité `roles-models`) : ce que chaque rôle de session tourne (modèle, effort, budget, skill, actif), pour
l'instance (le template) et pour chaque board, avec la source de chaque valeur et ce que le lancement applique. Lecture seule, sans réseau.

Le tableau est celui de `guildery.service.role_settings.RoleSettings` (les règles sont de `guildery.domain.role_settings`) : la page lit les fichiers que
`Sessions.open` lit, avec les mêmes valeurs de guildery.conf (operating/workers.json y est déjà appliqué aux BUILD_*), donc elle ne peut pas dire autre chose
que le lancement. Ici, seulement la forme du JSON :

  {rev, at, permission, models: [{key, id}], skills: [nom], boards: [{id, label, wired, why, status, file, faults, summary: {fields, disabled, reenabled}}],
   roles: [{key, dept, session, template: {model, modelId, effort, budget, alert, total, skill, enabled}, boards: {<board>: {state, model, effort, budget, skill, enabled}}}]}

- un champ du template : `{value, source, applied}` (`applied` faux : aucun lancement ne l'applique, `value` null : « pas de valeur » est un état, `source` le dit) ;
  `alert` (les builders) et `total` (`card`) : null pour les autres rôles ;
- un champ de board : `{value, source, state, applied}`, `state` : inherit | over | na (« sans objet » : le rôle est désactivé là) ;
- `state` du rôle sur un board : inherit | over | off (désactivé ici) | offInh (désactivé par le template) | re (réactivé ici) ;
- `wired` faux : aucun lancement ne passe encore ce board (`LAUNCH_PASSES_BOARD` du service), ou il est `declared-not-wired` : ses surcharges sont
  lues et montrées, `applied` faux, elles ne changent rien ; `why` le dit (null quand `wired`) ;
- `faults` : bloc `roles` invalide (un fichier que ProposalFlow ignore n’est pas un board), refusé en entier (aucune surcharge n'est montrée) ;
- `summary` : les champs surchargés (hors « actif »), les rôles désactivés ici, les rôles réactivés ici.
"""
from __future__ import annotations

import hashlib
import json
import os
from dataclasses import asdict

from guildery.service.role_settings import Board, RoleSettings, Table

from .clock import now_iso
from .paths import CODE_ROOT, state_home

PERMISSION = "bypassPermissions"   # toutes les sessions tournent avec cette permission


def service() -> RoleSettings:
    """Relu à chaque appel : guildery.conf, operating/workers.json et les fichiers de contexts bougent."""
    return RoleSettings.for_tree(CODE_ROOT, {**os.environ, "GUILDERY_HOME": str(state_home())})


def _field(f) -> dict:
    return {"value": f.value, "source": f.source, "applied": f.applied}


def _template(r) -> dict:
    return {"model": _field(r.model), "modelId": r.model_id, "effort": _field(r.effort), "budget": _field(r.budget),
            "alert": _field(r.alert) if r.alert else None, "total": _field(r.total) if r.total else None,
            "skill": _field(r.skill), "enabled": _field(r.enabled)}


def _on_board(b) -> dict:
    return {"state": b.state, **{name: asdict(getattr(b, name)) for name in ("model", "effort", "budget", "skill", "enabled")}}


def _summary(board: Board) -> dict:
    live = [r for r in board.roles if r.state not in ("off", "offInh")]
    return {"fields": sum(getattr(r, name).state == "over" for r in live for name in ("model", "effort", "budget", "skill")),
            "disabled": sum(r.state == "off" for r in board.roles), "reenabled": sum(r.state == "re" for r in board.roles)}


def _board(b: Board) -> dict:
    return {"id": b.id, "label": b.label, "wired": b.wired, "why": b.why, "status": b.status, "file": b.file, "faults": list(b.faults), "summary": _summary(b)}


def view(table: Table | None = None) -> dict:
    """Le JSON de GET /api/roles. ValueError : model-policy.json absent ou invalide (la route répond 503)."""
    t = table or service().table()
    body = {"permission": PERMISSION, "models": [{"key": k, "id": v} for k, v in t.models.items()], "skills": list(t.skills),
            "boards": [_board(b) for b in t.boards],
            "roles": [{"key": r.key, "dept": r.dept, "session": r.session, "template": _template(r),
                       "boards": {b.id: _on_board(b.roles[i]) for b in t.boards}} for i, r in enumerate(t.roles)]}
    rev = hashlib.sha1(json.dumps(body, sort_keys=True).encode()).hexdigest()[:12]
    return {"rev": rev, "at": now_iso(), **body}
