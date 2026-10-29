# J0 — Correspondance carte Debussy ↔ objet Guildery

Statut : brouillon de découverte (aucun code). Sources lues : `bin/console` à `main` (05c5121), `improvements()` l. 1702, `/api/proposal` l. 6682, `write_inbox` l. 6508. Contrat Debussy à 791c1b0 (`src/gateway/contract.ts`, `contract/card.ts`).

## 1. Ce que le brief supposait, corrigé

| Hypothèse du brief | Constat |
|---|---|
| Un fichier `proposals/*.json` = une proposition | Faux : un fichier est un lot (`doc["proposals"]`, + `source`, `week_ending`/`framed_at`). 296 fichiers, plus de 296 cartes possibles. |
| Une carte = une proposition | Incomplet : une carte est aussi une **idée** déposée (message inbox `idea=<id>`), pas encore cadrée (stage `dropped`). |
| Les étapes se dérivent de proposition + session + événements | Elles sont déjà dérivées par `improvements(msgs, sess)` (`bin/console:1702`) : `framed`, `dropped`, `building`, `landed`, `closed`. Source de vérité unique. |
| Le go passe par un script/endpoint | `POST /api/proposal` écrit un message inbox (`write_inbox`) ; le governor crée ensuite la session `improve-<id>`. Asynchrone. |

## 2. Étapes du board (`steps`)

Dérivées du `stage` de la v1, jamais recalculées différemment (critère de terminé : mêmes nombres par étape).

| `stage` v1 | Sens | Étape v2 (id) |
|---|---|---|
| `dropped` | idée déposée, AIOps la cadre | `framing` (« Cadrage ») |
| `framed` | cadrée, attend le Director | `awaiting-verdict` (« Attente du verdict », `waitCause: "verdict"`) |
| `building`, sans session `running` | Go donné : transmis, en file « pool plein », session échouée/perdue/arrêtée « le maestro reprend », appliquée pas encore dans main | `go-sent` (« Go transmis », `waitCause: "governor"`), § 11 |
| `building`, session `running` | une session `improve-<id>` tourne | `building` (« Construction ») |
| `landed` | atterrie (`landed_at`) | `delivered` (« Livrée ») |
| `closed` | fermée ou expirée | `closed` (« Fermée ») |

