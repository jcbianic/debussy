# Audit de la dette technique : releases 1.3.10, 1.3.11, 1.3.12

Tech, 2026-10-06, mis à jour le 2026-10-07 (21:25Z). Sources : les trois revues
de release (dernière ronde : 1.3.10 r3, 1.3.11 r4, 1.3.12 r8),
`docs/architecture/metrics-history.md` sur `main`,
`scripts/loc-history/pr_metrics.py` et le `Makefile` d'inklyne, l'état des
issues de suivi (2026-10-07, 21:25Z), `git log v1.3.9..origin/main`, les PR
fusionnées sur `release/1.3.10`, `release/1.3.11` et `release/1.3.12`.

## En bref
- **La dette est bien repérée.** Chaque revue liste ce que la release ajoute et
  retire, et chaque constat suivi a son issue : 21 suivis des trois revues, plus
  3 issues de découpe nées du grill 1.3.13 (q19).
- **Elle n'est pas payée au fil de l'eau.** À la fusion de 1.3.12 (06/10,
  13:27Z), aucune de ces 24 issues n'était fermée. Elles s'empilent, puis partent
  en bloc dans une release de rattrapage : 1.3.13 (« qualité technique,
  iso-fonctionnel ») en prend 4, 1.3.14 (« tous les follow-up », périmètre validé
  le 07/10) 18, et 2 n'ont pas de milestone.
- **Les stocks ne se dégradent pas, mais ne baissent pas.** 27 fonctions
  au-dessus de CCN 15, 86 fichiers backend au-dessus de 600 lignes, 87 fichiers
  frontend au-dessus de 500 : stables depuis 1.3.8. Le cliquet empêche les
  nouveaux franchissements, pas la croissance de ce qui est déjà au-dessus ni la
  montée jusqu'au plafond.
- **La famille la plus chère : la règle tenue en double à la main.** Elle produit
  des bugs avant d'être remboursée (#2057 puis #2255, #2196, f22 puis #2241).
- **Ce qui marche : le plafond de taille des PR**, parce qu'il est mesuré sur
  chaque PR, montré au Director et bloquant sans dérogation écrite. PR au-dessus
  de 400 lignes ajoutées : 10 sur 24 en 1.3.10 (lot de durcissement, dérogé),
  1 sur 20 en 1.3.11, 0 sur 32 en 1.3.12.

## 1. Bilan par release

