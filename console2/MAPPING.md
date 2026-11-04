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
| `building`, sans session `running` | Go donné : transmis, en file « pool plein », session échouée/perdue/arrêtée « le maestro reprend », appliquée sans branche prête | `go-sent` (« Go transmis », `waitCause: "governor"`), § 11 |
| `building`, session `running` | une session `improve-<id>` tourne | `building` (« Construction ») |
| `validate` | carte ux, session finie, attend le Valider/Refuser du Director sur son avant/après | `validation` (« À valider », `waitCause: "verdict"`) |
| `building`, session `done`, branche prête | la branche `improve-<id>` est en avance sur main et attend `bin/land` (prête, en file, en cours, `land.hold`, refusée) | `landing` (« En atterrissage »), § 11 (2026-11-03-d13) |
| `landed` | atterrie (`landed_at`) | `delivered` (« Livrée ») |
| `closed` | fermée ou expirée | `closed` (« Fermée ») |

**Révisé en A3** : les ids d'étape sont ceux de Debussy, pas des ids propres. La console Nuxt les connaît en dur
(`app/utils/boardModel.ts` `DEFAULT_STACKS`, `cards.ts` `STEP_HINTS`, règle « needs-you » sur `awaiting-verdict`) ; des ids
« à-cadrer » casseraient le regroupement du board. Les libellés de `steps[].label` sont ceux de la passerelle ; la console peut
les surcharger via `labels.ts`. `rejected` et `review`/`landing` n'existent pas dans `steps` : la v1 ne sépare pas « refusée » de
« fermée » (`closed` couvre `close` du Director et l'expiration sans Go), ni revue et atterrissage de la construction.
`StepView.waitCause` est un attribut de l'étape (qui attend), pas le `why` de la carte : le `why` v1 va dans le journal du détail de carte (§ 10).

**Révisé en T2 (2026-10-30)** : la v1 range sous `building` trois états différents ; l'étape `go-sent` est ajoutée (§ 11). Les nombres par étape restent ceux de la v1 : `building` v1 = `go-sent` + `building` v2.

**Révisé le 2026-11-03 (proposition d13)** : self a son étape `landing` (« En atterrissage »), après `validation` ; `building` v1 = `go-sent` + `building` + `landing` v2 (une carte self ; `landing` d'un contexte de production reste sa PR ouverte vers la base). Un contexte qui déclare `landing` (Tempo, « PR vers staging ») garde l'id ; `merge_steps` garde le libellé de self, comme pour `delivered`. Le board self range ses colonnes avec `SELF_STACKS` (`boardModel.ts` `stacksFor`) : `[framing, awaiting-verdict] | [go-sent, building, review] | [validation, landing, delivered, closed, rejected]` ; « À valider » ouvre la 3e colonne avec la mise en avant de « Attente du verdict » (`BoardColumn.vue`, `VERDICT_STEPS`, même compteur « à toi »). Les boards de production gardent `DEFAULT_STACKS`.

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

Hors périmètre, `unsupported` (501) : toute autre `kind` (clarify, message… ; `retry` et `answer` servis depuis, §§ 14b, 14c), et le verdict `later` (absent du contrat). Depuis le 2026-10-30 la passerelle sert aussi `close` et `problem` (§ 14) ; `retry` n'est PAS servi, et pourquoi y est dit.

`Snapshot.capabilities = ["verdict", "close", "problem"]` (depuis § 14 ; `commands.SERVED`) décrit la passerelle, pas le client : le snapshot est partagé (cache de la passerelle, flux unique du hub Nuxt pour tous les onglets) et ne sait pas qui le lit. Un client refusé voit donc les boutons et reçoit le refus à la commande (toast « Verdict non pris en compte » avec le message). L'UI (`CardVerdict`) n'offre Go/Ajuster/Rejeter que si `capabilities` contient `verdict` (sinon une phrase, `L.card.verdict.noVerdict`) ; le Go de l'Accueil l'avait déjà.

## 5. `unavailable` (tout ce qui n'est pas dans les 4 écrans)

home, control, conversations, réglages, chat dock, incidents, agents-switch, host détaillé : masqués via `unavailable`, pas simulés. Servis depuis T1/T3 : `sessions` (retiré de `unavailable`) et `Snapshot.quota` ; depuis 2026-10-31-d2 : `consumption` (§ 21). `features` nomme ce qui est né après `Snapshot.features` et servi : `releases` (§ 20, si le cache GitHub se lit) et `settings-read` (§ 24). À confirmer champ par champ contre `contract/features.ts` en J1.

## 6. Décisions du Director (2026-10-29)

- **Passerelle** : Python 3.14, FastAPI + uvicorn (`--reload` en développement), projet `uv` dans `console2/gateway/` ; `bin/gateway` est le lanceur. Hôte 127.0.0.1, port 8910.
- **Contrat** : la référence reste le TypeScript de Debussy (vendu en `console2/contract/`). Les modèles Pydantic l'implémentent, ils ne le définissent pas ; la conformité se prouve par le test de contrat de Debussy rejoué contre la passerelle.
- **Tests** : `tests/gateway*` reste du `unittest` sous `python3` 3.12 (hermétique), qui lance `uv run pytest` en sous-processus ; `bin/test` et `bin/land` ne changent pas.
- **Go (J3)** : `POST /api/proposal` de la v1 (:8905) demandé ; réalisé par l'appel en processus de `act()` (§ 4 : déviation, à valider). `later` → `unsupported`.
- **Découpage** : deux pistes parallèles. A = passerelle (lit `GUILDERY_STATE_HOME`, `/api/state`, `/api/host`, puis stream/card/sessions). B = copie de la console Nuxt en mock sur :3150 (nécessite `pnpm`). Jonction : B branchée sur A.

## 7. Points ouverts

- ~~Réutiliser `improvements()`~~ : **résolu en A2** (§ 8). Import propre sous Python 3.14.
- `uv` 0.9.21 et Python 3.14.2 présents ; `fastapi` vient du projet `uv` (`console2/gateway/uv.lock`).
- Sessions (`/api/sessions`, `/api/session/:id`) et détail de carte (`/api/card/:id`) : servis (T1), § 10.
- `pnpm` absent de la machine ; Node 24.22 présent.
- **`brand`** : servi (2026-10-31-d1). `name` = `INSTANCE_NAME` de la v1 (guildery.conf, surchargé par instance.conf) ; `icon` = `/api/brand/icon` quand le logo de la v1 (`image("logo")` : celui de `CONSOLE_IMAGERY`, sinon `bridge/console/logo.png`) se lit et est un PNG, sinon `/debussy.svg`. `GET /api/brand/icon` sert ce logo (`image/png`), 404 sans lui. La console (`utils/brand.ts` `brandNameOf`) affiche ce nom dans la barre latérale, l'Accueil, la page Instance, le sous-titre du board et les titres d'onglet ; sans `brand` (démo, cœur muet), « Debussy ».
- **`agents`** : produit, d'après `operating/PAUSE` (`suspended` depuis son mtime). `agents-switch` reste dans `unavailable` (le commutateur est une commande : J3 au mieux). Si la console affiche l'état seulement d'après `agents`, il sera juste ; à confirmer côté B.
- **`incidents`** : `[]` (champ requis). Guildery n'a pas les incidents de Debussy (`framing-iterations`, `slow-delivery`…) ; aucune règle n'est inventée. `versions` (vide), `Snapshot.settings` (les leviers) et `settingsState` : non produits. Les Réglages en lecture (`settings-read`, `GET /api/settings` et `/api/settings/schema`) : servis depuis 2026-10-31-d5 (§ 24). `stats` : § 13. `quota` : produit depuis T3 (§ 9).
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
- Les fils de `main()` (watcher, `Remote.flush`, observe) ne tournent pas dans la passerelle (sauf `GATEWAY_LOOPS=auto`, § 17b) : rien ne persiste alors `runtime/remote.json`.

### Contrôle d'accès

Demande du Director : s'assurer que le client est sur une machine autorisée. Fonctions de la v1 réutilisées, aucune règle copiée.

- **IP du client réel.** La console Nuxt est un intermédiaire : la passerelle voit toujours 127.0.0.1. Le serveur Nuxt (`server/api/command.post.ts`) envoie l'adresse du socket du navigateur dans `X-Guildery-Client-Ip` (jamais un en-tête du navigateur). La passerelle ne croit l'en-tête que si son pair direct est loopback ; ailleurs il est ignoré (le pair est le client). Un en-tête illisible venu d'un pair loopback : 403.
- **Décision** : `client(ip)` de la v1 (loopback ou `LAN_NET` -> local ; un appareil de `REMOTE_DEVICES` est toujours distant) puis, pour un client distant, `devices()` (REMOTE_DEVICES + `operating/remote-devices.json`) et `REMOTE.allowed()` (hors coupure `operating/REMOTE_HOLD`). Sinon 403, corps `{ok:false, error:{code:"conflict", message}}` (le contrat n'a pas de code « interdit » ; la console Nuxt le retransmet en 409).
- **Pourquoi `allowed()` et non `admit()`** (celui de `remote_ok()`) : `admit()` compte l'usage de l'appareil, remplit `refused`/`recent` et écrit un événement `remote.refused` dans `memory/log/events/` ; un refus d'accès ne doit rien écrire. `allowed()` rend la même décision sans effet.
- **Protection des POST** : écoute 127.0.0.1 seulement (`bin/gateway`) ; corps > 4 Ko -> 413 sans lire la suite ; `Content-Type: application/json` obligatoire (415) ; toute requête avec `Origin` -> 403 (un navigateur en envoie toujours, la console Nuxt jamais) ; `Host` hors 127.0.0.1/localhost/[::1] -> 403 (DNS rebinding).
- **Limite** : la console Nuxt elle-même (:3150, 0.0.0.0) n'a aucun login ; elle sert la lecture à toute machine qui l'atteint. Seul le verdict est contrôlé, par l'IP.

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
- **Console** (`console2/app`, minimal) : la pastille de l'en-tête montre 5 h / 7 j ; le panneau montre compte (email masqué), organisation · abonnement, reste avant réinitialisation. « Sonder maintenant » (commande `quota-refresh`, non servie) n'est proposé que si le cœur l'annonce. La mention « Compte attendu » (coche) n'est plus affichée sur un vrai cœur : elle affirmait une vérification que Guildery ne fait pas ; seul un `mismatch` s'affiche. La page `/instance/quota` n'utilise que `Snapshot.quota` (pas `consumption`) : titre « Quota et consommation », puisque `consumption` est servie (§ 21).
- **Historique** : `consumption` servie (§ 21) ; `quota-history` non servi, non simulé.

## 10. T1 — sessions et détail de carte

**Sessions** (`sessions.py`) : seules les sessions `improve-<id>` (`runtime/sessions/*.json` via `sessions()` de la v1) sont exposées, rôle `build`, `task` = id de la proposition, `profile` `improve`, `where` `local`, `context` `self`, `stepAtStart` `building`. États : `done` → done, `running` → running, `failed|lost|stopped` → failed (`error` = « session échouée|perdue|arrêtée »). Un autre statut n'est pas listé. Governor, `dept-*`, analyses : hors liste, non simulés. Liste : 50 au plus, récentes d'abord, **toutes les sessions en cours toujours incluses** ; `/api/session/:id` répond pour toute session `improve-*`, même hors liste. `usage` (`UsageView`) : le `.usage` que `bin/guildery _finish` écrit dans la fiche depuis 2026-10-31-d13 (jetons `in/out/cacheRead/cacheWrite`, `costUsd` = `cost_usd`, `turns`, `models`), relu dans la fiche par `sessions.usage_of` (`sessions()` de la v1 ne le garde pas), une session finie seulement ; absent pour une session d'avant ou une fiche illisible, jamais des jetons à zéro. Le coût (`cost_usd`) et les tours restent dans l'événement `usage` du détail. `sessionsRunning` = sessions `improve-*` en cours = les `running` de la liste ; `sessionsWhere` = `{local: n, cloud: 0}`. `/api/host` compte, lui, TOUTES les sessions en cours (le pool de la machine) : les deux chiffres peuvent différer, ils ne parlent pas de la même chose.

**Fil d'une session** (`GET /api/session/:id/thread`, 2026-10-31-d15, écart local n° 2 du contrat : `SessionThreadView`, `ConsoleGateway.sessionThread`) : `{live, steps[{at?, kind, text}]}`, seulement pour une session exposée (même recherche que `/api/session/:id` dans `exposed()` : un id inconnu, une session qui n'est pas `improve-*` ou d'un statut non listé → 404, avant toute lecture de transcript). Source : ce que lit `/api/session?id=` de la v1 (bin/console), `factory.transcript(id)` (un id qui n'est pas un UUID → aucun transcript ; l'enregistrement omp nomme son fichier, sinon `~/.claude/projects` et `~/.omp/agent/sessions`, lus en place) puis `factory.events(limit=200, tail_bytes=8 000 000)` : les 200 dernières étapes des 8 derniers Mo, `kind` = `prompt|say|tool|result|error`, texte coupé par `_one_line` (400 caractères pour `prompt`/`say`, 160 pour l'argument d'un `tool` et pour un `result`/`error`). `at` en ISO UTC, absent quand la ligne n'a pas d'instant. `live` = la session tourne. Exposée mais sans transcript : `steps: []`. Cache (`sessions.thread_steps`) : 16 transcripts au plus, clé = chemin, relu seulement quand (taille, mtime) change. La console (`useSessionThread`) le lit à l'ouverture de la page, puis toutes les 5 s tant que `live` et l'onglet visible ; la lecture qui le trouve fini est la dernière. Lecture seule : écrire à la session, la mettre en pause ou l'arrêter n'est pas servi.

**Détail de carte** (`detail.py`) : `task`, `rev` (celui de `CardView`), `at`, `description`, `deliveryMs` (carte livrée), `steps` (passages datés : entrée/sortie tirées des instants de `improvements()` et des sessions ; un passage n'est ouvert que pour l'étape courante), `journal` (faits datés : idée déposée, cadrage rédigé, verdict, sessions démarrées/terminées, atterrissage, et le `why` de la v1 pour `go-sent`/`building`), `sessions.nodes` (une par session de la carte, `edges: []`, chacune avec l'`usage` de sa session s'il existe). `framed_at` est la date du fichier de cadrage : un Go ou une fermeture plus ancien la contredit, elle n'est alors ni passage ni entrée de journal. Hors détail, non simulé : questions, pistes, commentaires, écrans, file de tests (leurs `card-*` restent dans `unavailable`). **Depuis le § 12** (2026-10-30) le détail sert aussi `delivery`, `diff`, `thread`, `metrics`, `postmortem` ; **depuis 2026-10-31-d13** `usage` = `{total, bySession}` (`card-usage` servi) dès qu'une session de la carte a un `usage` : `bySession` par `SessionNodeView.id`, `total` leur somme (modèles fusionnés, `turns` des seules sessions qui en ont), et `steps[].usage` la somme des sessions de l'étape (toutes sur `building` : la console fait les totaux de la fiche, en-tête et bande d'étapes, à partir des étapes). Une carte dont aucune session n'en a (toutes finies avant) n'a pas d'`usage` : son coût reste au journal et aux métriques.

## 11. T2 — étape « Go transmis » (`go-sent`)

La v1 (`improvements()`, champ `why`) range sous `stage: building` : (a) une session `running` (« application en cours depuis… ») ; (b) « Go en file : pool plein » (`runtime/improve-queue/<id>`) ; (c) « Go transmis : le maestro la fait appliquer » / « Go en attente du maestro » (Go sans session, message traité ou non) ; (d) session échouée/perdue/arrêtée « le maestro reprend » ; (e) session `done` pas encore dans main « le maestro vérifie ». Le board v2 : `building` = (a) seulement ; `go-sent` = (b) à (e). **Correspondance des nombres : `building` v1 = `go-sent` + `building` v2** (test). **Depuis 2026-11-03-d13**, (e) se partage : une carte self dont la branche `improve-<id>` a des commits en avance sur main (`git rev-list --count main..improve-<id>`, lu comme `bin/tick` 2c, 2 s de cache) et qui a passé les portes du tick (ni refusée à « À valider » depuis la fin de sa session, ni en file de Go, ni en attente de sa note de preuve `bridge/review/improve-<id>.md` quand son cadrage demande une preuve ou qu'elle est ux) est `landing` (« En atterrissage ») : prête, `land.hold`, refusée par `bin/land` (le `blocked` le dit), la branche ne bouge pas, donc pas d'oscillation ; un marqueur `runtime/landing/<slug>` (bin/land en file ou en cours) la garde `landing` même quand main a rattrapé la branche avant `land.ok`. Seule une branche absente ou au niveau de main reste `go-sent` « le maestro vérifie ». `building` v1 = `go-sent` + `building` + `landing` v2. Le détail (`detail.py`) a l'étape `landing` dans son flux : passage ouvert depuis la fin de la session, atterrissages refusés et `why` v1 rangés sous elle (`steps.ready_to_land`, `tests/test_steps.py`). L'id `go-sent` est inconnu de la console Nuxt : sans ajout, `stacksOf` le mettrait dans une colonne à lui après « Fermée », sans teinte (`--st-go-sent` absent) ; ajouts minimaux dans `console2/app` : `DEFAULT_STACKS` (empilé sous `building`, test), `STEP_HINTS`/`stepLabel`, teinte dans `skins.css`, onglet par défaut. Pas de règle `needs-you`/`live` à toucher : `activityOf` met une carte non terminée sans session à « idle ». `waitCause: "governor"` (chaîne libre, la console ne la lit pas). Garde de `commands.py` (carte « déjà tranchée ») : go/reframe refusés sur `go-sent` et `building`, `close` reste possible.

## 12. Parité board (analyse du 2026-10-30, avant tout code)

Référence : la console de Debussy (`proto/console`, base vendue 791c1b0 ; son mock `server/gateway/mock-gateway.ts` sert tout ce que l'UI sait montrer). La console de Guildery EST cette console : la parité est donc d'abord une affaire de **données servies** (la fiche n'affiche un onglet que si sa section existe, `hasTab`, et `MISSING` nomme ce qui manque d'après `unavailable`). Classes : **A** déjà identique ; **B** faisable avec une donnée que Guildery a déjà, pas servie ou mal mappée ; **C** frontend seul ; **D** impossible : la donnée n'existe pas (jamais simulée). Effort S/M/L. Rendu : l'extension Chrome n'est pas connectée ; Chrome headless a pu rendre le board de la console v2, pas celui du mock Debussy (copie hors dépôt sans ses `node_modules` propres) : la comparaison s'est faite sur les JSON (`/api/state`, `/api/card/:id`), le code des composants et le mock.

### Tableau

| # | Fonctionnalité (Debussy) | Classe | Constat / décision |
|---|---|---|---|
| 1 | Colonnes empilées par étape | A | `DEFAULT_STACKS` (+ `go-sent`, § 11) |
| 2 | Filtres Tout / À toi / En cours, densité, repli, barre « sessions en cours » | A | `needsHuman`, `activityOf`, sessions `improve-*` |
| 3 | Recherche (palette de commandes : cartes du contexte) | A | `CommandSearch` lit les cartes du snapshot ; la recherche v1 couvrait aussi série et libellé de thème (voir « utile à la v2 ») |
| 4 | Regroupement par thème (`card.theme`) | A + B | thèmes servis (A). 24 cartes sur 301 n'ont pas de thème : la console les range alors par règles de titre propres à Debussy (« Fermeture », « Livraison »…), des sujets inventés pour Guildery. La v1 dit « À classer » : B/S (servir `theme` = « À classer », mot de la v1) |
| 5 | Tuile : titre, id copiable, durée dans l'étape, état vivant/arrêt/à toi, session et lieu | A | |
| 6 | Tuile carte livrée : « livré en N min », rouge au-delà de 15 min | C/S | la cible de 15 min est celle de Debussy ; les livraisons Guildery vont de quelques heures à 10 jours (le Go attend le governor) : tout serait rouge. Montrer la durée en h/j, sans cible |
| 7 | Tuile : blocage « livraison arrêtée » + Relancer | A + B + C | `blocked` servi pour une session échouée (A). **B/M** : pour un Go dont la branche est retenue ou refusée à l'atterrissage (`land.refused` / `land.held`), aujourd'hui « Go transmis » sans rien dire (carte 2026-10-05-d21). **C/S** : « Relancer » est proposé sans que `retry` soit servi : le masquer sans la capacité |
| 8 | Tuile : PR (`pr` : n, état, checks) | D | Guildery n'a que le numéro et l'URL d'une PR d'instance que la carte examine (3 cartes), ni état ni checks |
| 9 | Tuile : lien `publishPr` | D (décision) | sens différent : c'est la PR *de* la carte chez Debussy, ici une PR d'instance *examinée par* la carte. Pas servi ; à trancher par le Director |
| 10 | Tuile : file de tests (`testQueue`), « en attente de publication », « en attente de fusion », questions non lues | D | pas de file de tests (bin/test tourne dans `bin/land`), pas de PR de carte, pas de question |
| 11 | Résumé du board : délai médian, nombre livrées sur 30 j (`Snapshot.stats`) | ~~D~~ B (§ 13, 2026-10-30) | `StatsView.targetDeliveryMs` est obligatoire : le Director a décidé que les cibles de délai vivent dans l'instance (`delivery_target_min`). Servi |
| 12 | Bandeau d'incidents | D | aucune règle d'incident dans Guildery |
| 13 | « Nouvelle tâche », « Fermer » | ~~D~~ A (§ 14, 2026-10-30) | `problem` (= `/api/idea` de la v1) et `close` (= le verdict `reject`) sont servis et annoncés ; les boutons, masqués par capacité, apparaissent |
| 14 | Fiche : en-tête, StepStrip, résumé d'étape (passages, durées, attente humaine) | A | + B/S : d21 gagne son étape « refusée à l'atterrissage » dans le journal (lot 1) |
| 15 | Cadrage : champs, version, statut, note du Director | A | version = 1 + nombre de `reframe` |
| 16 | Cadrage : « Dans / Hors périmètre » | B + C | le périmètre de Guildery est la liste `files` ; la console reçoit `scope` = `core`/`instance` (un mot). B/S : `scope` = les fichiers ; C/S : ne pas afficher un « Hors périmètre » vide |
| 17 | Cadrage : historique des versions, « ce que je n'ai pas compris » | D | un recadrage remplace le fichier de cadrage (`framed[id]` : le dernier gagne) ; aucune version antérieure, aucun champ « non compris » |
| 18 | Verdict Go / Ajuster / Rejeter + note | A | `later` : `unsupported` (§ 4) |
| 19 | Diff (`card-diff`) | B/L | `land.ok.commits` + git du dépôt en lecture seule : diff réel du commit atterri, borné comme le contrat. **Depuis 2026-11-03-d10**, avant l'atterrissage aussi : une carte `building`/`validate` (Go transmis, Construction, « À valider ») sert `git diff main...improve-<id>` (`source: "branch"`, `ref` = « improve-<id> @ <tête> »), en lecture seule, borné de même, dès que la branche a des commits en avance sur main ; branche absente, supprimée ou au niveau de main : pas de diff, jamais deviné. Livrée, le diff des commits de `land.ok` reprend. Les métriques de taille restent celles du diff atterri |
| 20 | Livraison (`delivery` : Go, itérations, atterrissages, arrêt) | B/M | `land.ok` / `land.refused` / `land.held` / `land.approved` de `memory/log/events` (raison, détail, nombre de tests, commits) ; itérations = sessions de la carte |
| 21 | Onglet Tests (`runs` : suites, échecs) | D | les tests tournent dans `bin/land` ; seuls le compte et la durée (`tests: 601 (218.0 s)`) et le premier échec (`detail`) sont journalisés, aucune suite : ils vont dans « Livraison » (`landings.tests`) |
| 22 | Journal | A + B/S | + atterrissages (réussis, refusés, retenus), coût et tours de chaque session |
| 23 | Sessions et graphe | A | nœuds servis ; arêtes (délégations) : D, `edges: []` |
| 24 | Orchestration / fil de la tâche (`thread`) | B/M | conversation `proposal-<id>` (idée du Director, réponses d'AIOps) tenue par la v1 (`messages()`) ; lecture seule, l'écriture serait une commande |
| 25 | Usage et jetons (`card-usage`) | ~~D~~ B (2026-10-31-d13) | `bin/guildery _finish` écrit `.usage` (`UsageView` : `in/out/cacheRead/cacheWrite`, `costUsd`, `turns`, `models`) depuis les événements omp ; la fiche sert `usage` `{total, bySession}` et l'`usage` de chaque nœud. Les sessions d'avant n'ont que `cost_usd` et `turns` (pas de rattrapage) : leur carte n'a pas d'`usage`, jamais des jetons à zéro |
| 26 | Métriques (`card-metrics`) | B/M | déterministes sur ce que la carte a (délai de livraison, attente du verdict, sessions, coût, tentatives d'atterrissage), référence = médiane des 20 dernières livrées (≥ 5), seuils du contrat |
| 27 | Post-mortem (`card-postmortem`) | B/S + C/S | `à écrire` avec ce qui est déterministe (effet attendu du cadrage, délai, coût) ; Guildery n'a aucun lieu où un humain l'écrit : C/S, le formulaire n'est offert que si `postmortem` est une capacité |
| 28 | Questions, pistes | A (questions) / D (pistes) | **questions servies depuis 2026-11-03-d11** (§ 14c) : `questions[]` du fichier de cadrage d'une idée (`memory/log/proposals/<id>.json`, validé par `framing_check.question_faults`), la réponse lue du fil `proposal-<id>` ; `answer` servi, `clarify` non (pas de `turns`). Pistes : un cadrage Guildery n'en a pas |
| 29 | Retours sur le diff, retours sur captures | B/M (diff), D (captures) | **Diff, depuis 2026-11-03-d10** : commande `comment` `{task, comments: [{file, hunk, line, text}]}` (1 à 50, bornes de contract.ts), `card-comments` servi. Chaque retour est ancré sur le diff de branche du moment (sinon 409, rien d'envoyé) et le lot est remis, ligne citée, comme **bloquant**, à la dernière session `improve-<id>` par `bin/guildery tell` (en file si elle tourne, sinon une reprise : la passerelle ne lance rien elle-même), puis gardé (`runtime/diff-comments/improve-<id>.jsonl`, événement `improve.comments`) et servi en `comments` : « envoyé », puis « pris en compte » (itération n) quand une session de la carte partie après le lot est finie. Refusé (409, rien d'écrit) : carte livrée (un retour ouvre un correctif, pas une reprise ; DiffPane la laisse en lecture seule), hors construction, sans diff de branche, sans session, `NO_IMPROVE` ; `tell` en échec : 503. Captures : aucun mécanisme (le Director répond par Valider/Renvoyer + note) |
| 30 | Écrans / preuves (`card-visual` : clés, appareil × langue × thème, avant/après, revue) | D (partiel B) | les preuves Guildery sont des fichiers libres `bridge/review/improve-<id>*` (note .md, images, vidéos) et un `proof.types/screens` du cadrage : aucun appareil/langue/thème ni commit de capture, `ProofVariantView` les exige. Le contrat n'a pas de galerie libre. B/M possible : entrées de journal et liste dans la fiche (lot 6) |
| 31 | Rapport d'étude (`report`, REPORT_RE) | B/S | cartes dont un fichier `departments/<d>/<n>.md` est livré : une entrée de journal (lot 6) |

Décompte (31 lignes ; une ligne mixte compte dans chaque classe qu'elle touche) : **A 8** (1, 2, 3, 5, 14, 15, 18, 23), **B 12** (4, 7, 16, 19, 20, 22, 24, 25, 26, 27, 30 partiel, 31), **C 5** (6, 7, 16, 27, et l'intro du fil, ligne 24), **D 12** (8, 9, 10, 11, 12, 13, 17, 21, 28, 29, 30, partie « galerie »).

### Lots (ordre de réalisation) et état

| Lot | Contenu | Effort | État |
|---|---|---|---|
| 1 | Atterrissages : `delivery` (Go, itérations = sessions, atterrissages, arrêt), `blocked` pour une branche refusée/retenue, journal | B/M | fait (`landing.py`) |
| 2 | Diff d'une carte livrée, `git show` des commits de `land.ok`, fusionné par fichier, borné | B/L | fait (`diffs.py`), `card-diff` servi |
| 3 | Fil de la carte : conversation `proposal-<id>` + verdicts, lecture seule | B/M | fait (`thread.py`), `card-thread` servi |
| 4 | Coût et tours dans le journal, métriques (fichiers, lignes +/−, coût ; référence = médiane des 20 dernières livrées, ≥ 5), post-mortem « à écrire » | B/M | fait (`metrics.py`), `card-metrics` et `card-postmortem` servis |
| 5 | Cadrage (`scope` = fichiers, `area` = zone, thème « À classer ») ; UI : Relancer et formulaire de post-mortem sous capacité, durée de livraison sans cible, blocs vides masqués, « À classer » en dernier, intro du fil | B/S, C/S | fait |
| 6 | Preuves déposées et rapport d'étude au journal | B/M | fait (sans galerie) |

Restent hors de portée sans décision (commandes : `retry` et `later` seuls, § 14) : ~~`stats` du board~~ (servi, § 13), `pr`/`publishPr` des cartes d'instance (sens), commandes (`retry`, `close`, idée, `later`), galerie de preuves libre (contrat). (Ligne « commandes (`retry`, `close`, idée, `later`) » : `close` et l'idée sont servis, § 14.)

**Écarts introduits dans `console2/app/` (tous minimes, tous dans le sens « ne rien promettre qui n'existe pas »)** : `components/card/RetryButton.vue` (v-if `can('retry')`) ; `components/CardTile.vue` (durée de livraison en h/j, « en retard » seulement si `stats.targetDeliveryMs` existe) ; `components/card/Head.vue` (durée via `fmtDuration`) ; `components/card/FramingPane.vue` (blocs vides masqués) ; `components/card/PostmortemPane.vue` (formulaire sous capacité `postmortem`, phrase sinon) ; `components/card/OrchestrationPane.vue` (« lu à la prochaine itération » seulement si `message` est une capacité ; intro) ; `components/card/MetricsPane.vue` (légende) ; `utils/boardModel.ts` (+ test : « À classer » ferme la marche) ; `utils/labels.ts` (nouveaux libellés, `deliveredIn`/`inMin` prennent une durée dite).

**Verdict optimiste (2026-10-30, demande du Director)** : au clic, la carte change d'étape dans tout l'écran sans attendre la passerelle. Au plus bas niveau : `composables/useGateway.ts` expose `snapshot` = dernier snapshot reçu + surcouche des verdicts non confirmés (`utils/optimistic.ts`, pur, testé par `optimistic.test.ts`) ; `send()` pose la surcouche pour un `verdict`. Transitions (celles de la passerelle, § 4 et `steps.py`) : Go -> `go-sent`, Rejeter -> `closed`, Ajuster -> la carte reste à `awaiting-verdict`, son cadrage passe à `adjusting` (la v1 : « recadrage demandé à AIOps »). La surcouche tient jusqu'à un snapshot de `rev` >= celle du reçu (un snapshot plus ancien en vol ne la lève pas), est retirée si la commande échoue (le reçu d'erreur revient aux appelants, qui l'affichent dans le toast existant), et au bout de 15 s sans confirmation : relecture directe de l'état (le flux a pu se couper), puis retrait et toast « Verdict non confirmé ». Un second verdict pour la même carte pendant l'envoi est refusé localement. Écart avec Debussy : `useGateway.ts` (`snapshot` devient un calcul), `components/card/Verdict.vue` (boutons désactivés pendant l'envoi), `utils/labels.ts` (2 libellés), + `utils/optimistic.ts`.

### La carte 2026-10-05-d21 (« Go transmis » depuis 23 jours)

Journal des événements : session finie le 06/10 10:40 (« held for your review »), puis `land.refused` le 06/10 14:19 (`conflict` : le rebase sur main conflicte dans `bin/tick`), et rien depuis. La v1 range la carte sous `building` (« appliquée, pas encore dans main : le maestro vérifie ») : exact mais trompeur, personne ne vérifie. Réalisé au lot 1. Présentation retenue, dans le contrat : l'étape reste `go-sent` (les nombres de la v1 sont préservés, § 11) et la carte porte `blocked` `{kind: delivery, reason: « atterrissage refusé : <raison> », at}` avec la ligne d'atterrissage refusé dans « Livraison » et le journal. Pas de nouvelle étape : l'id serait inconnu de la console et romprait l'égalité des nombres. Le `since` de l'étape reste celui de la v1.

### Ce que la v1 montre et Debussy n'a pas (« utile à la v2 », non implémenté)

Séries de cartes (`series`, groupe et navigation « ‹ n / N › »), origine de la carte (`origin` : instance, auto, département, Director), « qui agit ensuite » (`who`), âge en heures, étagère des études livrées (rapport conservé), contexte d'écran où l'idée a été déposée (`screen_context`), recherche par série et par thème, dépôt d'idée. Et, côté contrat, un `stats` sans cible obligatoire.

### Ajouts de passerelle (lots 1 à 6), pour mémoire

- `Snapshot.unavailable` ne contient plus `card-diff`, `card-thread`, `card-metrics`, `card-postmortem`, ni `card-usage` (2026-10-31-d13) ; restent `card-runs`, `card-pistes`, `card-visual` (`card-questions` servi depuis 2026-11-03-d11, ligne 28) (`card-comments` servi depuis 2026-11-03-d10, ligne 29). Un onglet n'existe que si la section du détail existe pour CETTE carte (diff : carte livrée avec commits, ou branche en avance avant l'atterrissage ; fil : au moins un message ; métriques : un diff ou un coût).
- `CardView.rev` inclut maintenant les événements d'atterrissage et le fil de la carte : un nouvel événement relit la fiche.
- Tous les accès sont en lecture : `memory/log/events` (cache par fichier et mtime), `git show` dans le dépôt de l'état, `messages()` de la v1. Aucune commande ajoutée : `capabilities` reste `["verdict"]`.
- Piège connu : `bin/land` écrit `land.held`/`land.approved` dans le même fichier de jour ; `land.approved` avec `landed: false` est un échec (ex. nombre de tests en baisse) : compté comme refus.

## 13. `Snapshot.stats` et la cible de délai (2026-10-30, décision du Director : « on ajoute les délais cible dans Guildery, au niveau instance »)

**La cible** : `delivery_target_min` (minutes, entier positif), clé de `operating/improvement-themes.json`, fichier de la couche *instance* de `operating/layers.json` (déjà classé, `tests/test_layers.py` inchangé) : c'est le fichier « du board d'auto-amélioration » (ses thèmes), lu par la v1 (`read_themes`) avec la tolérance habituelle (une clé inconnue est ignorée). Valeur : **120 (2 h)**. Absente ou invalide (zéro, négatif, texte, booléen, > 30 jours, fichier illisible) : 120 aussi (`stats.py` `DEFAULT_TARGET_MIN`). Le vivant n'a pas encore la clé avant le landing : la passerelle sert le même 120.

**Pourquoi 2 h** (délai de livraison = du Go à l'atterrissage, `CardView.deliveryMs`, mesuré en lecture seule sur le vivant le 2026-10-30, 278 cartes livrées) : médiane sur 30 j 31 min, moyenne 3 h 39, p75 1 h 08 ; sur 14 j médiane 1 h 33 (32 livraisons), sur 7 j 4 h 17 (14). La cible de Debussy (15 min) ferait des deux tiers des cartes des retards. 2 h dépasse le p75 des 30 jours (une livraison normale n'est pas « en retard ») et reste sous la médiane de la dernière semaine (la lenteur récente se voit). Sur les 278, 40 (14 %) dépassent 2 h ; à 1 h ce serait 76, à 4 h 29. À réviser par le Director : la valeur est un fichier, pas du code.

**Le résumé** (`stats.py`, 30 jours) :

| Champ | Source | Règle |
|---|---|---|
| `windowDays` | constante | 30 |
| `delivered.count`, `meanMs`, `medianMs` | cartes `landed` dont `done_at` est dans la fenêtre ; `deliveryMs` de leur `CardView` | moyenne et médiane sur celles qui ont un délai ; `null` (jamais 0) sans livraison mesurée |
| `targetDeliveryMs` | `delivery_target_min` | ci-dessus |
| `rejected` | cartes fermées par un `close` du Director dans la fenêtre | une fermeture par expiration (sans Go) n'est pas un rejet |
| `reverted` | événements `land.refused` de raison `inactive` dont le détail dit « reverted by » (bin/land, sortie 5 : un service n'est pas reparti, l'atterrissage est annulé par un commit) | 0 le jour de l'analyse : aucun n'a été journalisé |
| `unpublished` | `git rev-list main ^origin/main` (références locales, aucun accès réseau) croisé avec les commits des `land.ok` des livraisons de la fenêtre | ABSENT sans dépôt git ou sans `origin/main` ; la mesure vaut ce que vaut `origin/main` local (dernier `git fetch`) |
| `waitingMs.verdict` | cumul, du cadrage (`framed_at`) à la réponse du Director, des cadrages tranchés dans la fenêtre | les attentes EN COURS n'y sont pas (elles grandiraient à chaque lecture, `rev` changerait sans cesse). `{}` sans attente tranchée. Pas d'autre cause : l'attente du governor (`go-sent`) n'a pas de début fiable |

`framed_at` est la date du fichier de cadrage (§ 10) : l'attente du verdict est une borne haute pour un cadrage recadré. Le dernier verdict seul est connu de la v1 (`reply`).

**Console** (`console2/app`) : la tuile « livré en … » est « en retard » au-delà de `stats.targetDeliveryMs` (déjà conditionnée par le lot 5, rien à remettre dans `Head.vue` : l'en-tête de fiche n'a jamais eu de teinte de retard sur la livraison) ; le résumé du board (`pages/board/[kind].vue`) lisait la cible de Debussy (900 000 ms) à défaut de `stats` et affichait les durées en minutes (« 1839 min ») : il ne prend plus que la cible du cœur, et dit les durées en h/j (`fmtDuration`), comme la tuile.

## 14c. `answer` servi : les questions à options d'un cadrage (2026-11-03-d11)

AIOps pose ses questions dans le cadrage (`questions[]` de `memory/log/proposals/<id>.json` : id, text, context?, 2 à 4 options {id, label,
hint?}, recommendation {option, why} ; 1 à 3 questions ; charte AIOps § Frame an idea), plus en prose dans le fil. `bin/lib/framing_check.py`
les refuse mal formées, et le détail ne sert alors aucune question (`detail.framed_questions` applique la même règle) : la fiche reste lisible.

- **Détail** : `questions` = `CardQuestionView[]` (contract/interactions.ts), `asAtVersion` = la version du cadrage (`framing.version`),
  `status` `answered` dès qu'un message du Director du fil `proposal-<id>` porte `question: <qid>` (`answer.optionId` = son `answer:`,
  `answer.text` = ce qui suit « Précision : »), sinon `open`. Pas de `turns` (`clarify` n'est pas servi).
- **`answer` `{task, question, optionId?, text?}`** : un message `bridge/inbox` `to: ops`, `thread: proposal-<id>`, `question: <qid>`,
  `answer: <option>|text` (jamais `proposal:` : ce n'est pas un verdict, la carte attend toujours le sien), écrit par l'écrivain du
  ProposalFlow (`_write_inbox`, qui réveille le tick) ; AIOps recadre (charte § Answer to a question), la question tranchée retirée.
  Reçu `{ok, task, rev}`. Refus sans écriture : champ inconnu, id invalide, ni option ni texte, texte vide ou > 2000, carte inconnue,
  question ou option inconnue : 400 `invalid` (+ `field`) ; carte pas à « à décider » (idée pas cadrée, Go donné, fermée), question déjà
  répondue (fil relu à l'instant, sous un verrou), `NO_IMPROVE` : 409 `conflict` ; écriture impossible : 503.
- **Reste** : `clarify` (les tours de précision d'une question), `unsupported` comme toute autre commande.

## 14b. `retry` servi : le « play » d'une carte (2026-11-04)

`retry` -> `ProposalFlow.advance` (§ 14 disait « non servi » : la v1 n'avait aucun geste de relance ; il y en a un maintenant). Une idée
que personne ne cadre (dernier message du fil `proposal-<id>` encore celui du Directeur, depuis 10 min, aucune session AIOps dessus) est
renvoyée à AIOps dans son fil ; un Go sans session (hors file du pool) est confié au maestro dans le fil `unblock-card-proposal-<id>` ;
toute autre carte : conflit, avec la raison (attend ton verdict, une session y travaille…). La carte à cadrage arrêté porte
`blocked: {kind: "framing"}` (le bouton « Relancer » existant), les cartes `framing` et `go-sent` du self un bouton « Faire avancer »
(`card/PlayButton.vue`). Le tick fait la même chose seul (étape `3'' framing`, `_tick_chores.framing`), trois fois par idée au plus.

## 14. Commandes `close`, `problem`, et pourquoi pas `retry` (2026-10-30)

Même circuit que le verdict (§§ 4 et 8) : `POST /api/command` ; mêmes protections (Origin, Host, Content-Type, 4 Ko, IP du client réel et appareils autorisés, jamais `admit()`), un refus n'écrit rien, un verrou pour la garde et l'écriture, les fonctions de la v1 appelées en processus (aucune règle réécrite), `Snapshot.capabilities = ["verdict", "close", "problem"]`.

| Commande | Appel v1 | Reçu | Refus |
|---|---|---|---|
| `close` `{task}` | `act("/api/proposal", {id, answer: "close"})` : **la même chose que le verdict `reject`**, `close` n'est pas un autre verdict (même message inbox `answer: close`, `to: governor`) | `{ok, task, rev}` | carte inconnue, id > 40 caractères, champ inconnu : 400 `invalid` ; déjà livrée ou fermée : 409 `conflict` (message de la v1) ; `NO_IMPROVE` : permis (la v1 laisse `later` et `close`) |
| `problem` `{description, context?}` | `act("/api/idea", {text})` : un message inbox `idea=<id>` (`to: ops`, `thread: proposal-<id>`, `channel: console`, `via: console`) ; AIOps cadre l'idée, la carte naît à l'étape `framing` | `{ok, task: <id de l'idée>, rev}` | description vide, absente, > 2000 caractères, champ inconnu, `context` autre que `self` : 400 `invalid` (+ `field`) ; `NO_IMPROVE` : 409 `conflict` (message de la v1, rien écrit) ; la même idée redéposée dans les 300 s : 409 `conflict` « idée déjà déposée » (garde de la passerelle : la v1 la laisserait créer deux cartes) ; écriture impossible : 503 `unavailable` |

**Limite connue de `close`** (la même qu'au verdict `reject`, J3) : le contrat dit que « ce qui tourne pour la carte est interrompu ». La v1 ne sait pas interrompre : fermer une carte `building` écrit la réponse `close` (la carte passe à `closed`, le governor ne la reprend pas), mais une session `improve-<id>` en cours n'est pas arrêtée par la v1 (`/api/proposal` ne touche pas aux sessions ; le governor note seulement la fermeture). Pas de règle inventée ici ; décision demandée au Director : refuser `close` (et `reject`) sur une carte `building` dont la session tourne, ou garder l'alignement sur le bouton Fermer de la v1 (qui l'offre à `building`).

**`retry` : NON servi.** La v1 n'a aucune action « relancer » pour une carte : ni dans `act()` ni dans la console v1 (l'écran d'une carte `building` n'offre que Fermer ; `bin/land` et `bin/guildery spawn` sont des commandes du governor et du tick, pas des endpoints). Ce qui s'en approche : `improvements()` lit un NOUVEAU Go postérieur au début de la dernière session comme « le governor l'applique à nouveau » (la carte repasse à « Go transmis »), et le prompt du governor dit « session échouée ou perdue : relance-la une fois, puis dis-le au Director » ; un atterrissage refusé se relance par la reprise de la session sur le mail de `bin/land` (`from: land`), jamais par un second Go. Un `retry` serait donc un second Go qui n'existe pas dans l'interface de la v1 et que la passerelle refuse justement aujourd'hui (garde « déjà tranchée ») : l'envoyer serait simuler une relance. Décision demandée au Director (cf. rapport) : ou bien `retry` = second Go limité aux cartes dont la dernière session a échoué/été perdue/arrêtée (pas aux atterrissages refusés), ou bien rien. Tant qu'il n'est pas décidé : `retry` répond 501 `unsupported`, n'est pas annoncé, et le bouton « Relancer » de la console (`CardRetryButton`, `v-if can('retry')`) ne s'affiche pas.

**`later`** : n'existe pas au contrat (`VerdictKind` = validate/adjust/reject) ; la v1 le sait (réponse `later`, « Pas maintenant : ne la repropose pas avant qu'elle expire »). Proposition au Director, non faite : une commande `later` côté Guildery supposerait de modifier le contrat vendu (propriété de Debussy) ; en attendant le verdict `later` reste `unsupported`.

**Console** : rien à changer dans `console2/app` : `NewTask`, la colonne « Cadrage » (`BoardColumn` `canAdd`), la barre latérale, les boutons « Fermer » (`closable`) et « Relancer » (`RetryButton`) testent `gw.can(kind)` sur `Snapshot.capabilities`. Les deux premiers paraissent maintenant, le dernier non.

## 15. J4 : service permanent (2026-10-30)

Deux unités Linux (`ops/systemd/guildery-gateway.service`, `guildery-console2.service`), le lanceur `bin/console2`,
`CONSOLE2_BIND` (127.0.0.1) et `CONSOLE2_PORT` (3150) dans `guildery.conf`, une étape de build dans `bin/land`
(README, « Service permanent »). Rien n'est installé ni activé : c'est au Director (procédure dans le README).

- **Circuit d'installation** : il n'y a pas d'installateur systemd dans `bin/` (`bin/doctor` et les `bin/install*`
  n'en parlent pas) ; les unités existantes sont liées à la main dans `~/.config/systemd/user/`
  (`operating/runtime.md`). J4 suit ce circuit, sans l'automatiser.
- **macOS** : pas d'agent launchd pour les deux services (`bin/launchd` ne connaît que tick, console, responder,
  sync). Non fait volontairement : `bin/lib/svc` mappe `guildery-gateway` sur `app.guildery.gateway`, non chargé,
  donc `is-active` dit inactive et `bin/land` ne les juge ni ne les redémarre (« restart by hand »). Un plist ne
  s'ajoute que si le Director veut la console v2 permanente sur un Mac.
- **Hors périmètre de `bin/land`** : `console2/gateway/` (Python) ne déclenche pas de build Nuxt ; les `.md` de
  `console2/` ne déclenchent ni build ni restart.

## 16. Journal des coupures (2026-10-30)

**Passerelle** (`journal.py`, stderr, une ligne par événement, ISO UTC, jamais de contenu : méthode et chemin seulement, ni requête ni corps) :
`gateway slow <MÉTHODE> <chemin> status= ms= recompute_ms= waiting= threads=` (toute requête de plus de 1,5 s ; pour `/api/stream`, seul le délai de la première réponse compte) ; `gateway error ... exc=<Type>: <message>` (exception, relancée ensuite) ; `sse-open/sse-close clients= open_s=` ; `start pid= version=<commit> contract=` au démarrage et `stop ... uptime_s=` à l'arrêt propre (un kill -9 n'en laisse pas : un `start` sans `stop` avant lui = arrêt brutal). `recompute_ms` = durée du dernier recalcul du snapshot, `waiting` = threads en attente du verrou du snapshot, `threads` = threads vivants. `/api/health` : `ok, v, pid, uptimeS, recomputeMs, snapshotAgeS, sseClients, waiting` (ne recalcule rien).
**Console Nuxt** (`server/gateway/linklog.ts`, `hub.ts`, stdout) : une ligne par transition : « liaison avec le cœur établie / coupée : flux muet | erreur | flux fermé (cause) / reconnexion tentative n / rétablie (coupée depuis N s, n tentatives) » et « flux partagé ouvert / rompu : n onglets / fermé : aucun onglet / lecture directe en échec (502) ». Pas une ligne par tentative (la 1re, une cause nouvelle, puis toutes les 30).

**Constats** (mesurés sur une passerelle de test lisant l'état vivant, en lecture) :
1. (Corrigé, § 18.) Un recalcul du snapshot coûte 1,4 s à chaud (2,2 s à froid) et la passerelle était à ~90 % d'un cœur dès qu'UN flux SSE est ouvert : le flux relit `SOURCE.current()` chaque seconde, le TTL est de 2 s, donc un recalcul presque continu sous verrou. Les requêtes qui tombent pendant un recalcul attendent (`/api/host` : 0,3 à 1,7 s, vu dans le journal). Cause plausible des « cœur non joignable » (la route de santé de Nuxt exige `/api/state` en moins de 3 s). Non corrigé ici (changement de comportement) : proposition = TTL 10 s ou recalcul seulement quand un fichier d'état a changé.
2. Arrêt : uvicorn attendait la fin de chaque flux SSE (jamais) : un SIGTERM laissait l'ancienne passerelle en vie, servant encore ses clients, et le nouveau processus se lançait à côté. `bin/gateway` passe `--timeout-graceful-shutdown` (GATEWAY_STOP_S, 5 s) : vérifié, l'arrêt est propre en 5 s et la console voit la coupure puis le retour.
3. Avertissement Vue « inject() can only be used inside setup() » : depuis le lot du verdict optimiste, `useGateway()` appelle `useToast()` (Nuxt UI, `inject()`), et six composants appelaient `useGateway()` DANS un `computed` (`CompactHead`, `StepStrip`, `StepSummary`, `TestsPane`, `DiffPane`, `PostmortemPane`), qui se réévalue hors composant à chaque changement de snapshot. Reproduit (6 avertissements au clic sur Go, pile à l'appui), corrigé : `useGateway()` remonté dans `setup()` dans ces composants, et le toast ne naît que dans un composant (`utils/setupOnce.ts`, testé). `layouts/default.vue` appelait `useToast()` après un `await` : remonté. 0 avertissement après correction.
4. `/api/host` : 7 appels en 65 s pour un onglet = 6/min voulus (`HOST_POLL_MS` = 10 s, seulement onglet visible) + la lecture initiale. Pas un défaut de polling ; chaque onglet ouvert en ajoute 6/min, et chaque appel peut déclencher un recalcul du snapshot (constat 1).


## 17. Accès réseau et VPN : le contrôle d'accès de la v1 devant toute la console (2026-10-30, décision du Director)

La console écoute le réseau local et le VPN (`CONSOLE2_BIND=0.0.0.0` par défaut dans `guildery.conf`, 3150 ajouté à `EXPOSED_OK`) ; la passerelle reste sur 127.0.0.1:8910 (vérifié : seule la boucle locale écoute 8910/8911). Sans contrôle, tout appareil du LAN/VPN lirait l'état : chaque requête est donc admise selon les règles de la v1.

- **Décision** (`access.py`, `GET /api/access?ip=&host=`, réservé à un pair loopback, 403 sinon) : `console_hosts()` de la v1 (noms admis, ports de la console v2 = `CONSOLE2_PORT` ou `GATEWAY_CONSOLE_PORTS`) ; puis `client(ip)` (loopback ou `LAN_NET` : local, passe) ; pour un client distant (hors LAN, ou appareil de `REMOTE_DEVICES`) : appareil de `devices()`, à toute heure, sauf coupure (`operating/REMOTE_HOLD` : `REMOTE OFF` sur Discord ou « Couper », levée par `REMOTE ON` ou « Rouvrir », proposition 2026-10-31-d11). Refus : `remote_refusal()` de la v1, « Appareil non autorisé (ip) » ou « Accès distant coupé : REMOTE ON sur Discord, ou « Rouvrir »… », ou le nom d'hôte non admis. Puis le login (session de `CONSOLE_SESSION_H` heures, `SESSION_S` de la v1).
- **`admit()` ou `allowed()`** : `admit()` pour les clients DISTANTS seulement (comme `remote_ok()` de la v1 : le refus est journalisé `remote.refused`, c'est l'audit normal, et l'usage de l'appareil est compté) ; jamais d'écriture pour le LAN ni la boucle locale (test : arbre inchangé, `REMOTE.last` et `recent` vides). Les commandes (`commands.access`) gardent `allowed()` : la lecture a déjà été admise, une commande ne recompte pas. L'usage compté l'est dans le processus de la passerelle ; il n'ouvre ni ne ferme rien (plus de fermeture pour inactivité).
- **Console Nuxt** : `server/middleware/access.ts` (toute requête : pages, ressources, `/api/*`, flux), `server/gateway/guard.ts` (logique pure, testée) : IP du SOCKET (jamais `X-Forwarded-For`, vérifié : un en-tête menteur est sans effet), Host de la requête ; décision gardée 5 s ; passerelle muette ou réponse illisible = refus (1 s de cache), sauf la boucle locale ; refus = 403 en page française, ou JSON `{ok:false, error:{code:"conflict", message}}` pour `/api/*`. Le flux `/api/stream` revérifie l'accès à chaque battement (20 s) : un appareil révoqué ou l'accès fermé coupe le flux ouvert (au plus ~25 s). Mode démo (sans cœur) : boucle locale seule.
- **Vérifié** (passerelle d'essai :8911 sur état factice, console de production d'une copie sur :3152 ; le :3151 était occupé par un autre processus) : boucle locale 200 ; client LAN (IP LAN de la machine) 200 ; Host étranger 403 (JSON et page) ; passerelle arrêtée : LAN 403, boucle locale 200. Les cas VPN se prouvent à la passerelle (`/api/access?ip=`), le socket d'un client ne se simule pas : non listé -> 403 « non autorisé » ; listé -> autorisé, usage compté ; listé sous coupure (`REMOTE_HOLD`) -> 403 « accès distant coupé » (tests/test_access.py). En mode `nuxt dev` l'adresse du socket n'est pas transmise au serveur (refus de tous) : la console de développement derrière ce contrôle n'est pas utilisable hors loopback, seule la production l'est.
- **Pour le Director (Freebox/Discord)** : (1) l'appareil VPN doit avoir une IP fixe côté Freebox (WireGuard) et être déclaré : Réglages › Accès distant de la console v1 sur le LAN, ou `REMOTE_DEVICES` ; (2) `http://<nom ou IP>:3150` puis le login : si on utilise un nom, il doit figurer dans `CONSOLE_HOSTS` (restart des services) ; (3) `REMOTE OFF` sur Discord coupe tout appareil distant, `REMOTE ON` lève la coupure ; (4) rien à ouvrir côté Freebox pour 8910 ; le port 3150 n'a pas besoin d'une redirection (le VPN route le LAN) ; (5) après le landing, `restart` de `guildery-gateway` et `guildery-console2` (bin/land le fait).
- **Risques résiduels** : un flux SSE déjà ouvert survit jusqu'à ~25 s à une révocation ou une coupure ; l'IP vue est celle du socket : une machine qui masque le VPN derrière une adresse du LAN est traitée comme le LAN, sauf si cette adresse est dans `REMOTE_DEVICES` (règle de `client()` de la v1) ; HTTP clair sur le LAN/VPN tant que `CONSOLE2_TLS` reste `off` (le VPN chiffre) : `on` sert en HTTPS avec l'autorité de `bin/tls` (voir README).

## 17b. Les boucles de fond de la v1 dans la passerelle (G1, 2026-10-31, décision du Directeur : la passerelle n'est plus « lecture seule »)

`loops.py` tient les tâches de `watcher()` (`bin/console`) quand la v1 ne tourne plus, en appelant ses fonctions en processus (un seul module `bin/console`, donc un seul `Remote` et un seul `GH_LOCK`, partagés avec `ship-merge`). `GATEWAY_LOOPS=off|auto` (`guildery.conf`, défaut `off` : aucun thread n'est créé). En `auto` : `bin/lib/svc is-active guildery-console`, relu toutes les 10 s, deux constats d'inactivité successifs (10 à 20 s) avant de prendre la main ; un doute (svc muet, lent, code autre que 0/3) vaut « la v1 tourne ». La v1 redémarrée reprend la main au constat suivant (10 s au plus), la passerelle s'arrête alors. Fenêtre de recouvrement : ces 10 s, où un `remote.cut` ou `remote.reopen` vu sur Discord peut être journalisé deux fois.

- **G1 (cette étape)** : seule tâche branchée, `Remote.flush()` (chaque tour de 2 s : une coupure ou réouverture faite sur Discord journalisée, les événements `remote.refused` dus, `runtime/remote.json` écrit). À la prise de main, l'état de `runtime/remote.json` est relu dans le même objet `Remote` (la v1 a pu écrire depuis le démarrage de la passerelle) en gardant le plus récent usage par appareil, et `_save` écrit enfin ce que `admit()` marque.
- **G2** : les cinq autres tâches de `watcher()`, chacune dans son thread : `gh` (`refresh_gh`, 120 s : cache `runtime/console-gh.json` et `archive()` des releases fusionnées, la garde idempotente de `ship-merge` posée avant le premier appel, `gh_cache_load()` à la prise de main), `summaries` (`relsum_auto`, GARDÉ : seulement après une lecture GitHub de moins de 60 s, au plus toutes les 60 s ; hors pause, hors mode frugal, sous le rythme de la semaine : règles de la v1, aucune recopiée), `pace` (`refresh_pace` = `bin/usage`, 300 s), `gates` (`gates_open` puis `refresh_gates`, toutes les 600 s tant qu'une porte est ouverte). `GH_LOCK` est celui de `ship-merge` (un seul module `bin/console`) : une lecture en cours rend la suivante muette. Après `gh`, `summaries` et `gates`, `releases.forget()`.
- Deux processus : chacun peut prendre la main (deux passerelles, ou la v1 redémarrée dans la fenêtre de 10 s) ; `archive()` prend `runtime/archive.lock` et ne fait rien si l'enregistrement existe (un enregistrement, une demande de post-mortem, un `wake`), vérifié par deux vrais processus (`tests/test_loops_g2.py`).
- `/api/health` : `loops: {mode, owner (off|v1|gateway), last: {tâche: ISO}, errors: {tâche: message}}`. Journal : `gateway loops owner=<qui> was=<avant>` à chaque changement.
- Une tâche en erreur est gardée dans `health.errors`, jamais propagée.

## 18. Le snapshot n'est recalculé que si l'état a changé (2026-10-30, décision 4 du Director)

Cause des « cœur non joignable » (§ 16, constat 1) : un recalcul de 1,4 s relancé toutes les 2 s sous verrou dès qu'un flux SSE était ouvert, lecteurs en attente derrière lui. Corrigé dans `state.py` (`Source`) :
- **Jeton de changement** (`Source.token()`, ~50 ms, relevé au plus toutes les `ttl` = 2 s) : sha1 de (nom, mtime, taille) de `bridge/inbox` et `bridge/outbox` (récursif : processed, sent, to-*), `runtime/sessions`, `memory/log/proposals`, `memory/log/events`, `runtime/improve-queue`, `bridge/review`, `departments/*` (dossiers), `operating/` (PAUSE, NO_IMPROVE, REMOTE_*, improvement-themes.json, modules, workflows…) et `runtime/usage.json` (pas `runtime/` : `observe.json` y est réécrit toutes les 5 s sans que le snapshot le lise). Inchangé : le snapshot en cache est resservi tel quel, sans calcul.
- **Recalcul de sécurité** toutes les 20 s même si le jeton n'a pas bougé (`safety`) : une source oubliée (fichier lu par la v1 hors de cette liste, cache de compte de 60 s, passage du temps qui change une carte expirée) se rattrape en 20 s au plus.
- **Stale-while-revalidate** : un jeton changé lance UN recalcul en arrière-plan (un seul à la fois) ; les lecteurs (`/api/state`, `/api/host`, le flux, les cartes) reçoivent tout de suite le dernier snapshot ; seul le tout premier appel attend. `/api/health` ne touche jamais au snapshot. `fresh()` (reçu d'une commande) recalcule tout de suite. Un recalcul qui échoue laisse l'ancien snapshot et écrit `gateway error recompute` au journal. `ttl = 0` : ancien comportement synchrone (tests).
- **Coût du calcul** : `stats_view` relisait tous les atterrissages pour chaque carte livrée (0,42 s des 2,4 s) : il utilise maintenant ceux déjà lus. Le reste est le code de la v1 (`improvements()` 0,9 s dont `improve_proof` 0,8 s en `glob`, `sessions()` 0,55 s, `messages()` 0,5 s) : non touché, les mêmes nombres que la v1 sont conservés.
- **Mesures** (passerelle d'essai :8911 sur l'état vivant en lecture, 60 s, une sonde par seconde ; avant = f606808) : 1 flux SSE, avant : CPU 43 %, `/api/state` p95 1505 ms, `/api/host` p95 1506 ms, 9 lignes `slow` ; 3 flux, avant : CPU 42 %, p95 1496 / 1495 ms. Après : 1 flux, CPU 15 %, p95 161 / 170 ms (le pic est le premier appel à froid) ; 3 flux, CPU 14 %, p95 41 / 51 ms, p50 ~17 ms ; `/api/health` p95 5 ms ; aucune ligne `slow`. Le CPU restant = le recalcul de sécurité (toutes les 20 s) et les vrais changements de l'état vivant.

## 19. `later` (« Pas maintenant ») : écart local du contrat (2026-10-30, décision du Director)

Seule extension du contrat vendu, additive et marquée : `VerdictKind` gagne `later`, `parseCommand` l'accepte, `CommandKind` gagne `later` pour qu'il soit annoncé dans `capabilities` (`["verdict","close","problem","later"]`). Chaque modification porte « ÉCART LOCAL Guildery (à proposer à Debussy) » ; `console2/contract/LOCAL-PATCHES.md` liste fichier, raison et diff exact ; `tests/test_console2_vendored.py` exige que en-tête et liste concordent (un écart non documenté, ou documenté sans en-tête, échoue) et que le seul écart soit celui-ci. Rien n'est écrit dans le dépôt de Debussy.
- **Passerelle** : `later` -> `act("/api/proposal", {answer: "later"})`, même chemin, mêmes gardes que le verdict (carte inconnue 400 ; livrée, fermée, pas encore cadrée, déjà `go-sent`/`building` : 409 ; note facultative ≤ 2000 caractères ; `NO_IMPROVE` : permis, comme dans la v1 ; accès hors LAN : 403 sans écriture). Le garde « déjà tranchée » compte aussi pour `later` : sur une carte au Go donné, la réponse `later` la ferait repasser à l'étape « à décider » dans `improvements()`.
- **Ce que le contrat ne peut pas dire** : aucun champ « reportée » (`FramingView.status` : awaiting-verdict | validated | adjusting | rejected). La carte reste à `awaiting-verdict`, identique, sa `rev` change (la v1 écrit « pas maintenant » dans `why`) ; le report se lit dans le fil de la carte (verdict). La console reste honnête : bouton « Pas maintenant » (visible si `later` est annoncé, note facultative), pas de changement d'étape anticipé (`optimistic.ts` : la surcouche ne verrouille que les boutons jusqu'au snapshot confirmant), confirmation par toast « Mise de côté : pas maintenant ».
- Limite : un second `later` sur la même carte écrit un second message (la v1 ne l'interdit pas) ; le bouton est verrouillé pendant l'envoi.

## 20. Releases du produit (extension de contrat, lecture seule)

Debussy n'a pas cette notion (sa « release » est une version de son cœur). Le contrat est donc une **extension Guildery**, à côté du contrat vendu et jamais dedans : `console2/contract-guildery/releases.ts` (types, `ReleaseCommand`, `ReleasePlanFile`), implémentée par `guildery_gateway/release_models.py` (Pydantic, mêmes noms) et `guildery_gateway/releases.py` (lecture). Le test `test_releases.py` compare les portes, les niveaux, les états et les `unavailable` de ce fichier TypeScript aux modèles Python.

**Annonce** : `Snapshot.features` contient `releases` quand `runtime/console-gh.json` (le cache GitHub que la boucle de `bin/console` écrit) est lisible et porte sa liste. La console l'attend par `providesFeature` (positif seulement, ADR 0012). Sans lui, `/api/releases` et `/api/release/:id` répondent 404 `invalid`.

**Aucun appel réseau** : la passerelle ne lance ni `gh` ni `git fetch`. Elle recharge le cache de la v1 (`gh_cache_load`) puis appelle `release_view` de la v1 sur chaque release : la même fonction sur le même état. La fraîcheur est donc celle de la boucle de la v1 (`CACHE["gh"]`, `gh_at`) ; le calcul est mémorisé 20 s et par mtime du cache et du plan (`TTL_S`).

| Endpoint | Contenu | Source |
|---|---|---|
| `GET /api/releases` | `ReleasesView` : liste ordonnée, `base` (dernière fusionnée), `next` (le numéro que chaque nature prendrait), `unavailable` | cache `gh`, archives, plan |
| `GET /api/release/:id` | `ReleaseDetailView` : `row` + `scope`, `grill`, `build`, `review`, `straighten`, `ci`, `notes`, `ship`, `postmortem`, `facts` | `release_view` (v1), archives |

**Lignes de la liste** : en tête les fusionnées (les 5 dernières archives `bridge/archives/<v>.release.json`), puis les releases en route dans l'ordre de la v1 (`version_key`), puis les planifiées dans l'ordre du plan. Les fusionnées et les releases en route sont `pinned` (on ne les déplace pas). Les lots `auto/` et `deps/` sont des lignes `kind: auto|deps`, sans portes ni type. `type` = `nature_of(version)` de la v1 (x.y.z avec z>0 patch, x.y.0 mineure, x.0.0 majeure ; `next` n'a pas de nature).

**Portes** (`gates_of`, une `GateView` par porte, 10 pour une release) : la v1 dit le niveau par ses contrôles (`ship.checks`, niveaux `ok|info|warn|bad`), la passerelle n'invente rien.

| Porte | `done` quand | `you` quand | Compteurs `done/total` |
|---|---|---|---|
| scope | contrôle `scope` ok (cadrage validé) | sinon | issues couvertes / issues du jalon |
| grill | `gate.open` | questions `stakes: high` sans réponse tranchée (`later` ne tranche pas) | questions à enjeu fort tranchées / total |
| build | `review.integrated` | jamais (`active`) | PR fusionnées / PR |
| review | contrôle `review` ok | constats sans réponse, ou contrôle non ok | constats répondus / constats ; `locked` tant que les PR ne sont pas intégrées et qu'aucune revue n'existe |
| straighten | `straight.checks` sans point ouvert | jamais (`active`) | contrôles en ordre / contrôles |
| ci | dernier `make ci` de release vert (`ci_runs`) | jamais (`active`, `locked` avant revue et mise au carré propres) | 1/1 |
| notes | contrôle `notes` ok | jamais | 1 si ok |
| ship | `merged_main` | `ship.ready` | |
| publish | `merged_main` (l'archive suppose le déploiement) | | `locked` + raison avant : **non modélisé** |
| postmortem | | | toujours `active` : **pas de journal d'incidents** |

Chaque porte porte sa `reason` (le libellé du contrôle de la v1, la raison du grill) pour que l'écran dise pourquoi.

**Écarts avec le prototype de l'artefact (à décider côté écran)**
1. **Le type ne fait pas le numéro.** Le prototype recalcule la version selon l'ordre et le type ; dans Guildery, le nom de la branche est choisi au lancement (`next_number(nature, taken, tags)`) et une release en route a déjà le sien. Une release **planifiée** (sans branche) porte `provisional: true` : son numéro est celui que sa nature prendrait aujourd'hui (`next`), il n'est pas stable.
2. **Pas d'ordre de la file côté v1** : la v1 trie par version. L'ordre des planifiées vient du plan (`operating/release-plan.json`, `ReleasePlanFile`), que la v1 ne lit pas.
3. **Budget** (`$` et jours) : n'existe pas dans la v1 ; porté par le plan, donc `budget` absent jusqu'au premier réglage. `spentUsd` est le coût des sessions de la release (`facts.cost_usd`), pas celui des PR du produit.
4. **Scope** : la v1 a un texte de direction (`release-priorities.json`) et un cadrage validé par le Directeur, pas de priorités classées ni de tailles/coûts par ticket (`scope-priorities`, `scope-estimates` dans `unavailable`).
5. **Grill** : le modèle réel est plus riche que le prototype (tours, thème, responsable, `stakes`, contexte long, approche, options `{key,label,effect}`, recommandation, fil des réponses). Les suggestions « par Product » du prototype sont la `recommendation` ; la discussion avec nouvelles options n'existe pas (le fil est lecture seule).
6. **Revue** : même verdicts (`fix|issue|accept`), mais un constat porte `detail`, `evidence`, `proposal`, `effort`, `recommendation` : pas de diff ni d'écran en preuve par constat (`unavailable` à venir : la v1 ne les produit pas).

**Plan** (`ReleasePlanFile`, `operating/release-plan.json`) : `order` (ids : versions et `p-…`), `budgets` (par id), `planned` (releases sans branche : `id`, `type`, `title`, `direction`, `createdAt`). Lecture seulement pour l'instant ; un type inconnu est ignoré, un id absent de `order` passe après les autres.

**Commandes** (`ReleaseCommand`) : déclarées, **non servies**. `capabilities` reste `["verdict"]`, tout autre `kind` répond `unsupported` (501). Quand elles le seront : `release-plan-*` écrivent le plan (Data, en place, comme `release-priorities.json`) ; `release-direction`, `grill-answer`, `review-answer`, `ship-merge` appellent les actes de la v1 (`/api/priority`, `/api/grill/answer`, `/api/review/answer`, `/api/ship/merge`) en processus, avec les mêmes garde-fous que le verdict (J3).

**Constaté sur l'état vivant (2026-10-30)** : `base` 1.5.1 ; en route `next`, 1.5.2 (patch), 1.6.0 (mineure : 58 questions, 16 constats, 55 PR) ; lots `auto-2026-10-26` et `auto-2026-11-02` ; 5 fusionnées en archive.

## 21. Consommation (`GET /api/consumption`, 2026-10-31-d2)

`consumption.py` : `GET /api/consumption?days=N` (1 à 90, 7 par défaut ; autre chose → 400 `invalid`, `field: "days"`, comme `src/gateway/http.ts` de Debussy) rend `{days, rows}` : une `ConsumptionRow` (`models.py`, calquée sur `contract/consumption.ts`) par session **terminée** de `sessions()` de la v1, **toutes** (governor, review, dept-*, build…, pas seulement les `improve-<id>` de § 10), arrivée depuis `maintenant − N × 24 h` (fenêtre glissante, comme `projectConsumption` de Debussy ; la console demande `2 × période + 1` jours pour cela), les plus anciennes d'abord. Les sessions viennent du snapshot en cache (`SOURCE.pair()`, § 18) : aucun appel ne relit `runtime/sessions`. `consumption` est dans `PRODUCED` (hors `unavailable`) : « Coûts & modèles » et « Échecs » du panneau de contrôle lisent l'historique réel.

| Champ | Source (fiche `runtime/sessions/*.json`) | Règle |
|---|---|---|
| `arrivedAt`, `day` | `started_at` (heure de Paris avec décalage) | converti en UTC « Z » (`clock.iso`), `day` = sa date UTC : un départ à 00:30 Paris est le jour UTC d'avant |
| `context` | | toujours `self` |
| `task` | `thread`, à défaut `role` | le slug tel quel (`proposal-2026-10-31-d2`, `build-1948`, `governor`) |
| `activity` | `usage_split.purpose(role, thread)` (la ventilation du « Coût aujourd'hui » de la v1), puis : | auto-guidage → `orchestration` ; conversation → `discussion` ; release : rôle `shaper*`/`grill*` ou fil `scope-*`/`grill-*` → `cadrage`, rôle `review*`/`release-review*` → `review`, le reste → `production` ; auto-amélioration : `improve-*` → `production`, `dept-ops` sur `proposal-*` → `cadrage`, le reste (le governor sur `proposal-*`) → `inconnu` ; autre (`release-manager-*`, `sync-*`, `restack-*`…) → `inconnu` |
| `model` | `model` | `inconnu` s'il manque |
| `place` | | toujours `local` |
| `durationMs` | `ended_at − started_at` | une fiche sans l'un des deux n'a pas de ligne (la durée est requise) |
| `outcome`, `cause` | `status` | `done` → `ok` ; `failed` → `failed` sans cause ; `lost` → `failed`, cause `lost` ; `stopped` → `stopped`, cause `stopped` ; `running` et tout autre statut : pas de ligne |
| `costUsd`, `turns` | `cost_usd`, `turns` | seulement s'ils sont dans la fiche (une session arrêtée n'en a pas) : jamais 0 supposé |

**Ce qui manque** : `queuedMs` (l'attente avant le départ) et `quota` (la sonde à la fin de la session) : Guildery ne les journalise pas par session, absents. Les jetons ne sont pas une colonne de `ConsumptionRow` (le contrat n'en a pas) : ils sont dans l'`usage` de `/api/sessions` (§ 10). `moteur` et `cloud` ne sont jamais produits.

**Constaté sur l'état vivant (2026-10-31 01:27 Paris, passerelle d'essai :8915 en lecture)** : 7 388 lignes sur 90 jours (141 ms), 1 147 sur 7 (27 ms), 69 sur 1. Sur 7 jours : orchestration 493, review 188, discussion 170, inconnu 128 (`release-manager` 67, governor sur `proposal-*` 29, `sync` 15, `restack` 15), production 109, cadrage 59 ; `ok` 1 053, `failed` 60, `stopped` 34 (aucune avec coût). Somme de `costUsd` par jour de Paris = le « Coût aujourd'hui » de la v1 (`started_at` de Paris, sessions non en cours) au cent près sur les 8 derniers jours (31 octobre : 57,91 $, 30 lignes).

## 22. Courrier du Directeur (lot F1, 2026-10-31)

Avec `DISCORD_OFF`, la console est le seul canal entrant du Directeur (hors terminal) : la v2 a donc lecture ET écriture des asks et des conversations, par les actes de la v1 en processus (aucune règle recopiée).

| Lecture (passerelle, `mail.py`) | Source v1 |
|---|---|
| `GET /api/mail` : `asks.open` (clé, date, question, options, réponse envoyée, relecture demandée, carte du lecteur réduite à du texte borné), `asks.closed` (8), `threads` (60 au plus, archivées après les autres), `recipients` (roster + maestro), `commands` | `parse_asks()`, `messages()`, `read_brief()`, `thread_index()`, `roster()` |
| `GET /api/mail/thread/{id}` : 200 derniers messages, du plus ancien au plus récent, texte borné à 8000, liste des pièces jointes retirée | `messages()`, `conv_settings()` |

| Commande (`release_cmd_mail.py`) | Acte de la v1 | Refus (rien d'écrit) |
|---|---|---|
| `ask-answer` `{key, choice, note?}` : choice A à D, `later`, `other` (note requise) ; note 3000 | `act("/api/ask")`, dans la conversation `ask-<clé>` la plus récente non archivée, sinon une nouvelle horodatée (Paris) | clé, choix, note : 400 `invalid` (+ `field`) ; ask déjà fermée : 409 `conflict` (message de la v1) |
| `ask-brief` `{key, note}` (« Pas assez clair ») : note requise, 2000 | `act("/api/brief")` : `bridge/briefs/<clé>.redo` ; refusée si la relecture est déjà demandée (la v1 n'offre plus le bouton) | note vide ou trop longue : 400 ; relecture déjà demandée : 409 |
| `mail-send` `{to, text, thread?}` : au maestro ou à un département ; texte 4000 | `act("/api/message")` ; sans `thread`, la conversation `dept-<to>` la plus récente non archivée, sinon une nouvelle ; une conversation archivée en est sortie (`/api/conversation`) comme le fait la page | destinataire hors roster, texte vide ou trop long, fil mal formé : 400 |

Garde de doublon de 30 s (même ask/choix/note, même message), session revérifiée à chaque écriture (L4). `MAX_BODY` passe de 4096 à 32768 octets : 4000 caractères échappés en `\uXXXX` en font 24 000 (le plafond de 4096 refusait dès 680 caractères accentués échappés). Console : page `/courrier` « Décisions » (les asks, libellés de la v1), entrée « Décisions » de la barre latérale avec le nombre d'asks sans réponse ; masquée en démo et sur un cœur qui répond 404.

**Page Décisions débranchée (2026-11-03-d7)** : on parle au maestro dans Conversations, seule porte. La barre latérale n'a plus l'entrée « Décisions » ni le badge des asks sans réponse : une ask sans fil `ask-<clé>` n'est pas lisible dans Conversations. `/courrier` redirige vers `/conversations`, et les libellés propres à la page sont retirés de `L.mail`. Restent la passerelle (`GET /api/mail`, `ask-answer`, `ask-brief`, `mail-send`, rien n'y est touché), `useMail` et `utils/mail` (Conversations s'en sert). Une ask se tranche par écrit au maestro, dans une conversation ou dans son fil `ask-<clé>` s'il existe. Le choix A/B en un clic de la carte du lecteur n'a plus d'écran dans la v2.

**Conversations (2026-11-01-d1)** : la page `/conversations` du prototype est réelle pour les fils directs dès que le cœur sert le courrier (sinon « bientôt »). `toThread` / `toMessages` (`app/utils/mail.ts`) mettent `MailThreadRow` / `MailThreadView` à la forme `Thread` / `Message` : `kind: "direct"`, `agent` = nom du destinataire (`recipients`), `answered` (v1 : le dernier message est celui de l'agent et aucun tour ne tourne) = « attend ta réponse » (en tête de liste, badge de l'entrée Conversations), `running` = actif (« <agent> répond… » dans le fil), sinon au repos ; message `me` = à droite. `useConsole` sert ces fils (non archivés ; messages chargés à l'ouverture) et `send` y passe par `mail-send` dans le fil courant, au destinataire du fil ; la liste est relue toutes les 20 s, le fil ouvert toutes les 10 s, `?t=<id>` le garde. « Nouvelle conversation » : un destinataire, un premier message, le fil `dept-<destinataire>-<horodatage de Paris>` (`newThreadId`). Les archivées sont repliées sous la liste. Le drapeau `conversations` reste éteint sur un cœur : dock global et fil de session restent masqués. Pas de non-lus par fil (la v1 ne les tient pas), ni fils de carte ou de session, ni pièces jointes.

**Hors du lot** : pièces jointes (`/api/upload`, second temps), lecture d'un courrier d'agent (`/api/mail?agent&name`, la « Courrier » d'un département), résumer/archiver/réglages d'une conversation (`/api/conversation*`), dictée et lecture à voix haute (servies depuis, § 26). Le chat « maestro » de la v1 est la conversation `dept-governor` : ici, les messages au maestro vont dans `dept-governor-<horodatage>` (une conversation `console`), comme « ＋ Nouvelle » de la v1.

## 23. Interrupteurs (F3, `GET /api/switches` et six commandes, extension Guildery)

Lecture : `GET /api/switches` (`switches.py`) lit les fichiers-drapeaux comme `state()` de la v1 : `operating/PAUSE`, `NO_BUILD`, `NO_VERIFY`, le fichier `DISCORD_OFF_FILE`, l'arrêt dur du quota (`runtime/quota.hardstop`, lecture seule), les lignes de production `lines` (l'auto-amélioration : `operating/NO_IMPROVE`, sa première ligne et son mtime) et `operating/budget.json` (`budget()`). Écriture : `switch-set {name: pause|build|discord|verify, enabled}` = `/api/pause|build|discord|verify` (`enabled` : la chose marche ; « Reprendre » lève aussi l'arrêt dur et réveille le tick), `line-set {line: improve, enabled}` = `/api/improve` (2026-10-31-d16 ; `enabled` : la ligne tourne), `wake` = `/api/wake` (refusé à l'arrêt, comme la page), `quota-reread` = `/api/quota/refresh` (autre nom que le `quota-refresh` du contrat vendu, non servi), `gh-refresh` = `/api/refresh`, `budget-set` = `/api/budget` (un niveau absent est « normal »). Tous par `act()` en processus (`release_cmd_switch.py`) ; ajouts propres : validation stricte, refus sans écriture d'un geste déjà fait (409), doublon de 30 s pour wake, relectures et budget identique. Écran : Réglages › Interrupteurs (`/instance/switches`), confirmation en deux temps pour couper la pause, l'orchestre, les Répétitions et une ligne de production (comme les `confirm()` de la v1). Pas d'interrupteur d'arrêt dur à poser : la v1 n'en a pas.

## 24. Réglages › Général en lecture (`settings-read`, 2026-10-31-d5)

`GET /api/settings/schema` (`SettingsSchemaView`) et `GET /api/settings` (`EffectiveSettingsView`, `manifest: "legacy"`), `settings.py`, modèles de `contract/settings.ts` champ pour champ (`models.py`). `settings-read` est dans `PRODUCED` et dans `Snapshot.features` (une fonctionnalité des Réglages ne vaut que par déclaration positive, `providesFeature`).

- **Clés** : la table `GENERAL`, groupe `general`, dans cet ordre et seules servies : `INSTANCE_NAME`, `INSTANCE_TAGLINE`, `PRODUCT_NAME`, `PRODUCT_PITCH`, `INKLYNE_REPO`, `INKLYNE_DIR`, `RELEASE_NOTES_URL`, `ENGINE_REPO`, `CONSOLE_PORT`, `CONSOLE2_PORT` (`int`), `CONSOLE2_TLS` (`enum` off|auto|on). Chacune `effect: restart`, `layers: [instance]`, `risk: low`, `produced: true`. Aucune n'est un secret ; `MODULES_OFF` (Extensions) et les profils de session (`operating/model-policy.json`) restent hors de cet onglet.
- **Valeur** : `v1.conf(*clés)`, le même bash que la v1 (le `guildery.conf` du code, `GUILDERY_HOME` = l'état, l'environnement de la passerelle) ; `int` rendu en nombre.
- **Provenance** (`layer`, `source`), dans l'ordre où guildery.conf les applique : `instance` « instance.conf:<ligne> » si `instance_conf()` de la v1 pose la clé (sa dernière ligne, celle que bash garde) ; sinon `env` « env <CLÉ> » si la ligne de guildery.conf est en `${CLÉ:-…}` et que l'environnement de la **passerelle** (pas celui de la v1) la pose non vide, la clé listée dans `envOverrides` ; sinon `core` « guildery.conf:<ligne> », la première ligne `^CLÉ=` du guildery.conf du code, trouvée à chaque lecture (jamais un numéro écrit en dur).
- **Lecture seule** : chaque valeur `editable: false, why: "unavailable"` ; rien n'est écrit. La console (`pages/instance/index.vue`, `utils/settings.ts`) rend une ligne par clé (libellé, aide, valeur, source) sur un cœur qui annonce `settings-read` ; sans lui ou si la lecture échoue, « À venir » (avec le message d'erreur), jamais une valeur inventée. Les champs simulés (identifiant, compte attendu, Redémarrer) ne restent qu'en démo.
- **Reste** (cartes à part) : l'écriture (`settings-write`, par l'acte `/api/instance` de la v1, `instance_save`, puis rechargement du module v1 de la passerelle et redémarrage de guildery-console) ; Extensions (`MODULES_OFF`) ; Profils de session.

## 25. Les contextes de production d'une instance (`contexts/<id>.json`, lecture seule)

`production.py`. Une instance déclare chaque contexte de production dans `$INSTANCE_DIR/contexts/<id>.json` (`instances/mauricio/contexts/tempo.json` en est un) ; sans ce dossier (le Guildery), le snapshot est strictement celui d'avant (`contexts` = `self`, mêmes `steps`, mêmes `unavailable`, test `test_without_contexts_folder_the_snapshot_is_what_it_was`).

- **Ce que la passerelle lit** du fichier : `id`, `label`, `workflow.steps[{id, label, waitCause?}]`, `repo.github`, `branches.pr_target`. Le reste (`prepare`, `test`, `never`, `protected_paths`, `board`…) est pour l'instance et le moteur, pas pour la passerelle. Un fichier illisible ou invalide (id, label, étapes) est ignoré avec une ligne de journal (`production what=context-ignored`), jamais une erreur du snapshot.
- **Snapshot** : `contexts = [self, <un par fichier valide>]`, chaque contexte de production avec `steps` (les étapes de son workflow, ses libellés) et, s'il déclare un dépôt, `read` (l'état de sa lecture GitHub, ci-dessous ; extension `contract-guildery/production.ts`, `self` reste `{id, label}`) ; `contexts` et `production-board` sortent de `unavailable` seulement quand au moins un contexte est déclaré (ce ne sont pas des entrées de `features`, qui ne nomme que les fonctionnalités nées après ce champ).
- **Étapes** : le contrat n'a qu'une liste `steps` pour tout le snapshot et la console (`useBoardColumns`) en fait les colonnes des deux boards. `steps` = celles de `self`, plus celles des contextes qu'elles ne connaissent pas, placées après l'étape qui les précède dans le workflow du contexte (Tempo : `review` et `landing` après `building`, `rejected` après `delivered`) ; une étape déjà connue garde son libellé. `board` n'est pas lu (la console range ses colonnes avec `DEFAULT_STACKS`). **Le board de production a la forme de celui d'auto-amélioration** (Directeur, 2026-11-03, proposition d8) : même page (`pages/board/[kind].vue`), mêmes colonnes empilées (`DEFAULT_STACKS`), mêmes cartes ; seules ses étapes (`useBoardColumns`) sont celles du workflow du contexte choisi, avec ses libellés (« PR vers staging », « Livré sur staging »), sans contexte choisi celles qu'emploie au moins un contexte de production, et sa couleur celle du contexte.
- **Cartes** (`context: "<id>"`, `task: "gh-<n>"`) lues sur GitHub avec `gh issue list` et `gh pr list` de la v1 (`v1.load().gh`), jamais d'écriture : issue ouverte -> `framing` ; PR ouverte vers `pr_target` -> `landing` (« PR vers staging ») quand le workflow du contexte a cette étape, sinon `review` ; PR fusionnée vers `pr_target` dans les 14 jours -> `delivered` ; PR fermée non fusionnée (14 jours) -> `rejected`. Une carte n'est posée que si son étape est au workflow du contexte. Titre = celui de l'issue ou de la PR, `publishPr.url` = la PR, l'URL d'une issue dans `description`. 60 cartes au plus par contexte (les plus récentes), chaque commande a `--limit` et un délai de 30 s.
- **Cache** : une lecture vaut 120 s et se fait dans un fil, hors du recalcul du snapshot (qui ne lit que le cache ; le jeton de changement compte les lectures terminées). Un échec passager (délai de 30 s, 5xx, réseau) est retenté une fois après 5 s (`RETRY_S`) avant de conclure ; gh absent, non authentifié ou une sortie illisible, non. En échec, le contexte **garde les cartes de sa dernière lecture réussie** (jamais remplacées par rien) et une ligne de journal (`what=gh-failed`) par lecture. `read` le dit : `pending` (pas encore lue), `ok` (`at`), `stale` (en échec, les cartes sont celles de `at` ; `failedAt`, `reason`), `failed` (jamais réussie : aucune carte ; `failedAt`, `reason`). La raison est en clair (« GitHub n'a pas répondu en 30 s », « GitHub répond 504 », « GitHub injoignable (réseau) », « gh n'est pas authentifié », « gh introuvable sur cette machine »). Le board de production l'affiche en bandeau (`readBanner`, `utils/cards.ts`) : « Tempo : GitHub ne répond pas — dernières cartes de 12:30 (GitHub répond 504, 12:41) », ou « aucune carte lue » à froid. La ligne de la page Releases reste `locked` « lecture GitHub indisponible » tant que la lecture est en échec.
- **Commandes** : ces cartes n'ont aucune commande. Un verdict, `close` ou `retry` sur `gh-<n>` répond `invalid` (« amélioration introuvable ») ou `unsupported`. `GET /api/card/gh-<n>` : 404 (pas de détail).
- **Idées dans un contexte** (tranche A) : `problem` accepte `self` ou un contexte déclaré (sinon `invalid`). L'idée est écrite comme celle de `self` (message à AIOps) avec la clé `card_context: <id>` et une phrase qui dit de la cadrer pour ce produit ; `improvements()` la recopie en `context` (celle de l'idée, sinon celle de la proposition, `""` = Guildery) et `card_view` la sert : la carte est une vraie carte de la v1 (id `improve-…`, mêmes étapes, même fiche) rangée sur le board de ce contexte, à côté des cartes `gh-<n>` lues sur GitHub. **La fin du build** (tranche B, `production.adopted`, `steps.pr_of`) : une carte native d'un contexte dont une PR du contexte a pour branche son id (`<id>` ou `<id>-…`, la convention de `bin/build`) prend l'étape de cette PR : ouverte -> `landing` (avec `publishPr` et `awaitingMerge`), fusionnée -> `delivered`, fermée sans fusion -> `rejected`, à condition que l'étape soit au workflow du contexte ; `since` est la date de la PR. Une carte fermée par le Directeur reste fermée. La carte `gh-<n>` de cette même PR n'est plus listée (une seule carte), et un verdict sur une carte à `landing` répond 409 comme sur une carte en construction. Les PR sont lues avec leur `headRefName` par les mêmes appels `gh` et le même cache (120 s) ; la lecture du cache précède le calcul des vues. **La construction** (Go sur une carte de contexte, `governor.md`) : le governor crée l'issue dans le dépôt du contexte (ou prend celle de la proposition), la note dans la proposition (`issue`), puis lance `bin/build <issue> <id>-<slug> <spécialiste>` (mode livraison : branche coupée de la base, PR vers la base, jamais de fusion). `improvements()` retrouve la session `build-<issue>` de la carte par ce `issue` (une carte `self` n'a pas ce raccord) : `building` tant qu'elle tourne, `go-sent` « construction terminée : la PR vers la base n'est pas ouverte » ensuite, jamais « en attente de bin/land » ; `landing`/`delivered` viennent de la PR (ci-dessus). Limite : la page de la session `build-<issue>` n'est pas exposée par `/api/sessions` (seules les `improve-<id>` le sont). Pas encore : le cadrage ne tourne pas dans le dépôt du produit, et la consigne du governor n'a pas été jouée sur un vrai Go.

**La page Releases, une ligne par contexte** (extension `contract-guildery/releases.ts`, qui est à Guildery : pas un écart de `contract/`). `ReleasesView.production` (absent sans contexte, le `rev` d'avant est inchangé) porte une `ProductionLineView` par contexte (`ctx-<id>`) : son train, étape par étape. Le train est le bloc `train` du fichier de contexte, liste ordonnée `{id, label, kind: work|pr|base|promotion, manual?, reason?}` (absent ou invalide : `work`, `pr` vers la base, `base`). Chaque étape est dite par les cartes lues sur GitHub (mêmes caches et plafonds) : `work` = issues ouvertes (`active`), `pr` = PR ouvertes vers la base (`you` si `manual` ou si le contexte a `merge: manual`, sinon `active`), `base` = PR fusionnées en 14 jours (`done`, compte et date de la dernière), `promotion` = toujours `locked`, avec la `reason` du fichier : jamais déduite ni simulée. Lecture GitHub pas faite ou en échec : les étapes sont `locked` avec la raison. `releases` est annoncé dès qu'un contexte est déclaré, même sans cache de la v1 ; `/api/release/ctx-<id>` répond 404 (pas de détail). La console (`pages/releases/index.vue`) montre ce bloc même sans release, et la cadence et les chiffres ne s'affichent que s'il y a des releases.

## 26. L'extension Voix (dictée et lecture à voix haute)

Module `voix` de `operating/modules.json` (ses fichiers y sont listés). Le code est dans le paquet, sans HTTP : `guildery.service.voice` (`Voice` : `transcribe`, `speak_request`, `speak` — un itérateur de morceaux WAV —, `warm` ; `Refused(status, msg)` avant le premier morceau, `Cut` après), `guildery.repository.voice` (les workers Whisper et Piper, le process d'une lecture) et `guildery.domain.speakable` (texte lisible, lexique). La v1 garde sa copie, elle est retirée du service.

- **Passerelle** : `POST /api/voice/transcribe` (l'audio en corps, `?partial=1&from=<s>`), `/api/voice/warm` (204), `/api/voice/speak` (un WAV en flux). Mêmes gardes que `/api/command` (`guard_write` : pas d'Origin, Host local, IP et accès, session revérifiée), faites avant de lire le corps ; seul le Content-Type change (l'audio n'est pas du JSON). Le texte lu d'un message est relu sur le disque de la console (`voice.message_body`, par `Talk.messages`), jamais le texte de la page. Les refus sont `{error}` + statut, comme la v1.
- **Snapshot** : `features` nomme `voice` quand `bin/voice` est dans le code lu. Installée ou non (`bin/voice setup`), le premier appel le dit (503).
- **BFF** : `server/gateway/relay-voice.ts` (chemin, requête et tailles validés avant l'appel, login et adresse transmis, flux relayé tel quel) et trois routes `server/api/voice/*.post.ts`. Le garde CSRF laisse la dictée poster `audio/*` (`BINARY_POSTS`), l'Origin et le marqueur restent exigés.
- **Page** : `VoiceMic` (dicter dans un brouillon : le fil de discussion et « Nouvelle tâche »), `VoiceSpeak` (« Écouter » sur les messages de Guildery des fils du courrier), `useVoice`, `utils/voice.ts` (le flux WAV coupé en échantillons jouables, testé).
- **Hors du lot** : la dictée en direct (passes partielles), le choix des trois voix, la pastille de lecture, le mode conversation vocale (la v1 seule).
- **Diagnostic avec un agent** (Réglages › Extensions, quand la voix n'est pas installée) : « Diagnostiquer avec un agent » ouvre une conversation par `mail-send` dans un nouveau fil `dept-<agent>-<horodatage>`, puis ouvre Conversations dessus. L'agent est AIOps (`ops`) s'il est dans les destinataires du courrier, sinon le Maestro (`governor`) : Mauricio n'a que lui (`diagnosisAgent`). Le premier message (`utils/voiceDiagnosis.ts`) porte l'état de `bin/voice status`, le GPU, le dossier et la fin de la sortie de l'installation (journal : `runtime/logs/voice-setup.log`) et demande la cause. Un agent de département lit et conseille, il n'installe rien (`operating/prompts/department.md`) : AIOps rend une carte d'auto-amélioration ou les commandes exactes. Le Maestro lance des sessions : il peut faire corriger, mais pas sans accord pour un téléchargement de plusieurs Go.
- **Un worker par processus** : la passerelle a ses workers résidents ; chacun lâche le GPU après 10 min sans requête.

## 27. La section de la barre déclarée par l'instance (`operating/sidebar.json`, proposition 2026-11-04-d1)

Directeur, 2026-11-04 : le chapeau « Production » de la barre est entièrement configurable par l'instance, pas déduit des contextes déclarés. `sidebar.py`, lecture seule.

- **Le fichier** : `$INSTANCE_DIR/operating/sidebar.json` (`instances/mauricio/operating/sidebar.json`) = `{title, icon?, links}`. `title` : 1 à 40 caractères ; `icon` : une icône Lucide `i-lucide-…` (défaut `i-lucide-factory`) ; `links` : 1 à 12 liens, chacun `{label, context}` (le board de production de ce contexte, `contexts/<id>.json`) ou `{label, to}` (une page de la console, un chemin `/…`, jamais une autre origine). Ajouter un contexte = une ligne dans `links`.
- **Invalide = absent** : pas de fichier, JSON illisible, champ manquant ou hors bornes, lien avec ni ou les deux de `context`/`to`, `to` hors de la console : rien n'est servi ni annoncé, la barre est celle d'avant. Un lien vers un contexte non déclaré (ou `self`) est écarté, seul (il ouvrirait un board non filtré) ; sans lien restant, rien n'est servi. Chaque refus fait une ligne de journal (`sidebar what=invalid|link-dropped`), une fois par version du fichier.
- **Annonce et service** : `Snapshot.features` nomme `sidebar` quand le fichier vaut quelque chose (state.py ; le jeton du snapshot compte le fichier, une modification se voit au recalcul suivant). La section elle-même est servie dans `GET /api/extensions` (`ExtensionsView.sidebar`, `contract-guildery/extensions.ts`), déjà relayé par la console : aucune route ni aucun champ du contrat vendu. Un lien de contexte y est résolu en `to: "/board/production?context=<id>"` et garde `context`.
- **Console** (`AppSidebar.vue`) : la section est lue quand `features` l'annonce (et retirée quand il ne l'annonce plus) ; elle prend la place de « Releases » dans le Flux (la page `/releases` reste une route, et l'instance peut la remettre dans ses liens). Dépliable, dépliée par défaut (cookie `debussy-sidebar-section`), dépliée d'office sur la page d'un de ses liens ; un lien de contexte porte la pastille de couleur du contexte et le nombre de ses cartes qui attendent l'humain. Barre repliée : l'icône seule, qui mène au premier lien.
- **Le contexte dans l'URL** (`pages/board/[kind].vue`) : `?context=<id>` d'un contexte connu filtre le board de production, à l'ouverture et à chaque lien suivi, y compris quand le snapshot n'arrive qu'après la page (la préférence `debussy-context` ne lisait le paramètre qu'à sa création, et seulement pour un contexte déjà connu ; la capture montre qu'un chargement direct suffisait déjà) ; changé au sélecteur, l'URL suit, un rechargement garde le même board.
- **Tests** : `gateway/tests/test_sidebar.py` (sans fichier, le snapshot et les extensions sont ceux d'avant ; un lien de contexte ; Data en une ligne et un lien de page ; un contexte non déclaré écarté ; onze fichiers invalides, barre d'avant).
