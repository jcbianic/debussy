# Architecture de la Guildery (état au 2026-11-03)

Lecteur : le Directeur, puis tout agent qui modifie le code. Ce document décrit le code tel qu'il est dans `main`, vérifié
par lecture de `src/guildery/**`, de `bin/` et de `tests/`. Il remplace `departments/ops/architecture-audit.md` (audit du
2026-10-04, d'avant la migration). Le comportement des scripts, des fichiers d'état et des événements reste décrit par
`operating/runtime.md` ; les règles de travail sur le code par `AGENTS.md`.

Écarts à la règle : voir la dernière section, « Dette connue ». Elle n'excuse rien.

## 1. La pile

| Couche de la pile | Ce qui tourne | Où |
|---|---|---|
| Bash résiduel | lanceurs de 2-3 lignes, `bin/tick` (déroulé de la passe), `bin/console2`, `bin/gateway`, `bin/responder`, `bin/test`, `bin/console` (v1), `bin/lib/python312`, `bin/lib/pyrun` | `bin/`, `bin/lib/` |
| Python 3.14 | le paquet `guildery` : toute la logique portée | `src/guildery/` |
| Python « legacy » | modules de `bin/lib/*.py` (asks, factory, release_steps, verify_queue, remote, …) et scripts Python de `bin/` que le port n'a pas absorbés | `bin/lib/`, `bin/` |
| Console v2 | front Nuxt 4 (Node 24) + passerelle FastAPI (Python 3.14, `uv`) | `console2/`, `console2/gateway/` |
| Console v1 | `bin/console` (8 606 lignes) + `bridge/console/` (HTML, JS, CSS) | débranchée (ni unité systemd ni agent launchd, `bin/land` ne la redémarre pas), code conservé en attendant la décision du Directeur (voir `runtime.md`, § Console) |

- **Python 3.14 est figé** par `.python-version` (`3.14`) et `pyproject.toml` (`requires-python = ">=3.14"`, `dependencies = []`,
  `[tool.uv] package = false`). Le paquet n'a aucune dépendance : pas d'environnement virtuel, `uv` ne sert qu'à trouver
  l'interpréteur et à lancer la passerelle (`uv run --frozen`, `console2/gateway/pyproject.toml`: fastapi, uvicorn).
- `bin/lib/python312` (nom conservé, appelé par `bin/test` et `bin/land`) imprime le chemin de l'interpréteur : 3.14 d'abord
  (PATH, puis `uv python find 3.14`) ; à défaut tout Python >= 3.12 avec une ligne d'avertissement ; sinon code 2. Le
  `python3` de macOS (3.9) ne convient pas. Les scripts de `bin/` peuvent donc encore tourner sous 3.12 : pas de
  fonctionnalité réservée à 3.13/3.14 dans le paquet tant que ce repli existe.
- **Console v2** : `bin/console2` sert le build de production Nuxt (`console2/.output`, construit par `bin/console2 build`, que
  `bin/land` appelle) ; `bin/gateway` lance `uvicorn guildery_gateway.app:app` (127.0.0.1:8910) avec `src/` dans `PYTHONPATH` : la passerelle importe le
  paquet `guildery` en processus.

```
 Directeur ── navigateur ──▶ Nuxt (console2/server : login, CSRF, garde, relais)
                                │  HTTP, contrat console2/contract
                                ▼
                       passerelle FastAPI (console2/gateway/guildery_gateway)
                                │  import en processus
                                ▼
 bin/<script> ─ pyrun ─▶ guildery.api ─▶ guildery.service ─▶ guildery.repository ─▶ fichiers, git, gh, claude, systemd…
                                   └──────────────▶ guildery.domain (règles pures)
```

## 2. Les quatre couches

`src/guildery/{api,service,repository,domain}`. Le code est en anglais. Sens des imports (une flèche = « peut importer ») :

```
 api ──▶ service ──▶ repository
  │         │            │
  └────────▶┴───────────▶┴──▶ domain ──▶ bibliothèque standard seule
```

| Couche | Rôle | Peut importer |
|---|---|---|
| `api` | points d'entrée : CLI (`api/cli`), admission HTTP (`api/access.py`) ; arguments, sorties, codes de sortie | `api`, `service`, `domain` (jamais `repository`) |
| `service` | cas d'usage : orchestre les ports et les règles | `service`, `repository`, `domain` (jamais `api`) |
| `repository` | stockage et systèmes externes derrière des ports, avec adaptateurs réels et faux | `repository`, `domain` |
| `domain` | règles pures : pas d'E/S, pas d'horloge (le temps est un paramètre) | `domain`, bibliothèque standard |

**Le test qui l'impose : `tests/test_architecture.py`.** Il parcourt `src/guildery/**/*.py` avec `ast`, résout les imports relatifs, et
échoue sur tout import hors de la table ci-dessus ou, pour `domain`, sur tout import non standard
(`sys.stdlib_module_names`). Il vérifie aussi que la passerelle de la console v2 (`console2/gateway/guildery_gateway/`, appelant du paquet comme l'`api`) n'importe aucun module privé `_` d'un service et ne touche `repository` que dans la limite d'un cliquet (`GATEWAY_REPOSITORY_REACH`, fichier par fichier, jamais relevé), et que les quatre dossiers existent et que sa propre détection voit un import interdit
(cinq cas). Il est dans le noyau de `bin/test --fast`. Il contrôle aussi le plafond de 7 verbes publics par classe (tableau explicite `VERB_EXCEPTIONS`, cliquet) et l'accès aux privés d'un autre module.

Convention de profondeur : un module profond a une petite interface (6 à 7 verbes publics) et garde le reste privé (`_`). Un module
trop gros se découpe en sous-modules privés (`_land_*.py`, `_tick_*.py`, `_release_*.py`, `_gh_*.py`) que seul le module public importe ; chaque partie reçoit la façade comme propriétaire (`self._o`) pour lire l'état, et s'adresse aux autres parties par leurs méthodes publiques (`self._o._sheets.view(...)`), jamais par un privé.

## 3. Les modules

### 3.1 `domain` : règles pures

| Module | Porte | Interface publique | Remplace |
|---|---|---|---|
| `stage.py` | où en est une carte du board, quels verdicts elle accepte, où mène un verdict (une machine d'états pour les propositions Guildery et les cartes de contexte de production) | `stage_of`, `step_of`, `next`, `allowed_verdicts`, `v1_answer` ; types `Stage`, `Verdict`, `CardFacts`… | la règle `stage` de `bin/console` et `bridge/console/app.js` |
| `verdict.py` | ce que disent les verdicts d'une PR, et si un script peut la fusionner | `read_verdict`, `may_merge`, `merge_refusals`, `is_review`, `is_guildery_post` | les lecteurs de verdicts de `bin/console`, `bin/release-merge`, `bin/tick` |
| `release_model.py` | nom d'une release, branche, étapes suivantes, état des portes, rang d'une PR | `parse_name`, `release_of_branch`, `next_steps`, `gate_state`, `order`, `pr_stage`, `pr_facts` | `bin/lib/release_steps.py` (noms), `prStage` de la v1 |
| `release_gates.py` | la règle des portes grill et shape d'une release (peut-elle être construite) : verdicts, issues, grill, réponses, dérogation et date de validation en entrées | `grill_gate`, `shape_gate`, `shape_applies`, `grid_verdicts`, `cites` | la règle de `bin/lib/release_steps.py` et de `service/_release_sheet.py` (une seule copie) |
| `limits.py` | toutes les questions « cela peut-il démarrer maintenant ? » sur un instantané : drapeaux, quota, arrêt dur, budget (`card-<id>`, la session d'une carte orchestrée, est de l'entretien comme `improve-*` : tenue par NO_IMPROVE, pas par NO_BUILD) | `allow`, `pace`, `is_worker`, `hardstop`, `budget_alert`, `flag_refusal` | les gardes dispersées de `bin/tick`, `bin/guildery`, `bin/usage` |
| `policy.py` | qui fait le travail d'une session et avec quoi : modèle, département, preuves | `Policy.from_docs` puis `model_for`, `dept_for`, `holder_for`, `voices_for`, `role_scope`, `proofs_for` | les lectures de `model-policy.json`, `workflows.json`, `proofs.json` |
| `role_settings.py` | ce que chaque rôle de session tourne et d'où vient chaque valeur : le template des rôles de `model-policy.json` (modèle, effort, budget, skill, actif ; sources dites en clair, ce que le lancement applique ou non) et la couche board, le bloc optionnel `roles` d'un `contexts/<id>.json` validé en entier (une faute et rien ne s'applique) puis résolu par board (hérité, surchargé, désactivé, réactivé) ; `Sessions` et la page Rôles et modèles lisent cette seule règle ; ne lit aucun fichier : l'appelant passe les documents ; `policy.py` accepte `skill` (validé, non appliqué) et `enabled` (appliqué : refus 3 `ROLE_OFF`) | `template`, `Template` (`for_role`, `on_board`), `board_roles` | `Sessions._template`, `RoleSettings` |
| `run_reading.py` | ce que dit le flux stream-json ou la transcription d'un run, lu depuis des lignes : résumé et prix d'un run, son contexte, ses derniers pas (Claude Code et omp) ; prix passés en paramètre, ni fichier ni horloge | `summarize`, `steps` ; types `Summary`, `Context`, `Step`, `Stream` | la lecture de `bin/guildery` `run_summary_claude` et des événements de `bin/lib/factory.py` |
| `verification.py` | les règles pures de la file de vérification : priorité, mode et version en pause, nom d'un contrôle, lecture des états de contrôle et du ledger, statistiques d'historique, ce qui est dû (auto-scan, prefetch), prêt pour revue | `priority`, `paused_version`, `mode_of`, `check_slug`, `parse_check_states`, `parse_ledger`, `history_stats`, `auto_due`, `prefetch_due`, `review_ready`, `iso_ts`, `FULL_KINDS` | les règles de `_verify_queue` et `_verify_worker` |
| `pr_merge.py` | les règles mécaniques qui laissent un script fusionner une PR produit (lot auto, release) : faits en entrée, refus en sortie ; `epoch_of` lit un horodatage sans fuseau comme l'heure locale, par parité avec l'ancien `_ts` (le seul point non hermétique du domaine) | `auto_refusals`, `release_refusals`, `linked_issues`, `objective_scope`, `under`, `epoch_of` | les règles de `_pr_merge` |
| `pr_size.py` | la boîte de taille d'une PR contre les plafonds, et sa place dans le corps de la PR | `box`, `upsert`, `changed_numbers` | la boîte de `_pr_size` |
| `testrun.py` | quelles commandes de test prennent le verrou Postgres | `heavy` | `_heavy` de `_pr_testrun` |
| `spend.py` | à quoi est allé le coût d'une session | `purpose` | la règle d'objet de coût de la console |
| `speakable.py` | un message tel qu'on le lit à voix haute : markdown retiré, mots que Piper lit mal dits comme le lexique le dit (extension Voix) | `speakable`, `pronounce`, `lexicon_of` | le texte lisible de `bin/console` |
| `moment.py` | les instants : lire un ISO (avec ou sans fuseau ; sans, Paris) ou une epoch, l'écrire en ISO Paris (`+01:00`/`+02:00`) ou UTC « Z » ; reçoit les instants, ne lit jamais l'horloge (la passerelle l'habille dans `clock.py`) | `parse`, `paris_epoch`, `z`, `z_epoch`, `z_of` ; constante `PARIS` | les `_iso`/`_ts`/`_parse_ts`/`_utc` privés de `talk`, `proposal_flow`, `_release_*`, `_pr_merge`, `verdict`, `ledger`, `_converse`, `_gh_lots` et de la passerelle |
| `watch.py` | quand une tâche de fond est due (périodes gh 120 s, résumés 60 s, rythme 300 s, portes 600 s), qui tient la main (v1, passerelle, arrêt ; deux lectures avant de la prendre), un doute vaut « la v1 tourne » ; `now` en paramètre | `due`, `Hand`, `reading_due`, `hand_after`, `v1_up`, `mode_of` | la règle de `loops.py` de la passerelle |
| `account.py` | lire la sortie de `claude auth status --json` en un compte, masquer l'e-mail | `Account`, `parse_status`, `mask_email`, `masked` | la lecture de compte de `quota.py` de la passerelle |
| `release_publication.py` | la règle d'une passe sur une archive de release fusionnée : paquets, publiée, en ligne, rattrapage, annonce (le temps et la page en paramètres) | `cross`, `announcement`, `gap` | la règle de `release_gates.py` de la passerelle |
| `release_summary.py` | l'empreinte d'un jalon, quand régénérer, mode frugal, la trace L2, le prompt, ce qu'on garde ou note d'un échec | `fingerprint`, `wanted`, `frugal`, `trace`, `prompt`, `kept`, `failed` | la règle de `release_summaries.py` de la passerelle |
| `switches.py` | les noms des interrupteurs et des lignes, la carte des fichiers-drapeaux, le texte de la ligne coupée et son heure, les phrases « déjà fait », la transition | `transition` et les constantes | les règles de `switches.py` et `release_cmd_switch.py` de la passerelle |
| `budget_order.py` | une consigne de budget : modes, échéances (jusqu'à 8 jours), plafond, workers, note, refus ; son document, son message, ses étiquettes ; les niveaux actif ou expiré | `parse`, `Order`, `read` | les règles de budget de `release_cmd_switch.py` de la passerelle |
| `framing.py` | les règles du cadrage d'une carte : plafonds de texte, preuves, questions au Directeur (2 à 4 options, une recommandation), et `card_faults`, le document de cadrage d'une carte orchestrée (une proposition, son id, fichiers hors glace de la console v1) ; `bin/lib/framing_check.py` en est le CLI et une cale | `faults`, `question_faults`, `card_faults`, `text_fault`, `on_ice` ; constantes `LIMITS`, `ITEM_ID`, `ON_ICE` | les règles de `bin/lib/framing_check.py` (une seule copie) |
| `card_log.py` | le journal d'une carte orchestrée (`memory/log/cards/<id>.jsonl`, une ligne JSON par parole) : ce qu'est une ligne valide, le repli du journal en un état (Go, attente du Directeur, validation, prête, preuves), les refus par verbe (dont `answer` : carte fermée, question plus ouverte) ; une réponse du Directeur a un verdict, une question ou un texte seul (message libre, rien ne se lève) ; ni E/S ni horloge | `entry_faults`, `fold`, `refusal`, `question_id`, `Journal` ; constantes `KINDS`, `SENDERS`, `VERDICTS` | n/a (nouveau) |
| `card_dag.py` | le DAG de la session d'une carte orchestrée : les runs de `card-<id>` (reprises), les sous-agents natifs par couloir (po, architecte, planner, implementer, reviewer, preuves, autre), ce que l'orchestrateur en retire, les attentes du Directeur, les refus et le succès de `bin/land` ; étapes de la console par nœud, arêtes (dispatch, return, human, flow), 400 nœuds au plus ; ni E/S ni horloge (entrées : `run_reading.Step` et `Subagent`, les lignes du journal, les événements `land.*`) | `build`, `edge_kind`, `Dag`, `DagNode`, `DagEdge`, `DagRun` ; constantes `LANES`, `AGENT_LANES` | n/a (nouveau) |
| `board_files.py` | les fichiers qui définissent le board Auto-amélioration (`self`) : le catalogue fermé de cinq fichiers (`operating/board-self.yaml` en tête, puis `improvement-themes.json`, `pipeline.json`, `workflows.json`, `proofs.json`), `flow_path` (celui qui déclare le flow), leur étiquette et leur format d'après le suffixe, le plafond `MAX_BYTES` (256 Kio), `looks_secret` ; ni E/S ni horloge | `catalogue`, `entry`, `flow_path`, `format_of`, `looks_secret`, `MAX_BYTES`, `Entry` | n/a (nouveau) |
| `board_flow.py` | un board déclaré dans un fichier (`operating/board-self.yaml`) : un lecteur du sous-ensemble de YAML qu'il emploie (stdlib seule, `ValueError` avec le numéro de ligne) et la lecture vérifiée du flow (colonnes, 8 étapes, entrées et sorties, étapes optionnelles) ; ni E/S ni horloge ; le flow décrit, `stage.py` décide encore (test d'accord : `tests/guildery/test_board_flow.py`) | `read_yaml`, `flow_of`, `Flow` | n/a (nouveau) |
| `custody.py` | la garde des cartes orchestrées par les maîtres de tâches (SUP-8) : une instance `tm-<board>-<n>` a 5 places pour sa vie ; une carte entre en garde dès son armement, avant son Go (la plus ancienne d'abord, chez l'instance la plus récente qui a une place libre, sinon une nouvelle instance, `n` jamais réutilisé), sa place se ferme quand elle atterrit ou se ferme (jamais rendue ; une carte absente de la lecture garde la sienne), l'instance se retire quand ses places sont toutes fermées et qu'elle est pleine ou dépassée ; réassignation, échecs consécutifs des réveils ; ni E/S ni horloge | `plan`, `holder`, `facts`, `reassign`, `wake_ended`, `faults`, `of_doc`, `to_doc`, `Registry`, `Instance`, `Slot`, `Card`, `Plan`, `CustodyRefused` ; constantes `CAPACITY`, `FAIL_STATUSES` | n/a (nouveau) |
| `supervision.py` | la classe d'une carte orchestrée vivante (SUP-1) : une échelle déterministe (`closed`, `budget`, `blocked`, `restarts-spent`, `stopped`, `run-silent`, `land-stuck`, `director-overdue`…) sur les signaux que le service rassemble (mtimes, une fin de transcription, l'état du moteur et de l'atterrissage, la présence du Directeur), jamais l'heure d'une ligne du journal ; quelles classes réveillent un maître de tâches, l'empreinte d'une passe (aucun temps n'y entre), l'outil en vol, l'attente la plus ancienne du Directeur (clé `<item>@<instant>`) ; ni E/S ni horloge | `classify`, `needs_judgment`, `digest`, `in_flight`, `wait_of` ; types `Signals`, `Thresholds`, `CardClass`, `InFlight` ; constantes `CLASSES`, `JUDGMENT` | n/a (nouveau) |
| `supervise_caps.py` | qui peut appeler chaque verbe d'un superviseur (SUP-9), sur quelle classe de carte et combien de fois : genre de l'appelant (`tm`, `boardmaster`), famille de dépense, plafonds par épisode, carte, jour, vie, réveil sur le ledger `runtime/supervision/actions.jsonl` (les lignes `pending` d'une question de côté comptées jusqu'à leur ligne finale), `SUP_BM_ACTS`, la dépense du jour de Paris, le palier d'une question de côté (fourche ou condensé), les preuves d'une proposition du Board Master ; ni E/S ni horloge | `refusal`, `acts_refusal`, `kind_of`, `family_of`, `spent`, `settled`, `aside_tier`, `default_episode`, `proposal_faults`, `cited`, `evidence_refusal`, `open_cards` ; `Rule`, constantes `RULES`, `ACTS`, `NUDGE`, `PENDING` | n/a (nouveau) |
| `incidents.py` | les événements `incident.*` du journal global lus en une seule forme (SUP-2) : v2 (`incident.card`/`incident.board` `v: 2`), v1 (`stall-restart`), ceux du tick et de la passerelle (`core-slow`) ; un par épisode, agrégés par cause et par pas (n, p50, p90, part avec remède, issues, cartes les plus touchées) | `normalize`, `dedup`, `aggregate`, `Incident` ; constantes `KINDS`, `CAUSES`, `OUTCOMES` | n/a (nouveau) |
| `episodes.py` | les épisodes d'une carte vivante, de sa classe passe après passe (SUP-2) : un s'ouvre quand la classe entre dans une cause d'incident, se ferme quand elle en sort, et laisse UN incident `incident.card` v2 (ses remèdes : les lignes du ledger dans l'épisode) ; id `<carte>:<cause>:<depuis>` stable d'une passe à l'autre ; ni E/S ni horloge | `step`, `step_id`, `incident`, `action`, `dump`, `load`, `Episode`, `Ended` | n/a (nouveau) |
| `escalation.py` | qui entend ce que le tick a à dire d'une carte orchestrée qu'il ne sait pas réparer (SUP-14) : la table de routage (governor ou Board Master selon le genre, `SUP_BM`, `SUP_BM_ACTS`, la panne, PAUSE, le port), le corps du message au Board Master et sa relecture, la ligne `forwarded: boardmaster`, quand une escalade en attente part au governor | `route`, `as_bm`, `from_bm`, `forwarded`, `forward_due`, `Escalation` ; constantes `KINDS`, `SENDERS` | n/a (nouveau) |
| `presence.py` | si le Directeur est devant la console, des battements de la console v2 (SUP-4) : un battement ouvre ou ferme un intervalle (écart de 5 min), présent maintenant (3 min), au moins 2 min de présence depuis une question, les intervalles fermés lus des événements `presence.span` ; ni E/S ni horloge | `beat`, `active_now`, `director_active`, `spans_of` ; constantes `GAP_S`, `ACTIVE_TTL_S`, `MIN_ACTIVE_S`, `SPAN_EVENT` | n/a (nouveau) |
| `taskmaster_wake.py` | si le tick réveille un maître de tâches à cette passe (SUP-11 : une carte entrée dans une classe à juger qu'il n'a pas encore vue, ou sa boîte), son retrait, deux échecs et l'attente, ce qui est validé à la fin d'un réveil (`digest`, `seen`, `flagged`), et le corps « Cards in custody » de son brief ; ni E/S ni horloge | `decide`, `brief`, `state_of`, `mark_of`, `judged`, `State`, `Decision` ; constante `FAILURES` | n/a (nouveau) |
| `boardmaster_wake.py` | si le tick réveille le Board Master à cette passe (SUP-13 : environ toutes les heures quand le board a changé, tout de suite pour sa boîte), l'empreinte du board, le flux des cartes et des incidents, son brief ; ni E/S ni horloge | `decide`, `brief`, `flow`, `board_digest`, `headline`, `state_of`, `Row`, `State`, `Decision` ; constantes `FAILURES`, `PROPOSALS_DAY` | n/a (nouveau) |
| `supervision_board.py` | les règles du panneau Supervision de la console (SUP-12) : le mode `SUP_WAKE` (off, dry, on), un superviseur en panne (2 réveils échoués de suite), l'état du Board Master (absent, en panne, en cours, au repos), l'extrait d'un texte, le fil d'un superviseur (boîte et réponses, les 30 plus récents) | `mode`, `down`, `board_master_state`, `excerpt`, `thread` ; constantes `MODES`, `EXCERPT`, `THREAD_MAX` | n/a (nouveau) |
| `password.py` | le login de la console : le document `runtime/console.auth` {user, salt, hash, secret} (octet pour octet celui de `bin/console passwd`), le hash PBKDF2-SHA256 à 300 000 tours, les règles de l'identifiant et du mot de passe ; sel et secret en paramètres | `digest`, `credentials`, `document`, `parse`, `user_refusal`, `password_refusal` | `pw_hash`, `passwd` de `bin/console`, `_pw_hash` et la lecture des identifiants de `api/access.py` |
| `instance.py` | validité d'une nouvelle instance, son `instance.conf`, la découpe du roster (modèle « fork », déclaré remplacé par Roots, gardé tant qu'il sert) | `check_repo`, `keep_departments`, `instance_conf`, `cut_roster`, `cut_workflows`, `layout`, `plain` | la logique pure de `bin/instance-new` |
| `extension.py` | le contrat commun d'une extension (`contract` de `operating/modules.json` : 6 verbes, 4 façons de les faire) et son état unique (déclarée, installée, allumée, coupée, santé) ; faits en entrée, pur, rien de vivant ne le lit encore (`operating/extensions.md`) | `faults`, `state` ; constantes `VERBS`, `HOWS` | n/a (nouveau) |

### 3.2 `repository` : ports et adaptateurs

| Module | Porte | Interface publique | Adaptateurs | Remplace |
|---|---|---|---|---|
| `state_store.py` | écriture atomique (.part, fsync, rename ; 0600 pour un secret), ajout d'un texte en un seul `write` (`append`, `O_APPEND`), flock, frontmatter, journal d'événements JSONL, boîtes aux lettres ; horloge injectée | `StateStore`: `read`, `write`, `append`, `lock`, `frontmatter`, `log`, `post` | un seul (réel) | les copies de `atomic write`, `flock`, `log` de chaque script |
| `settings.py` | `guildery.conf` lu sans bash (affectations de premier niveau, `${X:-…}`, les trois instructions composées qui comptent) | `Settings`: `load`, `get`, `number`, `words`, `operating`, `cache_env` | un seul | `. guildery.conf` (une fourche bash par lecteur) |
| `github.py` | la seule porte vers GitHub | port `Github`: `prs`, `pr`, `issues`, `api`, `merge`, `edit_body`, `ready` | réel `GhCli` (CLI `gh`, avec `graphql`, `edit`, `comment`) ; faux `github_fake.FakeGithub` | les `subprocess.run(["gh", …])` de chaque appelant |
| `git.py` | la seule porte vers git pour rebaser/pousser des branches de release, sans commande destructrice | `Git`: `read`, `fetch`, `follow`, `worktree`, `rebase`, `push` (`patch-id` est une forme de `read`, `detach` une forme de `worktree`) | un seul | `bin/lib/follow-origin.sh`, les `git` de `bin/release-*` |
| `checkout.py` | la porte de git pour un atterrissage : toute commande de lecture/merge, REFUSE `reset`, `push`, `clean`, `--force`, `--hard` | `Checkout`: `run`, `out`, `ok`, `show`, `merges`, `drop_throwaway` | un seul | les `git` de `bin/land` |
| `host.py` | la machine : services et signes vitaux | port `Host`: `start`, `restart`, `state`, `is_active`, `metrics`, `load`, `boot_time`, `stack_up` ; `for_platform` | réels `Systemd` (Linux), `Launchd` (macOS) ; faux `host_fake.FakeHost` | les lectures `systemctl`/`launchctl`/`top` |
| `agent_runner.py` | comment la Guildery lance un agent et lit ce qu'il a fait (la lecture du flux passe par `domain/run_reading` ; elle couvre les sous-agents natifs : `subagents/` du transcript, via `run_reading.subagent`) | port `AgentRunner`: `start`, `send`, `events`, `stop`, `reap`, `cloud_launch`, `cloud_send`, `watch_cloud` ; hors port, fonction du module `feed(fifo, texte)` : le tour suivant d'un run résident (`Launch.resident`, un FIFO que le superviseur du run tient ouvert, stdin `--input-format stream-json`) | réel `ClaudeCli` (`claude -p --output-format stream-json`) ; faux `agent_fake.FakeAgent` (script de jeu : `say`, `finish`, `vanish`) | le lancement et la lecture de flux de `bin/guildery`, `bin/lib/factory.py` |
| `side_ask.py` | une question de côté à Claude Code (SUP-10, `supervise aside`) : un tour sans outils ni session gardée (`--tools "" --no-session-persistence`, `--max-budget-usd`), sur un condensé, ou en fourche d'une session (`--resume R --fork-session`) ; par `command.run` (124 délai, 127 absent), lu par `domain/run_reading.summarize`. Module à part : `AgentRunner` et `ClaudeCli` sont au cliquet de leurs 8 verbes | port `SideAsk`: `ask(Ask) -> Answer` | réel `ClaudeAsk` ; faux `side_ask_fake.FakeAsk` (rejoue ses réponses, garde les `Ask`) | n/a (nouveau) |
| `channel.py` | où sortent les paroles de la Guildery au Directeur | port `Channel`: `send` | réels `Discord` (bot, puis webhook), `WebPush`, `LogOnly` ; faux `channel_fake.FakeChannel` | l'envoi de `bin/notify`, `bin/push` |
| `command.py` | lancer un programme de la machine et dire ce qu'il a répondu (jamais d'exception : 127 non démarré, 124 délai) | `run`, `race`, `Answer` | un seul | les `subprocess` de service (openssl, launchctl, lsof, uname…) |
| `voice.py` | la porte vers `bin/voice` (Whisper, Piper), extension Voix : les deux workers résidents, le process d'une lecture, l'en-tête WAV | `DictationWorker`: `ask`, `line`, `stop`, `why` ; `ReadingWorker`: `warm`, `ask`, `frame`, `line`, `stop`, `why` ; `SpeakProcess`: `start`, `read`, `end` ; `wav_header` | les workers de `bin/console` |
| `_launchd_render.py` | privé : le plist d'un agent launchd à partir du gabarit `ops/launchd/` | `label`, `template`, `render` | n/a | le rendu de `bin/launchd` |

### 3.3 `service` : cas d'usage

| Module | Porte | Interface publique | Remplace |
|---|---|---|---|
| `sessions.py` | toute la vie d'une session d'agent : démarrage (gardes, modèle, budget, portée), reprise, arrêt, réconciliation, pool des `improve-*` et `card-*` ; ses défauts (modèle, effort, budget) sont ceux de `domain/role_settings` ; `open(context="<id>")` (un mot-clé, pas un verbe) lit `contexts/<id>.json` et applique au lancement les surcharges du bloc `roles` du board (modèle, effort, budget, au-dessous d'un flag explicite), refuse un contexte inconnu ou un bloc invalide (2) et un rôle désactivé (3, cause `ROLE_OFF`), le skill seulement validé ; aucun appelant réel n'en passe encore | `Sessions`: `for_tree`, `open`, `tell`, `output`, `stop`, `list`, `reconcile`, `pool`, `wait` | `bin/guildery` (`spawn`, `tell`, `stop`, `reconcile`) et ses lecteurs |
| `talk.py` | les paroles entre le Directeur et les agents : dépôt, routage, expédition de la boîte de sortie, lecture des fils | `Talk`: `open`, `post`, `route`, `flush`, `messages`, `overview`, `thread` | étapes 2 et 2b de `bin/tick`, lecteurs de messages de `bin/console`, `mail.py` de la passerelle |
| `converse.py` | les tours de conversation des agents et ce qu'ils lisent ; comités ; lecteur de demandes | `Converse`: `open`, `current`, `history`, `pending`, `turn`, `committee`, `brief` | `bin/conversation`, `bin/converse`, `bin/committee`, `bin/brief`, `bin/lib/converse-resume.sh` |
| `notify.py` | un message au Directeur, hors de la boucle | `Notify`: `open`, `channels`, `send` | `bin/notify` |
| `ledger.py` | ce qui s'est passé et ce que cela a coûté : événements, journal, coûts, quota réel et allure | `Ledger`: `record`, `events`, `journal`, `cost`, `quota`, `for_tree`, `usage`, `stats` | `bin/usage`, les lecteurs de coûts de `bin/console` et de la passerelle |
| `switches.py` | ce que disent les fichiers-drapeaux (PAUSE, quota.hardstop, NO_BUILD, NO_IMPROVE, DISCORD_OFF, REMOTE_HOLD) : présence, motif (première ligne), surcharge `PAUSE_FILE`/`HARDSTOP_FILE` de `guildery.conf`, texte du refus (celui de `limits.flag_refusal`) ; lu aussi par la passerelle de la console v2 et `bin/lib/plumbing.py` | `Switches`: `path`, `on`, `held`, `refusal`, `flags`, `turn`, `wake` (les gestes de la console sur ces fichiers : couper ou rétablir un interrupteur ou une ligne, « Reprendre » qui lève l'arrêt dur et réveille le tick, le worker de vérification au retour des Répétitions, la relance du governor ; règles pures : `domain/switches.py`) | les tests d'existence refaits dans le tick, `proposal_flow`, `_compact`, `_spawn_queue`, `sessions`, la passerelle |
| `pull_requests.py` | ce qui est propre à une PR produit : boîte de taille, fusion, tests ciblés, travaux des chantiers | `PullRequests`: `open`, `chantiers`, `size`, `run_tests`, `merge` | `bin/pr-size`, `bin/auto-merge`, `bin/release-merge`, `bin/testrun` |
| `publication.py` | les portes de publication d'une release fusionnée (merged, paquets, publiée, en ligne) suivies jusqu'à « en ligne » : archives, releases GitHub, page des notes, événements `release.gate`, message dans la conversation de la release (règle pure : `domain/release_publication.py`) | `Publication`: `for_tree`, `pending`, `refresh` | `release_gates.py` de la passerelle |
| `release_summaries.py` | le résumé « ce que ça change » de chaque release, écrit par le modèle éclaireur dans une session `summary-<v>`, rythme et empreinte (règle pure : `domain/release_summary.py`) | `Summaries`: `for_tree`, `auto`, `generate` | `release_summaries.py` de la passerelle |
| `remote_audit.py` | la comptabilité de l'accès distant à la console : l'usage de chaque appareil, les refus (par adresse, 20 derniers), un événement `remote.refused` par adresse, raison et minute, la coupure ou la réouverture faite sur Discord (`remote.cut`, `remote.reopen`), le panneau `runtime/remote.json` écrit s'il a changé ; le juge d'accès (`api.access.Rules`) lui est passé : le service n'importe pas `api` | `RemoteAudit`: `admit`, `flush`, `reload` | `Audit` de `access.py` de la passerelle, le `Remote` de la v1 |
| `watcher.py` | les tours de fond de la console quand la v1 ne tourne plus : qui tient la main (jamais deux écrivains, un doute vaut « la v1 tourne »), quelles tâches partent (jamais deux fois la même), ce qui a échoué ; règles dans `domain/watch.py`, ni thread ni horloge | `Watcher`: `turn`, `finished`, `health` | `watcher()` de `bin/console` (périodes, passage de main), `Loops` de la passerelle |
| `account.py` | le compte Claude Code connecté (`claude auth status --json`, cache de 60 s, e-mails masqués par défaut) | `Accounts`: `open`, `read` | le lecteur de compte de `quota.py` de la passerelle |
| `budget.py` | la consigne de budget du Directeur (`operating/budget.json`) : lecture, écriture, message au governor, réveil du tick ; règles pures : `domain/budget_order.py` | `Budget`: `read`, `set` | les écritures de `release_cmd_switch.py` de la passerelle |
| `verification.py` | la file de vérification à un créneau (ci-fast d'une PR, make ci d'une release, d'un lot deps ou auto), son worker et ci-prep | `Verifier`: `open`, `verify`, `work`, `status` | `bin/verify`, `bin/ci-prep`, l'étape `verify` du tick |
| `release_flow.py` | la vie d'une release produit telle que la console la lit et la pilote : tableau, vue, commandes du Directeur, lecture GitHub | `ReleaseFlow`: `command`, `list`, `view`, `pull`, `refresh`, `forget`, `lines` | une douzaine de modules de la passerelle, `refresh_gh` de `bin/console` |
| `proposal_flow.py` | la vie d'une carte du board (proposition d'amélioration ou carte de contexte) : lecture, décisions du Directeur, idées ; une carte en mode `orchestrated` (journal armé) y est lue depuis son journal (son Go, son idée, son orchestrateur `card-<id>`), non depuis `bridge/inbox` ; ses gestes (`decide`, la réponse à une question, « Relancer ») s'écrivent dans son journal (`ProposalFlow.journal`, une propriété) ou dans `runtime/cards/<id>.retry`, jamais dans `bridge/inbox` ; `idea(parent=)` arme une carte fille et note la ligne `child` sur sa mère (une carte méta se lit « méta : k/n livrées » et se clôt par sa validation : `delivered`) | `ProposalFlow`: `board`, `contexts`, `read_context`, `decide`, `idea`, `landings` | `/api/proposal`, `write_inbox`, `improvements()` de `bin/console` |
| `card_journal.py` | le journal d'une carte orchestrée, seul à l'écrire : une ligne par parole (armed, say, frame, ask, answer, phase, proof, build, ready, blocked, child : la ligne du moteur d'une sous-carte, `card <id> split` ; `parent` à l'armement de la fille) sous le verrou `runtime/cards/<id>.lock`, ses gardes (NO_IMPROVE, carte inconnue, mode, état), le cadrage (`memory/log/proposals/<id>.json`), le worktree `.worktrees/improve-<id>`, la preuve (`bridge/review/improve-<id>[-<nom>]`), un événement `card.<kind>` par ligne ; lu par `ProposalFlow` (règles : `domain/card_log.py`, `domain/framing.py`) | `CardJournal`: `journals`, `thread`, `record`, `frame`, `build`, `proof` (`CardRefused` : code 1 inconnue, 2 invalide, 3 refusée, 4 indisponible) | n/a (nouveau) |
| `board_files.py` | la définition du board en lecture seule : la liste des fichiers du catalogue présents dans le home (taille en octets), le texte brut d'un seul, refusé hors catalogue, par lien symbolique, au-delà du plafond, hors UTF-8 ou s'il porte un secret, et son `flow` (le `Flow` de `board-self.yaml` relu par `read`, mêmes gardes ; `None` si absent ou invalide) ; rien n'est écrit (règles : `domain/board_files.py`) | `BoardFiles`: `open`, `listing`, `read`, `flow` | `board_files.py` de la passerelle |
| `custody.py` | le registre de la garde, `runtime/supervision/tm/<instance>.json`, sous le verrou `runtime/supervision/registry.lock` (relu dedans, seuls les fichiers changés écrits, les clés du réveil gardées) : réglé à chaque tick depuis les journaux et les classes, la réassignation du Board Master, le compte des réveils échoués ; un registre illisible ou qui viole une règle est refusé en bloc (`custody.refused`) ; au retrait, `## Retired` et la table des places sous le mémo `memory/log/supervision/<instance>.md` ; événements `custody.*` ; lu par la signature des notes de `card_journal.py` (règles pures : `domain/custody.py`) | `Custody`: `for_tree`, `registry`, `holder`, `settle`, `reassign`, `wake_ended`, `mark` (le sous-document `wake` du tick, écrit en entier) (`CustodyRefused`) | n/a (nouveau) |
| `supervision.py` | ce que fait chaque carte orchestrée vivante, lu dans le home et classé (SUP-1, en lecture seule : journal, dernier run de `card-<id>`, mtimes de son flux, de sa transcription et de ses sous-agents, outil en vol, `runtime/cards/<id>.engine.json`, atterrissage, présence du Directeur), et la vie des superviseurs (SUP-7) : le réveil, seule entrée vers la session d'un maître de tâches `tm-<board>-<n>` ou du Board Master (une session neuve plafonnée à `SUP_WAKE_USD`, gardée par NO_IMPROVE, PAUSE, la dépense du jour de sa famille, `SUP_CONCURRENT`, un run déjà en cours, les limites de `Sessions.open`, sous `runtime/supervision/wake.lock` ; avec `SUP_RESIDENT=on` un task-master reste dans une session RÉSIDENTE ouverte sur un FIFO `runtime/supervision/resident/<instance>.fifo` (plafond = celui du jour de sa famille, compté à son coût réel, hors `SUP_CONCURRENT`, `SUP_RESIDENT_MAX` à la fois) : un réveil ou un message posté à sa boîte lui est alors envoyé comme un tour suivant, `Wake("fed")`, au lieu d'ouvrir une session), sa boîte `runtime/supervision/inbox/<rôle>/` et ce qu'un réveil terminé en consomme, ses réponses (`outbox/<rôle>.jsonl`), le ledger des actes `runtime/supervision/actions.jsonl`, les incidents des derniers jours (règles pures : `domain/supervision.py`, `domain/presence.py`, `domain/supervise_caps.py`, `domain/incidents.py`) | `Supervision`: `for_tree`, `scan`, `wake`, `act`, `post`, `settle`, `reply`, `incidents` | n/a (nouveau) |
| `supervise_verbs.py` | ce que la session d'un superviseur peut faire à une carte, `bin/guildery supervise <verbe>` (SUP-9) : une seule entrée, toutes les gardes dedans (arguments, appelant `tm-*` ou Board Master par `GUILDERY_SESSION_ID` puis les processus ancêtres (`switches.supervisor_caller` : il identifie la session appelante, ce n'est pas une frontière de sécurité contre un superviseur hostile, du même utilisateur unix, qui peut réécrire le rôle de son propre enregistrement de session, détacher un processus (`setsid`) pour que la remontée des ancêtres ne trouve rien, ou écrire les fichiers d'état lui-même ; l'isolation réelle serait un utilisateur unix séparé, une suite à faire), verbes de son genre et `SUP_BM_ACTS`, NO_IMPROVE, carte vivante, garde par `Custody.holder`, classe, plafonds lus et ligne écrite sous `runtime/supervision/verbs.lock`), puis l'effet (look, aside par `SideAsk`, note par `CardJournal`, nudge et rebase par `Sessions.tell`, stop, retry, grant, escalate, reply (la réponse d'un task-master au Directeur, après un message de lui), memo, reassign, report, tell-director, message, propose par `ProposalFlow.idea`) ; les plafonds « par réveil » d'un résident comptent par tour (`<session>#<tour>`) et une ligne du ledger ; un refus est le code 3 et une ligne `refused: …` | `SupervisorVerbs`: `for_tree`, `call(Call) -> Done` | n/a (nouveau) |
| `supervision_board.py` | ce que lit le panneau Supervision de la console (SUP-12), sans rien écrire : les instances du registre (via `Custody.registry()`) et leurs places, la classe et les épisodes ouverts de chaque carte vivante (`runtime/supervision/cards/<id>.json`), le dernier réveil, le mémo (extrait), le fil (boîte en attente et lue, réponses), la dépense du jour de chaque famille contre son plafond (`supervise_caps.spent`), le Board Master (absent sans `operating/prompts/boardmaster.md`, son rapport, ce qu'il dit au Directeur), les questions de côté ; des instants seulement, aucun âge (règles pures : `domain/supervision_board.py`) | `SupervisionBoard`: `for_tree`, `overview` | `GET /api/supervision` de la passerelle |
| `role_settings.py` | la table des rôles de session lue dans les fichiers d'un arbre, en lecture seule, pour la page Rôles et modèles : `model-policy.json` et `workflows.json` (`Settings.operating`), les valeurs de `guildery.conf` (`operating/workers.json` y est déjà appliqué aux `BUILD_*`), les boards `$INSTANCE_DIR/contexts/*.json` que `ProposalFlow.contexts()` accepte (par nom de fichier, `CONTEXT_ID`) et les dossiers de `.claude/skills/` ; Self est le template, sans fichier ; un bloc `roles` invalide est une faute de ce board, jamais une erreur de la table ; tant qu'aucun lancement ne passe un board (`LAUNCH_PASSES_BOARD`, faux), les surcharges d'un board sont montrées `applied` faux, `wired` faux et `why` dit pourquoi ; rien n'est écrit (règles : `domain/role_settings.py`) | `RoleSettings`: `for_tree`, `table` | `roles.py` de la passerelle |
| `land.py` | atterrir une branche de la Guildery dans `main`, une à la fois (étapes, événements `land.*`, codes 0 à 5 inchangés ; un seul commit de squash par atterrissage : la branche rebasée devient un commit sur `main`) | `Land`: `open`, `land`, `full_suite`, `status` | `bin/land` (ancien bash : `bin/land.bash`) |
| `heartbeat.py` | les pas du tick, dans un seul processus par passe | `Heartbeat`: `open`, `steps`, `step`, `run`, `exports` | `bin/tick`, étapes 1 à 4b (voir 3.5) |
| `sync.py` | pousser `main` vers origin, sous le verrou des atterrissages | `Sync`: `open`, `run` | `bin/sync` |
| `stacks.py` | une pile vivante inklyne par branche `release/*` | `Stacks`: `open`, `up`, `down`, `rm`, `refresh`, `want`, `run` | `bin/stack` |
| `stack_portal.py` | les piles vues par le Directeur et la connexion à l'une d'elles | `Portal`: `open`, `token`, `bind`, `port`, `stacks`, `listing`, `url`, `tunnel`, `login`, `admit` | `bin/stack-portal` |
| `demo.py` | les fichiers de démonstration de `bridge/review/` servis en LAN | `Demo`: `root`, `token`, `links`, `allows`, `file` | `bin/serve-demo` |
| `voice.py` | la dictée et la lecture à voix haute (extension Voix, `operating/modules.json` id `voix`), sans HTTP : verrous (le GPU n'en sert qu'un), replis « un seul coup », événements `voice.*`, le statut de chaque échec | `Voice`: `open`, `parse_from`, `transcribe`, `speak_request`, `speak`, `warm`, `close` (`Refused` avant le premier morceau, `Cut` après) | les routes `/api/transcribe`, `/api/speak`, `/api/voice/warm` de `bin/console` (la v1 garde les siennes) |
| `tls.py` | l'autorité locale et le certificat serveur de la console | `Tls`: `open`, `issue` | `bin/tls` |
| `transcripts.py` | déplacer les transcriptions de sessions hors de la partition système, une fois | `Transcripts`: `open`, `relocate` | `bin/relocate-transcripts` |
| `units.py` | démarrer, redémarrer, interroger un service Guildery quel que soit le gestionnaire | `Units`: `open`, `start`, `restart`, `state` | `bin/lib/svc` |
| `launch_agents.py` | les services de la Guildery comme agents launchd (macOS) | `LaunchAgents`: `open`, `known`, `install`, `uninstall`, `status` | `bin/launchd` |
| `doctor.py` | ce dont le moteur a besoin sur cette machine, vérifié | `Doctor`: `check` | `bin/doctor` |
| `console_login.py` | le login de la console (v2) : lire l'identifiant enregistré, poser un nouveau mot de passe (nouveau sel, nouveau secret : tous les appareils se reconnectent ; écriture atomique 0600 par `StateStore`) ; la vérification d'un login reste `api.access.Session` | `ConsoleLogin`: `open`, `user`, `set` | `bin/console passwd` |
| `instance_new.py`, `instance_link.py` | nouvelle instance en une commande ; l'instance et le moteur se parlent sur GitHub (modèle « fork », remplacé par Roots, gardé) | `InstanceNew`: `create`, `adopt`, `check` ; `InstanceLink`: `open`, `request`, `review_prs` | `bin/instance-new`, `bin/instance-request`, `bin/instance-prs` |

Sous-modules privés d'un module public (préfixe `_`, jamais importés par l'`api`) :

