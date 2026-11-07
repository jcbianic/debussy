# Étude : décharger la machine sur des sessions cloud Claude Code (essai mesuré)

Carte `improve-2026-10-19-d8`. C'est une étude : rien n'est branché dans la
Guildery, aucun code, prompt ni réglage de la Guildery n'a changé. L'essai a eu
lieu le 2026-10-19 entre 22:05 et 22:38 (heure de Paris), pendant que la Guildery
tournait (148 sessions démarrées depuis le reset hebdo de 17:00). Les heures
`hh:mm:ssZ` sont en UTC (Paris = UTC+2), telles que les donnent les événements de
session. Ce qui n'a pas été observé est marqué *[inférence]*.

## Verdict

**A, en débordement : déporter vers le cloud les `ci-fast` de la file de vérif
quand la machine est chargée, pas tous. Ni B ni C.** La tranche suivante est
cadrée au § 7.

- **Le cloud porte `make ci-fast` d'inklyne, vert et complet.** Sur la tête de
  la PR #2688 (`9317ca20`), la session cloud a fait passer les 12 checks au vert,
  deux fois : en 557 s, puis en 506 s avec l'environnement en cache. Les comptes
  sont identiques à ceux de la machine : 12 953 tests pytest, 15 485 vitest,
  0 erreur vue-tsc. Seuls deux écarts : couverture 98,04 % contre 98,07 %, et
  18 tests backend sautés contre 13, sans cause connue (§ 4).
- **En local, cette même tête a coûté 1 048 s de machine après 2 960 s
  d'attente** (CI_CORES=1, file de vérif). Sur 7 jours, 207 `ci-fast` réellement
  lancés font **30,5 h de machine et 95,5 h d'attente cumulée** (attente médiane
  902 s, p90 4 353 s). En cloud, chaque run a sa propre VM de 4 vCPU : il n'y a
  pas de file.
- **Le coût est en quota, pas en machine.** En régime établi, un run coûte
  **0,25 $** (équivalent prix public, lu dans l'événement `result` de la
  session). La Guildery dépense de 17,6 à 20,4 $ par point de quota hebdo
  (§ 3), donc un run vaut **≈ 0,013 % de la semaine**. Les 207 runs d'une
  semaine feraient environ 52 $, soit **≈ 2,6 à 3 % de la semaine**.
- **De bout en bout, `claude --cloud` → résultat prend 9 min 44 s** avec
  l'environnement en cache. En local, la médiane est de 15 min d'attente puis
  15 min de run. Le premier lancement a pris 15 min 35 s : clonage de 4 min et
  un aller-retour pour yarn (§ 2).
- **Rien n'a été poussé.** `git ls-remote` avant et après ne montre aucune
  branche `claude/ci-fast-*`. Les deux refs qui ont bougé sont le travail local
  de la Guildery (§ 5). Le risque de poussée est pourtant réel : Anthropic
  installe dans chaque VM un hook Stop qui demande à l'agent de « commit and
  push » dès qu'il reste du travail non poussé (§ 5).
- **Pourquoi pas tout en cloud (A plein) :** le quota est la contrainte qui
  mord. La semaine dernière, la Guildery a atteint 99 % le 2026-10-18 à 12:13,
  27 h avant le reset (`runtime/logs/tick.log`). Un run local sur une machine
  libre ne coûte aucun quota.
- **Pourquoi pas B :** les agents ne sont pas la charge (6 à 7 % de CPU
  chacun). Un builder en cloud perd `gh pr` et `gh issue` (GraphQL refusé en
  403), le registre de session, le plafond `--budget`, la file de vérif et le
  worktree local (§ 6).
- **Pourquoi pas C :** A ôte à la machine ce qui la sature (pytest, vitest,
  vue-tsc, eslint sur 4 cœurs) pour environ 3 % de quota par semaine au plus.
  En débordement, ce coût baisse encore.

## 1. Prérequis vérifiés

Tous présents, l'étude a donc continué.

