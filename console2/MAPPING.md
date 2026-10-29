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
| `dropped` | idée déposée, AIOps la cadre | à cadrer |
| `framed` | cadrée, attend le Director | à décider |
| `building` | Go donné, en file / en cours / reprise | en cours |
| `landed` | atterrie (`landed_at`) | livrée |
| `closed` | fermée ou expirée | fermée |

Libellés dans `console2/app/utils/labels.ts` uniquement. Le `why` de la v1 (« Go en file : pool plein », « recadrage demandé à AIOps »…) alimente `StepView.waitCause`.

## 3. Champs de `CardView`

| Champ contrat | Source Guildery | Décision |
|---|---|---|
| `task` | `id` de la proposition (`2026-10-08-d21`) | dispo |
| `context` | `"self"` | dispo (constante) |
| `step` | `stage` ci-dessus | dispo |
| `since` | `since` (idée : `idea.at` ; sinon fin de semaine de cadrage) | dispo |
| `title` / `description` | `title` / `problem` | dispo |
| `framing` | `change`, `expected_effect`, `size`, `risk`, `files`, `evidence` → `fields` ; `status` d'après `reply.answer` | dispo, mapping des `status` à fixer |
| `theme` | `theme` (thèmes de `read_themes()`) | dispo |
| `session` / `where` | `run.id` ; `where` = local | dispo si `run` |
| `pr` | `pr` des instances (`instance_pr`) | partiel : seulement les cartes d'instance |
| `deliveryMs` | `run.started_at` → `done_at` | dispo pour `landed` |
| `rev` | hash du contenu de la carte | à calculer |
| `blocked` / `stopped` | `building` + `run.status` in failed/lost/stopped | dispo |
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

- **Réutiliser `improvements()`** : elle dépend de `messages()`, `sessions()`, `landed_at`, `last_land_ok`, `read_themes`, `read_modules`, `roster`. `bin/console` n'a pas d'extension `.py` (chargement par `SourceFileLoader`) ; à vérifier : import sans lancer le serveur ni écrire, et sous Python 3.14 (`pty`, `termios`, `ssl`).
- `uv` 0.9.21 et Python 3.14.2 sont présents ; `fastapi` n'est installé nulle part (il vient du projet `uv`).
- Sessions (`/api/sessions`, `/api/session/:id`) : `runtime/sessions/*.json` ; mapping de `SessionView` non lu.
- Détail d'une carte (`CardDetailView`, 169 lignes) : quelles sections la v1 peut fournir (preuve `improve_proof`, rapport `REPORT_RE`) — à lire.
- `pnpm` absent de la machine ; Node 24.22 présent.
- `rev` strictement croissante du snapshot qui « suit le contenu » : définir (hash du contenu → compteur persisté ?).
