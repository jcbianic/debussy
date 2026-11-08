# Audit d'architecture de la Guildery : modules, couplages, tests, découpage (proposition 2026-10-04-d7)

> **Remplacé par `docs/operating/architecture.md` : cet audit date d'avant la migration (états de fichiers et mesures périmés).**
> Les modules, les tailles et les couplages décrits plus bas sont ceux du 2026-10-04 ; le texte est gardé tel quel.

Mesuré le 2026-10-04 sur `main` à `8b262b9`, en lecture seule, depuis le worktree
`guildery-improve-2026-10-04-d7` : `bin/`, `bin/lib/`, `bridge/console/`, `core/prompts/`,
`guildery.conf`, `core/ops/systemd/`, plus `git log` et les événements `land.*` du home
(`memory/log/events/2026-10-0{2,3,4}.jsonl`, lus, pas écrits). Rien n'a été lancé sur la maison.
Les seules exécutions sont listées sous *Méthode*.

Les numéros de ligne renvoient à `8b262b9`. Ils bougeront dès la première tranche, mais les noms
de fonctions restent valables.

Pendant l'audit, `main` a avancé jusqu'à `4a10d3e` avec quatre commits : `858046c`, `886a5f8`
(d5), `f22f4fd` (d6) et `4a10d3e` (d3). Les trois premiers touchent `bin/console`, et deux d'entre
eux touchent aussi `index.html`. À `4a10d3e`, `bin/console` fait 4 322 lignes (138 définitions) et
`index.html` 3 258 lignes (184 fonctions). La tendance mesurée ici se confirme pendant la mesure
elle-même.

## En bref

1. **Deux fichiers concentrent le travail et les conflits.** Sur les 30 `land.ok` du 02 au 04/10,
   18 touchent `bridge/console/index.html` et 14 touchent `bin/console`. Sur 7 jours, 60 commits
   touchent l'un ou l'autre et 35 touchent les deux. 69 % des lignes de `bin/console` et 63 % de
   celles d'`index.html` ont été écrites depuis le 2026-10-02 (`git blame`).
2. **Aucun test de comportement.** Le dépôt n'a pas de `core/tests/`, ni `unittest`, ni `node:test`.
   Seule `bin/lib/usage_split.py` a un auto-contrôle (`44/44 ok`, relancé ici). Contrairement à ce
   que dit la carte, `bin/lib/ux.py` n'en a pas : son `__main__` est une commande `stats`.
   `bin/land` vérifie la syntaxe fichier par fichier, mais ne voit ni `guildery.conf`, ni les 2 563
   lignes de JS en ligne d'`index.html`, ni `bin/lib/*.mjs`.
3. **Les scripts ne communiquent que par des fichiers, et ces contrats ne sont écrits nulle part.**
   - Trois écrivains d'événements, sans verrou.
   - Deux formats de courrier pour le gouverneur.
   - Deux expressions différentes pour reconnaître une « Guildery review », qui divergent déjà.
   - 53 points d'entrée HTTP entre la page et `bin/console`.
4. **Le même code est recopié d'un script à l'autre** :
   - le chargement de `guildery.conf` (5 variantes Python/Node, environ 8 sites, plus 2 idiomes
     bash) ;
   - l'heure de Paris, le frontmatter (3 versions Python, 3 bash) ;
   - les appels `gh` (4 enveloppes, la liste des PR ouvertes rapatriée 5 fois) ;
   - l'écriture atomique (environ 13 copies dans `bin/console`).
5. **Le terrain est prêt.** `bin/console` s'importe sans démarrer de serveur (0,26 s, 130 fonctions,
   5 classes). Les modules de `bin/lib` sont presque tous testables avec un dossier temporaire.
   `python3` 3.12.3 et `node` v24.12.0 suffisent, sans aucune dépendance. Six tranches S/M sont
   proposées (§ 5), à commencer par le lanceur de tests branché dans `bin/land`.

## 1. Carte des modules

### Points d'entrée

| Déclencheur | Script | Rôle |
|---|---|---|
| `guildery-tick.timer` (chaque minute) | `bin/tick` | battement de cœur : 14 tâches (§ 2) |
| `guildery-compact@{daily,weekly}.timer` | `bin/compact %i` | purges, puis session de revue quotidienne ou hebdomadaire |
| `guildery-console.service` | `bin/console` | serveur HTTP de la console, observateur de fichiers, SSE |
| `guildery-responder.service` (tmux) | `bin/responder` | relais Discord (`claude`) |
| `guildery-stack@.service`, `guildery-stack-portal.service` | `bin/stack run`, `bin/stack portal` → `bin/stack-portal` | stacks de démonstration |
| invites des sessions | `bin/build`, `bin/pr-review`, `bin/auto-merge`, `bin/serve-demo`, `bin/verify`, `bin/testrun`, `bin/pr-size`, `bin/grill gate`, `bin/debussy session tell/tell` | appelés par `governor.md`, `builder.md`, `reviewer.md` |
| à la main | `bin/land`, `bin/tls`, `bin/relocate-transcripts` | |

### Qui appelle qui

```
timer ─► bin/tick (flock runtime/tick.lock)
          ├─ la passe du moteur (`Tick.sweep`)                         tick:90
          ├─ observe [--no-gh] (arrière-plan)           tick:97-101
          ├─ verify worker | import-full                tick:107-108
          ├─ conversation --current, notify             tick:136-241
          ├─ land (branches prêtes)                     tick:206
          ├─ usage, usage check                         tick:237-238
          ├─ committee, converse ─► bin/debussy session tell      tick:265, 274
          ├─ sweep ─► pr-size                           tick:290
          ├─ brief scan ─► bin/debussy session tell               tick:295
          ├─ grill|release-review|straighten|postmortem scan
          │     └─ lib/release_steps.spawn ─► bin/debussy session tell   tick:308-311
          ├─ stack refresh                              tick:316
          └─ bin/debussy session tell governor                    tick:459
bin/debussy session tell ─► omp (setsid) ─► _watch ─► _finish ─► tick --followup   guildery:396
bin/console ─► usage, observe --no-gh, bin/debussy session tell, voice, omp -p, gh, git,
               systemctl --user start guildery-tick.service (wake, console:2790)
bin/compact ─► observe, lib/ux.py stats, bin/debussy session tell
```