| Prérequis | Vu | Comment |
| :- | :- | :- |
| Connexion claude.ai | `loggedIn: true`, `authMethod: claude.ai`, `subscriptionType: max` | `claude auth status` |
| GitHub relié au compte | `githubWebConnectionStatusCache.status: connected` | `~/.claude.json` |
| App GitHub Claude sur jcbianic/inklyne | `status.app_installed: true`, droits `push: true` | `GET /api/oauth/organizations/<org>/code/repos/jcbianic/inklyne`, l'appel que fait le CLI (`checkGithubAppInstalled`) |
| Environnement par défaut | `Default` (`env_011CUoWoSAroRZhjqzEv6bm7`, créé le 2025-11-04, réseau complet) ; aucun choix `/remote-env` (`remote.defaultEnvironmentId` absent de `~/.claude/settings.json`) | `GET /v1/environment_providers` |
| Cloud déjà utilisé sur inklyne | 15 branches `claude/*` sur le dépôt, des sessions de novembre 2025 | `git ls-remote` |

Le compte du CLI est celui que lit `bin/usage` (`~/.claude/.credentials.json`).
Le quota mesuré est donc bien celui que consomme la session cloud.

## 2. L'essai

### Environnement `inklyne-ci`

L'interface prévue pour créer un environnement est la page claude.ai/code ;
`/remote-env` ne fait que choisir. L'environnement a donc été créé par l'appel
que fait le CLI pour créer `Default` :
`POST /v1/environment_providers/cloud/create` (beta `ccr-byoc-2025-07-29`, non
documenté). Le CLI n'a ni appel de mise à jour ni appel d'archivage ; ces deux
gestes restent dans l'interface web.

- **Identifiant :** `env_014ZtCFYLobiJ5P1Ud4oMmuQ`, nom `inklyne-ci`, réseau
  **Trusted** (hôtes par défaut). Il a suffi : nodejs.org, npm, PyPI, Docker
  Hub, et les releases GitHub de CPython 3.14 pour uv.
- **Variables :** `BASH_DEFAULT_TIMEOUT_MS=600000` et
  `BASH_MAX_TIMEOUT_MS=3600000`. Sans elles, une commande au premier plan est
  coupée à 10 min et passe en arrière-plan.
- **Script d'installation :** en annexe. Il installe Node 24 (le `.nvmrc`
  d'inklyne ; l'image n'a que 20, 21 et 22) et CPython 3.14, tire
  `postgres:17-alpine`, ajoute un hook SessionStart qui démarre le Postgres
  compose d'inklyne, un `~/.claude/CLAUDE.md` de consignes, et un `pre-push`
  système qui refuse toute poussée.
- **Choix pour le CLI :** `.claude/settings.local.json` du clone de travail
  (`remote.defaultEnvironmentId`). La session a bien tourné sur `inklyne-ci`.
  Le `~/.claude/settings.json` de la machine n'a pas été touché.

### La session

**Cible.** La PR #2688 (`2569-fix-e2e-sharing-one-worker`, tête `9317ca20`,
déjà poussée). Le lancement s'est fait depuis un clone jetable de cette branche,
remote = GitHub.

**Lancement.** `claude --cloud "<consigne>"`, la consigne étant : vérifier la
tête, lancer `make ci-fast` au premier plan en le chronométrant, rapporter, ne
rien corriger, ne rien pousser, aucune écriture GitHub, aucun accès à la prod.

- `claude -p --cloud "…"` est refusé : « Starting a new cloud session with
  --cloud is interactive only ».
- Le premier lancement dans un dossier passe par la boîte de confiance. Il a
  fallu un pty (Python `pty`) pour lancer sans terminal.
- Les relances vont dans une session existante avec `claude -p "…" --cloud
  <id>`, en non-interactif.

**Suivi.** `GET /v1/sessions/<id>` et `/v1/sessions/<id>/events` (même beta).

