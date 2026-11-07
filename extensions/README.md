# Extensions

Capacités optionnelles d'une instance (`docs/operating/extensions.md`, `core/etc/modules.json`). Un dossier par extension :

| dossier | id dans `modules.json` | contenu aujourd'hui |
|---|---|---|
| `voice/` | `voix` | `voice` (dictée et lecture à voix haute), `voice-lexicon.tsv` |
| `discord/` | `discord` | `notify`, `responder` |
| `vpn/` | `vpn` | `tls`, `serve-demo` |
| `schedule/` | `gestion-horaires` | rien encore (déclarée seulement) |

Première passe : seuls les points d'entrée et les données bougent. Des liens provisoires (`core/bin/<nom>`, `extensions/voice/voice-lexicon.tsv`) gardent les chemins historiques. Le reste de chaque extension (paquet Python `core/src/guildery/**/voice.py`, passerelle, composants Vue de la console) attend un mécanisme de plugin.