Toutes les sessions passent par `bin/debussy session tell`, appelé à 8 endroits. Il n'y a que deux
autres appels de modèle : `omp -p` dans `bin/console:1576` et `claude` dans `bin/responder:37`.

Côté Python, `bin/lib` est chargé par `sys.path.insert(0, HOME/"bin/lib")` suivi d'un import simple :

| Importeur | Modules |
|---|---|
| `bin/console:81-86` | factory, asks, release_steps (RS), ux, usage_split |
| `bin/grill`, `bin/postmortem`, `bin/release-review`, `bin/straighten` | release_steps (et `RS.conf()` au niveau du module) |
| `bin/brief` | asks |
| `bin/observe` | usage_split |
| `bin/verify`, `bin/testrun` | verify_queue |
| `bin/lib/factory.py:35` | verify_queue (seule dépendance interne à `bin/lib`) |

`bin/compact:76` lance `ux.py` en sous-processus.

### Fichiers d'état : écrivains, lecteurs, formats

Un nom **en gras** signale plusieurs écrivains.

| Fichier | Écrivains | Lecteurs | Format, risque |
|---|---|---|---|
| `memory/log/events/<jour>.jsonl` | **observe `Log` (89-101), land `event()` (39-50), console `log_event` (2387)** | observe stats, console `events`/`day_kinds`/`quota_history` (971-1063), compact `events()`, index.html (carte `EV`, 2128) | JSONL ajouté sans verrou ; trois implémentations du même format |
| `runtime/mailboxes/governor/*.md` | **tick (216, 368, 380, 413), sweep, bin/debussy mail send/alert, console `/api/wake` (3272)** | tick (porte du gouverneur, 427), conversation --pending, observe | **deux formats** : une ligne `from: X` nue, ou un frontmatter `---`. Seuls alert et console écrivent via tmp + rename |
| `bridge/inbox/*.md` | **console `write_inbox` (2854, `.part`), responder, guildery `send_thread` (printf direct), review** | tick (routage vers `to-<id>/`), converse, conversation, `RS.box_messages`, observe | md + frontmatter |
| `bridge/outbox/*.md` | **sessions, tick (note /new, 131), guildery `warn_context`** | tick (horodatage par `sed -i`, vers `sent/`), conversation, console | md |
| `bridge/conversations/<fil>.json` | **console `save_settings` (.part), tick `journal_summary` (85-87, jq + mv)** | converse, conversation | JSON ; deux lire-modifier-écrire sans verrou |
| `memory/journal/<jour>.md` | **tick (79-81), gouverneur et départements (prompts)** | compact, converse, prompt du gouverneur | md ajouté |
| `bridge/asks.md` | **gouverneur, départements, comité (prompts)** | observe, `lib/asks` (brief, console), tick | liste de cases md |
| `operating/PAUSE`, `DISCORD_OFF`, `NO_BUILD` | **console, responder, tick** (PAUSE au hard-stop, effacement de DISCORD_OFF) | tick, notify, guildery, observe, console | drapeaux |
| `operating/budget.json`, `workers.json` | console | `guildery.conf` (via `jq`) | JSON |
| `operating/release-*.json`, `remote-devices.json` | console | console | JSON |
| `runtime/sessions/*.json` | guildery (verrou `<id>.json.lock`, 87) | tick, sweep, brief, RS, observe, console, factory | JSON |
| `runtime/signals.json` | console `signals` (837) | converse, committee | JSON écrit par un **GET** (`build_state`) |
| `runtime/logs/tick.log` | tick, sweep, brief, les scans (stdout) | observe (210-231 : toute ligne contenant `failed` devient `tick.error`), console | texte : ce contrat repose sur des sous-chaînes |
| `instance/guildery/departments/roster.json` | à la main | tick, guildery, converse, committee, console, RS | JSON |

### Contrats implicites, avec leurs dérives constatées

- **Événements.**
  - Types émis par observe : `session.*`, `message.*`, `mail.governor`, `handled.*`, `ask.*`,
    `pause.*`, `build.*`, `stack.*`, `tick.wake/hold/hardstop/error`, `quota.sample`, `pr.*`,
    `observe.error`.
  - Par land : `land.ok`, `land.refused`.
  - Par console : `remote.*`, `voice.*`.
  - Aucun code ne lit `land.*` (seul AGENTS.md les cite) ; le fil d'activité les affiche sous
    l'étiquette par défaut.
  - `tick.hardstop` (observe:228) n'apparaît ni dans les stats d'observe ni dans la carte `EV`
    d'index.html.
- **En-tête « Guildery review ».** `reviewer.md:57-59` demande un commentaire « headed `Guildery
  review` », sans fixer le niveau de titre. Le code le reconnaît de deux façons :
  - strict, `^## ?Guildery review` : `observe:284`, `sweep:76`, `console:1122` ;
  - souple, `^\s*#*\s*Guildery review` : `tick:334`, `sweep:215`, `auto-merge:50`.

  Avec un en-tête `### Guildery review`, la PR compte comme revue pour tick et auto-merge, mais pas
  pour observe, la console ni le test de `sweep:76`.
- **HTTP page ↔ console.** 53 points d'entrée :
  - 7 GET ;
  - 1 flux SSE (`/api/events`) ;
  - 42 POST JSON, tous routés par `act()` (`console:2901-3660`) ;
  - 3 POST binaires (`/api/upload`, `/api/transcribe`, `/api/speak`).

  Toutes les branches d'`act()` ont un appelant dans la page. Le nom de la route est le seul lien
  entre la page et le serveur, et rien ne le vérifie.
- **Fichiers JS servis.** `console:3795` sert une liste fixe (`/factory.js`, `/selfimprove.js`,
  `/lab.js`). Un nouveau fichier de vue répond 404 tant qu'on n'a pas modifié `bin/console`. Les
  deux fichiers changent donc forcément ensemble.
- **Chemins servis.** `SERVED` (index.html:1430) est une copie de `SERVABLE` (console:133) qui a
  déjà dérivé : `bridge/inbox/attachments/` y manque.
