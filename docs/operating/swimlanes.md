# Les swimlanes : un couloir est un contexte, avec son maître et 4 portes

Proposition 2026-11-06-d19 (série Swimlanes). Une **conception**, en lecture
seule : aucun code ne change, rien n'est décidé tant que le Directeur n'a pas
dit Go ou ajusté. Même ton que [cycle-de-vie-carte.md](cycle-de-vie-carte.md) :
à lire sur téléphone, les croquis tiennent en 44 colonnes.

Ce qui est **lu dans le code** est dit tel quel ; ce qui n'a **pas été
vérifié en vrai** (sur la machine qui tourne) est marqué « non vérifié ».
État du code : la branche `improve-2026-11-06-d19`, qui contient le commit
`d14f7af5` (carte d14, la garde par board).

## L'idée du Directeur, en deux phrases

Un board Inklyne a besoin de **plusieurs couloirs** (self n'en a qu'un) : un
couloir reprend le concept de **release** de la Guildery, avec un maître qui
coordonne des task masters, et des portes à lui (scope, cadrage groupé,
construction, atterrissage). Ses réponses, qui lient cette conception :

- le couloir est **une release** : une branche `release/x.y.z`, créée puis
  fermée avec elle ; puis, en reprise : « une swimlane n'est pas un
  département, mais un **contexte** » ;
- le maître est un **nouveau superviseur par couloir** : il prépare scope,
  budget, phases ; **tu valides chaque porte** ;
- l'atterrissage : le maître met la branche en forme et **ouvre la PR ; le
  merge reste à toi, à la main** ;
- l'emboîtement : **chaque niveau hérite du plus large et peut le surcharger
  vers le bas**.

## 1. Le vocabulaire

| Mot | Ce que c'est | Existe déjà ? |
|---|---|---|
| **board** | un tableau d'un produit : self, Inklyne (`contexts/<id>.json`) | oui |
| **swimlane** (couloir) | un contexte qui porte des thèmes, un budget, une branche de livraison `release/x.y.z`, ouvert et fermé avec sa release | non |
| **maître de couloir** | un nouveau superviseur, un par couloir : il prépare scope, budget, phases groupées ; il ne donne **jamais** un Go à ta place | non |
| **task master** | `tm-<board>-<n>` : il prend les cartes (5 places) | oui |
| **carte** | une idée suivie de bout en bout par une session `card-<id>` | oui |

**Contextes emboîtés** : board > swimlane > task master > carte. Chaque niveau
**hérite** du plus large et peut le **surcharger** vers le bas, jamais vers le
haut. La règle existe déjà pour les rôles : le bloc `roles` d'un
`contexts/<id>.json` est résolu par `src/guildery/domain/role_settings.py`
(`Template.on_board`) : chaque champ est **hérité** (`inherit`), **surchargé**
(`over`) ou **sans objet** (`na`) quand le rôle est coupé ; l'état d'un rôle
vaut `inherit`, `over`, `off` (coupé ici), `offInh` (coupé par le modèle),
`re` (rallumé ici). Le bloc est validé en entier : une faute et rien ne
s'applique (`board_roles`). Un couloir réutiliserait cette règle une marche
plus bas ; il n'en invente pas une autre.

```
 board Inklyne
 └ couloir release/1.3.10
   └ task master tm-inklyne-1
     └ carte 2026-11-06-d19
```

## 2. Le tableau avec des couloirs

Inklyne, deux releases en route (le second couloir est un exemple) :

```
 INKLYNE
 ┌──────────────────────────────────────┐
 │ COULOIR release/1.3.10   budget 40 $ │
 │ cadrer | construire | atterrir       │
 │  [c1]    [c3] [c4]     [c2]          │
 ├──────────────────────────────────────┤
 │ COULOIR release/1.4.0    budget 25 $ │
 │ cadrer | construire | atterrir       │
 │  [c7]    [c8]                        │
 └──────────────────────────────────────┘
```

Self, un seul couloir implicite (à confirmer par le Directeur, § 5) :

