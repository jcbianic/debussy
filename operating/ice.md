# Sur la glace (on ice)

Ce qui est **conservé mais gelé** : le code reste dans le dépôt, rien ne le sert ni ne l'exécute en production, ses tests sont comptés
(sautés) pour que `bin/land` ne voie pas de test disparaître. On le dégèle pour le consulter, le comparer ou revenir en arrière.

- **Rejouer les tests gelés** : `GUILDERY_ICE=1 bin/test` (ou un fichier : `GUILDERY_ICE=1 python3 -m unittest tests.test_instance_new`).
  Le drapeau est `tests/support.py` (`ICE`, décorateur `ice`).
- **Dégeler** : retirer les `@ice` (ou ne plus définir `ICE`) rend ses tests à la suite normale.

## Les scripts bash portés en Python

Chaque script porté garde son ancien bash : `bin/<nom>.bash` (24 fichiers, ≈5 900 lignes), exécutable, référencé par rien. Retour arrière d'un script :
`cp bin/<nom>.bash bin/<nom>` ; pour un atterrissage : `bin/land.bash <slug>`. À supprimer quand la production sera jugée stable (décision du Directeur).

## Le modèle d'instance « fork » (décidé par le Directeur, 2026-11-03)

- **Quoi** : `bin/instance-new`, `bin/instance-prs`, `bin/instance-request` (et leurs services `service/instance_new.py`, `instance_link.py`,
  `domain/instance.py`). Leurs tests sont gelés : `tests/test_instance_new.py` (7), `test_instance_prs.py` (8), `test_instance_request.py` (4) ;
  `GUILDERY_ICE=1` les rejoue. La page d'installation de la console v1 et ses tests (`test_install.py`) sont partis avec la v1 (ci-dessous).
- **Pourquoi** : l'idée du fork est abandonnée. Pour l'instant tout se construit dans un seul dépôt ; à terme le cœur et les extensions seront des
  dépendances des instances. Le modèle qui reste est « Roots » (`GUILDERY_INSTANCE`, `instances/<id>/`, `operating/instances.md`).
- **Le tick** : l'étape 3' (`bin/instance-prs` toutes les 15 minutes, qui listait les PR du dépôt moteur) est maintenant un module coupable : `instance-prs`
  dans `MODULES_OFF`. Il est coupé pour l'instance `mauricio` (`instances/mauricio/instance.conf`). Le rallumer : l'ôter de `MODULES_OFF`.
- **Pas gelé** : le modèle Roots et l'instance `mauricio` (Libon Tempo), qui font tourner la production ; leurs tests (`test_roots`, `test_instance_conf`,
  `test_instance_mauricio`) restent actifs.

## Retirée : la console v1 (Directeur, 2026-11-06)

`bin/console` (≈8 600 lignes) et `bridge/console/` (la page, ses scripts, ses styles, ses polices), mis sur la glace le 2026-11-03, sont supprimés
avec leurs tests gelés (`tests/console/`, `tests/bin/test_console_*.py`) et ce qui ne servait qu'eux (`bin/lib/remote.py`, dont les règles vivent
dans `guildery.api.access` ; `bin/lib/mobile-audit.mjs`, l'audit de la page v1 ; le skin `operating/skins/` et `CONSOLE_SKIN`). Reste
`bridge/console/logo.png`, le logo que la passerelle sert par défaut (`console2/gateway/guildery_gateway/state.py` `logo`). La console v2
(`console2/` et sa passerelle) la remplace et `bin/passwd` en a repris le login ; l'historique git garde le code retiré.
Un Mac qui a encore l'ancien agent le retire à la main : `launchctl bootout gui/$(id -u)/app.guildery.console; rm ~/Library/LaunchAgents/app.guildery.console.plist`.