- **`GUILDERY_HOME`.**
  - Les scripts Python prennent `HOME` de `Path(__file__)` (console:80) et ignorent la variable.
  - `guildery.conf:4` l'honore s'il la trouve dans l'environnement. Les valeurs tirées de la conf
    (`DISCORD_OFF_FILE`, `CONSOLE_TLS_*`) peuvent alors pointer ailleurs que `HOME`.
  - Le lanceur de tests devra donc la retirer de l'environnement (§ 4).

## 2. Mesures par fichier

Fenêtre de 30 jours, depuis le 2026-09-04. Le premier commit date du 2026-09-22, ce qui fait 99
commits, dont 91 depuis le 2026-09-27. Définitions comptées : `def` et `class` de premier niveau
(Python), fonctions `f()` (bash), mot-clé `function` (JS).

| Fichier | Lignes | Déf. | Commits 30 j | Responsabilité ; mélanges |
|---|---:|---:|---:|---|
| `bin/console` | 4 162 | 135 (130 fn + 5 classes) | 44 | serveur, lecteurs d'état, GitHub, vues de release, accès distant, actions, voix : **9 responsabilités** |
| `bridge/console/index.html` | 3 176 | 177 | 51 | CSS (586), polices, toutes les vues sauf Usine, Labo et Auto-amélioration, boucle de rendu |
| `guildery.conf` | 261 | – | 29 | configuration exécutable (lance `jq`, `date`) ; aucune vérification au land |
| `l'ancien `guildery` (supprimé, ADR 0013)` | 567 | 27 | 17 | sessions : ps, spawn (11 sous-sujets, 133-297), watch, finish, tell, send, reconcile |
| `bin/tick` | 461 | 14 | 23 | **14 tâches** : verrou, état drive, journal, reconcile, observe, verify, routage inbox/outbox, land, pause/pacing, dispatch, scans, drive/digest/auto (gh), porte du gouverneur |
| `bin/grill` | 478 | 23 | 5 | grill de release : scan, gate, auto, calib |
| `bin/lib/factory.py` | 451 | 25 | 6 | onglet Usine : transcripts, /proc, courrier |
| `bin/verify` | 446 | 26 | 4 | file ci-fast à un seul emplacement |
| `bin/observe` | 381 | 12 | 5 | différences fichiers/PR → événements, stats |
| `bin/lib/release_steps.py` | 323 | 17 | 8 | étapes de release : purs, fichiers, git, gh, spawn |
| `bin/lib/verify_queue.py` | 321 | 19 | 4 | état de la file de vérification |
| `bridge/console/factory.js` | 324 | 24 | 14 | vue Usine |
| `bridge/console/selfimprove.js` | 308 | 26 | 8 | vue Auto-amélioration, télémétrie UX |
| `bin/stack` | 316 | 29 | 2 | stacks |
| `bin/sweep` | 231 | 2 | 7 | relance des PR, courrier, encadré de taille |
| `bin/land` | 235 | 1 | 1 | atterrissage |
| `bin/lib/ux.py` | 189 | 6 | 2 | télémétrie UX : enregistrement et stats |
| `bin/lib/usage_split.py` | 116 | 3 | 1 | ventilation du coût par finalité, pure |
| `bridge/console/lab.js` | 114 | 9 | 3 | vue Labo |
| `bin/lib/asks.py` | 65 | 3 | 1 | asks.md et briefs |
| `bridge/console/prototype.html` | 926 | 18 | 2 | maquette « Atelier », servie sur `/prototype`, liée nulle part |

Les autres scripts de `bin/` font moins de 300 lignes et ont 1 à 9 commits.

### `bin/console` par section

« Récent » compte les lignes écrites depuis le 2026-10-02 (`git blame`).

| Lignes | Section | Récent |
|---|---|---:|
| 1-286 | docstring, imports, config (`C = conf()` à 96, environ 45 globaux de chemins), authentification, utilitaires | 76/286 |
| 288-1106 | lecteurs d'état et données dérivées (`messages`, `sessions`, `signals`, qui **écrit** `runtime/signals.json`, `events`, `quota_history`…) | 558/819 |
| 1108-1770 | GitHub, faits de livraison, priorité et résumé de release, nouvelle release | 521/663 |
| 1772-2282 | vues des étapes (grill, revue, cadrage, mise au carré, livraison), archives | 511/511 |
| 2284-2592 | accès distant (`Remote`, `REMOTE = Remote()` à l'import) | 309/309 |
| 2595-2786 | `build_state`, `State`, watcher | 48/192 |
| 2787-2900 | utilitaires d'écriture (`wake`, `write_inbox`, `stage_upload`) | 0/114 |
| **2901-3678** | **`act()` : 39 routes POST dans une seule chaîne de `if`, environ 760 lignes** | 555/778 |
| 3680-4146 | `Handler` (do_GET 3762-3835, do_POST 3901, transcription 3953-4002, synthèse 4003-4093), `Plain`, `Server` | 289/467 |

Globaux partagés par toutes les sections : `CACHE`, `STATE`, `REMOTE`, `SCOPESUM`, `SUGGEST`. Le
couplage est circulaire : `refresh_gh` → `archive` → `wake`/`STATE`, et `write_inbox` → `wake` +
`STATE.bump`.

### `index.html` par section

| Lignes | Section | Récent |
|---|---|---:|
| 10-595 | CSS | 316/586 |
| 612-807 | noyau : `NAV`, globaux (`S`, `tab`, `drafts`, `opened`, `choice`, `busy`…), mise en forme, `post`/`send`, `toast`, état dérivé | 118/196 |
| 808-1091 | en-tête, panneau État, quotas, accès distant, interrupteurs | 208/284 |
| **1092-2009** | **releases, grill, revue, cadrage, mise au carré, livraison, archives** | 822/918 |
| 2010-2176 | décisions, chat, activité | 39/167 |
| 2177-2425 | journal, démos, galerie | 121/249 |
| 2426-2547 | budget, cartes, détail | 60/122 |
| 2548-2911 | conversations, pièces jointes, dictée, synthèse vocale | 205/364 |
| 2912-3050 | départements, comités | 69/139 |
| 3051-3174 | `morph`, `render` (table des vues à 3122), `connect` | 56/124 |

**Précédent d'extraction, déjà en place.** `factory.js`, `selfimprove.js` et `lab.js` sont des
scripts classiques chargés avant le script en ligne (index.html:609-611). Chacun commence par
déclarer les globaux d'index qu'il lit « au moment de l'appel seulement », puis `"use strict"`, et
définit un `render*` global.

Brancher une vue demande trois modifications : une entrée `NAV`, une entrée dans la table de
`render` (3122), et la balise `<script>` **plus** la liste de `console:3795`.

Deux pièges :
- un appel au chargement vers un `const` d'index tombe dans la TDZ (selfimprove.js:189 le
  contourne par `DOMContentLoaded`) ;
