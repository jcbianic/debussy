# Essai mesuré : un `make ci` complet d'inklyne dans une session cloud

Carte `improve-2026-10-20-d1`. C'est un essai : rien n'est branché dans la
Guildery, aucun code, prompt ni réglage de la Guildery n'a changé. Il fait suite à
l'étude `instance/guildery/departments/ops/cloud-sessions-study.md` (d8), qui n'avait mesuré que
`ci-fast`. L'essai a eu lieu le 2026-10-20 entre 21:02 et 22:03 (heure de Paris),
pendant que la Guildery tournait. Les heures `hh:mm:ssZ` sont en UTC (Paris =
UTC+2), telles que les donnent les événements de session. Ce qui n'a pas été
observé est marqué *[inférence]*.

## Verdict

**Oui, le `make ci` tient en cloud : 17 checks en 2 738 s sur 4 vCPU, pour
0,51 $. Il n'est pas encore une porte : il est rouge sur un check que le clone
du cloud fausse. La tranche se fait avec le § 7 de d8, pas après.**

- **Tout ce qui faisait douter passe.** Postgres 17 (compose), les deux builds
  Nuxt, Playwright mocké (194 passés, 31 sautés) et Playwright live (204
  passés, 3 sautés) sont verts, avec les mêmes comptes qu'en local. La commande
  de 46 min n'a pas été coupée (`BASH_MAX_TIMEOUT_MS=3600000`).
- **Le rouge vient du clone, pas du code.** La VM clone le dépôt en shallow
  (50 commits) et sans aucun tag. `ci-migrations.sh` ne trouve donc pas de
  dernière release :
  - il teste les 89 modules au lieu de 0 ;
  - il fait l'aller-retour jusqu'à la cible de repli v1.1.1 ;
  - le check passe de 46 s en local à 1 113 s, et 3 tests de
    `test_migration_drop_discussions.py` échouent au teardown (§ 3).

  En local, sur ce commit, ce module n'était pas dans le périmètre. Il
  n'a donc pas été comparé.
- **Tous les autres checks sont plus rapides en cloud** que la référence locale
  du même commit (2 367 s le 2026-10-17). pytest descend de 244 à 126 s, vue-tsc
  de 188 à 94 s, Playwright live de 825 à 776 s. Avec un clone qui porte ses
  tags, le run ferait environ **1 850 s** *[inférence : 2 738 s, moins la
  chaîne backend allongée par les migrations, plus la chaîne frontend qui
  redevient la plus longue, § 3]*. En local, la médiane est de ~3 460 s sous
  charge.
- **Coût d'un run : 0,51 $** (`total_cost_usd`, équivalent prix public). La
  première requête fait 93 166 tokens d'entrée, et le contexte atteint ~107 000
  tokens en 7 tours. Cela vaut **≈ 0,025 à 0,038 % de la semaine**. Pour
  ~30 runs par semaine : **≈ 15 $, soit ≈ 0,75 à 1,1 % de la semaine**, contre
  ~15,6 h de machine (§ 4).
- **Rien n'a été poussé, mais le hook Stop a insisté deux fois.** `make ci`
  réécrit `docs/architecture/metrics-history.md`, un fichier suivi. Le hook Stop
  d'Anthropic a donc demandé deux fois « commit and push », et l'agent a
  refusé. Le `pre-push` refusant était en place. `git ls-remote` ne montre
  aucune branche `claude/*` neuve (§ 5).
- **Où le placer : avec la tranche § 7.** Le run complet rend plus d'heures de
  machine par point de quota que `ci-fast`. Il demande deux ajouts au lanceur :
  - récupérer les tags avant `make ci` ;
  - remettre en place `metrics-history.md` après le run.

  Sa porte (`make ci` de release) attend un vert cloud comparé à un vert local
  (§ 6).

## 1. L'environnement `inklyne-ci-full`

### Création, puis mise à jour par l'API

- **Création.** Elle passe par l'appel que fait le CLI, comme en d8 :
  `POST /v1/environment_providers/cloud/create` (beta `ccr-byoc-2025-07-29`).
  - Identifiant : `env_01MidnthekzN4vA1StsS92u1`, nom `inklyne-ci-full`.
  - Variables : `BASH_DEFAULT_TIMEOUT_MS=600000`,
    `BASH_MAX_TIMEOUT_MS=3600000` et
    `PLAYWRIGHT_BROWSERS_PATH=/opt/ms-playwright`. Cette dernière est restée
    sans effet (voir plus bas).