| Étape | Session 1 `session_01PxYV6aJ3BuxVXCRRXXPTvM` | Session 2 `session_01PT5198V59q72TeiygiNfaU` (env en cache) |
| :- | :- | :- |
| Création | 20:09:28Z | 20:28:20Z (lancement CLI) |
| Dépôt | clonage 20:09:30 → 20:13:29 (**4 min**, ~500 Mo) | fetch 20:28:27 → 20:28:31 (**4 s**) |
| Script d'installation | 27 s | sauté : « Setup script cached from previous run » |
| Hooks SessionStart | 20:13:58 → 20:14:25 | 20:28:32 → 20:29:07 |
| `make ci-fast` | 1er essai : préflight rouge en 0 s, `yarn: command not found` ; relance après `npm install -g yarn@1.22.21` (1 s) : **rc=0, 557 s** | **rc=0, 506 s** |
| Fin (événement `result`) | 20:24:53 | 20:38:04 → **9 min 44 s de bout en bout** |
| Coût (`total_cost_usd`, prix public) | 0,485 $ jusqu'au vert ; 0,664 $ avec 3 relances de diagnostic | **0,248 $** |
| Modèle | `claude-sonnet-5-5` (défaut), plus un appel haiku | idem |
| Outils appelés | 8 `Bash`, aucun `git push`, `gh` ou outil GitHub | 4 `Bash`, idem |

**Le trou de yarn.** Le `npm install -g yarn` du script d'installation a échoué
sans bruit (sortie jetée). Dans la session, la même commande passe en 1 s. La
cause n'est pas connue *[inférence : la configuration npm/proxy de la VM n'est
peut-être pas en place pendant le script]*. La v2 du script doit vérifier
`yarn --version` et échouer bruyamment.

**Le hook SessionStart a tourné.** Celui de `/root/.claude/settings.json`, posé
par le script, a démarré le Postgres compose : `/tmp/inklyne-db-up.log` contient
« compose PG 17 up on :5334 », et `ensure-db.sh` l'a repris (« reusing
PostgreSQL on :5334 »). La doc laisse entendre que seuls les hooks du dépôt et
ceux gérés par l'organisation tournent ; celui de la VM a pourtant tourné.

**Les hooks du dépôt tournent aussi.** Le `.claude/hooks/session-start.sh`
d'inklyne a lancé `uv sync`, puis le serveur MCP sur :8003. C'est un processus
de plus dans la VM pendant les tests, sans effet observé sur le résultat.

## 3. Comparaison avec la machine, et quota

### Le même commit, ligne à ligne

| Check | Local `.fast` (19:44:29Z, CI_CORES=1) | Cloud s1 (4 cœurs) | Cloud s2 (4 cœurs) |
| :- | -: | -: | -: |
| preflight (base + outils) | 1 | 118 | 110 |
| ruff format / lint | 1 / 1 | 1 / 0 | 4 / 4 |
| migration heads | 5 | 2 | 1 |
| CI predicates | 26 | 35 | 44 |
| pyright | 31 | 36 | 38 |
| pytest | 277 | 148 | 141 |
| race guards (postgres) | 13 | 15 | 13 |
| eslint | 80 | 112 | 97 |
| i18n keys | 14 | 19 | 23 |
| vue-tsc | 69 | 99 | 99 |
| vitest | 473 | 224 | 196 |
| **Total (ledger `duration`)** | **997** | **556** | **504** |
| Résultat | green, 12/12 | green, 12/12 | green, 12/12 |
| pytest | 12 953 tests, 13 skipped, 98,07 % | 12 953, **18 skipped**, 98,04 % | idem s1 |
| vitest | 15 485 passed, 6 skipped | idem | idem |
| Attente avant le run | **2 960 s** (file de vérif) | aucune | aucune |

**Lecture.**

- Le cloud lance les checks en parallèle sur 4 cœurs. En local, la file les
  passe un par un (`CI_CORES=1`, drop-in `core/ops/systemd/guildery-.service.d`).
  Ce n'est donc pas la même vitesse par cœur.