| | 1.3.10 | 1.3.11 | 1.3.12 |
|---|---|---|---|
| Lignes de dette ajoutées / retirées (revue) | 10 / 9 | 11 / 9 | 19 / 17 |
| Code applicatif backend | −187 | +28 | +34 |
| Code applicatif frontend | +466 | +244 | +126 |
| Tests backend / frontend | +1 676 / +1 330 | +180 / +1 050 | −113 / +1 662 |
| Fonctions CCN > 15 (stock) | 27 | 27 | 27 |
| Fonctions montées vers le plafond | `coerceStored` 12 → 15 | aucune | `get_by_user` 13 → 15, `_get_story_collection_counts` 6 → 12 |
| Fichiers BE > 600 / FE > 500 (stock) | 86 / 86 | 86 / 87 | 86 / 87 |
| Fichiers déjà trop gros qui grossissent | `composition_annotations.py` 781 → 926, `annotations/composition.py` 1 697 → 1 742, `ai_coach/repositories.py` 1 280 → 1 315 | aucun | `repositories_project.py` 1 261 → 1 285 |
| Seuils franchis | gabarit `MarginsEntitiesPanel.vue` 198 → 209 | `training/index.vue` 498 → 516, gabarit `EditorAnnotationsPanel.vue` 196 → 203 | aucun |
| PR > 400 lignes ajoutées (GitHub, tout compris) | 10 / 24 (dérogation) | 1 / 20 | 0 / 32 |
| Rondes rouges du `make ci` final | aucun run enregistré à la revue | aucun run enregistré à la revue | 3 / 3 (#2230, #2236, #2250) |
| Fichiers `.scopes/` arrivés sur `main` | 16 | 20 (+1 833 lignes) | 30 (+2 099 lignes) |
| Reverts | 0 | 0 | 0 |

La ligne de métriques de 1.3.12 est encore « en préparation » (pas de tag
v1.3.12) : Δ nul sur la complexité et la taille par rapport à v1.3.11.

## 2. La dette relevée, par famille

### A. Une règle tenue en double, synchronisée à la main (la plus chère)
- **Clés d'acteur des notifications.** `_ACTOR_KEY_BY_TYPE` à côté de
  `_extract_actor_id`, « déjà en désaccord » (1.3.11 f7, #2057). Devenu le bug
  « Un pair vous a relu » (corrigé en 1.3.13 par #2215), puis le bug frère
  `responder_id` trouvé aujourd'hui (#2255).
- **Règle Reprendre** en Python (`_resume_node_id`) et en TypeScript
  (`pickResumeStory`), tenue par deux commentaires de contrat : elle diverge déjà
  sur les égalités d'`order_index` (1.3.12 f21, #2196).
- **Longueur minimale des noms**, tenue en quatre endroits : « Ode » refusé
  (1.3.11 f22). Corrigée pour les projets (#2175, #2203), puis titres de pièce à
  1 caractère dans la barre latérale, 2 dans les réglages et à la création, 1 au
  serveur (1.3.12 f39, #2241). Une 2e constante client épinglée par commentaire
  au `min_length` du backend (`STORY_TITLE_MIN_LENGTH`).
- **Deux chemins d'écriture de paragraphe** (`StoryService`, `NodeService`) :
  relevés en 1.3.11 (f5, #2068) et de nouveau en 1.3.12 (f7, #2055). Deux issues
  pour le même chantier, toutes deux en 1.3.14.
- Quatre listes de pages publiques (#2056, sans milestone), deux lecteurs des
  erreurs 422 (#2058), `overflow-x-clip` recopié sur dix pages avec une liste
  `PAGES` tenue à la main (#2223), plein écran de la modale des échelons dérivé
  trois fois (1.3.12 f16, sans issue), mock de `useBreakpoints` passé de 9 à 12
  copies (#2225).

### B. Des fichiers déjà trop gros qui grossissent encore
Quatre fichiers Python au-dessus de 600 lignes ont grossi (tableau, § 1).
`repositories_project.py` (+24) l'a fait sans avertissement : `pr_metrics.py`
n'avertit qu'à partir de +30 lignes (`PY_GROWTH_FLOOR`). Trois fichiers Vue ont
franchi un seuil. Les découpes sont en issue (#2043, #2044, #2045, 1.3.14) ; la
seule faite, #2018 en 1.3.13, a ramené `composition_annotations.py` de 926 à 586
lignes : la découpe marche quand elle est planifiée.

### C. Une complexité qui monte jusqu'au plafond
`coerceStored` 12 → 15 « sans justification » (revue 1.3.10), `get_by_user`
13 → 15 (#2222), `_get_story_collection_counts` 6 → 12. Le cliquet bloque
au-dessus de 15 ; il laisse monter jusqu'à 15.

### D. Du code mort laissé par une PR
`APP_ONLY_ROUTE_REGEX` sans appelant (1.3.11 f26, rangé dans #2056), garde
`hasAppliedInitialSelection` et sa spec vide (#2067), cinq `addInitScript` e2e
devenus inutiles (#2032, payé en 1.3.13), import de `stories` au niveau module
contre la convention du fichier (#2218).

### E. Dette de tests (tranche de QA, nommée ici pour le bilan)
Sélecteur « premier dialog visible » : 31 occurrences dont 19 parcours
e2e-live (1.3.12 f46) ; épingles de classes et mocks recopiés (#2225) ; texte
des prompts IA figé dans environ 137 assertions (#2020, #2184) ; câblages sans
test (#2019, #2157) ; fixture e2e de 350 lignes (#2021).

### F. Outillage du gate et du dev
Le `make ci` sème la base de dev qu'il réutilise, suppressions comprises
(1.3.12 f41) ; plugin Nitro de diagnostic dans le bundle de prod (#2216) ; copie
du garde `isPathInScope` interne de Nitro dans le proxy local (#2231) ; undici de
jsdom (f37, sans issue) ; dépendance aux internes privés de vitest
(`core/tests/worker-reuse.ts`, #2072) ; capture « writeroom » cassée (f43, sans
issue).

### G. Volume documentaire
`.scopes/` : 68 → 135 fichiers sur `main` entre v1.3.9 et 1.3.12 (+5 409
lignes), 15 de plus avec 1.3.13. C'est la convention du dépôt, mais rien ne les
retire, alors que `docs/plans/` l'est (DoD 9).

## 3. Où en est le remboursement
24 issues : 21 suivis des trois revues et 3 découpes (grill 1.3.13 q19). À la
fusion de 1.3.12 : 0 fermée. Toujours 0 le 07/10 au soir : GitHub ne ferme une
issue qu'à la fusion de sa release dans `main`, et 1.3.13 n'y est pas encore.

| Où | Issues |
|---|---|
| 1.3.13 (en cours) | #2018, #2020, #2032, #2057 |
| 1.3.14 (périmètre validé le 07/10, 37 issues) | #2019, #2043, #2044, #2045, #2055, #2058, #2067, #2068, #2196, #2197, #2218, #2222, #2223, #2224, #2225, #2226, #2234, #2241 |
| Sans milestone | #2021, #2056 |
| Constats de 1.3.12 sans issue | f16, f37, f43 |

Le flux est en dents de scie : trois releases accumulent, deux rattrapent. Ça
tient une fois. La prochaine série de fonctionnalités (1.4.0) recommence à
accumuler si rien ne change dans le flux.

Depuis le 07/10, deux routines auto travaillent aussi sur le code applicatif
(`backend-layers`, `frontend-factorisation`, lot `auto/2026-10-12`). Elles
paient du stock hors release ; elles n'empêchent pas une PR de release d'en
ajouter.

## 4. Pourquoi ça glisse
1. **Le cliquet est un avis, et il arrive tard.** `make pr-metrics` n'est pas
   dans `ci-fast`, la seule porte des PR. Le blocage CCN > 15 n'existe qu'en
   `--strict`, qu'aucune porte ne lance. Les seuils de taille « never block »
   (`pr_metrics.py`). `find-mutualization` ne tourne qu'à la revue de release. Le
   builder liste ses avertissements, le relecteur les voit, rien ne l'oblige à
   les refuser : `coerceStored` est entré à 15 sans justification.
2. **Le cliquet protège le seuil, pas le stock.** Un fichier déjà au-dessus peut
   grossir (en Python, avertissement à partir de +30 lignes seulement), une
   fonction peut monter jusqu'à 15. Les stocks (27, 86, 87) ne bougent pas
   depuis 1.3.8.
3. **Le gel du périmètre renvoie la dette sans dire où.** Le gel après la revue
   (norme 1.3.10 n° 1) est voulu ; mais aucune règle ne dit quelle release
   reprend un suivi : il attend une release de rattrapage.
4. **La copie d'une règle naît dans une PR et n'est vue qu'après.** Rien ne
   contrôle, dans la PR qui la crée, qu'une deuxième source apparaît.
5. **Le KPI « taux de revert » ne mesure rien ici** : 0 revert depuis v1.3.9
   (squash, corrections par une nouvelle PR).

## 5. Propositions

### P1. Le cliquet dans la porte, ses avertissements traités comme la taille (L5, DoD 6)
**Outil (inklyne, petit).** `ci-fast` lance `pr-metrics --strict` contre la
base de la PR : toute fonction nouvelle ou aggravée au-dessus de CCN 15 rend la
porte rouge. La boîte de taille de la PR affiche aussi les avertissements de
`pr-metrics`. Le plancher Python de +30 lignes passe à toute croissance d'un
fichier déjà au-dessus de 600.

**Norme, diff de DoD 6 :**
> 6. **Ratchets:** no new function above CCN 15 (`make ci-fast` blocks it).
> Every `make pr-metrics` warning (a function new or worsened above CCN 10, a
> file new, crossing or still growing above its size threshold) is justified in
> the PR body, in a `## Cliquets` section: why, and the follow-up issue when one
> is due. An unjustified warning is a reviewer `blocker`.

**Preuve.** `coerceStored` 12 → 15 et `get_by_user` 13 → 15 entrés sans
justification ; quatre fichiers Python déjà trop gros ont grossi, trois fichiers
Vue ont franchi un seuil, en trois releases.
**Effet attendu.** Le mécanisme du plafond de taille (mesure visible, blocage
sans dérogation écrite), qui a fait passer les PR trop grosses de 10/24 à 0/32.
**Antécédent.** La règle « un fichier de plus de 600 lignes qui grossit se
justifie » a été proposée au comité du 02/10 et non retenue (option A). Je la
repropose sous une forme plus légère (justifier, pas interdire), avec la preuve
de 1.3.11 et 1.3.12 depuis.

### P2. Une règle, une source (L4)
**Norme, à ajouter à `.claude/CLAUDE.md` d'inklyne :**
> A business rule (a limit, an eligibility, a list of routes, a key map) has
> one source. If backend and frontend both need it, the backend exposes it
> (schema, endpoint or generated constant) or one shared table drives a contract
> test on both sides. A PR that creates a second copy kept in sync by hand or by
> a comment fixes it in the same PR: reviewers raise it as a `should` that can't
> become a follow-up.

**Outil (inklyne, moyen).** `pr-metrics` lance `find-mutualization` limité au
diff : une nouvelle couture tenue à la main ou une nouvelle paire quasi
identique devient un avertissement (donc, avec P1, justifié ou bloquant). Le
nombre de coutures (194 aujourd'hui) ne remonte pas.
**Preuve.** Famille A : quatre bugs nés de copies (#2057, #2255, #2196,
f22/#2241), et le même chantier relevé deux fois (#2055, #2068).
**Effet attendu.** La copie est refusée à sa naissance, au lieu d'être relevée
deux releases plus tard.

### P3. Des releases neutres en dette (cadrage : Product et toi)
Chaque release ferme au moins autant d'issues de dette que sa revue en ouvre, en
prenant d'abord les plus anciennes des zones qu'elle touche ; la dimension
« debt » de la revue donne le solde (ouvertes, fermées). C'est une règle de
cadrage, pas une barre de code : elle revient à Product et à toi.
**Effet attendu.** Après 1.3.13 et 1.3.14, le stock ne se reconstitue pas
pendant 1.4.0.

### P4. Un cliquet sur le stock, release par release
La ligne de métriques du `make ci` final ne monte pas : Δ ≤ 0 sur CCN > 15,
BE > 600 lignes et FE > 500 lignes par rapport au tag précédent. Un + est un
constat `blocker` de la revue, sauf si tu l'acceptes. Plus tard, une cible à la
baisse (une fonction CCN > 15 ou un fichier trop gros en moins par release).
**Outil (inklyne, petit).** `metrics_snapshot.py --check` compare la ligne en
préparation au dernier tag.

### P5. Mesurer ce qui compte (KPI Tech)
Remplacer le taux de revert par : le solde de dette par release (P3), le Δ du
stock (P4), les rondes rouges du `make ci` final, les bugs nés d'une copie de
règle (P2).

### Hors propositions, à ta main
- `.scopes/` : les retirer dans la PR de release, comme `docs/plans/`. Convention
  du dépôt : à voir avec QA avant d'en faire une proposition.
- Ouvrir les issues de f16, f37 et f43 (1.3.12) : je le demande au gouverneur si
  tu veux. (#2068 doublon de #2055 : déjà dit au cadrage de 1.3.14.)

## 6. Coût et ordre
| | Taille | Ordre |
|---|---|---|
| P1 | petit : `pr_metrics.py` calcule déjà tout ; ajout à `ci.sh`, à la boîte de taille, une ligne du prompt relecteur, le texte de DoD 6 | d'abord : P2 et P4 s'appuient dessus |
| P2 | moyen : `find-mutualization` limité au diff, la règle L4 | ensuite |
| P4 | petit : comparaison au tag dans `metrics_snapshot.py` | avec P1 |
| P3, P5 | pas de code : une règle de cadrage, un tableau | dès la décision |

1.3.14 est gelée à son grill (37 issues) : y faire entrer le code de P1 et P4
demande ton accord, sans quoi il va dans la première release après 1.3.14,
avant 1.4.0. P2 suit. C'est à Product de le placer.
