# Sur la glace (on ice)

Ce qui est **conservé mais gelé** : le code reste dans le dépôt, rien ne le sert ni ne l'exécute en production, ses tests sont comptés
(sautés) pour que `bin/land` ne voie pas de test disparaître. On le dégèle pour le consulter, le comparer ou revenir en arrière.

## La console v1 (décidé par le Directeur, 2026-11-03)

- **Quoi** : `bin/console` (≈8 600 lignes), `bridge/console/*` (la page, ses scripts, ses styles), ses unités (`ops/systemd/guildery-console.service`,
  `ops/launchd/app.guildery.console.plist`), et ses tests : `tests/console/*.py` (183 tests) et `tests/bin/test_console_*.py` (53 tests).
- **Pourquoi** : la console v2 (`console2/` + la passerelle Python) la remplace ; la passerelle n'importe plus `bin/console` (le module `v1.py` n'existe plus).
- **État** : l'agent launchd de la console v1 est désinstallé sur cette machine ; ses tests sont **sautés par défaut**.
- **Rejouer ses tests** : `GUILDERY_ICE=1 bin/test` (ou un fichier : `GUILDERY_ICE=1 python3 -m unittest tests.console.test_page`).
  Le drapeau est `tests/support.py` (`ICE`, décorateur `ice`).
- **Dégeler** : retirer les `@ice` (ou ne plus définir `ICE`) rend ses tests à la suite normale ; rien d'autre n'est à changer.
- **La voix** : la dictée et la lecture à voix haute vivaient dans cette console ; elles sont reprises comme extension de la console v2 (branche `voice-extension`).

## Les scripts bash portés en Python

Chaque script porté garde son ancien bash : `bin/<nom>.bash` (24 fichiers, ≈5 900 lignes), exécutable, référencé par rien. Retour arrière d'un script :
`cp bin/<nom>.bash bin/<nom>` ; pour un atterrissage : `bin/land.bash <slug>`. À supprimer quand la production sera jugée stable (décision du Directeur).

## Pas gelé

Le modèle d'instance « fork » (`bin/instance-new`, `instance-prs`, `instance-request`) : en attente de décision (voir operating/instances.md).