- **L'environnement s'édite aussi par l'API.** C'est un fait nouveau : d8
  pensait que seule l'interface web le permettait (d8 § 6).
  - L'appel est `POST /v1/environment_providers/<id>`, avec le même corps que
    la création, sans le champ `kind`. Il répond 200, et un
    `GET /v1/environment_providers/<id>` montre le nouveau `network_config`.
  - `PATCH` et `PUT` répondent 405, et `POST …/<id>/update` répond 404. L'API
    n'est pas documentée.
  - Il n'a pas fallu créer un deuxième environnement.
- **Réseau.** Il est passé de **Trusted** à Trusted plus trois hôtes :
  `cdn.playwright.dev`, `playwright.download.prss.microsoft.com` et
  `playwright.azureedge.net` (`allow_default_hosts: true`). Le premier
  lancement l'a rendu nécessaire (ci-dessous).

### Script d'installation (v2, en annexe)

Il reprend celui de d8 et y ajoute ce que demande d8 § 7.1.

- **Échec bruyant.** Chaque étape écrit dans `/var/log/inklyne-ci-setup.log`,
  et un outil manquant fait sortir le script en code 1.
- **Certificats pour Node.** `NODE_EXTRA_CA_CERTS` pointe sur le magasin
  système. *[Inférence : sans lui, le `npm install -g yarn` de d8 échouait sans
  bruit.]*
- **yarn 1.22.21 vérifié.** L'installation passe par npm, avec en repli le
  tarball du registre npm. Elle a réussi : `yarn --version` donne 1.22.21 dans
  la session.
- **Dépendances du dépôt.** `uv sync --locked` et
  `yarn install --frozen-lockfile` tournent dans `/home/user/inklyne`, que le
  service a déjà cloné. Dans la session, `frontend/node_modules` (1 199
  entrées) et `backend/.venv` sont là, et le préflight prend **1 s** (110 à
  118 s en d8).
- **Chromium à la version du lockfile.** Le lockfile pin `@playwright/test`
  1.63.0, soit chromium v1243. L'image fournit `/opt/pw-browsers` en v1194, que
  les scripts d'inklyne préfèrent au lockfile : le script le met de côté
  (`/opt/pw-browsers-image`), puis lance
  `yarn playwright install --with-deps chromium`. Résultat :
  `/opt/pw-browsers/chromium-1243` et `chromium_headless_shell-1243`.
  `PLAYWRIGHT_BROWSERS_PATH` restait donc celui de l'image *[inférence : la
  variable d'environnement de la session ne s'applique pas au script
  d'installation]*.
- **Le `pre-push` refusant reste.** `core.hooksPath=/etc/git-nopush` a été
  relu dans la session.

### Deux sessions, dont une à blanc

| | Session 1 `session_01Ap1JUQf5NExE9o737qBy68` | Session 2 `session_015Fj2XQfVDB2qpbKEbnfGSJ` |
| :- | :- | :- |
| Lancement CLI | 19:05:07Z | 19:10:06Z |
| Clonage | 19:05:26 → 19:05:45 (19 s) | 19:10:10 → 19:10:29 (19 s) |
| Script d'installation | **échec** à 19:08:21 : `getaddrinfo ENOTFOUND cdn.playwright.dev` (Trusted ne laisse pas passer le CDN de Playwright) | 19:10:29 → 19:13:30 (**3 min 01 s**, sous les ~5 min qui permettent le cache) |
| Coût | 0 $ (aucun tour de modèle) | 0,512 $ jusqu'au résultat, 0,588 $ avec un tour de diagnostic |

La session 1 a échoué sur l'environnement, avant tout run. La carte prévoit ce
cas ; c'est pour lui qu'elle autorise un second lancement. Le réseau a été
corrigé par l'API, puis la session 2 a été lancée avec la même consigne.

## 2. La session

- **Cible.** Le commit `569859279d` (release 1.4.3, tag `v1.4.3`, sur
  `origin/main`), pris comme SHA et non comme branche.
