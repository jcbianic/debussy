"""extensions: what a session of the instance is told to talk about its extensions with the Director (ADR 0057). The console never writes
`debussy.toml`: the session does, at the Director's word.

    brief(extensions, focus)    the subject of the session: how an extension is declared and turned on or off, how it is found, the
                                state each one has now (and why), a restart for a change to apply, and the skill that says how to edit them; `focus`: the extension it is about
                                (None: the extensions in general)
    TOPIC                       the title of a session about the extensions in general

The core names no extension: every name here is one the instance declares."""

from __future__ import annotations

from debussy.kernel.extension import Extension
from debussy.kernel.instance import FILE

TOPIC = "Les extensions"

_STATES = {"loaded": "chargée", "off": "éteinte", "absent": "absente", "failed": "en faute"}


def said(e: Extension) -> str:
    """One extension as the session reads it: its name, its state and, when it has gone wrong, why."""
    return f"`{e.name}` : {_STATES[e.state]}" + (f" ({e.why})" if e.why else "")


def title(focus: Extension | None) -> str:
    return TOPIC if focus is None else f"L'extension {focus.name}"


def brief(extensions: tuple[Extension, ...], focus: Extension | None) -> str:
    """The subject of a session of the instance on its extensions."""
    now = "\n".join(f"- {said(e)}" for e in extensions) or "- aucune : l'instance n'en déclare pas."
    parts = [
        f"Le sujet : les extensions de l'instance. Elle les déclare dans `{FILE}`, une table par extension, `[extensions.<nom>]` : la "
        "présence de la table l'active, `enabled = false` l'éteint sans effacer sa configuration, le reste de la table est sa "
        "configuration, que l'extension valide elle-même. Une extension est un paquet Python qui expose son point d'entrée (groupe "
        "`debussy.extensions`) : elle n'est trouvée que si son paquet est installé dans l'environnement de l'instance, ce qui passe par "
        "les dépendances de son `pyproject.toml`. Sa définition, telle que Debussy la lit : `debussy instance show`.",
        "Un état par extension déclarée : `chargée`, `éteinte` (`enabled = false`), `absente` (aucun paquet n'expose son point d'entrée) "
        "ou `en faute` (son import, sa fonction `wire` ou sa déclaration ne se lit pas ; la cause est dite). Une faute n'arrête pas "
        "Debussy. Cet état est celui du démarrage.",
        "Un changement n'a d'effet qu'au redémarrage. La console n'écrit jamais `debussy.toml`.",
        "L'état des extensions de l'instance maintenant :\n" + now,
    ]
    if focus is not None:
        parts.append(f"La conversation porte sur l'extension {said(focus)}, choisie par le Directeur.")
    parts.append("Le skill `manage-instance` dit comment les modifier.")
    return "\n\n".join(parts)