```
 SELF
 ┌──────────────────────────────────────┐
 │ (couloir unique = le board)          │
 │ Cadrage|Construction|Livraison       │
 │  [c5]    [c6] [c9]     [c2]          │
 └──────────────────────────────────────┘
```

Les colonnes de self sont celles de `operating/board-self.yaml` (3 colonnes,
8 étapes). Une carte est dans **un** couloir à la fois.

## 3. Les 4 portes d'un couloir

Tu valides chaque porte ; le maître prépare, il ne franchit rien.

```
 G1 scope ─► G2 cadrage ─► G3 construction
                              │
   merge à toi ◄─ G4 atterrissage ◄┘
```

Le rail d'un couloir, en détail :

```
 G1 scope        thèmes + budget
   │             verdict : toi
 G2 cadrage      lot de cartes cadrées
   │             prototype, conception
 G3 construire   carte par carte
   │             PR carte → release/x.y.z
 G4 atterrir     a. valider la branche
                 b. la mettre en forme
                 c. merge : toi, à la main
```

| Porte | Ce qui s'y passe | Qui valide | Ancêtre dans le code |
|---|---|---|---|
| **G1 scope** | le maître propose les **thèmes** et le **budget** du couloir | toi | l'ancienne porte `scope-<v>` d'une release (`service/_release_sheet.py`, `domain/release_gates.py`) |
| **G2 cadrage groupé** | les cartes du couloir sont cadrées **en lot** (cadrage, prototype, conception) | toi | le cadrage par carte du flux self, `domain/stage.py` ; le *grill* et la *shape gate* de `release_gates.py` |
| **G3 construction + validation** | chaque carte suit le flux d'aujourd'hui ; sa branche de carte ouvre une PR **vers la branche de livraison** | toi, par carte | `operating/board-self.yaml`, `domain/stage.py` (`SELF_WORKFLOW`) ; côté Inklyne `branches.pr_target` de `contexts/inklyne.json` |
| **G4 atterrissage** | 3 sous-étapes, ci-dessous | toi | `bin/verify release`, `bin/straighten`, `domain/release_model.py` |

**G2, un point à trancher** : un seul verdict pour tout le lot, ou un verdict
par carte que la porte attend ? Voir § 5.

**G4 en 3 sous-étapes**

1. **Valider la branche de livraison** : le `make ci` de la release
   (`bin/verify release <x.y.z>`, la file de vérification à une place).
2. **Mettre la branche en forme** : `bin/straighten` (rebase sur `main`,
   issues et PR étiquetées, PR prête), et les règles de nom/étape de
   `domain/release_model.py`.
3. **Merger la branche de livraison** : **toi, à la main**. Le maître ouvre la
   PR, il ne la fusionne pas. `instances/guildery/contexts/inklyne.json` le dit
   déjà : `"merge": "manual"` et `"never": ["git push", "gh pr merge", ...]`.

## 4. Ce qu'un couloir prend de l'existant

### De l'ancienne release

Une release a aujourd'hui **10 portes** (`console2/MAPPING.md` § 20, `gates_of`) :
scope, grill, build, review, straighten, ci, notes, ship, publish, postmortem ;
**aucune n'a de budget**. Le circuit que le tick déroule est la liste
`release_steps` de `operating/pipeline.json` : grill, release-review, sync,
straighten, release-watch, postmortem. Un couloir **reprend l'esprit** (une
branche `release/x.y.z`, un scope validé, une mise au carré, un merge à la
main) mais **ajoute** ce qui manquait : un budget et un maître. Reste à décider
s'il **absorbe** ce circuit ou vit à côté (§ 5).

### De la garde (custody)

Lu dans `src/guildery/domain/custody.py` et `src/guildery/service/custody.py` :

