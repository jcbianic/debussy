# Sur la glace (on ice)

Ce qui est **conservé mais gelé** : le code reste dans le dépôt, rien ne le sert ni ne l'exécute en production, ses tests sont comptés
(sautés) pour que `bin/land` ne voie pas de test disparaître. On le dégèle pour le consulter, le comparer ou revenir en arrière.

## La console v1 (décidé par le Directeur, 2026-11-03)

- **Quoi** : `bin/console` (≈8 600 lignes), `bridge/console/*` (la page, ses scripts, ses styles), et ses tests : `tests/console/*.py` (183 tests) et `tests/bin/test_console_*.py` (53 tests).
- **Pourquoi** : la console v2 (`console2/` + la passerelle Python) la remplace ; la passerelle n'importe plus `bin/console` (le module `v1.py` n'existe plus).
- **État** : débranchée : plus d'unité systemd ni d'agent launchd (supprimés, carte 2026-11-06-d4), `bin/land` ne la redémarre pas, `bin/launchd`
  ne la connaît plus ; ses tests sont **sautés par défaut**. Seul `bin/console passwd` reste utile, en attendant d'être porté : c'est le login de la v2.
  Un Mac qui a encore l'ancien agent le retire à la main : `launchctl bootout gui/$(id -u)/app.guildery.console; rm ~/Library/LaunchAgents/app.guildery.console.plist`.
- **Règle** : toute amélioration (carte, idée, proposition UX, correctif) vise la console v2 (`console2/` et sa passerelle) ; la v1 n'est ni
  modifiée ni ciblée, sauf demande explicite du Directeur (un correctif de sécurité, par exemple). Une carte dont les fichiers sont sous
  `bin/console` ou `bridge/console/` est recadrée sur la v2 ou refusée ; `theme: console` et `kind: ux` désignent la v2 (`AGENTS.md`,
  `departments/ops/charter.md`).
- **Rejouer ses tests** : `GUILDERY_ICE=1 bin/test` (ou un fichier : `GUILDERY_ICE=1 python3 -m unittest tests.console.test_page`).
  Le drapeau est `tests/support.py` (`ICE`, décorateur `ice`).
- **Dégeler** : retirer les `@ice` (ou ne plus définir `ICE`) rend ses tests à la suite normale ; rien d'autre n'est à changer.
- **La voix** : la dictée et la lecture à voix haute vivaient dans cette console ; elles sont reprises comme extension de la console v2 (branche `voice-extension`).

## Les scripts bash portés en Python

Chaque script porté garde son ancien bash : `bin/<nom>.bash` (24 fichiers, ≈5 900 lignes), exécutable, référencé par rien. Retour arrière d'un script :
`cp bin/<nom>.bash bin/<nom>` ; pour un atterrissage : `bin/land.bash <slug>`. À supprimer quand la production sera jugée stable (décision du Directeur).

## Le modèle d'instance « fork » (décidé par le Directeur, 2026-11-03)

- **Quoi** : `bin/instance-new`, `bin/instance-prs`, `bin/instance-request` (et leurs services `service/instance_new.py`, `instance_link.py`,
  `domain/instance.py`), et la page d'installation de la console v1. Leurs tests sont gelés : `tests/test_instance_new.py` (7), `test_instance_prs.py` (8),
  `test_instance_request.py` (4), `test_install.py` (7) ; `GUILDERY_ICE=1` les rejoue.
- **Pourquoi** : l'idée du fork est abandonnée. Pour l'instant tout se construit dans un seul dépôt ; à terme le cœur et les extensions seront des
  dépendances des instances. Le modèle qui reste est « Roots » (`GUILDERY_INSTANCE`, `instances/<id>/`, `operating/instances.md`).
- **Le tick** : l'étape 3' (`bin/instance-prs` toutes les 15 minutes, qui listait les PR du dépôt moteur) est maintenant un module coupable : `instance-prs`
  dans `MODULES_OFF`. Il est coupé pour l'instance `mauricio` (`instances/mauricio/instance.conf`). Le rallumer : l'ôter de `MODULES_OFF`.
- **Pas gelé** : le modèle Roots et l'instance `mauricio` (Libon Tempo), qui font tourner la production ; leurs tests (`test_roots`, `test_instance_conf`,
  `test_instance_mauricio`) restent actifs.
