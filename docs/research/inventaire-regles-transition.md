# Inventaire des règles de transition, de verdict et de refus du board `self`

Ticket [#89](https://github.com/jcbianic/guildery/issues/89), effort [#88](https://github.com/jcbianic/guildery/issues/88) « Carte : contrat du workflow YAML ». Note de recherche, 2026-11-07. Aucun code modifié.

## 0. Périmètre, base lue, conventions

- **Base** : `origin/main` à `ed51573` (« Réorganise l'arbre en core/, extensions/, instance/ et docs/ (#82) »). Le `main` local est périmé (`e6d23d5`), la branche part donc de `origin/main`. Les trois fichiers visés sont identiques (renommage pur, `R100`) à l'arbre précédent `5f1f379`. Seuls les chemins ont changé, les numéros de ligne cités sont ceux d'aujourd'hui.
- **Chemins** (nouveaux, depuis `#82`) :
  - `core/src/guildery/domain/stage.py` (cité « stage.py »)
  - `core/console2/gateway/guildery_gateway/steps.py` (« steps.py »)
  - `core/console2/app/utils/boardModel.ts` (« boardModel.ts »)
  - `core/etc/board-self.yaml` (« le YAML », ex-`operating/board-self.yaml`)
  - `core/src/guildery/domain/board_flow.py`, `card_log.py`, `core/src/guildery/service/proposal_flow.py`, `core/console2/MAPPING.md`
  - `instance/*/contexts/*.json` (ex-`instances/`)
  - Les docstrings du YAML et de plusieurs fichiers citent encore les anciens chemins sans `core/` (voir incohérence I-13).
- **Hors périmètre, non inventorié** : le mode archivé/legacy (`_archived_stage`, `AUTO_SOURCES`, `RETRO_TTL_DAYS`, `STEP_OF_STAGE` pour les cartes sans `orch_step`, le chemin `_adopt`), `operating/pipeline.json`, `workflows.json`.
- **Vocabulaire** : « stage » = l'état du domaine (`Stage`), « étape » = l'id d'étape du board (`framing`, `awaiting-verdict`, `go-sent`, `building`, `validation`, `landing`, `delivered`, `closed`). Le domaine ne connaît pas `landing` pour self : c'est une surcouche de la passerelle (I-1).
- **Verdict de faisabilité**, par règle : **G** = exprimable comme garde sur faits nommés (booléens, énumérations, comparaisons) ; **G\*** = exprimable, à condition qu'un fournisseur de faits calcule un fait dérivé (il reste du code, mais du côté « faits », pas du côté « règle ») ; **C** = resterait du code (raison dite).

## 1. Le pipeline des faits (d'où viennent les entrées des règles)

Aucune des trois cibles ne lit un fichier. `stage.py` reçoit un `CardFacts` ; la passerelle reçoit des champs `orch_*` posés sur la carte.

1. `card_log.fold` (`card_log.py` l.254-334) plie le journal `memory/log/cards/<id>.jsonl` en `Journal` : `verdict`, `verdict_at`, `go_at`, `awaiting`, `validating`, `validated`, `ready`, `built_at`, `proofs`, `blocked`, `phase`, `open_questions`, `reframing`, `reframing_at`, `children`, `parent`, `context`, `source`, `last_at`.
2. `ProposalFlow._cards` (`proposal_flow.py` l.~560-665) construit un `CardFacts` par carte à partir de ce `Journal`, du fichier de cadrage `memory/log/proposals/<id>.json`, de la dernière session `card-<id>`, de `land.ok`, des PR GitHub du contexte et de l'interrupteur `operating/NO_IMPROVE`. Il appelle `stage_of`, `step_of` et `allowed_verdicts` (l.633, 664).
3. `state.py` (l.314) recopie sur la carte `orch_step` (l'étape du domaine), `orch_ready`, `orch_validated`, `orch_reframing`, `orch_awaiting`, `orch_validating`, `orch_phase`, `orch_agents`, `orch_held`. `steps.py` lit ces champs.
4. `boardModel.ts` ne voit que `card.step` (déjà calculée) et des drapeaux de vue.

Conséquence : la **règle** est répartie en trois couches (domaine, surcouche passerelle, rangement frontend) et la **fabrication des faits** en deux (`card_log.fold`, `ProposalFlow._cards`). Un contrat YAML générique doit fixer lesquelles sont « faits » et lesquelles sont « garde ».

## 2. `stage.py` : règles de stage (mode orchestré)

Ordre = priorité (la première qui correspond gagne). Source : `_orchestrated_stage` (l.129-148) puis `stage_of` (l.179-184).

| # | Condition exacte | Faits lus | Départ -> arrivée | Verdict |
|---|---|---|---|---|
| S1 | `answer == "close"` | `answer` = `Journal.verdict` (dernier `go\|later\|reframe\|close`) | tout -> `closed` | G |
| S2 | `landed` | `landed` : `land.ok` de `improve-<id>` postérieur à `Journal.built_at` (`landed_ts`, `proposal_flow.py` l.590 ; toujours faux pour une carte de contexte) ; mère : `children > 0 ∧ validated` vaut `landed` à `last_at` (l.~605) | -> `landed` (`delivered`) | G\* (le fait `landed` est une comparaison de dates entre événements de deux sources) |
| S3 | `children > 0 ∧ children_done < children` | `children` = `len(Journal.children)`, `children_done` = enfants dont le verdict est `close` ou qui ont un `landed_ts` | -> `building` (carte mère, « ne prend que close ») | G\* (`children_done` est un agrégat sur d'autres cartes) |
| S4 | `children > 0 ∧ awaiting == "director" ∧ validating` | idem + `Journal.awaiting`, `Journal.validating` | -> `validate` | G |
| S5 | `¬framed` | `framed` : un fichier `proposals/<id>.json` du nom de la carte existe (`bool(p)`, `proposal_flow.py` l.628) | -> `dropped` (étape `framing`) | G\* (existence de fichier) |
| S6 | `answer != "go"` (None, `later`, `reframe`) | `answer` | -> `framed` (`awaiting-verdict`) | G |
| S7 | `ready` | `Journal.ready` : le dernier de `build\|ready\|blocked` est `ready`, postérieur au dernier `go` et au dernier `refuse`/`reframe`, avec un `go` (`card_log.py` l.327) | -> `go-sent` (le tick l'atterrit ; la passerelle montre `landing`, G3) | G |
| S8 | `awaiting == "director" ∧ validating` | idem S4 | -> `validate` | G |
| S9 | `orchestrator.status == "running"` | `orchestrator` = dernière session `card-<id>` (`RunFacts.status` ∈ `running\|done\|failed\|lost\|stopped`) | -> `building`, sinon `go-sent` | G |
| S10 | Carte de **contexte de production** ∧ `mode == orchestrated` ∧ stage propre ≠ `closed` ∧ une PR « de la carte » existe (`stage_of` l.182-183) | `context`, `prs` (head, state, at) ; `latest_pr` (l.151) = la plus récente dont la tête est `<id>` ou `<id>-…` et dont l'état est `open\|merged\|closed` | -> `landing` (PR ouverte) / `landed` (fusionnée) / `rejected` (fermée) | G\* (le choix de « la dernière PR de la carte » est un calcul, d'où un fait `pr_state ∈ {none, open, merged, closed}`) |

Remarques de forme :

- S7 passe **avant** S8 : une carte `ready` qui porte une demande de validation ouverte est `go-sent`, pas `validate`. En pratique le journal range la validation avant `ready`, mais la priorité est implicite et testable (I-9).
- Les faits `answer_at`, `framed_week_end`, `now`, `source`, `landed` (hors S2), `ux.*` ne servent pas aux stages orchestrés (`now`, `framed_week_end`, `source` ne servent qu'au legacy).
- Table stage -> étape (`_STEP_IDS` l.187-191, `step_of` l.194-201) : `dropped -> framing`, `framed -> awaiting-verdict`, `validate -> validation|awaiting-verdict`, `go-sent -> go-sent|building`, `building -> building`, `landing -> landing|review`, `landed -> delivered`, `closed -> closed|rejected`, `rejected -> rejected|closed`. Pour chaque stage, la première étape que le workflow possède. C'est une règle de **repli** déjà déclarative, donc **G** (liste de candidats ordonnée par stage), sauf que `SELF_WORKFLOW` (l.72-73) est une liste Python de 7 étapes qui duplique le YAML.

## 3. `stage.py` : verdicts et refus (`next`, `allowed_verdicts`, `v1_answer`)

`next(f, verdict, note)` (l.204-232) retourne le stage d'arrivée ou un `Refused(reason, kind)`. Les gardes se lisent dans l'ordre du code. `stage` = `stage_of(f)`.

| # | Condition exacte | Faits lus | Départ -> arrivée / refus | Verdict |
|---|---|---|---|---|
| V1 | `stage ∈ {landed, closed, rejected}` | stage | refus `conflict` « déjà livrée ou fermée », **y compris pour `later`** | G |
| V2 | `verdict == close` | verdict | tout autre stage -> `closed` (pour `dropped`, `framed`, `validate`, `go-sent`, `building`, `landing`). **Autorisé en pause** | G |
| V3 | `stage ∈ {go-sent, building, landing}` (et verdict ≠ close) | stage | refus `conflict` « déjà tranchée » | G |
| V4 | `stage == dropped` (et verdict ≠ close) | stage | refus `conflict` « pas encore cadrée » | G |
| V5 | `verdict == later` | verdict | `framed` -> `framed`, `validate` -> `validate` (« laisse la carte où elle est »). **Autorisé en pause**, sans note | G (mais voir I-5 : l'arrivée réelle n'est pas `stage`) |
| V6 | `paused` (go ou reframe) | `paused` = `operating/NO_IMPROVE` existe ; motif = 1re ligne du fichier (`switches.refusal`, substitué dans `decide` l.~384) | refus `conflict` « auto-amélioration en pause (operating/NO_IMPROVE) » | G\* (le motif est une donnée du fichier) |
| V7 | `verdict == reframe ∧ note.strip() == ""` | note | refus **`invalid`** : « une note est requise pour recadrer » (stage `framed`) ou « … pour refuser : ce qui ne va pas, pour sa session » (stage `validate`) | G |
| V8 | `verdict == reframe` (note présente) | stage | `framed` -> `framed` (la passerelle l'affiche `framing`, G2) ; `validate` -> `go-sent` | G |
| V9 | `verdict == go ∧ stage == validate ∧ kind == "ux" ∧ children == 0 ∧ ux.pairs == 0` | `kind` (cadrage), `ux.pairs` (nombre de paires `improve-<id>-*-avant/-apres` livrées dans `bridge/review`, `_ux_facts` l.860) | refus `invalid` (« pas de paire avant/après déposée … ») | G\* (`pairs` : décompte de fichiers) |
| V10 | idem V9 avec `ux.pairs > 0 ∧ ux.patch == ""` | `ux.patch` = patch id de `improve-<id>` contre `main` (`_branch_patch`, git) | refus `conflict` « sa branche est introuvable ou vide » | G\* (empreinte git) |
| V11 | sinon `go` | - | `framed` -> `go-sent` ; `validate` -> `go-sent` (le Go de validation) | G |

- `allowed_verdicts` (l.235-237) n'est pas une règle : c'est `next` essayé pour chaque verdict avec la note « x ». Un contrat où chaque sortie porte `guard` et `verdict` donne `allowed_verdicts` gratuitement (**G**).
- `v1_answer` (l.240-245) : table de traduction `validate` : `go -> "validate"`, `reframe -> "refuse"`, sinon l'identité. **G** (une `answer_as` par sortie). Effet de bord dans `ProposalFlow._answer` (l.896-911) : pour `validate` sur une carte `kind == "ux"` sans enfants, `runtime/land.valid/improve-<id>` est écrit **avant** la ligne de journal (`_validate`). Cet effet de bord **resterait du code** (action, pas garde).
- Autres refus de `decide` (`proposal_flow.py` l.356-395), hors `stage.next` :
  - verdict inconnu -> `invalid`
  - `where` fourni avec autre chose que `go` -> `invalid`
  - id introuvable ou plus long que `ID_MAX` -> `invalid`
  - `where != local` sur une carte orchestrée -> `invalid`
  - le message « pause » remplacé par le motif du fichier
  - tout refus dont `reason` contient « note est requise » est `invalid`, **tous les autres sont `conflict`** (I-6)
  - Écriture au journal : `card_log.refusal(j, "answer")` refuse `carte fermée` (`verdict == close`) et `question déjà répondue ou inconnue`. Garde sur faits (`j.verdict`, `j.open_questions`) mais dans un troisième endroit (**G**).
- Refus d'**armement** (`idea`, l.~400-440), qui précèdent l'entrée `framing` : idée vide, contexte invalide, pause (`conflict`), contexte non câblé (`status != wired`), prompt `core/prompts/orchestrator.md` absent, doublon < 5 min. Ce sont des gardes sur faits (`paused`, `ctx.wired`, fichier présent, `delta t`), **G\*** sauf le doublon (état temporel, **C**).

## 4. `steps.py` : la surcouche passerelle (étape affichée)

Source : `step_of` (l.44-54), `adjusting` (l.36-41), `pr_of` (l.57-60). Elle écarte l'étape du domaine :

| # | Condition exacte | Faits lus | Départ -> arrivée | Verdict |
|---|---|---|---|---|
| G1 | `context != "" ∧ c.stage != "closed" ∧ production.adopted(id, context)` | PR GitHub adoptée : tête `<id>-<tag>-…` si le contexte a un `tag`, sinon `<id>` ou `<id>-…` ; la plus récente ; son étape `landing\|delivered\|rejected` | -> étape de la PR | G\* (fait `pr_step`) |
| G2 | `orch_step == "awaiting-verdict" ∧ adjusting(c)` avec `adjusting` = `c.stage == "framed" ∧ orch_reframing = (kind, t) ∧ kind ∈ {answer, reframe} ∧ parse(t)` | `Journal.reframing` / `reframing_at` : posé par un `answer` à une question du dernier `frame` (« answer ») ou un `reframe` (« reframe »), effacé par `frame`, `go`, `later`, `close` | `awaiting-verdict` -> `framing` | G (le fait `reframing` est un plié de journal) |
| G3 | `orch_step ∈ {go-sent, building} ∧ (orch_ready ∨ orch_validated)` | `Journal.ready`, `Journal.validated` (levé par `answer validate`, baissé par `refuse`, `reframe`, `go`, nouveau `ask --validate`) | `go-sent`/`building` -> `landing` | G |
| G4 | sinon `orch_step` | étape du domaine | inchangée | - |

Un seul `step` est servi ; `landing` n'existe pas comme `Stage` pour self. `STEPS` (l.29) = `SELF_WORKFLOW` + `landing` insérée après `validation` avec le libellé « En atterrissage » (l.27). `WAIT_CAUSE` (l.24) : `awaiting-verdict` et `validation` -> `verdict`, `go-sent` -> `governor` (**G** : attribut d'étape).

`entered_at` (l.63-79) : « depuis quand la carte est dans l'étape ». Autre ensemble de règles dures, mais d'affichage (horodatage) : `framing` recadré -> `reframing_at` ; `delivered|closed` -> `done_at` ; orchestrée en `building|go-sent` -> `reply.at` ou `run.started_at` ; `go-sent|landing` -> `run.ended_at` ou `reply.at` ; `validation` -> `run.ended_at` ou `reply.at` ; `awaiting-verdict` -> `framed_at` ; sinon `dropped_at`. **G\*** si le contrat déclare `since: <fait horodaté>` par étape ; sinon **C**.

`detail.py` `_passes` (l.~38-98) reconstruit l'**historique des passages** par étape à partir de `reply`, `runs`, `framed_at`, `done_at` et `reframe_at`, avec ses propres règles (VERDICT ferme au `go|close`, `go-sent` entre deux runs, `building` entre `started_at` et `ended_at`, `landing`/`delivered` à `done_at`). C'est une **seconde copie** de la machine, en rétro-calcul : un contrat doit dire si l'historique vient des événements d'entrée/sortie ou reste recalculé.

## 5. `boardModel.ts` : `SELF_STACKS` et ce qui est en dur côté frontend

- `SELF_STACKS` (l.138) : `[framing, awaiting-verdict] | [go-sent, building, review] | [validation, landing, delivered, closed, rejected]`. Les ids inconnus du workflow sont ignorés (`stacksOf` l.140-144), et les étapes oubliées reçoivent une colonne chacune à la fin.
- `DEFAULT_STACKS` (l.135), utilisé pour **tous les contextes de production** : `[framing, awaiting-verdict] | [go-sent, building, validation, review] | [landing, delivered, closed, rejected]`.
- Le YAML déclare 3 colonnes `frame | build | ship` (`framing, awaiting-verdict` | `go-sent, building` | `validation, landing, delivered, closed`) : même partition que `SELF_STACKS` une fois filtrée par les étapes de self (`review`, `rejected` n'en sont pas). `tests/guildery/test_board_flow.py` l.271-323 le vérifie en lisant le TypeScript comme du texte. Verdict **G** : la colonne est déjà dans le YAML, `SELF_STACKS` est une copie à supprimer.
- **Les `workflow.board` des fichiers de contexte ne sont lus par personne** (voir § 7) : les boards de production retombent sur `DEFAULT_STACKS`.
- `activityOf` (l.157-168) range une carte en cinq états à partir d'**ids d'étape en dur** : `needs-you` si `step ∈ {awaiting-verdict, validation}` ou `blocker` ou `waitingDirector` ou `orchestrated.awaiting` ; `landing` si une marque `bin/land` existe ; `live` si une session tourne ; `pending` si `orchestrated.held` ; `landing-soon` si `step == landing ∧ context == self` ; `pending` si `sinceMin < PENDING_MIN (0,5)` hors `landing` ; `idle` sinon ; `done` pour les étapes terminales (fournies par l'appelant). Rien n'est une transition, mais `awaiting-verdict`/`validation` en dur duplique l'attribut `waitCause: verdict` (**G** : `needs_human` dérivé de `waitCause == verdict`). Les autres lignes mêlent faits de session et de marque `bin/land` (**C** ou G\* via faits `session_live`, `land_mark`, `held`).
- Autres tables en dur : `stageVerb` (`framing` en tête), `PHASE_PREFIXES` / `PHASE_ORDER` (phases du journal, texte libre rangé par préfixe), `RULES` (sujet déduit du titre). Pur affichage, hors contrat de transition.

## 6. Autres règles en dur, hors des trois cibles, que le contrat devra nommer

Elles décident des mêmes passages et sont lues par d'autres processus (`bin/tick`).

1. **Atterrissage self** (`_tick_land.py` l.360-420) : `journal.ready ∧ ¬goes ∧ ¬journal.context` (pas de session `card-<id>` en cours, pas une carte de contexte) -> `bin/land` ; porte de preuve (`proof` du cadrage ou `kind == ux` : `bridge/review/improve-<id>.md` doit exister) ; porte de validation pour `kind == ux` (`runtime/land.valid/<slug>` doit exister). Un refus ne change pas l'étape : il pose un `blocked` (`landing.blocked_of`). C'est la règle qui fait passer `landing -> delivered` (par `land.ok`).
2. **Contexte de production** (`_tick_land.py` l.95-97, `2c pr`) : `journal.context ∧ journal.ready ∧ ¬goes` -> PR vers `pr_target` (poussée de `<id>-<tag>-<slug>` seulement, après le Valider). Étape `landing` = PR ouverte (S10), `delivered` = PR fusionnée, `rejected` = PR fermée.
3. **Pause** : `NO_IMPROVE` suspend aussi `idea` (l.~420), l'écriture du journal par l'orchestrateur et le taskmaster (`card_journal.py` l.259), les étapes `_tick_cards`, `_tick_land`, `_tick_supervise`, `_compact`. Dans le contrat, la pause est un fait `paused` unique, consulté par plusieurs gardes.
4. **Règles du journal** (`card_log.refusal`) : `ready` exige `built_at` (pas de build depuis le Go) et la preuve si le cadrage en demande une ; `validate` exige `proofs > 0` (« pas de preuve déposée depuis le Go »), sauf carte mère ; `frame` refusé après un Go ; `split` refusé après un Go, sur une sous-carte, au-delà de 5. Ce sont des gardes sur faits du journal, **G**, mais elles gardent des **événements** de l'orchestrateur, pas des verdicts du Directeur.

## 7. Forme de `instance/*/contexts/*.json` et ce que la passerelle en lit

Deux fichiers existent : `instance/guildery/contexts/inklyne.json` et `instance/mauricio/contexts/tempo.json` (anciennement `instances/`). Lecteur : `ProposalFlow._context_of` (`proposal_flow.py` l.935-970), exposé par `console2/gateway/.../production.py` (`declared`, l.~120) ; `MAPPING.md` § 25 le décrit.

**Champs lus** (le reste, dont `_doc`, `never`, `protected_paths`, `activation_requires`, `prepare`, `test`, `promotion`, `push_allow`, est de la donnée pour les humains ou le moteur de build) :

| Champ | Forme | Lu pour |
|---|---|---|
| `id` | `CONTEXT_ID`, ≠ `self` | identité (invalide : fichier ignoré, une ligne de journal) |
| `label` | texte non vide | libellé du contexte |
| `status` | `"wired"` | `Context.wired` : une idée ou un Go arme une carte orchestrée |
| `repo.github` | `owner/repo` ou liste | dépôts lus par `gh` |
| `branches.pr_target` | branche | base des PR (étape `landing`) |
| `branches.tag` | `LOGIN`-like | rattache une PR à une carte : tête `<id>-<tag>-…` |
| `workflow.steps[]` | `{id, label, waitCause?}`, ≥ 1, ids uniques, `STEP_ID` | étapes ajoutées au snapshot (fusion avec self, `merge_steps`) ; `waitCause` -> `Context.wait_causes` |
| `board.issues` / `board.prs` | booléens (`false` par défaut absent = vrai) | si les issues/PR ouvertes sont des cartes par elles-mêmes |
| `board.prs_of` | login | restreint les PR |
| `intake` | `{project?, assignee?, groups:[{id,label,go,statuses?,resume?}]}` | Entrées (modale) |
| `merge`, `train[]` | `manual`, `{id,label,kind,manual,reason}` | ligne de la page Releases |

**Forme observée de `workflow.steps`**
- Tempo : `framing`, `awaiting-verdict` (`waitCause: verdict`), `go-sent` (`governor`), `building`, `validation` (`verdict`), `landing` (« PR vers staging »), `delivered` (« Livré sur staging »), `closed`, `rejected`.
- Inklyne : idem sans `closed`, avec `review` (« Review »).
- `waitCause` n'est présent que sur trois étapes ; les valeurs rencontrées sont `verdict` et `governor`. `STEP_ID` / `waitCause` sont validés par type seulement (chaîne), pas par liste fermée. `humanWaitMs` (`detail.py` l.~113) ne teste que `== "verdict"`.

**Points saillants pour le contrat**
- **`workflow.board` (liste de piles) n'est lu par aucun code** (`grep` sur `core/src`, `core/console2` : seuls `workflow.steps` sont lus). Les boards de production prennent `DEFAULT_STACKS` (`stacksFor("production", …)`, `pages/board/[kind].vue` l.62). Les piles déclarées dans `tempo.json` (`[["framing"],["awaiting-verdict","go-sent"],["building"],["validation"],["landing"],["delivered"],["closed","rejected"]]`) sont donc **de la donnée morte** (I-8).
- Le fichier ne déclare **aucune transition** : ni sorties, ni gardes, ni verdicts. Pour un contexte, les transitions sont celles de self (`stage.py`), le workflow ne fait que **filtrer** quelles étapes existent (`_STEP_IDS`, première étape candidate présente). Une étape absente est remplacée par un repli (`closed` absent -> `rejected`), jamais refusée. Ex. Inklyne sans `closed` : une carte fermée par le Directeur s'affiche `rejected`.
- `landing` a deux sens : pour self, « branche prête, `bin/land` » (surcouche G3) ; pour un contexte, « PR ouverte » (S10). Le même id, deux conditions d'entrée. Côté passerelle, la liste globale `Snapshot.steps` fusionnée (`merge_steps`) garde le libellé de self pour une étape commune, alors que `Context.steps` (`production.context_views`) porte les libellés propres du contexte : deux libellés pour un même id selon la liste lue, à vérifier côté UI (I-12).
- Côté passerelle (`production.py`), un second jeu de règles lit **GitHub**, pas les cartes natives : issue ouverte -> `framing`, PR ouverte vers `pr_target` -> `review` (ou `landing` si le workflow n'a pas `review`), PR fusionnée (14 jours) -> `delivered`, PR fermée non fusionnée (14 jours) -> `rejected`, `PR_STEP` (l.101) traduit l'étape d'une carte `gh-<n>` vers celle de la carte native. **G\*** (faits `pr_state`, `age_days ≤ 14`) mais c'est la lecture de cartes non natives, hors du périmètre du ticket.

## 8. Ce que la passerelle lit de ces fichiers (récapitulatif)

- `core/console2/MAPPING.md` § 2 (étapes), § 4 (verdicts), § 11 (`go-sent`), § 25 (contextes), § 29 (cartes orchestrées), § 30 (définition du board en lecture seule) : documentation qui **duplique** les règles (tableau stage v1 -> étape v2). Pas de source de vérité, mais un troisième endroit à garder en phase.
- `board_files.py` (passerelle) sert `BoardFlowView` : colonnes, étapes, `enters`, `exits` (`to`, `when`, `verdict`) du YAML, pour la fiche « Définition ». Il **n'exécute rien** : `when` est une ligne de français (« Chaque `when` tient sur une ligne », en-tête du YAML).
- `production.py` lit `workflow.steps` (id, label, `waitCause`) et `repo`, `branches`, `board.*`, `intake`, `train`, `merge`. `state.py` fusionne `STEPS` de self et celles des contextes ; `waitCause` va dans `StepView.waitCause`.

## 9. Liste dédupliquée des faits nommés

Tous les faits rencontrés, un par ligne. « Cons. » = consommateur.

| Fait | Domaine / type | Source (producteur) | Cons. |
|---|---|---|---|
| `verdict` / `answer` | `go\|later\|reframe\|close\|None` (le dernier « décidant ») | journal : ligne `answer` (`card_log.fold`) | S1, S6, V* |
| `verdict_at` | instant | journal | (done_at, UI) |
| `go_at` | instant | journal | `held`, `built_at` |
| `framed` | bool | fichier `memory/log/proposals/<id>.json` du nom de la carte | S5 |
| `kind` (du cadrage) | texte (`ux`, `process`…) | même fichier | V9, V10, tick (porte ux) |
| `source` | `retro\|production\|ux\|boardmaster\|…` | journal `armed` / fichier de cadrage | legacy seulement |
| `context` | id de contexte ou `""` | journal `armed` | S2, S10, G1 |
| `mode` | `orchestrated` (seule valeur) | journal `armed` | S*, S10 |
| `awaiting` | `director\|""` | journal (`frame` en attente, question ouverte, validation ouverte) | S4, S8, `orch_awaiting` |
| `validating` | bool | journal (`ask --validate` ouvert) | S4, S8, `orch_validating` |
| `validated` | bool | journal (`answer validate`, effacé par refuse/reframe/go/nouvel ask) | G3 (`orch_validated`) |
| `ready` | bool | journal (`ready` après build, postérieur à go et refuse) | S7, G3, tick |
| `built_at` | instant | journal (`build` depuis le Go) | S2, `ready` |
| `proofs` | entier | journal (`proof` hors fichiers de conception depuis le Go) | `refusal(validate)` |
| `blocked` | texte | journal (`blocked`) | UI |
| `phase` | libellé libre | journal (`phase`) | UI (`PHASE_PREFIXES`) |
| `open_questions` | liste | journal | `refusal(answer)` |
| `reframing` + `reframing_at` | `answer\|reframe\|""` + instant | journal (plié) | G2 (`orch_reframing`) |
| `children`, `parent` | liste / id | journal (`child`, `armed.parent`) | S3, S4, V9 |
| `children_done` | entier | agrégat sur les journaux et `land.ok` des enfants | S3 |
| `orchestrator.status` (`alive`) | `running\|done\|failed\|lost\|stopped` | dernière session `card-<id>` (`runtime/sessions`) | S9 |
| `orchestrator.started_at/ended_at/id` | instants / id | idem | `entered_at`, `_passes` |
| `landed` | bool | `land.ok` de `improve-<id>` postérieur à `built_at`, jamais pour un contexte | S2 |
| `prs[]` (`head`, `state`, `at`) | liste | `gh pr list` du contexte (cache), filtrée par `branches.tag` | S10 |
| `pr_step` | `landing\|delivered\|rejected` | `production.adopted` | G1 |
| `paused` | bool (+ motif) | fichier `operating/NO_IMPROVE` | V6, `idea`, tick |
| `ux.pairs` | entier | `bridge/review/improve-<id>-*-avant.*` avec son `-apres.*` | V9 |
| `ux.patch` | patch id ou `""` | git : `improve-<id>` contre `main` | V10 |
| `ux.proof` | bool | `bridge/review/improve-<id>.md` | tick (porte de preuve) ; **lu nulle part par `stage.py`** |
| `ux.validated_patch` | texte | `runtime/land.valid/improve-<id>` | tick (porte ux) ; **lu nulle part par `stage.py`** |
| `note` (entrée) | texte non vide ? | commande du Directeur | V7 |
| `held` | bool | `state.py` : `modes.focus ∧ verdict == go ∧ last_at == go_at` (Mode présence) | UI (`pending`) |
| `landing mark` | `queued\|running` | `runtime/landing/<slug>` (`bin/land`) | UI (`activityOf`) |
| `wait.director` | structure | `supervision_mod.waits` | UI (`needs-you`) |
| `framed_at`, `dropped_at`, `done_at`, `since` | instants | fichiers de cadrage, journal, `land.ok` | `entered_at`, `_passes` |
| `now` | instant | horloge de l'appelant | legacy (TTL) |

## 10. Incohérences relevées entre le YAML et le code

I-1. **`landing` : le YAML a une étape, le domaine n'a pas de stage.** Le YAML décrit `landing` comme étape à part entière (entrées `go-sent`, `building`, `validation`) ; `stage.py` n'a que `LANDING` pour les PR de contexte. Pour self, `landing` n'existe que par la surcouche `steps.py` G3. Le test déclare cette surcouche dans `GATEWAY_OVERLAYS = {("awaiting-verdict","reframe"): "framing", ("validation","go"): "landing"}` (`test_board_flow.py` l.~284). Le contrat doit donc dire si `landing` est un stage ou un état dérivé.

I-2. **`framing -> closed` : le YAML déclare `framing` comme sortie de `close`, mais la carte recadrée (`framing` par G2) est `framed` pour le domaine.** Dans cet état `allowed_verdicts` autorise `go`, `reframe`, `later`, `close`, alors que le YAML ne donne à `framing` que `close`. La console cache Go/Ajuster à l'écran (MAPPING § 29, `cards.ts`), mais la règle de refus n'est pas dans le code de verdict : un Go reçu pendant le recadrage passe (`framed -> go-sent`).

I-3. **`awaiting-verdict -> framing` (reframe) : le code calcule `framed -> framed`.** `next()` retourne `stage` pour un recadrage ; c'est la surcouche, au tour suivant, qui range la carte en `framing` (G2). Le YAML a la bonne arrivée, `stage.py` la mauvaise.

I-4. **`validation -> go-sent` (Ajuster) : arrivée nominale, pas réelle.** `next()` retourne `go-sent`, mais l'étape après le `refuse` vient des faits : S9 donne `building` si la session tourne, `go-sent` sinon (et `landing` si `validated` encore levé, ce que `refuse` baisse). Le YAML dit toujours `go-sent`.

I-5. **`later` n'est pas neutre.** Le YAML dit « laisse la carte où elle est ». Pour `framed` c'est vrai. Pour `validate`, `next()` retourne `validate`, mais la ligne `answer later` met `Journal.verdict = later`, donc S6 (`answer != go`) range ensuite la carte en `framed` (`awaiting-verdict`) alors que sa demande de validation est toujours ouverte. À confirmer par un test ; `later` est servi par la passerelle (`SERVED`, `commands.py` l.52). Reste lié : un `later` après `go` sur une carte `go-sent`/`building` est refusé (V3), ce que le YAML tait.

I-6. **Le type de refus de `stage.py` n'est pas celui que le client reçoit.** `Refused("pas de paire …", "invalid")` (l.229) est rendu `conflict` par `decide` (« Only a missing note is invalid », l.~383) ; seule la note vide reste `invalid`. Le champ `Refused.kind` est donc partiellement décoratif.

I-7. **`validation -> landing` (Go) : le YAML promet « paire avant/après et branche non vide pour un changement visible »**, le code l'exige pour `kind == "ux"` et `children == 0` seulement (V9/V10). « Visible » n'est pas un fait ; c'est `kind == ux`. Et une carte mère (S3/S4) valide sans paire.

I-8. **Cartes mères (`children`) : absentes du YAML.** S3 (mère `building` tant que les enfants vivent, sans Go) et S4 (mère `validation` sans Go ni cadrage) n'ont ni étape, ni `enters`, ni exit dans le YAML. Une mère dont tous les enfants sont finis mais qui n'a pas demandé de validation tombe en S5 (`dropped`/`framing`), état que le YAML décrit comme « une idée est déposée, AIOps la cadre ».

I-9. **Priorité `ready` sur `validating`.** S7 avant S8 : `ready ∧ validating` -> `go-sent`. Le YAML n'ordonne pas ses sorties (`go-sent -> landing` sur `ready`, `building -> validation`) ; avec des gardes explicites, l'ordre sera à fixer.

I-10. **`landing` : entrée sur `validated` sans `ready`.** G3 range en `landing` une carte `building`/`go-sent` dès que `orch_validated`, même sans `ready`, alors que le tick n'atterrit que sur `ready` (MAPPING § 29 : « le tick n'atterrit que sur `ready` », activité `landing-soon`). Le YAML ne décrit pour `landing` que `ready` (depuis `go-sent` et `building`) et `Go` (depuis `validation`) ; « validé mais pas prêt » et « prêt sans validation pour une carte ux » (le tick refuse alors de lancer `bin/land` tant que `land.valid` manque) ne sont dits nulle part.

I-11. **`NO_IMPROVE`.** Le YAML dit « go » et « reframe » refusés. Le code refuse aussi le Go de **validation** et l'Ajuster de validation (même branche V6) et l'**armement** d'une idée (`idea`), qui est l'entrée `from: start` du YAML. `later` et `close` restent permis, ce que le YAML ne dit que pour `later` (en en-tête). L'écriture du journal par l'orchestrateur est aussi refusée (`card_journal.py`) : il ne peut plus faire passer `building -> validation|landing`.

I-12. **Libellés d'étape des contextes (à vérifier côté UI).** `tempo.json` déclare `landing` = « PR vers staging » ; `merge_steps` garde « En atterrissage » dans la liste globale `Snapshot.steps`, tandis que `Context.steps` garde le libellé du fichier. Le YAML ne prévoit rien pour les contextes ; le contrat devra dire quelle liste fait foi pour le libellé.

I-13. **Données et noms morts ou périmés.**
- `workflow.board` (piles) de `tempo.json`/`inklyne.json` : jamais lu (§ 7). `DEFAULT_STACKS` contient `review` et `rejected` que self n'a pas ; `SELF_STACKS` aussi.
- `optional: true` du YAML (`go-sent`, `validation`) : lu par `flow_of`, utilisé pour l'affichage seul ; le code n'en tire aucune règle.
- `UxFacts.proof` et `UxFacts.validated_patch` : remplis par `_ux_facts`, **jamais lus** par `stage.py`.
- En-tête du YAML et docstrings : chemins pré-`#82` (`src/…`, `console2/…`, `operating/board-self.yaml`) sans `core/` ; l'en-tête de `core/etc/board-self.yaml` cite `core/console2/…` (corrigé par `#82`) mais encore `src/guildery/domain/stage.py` et `tests/guildery/…` sans `core/`.

I-14. **Deux copies de la correspondance PR -> carte.** `stage._matches` (tête `== id` ou `id-…`) et `production._matches` (avec `tag`) diffèrent ; l'alignement tient à ce que `proposal_flow` pré-filtre `prs` par `f"{pid}-{tag}-"` (l.625-626) avant `latest_pr`. Sans `tag`, les deux coïncident ; avec, `stage.py` repose sur un filtrage fait ailleurs.

I-15. **Table de MAPPING § 2 :** « `landing` est `go-sent`/`building` + journal `validated` ou `ready` » (juste), mais aussi « ni `review` ni `landing` n'existent dans `steps` » (§ 2, ancien) et « `rejected` n'existe pas » : la section n'a pas été réécrite après l'ajout de `landing` (d13). Document partiellement périmé, à ne pas prendre pour source.

## 11. Synthèse pour le contrat

- **Exprimable en garde, tel quel** : tout `stage_of` orchestré (S1, S4, S6-S9), V1-V8, V11, G2, G3, `WAIT_CAUSE`, la table de repli `_STEP_IDS`, les colonnes (`SELF_STACKS` est déjà dans le YAML), `waitCause` et `needs-you`.
- **Exprimable à condition de nommer un fait dérivé** : S2 (`landed`), S3 (`children_done`), S5 (`framed`), S10/G1 (`pr_state` : « dernière PR de la carte »), V9/V10 (`ux.pairs`, `ux.patch`), motif de pause. Ces faits se calculent hors du moteur (fichiers, git, GitHub), exactement comme `ProposalFlow._cards` le fait déjà : le contrat décrit des **gardes sur faits**, il ne lit pas le disque.
- **Resterait du code** : (1) la fabrication des faits (plié du journal `card_log.fold`, filtre PR par `tag`, `landed_ts`, empreinte git) ; (2) les effets de bord d'un verdict (`land.valid` avant la ligne de journal, réveil du tick) ; (3) les actions du tick (`bin/land`, PR) ; (4) l'antidoublon de 5 minutes ; (5) `entered_at` et `_passes` si le contrat ne déclare pas d'horodatage d'entrée par étape.
- **Décisions que le contrat devra trancher** : `landing` stage ou dérivé (I-1) ; ordre d'évaluation des gardes (I-9) ; arrivée nominale ou réelle d'un verdict (I-3, I-4, I-5) ; les cartes mères (I-8) ; le sens de `landing` pour un contexte (PR) face à self (branche) ; la place du `workflow.board` des instances (I-13).