- l'id d'un task master est `tm-<board>-<n>` (motif `tm-([a-z0-9]+)-([1-9][0-9]*)`) ;
- 5 places par instance (`CAPACITY = 5`, ou `SUP_TM_SLOTS` à la création) ;
- depuis `d14f7af5`, une carte va à un task master **de son board** (le
  contexte de son journal, `''` = self) : une carte Inklyne reçoit un
  `tm-inklyne-<n>`, `tm-self-<n>` n'y touche pas. Avant ce commit, `plan`
  était appelé sans `board=` et une carte Inklyne aurait été tenue par un
  `tm-self-<n>` ; le brief de cette proposition partait de cet état, le code
  de la branche est plus avancé (**lu dans le code, non vérifié en vrai** :
  aucun task master Inklyne n'a été regardé tourner) ;
- **pas de place pour un couloir** : le motif d'id, le fichier d'instance
  (`board`, `slots`) et le plan ne connaissent que le board.

### De la supervision

- `src/guildery/domain/supervise_caps.py` a **deux** sortes d'appelants :
  `tm` et `boardmaster` (`TM, BM = "tm", "boardmaster"`, `kind_of`). Le maître
  de couloir serait une **troisième** sorte, avec ses plafonds par verbe
  (`Rule.of(kind)`).
- l'échelle d'escalade serait **task master > maître de couloir > Board
  Master**. Aujourd'hui `src/guildery/domain/escalation.py` n'a que deux
  destinataires (`governor` ou `boardmaster`, fonction `route`) et le verbe
  `escalate` d'un task master écrit dans la boîte du Board Master
  (`service/supervise_verbs.py`, `_escalate`) : le barreau du milieu est à
  ajouter.
- le **Board Master reste un seul par home** ; le maître de couloir ne le
  remplace pas.
- **plafond de verbes** : `tests/test_architecture.py` limite une classe de
  `service/` à 7 verbes publics (`VERB_CEILING = 7`, des exceptions listées et
  qu'on ne fait que baisser) ; la garde (`Custody`) y est déjà. Donc un couloir
  doit être un **paramètre ou un champ** (`lane=`), **jamais un verbe** de plus.

## 5. Self et Inklyne

- **Self** : un couloir **implicite** : pas de bloc `lanes`, un seul couloir
  qui porte le nom du board, qui livre dans `main`, sans branche de release.
  **À confirmer par le Directeur.**
- **Inklyne** : **un couloir par release en route**. Aujourd'hui un seul :
  `release/1.3.10` (`branches.pr_target` de `contexts/inklyne.json`).

## 6. Points ouverts : à toi de trancher

Rien n'est décidé ici.

1. **L'ancien circuit de release** (`release_steps` de `operating/pipeline.json`) :
   absorbé dans G4, ou gardé à côté du couloir ?
2. **Le budget d'un couloir** : un **plafond dur** qui arrête ses cartes, ou
   une **alerte** seulement ?
3. **G2** : un **verdict pour le lot**, ou un **verdict par carte** que la
   porte attend ?
4. **Le mot à l'écran** : *swimlane* ou *couloir* (voir le glossaire : « lane »
   dit déjà autre chose dans le code).
5. Self a bien **un couloir implicite** (§ 5) ?

## 7. La suite : 8 cartes, dans l'ordre

| # | Carte | Taille |
|---|---|---|
| 1 | `domain/swimlane.py` + un bloc `lanes` dans `contexts/<id>.json`, validé en entier, lu par personne en vrai | S |
| 2 | garde par board **et par couloir** | M |
| 3 | champ carte ↔ couloir sur la ligne `armed` du journal | M |
| 4 | porte G1 scope et dépense par couloir | M |
| 5 | G4 atterrissage pour un couloir | L |
| 6 | G2, la porte groupée | M-L |
| 7 | rôle maître de couloir : prompt, sorte dans `supervise_caps`, barreau d'escalade, réveil | L |
| 8 | vue des couloirs dans la console v2 (`kind: ux`) | M |

**Recoupement avec d14 à d18** (task masters `tm-inklyne-N`, Board Master
dédié) : ces cartes posent le board Inklyne sous la garde. Cette conception
**s'y accroche**, elle ne les refait pas ; la carte 2 part de ce que d14 a
déjà fait.

## Non vérifié

- aucun task master Inklyne ni aucun couloir n'a été vu en marche (rien ne
  tourne : c'est une conception) ;
- les 10 portes de `MAPPING.md` § 20 sont lues dans le document, pas rejouées
  contre la passerelle ;
- la taille des 8 cartes est une estimation.
