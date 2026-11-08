# Où le core câble aujourd'hui le sens des étapes, des verdicts et des artefacts d'une carte

Ticket [#133](https://github.com/jcbianic/guildery/issues/133), carte [#131](https://github.com/jcbianic/guildery/issues/131) (Notes : le core ne doit pas savoir ce que veulent dire les étapes, le board le définit). Note de recherche, 2026-11-08. Constats seulement, aucun code modifié, aucune recommandation de conception.

## 0. Base et conventions

- **Base lue** : `origin/main` à `d2f51bc` (le `main` local du checkout était périmé, la branche part de `origin/main`). Chemins depuis la réorganisation `core/`, `instance/`. Les numéros de ligne sont ceux de ce commit.
- **Fichiers visés qui n'existent pas sous leur nom** : il n'y a pas de `framing.py` côté `service/` mais `core/src/guildery/domain/framing.py` ; `card_journal.py` est `core/src/guildery/service/card_journal.py` ; la table des verbes du journal vit dans `core/src/guildery/domain/card_log.py` (lue par `card_journal`). `boardModel.ts` n'est pas le seul fichier du front à câbler des ids d'étape (§ 12).
- **Classement** pour chaque point : **C** = « ce que contient une carte » (core : sa forme, ses champs, ses lignes de journal, ses artefacts) ; **B** = « ce que veut dire une étape » (board : quelle étape existe, quand on y entre ou sort, quel verdict y est permis, quelle condition la franchit, quel libellé, quelle colonne). **C/B** = mêlé dans la même construction, dit où.
- **Lecteurs** : moteur = `core/src/guildery/` (domain, service) ; gateway = `core/console2/gateway/guildery_gateway/` ; console = `core/console2/app/`.
- Ce document complète [`inventaire-regles-transition.md`](inventaire-regles-transition.md) (ticket #89), qui détaille règle par règle les gardes de `stage.py`/`steps.py`/`boardModel.ts` et relève 15 incohérences YAML/code (I-1 à I-15 dans sa § 10). Ici l'angle est autre : **quoi est câblé et dans quel camp tombe-t-il**. Les références `I-n` renvoient à ce document.

## 1. `core/src/guildery/domain/stage.py` (245 lignes)

Lu par : `ProposalFlow._cards` (`service/proposal_flow.py` ~l.633, 664 : `stage_of`, `step_of`, `allowed_verdicts`), `steps.py` (import `SELF_WORKFLOW`, `Stage`, `step_of`, l.11-12), le test `tests/guildery/test_board_flow.py` (compare au YAML).

| Câblé | Où | Classe |
|---|---|---|
| Les neuf stages `dropped, framed, validate, go-sent, building, landing, landed, closed, rejected` (`Stage`, StrEnum) | l.41-50 | B |
| Les quatre verdicts du Directeur `go, later, reframe, close` (`Verdict`) | l.53-57 | B (le vocabulaire de verdict) |
| Le workflow de self : sept `Step(id, label)` avec leurs libellés français (`SELF_WORKFLOW`) | l.72-73 | B |
| `stage_of` : quel stage tire quel fait du journal (`close` -> CLOSED ; `landed` -> LANDED ; mère avec enfants non finis -> BUILDING ; `not framed` -> DROPPED ; `answer != go` -> FRAMED ; `ready` -> GO_SENT ; `awaiting == director and validating` -> VALIDATE ; sinon BUILDING si l'orchestrateur tourne, GO_SENT sinon) | `_orchestrated_stage` l.129-148 | B (l'ordre de ces gardes est le sens des étapes) |
| Stage d'une carte de contexte pris de sa PR (open = LANDING, merged = LANDED, closed = REJECTED), correspondance branche `== id` ou `id-…` | `_PR_STAGE` l.176, `latest_pr` l.151, `stage_of` l.179-184, `_matches` l.125 | B (le sens de `landing` pour un contexte) |
| Table stage -> ids d'étape candidats, avec repli (`go-sent` sinon `building` ; `landing` sinon `review` ; `closed` sinon `rejected`) | `_STEP_IDS` l.187-191, `step_of` l.194-201 | B (codé dans le core pour que les workflows de contextes, qui n'ont pas tous les mêmes ids, y trouvent une étape) |
| `next` : transitions par verdict (`close` toujours permis sauf terminal ; Go/Ajuster refusés en GO_SENT/BUILDING/LANDING ; refus de `later`/`reframe` sur carte archivée ; note obligatoire pour recadrer ; Ajuster en VALIDATE -> GO_SENT ; Go en VALIDATE -> GO_SENT) et leurs messages de refus en français | l.204-232 | B |
| Garde de la validation d'un visuel : `stage is VALIDATE and f.kind == "ux" and not f.children` exige `ux.pairs` puis `ux.patch` | l.227-231 | **C/B** : `kind == "ux"` est un champ de la carte (C, § 3) ; ce que la validation exige (paire avant/après, branche non vide) est la condition de l'étape (B) |
| `v1_answer` : sur une carte VALIDATE, Go devient `validate` et Ajuster devient `refuse` | l.240-245 | B (traduction verdict de board -> verdict de journal) |
| `CardFacts` : les faits d'entrée (`framed`, `kind`, `source`, `answer`, `landed`, `awaiting`, `validating`, `ready`, `orchestrator`, `children`, `children_done`, `paused`, `ux`, `prs`…) | l.101-122 | C (ce qu'une carte porte) ; les noms `validating`/`ready`/`landed` sont déjà de la sémantique d'étape |
| `UxFacts.proof`, `UxFacts.validated_patch` : remplis, jamais lus par `stage.py` | l.86-91 | C (donnée de carte) ; sans effet (I-13) |
| Mode « archived » : `RETRO_TTL_DAYS = 7`, `AUTO_SOURCES = ("retro","production","ux")`, `_archived_stage` | l.37-38, 157-169 | B (règle d'expiration par source) ; hors périmètre de #89 |
| `paused` (`operating/NO_IMPROVE`) refuse Go, Ajuster, validation | l.220-221 | B (une garde de board lue d'un interrupteur d'instance) |

Constat : `stage.py` ne lit aucun fichier (docstring l.1-4) ; le board n'y entre pas, les ids, les libellés, les gardes et les arrivées y sont des littéraux. Un seul endroit paramétrable : `step_of(stage, workflow)` prend un `workflow` (défaut `SELF_WORKFLOW`), mais ne choisit que parmi les ids de `_STEP_IDS`.

## 2. `core/src/guildery/domain/board_flow.py` (447 lignes)

Lu par : `service/board_files.py` l.17, 75 (`flow_of(got.text)`), qui sert la route `GET /api/board/{kind}/flow` de la gateway (`app.py` l.380-383, la fiche « Définition » de la console ; `FLOW_PATHS = {"self": "core/etc/board-self.yaml"}`, `domain/board_files.py` l.38) ; le test `tests/guildery/test_board_flow.py`. Aucun lecteur ne l'utilise pour décider d'une étape : `stage.py` et `steps.py` n'importent pas `flow_of`.

| Câblé | Où | Classe |
|---|---|---|
| Un lecteur de YAML minimal sans dépendance (sous-ensemble : mappings, séquences, listes en ligne, scalaires) | `read_yaml` l.48-282 | neutre (outil) |
| Le schéma d'un board : clés permises `board, mode, columns, steps` ; `mode` doit valoir `orchestrated`, seul mode accepté ; une étape a `id, label, column, optional, enters[{from, when}], exits[{to, when, verdict?}]` ; `start` est un id réservé | `flow_of` l.321-335, `_step` l.386-405, `START` l.42 | B (le format d'un board) |
| Cohérence interne : colonne -> étape connue, étape dans une colonne exactement, `exit A->B` impose `enter B from A` et inverse | `_agree` l.408-447 | B |
| `verdict` d'une sortie est une chaîne libre non vide (non vérifiée contre `Verdict`) | l.402-404 | B |
| `when` : une ligne de français, texte libre, non évaluable | docstring l.31, `_links` l.381 | B (documentation, pas garde) |