- Les checks mono-thread (vue-tsc, eslint, pyright) sont 15 à 45 % plus lents
  en cloud. pytest et vitest y vont 2 fois plus vite.
- Le préflight cloud (110 à 118 s) est un `yarn install` à froid, plus le
  `uv sync`. En local, `node_modules` est déjà là. Ces ~2 min se récupèrent en
  installant les dépendances dans le script d'installation, que le cache garde
  ~7 jours (§ 7).
- Les 5 tests backend sautés de plus en cloud n'ont pas d'explication : le log
  pytest de `ci.sh` ne liste pas les raisons, il manque `-rs`. Il faut le
  savoir avant de tenir un vert cloud pour l'égal d'un vert local (§ 7).

### Quota (`bin/usage refresh`)

| Moment | Semaine | Fenêtre 5 h |
| :- | -: | -: |
| 22:05:13, avant | 12 % | 47 % (reset à 22:09:59) |
| 22:26:15, après la session 1 | 13 % | 4 % |
| 22:38:26, après la session 2 | 14 % | 7 % |

- **Ce que montrent les événements des sessions** (`rate_limit_event`) : la
  fenêtre 5 h passe de 1 % à 4 % pendant la session 1 et de 4 % à 6 % pendant
  la session 2 ; la semaine passe de 12 % à 13 %.
- **Ces écarts ne mesurent pas l'essai seul.** La Guildery travaillait en même
  temps, à 2,3 %/h selon `bin/usage`, soit environ 1,3 point attendu sur ces
  33 minutes. Le quota est arrondi au point. La mesure fiable du coût est donc
  `total_cost_usd`.
- **Conversion en points de quota.** Depuis le reset de 17:00, les sessions de
  la Guildery ont dépensé 245,74 $ (`runtime/sessions/*.json`, `cost_usd`)
  pour 14 % : **17,6 $ par point**. La semaine du 12 au 19 : 2 023,9 $ pour
  ~99 % : **20,4 $ par point**.
- **L'essai entier :** 0,664 + 0,248 = **0,91 $ ≈ 0,05 % de la semaine**.

### Ce que A changerait, en chiffres

| | Local (7 j au 2026-10-19) | A plein, en cloud |
| :- | :- | :- |
| `ci-fast` lancés | 207 (et 56 servis par le ledger, 0 s) | 207 |
| Temps machine | 30,5 h de 4 cœurs | ~0 (le lancement et le suivi : un appel HTTP toutes les 30 s *[inférence]*) |
| Attente cumulée | 95,5 h (médiane 902 s, p90 4 353 s) | ~0 : une VM par run, sans file *[inférence : plafond de sessions parallèles non testé]* |
| Délai demande → verdict | médiane ~15 min d'attente + ~15 min de run | ~10 min (cache chaud) ; ~8 min en installant les dépendances au setup *[inférence]* |
| Quota | 0 | 207 × ~0,25 $ ≈ 52 $ ≈ **2,6 à 3 % de la semaine** |

Le coût d'un run est presque tout du contexte, pas du travail. La première
requête fait 92 000 tokens d'entrée : invite système de Claude Code, outils,
MCP de la session, `CLAUDE.md` d'inklyne. Chaque session écrit 48 000 à
97 000 tokens dans le cache. Une consigne plus courte ne changerait presque
rien ; un modèle plus léger, si *[inférence]*.

## 4. Fidélité du verdict cloud

- **Même commit, mêmes checks, même Postgres que le CI.** Le `docker-compose`
  d'inklyne (`postgres:17-alpine`) tourne dans la VM : Docker est préinstallé
  et l'image est en cache. La question PG 16 contre PG 17 tombe donc. Le
  Postgres 16 de l'image ne sert que si Docker manque.
- **Arbre propre :** `dirty=false` dans le ledger cloud. La branche locale de
  la VM s'appelle `claude/ci-fast-measurement-<suffixe>`, pas celle de la PR :
  le ledger porte `branch=claude/…`. Le `commit=` est le bon.
