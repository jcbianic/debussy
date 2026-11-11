# Implémentation — carte 57 « Task Master »

Pile de 4 tranches, rien poussé. L'ADR est le **0045** (le 0044 est pris sur v5 : « la demande »).
Décisions du Directeur : `unstarted` compté arrêtée ; `stalled` obligatoire ; pas de plafond de task masters ; `ended_at` vérifié après relève et testé.

## Tranche 1 — `card-57-task-master` : grammaire `[watch]` et poste
Fait : `TASK_MASTER` dans `FUNCTIONS`, `Watch`, `Definition.watch`, grammaire `[watch]` (master, stalled obligatoire, pool 1–20 défaut 5),
`prompts.task_master`, `CycleRules.watch()`, `BoardView.watch`, docs (ADR 0045, glossaire Task master + Stalled, `self.toml`).
Écart : le brief du task master ne nomme aucune commande de carte (`test_a_brick_names_no_command_of_a_brick_above_it`) : les
commandes viendront du message de Card (tranche 3). Le plan disait « `debussy card relaunch` » dans le prompt de Board.

## Tranche 2 — `card-57-task-master-calcul` (sur la 1) : « arrêtée » calculée par Card
Fait : `Watch.stalls` (pur, `STOPPED = idle|failed|unstarted`), `Doing.stalled`, `CycleRules.doing(spoke=)`, `CycleRules.watched` et
`.kinds`, `CardStore.spoken`, `CardActivity.stalled` (page, board), `card show` dit `stalled`. « Expliquée » = une ligne `progress` **ou**
d'un genre déclaré par le type, écrite après l'arrêt (`since`). Tests : `domain/tests/test_card_stalled.py` (12 cas dont la relève :
`ended_at` de la nouvelle session, vérifié), `cli/tests/test_card_cli.py`.
Écart : `card list` n'affiche pas l'activité, donc seul `card show` dit `stalled`. `question` : voir ADR (genre déclaré, déjà `awaits`).
Vérifié : `ended_at` après relève = celui de la session courante (test vert) ; si la nouvelle session n'a pas encore couru, `since` = `started_at`.