- un `const` redéclaré dans deux fichiers est une SyntaxError qui tue le second script.

Le couplage va dans les deux sens. index appelle `liveSession`, `itemSessions`, `whoChip` et
`refreshTranscripts` (factory.js), ainsi que `ux`, `uxTab` et `uxSeen` (selfimprove.js).
selfimprove.js appelle `renderActivity` et `renderJournal` (index).

### Code dupliqué

| Logique | Copies |
|---|---|
| Chargement de `guildery.conf` | bash : `source` avec 2 idiomes (`$here/../` dans 8 scripts, `$(dirname readlink)` dans 8). Python : `console:90` identique octet pour octet à `release_steps:52` ; variante `CONF_KEYS` dans `auto-merge:36`, `pr-size:25`, `verify:51`, `testrun:88` ; clé unique dans `brief:31` et `observe:42` (morte). Node : `mobile-audit.mjs:69`. `bin/land` ne la charge pas |
| Écriture d'un événement | `observe` `Log` (89-101), `land` `event()` (39-50), `console.log_event` (2387) |
| Lecture des événements | observe stats, console `events`/`day_kinds`/`quota_history`, compact `events()` |
| `gh` | enveloppes `console:1114`, `auto-merge:54`, `pr-size:146`, `release-review:102`, plus des appels bruts dans observe, sweep, tick, pr-review, stack, verify, testrun et RS. La liste des PR ouvertes est rapatriée 5 fois (tick, sweep, observe, console, release-review) |
| Reconnaissance de la Guildery review | 6 sites, 2 expressions (§ 1) |
| Frontmatter | Python `console:267`, `observe:60`, `RS:58` (et `factory._mail_parse:330`, à la sémantique différente) ; bash `fm()` dans tick:50, conversation:33, guildery:529 ; `sed` dans notify |
| Heure de Paris, `iso`/`parse_ts` | `PARIS` défini dans console:87, observe:33 et ux:27 ; `console:255/259` identique à `observe:48/52`. `factory._iso:51` et `verify_queue.now_iso:53` utilisent le **fuseau local** |
| Lecture JSON avec repli | environ 12 `try/json.loads` dans console, plus `factory._read_json:44`, `verify_queue.read_json:186`, `grill.read_json:115` |
| Écriture atomique (tmp + `os.replace`) | environ 13 copies dans console (184, 428, 838, 1492, 1528, 2264, 2380, 2503, 2882, 3221, 3262, 3273, 3418) |
| Réponse au grill | `console:3508-3542` recopie presque mot pour mot `RS.grill_answer` (release_steps:144-187) |
| `ask_key` | `asks.py:16-18` = `observe:83-86` |
| Recherche d'une release dans le cache | `next((r for r in CACHE["gh"]…))` répété 7 fois dans console |
| JS | icônes d'étape (factory.js:97 contre `STEP`, index:770) ; formatteur de secondes (factory.js:232 contre `labSecs`, lab.js:19) ; GET-JSON-puis-rendu en 7 copies ; rechargement sur 401/403 en 5 copies |

### Code mort ou orphelin

- `bin/console` : les 130 fonctions sont toutes référencées. Restes périmés :
  - le commentaire de 2223 cite une route `/api/archive` qui n'existe pas (`bin/postmortem:9` dit
    aussi « bin/console archive ») ;
  - un `act` local (2580) masque le global ;
  - `Handler.login_page` porte le nom d'une fonction du module.
- `bin/observe` : `conf()` (42-45) n'est jamais appelée, et `REPO` est codé en dur (39).
- `index.html` : `grillOpen` (1432) est définie et jamais appelée. Environ 60 des 177 noms ont été
  vérifiés ; la recherche n'est pas exhaustive.
- `bridge/console/logo-previous.png` : aucune référence. `prototype.html` (926 lignes) n'est
  atteint que par `/prototype` (console:120, 3779) ; son en-tête le dit jetable une fois ses jetons
  passés dans index.html, ce qui est fait (index.html:11-12).
- `bin/relocate-transcripts` : déplacement unique, seulement cité en commentaire dans
  `guildery.conf:15`. `bin/review` n'est appelé par aucun script, aucune unité, aucun prompt.
- `runtime/mailboxes/<dept>/` : écrit par `bin/debussy mail send <dept>` sans `--thread`, mais personne ne
  le lit (console:2605 le dit : « the boxes nobody reads »).
- `docs/operating/runtime.md:10-45` ne liste pas `relocate-transcripts`, `testrun`, `verify`, `land` ni
  `auto-merge`.

## 3. État des tests

**Ce qui existe.**
- `python3 bin/lib/usage_split.py` donne `44/44 ok` et le code 0. C'est la TABLE de 44 cas
  (lignes 66-109) vérifiée par `__main__`.
- `bin/lib/mobile-audit.mjs` est un audit Playwright, pas un test unitaire : ses calculs purs
  (`score:371`, `usageOf:259`, `css:305`) sont enfermés dans un script qui agit dès son chargement,
  sans export.
- `bin/testrun` lance les tests d'inklyne, pas ceux de la Guildery.
- Il n'y a ni `core/tests/`, ni Makefile, ni `package.json`, ni CI.