**Révisé en A3** : les ids d'étape sont ceux de Debussy, pas des ids propres. La console Nuxt les connaît en dur
(`app/utils/boardModel.ts` `DEFAULT_STACKS`, `cards.ts` `STEP_HINTS`, règle « needs-you » sur `awaiting-verdict`) ; des ids
« à-cadrer » casseraient le regroupement du board. Les libellés de `steps[].label` sont ceux de la passerelle ; la console peut
les surcharger via `labels.ts`. `rejected` et `review`/`landing` n'existent pas dans `steps` : la v1 ne sépare pas « refusée » de
« fermée » (`closed` couvre `close` du Director et l'expiration sans Go), ni revue et atterrissage de la construction.
`StepView.waitCause` est un attribut de l'étape (qui attend), pas le `why` de la carte : le `why` v1 va dans le journal du détail de carte (§ 10).

**Révisé en T2 (2026-10-30)** : la v1 range sous `building` trois états différents ; l'étape `go-sent` est ajoutée (§ 11). Les nombres par étape restent ceux de la v1 : `building` v1 = `go-sent` + `building` v2.

Libellés d'écran dans `console2/app/utils/labels.ts` ; les libellés d'étape viennent du snapshot (`guildery_gateway/steps.py`).

## 3. Champs de `CardView`

| Champ contrat | Source Guildery | Décision |
|---|---|---|
| `task` | `id` de la proposition (`2026-10-08-d21`) | dispo |
| `context` | `"self"` | dispo (constante) |
| `step` | `stage` ci-dessus | dispo |
| `since` | entrée dans l'étape courante : `dropped_at` (framing), `framed_at` (awaiting-verdict), `run.ended_at` ou date du Go (go-sent), `run.started_at` (building), `done_at` (delivered/closed) ; en UTC « Z » (la v1 donne l'heure de Paris) | dispo |
| `title` / `description` | `title` / `problem` | dispo |
| `framing` | `version` = 1 + nombre de réponses `reframe` ; `fields` : trigger (texte de l'idée), problem, evidence, change, expectedEffect, risk, size, files, kind, scope, theme (libellé) ; `status` : building/landed → `validated`, closed+`close` → `rejected`, `reframe` postérieur au cadrage → `adjusting`, sinon `awaiting-verdict` ; `note` = la note du Director (reframe/later/close). Absent pour une idée non cadrée | dispo (A3) |
| `theme` | le **libellé** du thème (la console affiche `card.theme` tel quel, `boardModel.ts`) | dispo |
| `session` / `where` | `run.id` (la dernière session `improve-<id>`) ; `where` = local seulement si elle est `running` | dispo si `run` ; une carte `building` a toujours sa session `running` |
| `pr` | `pr` des instances (`instance_pr`) | partiel : seulement les cartes d'instance |
| `deliveryMs` | du Go (`reply.at`, sinon `run.started_at`) à `done_at`, comme le contrat (« du go à l'atterrissage ») | dispo pour `landed` |
| `rev` | sha1 (16 hex) du dict `improvements()` de la carte, sans `age_h` (jamais l'horloge) | dispo (A3) |
| `blocked` | `go-sent` + `run.status` in failed/lost/stopped → `{kind: delivery, reason, at: run.ended_at}` (seul blocage ; « en file » et « transmis » n'en sont pas) | dispo |
| `testQueue`, `publishPr`, `awaitingMerge`, `unpublished` | aucune | absent (ne pas simuler) |

## 4. Verdicts (J3)

| Debussy | Guildery (`answer`) | Note |
|---|---|---|
| `validate` | `go` | refusé si `NO_IMPROVE` existe |
| `adjust` | `reframe` | note obligatoire des deux côtés |
| `reject` | `close` | — |
| (aucun) | `later` | décidé : `unsupported` |

Refus faits par appel, pas par copie : la v1 (`act("/api/proposal", …)`) refuse carte inconnue, `dropped` hors `close`, `landed`/`closed`, `NO_IMPROVE` pour go et reframe, note vide pour reframe. La passerelle traduit ses `ValueError` en reçu : carte inconnue, note requise, réponse inconnue -> `invalid` (400, `field` task/note/verdict) ; tout autre refus de la v1 -> `conflict` (409), message de la v1 repris tel quel.

**Décidé en J3 (2026-10-29), déviation à valider par le Director : appel EN PROCESSUS, pas HTTP.** Le Director avait demandé d'appeler `POST /api/proposal` de la v1 (:8905). Elle écoute sur 0.0.0.0 : `authorized()` n'admet l'absence de login que pour 127.0.0.1 *et* `BIND == 127.0.0.1`, donc un cookie de session est exigé même en loopback ; tout POST exige en plus un Host admis, `Origin == SCHEME://Host` et `X-Guildery: 1`, et la v1 peut être en https (CA locale). La passerelle appelle donc la MÊME fonction `act()` du module déjà chargé (`v1.load()`, chemins sur `GUILDERY_STATE_HOME`) : une seule règle, la v1, sans login ni Origin, et sans que la v1 ait à tourner. Ce que cela change : le go est écrit par le processus de la passerelle (même fichier `bridge/inbox/<stamp>-director.md`, mêmes méta que la v1).

Ajouts propres à la passerelle (hors règle v1) : (1) garde « déjà tranchée » : go/reframe sur une carte déjà `building` -> `conflict` (la v1 l'accepte et dupliquerait le message au governor : double clic, onglet périmé) ; `close` reste possible ; (2) id de plus de 40 caractères -> carte inconnue (la v1 tronque l'id à 40) ; (3) un verdict à la fois (verrou) ; (4) les limites de § 8 (taille, Origin, Host, Content-Type).

Hors périmètre, `unsupported` (501) : toute autre `kind` (close, problem, answer, retry…), et le verdict `later` (absent du contrat).

`Snapshot.capabilities = ["verdict"]` décrit la passerelle, pas le client : le snapshot est partagé (cache de la passerelle, flux unique du hub Nuxt pour tous les onglets) et ne sait pas qui le lit. Un client refusé voit donc les boutons et reçoit le refus à la commande (toast « Verdict non pris en compte » avec le message). L'UI (`CardVerdict`) n'offre Go/Ajuster/Rejeter que si `capabilities` contient `verdict` (sinon une phrase, `L.card.verdict.noVerdict`) ; le Go de l'Accueil l'avait déjà.

## 5. `unavailable` (tout ce qui n'est pas dans les 4 écrans)

home, control, conversations, réglages, chat dock, incidents, consommation, agents-switch, host détaillé : masqués via `unavailable`, pas simulés. Servis depuis T1/T3 : `sessions` (retiré de `unavailable`) et `Snapshot.quota`. `features` reste vide (rien de ce que la passerelle sert n'est né après `Snapshot.features`). À confirmer champ par champ contre `contract/features.ts` en J1.

## 6. Décisions du Director (2026-10-29)

- **Passerelle** : Python 3.14, FastAPI + uvicorn (`--reload` en développement), projet `uv` dans `console2/gateway/` ; `bin/gateway` est le lanceur. Hôte 127.0.0.1, port 8910.
- **Contrat** : la référence reste le TypeScript de Debussy (vendu en `console2/contract/`). Les modèles Pydantic l'implémentent, ils ne le définissent pas ; la conformité se prouve par le test de contrat de Debussy rejoué contre la passerelle.
- **Tests** : `tests/gateway*` reste du `unittest` sous `python3` 3.12 (hermétique), qui lance `uv run pytest` en sous-processus ; `bin/test` et `bin/land` ne changent pas.
- **Go (J3)** : `POST /api/proposal` de la v1 (:8905) demandé ; réalisé par l'appel en processus de `act()` (§ 4 : déviation, à valider). `later` → `unsupported`.
- **Découpage** : deux pistes parallèles. A = passerelle (lit `GUILDERY_STATE_HOME`, `/api/state`, `/api/host`, puis stream/card/sessions). B = copie de la console Nuxt en mock sur :3100 (nécessite `pnpm`). Jonction : B branchée sur A.

## 7. Points ouverts

- ~~Réutiliser `improvements()`~~ : **résolu en A2** (§ 8). Import propre sous Python 3.14.
- `uv` 0.9.21 et Python 3.14.2 présents ; `fastapi` vient du projet `uv` (`console2/gateway/uv.lock`).
- Sessions (`/api/sessions`, `/api/session/:id`) et détail de carte (`/api/card/:id`) : servis (T1), § 10.
- `pnpm` absent de la machine ; Node 24.22 présent.
- **`brand`** : non produit. Sans lui la console garde le nom et l'icône de Debussy ; un `BrandView` `{name, icon}` demande une icône servie (décision B / Director).
- **`agents`** : produit, d'après `operating/PAUSE` (`suspended` depuis son mtime). `agents-switch` reste dans `unavailable` (le commutateur est une commande : J3 au mieux). Si la console affiche l'état seulement d'après `agents`, il sera juste ; à confirmer côté B.
- **`incidents`** : `[]` (champ requis). Guildery n'a pas les incidents de Debussy (`framing-iterations`, `slow-delivery`…) ; aucune règle n'est inventée. `stats`, `settings`, `versions` (vide) : non produits. `quota` : produit depuis T3 (§ 9).
- **`capabilities`** : `[]` (lecture seule) jusqu'à J3 (`verdict`).
- **`rev`** : retenu, comme Debussy (`snapshot.ts`) : au démarrage de la passerelle, l'heure en ms (pour qu'un redémarrage ne repasse jamais sous la rev que le hub de la console a vue : `hub.ts` ignore `rev <=` dernière), puis +1 exactement quand le contenu du snapshot change (empreinte sha1 du snapshot sans `at`). Rien n'est persisté.
- **Perf** : `improvements()` coûte ~1,2 s à chaud (5 600 messages, 7 300 sessions) ; le snapshot est mis en cache 2 s (`Source.ttl`).

## 8. A2 — import de `bin/console` (résultat) et circuit du go

### Import : propre, réutilisé tel quel

`guildery_gateway/v1.py` charge `bin/console` par `SourceFileLoader`, sous Python 3.14.2, sans lancer le serveur (`main()` ne tourne pas : `__name__` ≠ `"__main__"`).
Mesures : import en 0,1-0,3 s ; `pty`, `termios`, `ssl`, `fcntl` s'importent sans avertissement.

- **Chemins fixés au chargement** : `HOME = Path(__file__).resolve().parent.parent` (l. 112), puis ~60 globales dérivées (`RUNTIME`, `LOG`, `INBOX`, `SESSIONS`, `THEMES`, `MODULES`, `IMPROVE_QUEUE`, `PAUSE`…) et `C = conf(...)` : un sous-processus `bash` qui source `$HOME/guildery.conf`.
- **Redirection** : après le chargement, `v1._rebase` remplace toute globale `Path` sous l'ancien `HOME` (hors `bin/`) par son équivalent sous `GUILDERY_STATE_HOME`, dans `bin/console` et dans les modules de `bin/lib` déjà importés (`asks`, `factory`, `release_steps`, `ux`, `host`, `auto_scope`, `remote`, `roster`…) ; `HOME` aussi, et `WF` (workflows) est relu. Même principe que `tests/support.py tmp_home` (qui liste les globales à la main : ici un balayage). Contrôle : plus aucune globale `Path` du module sous l'arbre du code.
- **Aucune écriture dans l'état** (strace `openat/mkdir/rename/unlink` pendant `load()` + `improvements()` contre le vrai état) : seules écritures, le `mkdir -p` idempotent des caches de `guildery.conf` (`$GUILDERY_CACHE/{tmp,uv,…}`, hors état) et le verrou de `uv` dans `/tmp`. `PYTHONDONTWRITEBYTECODE=1` (bin/gateway) évite les `__pycache__` de `bin/lib`.
- **Pièges** : (1) `conf()` source le `guildery.conf` de l'arbre du code avec `GUILDERY_HOME` de l'environnement : `v1.load()` pose donc `GUILDERY_HOME=<état>` avant le chargement (sinon `INSTANCE_DIR`, budget, workers viendraient du worktree vide). (2) `landed_at` appelle `git -C HOME log` pour les cartes d'avant le 2026-10-03 : lecture seule, sur l'état. (3) Caches module (`_LANDED`, `_LAND_OK`) : conservés d'un appel à l'autre, c'est voulu. (4) Les effets de bord d'écriture (`write_inbox`, `save_settings`…) existent dans le module ; depuis J3 la passerelle n'en appelle qu'un, `act("/api/proposal")` (voir ci-dessous).
- **Contrôle de parité avec la v1** : la passerelle appelle la même fonction (`improvements(messages(), sessions())`) sur le même état, donc les mêmes cartes. Vérifié contre le vrai état (2026-10-29) : 301 cartes, `landed` 276, `framed` 14, `closed` 9, `dropped` 1, `building` 1 ; le snapshot en tire `delivered` 276, `awaiting-verdict` 14, `closed` 9, `framing` 1, `building` 1. La v1 vivante (https :8905) exige un login : pas de comparaison par HTTP.

### Circuit du go (pour J3)

1. `POST /api/proposal {id, answer, note?}` (`bin/console` l. 6682) revalide : carte connue (`improvements()`), réponse ∈ go/later/reframe/close, `NO_IMPROVE` bloque go et reframe, note obligatoire pour reframe, `dropped` n'accepte que close, `landed`/`closed` refusent tout.
2. `write_inbox(meta, body)` (l. 6508) écrit **`bridge/inbox/<UTC stamp>-director.md`** (frontmatter `from: director`, `via: console`, `to: governor` — `to: ops` pour reframe —, `proposal: <id>`, `answer: <go|…>`, `thread: proposal-<id>`, `channel: console`, `message_id`, `at`), via un `.part` caché puis `os.replace` (le tick ne lit que `*.md`). Puis `wake()` lance `guildery-tick.service` en détaché.
3. `bin/tick` (étape 2) route chaque `bridge/inbox/*.md` vers la boîte de son agent : `bridge/inbox/to-governor/` ; puis le fichier passe en `processed/` une fois traité.
4. Le **governor** (une session LLM, `operating/prompts/governor.md` § *Improvements*, l. ~861) lit le message : sur `answer: go` il lance `bin/guildery spawn improve-<id>` (refusé si `operating/NO_IMPROVE`, mis dans `runtime/improve-queue/<id>` si le pool est plein, `IMPROVE_MAX`/`POOL_MAX` de `guildery.conf`), qui crée la session `improve-<id>` dans `runtime/sessions/`. Le go est donc **asynchrone** : la v1 le voit comme `building` « Go en attente du maestro » (message pas encore `handled`) puis « Go transmis », puis la session.
5. **J3 : ce que fait la passerelle** (`guildery_gateway/commands.py`). Elle n'écrit pas elle-même dans `bridge/inbox/` : elle appelle `act("/api/proposal", {id, answer, note})` en processus (déviation de « appeler l'endpoint », § 4). Le reçu `Receipt.rev` est la rev du snapshot recalculé juste après l'écriture (`Source.fresh()`), qui contient la carte passée à `building` « Go en attente du maestro ».

### Effets de bord de `act("/api/proposal")` (lus dans `bin/console`, vérifiés par test)

- `improvements(messages(), sessions())` : lecture seule (même appel que le snapshot).
- `write_inbox` : `INBOX.mkdir`, puis UN fichier `bridge/inbox/<stamp>-director.md` (`.part` caché puis `os.replace`). Rien d'autre n'est écrit (pas de journal, pas d'événement).
- `wake()` : `Popen(HOME/bin/lib/svc start guildery-tick.service)`, détaché, erreurs avalées. Sur l'état vivant, un go démarre donc le service du tick comme le ferait la v1 (le tick lit `operating/PAUSE`/`NO_IMPROVE` lui-même) ; sur un état factice, `bin/lib/svc` n'existe pas : `OSError` ignorée, rien ne part. Les tests remplacent `wake` par un compteur.
- `STATE.bump()` : met un drapeau et réveille les flux de la v1 de CE processus (aucun, la passerelle ne les lance pas). Pas de thread créé, pas de notification (Discord, etc.) : le governor répond plus tard, de son côté.
- Les fils de `main()` (watcher, `Remote.tick`, observe) ne tournent pas dans la passerelle : rien ne persiste `runtime/remote.json`.

### Contrôle d'accès

Demande du Director : s'assurer que le client est sur une machine autorisée. Fonctions de la v1 réutilisées, aucune règle copiée.

- **IP du client réel.** La console Nuxt est un intermédiaire : la passerelle voit toujours 127.0.0.1. Le serveur Nuxt (`server/api/command.post.ts`) envoie l'adresse du socket du navigateur dans `X-Guildery-Client-Ip` (jamais un en-tête du navigateur). La passerelle ne croit l'en-tête que si son pair direct est loopback ; ailleurs il est ignoré (le pair est le client). Un en-tête illisible venu d'un pair loopback : 403.
- **Décision** : `client(ip)` de la v1 (loopback ou `LAN_NET` -> local ; un appareil de `REMOTE_DEVICES` est toujours distant) puis, pour un client distant, `devices()` (REMOTE_DEVICES + `operating/remote-devices.json`) et `REMOTE.allowed()` (`operating/REMOTE_ON`). Sinon 403, corps `{ok:false, error:{code:"conflict", message}}` (le contrat n'a pas de code « interdit » ; la console Nuxt le retransmet en 409).
- **Pourquoi `allowed()` et non `admit()`** (celui de `remote_ok()`) : `admit()` compte l'usage de l'appareil, remplit `refused`/`recent` et écrit un événement `remote.refused` dans `memory/log/events/` ; un refus d'accès ne doit rien écrire. `allowed()` rend la même décision sans effet.
- **Protection des POST** : écoute 127.0.0.1 seulement (`bin/gateway`) ; corps > 4 Ko -> 413 sans lire la suite ; `Content-Type: application/json` obligatoire (415) ; toute requête avec `Origin` -> 403 (un navigateur en envoie toujours, la console Nuxt jamais) ; `Host` hors 127.0.0.1/localhost/[::1] -> 403 (DNS rebinding).
- **Limite** : la console Nuxt elle-même (:3100, 0.0.0.0) n'a aucun login ; elle sert la lecture à toute machine qui l'atteint. Seul le verdict est contrôlé, par l'IP.

## 9. T3 — quota et compte connecté (`Snapshot.quota`)

Lecture de caches seulement ; aucune actualisation, aucun login/logout (`guildery_gateway/quota.py`).

| Champ `QuotaView` | Source | Règle |
|---|---|---|
| `fiveHour`, `sevenDay` : `percent`, `resetsAt` | `quota()` de la v1 = `runtime/usage.json` (écrit par `bin/usage`) : `utilization`, `resets_at` | une fenêtre dont `resets_at` est passé n'est pas montrée (la mesure est d'avant la réinitialisation ; `bin/usage` la tient de même pour périmée) ; sans `resets_at`, elle n'a pas commencé : absente |
| `probedAt` | `fetched_at` du cache | |
| `error` | quand le cache manque (« aucune mesure du quota en cache ») ou qu'une fenêtre est périmée | |
| `limit` | `locked_reason` d'une fenêtre, s'il est renseigné | `resetsAt` = celui de la fenêtre |
| `account` | `claude auth status --json` (via `conn_run` de la v1, cache 60 s) : `loggedIn`, `subscriptionType`, `orgName`, `email` | seuls ces 4 champs sont gardés ; `known: false` + `reason` (sans sortie du CLI) si le CLI échoue |
| `mismatch` | aucune source (la v1 n'a pas de « compte attendu ») | jamais produit |

- **Pas de `bin/usage`** : même sans `refresh`, `bin/usage` refait la mesure au réseau (jeton OAuth) quand son cache a plus de `USAGE_TTL_S` (300 s). La passerelle lit le fichier que la v1 lit (`quota()`), c'est tout. Conséquence : la mesure n'est fraîche que si un autre processus (le tick, la console v1) lance `bin/usage`.
- **Masquage** : le snapshot est partagé et la console Nuxt n'a aucun login (LAN). L'email part masqué (`j***@gmail.com`) ; le nom d'organisation de Claude Code est souvent `<email>'s Organization`, il passe par le même masque. L'interrupteur est `SHOW_EMAIL` (`quota.py`, variable d'environnement `GATEWAY_SHOW_EMAIL=1`). `orgId`, méthode d'authentification, répertoire de config : jamais lus. Aucun jeton ni URL de login ne passe (test).
- **Aucune quota si ni mesure ni compte** : `quota` est absent, la page Ressources › Quota dit « Le cœur ne mesure pas encore le quota ».
- **Console** (`console2/app`, minimal) : la pastille de l'en-tête montre 5 h / 7 j ; le panneau montre compte (email masqué), organisation · abonnement, reste avant réinitialisation. « Sonder maintenant » (commande `quota-refresh`, non servie) n'est proposé que si le cœur l'annonce. La mention « Compte attendu » (coche) n'est plus affichée sur un vrai cœur : elle affirmait une vérification que Guildery ne fait pas ; seul un `mismatch` s'affiche. La page `/instance/quota` n'utilise que `Snapshot.quota` (pas `consumption`) : titre « Quota » (« Quota et consommation » seulement si `consumption` est servie, ce qu'elle n'est pas).
- **Historique** (`consumption`/`quota-history`) : non servi, non simulé.

## 10. T1 — sessions et détail de carte

**Sessions** (`sessions.py`) : seules les sessions `improve-<id>` (`runtime/sessions/*.json` via `sessions()` de la v1) sont exposées, rôle `build`, `task` = id de la proposition, `profile` `improve`, `where` `local`, `context` `self`, `stepAtStart` `building`. États : `done` → done, `running` → running, `failed|lost|stopped` → failed (`error` = « session échouée|perdue|arrêtée »). Un autre statut n'est pas listé. Governor, `dept-*`, analyses : hors liste, non simulés. Liste : 50 au plus, récentes d'abord, **toutes les sessions en cours toujours incluses** ; `/api/session/:id` répond pour toute session `improve-*`, même hors liste. `usage` absent : le contrat exige des jetons que Guildery ne journalise pas ; le coût (`cost_usd`) et les tours sont dans l'événement `usage` du détail. `sessionsRunning` = sessions `improve-*` en cours = les `running` de la liste ; `sessionsWhere` = `{local: n, cloud: 0}`. `/api/host` compte, lui, TOUTES les sessions en cours (le pool de la machine) : les deux chiffres peuvent différer, ils ne parlent pas de la même chose.

**Détail de carte** (`detail.py`) : `task`, `rev` (celui de `CardView`), `at`, `description`, `deliveryMs` (carte livrée), `steps` (passages datés : entrée/sortie tirées des instants de `improvements()` et des sessions ; un passage n'est ouvert que pour l'étape courante), `journal` (faits datés : idée déposée, cadrage rédigé, verdict, sessions démarrées/terminées, atterrissage, et le `why` de la v1 pour `go-sent`/`building`), `sessions.nodes` (une par session de la carte, `edges: []`). `framed_at` est la date du fichier de cadrage : un Go ou une fermeture plus ancien la contredit, elle n'est alors ni passage ni entrée de journal. Hors détail, non simulé : usage, diff, métriques, questions, pistes, commentaires, fil, preuves, post-mortem, livraison, file de tests (leurs `card-*` restent dans `unavailable`).

## 11. T2 — étape « Go transmis » (`go-sent`)

La v1 (`improvements()`, champ `why`) range sous `stage: building` : (a) une session `running` (« application en cours depuis… ») ; (b) « Go en file : pool plein » (`runtime/improve-queue/<id>`) ; (c) « Go transmis : le maestro la fait appliquer » / « Go en attente du maestro » (Go sans session, message traité ou non) ; (d) session échouée/perdue/arrêtée « le maestro reprend » ; (e) session `done` pas encore dans main « le maestro vérifie ». Le board v2 : `building` = (a) seulement ; `go-sent` = (b) à (e). **Correspondance des nombres : `building` v1 = `go-sent` + `building` v2** (test). L'id `go-sent` est inconnu de la console Nuxt : sans ajout, `stacksOf` le mettrait dans une colonne à lui après « Fermée », sans teinte (`--st-go-sent` absent) ; ajouts minimaux dans `console2/app` : `DEFAULT_STACKS` (empilé sous `building`, test), `STEP_HINTS`/`stepLabel`, teinte dans `skins.css`, onglet par défaut. Pas de règle `needs-you`/`live` à toucher : `activityOf` met une carte non terminée sans session à « idle ». `waitCause: "governor"` (chaîne libre, la console ne la lit pas). Garde de `commands.py` (carte « déjà tranchée ») : go/reframe refusés sur `go-sent` et `building`, `close` reste possible.