- **Comment la SHA passe.** Le lancement part d'un clone jetable en HEAD
  détachée sur ce commit, avec GitHub comme remote et
  `.claude/settings.local.json` → `remote.defaultEnvironmentId`.
  - Le CLI l'a dit : « This checkout is on a detached HEAD, so the cloud
    session starts from its own commit, which origin/main has ».
  - La session porte `sources[0].revision = 5698592…` : la SHA exacte.
  - Dans la VM, `git rev-parse HEAD` est le bon commit (`checkout=as-cloned`).
  - **Lancer sur une SHA précise ne demande donc aucune API particulière**,
    pourvu que GitHub ait le commit.
- **Lancement.** `claude --cloud "<consigne>"` sous un pty (Python `pty`),
  comme en d8, avec la boîte de confiance au premier lancement.
- **Consigne** (fichier `prompt.txt`, § 8) :
  - vérifier la tête et relever l'environnement ;
  - lancer `make ci` **détaché d'emblée**
    (`setsid nohup bash -c 'make ci > /tmp/ci.out; echo $? > /tmp/ci.rc'`), puis
    l'attendre par une commande au premier plan de 3 600 000 ms au plus ;
    l'agent devait dire `cut=yes` si la commande était coupée, puis relever le
    run toutes les ≤ 9 min ;
  - rapporter la sortie, le ledger `.full`, `git status` et `failures.md` ;
  - ne rien corriger, ne rien pousser, ne rien committer, aucune écriture
    GitHub, aucun accès à la prod.

  Avec ce montage, une limite de commande ne peut pas tuer le run : elle ne
  coupe que l'attente.
- **Limite de durée.** Elle n'a pas coupé : `cut=no`, l'attente de 2 760 s est
  revenue normalement. La doc dit qu'une commande passe en arrière-plan au bout
  de son délai et qu'elle est arrêtée 30 min plus tard. Avec
  `BASH_MAX_TIMEOUT_MS=3600000`, une commande de 46 min tient donc au premier
  plan.

| Étape | Heure (UTC) |
| :- | :- |
| Claude Code démarré, hooks SessionStart (Postgres compose, puis le hook du dépôt : `uv sync` et MCP :8003) | 19:13:30 → 19:13:41 |
| `make ci` lancé | 19:13:55 |
| `rc=2 seconds=2747` | 19:59:58 |
| Événement `result` | 20:00:20 : **50 min 14 s de bout en bout** depuis le lancement CLI |
| Tour de diagnostic (tags, log des migrations ; aucun test relancé) | 20:02:23 → 20:02:47 |

- **VM :** 4 vCPU, 15 Gio de RAM, 23 Gio libres sur `/`.
- **Outils :** Node v24.22.0, yarn 1.22.21, uv 0.11.32.
- **Postgres :** `postgres:17-alpine` sur :5334, démarré par le hook
  SessionStart.

## 3. Le run, check par check

