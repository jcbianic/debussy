# Extensions

Capacités optionnelles d'une instance (`docs/operating/extensions.md`, `core/etc/modules.json`). Un dossier par extension :

| dossier | id dans `modules.json` | contenu aujourd'hui |
|---|---|---|
| `voice/` | `voix` | `voice` (dictée et lecture à voix haute), `voice-lexicon.tsv` |
| `discord/` | `discord` | `notify`, `responder` |
| `vpn/` | `vpn` | `tls`, `serve-demo` |
| `schedule/` | `gestion-horaires` | rien encore (déclarée seulement) |

Première passe : les points d'entrée et les données. Deuxième passe (voix) : le paquet Python de l'extension vit dans `extensions/<nom>/src/guildery_<nom>/` (`guildery_voice` : `speakable`, `workers`, `service`) ; il dépend du cœur (`guildery`), jamais l'inverse ; la passerelle (`bin/gateway`, `conftest.py`, `pyproject.toml`) met `extensions/*/src` sur le PYTHONPATH. Des liens provisoires (`core/bin/<nom>`, `extensions/voice/voice-lexicon.tsv`) gardent les chemins historiques. Le reste de chaque extension (`core/console2/gateway/guildery_gateway/voice.py`, relais et composants Vue de la console, Python de discord et vpn encore dans `core/src/guildery/`) attend un mécanisme de plugin.