| Privé | Appartient à | Porte |
|---|---|---|
| `_build.py`, `_work.py` | `PullRequests.chantiers()` (`Chantiers`: `build`, `review`, `sweep`) | `bin/build`, `bin/pr-review`, `bin/sweep` |
| `_release_board.py`, `_release_sheet.py`, `_release_ship.py`, `_release_pull.py`, `_release_commands.py`, `_release_dialogue.py`, `_release_lines.py`, `_release_common.py` | `ReleaseFlow` (façade de 130 lignes : état, verrous, mémo, délégation) | le tableau (lectures, mémo, lignes, ordre, plan, archives, portes) ; la fiche d'une release (périmètre, grill, revue, mise au carré, livraison, lots, runs `make ci`) et ses contrôles de livraison (fonctions pures) ; une PR et les sections de la page ; les commandes qui écrivent (plan, nouvelle release, revue, verdict, fusion) ; le grill, les demandes et le courrier ; les lignes de production ; ce qu'ils partagent |
| `_gh_sync.py` (façade `GhSync`: `refresh`, `diff`, la lecture, le catalogue de preuves), `_gh_releases.py`, `_gh_lots.py`, `_gh_facts.py`, `_gh_archive.py`, `_gh_diff.py`, `_gh_common.py` | `ReleaseFlow` | la lecture GitHub de la console, le cache `runtime/console-gh.json`, le rangement des fusionnées, le diff d'une PR |
| `_verify_queue.py` | les collaborateurs de `Verifier`, `PullRequests.run_tests`, la cale de `bin/lib/verify_queue.py` | `VerifyQueue` : les fichiers de `runtime/verify/` (chemins, verrou, ordre, créneau, réponses, marqueurs ciblés, instantané) ; les noms de module que d'autres importent (`priority`, `front`, `snapshot`, `run_profiled`, `result_row`…) en sont des délégués |
| `_verify_run.py` | `_verify_queue` (ré-export), `Worker` | `run_profiled`, `take_pg_lock`, l'échantillon de charge, `run_shell` |
| `_verify_admission.py`, `_verify_worker.py`, `_verify_feed.py`, `_verify_prepare.py` | `Verifier`, qui les compose (dépendances explicites, plus de mixins) | `Admission` (rapide, série, complète) ; `Worker` (`run`, `kick`) ; `Feeder` (import-full, auto-scan, prefetch) ; `Worktrees` (git, worktrees des lots, ledger, guérison) et `_Prep` (ci-prep) |
| `_pr_merge.py`, `_pr_size.py`, `_pr_testrun.py` | `PullRequests`, qui les compose | `Merger.merge` (les verdicts, le vert de ci-fast, la portée des objectifs, la fusion), `Sizer.size` (la mesure git et la boîte), `TargetedRuns.run` (le verrou Postgres, les signaux, l'enregistrement), chacun sur des ports explicites ; `_pr_merge` garde `PROTECTED`, `_allowed`, `_objective`, `_routine_of` que `bin/lib/auto_scope.py` et `_build.py` importent |
| `_pr_config.py` | `PullRequests`, `Verifier` | `Config`, `Tuning`, `Refused` |
| `_converse.py` | `Converse` | rendu d'une conversation, mots d'un prompt de tour, règle de non-reprise d'une session lourde |
| `_followups.py`, `_cloud.py`, `_spawn_queue.py` | `Sessions` | fin d'un run (`Followups`, `Control` dont `card_mode` : `card_mode` de `operating/workers.json`, `bin/guildery card-mode` ; absent, il vaut `orchestrated` si le prompt de l'orchestrateur est installé, sinon `classic` : règle `board_mode` de `domain/card_log.py`), builder dans le cloud de Claude Code, file d'attente des chantiers et pool |
| `_compact.py` | `Control.compact` | `bin/compact` (journaux, revues quotidienne, hebdomadaire, production) |
| `_usage.py` | `Ledger` | lecture du quota réel, fraîcheur, rythme des 24 h, chiffres de `usage --json` |
| `_stack_layout.py` | `Stacks`, `Portal` | où vit une pile et ce qu'on en sait |
| `_land_ctx.py`, `_land_checks.py`, `_land_merge.py`, `_land_deploy.py`, `_land_full.py`, `_land_batch.py`, `_land_services.py` | `Land` | contexte partagé, contrôles de syntaxe et décompte des tests, travail non commité du home, build console v2 / services à relancer / revert, suite complète en arrière-plan, atterrissages non vérifiés (runtime/land-unverified.json: 5 ou 20 min, une suite pour le lot), vrai gestionnaire de services |
| `_tick_pass.py`, `_tick_messages.py`, `_tick_land.py`, `_tick_quota.py`, `_tick_turns.py`, `_tick_cards.py` | `Heartbeat` | une passe (horloge, dry run, actes), puis un groupe de pas chacun ; `_tick_land` lit aussi les journaux : une carte orchestrée y lande dès que son journal dit `ready` (aucun run `card-<id>` en cours) et ses refus et son atterrissage vont à sa session par `Sessions.tell` ; `_tick_cards` : la corvée des cartes orchestrées (pas `cards`, 3'') lance `card-<id>`, lui livre par `Sessions.tell` les réponses du Directeur écrites dans le journal (curseur `runtime/cards/<id>.engine.json`), la reprend (2 fois au plus) puis prévient le governor |
| `_tick_supervise.py`, `_tick_boardmaster.py` | `Heartbeat` (`_tick_boardmaster` : privé de `_tick_supervise`) | le pas 3''' supervise, juste après `cards` (SUP-2, SUP-11, SUP-13) : chaque carte orchestrée vivante classée (`Supervision.scan`), ses épisodes avancés (`domain/episodes.py`, `runtime/supervision/cards/<id>.json`, un `incident.card` v2 à la fermeture d'un épisode), la garde réglée (`Custody.settle`), la vie des réveils comptée (`runtime/supervision/tm/<id>.json`, `boardmaster.json`, deux échecs : `incident.board` supervisor-failed), puis les réveils selon `SUP_WAKE` et `SUP_BM` (off, dry, on : `Supervision.wake`) ; un résident en cours n'est pas un réveil en cours (le changement lui est envoyé, `, k fed`), et le tick le ferme (`SUP_RESIDENT` ou `SUP_WAKE` plus on, instance retirée, plafond du jour, nouveau jour de Paris, `SUP_RESIDENT_MAX_H`) ; sauté sous NO_IMPROVE et PAUSE (un résident y est fermé d'abord) |
| `_tick_escalate.py` | les pas `_tick_cards` et `_tick_land` de `Heartbeat` | qui entend les escalades du tick sur une carte orchestrée (SUP-14, `domain/escalation.py`) : le courrier du governor comme avant, ou un message dans la boîte du Board Master (jamais les deux) ; à chaque passe des cartes, `sweep` renvoie au governor (ligne `forwarded: boardmaster`) les escalades que le Board Master n'a pas prises à temps |

### 3.4 `api` : points d'entrée

- `api/access.py` : qui peut parler à la console, et le login qui l'admet (règles de `bin/console`, `Remote.allowed` et
  `bin/lib/remote.py` en un module sans framework : la passerelle transforme une requête en `Request`, demande `admit`). Interface :
  `admit`, `login_refusal`, `Rules`, `Session`, `Request`, `Allowed`, `Refused`.
- `api/cli/<nom>.py` : un module par script porté, avec `main(argv, home) -> int`. Arguments, messages et codes de sortie du
  bash d'origine ; le travail est dans un service. `api/cli/_chantiers.py` est le démarrage commun de `bin/pr-review`, `bin/sweep`, `bin/build`.
  `api/cli/_supervise.py` (`bin/guildery supervise scan|wake|<verbe>` : `Supervision.scan`, `Supervision.wake`, `SupervisorVerbs.call` ;
  codes 0 fait, 1 échoué, 2 invalide, 3 refusé ou retenu) et `api/cli/_incidents.py` (`bin/guildery incidents [--days N] [--json] [--list]` :
  `Supervision.incidents` et `domain/incidents.aggregate`, en lecture seule) sont des verbes de `guildery`, privés : seul `api/cli/guildery.py` les importe.

| `api/cli/…` | `bin/…` | `api/cli/…` | `bin/…` |
|---|---|---|---|
| `guildery` (verbe `card <id> frame\|ask\|say\|build\|phase\|proof\|ready\|blocked\|thread` : le journal d'une carte orchestrée, sans `Sessions` ; codes 0 fait, 1 inconnue, 2 invalide, 3 refusé, 4 indisponible) | `guildery` | `release_merge` | `release-merge` |
| `notify` | `notify` | `relocate_transcripts` | `relocate-transcripts` |
| `conversation`, `converse`, `committee`, `brief` | idem | `serve_demo` | `serve-demo` |
| `usage` | `usage` | `spawn_drain` | `spawn-drain` |
| `pr_review`, `pr_size`, `sweep`, `build` | `pr-review`, `pr-size`, `sweep`, `build` | `stack`, `stack_portal` | `stack`, `stack-portal` |
| `compact`, `sync`, `doctor`, `tls`, `launchd` | idem | `svc` | `lib/svc` |
| `verify`, `testrun`, `ci_prep`, `auto_merge` | `verify`, `testrun`, `ci-prep`, `auto-merge` | `instance_new`, `instance_prs`, `instance_request` | `instance-new`, `instance-prs`, `instance-request` |
| `land` | `land` | `tick` | `tick` (étapes 1 à 4b seulement) |
| `passwd` | `passwd` (porté hors de `bin/console passwd`, pas de `.bash`) | | |

### 3.5 Le tick : « en cours de finalisation »

`bin/tick` (830 lignes ; l'ancien script de 1 224 lignes est gardé en `bin/tick.bash`) n'est PAS entièrement porté. Dans `main` :

- Portés (`service/heartbeat.py`, groupes `_tick_*`, entrée `api/cli/tick.py`) : reconcile (1), observe (1b), verify (1c), route (2), flush (2b),
  land (2c) et improve-queue, pause (3), build (3'), cards (3'', corvée des cartes orchestrées), quota (4), spawn-queue (4), dispatch (4b). Deux démarrages Python par passe.
- Restent en bash dans `bin/tick` : le déroulé de la passe, le verrou, `--dry-run` côté bash, les pas 5 (sweep, brief, étapes de
  release, publish, drive…) et 6 (garde du gouverneur et son run d'ops). Le port est en cours de finalisation par un autre agent ;
  relire `bin/tick` et `service/heartbeat.py` avant de s'appuyer sur ce paragraphe.

## 4. Le front : console v2

`console2/` en deux étages, plus la passerelle.

**Orchestration (donne les données et les commandes, ne dessine rien)**
- `console2/app/composables/*.ts` : un composable par besoin (`useBoardLive`, `useCardDetail` + `card-detail/{load,actions,overlays}`, `useCommand`,
  `useSessions`, `useQuota`, `useReleases`, `useGateway`, `useSwitches`, `useMail`, `useSupervision`, `usePoll`…) ; le modèle pur est dans
  `console2/app/utils/*.ts` (`boardModel`, `cardView`, `consumption`, `supervision`…) et `console2/wire/delta.ts` (deltas du flux).
- `console2/server/` (Nitro) : `api/**` relaie vers la passerelle (`state`, `stream`, `card/[task]`, `session/[id]`, `release/[id]`, `mail`,
  `board/[kind]/{files,file,flow}`, `command.post`, `host`, `host/history` (`gateway/relay-host-history.ts`), `settings`, `switches`, `consumption`, `review/media`, `health`, `supervision`, `incidents`, `supervision/message.post` par `gateway/relay-supervision.ts`), `routes/{login,logout}`, `middleware/{access,csrf,security-headers,build-header}`,
  `gateway/{guard,csrf,errors,artifact}` et `utils/{gateway,guard}`. Le TLS, le cookie et le CSRF restent ici.
- `console2/contract/` : le contrat de la passerelle, vendu depuis Debussy (`LOCAL-PATCHES.md` liste les écarts).

**Présentation (dessine, n'appelle ni la passerelle ni `fetch`)**
- `console2/app/components/**` (`card/`, `control/`, `home/`, `release/`, `session/`, plus les composants racine : `BoardColumn`, `CardTile`, `ChatDock`…),
  `console2/app/pages/**`, `layouts/default.vue`, `app.vue`.

**Passerelle** (`console2/gateway/guildery_gateway/`, FastAPI) : traduit le contrat en appels du paquet `guildery` (`app.py`, `state.py`, `stream.py`,
`commands.py`, `releases.py`, `sessions.py`, `consumption.py`, `mail.py`, `board_files.py`, `roles.py`, `loops.py`…). L'historique de la machine : `bin/observe` ajoute un relevé toutes les 5 min à `runtime/host-samples.jsonl` (gardé 7 jours), `host_history.py` sert `GET /api/host/history?period=24h|7d|30d` (24 h et 7 j depuis ce fichier, 30 j depuis les événements horaires `host.sample` du journal ; un dict simple, lecture seule), relayé par `server/api/host/history.get.ts`, tracé par `useHostHistory` et `control/HostHistory.vue` sur la page Machine ; types dans `console2/contract-guildery/host-history.ts`. La supervision (SUP-12) : `supervision.py` sert `GET /api/supervision`
(`SupervisionBoard.overview`) et `POST /api/supervision/message` (un fichier `from: director` de `runtime/supervision/inbox/<to>/` par `Supervision.post`, aucun réveil, mais le message est envoyé tout de suite à un task-master résident vivant ;
409 sous NO_IMPROVE), `incidents.py` sert `GET /api/incidents?days&cause&card&board` (`Supervision.incidents` et `domain/incidents.aggregate`, comme
`bin/guildery incidents --json`) ; leurs types sont dans `console2/contract-guildery/supervision.ts`. Pages : `/control/supervision`, `/control/incidents`. `loops.py` tient les tâches de fond de l'ancienne
console (`watcher()` de `bin/console`) quand l'unité `guildery-console` (qui n'existe plus) est inactive (`GATEWAY_LOOPS=auto`). Plusieurs modules citent encore
`bin/console` dans leurs commentaires (parité), aucun ne l'importe.
Trois routes en lecture seule servent la définition du board `self` (`board_files.py` -> `BoardFiles`, MAPPING.md § 30) : `GET /api/board/{kind}/files` (la liste), `GET /api/board/{kind}/file?path=` (le texte brut) et `GET /api/board/{kind}/flow` (le board décrit par `board-self.yaml`) ; 404 pour tout le reste, 405 en écriture ; la console les relaie par `server/api/board/[kind]/{files,file,flow}.get.ts`.
Une route en lecture seule sert la page Rôles et modèles (`roles.py` -> `RoleSettings`, MAPPING.md § 31) : `GET /api/roles` (capacité `roles-models`), relayée par `server/api/roles.get.ts`.

## 5. Les tests

| Palier | Où | Ce qu'il fait | Quand |
|---|---|---|---|
| Rapide, sans sous-processus | `tests/guildery/` (services, ports et domaine avec faux, pas d'horloge réelle ni de `sleep`), `tests/test_architecture.py`, noyau `tests/impact.json` (`test_layers`, `test_modules`, `test_plumbing`, `test_python312`, `test_copy_lexicon`) | règles, états, orchestration sur `FakeGithub`, `FakeAgent`, `FakeHost`, `FakeChannel` | `bin/test --fast` pendant le travail |
| Parité (sous-processus) | `tests/*.py`, `tests/bin/`, `tests/lib/` | lancent les vrais scripts avec un faux `claude`/`gh`/`curl` en tête de PATH : le filet de parité du port | `bin/test` complet, une fois en fin de travail |
| Console v1 | `tests/console/` | la console v1 tant que son code est conservé | complet |
| Passerelle | `tests/test_console2_gateway.py` (pytest de `console2/gateway/tests/` dans un venv temporaire), `test_console2_service.py`, `test_console2_node.py`, `test_console2_vendored.py` | passerelle FastAPI, service, tests Node de la console, contrat vendu | complet |
| Node | `tests/**/*.test.mjs` (`node --test`) ; `console2/**/*.test.ts` (`node --test`, script `test` de `console2/package.json`) via `test_console2_node.py` | modèles, relais et gardes du front | complet ; le rapide ne lance que les `.mjs` touchés |

- `bin/test` (bash >= 5 exigé) : crée un dossier de faux `claude` et `omp` (écrivent leur appel et sortent en 1 : tout appel d'agent réel fait échouer le run), met
  l'interpréteur de `bin/lib/python312` en `python3`, retire `GUILDERY_HOME` et la configuration git de la machine, puis lance
  `bin/lib/suite.py`.
- `bin/lib/suite.py` : découvre les tests comme `unittest discover -s tests -t .`, un module = une unité, un module long (durées dans
  `bin/lib/test-durations.json`, au-delà de 15 s) est coupé en tronçons d'environ 12 s, les unités tournent en parallèle
  (`GUILDERY_TEST_JOBS`, défaut le nombre de coeurs), les plus longues d'abord, chacune avec son `TMPDIR`. Seules les sorties des échecs sont
  imprimées, puis les lignes que lit `bin/land` (`Ran N tests`, `# tests M`, `Suite T tests`). `--fast [FICHIER…]` ne lance que le noyau
  et les tests que `tests/impact.json` associe aux fichiers touchés ; un chemin inconnu ou de la liste `full` lance tout. `--record` réécrit les durées.
- **Budget de 60 s** : `WALL_BUDGET_S = 60` dans `suite.py` ; la suite imprime `Suite wall Ns (budget 60 s)` et un avertissement au-delà (ce n'est pas un
  échec).
- `bin/land` ne juge ni la suppression ou le renommage d'un test, ni le décompte : le patrimoine de tests évolue (2026-11-03). Le décompte reste noté dans `land.ok` (`tests: N`).

## 6. La convention de port d'un script

1. Le travail va dans un service (`service/`), l'adaptation (arguments, sorties, codes) dans `api/cli/<nom>.py` avec `main(argv, home) -> int`.
2. `bin/<nom>` devient un lanceur : `exec "$(dirname "$(readlink -f "$0")")/lib/pyrun" <nom> "$@"` (le `<nom>` est le nom du module, tirets du script
   devenus soulignés : `pr-review` appelle `pr_review`).
3. `bin/lib/pyrun` choisit l'interpréteur (`bin/lib/python312`), met `src/` dans `PYTHONPATH`, importe `guildery.api.cli.<nom>` et sort avec la valeur de `main`.
4. L'ancien script est gardé en `bin/<nom>.bash`, copie exécutable que rien ne référence : retour arrière par simple remplacement du lanceur.
5. Mêmes arguments, mêmes codes de sortie, mêmes messages, mêmes fichiers, mêmes lignes de `runtime/logs/tick.log` ; la suite existante en est le filet.

`bin/*.bash` présents : `brief`, `build`, `committee`, `compact`, `conversation`, `converse`, `doctor`, `guildery`, `instance-new`, `instance-prs`,
`instance-request`, `land`, `launchd`, `notify`, `pr-review`, `relocate-transcripts`, `spawn-drain`, `stack`, `sweep`, `sync`, `tick`, `tls`, `usage`
(23 fichiers).

Variantes : `bin/auto-merge`, `bin/ci-prep`, `bin/pr-size`, `bin/release-merge`, `bin/testrun`, `bin/verify` étaient des scripts Python : ils restent des scripts
Python de 26 à 105 lignes qui ajoutent `src/` à `sys.path` et appellent `guildery.api.cli.<nom>.main` (pas de `.bash`). `bin/serve-demo` et `bin/stack-portal`
sont des lanceurs `pyrun`, de même que `bin/lib/svc` (`pyrun svc`) ; leur ancien code (`*.legacy`, `svc.bash`) a été supprimé.

Restent hors port : `bin/tick` (partiel, 3.5), `bin/console2`, `bin/gateway`, `bin/responder` (lanceurs sans logique), `bin/test`, `bin/lib/python312`, `bin/lib/pyrun`,
`bin/console` (v1), et des scripts que le port n'a pas touchés (`bin/observe`, `bin/publish`, `bin/push`, `bin/grill`, `bin/straighten`, `bin/postmortem`,
`bin/voice`, `bin/release-rename`, `bin/release-review`, `bin/release-watch`) avec les 20 modules de `bin/lib/*.py` (`factory`, `release_steps`,
`verify_queue`, `remote`, `asks`, `roster`, …). `bin/lib/verify_queue.py` n'est qu'une cale : `import verify_queue` rend le module `service/_verify_queue.py` lui-même (pas une copie) pour `bin/console`, `bin/release-watch`, `bin/lib/factory.py`, la passerelle et les tests.

## 6b. Cartes orchestrées d'un contexte produit (Inklyne, carte 2026-11-06-d1)

Le board Inklyne (`instances/guildery/contexts/inklyne.json`, `status: wired`) peut porter des cartes orchestrées ; le mode se règle par board dans ce fichier (`board.cards`, `classic` si absent), pas dans `workers.json`. Les coutures :
- **Armement** : le board est vide (`board.issues` et `board.prs` à `false`) ; les Entrées (sans projet) sont le seul dépôt, une carte n'existe qu'armée par le Directeur (`ProposalFlow._arm` écrit le contexte). Une carte produit a pour branche `<carte>-g2-<titre>` (`branches.tag`), seule adoptée par ce board (`production._matches`).
- **Construction** : `CardJournal.build` crée le worktree dans `$INKLYNE_DIR/.worktrees/<carte>-g2-<titre>` depuis `origin/<pr_target>` après un fetch seul ; `_tick_cards` ajoute `orchestrator-context.md`, les règles `deny` (`git push`, `gh pr merge`, depuis `never`) et le dossier produit (`Launch.permissions`, fusionnées dans `--settings`) ; refus si le contexte n'est pas câblé, `INKLYNE_DIR` vide ou le dossier absent ; `_tick_land` ignore ces cartes.
- **Livraison** : après `ready` et le validate du Directeur, le moteur (jamais la session) pousse la branche, une fois, sans force, et ouvre une PR brouillon vers `pr_target` (`runtime/cards/<id>.pr.json`) ; il refuse si `origin` a déjà une branche `<carte>-g2-*`. Le merge reste manuel.

Écarts connus :
- Les règles `deny` sous `bypassPermissions` ne sont pas vérifiées : le moteur contrôle donc `origin` lui-même avant de pousser.
- `operating/NO_IMPROVE` arrête aussi les cartes produit (`card-*` y compte comme auto-amélioration).
- Le mode des cartes se règle dans le fichier du contexte : aucun interrupteur dans la console.
- Le Go des Entrées reste classique (`ContextIntakes.go`) ; seule une idée d'un board orchestré arme une carte orchestrée.
- L'onglet diff d'une carte produit lit encore les branches `improve-*` du Guildery.
- Le cadrage d'une carte produit garde les listes de thème et de portée du Guildery (`releases`, `instance`).

## 7. Dette connue

Aucune de ces entorses n'est excusée ; les plafonds de verbes sont verrouillés par `VERB_EXCEPTIONS`, le reste n'est vérifié par aucun test.

**Plafond de 7 verbes publics dépassé** (méthodes publiques de la classe d'entrée) :
- `repository/github.py` `GhCli` : 10 (le port `Github` en a 7 ; `graphql`, `edit`, `comment` sont des ajouts de l'adaptateur, non portés par le port).
- `service/sessions.py` `Sessions` : 9 ; `repository/host.py` `Host` : 8 (les deux de `VERB_EXCEPTIONS`). Le cliquet ne mesure que les modules publics ; mesurés avec sa règle, les helpers privés dépassent aussi : `service/_tick_pass.py` `Pass` : 20, `_release_commands.py` `Commands` : 11, `_stack_layout.py` `Layout` : 10, `_spawn_queue.py` `SpawnQueue` : 10, `_followups.py` `Control` : 13 (dont `deliver`, qui sert une file de `tell` coincée), `_gh_releases.py` `Releases` : 9, `_release_board.py` `Board` : 8 (`Portal` et `Ledger` sont à 7 ou moins).
- `service/_verify_queue.py` : `VerifyQueue` (25 verbes) et `service/_verify_prepare.py` : `Worktrees` (15 verbes) sont larges, chaque appelant n'en utilise que 3 à 12 ; le couplage par héritage a disparu (voir ci-dessous), la profondeur reste à gagner, par exemple en séparant le côté lecteur du côté worker. Le plafond de 7 verbes ne mesure pas les modules privés. `_verify_queue` reste privé (`bin/lib/verify_queue.py` le montre à la console v1).
- `Verifier` (`Worker`, `Feeder`, `Admission`, `Worktrees`) et `PullRequests` (`Merger`, `Sizer`, `TargetedRuns`, `Chantiers`) sont composés d'objets à dépendances explicites : plus de mixins qui lisent la classe d'entrée (2026-11-03, rapprochés de l'ancien code sur des milliers de cas, ou par les 146 tests existants pour la file de vérification).

**Couches et privés** :
- La passerelle (`console2/gateway/guildery_gateway/`) n'instancie aucun adaptateur d'un système externe (`gh`, git, `claude`, Discord) : les services exposent des fabriques (`Sessions.for_tree`, `ProposalFlow.for_tree`, `ReleaseFlow.for_tree`, `Publication.for_tree`, `Summaries.for_tree`, `Ledger.for_tree`, `Notify.open`). Le **noyau** `StateStore` + `Settings` (les fichiers d'état, `guildery.conf`) lui est permis (Directeur, 2026-11-03) : elle est la racine de composition qui les construit pour les passer aux services ; les cacher derrière une façade serait un relais sans profondeur. Elle n'y tient pas de règle qui lit ou écrit l'état elle-même. Reste hors noyau, listé par le cliquet `GATEWAY_REPOSITORY_REACH` de `tests/test_architecture.py` : le port `Host` dans `host.py` (les mesures de la machine, qu'aucun service ne porte de façon cohérente).
- `service/converse.py` ne lit plus les privés de `service/talk.py` : la logique partagée est dans `service/_threads.py` (`Threads`, `real_parts`) ; `tests/test_architecture.py` vérifie par ast qu'aucun module ne lit un `self.<attr>._x` ni un `Module._x` d'un autre (la seule exception : `self._o`, le propriétaire d'un module-assistant privé).
- `service/proposal_flow.py` (832 lignes) et `service/sessions.py` (808) sont les deux plus gros modules restants. `service/pull_requests.py` (184 lignes, découpé en privés de 140 à 500), `service/release_flow.py` (133) et `service/_gh_sync.py` (187) sont des façades sur des parties privées (aucune ne dépasse 430 lignes) ; les crochets de test de `ReleaseFlow` (`_open`, `_view`) et de `GhSync` (`_releases`, `_archive`…) restent des méthodes de la façade qui délèguent.
- `repository/settings.py` (492 lignes) réimplémente en Python l'interprétation de `guildery.conf` (un fichier bash) : les deux doivent rester d'accord ; `tests/guildery/test_settings.py::test_the_real_file_matches_what_bash_sources` compare plus de 100 clés avec ce que bash source (pour l'instance par défaut et `mauricio`).
- `repository/agent_runner.py` (514 lignes) porte encore le port, `ClaudeCli`, le superviseur, le lancement cloud par pty et le ramassage par `/proc` ; la lecture du flux est sortie dans `domain/run_reading` (comparée à l'ancien code sur 2 700 cas, 0 écart). Le ramassage et le lancement cloud pourraient se séparer ensuite, si cela paie. `bin/guildery.bash`, `bin/observe` et `bin/lib/production.py` lisent encore du stream-json eux-mêmes.
- `bin/lib/host.py` et `repository/host.py` (examinés le 2026-11-03, non fusionnés) : l'un produit des mesures d'affichage en français avec niveaux, températures, GPU et exposition, l'autre des octets pour la passerelle et la porte de lancement ; seule une quinzaine de lignes de lecture de `/proc` se recoupent, et `tests/test_doctor.py` patche les internes de l'ancien. À revoir quand la v1 sera débranchée : `bin/lib/host.py` disparaît avec elle.
- `service/_verify_queue.py` relit `/proc/loadavg`, la pression CPU et mémoire et `MemAvailable` comme le fait `Host.load()` (`avg10` d'un côté, `avg60` de l'autre) : candidat à un lecteur unique.

**Pile** :
- Le port de `bin/tick` n'est pas fini (3.5) ; la v1 (`bin/console`, `bridge/console/`, `tests/console/`) coexiste avec la v2 en attendant la décision du Directeur ; `bin/lib/*.py` double une partie du paquet (`release_steps` y délègue la règle des portes grill et shape).
- `bin/lib/python312` retombe encore sur Python 3.12 : le paquet doit rester compatible 3.12 (aucun test ne le vérifie sous 3.12).
- `console2/gateway/` a ses propres dépendances (fastapi, uvicorn) hors du paquet sans dépendance ; la passerelle importe `guildery` par `PYTHONPATH`.
- Le front n'a pas de test qui interdise à un composant de présentation d'appeler la passerelle.