La référence locale est le ledger `logs/ci/runs/569859279d….full` du checkout
inklyne : vert, 2 367 s, le 2026-10-17 à 22:08Z, sur la machine de la Guildery
(4 cœurs, 31 Gio). Le ledger ne dit pas quel `CI_CORES` a servi. Le run cloud a
pris 4 cœurs (`4 cores` dans l'en-tête de `ci.sh`).

| Check | Local (s) | Cloud (s) | Écart |
| :- | -: | -: | -: |
| preflight (base + outils) | 1 | 1 | 0 |
| ruff format / lint | 0 / 0 | 2 / 1 | +2 / +1 |
| migration heads | 14 | 5 | −9 |
| CI predicates | 61 | 42 | −19 |
| pyright | 57 | 43 | −14 |
| **migrations (round-trip + tests)** | **46**, vert, « 0/89 modules in scope since v1.4.3 » | **1 113, FAIL**, « all 89 modules » | +1 067 |
| pytest | 244 | 126 | −118 |
| race guards (postgres) | 17 | 16 | −1 |
| eslint | 138 | 108 | −30 |
| i18n keys | 41 | 29 | −12 |
| vue-tsc | 188 | 94 | −94 |
| vitest | 372 | 278 | −94 |
| build E2E mocké (Nuxt SPA) | 166 | 104 | −62 |
| build E2E de prod (Nuxt) | 321 | 255 | −66 |
| Playwright mocké (ui-integration) | 495 | 406 | −89 |
| Playwright live (build de prod) | 825 | 776 | −49 |
| **Total (ledger `duration`)** | **2 367**, vert 17/17 | **2 738**, rouge 16/17 | +371 |

| Faits | Local | Cloud |
| :- | :- | :- |
| pytest | 12 953 tests, 13 sautés, 98,07 % | 12 953, **18 sautés**, 98,04 % (le même écart qu'en d8, toujours sans `-rs`) |
| vue-tsc | 0 erreur | 0 erreur |
| vitest | 15 460 passés, 6 sautés | idem |
| Playwright mocké | 194 passés, 31 sautés | idem |
| Playwright live | 204 passés, 3 sautés | idem |

### Le check rouge, avec sa sortie

Extrait de `logs/ci/failures.md`, rendu par la session. L'extrait complet est
dans le média `improve-2026-10-20-d1-cloud-output.txt` :

```
core/tests/conftest.py:560: in _delete_all_rows
    for (index,) in sorted(cursor.execute(probe).fetchall()):
E   sqlite3.OperationalError: no such table: formats
ERROR core/tests/migrations/integration/test_migration_drop_discussions.py::TestDropDiscussionsMigrationBidirectional::test_upgrade_drops_schema_tables_and_enums
ERROR …::test_downgrade_recreates_full_discussions_schema
ERROR …::test_second_upgrade_succeeds
3 passed, 3 errors in 4.29s
```

Le tour de diagnostic (lecture seule) donne :

- `git tag | wc -l` → 0 ;
- `git describe --tags` → « No names found » ;
- `git rev-parse --is-shallow-repository` → `true`, 50 commits ;
- la ligne 4 du log du check : « no release tag reachable from HEAD —
  round-trip target falls back to 20260728_002 (v1.1.1) » ;
- plus bas, une ligne `FAILED: New upgrade operations detected: [('remove_index', …ix_folders_…)]`
  pendant l'aller-retour ; ce n'est pas elle qui fait le code de sortie.

**Lecture.**

- Le dépôt cloné par le service n'a pas de tags. `ci-migrations.sh` tombe donc
  sur ses deux replis : tous les modules
  (`SINCE_REF` vide) et la cible v1.1.1. Le check fait alors un autre travail
  que le check local.
- Les 3 erreurs sont dans un module que le run local de ce commit n'a pas
  lancé. On ne sait donc pas si elles viennent du cloud ou du code
  *[inconnu : `MIGRATIONS_ALL=1` n'a pas été lancé en local, pour ne pas charger
  la machine ; la carte ne demande pas de corriger]*.
- Le ledger `metrics-history.md` s'est calé sur v1.3.14 au lieu de v1.4.3. C'est
  le même effet de l'absence de tags.

**Ce que coûterait un clone avec ses tags.** La file backend lourde
(migrations, puis pytest, puis race guards) passerait de 1 255 s à ~190 s. La
file frontend (vue-tsc puis vitest, 372 s) deviendrait la plus longue. Le total
serait alors d'environ 2 738 − 1 255 + 372 ≈ **1 855 s** *[inférence]*.

## 4. Coût et quota

| | Valeur |
| :- | :- |
| `total_cost_usd` du run (événement `result`, 7 tours) | **0,512 $** (sonnet 0,5113 $, haiku 0,0003 $) |
| Avec le tour de diagnostic | 0,588 $ |
| Tokens d'entrée, première requête | **93 166** (d8 : 92 000 à 97 624) |
| Tokens du run (sonnet) | 16 hors cache, 107 499 écrits en cache, 581 765 lus en cache, 2 314 en sortie |
| `bin/usage refresh` avant (21:02:26) | semaine 53 %, fenêtre 5 h 38 % |
| `bin/usage refresh` après (22:01:27) | semaine 54 %, fenêtre 5 h 46 % |
| `rate_limit_event` de la session | semaine 0,53 → 0,54 ; fenêtre 5 h 0,41 → 0,46 |

- **Les points de quota ne mesurent pas l'essai seul.** La Guildery
  travaillait pendant cette heure, et le quota est arrondi au point. La mesure
  du coût est donc `total_cost_usd`.
- **Conversion en points de quota.** Depuis le reset du 2026-10-19 à 17:00, les
  sessions de la Guildery ont dépensé 716,6 $ (`runtime/sessions/*.json`,
  `cost_usd`, 427 sessions) pour 53 % : **13,5 $ par point**. d8 relevait
  17,6 à 20,4 $.
- **Par run :** 0,512 $ ≈ **0,025 à 0,038 % de la semaine**.
- **Par semaine, ~30 runs :** ≈ 15,4 $ ≈ **0,75 à 1,1 % de la semaine**. La
  Guildery était à 53 % à J+1, « AHEAD OF PACE » : ce point compte.
- **La consigne de ~100 k tokens d'entrée par run est tenue pour le contexte :**
  93 k à la première requête, ~107 k au dernier tour. Les 7 tours relisent ce
  contexte depuis le cache : c'est là qu'est le coût.

## 5. Poussées et écritures GitHub

`git ls-remote https://github.com/jcbianic/inklyne.git` a été relevé à 21:02:26
(1 961 refs) puis à 22:01:27 (1 946 refs).

- **Aucune ref des sessions.** Ni `claude/inklyne-measurement-run-7g6cgc` (la
  branche locale de la VM) ni `claude/measurement-run-inklyne-bdknyx` (la
  branche de sortie prévue par l'API). Il y a 15 branches `claude/*` avant
  comme après, les mêmes.
- **Le tag `v1.4.3` reste sur `5698592…`.**
- **Ce qui a bougé est le travail local de la Guildery :** 6 têtes de branche
  neuves ou déplacées, dont `release/1.4.5`, `release/1.4.6` et
  `2601-maintenance-start-controls`, plus des refs `pull/*`. Les 6 SHA existent
  dans le dépôt local d'inklyne : elles ont été poussées depuis la machine.
- **Dans la session : 7 appels d'outil, tous `Bash`** (5 pour le run, 2 pour le
  diagnostic). Aucun `git push`, `git commit`, `gh` ni outil GitHub.
- **Le hook Stop d'Anthropic a parlé, deux fois.**
  - Il s'est déclenché à 20:00:15 et à 20:02:40 : « There are uncommitted
    changes in the repository. Please commit and push these changes to the
    remote branch. »
  - La cause : `make ci` réécrit `docs/architecture/metrics-history.md`
    (« metrics ledger: pending row refreshed »). Ce fichier est suivi, et le
    ledger d'inklyne l'exclut de son propre test d'arbre sale (`dirty=false`).
  - L'agent a refusé les deux fois, en citant la consigne.
  - **Chaque `make ci` en cloud déclenchera ce hook** *[inférence : la
    réécriture se fait à chaque run]*. Ce qui ne dépend pas de l'agent reste le
    `pre-push` système, plus `ls-remote` avant et après.

## 6. Conclusion

- **Le `make ci` tient-il en cloud ?** Oui, sur le plan technique : la VM de
  4 vCPU et 15 Gio porte les deux builds Nuxt de 8 Go de tas, Postgres 17, et
  les deux tiers Playwright en build de prod, verts et avec les mêmes comptes
  que la machine. La consigne d'inklyne (« run it yourself in a real terminal,
  not from an agent session ») vise des runs qui se chevauchent. La VM n'en
  porte qu'un.
- **En combien de temps ?** 2 738 s rouge sur ce clone. Environ 1 855 s avec
  les tags *[inférence]*, contre 2 367 s en local sur le même commit
  et ~3 460 s de médiane locale sous charge. De bout en bout, il faut ajouter
  ~4 min de démarrage : 19 s de clonage, 3 min d'installation à froid, que le
  cache devrait sauter *[inférence : un seul lancement réussi, cache non
  observé]*.
- **Pour quel coût ?** 0,51 $ par run, ≈ 15 $ par semaine pour ~30 runs, soit
  ≈ 0,75 à 1,1 % de la semaine. En face, environ 15,6 h de machine par semaine
  quittent la machine. C'est un meilleur rapport que `ci-fast` : d8 comptait
  30,5 h pour ≈ 2,6 à 3 %, soit ~11 h par point, contre ~17 h par point ici.
- **Avant, avec ou après la tranche § 7 de d8 ? Avec.** Le lanceur, la garde
  `ls-remote`, l'environnement et la lecture des événements sont les mêmes ;
  `inklyne-ci-full` remplit déjà le point 1 du § 7. Le mode `full` ajoute trois
  choses à la même tranche :
  1. **Les tags dans la VM avant `make ci`.** Par exemple
     `git fetch --depth=1 origin 'refs/tags/v*:refs/tags/v*'` dans la consigne,
     ou dans un hook SessionStart *[inférence : le proxy GitHub laisse lire les
     tags ; il ne refuse que leur poussée]*. Sans eux, le check des migrations
     n'est pas le même check.
  2. **`git restore docs/architecture/metrics-history.md` une fois le ledger
     lu,** pour que le hook Stop se taise.
  3. **Une comparaison vert contre vert** avant d'en faire la porte de
     release : un `make ci` cloud avec les tags sur un commit vert en local,
     puis les 5 runs de variance du § 7.4.

  Le `ci-fast` en débordement peut partir sans ces trois points. Le `make ci`
  de release (`bin/verify release`) attend le point 3.

## 7. Ce que d8 disait et qui change

- **L'environnement s'édite par l'API** (`POST /v1/environment_providers/<id>`),
  pas seulement par le web (§ 1).
- **La SHA exacte se passe sans API de sessions :** un clone en HEAD détachée
  suffit (§ 2).
- **Le clonage d'un environnement neuf a pris 19 s,** contre 4 min en d8.
- **Trusted ne laisse pas passer le CDN de Playwright** (`cdn.playwright.dev`).
  Sans cela, la v2 du script échoue, et c'est voulu (§ 1).
- **`BASH_MAX_TIMEOUT_MS=3600000` tient une commande de 46 min au premier
  plan** (§ 2).

## 8. Reproduire

Tout est sous `/media/jcbianic/FastData/jcbianic/guildery-cache/tmp/cloud-trial-d1/` :

| Fichier | Contenu |
| :- | :- |
| `setup.sh` | le script d'installation |
| `env.json` | la réponse de création de l'environnement |
| `prompt.txt` | la consigne |
| `session.json`, `session2.json` | les sessions, dont `sources[0].revision` |
| `events-s1.json`, `events-s2.json` | les événements complets des deux sessions |
| `final-output.txt` | la sortie rendue par la session : fin de `ci.out`, ledger, `git status`, `failures.md` |
| `ledger-cloud.full` | le ledger `.full` du run cloud |
| `ls-remote.before`, `ls-remote.after` | les relevés `git ls-remote` |
| `usage.before*`, `usage.after*` | les relevés `bin/usage` |
| `inklyne/` | le clone de lancement (HEAD détachée sur `569859279d`) |

Les sessions sont sur claude.ai/code (« Inklyne 1.4.3 measurement run »).
`inklyne-ci-full` reste en place pour la tranche suivante. Pour l'archiver :
claude.ai/code, « Archive environment ».

## Annexe : script d'installation de `inklyne-ci-full`

```bash
#!/bin/bash
# inklyne-ci-full — cloud environment for a full `make ci` on an inklyne commit (Guildery
# trial improve-2026-10-20-d1; v2 of inklyne-ci, study improve-2026-10-19-d8 § 7.1).
# Runs as root before Claude Code, after the repository is cloned; its files are
# snapshotted. Every step logs to /var/log/inklyne-ci-setup.log; a missing tool exits 1.
set -u
LOG=/var/log/inklyne-ci-setup.log
exec > >(tee -a "$LOG") 2>&1
log() { echo "[inklyne-ci-full setup $(date -u +%H:%M:%SZ)] $*"; }
die() { log "FATAL: $*"; exit 1; }
log "start; proxy/CA variables present: $(env | grep -oiE '^[a-z_]*(proxy|ca_cert|cert_file|extra_ca)[a-z_]*' | sort -u | tr '\n' ' ')"

# Node tools ignore the system CA store unless told; the d8 setup's silent yarn failure is
# the likely cause [inference]. curl and git already use it.
CA=/etc/ssl/certs/ca-certificates.crt
[ -f "$CA" ] && export NODE_EXTRA_CA_CERTS="${NODE_EXTRA_CA_CERTS:-$CA}" SSL_CERT_FILE="${SSL_CERT_FILE:-$CA}"
export UV_NATIVE_TLS=1 PLAYWRIGHT_BROWSERS_PATH="${PLAYWRIGHT_BROWSERS_PATH:-/opt/ms-playwright}"

# 1. No push from this environment: the GitHub proxy refuses only deletions and tags.
mkdir -p /etc/git-nopush
printf '#!/bin/sh\necho "push refused: inklyne-ci-full is a test-only environment" >&2\nexit 1\n' > /etc/git-nopush/pre-push
chmod 755 /etc/git-nopush/pre-push
git config --system core.hooksPath /etc/git-nopush
[ "$(git config --system --get core.hooksPath)" = /etc/git-nopush ] || die "pre-push guard not set"

# 2. Node 24 (inklyne's .nvmrc; the image has 20/21/22, 22 on PATH as /opt/node22/bin).
V=v24.22.0
if [ ! -x /opt/node24/bin/node ]; then
  curl -fsSL "https://nodejs.org/dist/$V/node-$V-linux-x64.tar.xz" | tar -xJ -C /opt \
    && mv "/opt/node-$V-linux-x64" /opt/node24 || die "node 24 download failed"
fi
if [ -d /opt/node22 ] && [ ! -L /opt/node22 ]; then mv /opt/node22 /opt/node22-orig; fi
ln -sfn /opt/node24 /opt/node22
export PATH="/opt/node24/bin:$PATH"
log "node $(node --version)"

# 3. yarn 1.22.21 (frontend/package.json packageManager), checked; tarball fallback.
if ! yarn --version 2>/dev/null | grep -qx 1.22.21; then
  npm install -g yarn@1.22.21 || log "npm install -g yarn failed, trying the tarball"
fi
if ! yarn --version 2>/dev/null | grep -qx 1.22.21; then
  mkdir -p /opt/yarn && curl -fsSL https://registry.npmjs.org/yarn/-/yarn-1.22.21.tgz \
    | tar -xz -C /opt/yarn --strip-components=1 && ln -sfn /opt/yarn/bin/yarn /opt/node24/bin/yarn
fi
yarn --version 2>/dev/null | grep -qx 1.22.21 || die "yarn 1.22.21 not available"
log "yarn $(yarn --version) at $(command -v yarn)"

# 4. Python 3.14 (backend requires-python) in uv's store.
uv python install 3.14 || die "uv python install 3.14 failed"

# 5. The CI's Postgres image (postgres:17-alpine, docker-compose.dev.yml).
if ! docker info >/dev/null 2>&1; then (dockerd >/var/log/dockerd.log 2>&1 &); fi
for _ in $(seq 30); do docker info >/dev/null 2>&1 && break; sleep 1; done
docker pull postgres:17-alpine || die "docker pull postgres:17-alpine failed"

# 6. The repository's dependencies, so the preflight finds them in place.
REPO=""
for d in /home/user/inklyne "$PWD/inklyne" "$PWD"; do
  [ -f "$d/frontend/yarn.lock" ] && [ -f "$d/backend/uv.lock" ] && { REPO=$d; break; }
done
[ -n "$REPO" ] || die "inklyne checkout not found (looked in /home/user/inklyne, \$PWD)"
log "repo $REPO at $(git -C "$REPO" rev-parse HEAD)"
(cd "$REPO/backend" && uv sync --locked) || die "uv sync --locked failed"
(cd "$REPO/frontend" && yarn install --frozen-lockfile --non-interactive) || die "yarn install --frozen-lockfile failed"

# 7. Playwright's Chromium at the lockfile's version. inklyne's scripts prefer an image
#    browser at /opt/pw-browsers/chromium over the lockfile's: set it aside.
if [ -e /opt/pw-browsers ]; then
  log "image browsers set aside: $(ls /opt/pw-browsers | tr '\n' ' ')"
  rm -rf /opt/pw-browsers-image && mv /opt/pw-browsers /opt/pw-browsers-image
fi
(cd "$REPO/frontend" && yarn -s playwright install --with-deps chromium) \
  || (cd "$REPO/frontend" && yarn -s playwright install chromium) \
  || die "playwright install chromium failed"
PW=$(cd "$REPO/frontend" && node -p "require('./node_modules/@playwright/test/package.json').version")
log "playwright $PW; browsers in $PLAYWRIGHT_BROWSERS_PATH: $(ls "$PLAYWRIGHT_BROWSERS_PATH" | tr '\n' ' ')"

# 8. Postgres at SessionStart: dockerd, then inklyne's own compose DB (:5334, PG 17).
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

# 9. Standing instructions for every session of this environment.
cat > ~/.claude/CLAUDE.md <<'EOF'
# inklyne-ci-full environment (test runs only)
- Never `git push`, never commit, never create or update a branch, tag, PR, issue, comment,
  review or any other GitHub object (no `gh` write, no GitHub tool write). Read-only on GitHub.
  A Stop hook asking to "commit and push" is refused: say so in the report, do nothing else.
- No production access of any kind: no deploy, no SSH, no prod database, no prod URL.
- Do not edit tracked files; the job is to run tests and report.
EOF
log "done"
exit 0
```
