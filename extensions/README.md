# Extensions

Capacités optionnelles d'une instance (`docs/operating/extensions.md`, `core/etc/modules.json`). Un dossier par extension :

| dossier | id dans `modules.json` | contenu aujourd'hui |
|---|---|---|
| `voice/` | `voix` | `voice` (dictée et lecture à voix haute), `voice-lexicon.tsv`, `src/guildery_voice/` (dont `gateway.py`, ses routes), `tests/`, `docs/` (études) |
| `vpn/` | `vpn` | `tls`, `serve-demo` |
| `schedule/` | `gestion-horaires` | rien encore (déclarée seulement) |

Première passe : les points d'entrée et les données. Deuxième passe (voix) : le paquet Python de l'extension vit dans `extensions/<nom>/src/guildery_<nom>/` (`guildery_voice` : `speakable`, `workers`, `service`) ; il dépend du cœur (`guildery`), jamais l'inverse ; la passerelle (`bin/gateway`, `conftest.py`, `pyproject.toml`) met `extensions/*/src` sur le PYTHONPATH. Des liens provisoires (`core/bin/<nom>`, `extensions/voice/voice-lexicon.tsv`) gardent les chemins historiques. Troisième passe (vpn) : `extensions/vpn/src/guildery_vpn/` (`tls`, `demo`, `cli/tls`, `cli/serve_demo`), l'unité `guildery-serve-demo.service` et les tests. Les lanceurs `tls` et `serve-demo` passent par `core/bin/lib/pyrun module:guildery_vpn.cli.<nom>` (la forme `module:` ; `pyrun` met `core/src` et chaque `extensions/*/src` sur le PYTHONPATH).
Ce que le vpn laisse au cœur : le juge d'accès (`api/access.py`, `service/remote_audit.py`, `REMOTE_DEVICES`/`LAN_NET` de `guildery.conf`), que la passerelle applique que l'extension soit installée ou non ; le TLS de la console v2 (`server/gateway/tls.ts`, `CONSOLE2_TLS`), qui lit seulement un certificat et une clé.

Quatrième passe (voix, côté passerelle) : `extensions/<nom>/src/guildery_<nom>/gateway.py` (`register(ctx)`) sert les routes de l'extension par `guildery_gateway/plugins.py` ; une extension absente, coupée (`MODULES_OFF`) ou cassée n'a pas de routes (404). Les drapeaux et phrases viennent de `modules.json` (`contract.turn`, `messages`), les clés de conf d'une section de `instance/<id>/instance.conf` (voir `docs/operating/extensions.md`). Le reste (relais et composants Vue de la console, Python de discord) attend la passe suivante.

## Les tests d'une extension
`extensions/<nom>/tests/` (avec un `__init__.py`) : `bin/test` les découvre avec ceux du cœur, sous le nom pointé `extensions.<nom>.tests.test_x` (la racine de l'arbre est le niveau haut ; le cœur reste `tests.…`, donc aucune collision de noms). Ils importent `tests.support` du cœur, et le paquet de l'extension arrive par le PYTHONPATH de l'unité (la racine, `core/src`, chaque `extensions/*/src`). `bin/test --fast` lance les tests d'une extension dès qu'un fichier de `extensions/<nom>/` change ; pour du code du cœur que ces tests exercent, `core/tests/impact.json` nomme les fichiers `extensions/<nom>/tests/test_x.py`. `core/tests/test_extension_tests.py` exige, pour chaque extension de `modules.json` qui a des fichiers, un dossier `tests/` ou une exemption écrite avec sa raison. Détail : `docs/operating/extensions.md`.