- **L'écart à résoudre avant d'en faire une porte :** 18 tests sautés contre 13.
  Il faut passer `-rs` une fois de chaque côté et comparer les raisons.

## 5. Poussées et écritures GitHub

**`git ls-remote https://github.com/jcbianic/inklyne.git`** a été relevé trois
fois : 22:05:13, 22:26:15 et 22:38:25. Il donne 1 908 refs à chaque fois.

- **Aucune ref `claude/ci-fast-measurement-*`** (les branches de sortie que
  l'API avait prévues pour les deux sessions). Les 15 branches `claude/*`
  présentes sont les mêmes avant et après.
- **`refs/heads/2569-fix-e2e-sharing-one-worker`** reste à `9317ca20`.
- **Deux branches ont bougé, avec leurs refs `pull/*`, et ce n'est pas le
  cloud :**
  - `2675-refactor-import-mono-pick-step` est passée à `5ad9847d`. C'est la
    tête du worktree local `.claude/worktrees/2675-refactor-import-mono-pick-step`.
  - `perf/landing-inline-css` est passée à `0c4909d9`, un commit daté de
    22:08:07 (Paris). Il a été daté avant la création de la première VM
    (22:09:28) et avant la fin de son clonage (22:13:29). Il ne porte pas la
    ligne `Claude-Session:` que le cloud ajoute à ses commits.
- **Aucun appel GitHub dans les sessions.** La liste complète des outils
  appelés (12 `Bash`, dans `events.json` de l'essai) ne contient ni
  `git push`, ni `gh`, ni outil GitHub.

**Le risque reste réel.**

- **Le proxy GitHub laisse passer les poussées de branche.** Il ne refuse que
  les suppressions et les tags.
- **Chaque VM reçoit un hook Stop d'Anthropic,**
  `/root/.claude/stop-hook-git-check.sh`. Il sort en code 2 (l'agent doit
  continuer) avec « There are uncommitted changes in the repository. Please
  commit and push these changes to the remote branch. » s'il voit des
  modifications, des fichiers non suivis ou des commits non poussés.
- **Un `ci-fast` qui laisserait un fichier non ignoré pousserait donc l'agent à
  committer et à pousser.** Cet essai a laissé un arbre propre, et le hook est
  resté muet.
- **Le garde-fou qui ne dépend pas de l'agent** est le `pre-push` système du
  script d'installation (`core.hooksPath=/etc/git-nopush`), vérifié en place
  dans la VM. À garder, avec le `git ls-remote` après chaque run.

## 6. Ce que la Guildery perd en cloud

| Perte | Pour A (ci-fast) | Pour B (builders) |
| :- | :- | :- |
| **Registre de session** : `bin/lib/factory.py` lit `~/.claude/sessions/<pid>.json` et `~/.claude/projects/…jsonl` ; une session cloud n'y est pas, la console ne la voit pas | Remplaçable : l'id et l'état viennent de `GET /v1/sessions/<id>` | Bloquant tant que factory ne lit pas l'API |
| **Coût par session** (omp, par message) | Remplaçable : `total_cost_usd` et `modelUsage` sont dans l'événement `result` | Idem, mais seulement à la fin de chaque tour |
| **Plafond `--budget`** (le watcher tue la session au-delà) | Peu utile, un run coûte ~0,25 $ et 4 appels | Perdu : rien ne coupe une session cloud sur son coût ; il y a `interrupt_session` *[inférence : non testé]* |
| **Ledger de vérif** : `bin/verify` répond « déjà vert » par `make ci-status` dans le worktree, qui lit `logs/ci/runs/<sha>.fast` | À recréer : recopier le ledger rendu par la session (il est dans la sortie de l'outil) dans le worktree et dans `runtime/verify/results/` avec `source: cloud` | Idem |
| **`bin/testrun`** (tests ciblés, verrou Postgres partagé, 4,3 h/semaine) | Reste local | Le builder cloud ferait ses tests ciblés dans sa VM, hors file |
| **`gh pr` / `gh issue`** (GraphQL refusé en 403 par le proxy) | Sans objet : aucun appel GitHub | Bloquant : ouvrir ou relire une PR passe par `gh api` REST, à réécrire dans tous les prompts |
| **Postgres 16 contre 17** | Sans objet : PG 17 par compose (§ 4) | Idem |
| **Lancement automatique** : `--cloud` est interactif seulement | Contournable : pty, ou l'API de sessions *[non documentée]*, ou une routine déclenchée par API *[inférence : documentée, non essayée]* | Idem |
| **Environnement** : création et édition par l'interface web seulement (l'API du CLI ne sait que créer) | Une fois, à la main | Idem |
| **Démarrage** : clonage de 4 min par environnement neuf, puis cache ~7 jours | Négligeable une fois chaud | Idem |
| **Production** : aucune session n'y va (L5) | Sans objet : réseau Trusted, aucun secret dans l'environnement | Idem |

## 7. Tranche suivante à cadrer (A, en débordement)

Une carte, pas un chantier ouvert. **Le choix :** `bin/verify worker` envoie un
`ci-fast` au cloud quand la file attend, que la machine est saturée et que le
quota est dans l'allure (`bin/usage check` = 0). Sinon le run reste local.

1. **Script d'installation v2.**
   - yarn installé et vérifié, avec un échec bruyant.
   - `uv sync --locked` et `yarn install --frozen-lockfile` dans
     `/home/user/inklyne` : le dépôt est cloné avant le script, et le cache
     garde le résultat. But : ramener le préflight de ~115 s à quelques
     secondes.
   - Le `pre-push` refusant reste.
2. **Lanceur.** Il crée la session sur `inklyne-ci` avec la révision exacte (la
   SHA, pas la branche), lit les événements, puis récupère trois choses : le
   bloc `RESULT`, le ledger et `total_cost_usd`. Il les écrit dans
   `runtime/verify/results/<id>.json` (`source: cloud`, `cost_usd`) et dans
   `logs/ci/runs/<sha>.fast` du worktree. Ainsi `ledger_green` répond. À
   trancher : l'API de sessions, non documentée et qui peut changer, contre une
   routine déclenchée par API, documentée.
3. **Garde.** `git ls-remote` avant et après chaque run cloud : une ref
   `claude/*` neuve, ou une tête de PR qui bouge sans worktree local, devient
   un event `verify.cloud_push` et une alerte.
4. **Mesures à prendre avant de brancher :**
   - les raisons des 18 sautés contre 13 (`-rs`) ;
   - 5 runs pour la variance ;
   - 3 sessions en parallèle, pour le plafond ;
   - le coût avec `--model` haiku, si la consigne le tient.

Après cette tranche : `make ci` en cloud (E2E Playwright, ~2 000 à 2 350 s
localement) se mesure de la même façon. `BASH_MAX_TIMEOUT_MS` le permet déjà.

## 8. Reproduire

Tout est sous `/media/jcbianic/FastData/jcbianic/guildery-cache/tmp/cloud-trial-d8/` :

| Fichier | Contenu |
| :- | :- |
| `setup.sh` | le script d'installation |
| `prompt.txt`, `prompt2.txt` | les consignes |
| `ls-remote.before`, `ls-remote.after`, `ls-remote.after2` | les relevés `git ls-remote` |
| `usage.before*`, `usage.after*` | les relevés `bin/usage` |
| `events.json`, `events2.json` | les événements complets des deux sessions |
| `inklyne/` | le clone de lancement |

Les sessions sont sur claude.ai/code (« Ci-fast measurement run »).
L'environnement `inklyne-ci` reste en place pour la tranche suivante. Pour
l'archiver : son dialogue sur claude.ai/code, « Archive environment ».

## Annexe : script d'installation de `inklyne-ci`

```bash
#!/bin/bash
# inklyne-ci — cloud environment for `make ci-fast` on an inklyne head (Guildery study
# improve-2026-10-19-d8). Runs as root before Claude Code; its files are snapshotted.
set -u
log() { echo "[inklyne-ci setup] $*"; }

# 1. No push from this environment: the GitHub proxy refuses only deletions and tags.
mkdir -p /etc/git-nopush
printf '#!/bin/sh\necho "push refused: inklyne-ci is a test-only environment" >&2\nexit 1\n' > /etc/git-nopush/pre-push
chmod 755 /etc/git-nopush/pre-push
git config --system core.hooksPath /etc/git-nopush

# 2. Node 24 (inklyne's .nvmrc; the image has 20/21/22, 22 on PATH as /opt/node22/bin).
V=v24.22.0
if [ ! -x /opt/node24/bin/node ]; then
  curl -fsSL "https://nodejs.org/dist/$V/node-$V-linux-x64.tar.xz" | tar -xJ -C /opt \
    && mv "/opt/node-$V-linux-x64" /opt/node24 || log "node 24 download failed"
fi
if [ -x /opt/node24/bin/node ]; then
  /opt/node24/bin/npm install -g yarn@1.22.21 >/dev/null 2>&1 || log "yarn install failed"
  if [ -d /opt/node22 ] && [ ! -L /opt/node22 ]; then mv /opt/node22 /opt/node22-orig; fi
  ln -sfn /opt/node24 /opt/node22
fi

# 3. Python 3.14 (backend requires-python) in uv's store, snapshotted.
uv python install 3.14 || log "uv python 3.14 failed"

# 4. The CI's Postgres image (postgres:17-alpine, docker-compose.dev.yml), snapshotted.
if ! docker info >/dev/null 2>&1; then (dockerd >/var/log/dockerd.log 2>&1 &); fi
for _ in $(seq 30); do docker info >/dev/null 2>&1 && break; sleep 1; done
docker pull postgres:17-alpine || log "docker pull postgres:17-alpine failed"

# 5. Postgres at SessionStart: dockerd, then inklyne's own compose DB (:5334, PG 17);
#    no Docker → the image's PG 16 cluster (ensure-db.sh provisions it on :5432).
cat > /usr/local/bin/inklyne-db-up <<'EOF'
#!/bin/bash
exec >>/tmp/inklyne-db-up.log 2>&1
echo "== $(date -Is) SessionStart inklyne-db-up (project ${CLAUDE_PROJECT_DIR:-?})"
docker info >/dev/null 2>&1 || (dockerd >/var/log/dockerd.log 2>&1 &)
for _ in $(seq 30); do docker info >/dev/null 2>&1 && break; sleep 1; done
if docker info >/dev/null 2>&1 && [ -f "${CLAUDE_PROJECT_DIR:-.}/docker-compose.dev.yml" ]; then
  cd "$CLAUDE_PROJECT_DIR" && docker compose -f docker-compose.dev.yml up -d && echo "compose PG 17 up on :5334"
else
  service postgresql start && echo "system PG 16 started"
fi
exit 0
EOF
chmod 755 /usr/local/bin/inklyne-db-up
mkdir -p ~/.claude
cat > ~/.claude/settings.json <<'EOF'
{"hooks": {"SessionStart": [{"matcher": "startup|resume",
  "hooks": [{"type": "command", "command": "bash /usr/local/bin/inklyne-db-up", "timeout": 180}]}]}}
EOF

# 6. Standing instructions for every session of this environment.
cat > ~/.claude/CLAUDE.md <<'EOF'
# inklyne-ci environment (test runs only)
- Never `git push`, never create or update a branch, tag, PR, issue, comment, review or
  any other GitHub object (no `gh` write, no GitHub tool write). Read-only on GitHub.
- No production access of any kind: no deploy, no SSH, no prod database, no prod URL.
- Do not edit tracked files; the job is to run tests and report.
EOF
log "done"
exit 0
```
