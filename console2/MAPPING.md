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
| `building` | Go donné, en file / en cours / reprise | `building` (« Construction ») |
| `landed` | atterrie (`landed_at`) | `delivered` (« Livrée ») |
| `closed` | fermée ou expirée | `closed` (« Fermée ») |

**Révisé en A3** : les ids d'étape sont ceux de Debussy, pas des ids propres. La console Nuxt les connaît en dur
(`app/utils/boardModel.ts` `DEFAULT_STACKS`, `cards.ts` `STEP_HINTS`, règle « needs-you » sur `awaiting-verdict`) ; des ids
« à-cadrer » casseraient le regroupement du board. Les libellés de `steps[].label` sont ceux de la passerelle ; la console peut
les surcharger via `labels.ts`. `rejected` et `review`/`landing` n'existent pas dans `steps` : la v1 ne sépare pas « refusée » de
« fermée » (`closed` couvre `close` du Director et l'expiration sans Go), ni revue et atterrissage de la construction.
`StepView.waitCause` est un attribut de l'étape (qui attend), pas le `why` de la carte : le `why` v1 n'est pas exposé.

Libellés dans `console2/app/utils/labels.ts` uniquement. Le `why` de la v1 (« Go en file : pool plein », « recadrage demandé à AIOps »…) alimente `StepView.waitCause`.

## 3. Champs de `CardView`

| Champ contrat | Source Guildery | Décision |
|---|---|---|
| `task` | `id` de la proposition (`2026-10-08-d21`) | dispo |
| `context` | `"self"` | dispo (constante) |
| `step` | `stage` ci-dessus | dispo |
| `since` | entrée dans l'étape courante : `dropped_at` (framing), `framed_at` (awaiting-verdict), `run.started_at` ou date du Go (building), `done_at` (delivered/closed) ; en UTC « Z » (la v1 donne l'heure de Paris) | dispo |
| `title` / `description` | `title` / `problem` | dispo |
| `framing` | `version` = 1 + nombre de réponses `reframe` ; `fields` : trigger (texte de l'idée), problem, evidence, change, expectedEffect, risk, size, files, kind, scope, theme (libellé) ; `status` : building/landed → `validated`, closed+`close` → `rejected`, `reframe` postérieur au cadrage → `adjusting`, sinon `awaiting-verdict` ; `note` = la note du Director (reframe/later/close). Absent pour une idée non cadrée | dispo (A3) |
| `theme` | le **libellé** du thème (la console affiche `card.theme` tel quel, `boardModel.ts`) | dispo |
| `session` / `where` | `run.id` ; `where` = local | dispo si `run` |
| `pr` | `pr` des instances (`instance_pr`) | partiel : seulement les cartes d'instance |
| `deliveryMs` | du Go (`reply.at`, sinon `run.started_at`) à `done_at`, comme le contrat (« du go à l'atterrissage ») | dispo pour `landed` |
| `rev` | sha1 (16 hex) du dict `improvements()` de la carte, sans `age_h` (jamais l'horloge) | dispo (A3) |
| `blocked` | `building` + `run.status` in failed/lost/stopped → `{kind: delivery, reason, at: run.ended_at}` | dispo ; `stopped` non produit (même information) |
| `testQueue`, `publishPr`, `awaitingMerge`, `unpublished` | aucune | absent (ne pas simuler) |

## 4. Verdicts (J3)

| Debussy | Guildery (`answer`) | Note |
|---|---|---|
| `validate` | `go` | refusé si `NO_IMPROVE` existe |
| `adjust` | `reframe` | note obligatoire des deux côtés |
| `reject` | `close` | — |
| (aucun) | `later` | décidé : `unsupported` |

Refus à reproduire par appel, pas par copie : `dropped` ne reçoit que `close` ; `landed`/`closed` refusent tout.
Chemin retenu (décision du Director) : la passerelle appelle `POST /api/proposal` de la v1 (:8905). La v1 doit tourner pour J3.

## 5. `unavailable` (tout ce qui n'est pas dans les 4 écrans)

home, control, conversations, réglages, chat dock, incidents, quota, consommation, agents-switch, host détaillé : masqués via `unavailable`, pas simulés. À confirmer champ par champ contre `contract/features.ts` en J1.

## 6. Décisions du Director (2026-10-29)

- **Passerelle** : Python 3.14, FastAPI + uvicorn (`--reload` en développement), projet `uv` dans `console2/gateway/` ; `bin/gateway` est le lanceur. Hôte 127.0.0.1, port 8910.
- **Contrat** : la référence reste le TypeScript de Debussy (vendu en `console2/contract/`). Les modèles Pydantic l'implémentent, ils ne le définissent pas ; la conformité se prouve par le test de contrat de Debussy rejoué contre la passerelle.
- **Tests** : `tests/gateway*` reste du `unittest` sous `python3` 3.12 (hermétique), qui lance `uv run pytest` en sous-processus ; `bin/test` et `bin/land` ne changent pas.
- **Go (J3)** : `POST /api/proposal` de la v1 (:8905). `later` → `unsupported`.
- **Découpage** : deux pistes parallèles. A = passerelle (lit `GUILDERY_STATE_HOME`, `/api/state`, `/api/host`, puis stream/card/sessions). B = copie de la console Nuxt en mock sur :3100 (nécessite `pnpm`). Jonction : B branchée sur A.

## 7. Points ouverts

- ~~Réutiliser `improvements()`~~ : **résolu en A2** (§ 8). Import propre sous Python 3.14.
- `uv` 0.9.21 et Python 3.14.2 présents ; `fastapi` vient du projet `uv` (`console2/gateway/uv.lock`).
- Sessions (`/api/sessions`, `/api/session/:id`) et détail de carte (`/api/card/:id`) : A4, pas encore lus.
- `pnpm` absent de la machine ; Node 24.22 présent.
- **`brand`** : non produit. Sans lui la console garde le nom et l'icône de Debussy ; un `BrandView` `{name, icon}` demande une icône servie (décision B / Director).
- **`agents`** : produit, d'après `operating/PAUSE` (`suspended` depuis son mtime). `agents-switch` reste dans `unavailable` (le commutateur est une commande : J3 au mieux). Si la console affiche l'état seulement d'après `agents`, il sera juste ; à confirmer côté B.
- **`incidents`** : `[]` (champ requis). Guildery n'a pas les incidents de Debussy (`framing-iterations`, `slow-delivery`…) ; aucune règle n'est inventée. `stats`, `quota`, `settings`, `versions` (vide) : non produits.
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
- **Pièges** : (1) `conf()` source le `guildery.conf` de l'arbre du code avec `GUILDERY_HOME` de l'environnement : `v1.load()` pose donc `GUILDERY_HOME=<état>` avant le chargement (sinon `INSTANCE_DIR`, budget, workers viendraient du worktree vide). (2) `landed_at` appelle `git -C HOME log` pour les cartes d'avant le 2026-10-03 : lecture seule, sur l'état. (3) Caches module (`_LANDED`, `_LAND_OK`) : conservés d'un appel à l'autre, c'est voulu. (4) Les effets de bord d'écriture (`write_inbox`, `save_settings`…) existent dans le module mais la passerelle n'en appelle aucun.
- **Contrôle de parité avec la v1** : la passerelle appelle la même fonction (`improvements(messages(), sessions())`) sur le même état, donc les mêmes cartes. Vérifié contre le vrai état (2026-10-29) : 301 cartes, `landed` 276, `framed` 14, `closed` 9, `dropped` 1, `building` 1 ; le snapshot en tire `delivered` 276, `awaiting-verdict` 14, `closed` 9, `framing` 1, `building` 1. La v1 vivante (https :8905) exige un login : pas de comparaison par HTTP.

### Circuit du go (pour J3)

1. `POST /api/proposal {id, answer, note?}` (`bin/console` l. 6682) revalide : carte connue (`improvements()`), réponse ∈ go/later/reframe/close, `NO_IMPROVE` bloque go et reframe, note obligatoire pour reframe, `dropped` n'accepte que close, `landed`/`closed` refusent tout.
2. `write_inbox(meta, body)` (l. 6508) écrit **`bridge/inbox/<UTC stamp>-director.md`** (frontmatter `from: director`, `via: console`, `to: governor` — `to: ops` pour reframe —, `proposal: <id>`, `answer: <go|…>`, `thread: proposal-<id>`, `channel: console`, `message_id`, `at`), via un `.part` caché puis `os.replace` (le tick ne lit que `*.md`). Puis `wake()` lance `guildery-tick.service` en détaché.
3. `bin/tick` (étape 2) route chaque `bridge/inbox/*.md` vers la boîte de son agent : `bridge/inbox/to-governor/` ; puis le fichier passe en `processed/` une fois traité.
4. Le **governor** (une session LLM, `operating/prompts/governor.md` § *Improvements*, l. ~861) lit le message : sur `answer: go` il lance `bin/guildery spawn improve-<id>` (refusé si `operating/NO_IMPROVE`, mis dans `runtime/improve-queue/<id>` si le pool est plein, `IMPROVE_MAX`/`POOL_MAX` de `guildery.conf`), qui crée la session `improve-<id>` dans `runtime/sessions/`. Le go est donc **asynchrone** : la v1 le voit comme `building` « Go en attente du maestro » (message pas encore `handled`) puis « Go transmis », puis la session.
5. Conséquence pour J3 : la passerelle ne doit pas écrire dans `bridge/inbox/` elle-même (règle « ne jamais réimplémenter la règle ») ; elle appelle `POST /api/proposal` de la v1 (décision du Director). Le reçu `Receipt.rev` devra être la rev du snapshot après écriture.