**Ce que `bin/land` vérifie** (110-135) : `jq empty` sur `*.json`, `node --check` sur
`bridge/console/*.js`, `py_compile` sur `*.py` et les shebangs python, `bash -n` sur `*.sh` et les
shebangs bash. Tout le reste est ignoré sans bruit : `guildery.conf`, `core/ops/systemd/*`, les prompts
`*.md`, **le script en ligne d'index.html (2 563 lignes)**, `bin/lib/*.mjs`. Une régression de
comportement passe.

**Testable tel quel (fonctions pures)**

| Module | Fonctions |
|---|---|
| `usage_split` | `purpose`, `split`, `_family` |
| `ux` | `_txt`, `_ts`, `_minutes` |
| `asks` | `ask_key` |
| `release_steps` | `frontmatter`, `answers`, `grill_gate`, `conversation`, `linked_issues`, motifs `VERSION`/`TOPIC` |
| `verify_queue` | `check_slug`, `mode_of`, `secs_since`, `vdir` |
| `factory` | `_one_line`, `_tool_text`, `_omp_steps` |
| `bin/console` (chargé par `SourceFileLoader`) | `frontmatter`, `parse_ts`, `iso`, `speakable`, `scope_of`, `ledger`, `model_family`, `guildery_review`, `tldr`, `size_box`, `label_names`, `docs_only`, `version_key`, `semver`, `nature`, `issue_labels`, `standing_blockers`, `sniff`, `clean`, `one_line`, `kib` |

**Testable avec un dossier temporaire**
- `ux.record`/`stats` (remplacer `ux.DIR`).
- `asks.parse_asks`/`read_brief` (remplacer `ASKS`, `BRIEFS`).
- `RS.grill_answer`, `grill_waiver`, `read_doc` (remplacer `RS.HOME` et les globaux).
- Tout `verify_queue` sur fichiers : `runtime` est déjà un argument. C'est le cas le plus simple.
- `factory.events`, `_mail_parse`, `mail_text` (vider le cache `_PARSED`).
- Les lecteurs et les stores de `bin/console`, ainsi que ses branches d'`act()` qui n'écrivent que
  des fichiers.

**Pas testable aujourd'hui, et pourquoi**
- Le watcher (boucle infinie, threads).
- Tout ce qui passe par `gh` (`refresh_gh` touche le global `CACHE` et archive au passage) ou par
  `omp`.
- Les faits qui exigent un dépôt git à `PRODUCT_DIR`.
- `passwd` (`getpass`).
- Les méthodes de `Handler` : possible sur un port éphémère, mais seulement une fois l'état sorti
  des globaux.
- `write_inbox` et `archive` appellent `wake()`, donc `systemctl` : il faut un faux `systemctl`
  dans le `PATH` ou une substitution.
- Côté JS : le code est dans du HTML, sans export, et son chargement agit (`connect()`,
  `setInterval`, `localStorage`, `addEventListener`).

**Pièges pour les tests**
- Les chemins sont figés à l'import dans des globaux de module (environ 45 dans console, plus
  `HOME` dans asks, RS, ux et factory). Les modules découpés doivent lire `cfg.INBOX`, pas faire
  `from cfg import INBOX`, sinon la substitution en test ne prend pas.
- `factory.py` exige `bin/lib` dans `sys.path` (il importe `verify_queue`) et lit
  `CLAUDE_CONFIG_DIR`/`PI_CODING_AGENT_DIR` à l'import.
- Importer `bin/console` lance `bash` (conf), `lan_net` et `Remote()`. Il faut lancer les tests
  avec `env -u GUILDERY_HOME PYTHONDONTWRITEBYTECODE=1`.
- Sous Node 24, `node --test <dossier>` échoue (MODULE_NOT_FOUND, mesuré). Il faut passer un motif :
  `node --test 'core/tests/**/*.test.mjs'`.

## 4. Cible

Tout reste dans la stdlib. Aucun framework, aucune réécriture : chaque étape est réversible par un
`git revert`, et la console tourne entre deux étapes.

### Un lanceur de tests unique, branché dans `bin/land`

- **`bin/test`** (nouveau, bash), depuis la racine de l'arbre où il est lancé :
  `env -u GUILDERY_HOME PYTHONDONTWRITEBYTECODE=1 python3 -m unittest discover -s tests -t . -p 'test_*.py'`
  puis `node --test 'core/tests/**/*.test.mjs'`. Code de sortie non nul au premier échec.
- **Arborescence**
  - `core/tests/lib/test_<module>.py` pour bin/lib ;
  - `core/tests/console/test_*.py` pour le serveur ;
  - `core/tests/console/*.test.mjs` pour la page ;
  - `core/tests/support.py` : `load_console()` via `SourceFileLoader`, `tmp_home()` qui crée un home
    jetable avec ses dossiers.
