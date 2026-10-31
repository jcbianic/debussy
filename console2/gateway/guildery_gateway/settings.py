"""Réglages › Général en lecture (`settings-read` : GET /api/settings/schema et GET /api/settings, contract/settings.ts) : l'identité de
l'instance, les onze clés de GENERAL et elles seules, chacune avec sa valeur effective et d'où elle vient. Rien n'est écrit (l'écriture,
`settings-write`, est la tranche 2) ; aucune de ces clés n'est un secret.

Valeur : `v1.conf` (le même bash que la v1 : guildery.conf du code, l'état pour GUILDERY_HOME, l'environnement de la passerelle).
Source, de la couche la plus forte à la plus faible, dans l'ordre où guildery.conf les applique :
- `instance` « instance.conf:<ligne> » : instance.conf de la v1 (`instance_conf()`, sourcé en dernier) pose la clé, à sa dernière ligne ;
- `env` « env <CLÉ> » : la ligne de guildery.conf est en `${CLÉ:-…}` et l'environnement de la PASSERELLE la pose, non vide ;
- `core` « guildery.conf:<ligne> » : la première ligne `^CLÉ=` du guildery.conf du code.
"""
from __future__ import annotations

import os
import re

from . import v1
from .models import EffectiveSettingsView, SettingKeyView, SettingsSchemaView, SettingValueView

SCHEMA_VERSION = 1


def _key(key: str, label: str, doc: str, type: str = "string", **extra) -> SettingKeyView:
    return SettingKeyView(key=key, type=type, label=label, doc=doc, effect="restart", layers=["instance"], risk="low",
                          produced=True, group="general", **extra)


# L'onglet Général, dans l'ordre affiché.
GENERAL: tuple[SettingKeyView, ...] = (
    _key("INSTANCE_NAME", "Nom de l'instance", "Affiché dans la barre latérale, l'accueil et les titres d'onglet de la console."),
    _key("INSTANCE_TAGLINE", "Accroche", "La ligne sous le nom de l'instance ; vide : aucune."),
    _key("PRODUCT_NAME", "Produit", "Le nom du produit, repris dans les prompts de la console."),
    _key("PRODUCT_PITCH", "Le produit en une phrase", "Reprise dans les prompts de la console, après le nom du produit."),
    _key("INKLYNE_REPO", "Dépôt du produit", "Le dépôt GitHub du produit (owner/name) : ses issues, ses PRs, ses releases."),
    _key("INKLYNE_DIR", "Checkout du produit", "Le dossier local du dépôt du produit, d'où partent les worktrees des chantiers."),
    _key("RELEASE_NOTES_URL", "Notes de release", "La page publique dont le data-version dit qu'une release est en ligne."),
    _key("ENGINE_REPO", "Dépôt du moteur", "Le dépôt GitHub du moteur (owner/name), où une instance dépose ses demandes et ses PRs."),
    _key("CONSOLE_PORT", "Port de la console v1", "Le port d'écoute de bin/console.", "int"),
    _key("CONSOLE2_PORT", "Port de la console v2", "Le port d'écoute de cette console (bin/console2).", "int"),
    _key("CONSOLE2_TLS", "HTTPS de la console v2", "off : http ; auto : https si le certificat se lit ; on : https exigé.", "enum",
         enum=["off", "auto", "on"]),
)
KEYS: tuple[str, ...] = tuple(k.key for k in GENERAL)
_TYPES = {k.key: k.type for k in GENERAL}


def schema() -> SettingsSchemaView:
    return SettingsSchemaView(schema_=SCHEMA_VERSION, keys=list(GENERAL))


def _core_lines() -> dict[str, tuple[int, str]]:
    """La première ligne `^CLÉ=` de chaque clé dans le guildery.conf du code : (numéro, texte)."""
    found: dict[str, tuple[int, str]] = {}
    for n, line in enumerate((v1.CODE_ROOT / "guildery.conf").read_text().splitlines(), 1):
        key, eq, _ = line.partition("=")
        if eq and key in _TYPES and key not in found:
            found[key] = (n, line)
    return found


def _instance_lines(m) -> dict[str, int]:
    """La dernière ligne de instance.conf qui pose chaque clé : celle que bash garde, comme `instance_conf()`."""
    out: dict[str, int] = {}
    for n, line in enumerate(m.read(m.INSTANCE_CONF).splitlines(), 1):
        if hit := re.match(r"\s*([A-Za-z_]\w*)=", line):
            out[hit[1]] = n
    return out


def _from_env(key: str, line: str) -> bool:
    return line.startswith(f'{key}="${{{key}:-') and bool(os.environ.get(key))


def _typed(key: str, raw: str):
    return int(raw) if _TYPES[key] == "int" and raw.isdigit() else raw


def values() -> EffectiveSettingsView:
    m = v1.load()
    effective = v1.conf(*KEYS)
    inst, inst_at, core = m.instance_conf(), _instance_lines(m), _core_lines()
    rows, env = [], []
    for key in KEYS:
        if key in inst:
            layer, source = "instance", f"instance.conf:{inst_at[key]}"
        elif _from_env(key, core[key][1]):
            layer, source = "env", f"env {key}"
            env.append(key)
        else:
            layer, source = "core", f"guildery.conf:{core[key][0]}"
        rows.append(SettingValueView(key=key, value=_typed(key, effective[key]), layer=layer, source=source, editable=False, why="unavailable"))
    return EffectiveSettingsView(manifest="legacy", values=rows, orphans=[], envOverrides=env, obsoleteEnv=[])
