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

## Tranche 3 — `card-57-task-master-garde` (sur la 2) : la garde, le pool et le message
Fait : `card.SCHEMA_V11` (entrée **40**, ligne dans `schema.lock`) : `card_watch(card_id, watcher)` et `card_watch_told(card_id, since)` ;
store : `watched`, `watch_told`, `set_watch`, `clear_watch` ; service : `_watch` dans `sweep` après `_stage`, `_tell_agent` factorisé
(partagé avec `_stage`, qui s'en trouve plus court). Tests : `domain/tests/test_card_watch.py` (7 arrêtées / pool 5 → 5 et 2 ; rejouer ne
double rien ; redit au nouvel arrêt, même gardien ; expliquée → non dite ; carte finie ou archivée libère sa place ; pause → dit à la
passe suivante ; board sans `[watch]` → personne).
Écarts : `card_watch` n'a pas de colonne `since` (inutile : la garde dure jusqu'à la fin de la carte). Le `_watch` lit les cartes par
`on_board` (l'activité y est déjà calculée avec l'horloge de Card).
**Risque de fusion** : `origin/v5` a déjà les migrations 40 et 41 (agent.SCHEMA_V7, V8) : ma migration devra être renumérotée **42** (et sa
ligne dans `schema.lock`) quand la pile sera fusionnée avec `v5`.
