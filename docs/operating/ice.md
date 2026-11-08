# Sur la glace (on ice)

Ce qui est **conservé mais gelé** : le code reste dans le dépôt, rien ne le sert ni ne l'exécute en production, ses tests sont comptés
(sautés) pour que `bin/land` ne voie pas de test disparaître. On le dégèle pour le consulter, le comparer ou revenir en arrière.

- Rien n'est sur la glace aujourd'hui : le mécanisme (`GUILDERY_ICE`, décorateur `ice` de `core/tests/support.py`) a été retiré avec le modèle fork. Pour geler du code, le recréer.

## Retirés : les anciens scripts bash portés en Python (Directeur, 2026-11-06)

Les `bin/<nom>.bash` (23 fichiers, ≈5 900 lignes), gardés pour un retour arrière, sont supprimés. Le retour arrière est l'historique git (`git show <commit>:bin/<nom>.bash`). Les lanceurs `bin/<nom>` (shims `pyrun`) restent.

## Retiré : le modèle d'instance « fork » (Directeur, 2026-11-06)

`bin/instance-new`, `bin/instance-prs`, `bin/instance-request`, leurs services (`service/instance_new.py`, `instance_link.py`, `domain/instance.py`), leurs tests, l'étape 3' du tick (`instance-prs`), le dossier `instance/` (dépôt à part de l'instance) et `INSTANCE_PRS_EVERY_MIN` sont supprimés. Le modèle qui reste est « Roots » (`GUILDERY_INSTANCE`, `instance/<id>/`, `docs/operating/instances.md`). `ENGINE_REPO` et la lecture d'un `pr` dans un cadrage restent, à retirer avec la revue des PR d'instance de la console.

## Retirée : la console v1 (Directeur, 2026-11-06)

`bin/console` (≈8 600 lignes) et `bridge/console/` (la page, ses scripts, ses styles, ses polices), mis sur la glace le 2026-11-03, sont supprimés
avec leurs tests gelés (`core/tests/console/`, `core/tests/bin/test_console_*.py`) et ce qui ne servait qu'eux (`bin/lib/remote.py`, dont les règles vivent
dans `guildery.api.access` ; `bin/lib/mobile-audit.mjs`, l'audit de la page v1 ; le skin `operating/skins/` et `CONSOLE_SKIN`). Reste
`bridge/console/logo.png`, le logo que la passerelle sert par défaut (`core/console2/gateway/guildery_gateway/state.py` `logo`). La console v2
(`core/console2/` et sa passerelle) la remplace et `bin/passwd` en a repris le login ; l'historique git garde le code retiré.
Un Mac qui a encore l'ancien agent le retire à la main : `launchctl bootout gui/$(id -u)/app.guildery.console; rm ~/Library/LaunchAgents/app.guildery.console.plist`.
