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

## Tranche 4 — `card-57-task-master-console` (sur la 3) : la console et l'e2e
Fait : `CardTile` dessine la pastille « arrêtée » (`data-stalled`, `.cardtile__stalled` dans `app/assets/css/components/base.css`), test
présentateur dans `CardTile.test.ts` ; le rail du board dit la « Garde » (`Rail.vue`, test dans `Rail.test.ts`) ; l'aide de grammaire de
`Definition.vue` dit `[watch]` et la fonction `task-master` ; fixtures TS mises à jour (`stalled: false`, `watch: null`). La page
Organisation et l'onglet Affectations ne demandaient rien : les fonctions viennent du gateway, rien n'est en dur côté console. L'e2e
(`e2e/sessions.e2e.test.mjs`, « a card whose orchestrator rested without a word is stalled… ») attend la **minute réelle** du seuil
minimal (`stalled = "1m"`) : pas d'horloge à avancer en e2e, il dure ~64 s.
Preuves : captures dans `.claude/proof-57/` (non commitées) : `watch-1-idle.png` (avant), `watch-2-stalled.png` (pastille + rail
« Garde »), `watch-3-assignments.png` (task-veille-1, owner `board:veille`), `watch-4-lifted.png` (levée par un `progress`).

## Branches et commits (rien poussé)
Pile : `card-57-task-master` (tranche 1, 3 commits) ← `card-57-task-master-calcul` ← `card-57-task-master-garde` ← `card-57-task-master-console`.
`git log --oneline d249e0d7..card-57-task-master-console` donne les commits.

## Vérifications lancées (sorties réelles, dans l'ordre des tranches)
- T1/T2/T3 : `uv run ruff check`, `ruff format --check`, `lint-imports` (« 13 kept, 0 broken »), `mypy` (« no issues found in 194 source files »),
  `uv run pytest --cov` : T1 1702 passed, T2 1715 passed, T3 1724 passed, couverture 99,2 % (seuil 95 %).
- T4 : `pnpm lint` (sans sortie d'erreur), `pnpm test` (679 pass, 0 fail), `pnpm typecheck` (exit 0).
- e2e complet (`node --test e2e/*.e2e.test.mjs`, `DEBUSSY_HOME=<worktree> GIT_CONFIG_GLOBAL=/dev/null`, ports 3460/3461) : **88 pass, 2 fail**.
  Les 2 échecs : « the keyboard goes everywhere… » (`Control+k`, le test dit « meta is Ctrl off macOS » : on est sur macOS) et « the
  Raccourcis page… » (attend la touche « GM » ; même cause probable, plateforme). Ils ne touchent pas mon code, mais **je ne les ai pas rejoués
  sur la base `v5`** : non prouvé. Un 3ᵉ échec (« the Organisation page… », 7 agents au lieu de 6) venait de mon test, qui déclare l'agent
  `watcher` : déplacé en fin de fichier, il passe.
  `uv run debussy test` en bloc n'a pas été lancé (j'ai lancé ses étapes une à une, e2e compris) ; la pile n'est pas fusionnée avec le dernier `v5`.

## Écarts au plan et pièges
- ADR **0045** (le 0044 est pris sur v5). Le brief du task master ne nomme pas les commandes de carte (garde d'architecture : la brique Board
  ne nomme pas une brique au-dessus) : elles sont dans le message de Card.
- `card_watch` sans `since`. `card list` n'affiche pas `stalled` (il n'affiche pas l'activité) ; `card show` et le board oui.
- **Migration à renuméroter** : `origin/v5` a déjà les entrées 40 et 41 de `schema.MIGRATIONS` ; la mienne (`card.SCHEMA_V11`) est en 40 ici → 42
  à la fusion, avec sa ligne de `schema.lock`.
- **Environnement de l'e2e** : la session a `DEBUSSY_HOME` pointé sur le checkout principal ; sans `DEBUSSY_HOME=<worktree>`, l'e2e sert la
  console du checkout principal (mon premier essai l'a fait). Et `git tag` des fixtures échoue ici (« pas de message pour l'étiquette ») : lancé
  avec `GIT_CONFIG_GLOBAL=/dev/null`. Ports 3460/3461 pour ne pas heurter les e2e d'autres sessions.
- Un e2e laissé en arrière-plan sur les mêmes ports a faussé un essai (processus à moi, arrêtés par PID).

## Ce qui reste
- Fusionner la pile avec le dernier `v5` (renuméroter la migration), relancer `uv run debussy test` en entier, puis PR par tranche (non fait : demandé).
- L'escalade, les lanes, plusieurs rôles : non décidés (ADR 0045).
