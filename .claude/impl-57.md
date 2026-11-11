# Implémentation — carte 57 « Task Master »

Pile de 4 tranches, rien poussé. L'ADR est le **0045** (le 0044 est pris sur v5 : « la demande »).
Décisions du Directeur : `unstarted` compté arrêtée ; `stalled` obligatoire ; pas de plafond de task masters ; `ended_at` vérifié après relève et testé.

## Tranche 1 — `card-57-task-master` : grammaire `[watch]` et poste
Fait : `TASK_MASTER` dans `FUNCTIONS`, `Watch`, `Definition.watch`, grammaire `[watch]` (master, stalled obligatoire, pool 1–20 défaut 5),
`prompts.task_master`, `CycleRules.watch()`, `BoardView.watch`, docs (ADR 0045, glossaire Task master + Stalled, `self.toml`).
Écart : le brief du task master ne nomme aucune commande de carte (`test_a_brick_names_no_command_of_a_brick_above_it`) : les
commandes viendront du message de Card (tranche 3). Le plan disait « `debussy card relaunch` » dans le prompt de Board.