Constat : `board_flow.py` ne sait rien de `framing`, `go-sent`, etc. ; c'est le seul fichier de la liste qui ne code aucun id d'étape. Il décrit, il ne décide (le YAML dit en en-tête, l.2-3 : « il ne le pilote pas »).

## 3. `framing` : `core/src/guildery/domain/framing.py` (133 lignes) et `core/bin/lib/framing_check.py`

Lu par : `CardJournal.frame` (`service/card_journal.py` l.169 : `framing.card_faults(doc, card_id, theme_ids)`), `bin/lib/framing_check.py` (CLI), la gateway (`question_faults`, selon la docstring l.65 : « the gateway serves only a well-formed list »).

| Câblé | Où | Classe |
|---|---|---|
| Limites de caractères du cadrage : `problem` 300, `change` 400, `expected_effect` 200, `risk` 250, `evidence` 2 à 4 lignes de 220 | `LIMITS`, `EVIDENCE_*` l.18-19, `faults` l.33-48 | C (forme d'une carte) |
| `questions` : 1 à 3, chacune `{id, text, context?, options(2-4), recommendation}` avec limites | l.20-22, `question_faults` l.64-90 | C |
| Un cadrage = exactement une proposition dont l'id est celui de la carte ; champs `kind`, `title` (<= 80), `files`, `size`, `theme`, `scope`, `proof`, `design`, `minimal` | `card_faults` l.103-133 | C |
| `KINDS = ("process", "ux")` : les deux genres de carte | l.93 | **C/B** : champ de carte (C) ; mais `ux` déclenche ailleurs des portes d'étape (§ 5, § 6, § 7) |
| `SIZES = ("S","M","L")`, `SCOPE` = `instance`, `core` ou `module:<id>` | l.94, 96 | C |
| `theme` doit être dans `core/etc/improvement-themes.json` (lu par `CardJournal._theme_ids`, `card_journal.py` l.323-326) | `card_faults` l.121 | C (liste de thèmes de self, appliquée à tous les contextes) |
| `proof: {types: [str], screens: [str]}` | l.126-128 | C (déclare l'artefact attendu) ; l'effet de `proof.types` non vide est en § 5 |
| Le mot « cadrage » : l'étape `framing` n'apparaît pas dans ce fichier | | |

Constat : `framing.py` est presque entièrement « ce que contient une carte ». Il ne nomme aucune étape ni aucun verdict. Les deux champs qui portent du sens d'étape sont `kind` (`ux`) et `proof`.

## 4. `core/src/guildery/domain/verdict.py` (118 lignes)

Lu par : `bin/release-merge`, `bin/tick`, `bin/observe`, `bin/sweep` (selon la docstring l.9-13, 70-71). **Ce n'est pas le verdict d'une carte.**

| Câblé | Où | Classe |
|---|---|---|
| Verdict d'une revue Guildery sur une PR de release : `ready for Director`, `needs fixes`, `blocked by base`, `unclear`, `none`, lu par regex dans un commentaire titré `Guildery review` | `_REVIEW` l.24, `read_verdict` l.75-94, `Verdict.label` l.69-72 | hors modèle de carte (circuit de release) |
| Verdicts de console du Directeur sur une PR : `approve`, `hold`, `changes` ; `STOPS = ("hold","changes")` ; un `approve` avec une ligne `Note : ` est lu par le gouverneur | l.28-29, `merge_refusals` l.97-113, `may_merge` l.116-118 | hors modèle de carte |

Constat : `verdict.py` porte le même mot que `Verdict` de `stage.py` mais parle d'un autre objet (la PR d'une release). Les verdicts d'une **carte** sont dans `stage.py` (`Verdict`, 4 valeurs) et `card_log.py` (`VERDICTS`, 6 valeurs, § 5). Les deux listes diffèrent : `validate` et `refuse` n'existent que dans le journal.

## 5. `core/src/guildery/service/card_journal.py` (364 lignes) et `core/src/guildery/domain/card_log.py`

`card_journal.py` fait l'E/S ; les règles sont dans `card_log.py` (docstring `card_journal.py` l.4-6). Lu par : `bin/guildery card <id> <verbe>`, `ProposalFlow` (`record`, `journals`), `_tick_cards`, `_tick_land`.

| Câblé | Où | Classe |
|---|---|---|
| Les genres de ligne du journal : `armed, say, frame, ask, answer, phase, proof, build, ready, blocked, note, run, agent, check, child` | `card_log.KINDS` l.56 | **C/B** : `armed`, `say`, `note`, `run` sont du contenu de carte (C) ; `frame`, `ask`, `answer`, `build`, `ready` sont les jalons d'étape que `stage_of` consomme (B) |
| Qui écrit quoi : `_SENDER` (armed/run/child = engine ; answer = director ; note = taskmaster ; le reste = orchestrator) | `card_journal.py` l.54 | C/B |
| Les verdicts permis dans une ligne `answer` : `go, later, reframe, close, validate, refuse` | `card_log.VERDICTS` l.59 | B |
| Les phases de travail, liste fermée vérifiée à l'écriture : `cadrage, conception, plan, implémentation, revue, preuves, validation, atterrissage` | `card_log.PHASES` l.68 ; refus `card_journal.py` l.275-277 | B (noms d'étape de travail, écrits dans le journal) |
| `refusal(j, verb, …)` : quel verbe est refusé dans quel état (`ready` exige un `build` après le Go ; `validate` exige une preuve déposée depuis le Go ; `frame` refusé après le Go ; `build`/`proof`/`ready` exigent un Go ; mère sans Go) | `card_log.refusal` l.337-379 | B |
| `fold` : `awaiting`, `validating`, `validated`, `ready` dérivés des lignes (par ex. `validate`/`refuse` baissent ou lèvent `validated`) | `card_log.fold` l.254-334 | B (c'est là que « validé », « prêt » reçoivent leur sens) |
| Garde de `ready` : `proof_needed = len(proof.types) > 0 or kind == "ux"`, `proof_there` = le fichier `bridge/review/improve-<id>.md` existe | `_proof_facts` `card_journal.py` l.309-316 | **C/B** : `proof.types` est déclaré par la carte (C) ; l'obligation de preuve avant `ready` et le nom du fichier sont la condition de l'étape (B) |
| Artefacts : `DELIVERABLE_KINDS` (`.webm .mp4 .png .jpg .jpeg .gif .webp .md`), `PROOF_SUFFIXES` (+ `.txt`), dossier `bridge/review`, nom `improve-<id>.md` pour la note et `improve-<id>-<nom><suffixe>` sinon | l.47-49, 44-45, 222-240 | C (ce qu'une carte dépose) ; le préfixe `improve-` est propre à self |
| Worktree : `.worktrees/improve-<id>` sur la branche `improve-<id>` depuis `main` pour self ; pour un contexte `status == "wired"` avec `branches.tag` et `branches.pr_target`, `$PRODUCT_DIR/.worktrees/<id>-<tag>-<slug>` depuis `origin/<pr_target>` | `build` l.184-197, `_build_product` l.199-219 | B (ce qu'est « construire » pour un board) ; lit `contexts/<ctx>.json` (§ 10) |
| Interrupteurs : un `taskmaster` est refusé sous `NO_IMPROVE` ; un orchestrateur est refusé selon `limits.improve_held(flags, j.context)` (par board) | l.259-266 | B |
| Format d'identifiant de carte `[A-Za-z0-9][A-Za-z0-9_-]{0,39}` ; `MODES = ("orchestrated",)` ; `MAX_CHILDREN = 5` ; `SOURCES = (boardmaster, retro, production, ux)` ; `ORCHESTRATOR = "core/prompts/orchestrator.md"` | `card_log` l.60-65 | C |
| Codes de sortie de `bin/guildery card` : 1 inconnue, 2 invalide, 3 refusée, 4 indisponible | `CardRefused` l.84-91 | C |

Constat : le journal est le contrat entre l'orchestrateur et le moteur. Sa **forme** (lignes, champs, expéditeurs, verrou) est du côté carte. Ses **jalons** (`frame`, `ask --validate`, `answer validate/refuse`, `build`, `ready`) et leurs préconditions sont le vocabulaire d'étape de self, écrit en dur dans `card_log.py`.

## 6. `core/src/guildery/service/_tick_cards.py` (679 lignes)

Lu par : `heartbeat` (étape « 3'' cards », docstring l.1).

| Câblé | Où | Classe |
|---|---|---|
| Une carte est « vivante » si `mode == "orchestrated"`, `verdict != "close"` et pas (mère validée) ; sous `NO_IMPROVE`, seules les cartes d'un board autre que Guildery avancent | l.125-126, 108-110 | B |
| Fermeture par le tick : `close` -> `abandoned` ; mère validée -> `delivered` ; `land.ok` de `improve-<id>` -> `delivered` | `_close_finished` l.150-165 | B (ce qui termine une carte) |
| Relance (« nudge ») : une session `done` qui n'attend rien (`awaiting`, `ready`, `blocked`, `later`, `children`) est reprise | l.370-371, docstring l.27-30 | B |
| Livraison d'une carte de contexte : `_deliver` s'exécute si `j.context and j.ready and j.validated` : `git push` de la branche `<card>-<tag>-<slug>` (forme vérifiée par regex `BRANCH_SLUG`, longueur `MAX_BRANCH`), puis `gh pr create --draft --base <pr_target>` ; état dans `runtime/cards/<id>.pr.json` ; le moteur ne fusionne jamais | l.482-530, docstring l.31-34 | B (ce que veut dire « landing » pour un contexte) |
| Relais des réponses du Directeur : `answers[i].get("verdict") == "go"` bascule un mode « focus » (`operating/workers.json` `card_focus`) qui retient le Go | l.301-304 | B |
| Chemins/noms d'état : `runtime/cards/<id>.engine.json`, `.pr.json`, `.grant.json`, `CARD_BUDGET_USD`, `CARD_RUN_BUDGET_USD`, `CARD_AUTO_TRIES` | docstring, `_grants` l.~535 | C (état de la carte) / réglage |

Constat : `_tick_cards` ne nomme aucun id d'étape (`framing`, `go-sent`…) ; il lit les **faits** (`verdict`, `awaiting`, `ready`, `validated`, `context`, `children`). Mais « `ready` AND `validated` déclenche la PR de brouillon » et « `verdict == close` abandonne » sont des règles de transition de board.

## 7. `core/src/guildery/service/_tick_drive.py` (469 lignes)

Lu par : `heartbeat` (étape 5c).

Constat négatif : aucune occurrence de stage, d'id d'étape de carte, de verdict de carte (`grep` des mots `stage|step|verdict|validat|ux|landing|ready|framing|go-sent|building|delivered|proof` ne donne que des numéros d'étape de la passe, `release/`, `auto/`). Le « drive » pousse les **releases** (PR sur `release/*` et `auto/*`, lots, slots d'ouvriers : l.39, 91-100, 145-160, 204, 298-305) vers l'avant, pas les cartes. Aucun sens d'étape de carte n'y est câblé. Il est listé dans le ticket ; il reste hors du modèle de carte.

## 8. `core/src/guildery/domain/card_dag.py` (408 lignes)

Lu par : la gateway (fiche de carte, onglet DAG de la session).

| Câblé | Où | Classe |
|---|---|---|
| Les voies du DAG : `director, orchestrator, po, architect, planner, implementer, reviewer, prover, land, other` ; sous-agents par type : `card-po … card-prover` | `LANES`, `AGENT_LANES` l.31-33 | C (forme de la session d'une carte) |
| `_VERDICT` : verdict du journal -> (libellé, étape atteinte) : `go -> go-sent`, `validate -> go-sent`, `refuse -> go-sent`, `reframe -> framing`, `close -> closed`, `later -> None` | l.41-42 | B (copie des arrivées de `stage.py`/YAML) |
| Étapes atteintes par un nœud : `armed -> framing`, `frame -> awaiting-verdict`, `ask --validate -> validation`, `build -> building`, `ready -> landing`, `land.ok -> delivered`, reprise de run sur `go-sent -> building` | `build()` l.262-283, 315, 367 | B (troisième table de transitions, indépendante de `stage.py`) |
| Réponse à une question : `framing` si l'étape courante est vide, `framing` ou `awaiting-verdict` | l.293 | B |
| Libellés de phases (`cadrage -> "Cadrage"`, `revue/relecture -> "Revue"`…) pour les nœuds de retour de sous-agent | `_PHASE` l.43-44, 354-357 | B |
| Codes de sortie de `bin/land` par raison (`worktree`/`lock`/`usage` -> 1, `conflict` -> 2, `test`/`tests` -> 3) et événements `land.ok`, `land.approved`, `land.held` | `_LAND_CODE` l.40, 363-373 | C/B (le contrat de `bin/land` de self) |
| Sources de libellé des digests (« du product owner »…) | `_SOURCE` l.45-46 | C |

Constat : `card_dag.py` recode, à sa façon, quel geste mène à quelle étape ; ces arrivées s'ajoutent à celles de `stage.py` et de `steps.py` (§ 1, § 9). Il lit `card_log.entry_faults` pour la forme des lignes (C).

## 9. `core/console2/gateway/guildery_gateway/steps.py` (83 lignes)

Lu par : `state.py` (rangement des cartes), `production.py` (`merge_steps`), la gateway en général (`Snapshot.steps`).

| Câblé | Où | Classe |
|---|---|---|
| Les ids `framing, awaiting-verdict, go-sent, building, validation, delivered, closed` et `landing` en constantes | l.18, 20 | B |
| `WAIT_CAUSE = {awaiting-verdict: verdict, validation: verdict, go-sent: governor}` : qui l'étape attend | l.24 | B (aussi dupliqué dans les JSON de contextes, § 10) |
| Étape `landing` insérée après `validation` avec le libellé « En atterrissage » (absente du domaine pour self) | l.27-28 | B (I-1) |
| `STEP_OF_STAGE` : stage du domaine -> id d'étape, pour les cartes archivées | l.33 | B |
| `adjusting` : une carte `framed` dont `orch_reframing` est plus récent que le cadrage est « en recadrage » | l.36-41 | B |
| `step_of` : une carte de contexte prend l'étape de sa PR ; sinon `orch_step` ; `awaiting-verdict` + recadrage -> `framing` ; `go-sent`/`building` + `orch_ready` ou `orch_validated` -> `landing` | l.44-54 | B (surcouche de la gateway, I-1, I-3, I-10) |
| `entered_at` : quel instant compte comme l'entrée dans chaque étape (`done_at`, début de run, `ended_at`, `framed_at`, `dropped_at`) | l.63-83 | B |
| `orch_*` : champs de la carte lus (`orch_step`, `orch_ready`, `orch_validated`, `orch_reframing`) | l.50-53, 40 | C (les champs viennent de `state.py` l.314, selon le document #89) |

Constat : `steps.py` est la deuxième couche de sens, au-dessus de `stage.py` : elle ajoute l'étape `landing` et la règle de recadrage que le domaine n'a pas. Pour les contextes il prend `production.adopted` (PR GitHub) comme source de l'étape (l.48-49, 57-60).

## 10. `core/etc/board-self.yaml` (152 lignes)

Lu par : la fiche « Définition » de la console, `flow_of` (`board_flow.py`), le test `tests/guildery/test_board_flow.py`. **Il ne pilote rien** : l'en-tête dit « Ce fichier DÉCRIT et AFFICHE le board… il ne le pilote pas. Les règles vivent dans le code » (l.3-6).

| Contenu | Où | Classe |
|---|---|---|
| Trois colonnes `frame` (Cadrage), `build` (Construction), `ship` (Livraison) | l.14-23 | B |
| Huit étapes `framing, awaiting-verdict, go-sent, building, validation, landing, delivered, closed` avec libellé, colonne, `optional` (`go-sent`, `validation`) | l.25-152 | B |
| Pour chacune, `enters` / `exits` avec `when` en français ; les `exits` portent `verdict: go|reframe|close` | passim | B |
| Pas de `waitCause`, pas d'état d'attente, pas de garde évaluable, pas de condition d'artefact (la paire avant/après n'est qu'un texte `when`, l.105) | | B (texte, non exécuté) |
| Les cartes mères (`children`) et `later` n'y sont pas | I-8, en-tête l.10 | |

Constat : c'est le seul endroit où le sens des étapes est écrit dans un fichier de board, mais en prose ; le code le recopie en dur (§ 1, 8, 9, 11) et un test vérifie l'accord (l.5-6). Les 15 incohérences YAML/code existent : voir `inventaire-regles-transition.md` § 10 (I-1 à I-15).

## 11. Les deux boards JSON de production

Lus par : la gateway (`production.py`, « read-only », selon `_doc` de `tempo.json` : `core/console2/MAPPING.md` § 25) ; `CardJournal._build_product` (champs `status`, `branches.tag`, `branches.pr_target`) ; `_tick_cards._deliver`/`_wired` (cible de la PR, étiquette de branche).

### `instance/guildery/contexts/inklyne.json` (38 lignes)

| Contenu | Où | Classe |
|---|---|---|
| `workflow.steps` : neuf étapes `framing, awaiting-verdict, go-sent, building, review, validation, landing, delivered, rejected`, avec libellés (`landing` = « PR vers la release ») et `waitCause` (`verdict`, `governor`) sur trois | l.18-28 | B |
| `workflow.board` : piles `[["framing"], ["awaiting-verdict","go-sent"], ["building","review"], ["validation"], ["landing"], ["delivered"], ["rejected"]]` | l.29 | B (colonnes) ; I-13 : « jamais lu » selon #89 § 7 |
| `branches` : `from`, `pr_target` (`release/1.3.10`), `production`, `tag` (`g2`), `pr_style` | l.7-13 | B (comment une carte atterrit) |
| `merge: manual`, `board: {issues, prs}`, `intake.groups`, `train` (work, pr, base, promotion), `never` (commandes interdites) | l.14-37 | B / réglage de contexte |
| `status: wired`, `repo.github` | l.5-6 | B |
| Pas d'étape `closed` (le contexte n'a que `rejected`) ; `review` présent | l.18-28 | B (d'où le repli `_STEP_IDS`, § 1) |

### `instance/mauricio/contexts/tempo.json` (60 lignes)

| Contenu | Où | Classe |
|---|---|---|
| `workflow.steps` : neuf étapes `framing … validation, landing, delivered, closed, rejected` (`landing` = « PR vers staging »), sans `review` ; `waitCause` sur trois | l.68-79 | B |
| `workflow.board` : sept piles différentes de celles d'Inklyne (`closed`+`rejected` empilées) | l.80 | B |
| `branches` : `from`/`pr_target` = `staging`, `tag` `t1`, `production` `main`, `pr_style` ; `promotion` ; `push_allow {branch: "<id>-<tag>-<slug>", base: "branches.pr_target"}` | l.48-53, 65, 88 | B |
| `prepare`, `test` : commandes de préparation et de test du produit ; `protected_paths`, `never`, `activation_requires` | l.66-67, 89-97 | B / réglage de contexte |
| `_doc` : dit que les cartes du contexte « suivent les étapes de Self (cadrage, verdict, Go, construction, validation, atterrissage, livrée, fermée ou rejetée, sans review) » | l.40 | B (le contexte déclare suivre Self) |

Constat : les JSON déclarent **ids, libellés, `waitCause` et piles** d'un workflow ; ils ne déclarent **ni transitions, ni verdicts, ni gardes, ni artefacts d'étape**. Ils réutilisent les ids que `stage.py` code (même vocabulaire de neuf ids), et `production.py` filtre : « Une carte n'est posée que si son étape figure au workflow du contexte » (docstring l.6), `MARK` (l.41), `PR_STEP` (l.101), `merge_steps` (l.128-139, qui garde le libellé de self en cas de doublon d'id : I-12).

## 12. `core/console2/app/utils/boardModel.ts` (166 lignes), et le reste du front

Lu par : `board` de la console (rangement par sujet, couloirs, colonnes empilées, activité d'une carte).

| Câblé | Où | Classe |
|---|---|---|
| `DEFAULT_STACKS` : `[["framing","awaiting-verdict"], ["go-sent","building","validation","review"], ["landing","delivered","closed","rejected"]]` ; `SELF_STACKS` : `[…["go-sent","building","review"], ["validation","landing","delivered","closed","rejected"]]` ; `stacksFor(kind: "self" | "production", ids)` choisit l'un ou l'autre ; les étapes inconnues gardent leur colonne à la fin | l.135-145 | B (colonnes du board, doublon du YAML `columns` et de `workflow.board`) |
| `activityOf` : `awaiting-verdict`, `validation` ou `blocker`/`waitingDirector`/`orchestrated.awaiting` -> `needs-you` ; `landing` pour self sans session -> `landing-soon` ; `pending` si `sinceMin < PENDING_MIN` (0,5 min) sauf à `landing` ; `idle` | l.147-165 | B (le sens d'« attend l'humain », « va atterrir ») |
| `stageVerb` : `framing` -> libellé fixe ; sinon la phase du journal, sinon `stepLabel(step)` | l.108-112 | B |
| `PHASE_PREFIXES` et `PHASE_ORDER` : `conception, plan, implementation (build), review (revue, relecture), preuve` | l.86-95 | B (phases du journal, doublon partiel de `card_log.PHASES`) |
| `RULES` : sujet déduit du titre (`Fermeture`, `Livraison`, `Board & cartes`, `Fiche de carte`, `Quota & compte`, `Sessions`, `Console & instance`) par regex ; `NO_SUBJECT = "Autres"`, `"À classer"` | l.13-32 | C (classement d'une carte par thème, lié aux thèmes de self) |
| `Live`, `liveLine`, `burnOf` (rôle `Orchestration`, minutes, coût) | l.62-83, 125-129 | C |

Le front code les ids d'étape dans bien d'autres fichiers : 29 fichiers de `core/console2/app` et `gateway` + `core/src` (hors tests, fixtures, mocks, prototypes) contiennent `"awaiting-verdict"` ou `"go-sent"` en littéral (par exemple `utils/home.ts:17` `VERDICT_STEPS = ["awaiting-verdict","validation"]` ; `utils/cards.ts:10, 82` libellés et phrases par id ; `utils/cardGuard.ts:11` `rejected` -> `awaiting-verdict` ; `utils/cardView.ts:23, 60, 75` ; `components/card/Verdict.vue`, `StepSummary.vue`, `Head.vue`, `Hero.vue`, `QueueRow.vue`). Toutes sont de classe B.

## 13. Autres lecteurs du sens de l'étape ou de l'artefact (hors liste du ticket, rencontrés)

| Câblé | Où | Classe |
|---|---|---|
| `ProposalFlow._ux_facts` appelé seulement si `p.get("kind") == "ux" and j.validating` ; la validation d'une carte ux écrit `runtime/land.valid` avant la ligne de journal | `service/proposal_flow.py` l.619-620, 903-904 | C/B |
| `_tick_land` : porte de preuve (carte avec `proof` ou `kind == "ux"` atterrit une fois `bridge/review/improve-<slug>.md` là) et porte de validation (`kind == "ux"` attend `runtime/land.valid/<slug>`) ; notifications `preuve manquante` | `service/_tick_land.py` l.394-416 | B (conditions de l'étape `landing`) |
| `production.py` : `MARK`, `PR_STEP`, `adopted` (14 jours, PR fusionnée -> `rejected`/`delivered` selon le cas), `merge_steps` | `console2/gateway/guildery_gateway/production.py` l.41, 101, 128, 242 | B |
| `state.py` l.80-84, 119 : statuts `awaiting-verdict`/`rejected` d'une carte, `p.step == "landing"` | `console2/gateway/guildery_gateway/state.py` | B |
| `models.py` l.42, 457 : `Literal["awaiting-verdict","validated","adjusting","rejected"]`, `Literal["framing","verdict","build","review","landing",…]` | `console2/gateway/guildery_gateway/models.py` | B |

## 14. Synthèse des constats

1. **Le sens de l'étape existe sous cinq formes de code et une de fichier.** Domaine (`stage.py` : `Stage`, `_orchestrated_stage`, `next`, `_STEP_IDS`), journal (`card_log.py` : `refusal`, `fold`, `PHASES`, `VERDICTS`), DAG (`card_dag.py` : `_VERDICT` et les `step=` des nœuds), gateway (`steps.py`, `production.py`, `state.py`, `models.py`), console (`boardModel.ts`, `cards.ts`, `home.ts` et 26 autres fichiers) ; plus le YAML de self, qui décrit sans piloter, et deux JSON de contextes qui déclarent ids/libellés/`waitCause`/piles sans transitions.
2. **Ce qui relève de « ce que contient une carte »** et est déjà isolé : la forme du cadrage (`framing.py` : champs, limites, questions), la forme d'une ligne de journal et ses expéditeurs, les noms d'artefacts et leurs suffixes (`card_journal.py` l.47-49), les voies de session du DAG, les champs `orch_*`, `CardFacts`/`RunFacts`/`PrFacts`.
3. **Ce qui relève de « ce que veut dire une étape »** et est câblé dans le core : les neuf stages et leurs ids, les quatre (ou six) verdicts, l'ordre des gardes de `stage_of`, les arrivées par verdict (`next`), les refus et leurs messages, les préconditions des verbes du journal (`refusal`), les phases, `waitCause`, les colonnes, les libellés par défaut, le rôle de la PR de contexte (`LANDING`/`LANDED`/`REJECTED`), `ready AND validated` -> PR de brouillon (`_deliver`).
4. **Champs de carte qui portent du sens d'étape** : `kind == "ux"` (genre de carte, mais déclenche la porte de preuve et la porte de validation en `stage.py` l.227, `card_journal.py` l.315, `_tick_land.py` l.399/411, `proposal_flow.py` l.619/903) ; `proof.types` (déclare un artefact, mais conditionne `ready`) ; `children` (carte mère : saute le Go et la preuve).
5. **Artefacts câblés** : `bridge/review/improve-<id>.md` (note de preuve, nom lié au préfixe `improve-` de self), `bridge/review/improve-<id>-<nom>.<ext>` (livrables), `runtime/land.valid/improve-<id>`, `runtime/land.proof/`, `runtime/land.wait/`, `runtime/cards/<id>.{lock,engine.json,pr.json,grant.json}`, `memory/log/cards/<id>.jsonl`, `memory/log/proposals/<id>.json`, `core/etc/improvement-themes.json`.
6. **Deux listes de verdicts** : `Verdict` (4 : go, later, reframe, close) dans `stage.py` ; `VERDICTS` (6, plus validate et refuse) dans `card_log.py` ; la traduction est `v1_answer` (`stage.py` l.240-245). Le YAML et `board_flow` ne les valident pas (`verdict` y est une chaîne libre).
7. **Ids d'étape en commun, sans table partagée** : les JSON de contextes réutilisent les ids que le core code ; le core choisit une étape par repli (`_STEP_IDS`) quand le contexte n'a pas l'id ; `waitCause` est écrit à trois endroits (`steps.py` l.24, `inklyne.json`, `tempo.json`).
8. **Inventaire des incohérences YAML/code** : il existe (`inventaire-regles-transition.md` § 10, I-1 à I-15) ; les plus liées à la question : `landing` stage ou dérivé (I-1), arrivées nominales contre réelles (I-3, I-4, I-5), `ux` contre « changement visible » (I-7), cartes mères absentes du YAML (I-8), `workflow.board` jamais lu et `DEFAULT_STACKS` portant `review`/`rejected` (I-13), libellé de `landing` d'un contexte contre celui de self (I-12).
9. **Fichiers sans sens d'étape de carte** : `board_flow.py` (schéma seulement), `verdict.py` (PR de release), `_tick_drive.py` (releases).