- **`bin/land`.** Une étape 3b entre `checks ok` (135) et l'étape 4 (137) : `(cd "$wt" && bin/test)
  9>&-`. Si elle échoue : `refuse 3 test "<résumé>"`. Le tick traite déjà le code 3 (il écrit une
  fois par tête au gouverneur, tick:216-218), et `AGENTS.md` décrit déjà « 3 : a check failed ».
  - Les tests tournent à chaque landing, quels que soient les fichiers touchés. Le temps doit donc
    rester sous environ 10 s : le verrou de land fait attendre jusqu'à 5 min.
  - `land.ok` ajoute `tests: N` à ses `checks`.
- **Mesure.** La part des améliorations livrées avec un test se lit dans les événements : la
  proportion des `land.ok` dont `files` contient un `core/tests/…`. Aujourd'hui, 0 sur 30.

### `bin/console` découpé en routes, état dérivé et actions

`bin/console` garde son nom (les unités systemd et `bin/land` le connaissent) et devient un
lanceur. Les modules vont dans `bin/lib/`, que `bin/land` (192) redémarre déjà avec la console : il
n'y a rien à changer au déploiement.

| Module | Source actuelle | ≈ lignes | Contenu |
|---|---|---:|---|
| `console_cfg.py` (feuille) | 87-158, 241-286, utilitaires d'écriture | 200 | `conf()` une fois, chemins, `iso`/`parse_ts`/`frontmatter`/`read_json`/`write_atomic`, `CACHE`, `STATE` (feuilles, pour casser les cycles) |
| `console_state.py` (état dérivé) | 288-2282 | 1 900 | lecteurs, GitHub, vues de release, archives, `build_state`. Pourra se scinder plus tard (`console_github.py`, `console_release.py`) |
| `console_actions.py` (actions) | 2787-3678 | 900 | `write_inbox`, `wake`, `stage_upload`, **une fonction par route** dans une table `ROUTES = {"pause": act_pause, …}` au lieu de la chaîne de `if` |
| `console_http.py` (routes) | 2284-2592, 2595-2786, 3680-4146 | 900 | `Handler`, `Server`, accès distant, watcher, voix |
| `bin/console` | 4147-4162 | 30 | `main` : crée `REMOTE`/`STATE` et démarre |

Ordre d'import : `cfg` → `state` → `actions` → `http`. Les singletons (`REMOTE`, `STATE`) sont créés
dans `main` ou à la demande, plus à l'import.

L'effet sur les conflits : deux améliorations qui touchent deux routes différentes modifient deux
fonctions distinctes, au lieu de la même chaîne de 760 lignes.

### `index.html` découpé en vues

Le modèle reste celui de `factory.js`, `selfimprove.js` et `lab.js`. La route statique devient
générique : `re.fullmatch(r"/[a-z]+\.js", path)` plus `is_file()` sous `bridge/console/`, sur le
modèle de la route des PNG des départements (console:3783). Ajouter une vue ne touche plus
`bin/console`.

| Fichier | Source (index.html) | ≈ lignes |
|---|---|---:|
| `fmt.js`, chargé en premier | utilitaires purs (`esc`, `linkify`, `t`, `hm`, `dayhm`, `ago`, `left`, `usd`, `dur`, `parisLocal`, `parisToIso`, `verCmp`, `groupBy`, `itemNum`, `prKeys`…), `store`, terminé par `if (typeof module === "object") module.exports = {…}` pour `node --test` | 120 |
| `departments.js` | 2912-3050 | 140 |
| `demos.js` | 2177-2425 | 250 |
| `header.js` | 808-1091 | 285 |
| `conversations.js` (la voix peut partir dans `voice.js`, 2709-2852) | 2548-2911 | 365 |
| `releases.js` | 1092-2009 | 920 |
| reste en ligne | noyau, état dérivé, cartes, budget, boucle de rendu | ≈ 440 |

Un script classique, et pas un module ES : les `onclick="fn()"` en ligne exigent des globaux.

## 5. Tranches, classées par gain et risque

| # | Tranche | Taille | Gain | Risque | Dépend de |
|---|---|---|---|---|---|
| 1 | Lanceur de tests + tests des fonctions pures de bin/lib, branchés dans land | S | très fort : de 0 test à chaque landing vérifié | très faible : ajoute des fichiers, `bin/land` gagne une étape | – |
| 2 | `fmt.js` + route JS générique + vérification du script en ligne au land | S | fort : premiers tests JS, une nouvelle vue n'exige plus `bin/console`, 2 563 lignes de JS enfin vérifiées | faible | 1 |
| 3 | Noyau partagé `bin/lib/common.py` (conf, événements, heure, frontmatter, review) | M | fort : supprime environ 25 copies et la divergence sur la review | moyen : touche 9 scripts, dont tick par effet indirect | 1 |
| 4 | `act()` → `console_actions.py`, une fonction par route | M | fort : la principale zone de conflit est isolée et testée | moyen : la console redémarre, rollback en code 5 | 1, 3 |
| 5 | Reste de `bin/console` → `console_cfg`/`console_state`/`console_http` | M | moyen : `bin/console` passe de 4 162 à environ 30 lignes | moyen à fort : cycles, globaux | 4 |
| 6 | Vues d'`index.html` → fichiers JS (5 cartes S, une par vue) | M | moyen : 2 563 → environ 440 lignes en ligne, conflits répartis | faible par vue, vérifié au mobile-audit | 2 |

### Tranche 1 : lanceur de tests et tests de bin/lib (S)

**Fichiers**
- `bin/test` (nouveau) ;
- `core/tests/support.py` ;
- `core/tests/lib/test_usage_split.py`, `test_ux.py`, `test_asks.py`, `test_release_steps.py`,
  `test_verify_queue.py`, `test_factory.py` ;
- `bin/land` : étape 3b décrite au § 4, plus `bash -n guildery.conf` et `node --check` sur
  `bin/lib/*.mjs` dans la même boucle de vérifications ;
- `AGENTS.md` : la ligne sur les vérifications de land.

Le `__main__` d'`usage_split.py` disparaît : la TABLE est lue par le test.

**Tests à écrire en premier**
- `usage_split` :
  - les 44 cas de la TABLE en `subTest` ;
  - l'ordre des règles (`dept-product`/`proposal-x` → auto-amélioration) ;
  - `split` : tri par coût, `cost_usd` None compté 0, total nul donne 0 %.
- `ux` :
  - `_txt` masque les chiffres et tronque ;
  - `_ts` refuse une date naïve et accepte `Z` ;
  - `record` : `ValueError` hors liste ; types inconnus écartés ; `ms` borné à [0, 6 h] ;
    plafond `MAX_BATCH` ; une dérive d'horloge de plus de 86 400 s ramenée à maintenant ;
    écriture dans `<jour Paris>.jsonl` ;
  - `stats` : rebond < 4 s ; « rage » = 3 clics en 2 s, comptée une fois ; aller-retour A→B→A
    seulement si B dure 20 s ou moins ;
  - `_minutes` à cheval sur minuit, et le 2026-10-25 (changement d'heure).
- `asks` :
  - `ask_key` ignore `(answered …)` ;
  - `parse_asks` : options, contexte, continuations, 8 entrées fermées au plus en ordre inverse ;
  - `read_brief` : JSON invalide ou clé différente → None.
- `release_steps` :
  - `frontmatter` : bloc absent, non terminé, ` #` et guillemets retirés ;
  - `grill_gate` : dispense, doc absent, `later`/`dig` comptés sans réponse, enjeu faible ignoré ;
  - `grill_answer` : toutes les branches (`other` sans note et choix inconnu → `ValueError`,
    porteur `governor` → product) ;
  - `answers` (la dernière réponse l'emporte) ; `conversation` ; `linked_issues` (références,
    `Closes #N`, préfixe de branche, la PR elle-même exclue) ; `VERSION` contre `TOPIC`.
- `verify_queue` :
  - `secs_since` : écart négatif ramené à 0 ;
  - `log_checks` : le dernier état l'emporte ;
  - `read_ledger` ;
  - `result_row` : repli sur les `[FAIL]` du log ;
  - `requester_of` : un rid contenant `/` ne lit aucun fichier ;
  - `snapshot` sur un `runtime/` de fixture.
- `factory` :
  - `events` sur un transcript Claude et sur un transcript omp ; coupe sur `tail_bytes` ;
  - `_mail_parse`/`mail_text` : frontmatter ou `from:` nu, noms `NAMED`, un nom hors liste → None
    (garde contre la traversée de chemin).

**Effet mesurable**
- Environ 30 tests en moins de 2 s.
- Une branche qui casse un comportement de bin/lib est refusée en code 3.
- `guildery.conf` est vérifié avant d'atterrir.

**Preuve de la tranche** : une branche jetable qui inverse une règle de `purpose` → `bin/land`
répond 3.

### Tranche 2 : `fmt.js`, route JS générique, vérification du script en ligne (S)

**Fichiers**
- `bridge/console/fmt.js` (nouveau) ;
- `bridge/console/index.html` : retirer les utilitaires déplacés, ajouter la balise `<script>` en
  premier ;
- `bin/console` : la route de 3795 devient générique ;
- `core/tests/console/fmt.test.mjs` ;
- `core/tests/console/test_static.py` : `/fmt.js` et `/lab.js` servis, `/../guildery.conf.js` et
  `/nope.js` en 404, via un `Handler` sur port éphémère ou en appelant directement le prédicat de
  route ;
- `bin/land` : pour `bridge/console/*.html`, extraire les `<script>` sans `src` dans un fichier
  temporaire, puis `node --check`.

On en profite pour retirer le code mort de la zone : `grillOpen`, et dans factory.js les doublons
de `STEP` (97) et de `labSecs` (232).

**Tests** : fuseau fixé et `Date.now` remplacé ; `esc` sur les cinq caractères ; `ago`/`left` aux
bornes (0, 59 s, 1 h, 1 j) ; `parisToIso` autour du 2026-10-25 ; `verCmp` sur `1.3.9` et `1.3.10` ;
`groupBy`.

**Effet mesurable** : premiers tests JS ; ajouter une vue ne modifie plus `bin/console` ; le script
en ligne est vérifié au land (0 ligne aujourd'hui).

### Tranche 3 : noyau partagé `bin/lib/common.py` (M)

**Fichiers**
- `bin/lib/common.py` (nouveau) :
  - `conf(*keys)` : une seule source de `guildery.conf`, environnement nettoyé ;
  - `event(kind, **f)` (ajout JSONL sous `fcntl.flock`) et `events(day, days)` ;
  - `PARIS`, `iso`, `parse_ts` ;
  - `frontmatter` ;
  - `read_json(path, default)`, `write_atomic(path, text)` ;
  - `REVIEW_HEADER` (une seule expression).
- Appelants : `bin/console`, `bin/observe`, `bin/lib/release_steps.py`, `bin/auto-merge`,
  `bin/pr-size`, `bin/verify`, `bin/testrun`, `bin/brief`.
- `bin/tick:334` et `bin/sweep:76/215` passent à la même expression, recopiée littéralement dans
  leur `jq` avec un commentaire qui renvoie au module, car bash ne peut pas importer.
- Suppressions : `observe.conf` (morte) et le `REPO` codé en dur, qui vient désormais de la conf.

**Décision à prendre dans la carte** : l'en-tête de review canonique. `reviewer.md` ne fixe pas le
niveau de titre, donc l'expression souple, combinée au marqueur `<!-- guildery -->` comme à
`sweep:215`, est la plus sûre.

**Tests** (`core/tests/lib/test_common.py`)
- `conf` lit une fixture qui contient `workers.json` et `budget.json` et rend la même valeur que
  `bash -c '. guildery.conf; printf …'`.
- `event`/`events` : aller-retour, deux processus qui ajoutent en parallèle sans ligne mêlée.
- `REVIEW_HEADER` sur `## Guildery review`, `### Guildery review`, `Guildery review` nu, et un
  commentaire du Directeur qui cite l'expression en milieu de texte.
- `parse_ts`/`iso` en heure d'été et d'hiver.
- Un test vérifie que chaque type d'événement émis par le code a une étiquette dans la carte `EV`
  d'index.html et dans les stats d'observe (`tick.hardstop` manque aujourd'hui).

**Effet mesurable** : chargeurs de conf Python/Node de 5 variantes à 1 (Node excepté) ; écrivains
d'événements de 3 à 2 (Python et le `jq` de land) ; lecteurs de 3 à 1 en Python ; expressions de
review de 2 à 1.

### Tranche 4 : `act()` devient `bin/lib/console_actions.py` (M)

**Fichiers**
- `bin/lib/console_actions.py` (nouveau) : 39 fonctions `act_<route>(body)` et une table
  `ROUTES` ; `write_inbox`, `wake`, `stage_upload` et `staged` y passent aussi.
- `bin/console` : `act()` devient `ROUTES[path](body)` (une route inconnue reste un 404) ; il
  importe `console_actions`, qui lit ses chemins via `common`/`cfg` par attribut.
- La copie de `RS.grill_answer` (3508-3542) est remplacée par l'appel.
- `core/tests/console/test_actions.py`.

**Tests** (home temporaire, faux `systemctl` dans le `PATH` qui note son appel)
- `pause`, `build`, `discord` : le drapeau est posé ou retiré.
- `budget` et `workers` : JSON écrit atomiquement, valeurs bornées.
- `release-priority` ; `conversation/delete` (refus d'un fil hors motif).
- `message` : fichier `bridge/inbox/*-director.md` au bon frontmatter, plus un réveil.
- `grill/answer` : même résultat que `RS.grill_answer`.
- Route inconnue → `KeyError` → 404.
- Les routes `gh`/`omp` (`release/new`, `ship/merge`, `refresh`, `*_generate`) sont testées
  jusqu'à l'appel, avec un faux `gh` dans le `PATH` qui note ses arguments.

**Effet mesurable**
- `bin/console` perd environ 900 lignes.
- Les 14 `land.ok` sur 30 qui touchaient `bin/console` se répartissent sur des fonctions distinctes.
- Le compteur `land.refused` pour conflit sur `bin/console` (1 sur 32 aujourd'hui) est suivi à la
  revue hebdomadaire.

### Tranche 5 : le reste de `bin/console` (M)

**Fichiers** : `bin/lib/console_cfg.py`, `console_state.py`, `console_http.py` (§ 4) ;
`bin/console` réduit à `main` ; `core/tests/console/test_state.py`, `core/tests/console/test_http.py`.
Les globaux `CACHE`/`STATE` passent dans `console_cfg` ; `REMOTE` et `STATE` sont créés dans `main`.

**Tests**
- `build_state()` sur un home de fixture (sessions, inbox, événements, `asks.md`, `roster.json`) :
  clés attendues, et rien d'écrit hors `runtime/signals.json`. Ce dernier point est un contrat
  explicite à garder ou à sortir du GET, à décider dans la carte.
- `Handler` sur un port éphémère : `GET /api/state` en 401 sans cookie et en 200 avec ; `POST
  /api/pause` sans en-tête `X-Guildery` refusé.

**Effet mesurable** : le plus gros fichier de la Guildery passe de 4 162 lignes (`bin/console`) à
environ 1 900 (`console_state.py`, scindable ensuite) ; on peut tester `bin/console` sans
substitution de globaux.

**Garde** : à faire seulement une fois la tranche 4 atterrie et stable une journée. En cas de
service inactif après redémarrage, `bin/land` répond 5 et revient en arrière seul.

### Tranche 6 : vues d'`index.html` en fichiers (M, en 5 cartes S)

**Ordre** : `departments.js` → `demos.js` → `header.js` → `conversations.js` → `releases.js` (§ 4).
Chaque carte déplace un bloc, ajoute la balise `<script>`, déclare en tête les globaux d'index lus à
l'appel, et ne fait aucun appel au chargement vers un `const` d'index. Avec la tranche 2, `store`
est déjà dans `fmt.js`, ce qui débloque `relTab` (1445) et `demoView` (2222).

**Tests**
- `node --check` au land (automatique pour `bridge/console/*.js`).
- Les fonctions pures que le bloc emporte (`natureOf`, `subjectOf`, `relOf`, `stepStates`,
  `prStage` avec `S` passé en argument) vont dans `fmt.js` et sont testées.
- Non-régression visuelle : `node bin/lib/mobile-audit.mjs` lancé depuis le worktree, sur les
  écrans de la vue. Le total par écran ne doit pas augmenter (référence :
  `instance/guildery/departments/ops/mobile-audit.md`).

**Effet mesurable** : le script en ligne passe de 2 563 à environ 440 lignes ; `index.html` n'est
plus le fichier le plus modifié ; `releases.js` (environ 920 lignes) devient une cible de découpe
en vues d'étape.

**Hors tranches** (constaté, à cadrer à part si utile) :
- découper `bin/tick` en fonctions nommées ;
- un chargeur de conf commun aux scripts bash ;
- le format unique du courrier du gouverneur ;
- les lire-modifier-écrire sans verrou sur `bridge/conversations/*.json` ;
- `prototype.html` et `logo-previous.png` (à garder ou retirer : décision du Directeur) ;
- `bin/relocate-transcripts` ;
- la liste des scripts de `docs/operating/runtime.md`.

## Méthode et isolation

- Lecture de `bin/`, `bin/lib/`, `bridge/console/`, `core/prompts/`, `guildery.conf` et
  `core/ops/systemd/` dans le worktree. Les cartes détaillées (sections, routes, état, contrats) sont le
  fruit de quatre lectures indépendantes ; les points saillants ont été recontrôlés à la source :
  - `bin/land:110-135` ;
  - `console:3795` ;
  - les 6 expressions de review ;
  - `observe:39-45` ;
  - `guildery.conf:4` ;
  - `reviewer.md:57-59`.
- Mesures : `wc -l`, comptage des définitions par expression régulière, `git log --since=2026-09-04
  --name-only` et `git blame --line-porcelain` (lignes écrites depuis le 2026-10-02 par section).
  Les événements `land.*` du home ont été lus avec `jq`.
- Exécutions :
  - `python3 bin/lib/usage_split.py` (`44/44 ok`) ;
  - import de `bin/console` par `SourceFileLoader` dans le worktree (`GUILDERY_HOME` = worktree,
    `PYTHONDONTWRITEBYTECODE=1`) : 0,26 s, aucun serveur, aucun fichier écrit ;
  - `node --test` sur un test jetable dans un dossier temporaire (le motif passe, le dossier
    échoue).

  Aucune console, aucun tick, aucun `gh`, aucun `bin/land`.

## Non mesuré

- **Code mort en JS** : environ 60 noms vérifiés sur 177 dans index.html. Pour les fichiers `.js`,
  seuls les doublons ont été cherchés.
- **Durée réelle des futurs tests** : les 2 s de la tranche 1 sont une estimation, à mesurer à la
  livraison.
- **Contrats des prompts** : seuls les fichiers et scripts qu'ils nomment ont été relevés, pas leur
  cohérence avec le code (hors l'en-tête de review).
- **Fréquence réelle des courses** sur les fichiers à plusieurs écrivains : le risque est déduit du
  code (aucun verrou), pas observé.

## Rejouer

```
git ls-files | grep -Ei 'test|spec'                         # bin/testrun seulement
python3 bin/lib/usage_split.py                               # 44/44 ok
git log --since=2026-09-04 --name-only --format= | sort | uniq -c | sort -rn | head
grep -h '"land\.' memory/log/events/2026-10-0*.jsonl | jq -r '.kind' | sort | uniq -c
grep -n 'Guildery review' bin/observe bin/sweep bin/console bin/tick bin/auto-merge
```
