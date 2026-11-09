# La tuile de carte du board : reprendre la v4 sur la brique Card

Note de recherche, 2026-11-09. Question du Directeur : « Le composant de carte tel que dans le board fonctionnait plutôt bien en v4.
Il faudrait en reprendre les principes tout en l'adaptant à notre nouveau module de carte. Fais l'étude de ce qui te semble possible et
de ce qu'il faudrait faire évoluer dans le modèle du module pour que ça fonctionne. » Aucun code modifié.

**Base lue** : `v5` à `4853a38` ; la v4 est `origin/main` à `5ab0134`, sa tuile `core/console2/app/components/CardTile.vue` (320
lignes, dont 116 de script) et ce qui la nourrit : `app/utils/cards.ts` (`tileMessage`, `tileActions`, `reframing`),
`app/utils/boardModel.ts` (`activityOf`, `liveLine`), `app/utils/waiting.ts`, `app/composables/useBoardLive.ts`, `app/data/types.ts`
(`Card`). Côté v5 : `core/domain/debussy/card/` (surtout `service.py`, `on_board`, et `views.py`, `PlacedCard`), `board/model.py`
(`moves`, `awaited`), `session/views.py`, et la tuile actuelle, en ligne dans `core/console/layers/board/app/components/board/Columns.vue`.

**Mots** : en v4, l'*étape* (`step`) ; en v5, l'**état** d'une carte, un mot du board (le glossaire écarte « étape » pour la v5).

**Depuis** : l'ADR 0022 (#233) a donné aux cartes un **type**, déclaré par le board (`[[types]]`), qui porte ses artefacts, ses
décisions, ses genres de journal et son orchestrateur. Là où cette note dit « son board lui donne un orchestrateur », il faut lire
« son type ». L'ADR 0023 tient compte des deux.

**Exemples** : les états, artefacts et décisions cités ici (et ceux de la maquette) viennent de `docs/examples/self.toml`, l'exemple de
board du dépôt. Ils illustrent ; ils ne disent rien des boards d'une instance, que le core ne voit pas. La tuile et l'activité ne
supposent aucune politique de board : ni qui fusionne, ni quand une carte atterrit, ni ce qu'un orchestrateur fait de son temps.

**Décisions du Directeur** (2026-11-09, ses réponses au § 8), reprises dans l'ADR 0023 et le glossaire (**Activity**, **Progress**,
**Late**, **Relaunch**, **End state**) :

- l'**état de fin** est déclaré par le board (§ 5.1) ;
- le **seuil d'attente** et l'**ordre entre « à toi » et « en échec »** sont déclarés par le board (§ 5.1, `[activity]`) ;
- on **compte toutes les sessions** de la carte, et leurs arbres (§ 5.3) ;
- **Relancer** contacte l'orchestrateur pour savoir où en est la carte (§ 5.5) ;
- l'**avancement**, maintenant (§ 5.6, passé de « plus tard » à la marche 3).

Restent à confirmer : les mots de l'activité et le reste de leur ordre (§ 4), `manual` à part de `idle`.

## 0. En bref

- La tuile v4 tenait sur **huit principes** (§ 1) qui valent toujours : une ligne d'état en tête avec sa durée, ce qui attend le
  Directeur visible de loin, ne jamais mentir, un squelette fixe, un message choisi par priorité, un pied qui offre le seul geste utile,
  deux densités, l'activité lisible sans lire.
- Son défaut : **les règles vivaient dans la tuile** (`activityOf`, `needsYou`, `tileMessage`, `tileActions`, le choix de la durée),
  sur des **étapes codées en dur** (`awaiting-verdict`, `validation`, `landing`, `go-sent`, `delivered`…), à partir de **quatre
  sources** (la carte du snapshot, les sessions, la supervision, le cache du détail). En v5 ces trois choses sont interdites : une règle
  du domaine est calculée une fois, dans sa brique ; un état est un mot du board ; un composant présente, la page lit.
- **Possible aujourd'hui, sans toucher au modèle** : la forme de la tuile (squelette, pied segmenté, densité repliée, glisser-déposer
  gardé), le bandeau « À toi » tiré de `awaited` (les décisions `by = "director"`), « Trancher » qui mène à la page de la carte,
  « Déplacer ▾ » sur les moves. Ce n'est qu'un tiers de la tuile v4 : sans l'**activité**, elle ne sait dire ni « en cours », ni
  « à l'arrêt », ni « en échec ».
- **À faire évoluer** (§ 5), dans l'ordre :
  1. **Board** : un état de fin, `end = true` (sans lui, une carte livrée dont l'orchestrateur se repose serait dite « à l'arrêt ») ;
     le seuil d'attente et l'ordre entre « à toi » et « en échec » (`[activity]`) ;
  2. **Card** : l'heure d'entrée dans l'état, `state_at` (migration `SCHEMA_V4`) ;
  3. **Session** : ce que fait et coûte l'**arbre** d'une session, lu pour plusieurs owners en une fois (l'orchestrateur délègue à
     des sous-sessions que la carte ne possède pas) ;
  4. **Card** : `PlacedCard` dit l'**activité** de la carte (un mot calculé par la brique), depuis quand, si elle est en retard, son
     coût, ses sessions au travail, ses artefacts déposés, et son dernier **avancement** (une ligne `progress` du journal, que
     l'orchestrateur écrit).
- **Plus tard**, quand un board le demandera : les questions de l'orchestrateur au Directeur (`question`, `answer`), l'artefact-lien
  (la PR). Abandonnés : l'atterrissage `bin/land`, la file de tests, cloud/local,
  le recadrage, la supervision SUP-16, la teinte par étape.

## 1. Ce que faisait la tuile v4

Dépliée, de haut en bas (`CardTile.vue` l.148-193) :

1. **Le bandeau d'état** (l.99-110, l.149-155) : une seule ligne dit où en est la carte, avec à droite depuis quand (`age`, l.57-73).
   Neuf aspects, du plus grave au plus calme : arrêtée (rouge plein), recadrage (accent, icône qui tourne), en cours (vert, LED qui
   respire, trait qui balaie la tuile), atterrissage (accent), à toi (ambre plein), en réserve et en attente (pointillé), à l'arrêt
   (hachuré, tuile à 72 %), terminée (neutre). La durée passe en gras au-delà d'une heure d'attente, ou quand le cœur dit l'attente en
   retard (`waitingDirector.overdue`).
2. **Le titre**, lien vers la fiche, sur deux lignes au plus.
3. **Le message de l'état** (`tileMessage`, `cards.ts` l.100) : une ligne sous le titre, choisie par priorité : la cause d'un arrêt,
   puis ce qui attend le Directeur (la phrase du bouton, la question, ce que dit l'orchestrateur), puis la raison d'une réserve, puis
   la ligne vivante (`liveLine`, `boardModel.ts` l.77 : « Construction · 12 min +1 · 2 agents · 0.42 $ »).
4. **Le squelette fixe** (l.166-172) : identifiant copiable · phase · temps total · coût cumulé · cloud/local. Mêmes places sur toute
   tuile, « — » quand une valeur manque, jamais 0.
5. **La méta** (l.173-181) : file de tests, état de la session, PR et publication, non-lus.
6. **Le pied** (`tileActions`, `cards.ts` l.124 ; l.184-192) : des cases pleine largeur, « Relancer » (blocage) *ou* « Faire
   avancer » (aucune session), « Ouvrir la carte » toujours, « Fermer » sur une carte bloquée, puis « À toi : Trancher | Répondre »
   en ambre. Le bouton mène au geste, il n'agit pas.

Repliée (l.123-145) : une ligne, le titre puis des signaux (pastille « à toi », LED et minutes, arrêt, coût…). La densité est globale
(`density`) et se renverse carte par carte (`folded[task]`).

L'activité derrière le bandeau est `activityOf` (`boardModel.ts` l.157), huit mots : `needs-you`, `landing`, `landing-soon`, `live`,
`pending`, `idle`, `done`, `unknown`.

### Les principes à garder

- **P1. Une ligne dit où en est la carte, et depuis quand.** On lit le board en lisant les bandeaux.
- **P2. Ce qui attend le Directeur prime**, même quand une session tourne (`activityOf` : « à toi, même si sa session tourne
  encore »), et se voit de loin ; le bouton mène au geste, il ne le fait pas.
- **P3. Ne jamais mentir.** Pas de faux « à l'arrêt » (`unknown` quand le cœur ne dit pas ses sessions, 30 s de grâce après un Go),
  « — » plutôt que 0, une durée dit toujours de quoi elle parle (son info-bulle le précise).
- **P4. Un squelette fixe** : les mêmes faits aux mêmes places sur toute tuile.
- **P5. Un message, choisi par priorité** : la tuile dit une chose, la plus importante.
- **P6. Le seul geste utile** : jamais « Relancer » et « Faire avancer » ensemble ; « Ouvrir » toujours.
- **P7. Deux densités**, dont une ligne, réglables par carte.
- **P8. L'activité se voit sans lire** : balayage vert, hachures, opacité, couleur pleine pour ce qui attend.

### Ce qu'il ne faut pas reprendre

- **Les règles dans la console.** `activityOf`, `needsYou` et `question` (`CardTile.vue` l.25-29), `tileMessage`, `tileActions`, le
  choix de la durée dans `age` : c'est le domaine qui décide si une carte attend le Directeur, et la v4 le décidait dans le navigateur.
  En v5, la règle « A domain rule is computed once, in its brick » et l'ADR 0016 les renvoient dans la brique Card.
- **Les étapes codées en dur** : `activityOf`, `tileActions`, `age` et les habillages (`data-step`, `--st-<étape>`) nomment
  `awaiting-verdict`, `validation`, `landing`, `framing`, `go-sent`, `delivered`, `rejected`, `closed`. En v5, les états sont déclarés
  par l'instance ; le core n'en connaît aucun (ADR 0021).
- **Quatre sources et des effets dans le composant** : la carte du snapshot, `useBoardLive` (les sessions), `useSupervision`,
  `useState("card-core")` (le détail), plus `useCloseCard` et le presse-papier. En v5, une tuile est un présentateur : une vue en
  entrée, des événements en sortie ; la page lit et agit.
- **Les mots du moteur v4**, sans équivalent dans le core v5 : l'atterrissage `bin/land` (`landing`, `landing-soon`), la file de tests
  (`testQueue`), la publication (`unpublished`, `awaitingMerge`), cloud/local (`where`), le recadrage (`reframing`), la réserve du mode
  présence (`orchestrated.held`), la supervision SUP-16 (`supLine`, `dim`). En v5, ce sont des états du board ou l'affaire de
  l'orchestrateur.

## 2. Ce que la brique Card sert au board aujourd'hui

`GET /cards/board/{board}` (`Cards.on_board`, `service.py` l.231) rend un `CardsOnBoard` : les colonnes du board, ses états, et dans
chaque état des `PlacedCard` :

| Champ | Ce qu'il dit |
|---|---|
| `card` (`CardView`) | `id`, `title`, `brief`, `board`, `state`, `created_at`, `updated_at`, `requester`, `archived_at` |
| `moves` | chaque autre état du board, et pourquoi le board le refuse maintenant (vide : admis) |
| `awaited` | les décisions que la carte attend (`DecisionView` : libellé, `on`, `by`, options) |

La tuile actuelle (`Columns.vue` l.38-48) en dessine le titre, « attend : … », le numéro et le menu « déplacer vers… » ; on la glisse
d'un état à l'autre, et un état refusé dit pourquoi. C'est un bon socle (le glisser-déposer et le move refusé avec sa raison n'existaient
pas en v4) mais il manque tout ce qui dit si la carte **avance** : la vue ne porte rien de son orchestrateur, ni depuis quand elle est
à son état, ni ce qu'elle a coûté, ni ce qu'on y a déposé. `CardDetail` (la page de la carte) en porte une partie (`orchestrator`,
`sessions`, `artifacts`), mais il est lu carte par carte, à l'ouverture.

## 3. Correspondance, élément par élément

Légende : **✅** possible aujourd'hui (console seule) · **🔧** une vue à enrichir dans la brique, sans changer ce qu'elle garde ·
**🧱** le modèle à faire évoluer (grammaire, table, interface) · **✖** abandonné.

| Élément v4 | Source v4 | En v5 | |
|---|---|---|---|
| Bandeau : l'activité | `activityOf`, `needsYou`, `stopCause_`, `rf`, `held` | `activity`, un mot calculé par la carte (§ 4) | 🧱🔧 |
| Bandeau : « depuis 12 min » | `sinceMin`, `waitMin`, `liveMinutes` | `since`, une heure choisie par la carte selon l'activité | 🧱🔧 |
| Bandeau : alerte au-delà d'un seuil | 60 min en dur ; `overdue` du cœur | `late`, au-delà du seuil que déclare le board (`[activity] late`) | 🧱🔧 |
| Titre, lien | `card.title` | `card.title` → page de la carte | ✅ |
| Message : cause d'un arrêt | `blocked`, `stopped`, `testQueue` | l'orchestrateur en échec ou perdu, lien vers sa session | 🔧 |
| Message : ce qui attend | `waitingDirector.cta`, `blocker`, `orchestrated.why` | les libellés de `awaited` ; les questions ensuite | ✅ / 🧱 plus tard |
| Message : réserve | `orchestrated.held`, `why` | l'orchestrateur retenu par une gate souple (la capacité) | 🔧 |
| Message : ligne vivante | `liveLine` (rôle, durée, +N, agents, coût) | le dernier avancement ; « N session(s) au travail » | 🧱🔧 |
| Squelette : identifiant copiable | `task` | `n° 12`, copiable | ✅ |
| Squelette : phase | `orchestrated.phase` | le libellé de l'état (l'avancement est dans le message) | ✅ |
| Squelette : temps total | `total.since`, `total.until` | de `created_at` à l'entrée dans un état de fin | 🧱 |
| Squelette : coût cumulé | `total.costUsd` | ce qu'ont coûté les sessions de la carte et leurs arbres | 🧱🔧 |
| Squelette : cloud/local | `where` | tout tourne sur l'hôte | ✖ |
| Méta : état de la session | LED de `session(card.session)` | compris dans l'activité ; lien vers l'orchestrateur | 🔧 |
| Méta : PR, publication | `publishPr`, `awaitingMerge`, `unpublished` | un artefact-lien (la PR) | 🧱 plus tard |
| Méta : file de tests, non-lus | `testQueue`, `unread` | l'affaire de l'orchestrateur ; pas de boîte du Directeur | ✖ |
| Artefacts déposés (nouveau) | — | les types du board, déposés ou non | 🔧 |
| Pied : À toi, Trancher | `needsYou` → fiche | « Trancher » → page de la carte, à sa décision | ✅ |
| Pied : À toi, Répondre | `question` → onglet Échanges | les questions de l'orchestrateur | 🧱 plus tard |
| Pied : Relancer | commande `retry` | `Cards.tell` à un orchestrateur en échec | 🔧 |
| Pied : Faire avancer | `play`, sans session | `Cards.tell` démarre l'orchestrateur (existe) | 🔧 |
| Pied : Ouvrir | lien | lien | ✅ |
| Pied : Fermer | `closeCard` | « Déplacer ▾ » (les moves) ; archiver reste sur la page de la carte | ✅ |
| Replié / déplié | `folded`, `density` | par lecteur, gardé par la page (`localStorage`) | ✅ |
| Glisser-déposer (nouveau) | — | gardé | ✅ |
| Teinte par étape | `data-step`, `--st-<étape>` | teinte par **activité** ; un état n'a pas de teinte | ✅ après l'activité |
| Grisé du superviseur | `dim` | — | ✖ |
| Halo mère et enfants | `FamilyTile` | le graphe de cartes (#165) | plus tard |

## 4. L'activité, cœur de la reprise

La v4 savait dire ce que fait une carte parce qu'elle connaissait ses étapes et ses sessions. La v5 ne connaît pas les états, mais
elle connaît mieux que la v4 ce qui fait avancer une carte : **son orchestrateur** (ADR 0021, D1-D2), une session dont le statut est
exact (`held`, `starting`, `running`, `done`, `failed`, `stopped`, `lost`), et **ce qu'elle attend** (`awaited`, D6). L'activité se
calcule de là, sans un seul nom d'état.

### Les mots proposés, et d'où ils viennent

| Activité v5 | Quand | Équivalent v4 | Bandeau |
|---|---|---|---|
| `done` | la carte est à un état de fin (`end = true`, § 5.1) | `done` (étapes terminales en dur) | neutre, « Livrée » (le libellé de l'état) |
| `awaits` | une décision `by = "director"` est attendue (plus tard : une question ouverte) | `needs-you` | ambre plein, « À toi » |
| `failed` | son orchestrateur est `failed` ou `lost` | bandeau « Arrêtée » (`blocked`, `stopped`) | rouge plein |
| `running` | son orchestrateur est `starting` ou `running`, ou une session de son arbre est dans un run | `live` | vert, balayage |
| `queued` | son orchestrateur est `held` : une gate souple retient son message | `pending`, `blocked.pool` | pointillé, « En attente » |
| `unstarted` | son board lui donne un orchestrateur, elle n'en a pas (la pause l'a refusé à sa création) | « Faire avancer » | pointillé, « Sans orchestrateur » |
| `idle` | son orchestrateur se repose (`done`, `stopped`), rien n'est attendu, elle n'est pas à un état de fin | `idle` | hachuré, « À l'arrêt » |
| `manual` | son board ne donne pas d'orchestrateur, et rien n'est attendu | — | neutre : elle avance à la main |

Disparaissent : `landing` et `landing-soon` (l'atterrissage est un état du board, la carte y est `running` ou `idle` comme ailleurs),
`unknown` (la v5 connaît toujours ses sessions), la grâce de 30 s de `pending` (la v5 a `starting`), le recadrage (une décision non
verte réveille l'orchestrateur : `running`).

**Ordre**, le premier qui tient l'emporte : `done` > `awaits` > `failed` > `running` > `queued` > `unstarted` > `idle` > `manual`.
Entre `awaits` et `failed`, c'est le board qui décide (le Directeur ; `[activity] first`, § 5.1). Par défaut `awaits` d'abord, comme
en v4 « à toi » passait avant tout sauf l'arrêt : la décision du Directeur est dite à l'orchestrateur et le réveille, même en échec
(un tell réveille une session au repos).

Une décision attendue **sans** `by` (une session peut la prendre) ne rend pas la carte « à toi » : le message dit « attend : … », sans
ambre ; l'orchestrateur peut la prendre lui-même.

### Pourquoi dans la brique

Décider qu'une carte attend le Directeur, qu'elle est à l'arrêt ou finie, c'est une règle du domaine : elle doit être calculée une
fois, dans la brique Card, testée là, et rendue dans sa vue ; la console dessine le mot (une table `activité → libellé, icône, ton`
dans `utils/boards.ts`, sans règle). La CLI en profite aussi : `debussy card list --board self` pourra dire l'activité, et le master du
board la lira au lieu de la recalculer. La même activité sert la page de la carte (`CardDetail`), qui pourra porter le même bandeau :
une seule façon de dire où en est une carte.

## 5. Ce qu'il faut faire évoluer dans le modèle

### 5.1 Board : l'état de fin

**Besoin.** Sans lui, l'activité ne distingue pas une carte livrée dont l'orchestrateur a fini d'une carte en construction dont
l'orchestrateur s'est arrêté : les deux seraient « à l'arrêt », un mensonge (P3). Le temps total s'arrête aussi à l'entrée dans un état
de fin.

**On ne peut pas le déduire.** Un état que nul `from` ne cite n'est pas forcément final : dans l'exemple du dépôt, `framing` n'a
pas de `from`, donc on y entre de partout, y compris de `delivered`.

**Proposition.** Un drapeau par état, symétrique de `start` : `end = true` (« une carte qui y entre a fini »), zéro, un ou plusieurs
par board ; `StateView.end` ; dans l'exemple, `delivered` et `closed`. Grammaire dans `board/model.py`, vue dans `board/views.py`.

**Décidé** (le Directeur) : l'état de fin, le seuil d'attente et l'ordre entre `awaits` et `failed` sont tous trois au board. Les deux
derniers dans une section facultative :

```toml
[activity]
first = "failed"    # quand une carte attend le Directeur et que son orchestrateur a échoué : "awaits" (défaut) ou "failed"
late = 60           # minutes : une carte qui attend le Directeur depuis plus longtemps est en retard (défaut : jamais)
```

La brique dit `late` dans la vue (avec son horloge) ; la tuile passe sa durée en alerte. Sans `late`, aucune carte n'est en retard.

### 5.2 Card : l'heure d'entrée dans l'état

**Besoin.** « Depuis quand » est la durée la plus utile du bandeau (P1), et le temps total s'arrête à l'entrée dans un état de fin.
`updated_at` ne la donne pas : il bouge aussi à l'archivage et au désarchivage ; `on_board` ne lit du journal que les dépôts et les
décisions (`store.weighed`).

**Proposition.** Une colonne `state_at` sur `cards` (`SCHEMA_V4` : `ALTER TABLE` puis un `UPDATE` qui la remplit depuis la dernière
ligne `state` du journal), écrite par `set_state` et `create`, rendue dans `CardView`. Une migration de trois lignes, et la page de la
carte en profite (« à Construction depuis 2 h »).

### 5.3 Session : ce que fait et coûte l'arbre d'une session

**Besoin.** Une session qu'une autre crée lui appartient par défaut (**Owner**) : ce qu'un orchestrateur délègue appartient à
l'orchestrateur, pas à la carte. Et depuis que la fin d'un run d'une sous-session réveille son owner (#230), une session qui délègue
peut terminer son run et se reposer pendant que ses sous-sessions travaillent. Sans regarder l'arbre, la tuile dirait « à l'arrêt » une
carte qui travaille (P3), et son coût ne compterait que l'orchestrateur. Le core n'a pas à savoir comment un board fait travailler ses
orchestrateurs : il regarde les sessions de la carte et leurs arbres, quelles qu'elles soient.

**Proposition**, deux ajouts génériques à la brique Session (elle ne nomme toujours aucune brique au-dessus : un owner reste une clé
opaque, ADR 0016) :

- `Sessions.list(owners=[…])` : plusieurs owners en une lecture, pour que `on_board` lise les sessions de ses 500 cartes d'un coup
  (filtrer par rôle `card-orchestrator` lirait aussi les orchestrateurs de toutes les cartes archivées, qui s'accumulent) ;
- sur chaque `SessionView`, ce que fait et coûte son arbre : `tree_active` (ses sessions dans un run, elle exceptée) et
  `tree_cost_usd` (elle comprise), par la même requête récursive que `tree` (`session/store.py` l.240).

C'est une lecture du registre seul : le board la relit à chaque tour sans toucher un fichier (« What the console polls is cheap »). La
page des sessions pourrait montrer le coût d'un arbre au passage, sans que ce soit nécessaire.

### 5.4 Card : `PlacedCard` dit l'activité

`on_board` (et `get`, pour `CardDetail`) calcule, pour chaque carte, à partir de ce qu'il lit déjà (l'état, les faits du journal, le
board) et d'une lecture de plus (§ 5.3) :

| Champ | Ce qu'il dit |
|---|---|
| `activity` | le mot du § 4 |
| `since` | depuis quand dure cette activité : l'entrée dans l'état (`done`, `running`, `manual`), le dernier dépôt des artefacts de la décision attendue (`awaits`), la fin du dernier run de l'orchestrateur (`failed`, `idle`), sa création pour les autres |
| `orchestrator` | le nom de son orchestrateur (le lien du message « en échec ») ; vide sans |
| `active` | ses sessions et celles de leurs arbres dans un run (le « +N » de la v4) |
| `cost_usd` | ce qu'elles ont coûté, arbres compris |
| `deposited` | les types d'artefact déposés, et combien |

La carte nomme déjà la brique Session et la brique Board : aucune dépendance nouvelle. `since` est une heure, pas une durée : la console
calcule « 12 min » à l'affichage (c'est du rendu), la brique ne change pas de vue chaque minute. Les tests vont dans
`core/domain/tests/test_cards.py`, par l'interface (`Cards.on_board`), une activité par cas.

### 5.5 Card : « Relancer » et « Démarrer »

Les deux gestes du pied sont un `tell` à l'orchestrateur (`POST /cards/{id}/orchestrator`), qui existe et démarre l'orchestrateur
quand la carte n'en a pas. **Décidé** (le Directeur) : Relancer contacte l'orchestrateur pour savoir où en est la carte. Ses mots sont
ceux de la brique, comme `briefed`, dans un verbe à lui, `Cards.relaunch` (`debussy card relaunch`, `POST /cards/{id}/relaunch`) :
« Où en est ta carte 12 « … » ? Relis-la (`debussy card show --id 12`), dis où elle en est (`debussy card progress --id 12 "…"`), puis
reprends où tu en étais. » ; sur une carte sans orchestrateur, il le démarre avec son premier message seul (« Démarrer »). Relancer est
offert sur une carte `failed` ou `idle`.

### 5.6 L'avancement, maintenant ; le reste plus tard

- **L'avancement** (décidé : maintenant). La v4 montrait la phase et ce que le moteur disait de la carte (`orchestrated.phase`,
  `why`). En v5, une ligne de journal `progress`, écrite par qui travaille sur la carte, son orchestrateur d'abord : `debussy card
  progress --id 12 "Plan validé, deux sous-sessions construisent"`. Une ligne, 120 caractères au plus (les règles d'un titre),
  signée, refusée sur une carte archivée ; la dernière est dans la vue (`progress`, `progress_at`) et fait le message d'une carte au
  travail ; elle reste dans l'histoire de la carte. Le premier message de l'orchestrateur lui donne la commande, la relance lui en
  demande une. Le titre de sa session (`annotate`) l'aurait fait sans rien ajouter, mais un titre dit à quoi sert une session et
  s'écrase : on perdrait l'histoire.

Plus tard, quand un board le demandera :

- **Ses questions au Directeur.** La v4 avait `blocker` et `waitingDirector` (geste « répondre »). En v5, un orchestrateur n'a pour
  attendre le Directeur que les décisions du board ; une question libre (`question`, puis `answer` dite à l'orchestrateur comme une
  décision, ADR 0021 D7) ferait passer la carte en `awaits` avec « Répondre ». Aujourd'hui, une décision à note (« Réviser le cadrage »)
  couvre l'essentiel ; à introduire au premier besoin.
- **L'artefact-lien.** Un lien qu'un orchestrateur veut montrer (une PR, par exemple) mériterait sa place sur la tuile, comme
  `publishPr` en v4. L'ADR 0021 l'attend « à sa deuxième utilisation » ; la tuile en serait une. Ce qu'un board en fait (qui fusionne,
  quand) reste l'affaire de l'instance.

Ces lignes de journal sont lues par le core (l'activité), donc des genres du core, pas des genres qu'un board déclare (#165).

## 6. La tuile v5 proposée

```
┌────────────────────────────────────────────────┐
│ ✋ À TOI                          depuis 42 min │  bandeau : l'activité et `since`
│ Le tableau des sessions                        │  titre → page de la carte
│ ▌attend : Verdict de cadrage                   │  message : cause, attente, sessions au travail
│ n° 12 ⧉ · ⏳ 3 h · 1,24 $ · Le cadrage ✓ · La démo – │  squelette fixe : n°, temps, coût, artefacts
├───────────────┬────────────────────────────────┤
│ Déplacer ▾    │ ⚖ Trancher                     │  pied : le geste utile, et l'ambre quand c'est à toi
└───────────────┴────────────────────────────────┘

Repliée :  Le tableau des sessions              ● 1,24 $  ▾
```

- **Où.** Un présentateur de la couche board, `layers/board/app/components/board/Card.vue` (`<BoardCard>`), qui remplace l'`<article>`
  en ligne de `Columns.vue` (deux fois : les lanes et les cartes hors du board). Il prend `placed` (un `PlacedCard`), `folded`, `busy`
  et les types d'artefact du board ; il émet `move`, `tell` (Relancer, Démarrer) et `fold`. Son test, `Card.test.ts`, à côté : une vue
  par activité, ce qu'il dessine, ce qu'il émet.
- **Ce qu'il ne fait pas.** Aucune règle : le mot d'activité arrive calculé ; la correspondance `activité → libellé, icône, ton` est une
  table de `utils/boards.ts`, testée. Aucun effet : la page garde les cartes repliées (par lecteur, `localStorage`), lit et agit. Aucun
  composant de session : l'activité est un mot de la carte, pas un statut de session.
- **Le look.** Dans `assets/css/components/board.css` : `.board-card[data-activity="…"]`, le bandeau, les cases du pied, le balayage
  (en `transform`, comme la v4, coupé par `prefers-reduced-motion`), les couleurs par les jetons des habillages (`--sk-ok`,
  `--sk-human`, `--sk-bad`). Les habillages teintent l'activité, plus l'état.
- **Le squelette** reprend P4 : mêmes places, « — » quand une valeur manque (pas d'orchestrateur : pas de coût, et non « 0 $ »).
- **Le pied** reprend P6 : « Relancer » (`failed`) *ou* « Démarrer » (`unstarted`), jamais les deux ; « Déplacer ▾ » toujours (les
  moves refusés, grisés avec leur raison, comme aujourd'hui) ; « Trancher » en ambre quand l'activité est `awaits`. Le glisser-déposer
  reste.

## 7. Découpage proposé

Chaque marche est une pull request sous 800 lignes, contre `v5`, avec ses tests.

1. **Board, l'état de fin et `[activity]` ; Card, `state_at`** : la grammaire (`end`, `first`, `late`), `StateView.end`, l'exemple
   self, `SCHEMA_V4`.
2. **Session, l'arbre lu par owners** : `owners`, `tree_active`, `tree_cost_usd`, leurs tests.
3. **Card, l'activité et l'avancement** : le calcul dans `on_board` et `get`, les champs de `PlacedCard` et `CardDetail` (dont
   `late`), la ligne `progress` (`Cards.progress`, `debussy card progress`), la relance, le premier message de l'orchestrateur. L'ADR
   0022 et le glossaire sont déjà écrits ; si la marche passe 800 lignes, l'avancement part dans une pull request à lui.
4. **Console, `BoardCard`** : la tuile, sa table d'activité, son test, son CSS ; `Columns.vue` s'en sert.
5. **Plus tard** : les questions, l'artefact-lien ; et, pour la colonne plutôt que la tuile, les états de fin repliés aux N plus
   récentes (« Livré » de la v4 : 12 à plat, le reste en archive).

On pourrait commencer par la marche 4 seule, sur ce qui existe (§ 0) ; elle serait refaite à l'arrivée de l'activité. Mieux vaut
1 → 3, puis 4 d'un coup.

## 8. Questions pour le Directeur

Ses réponses (2026-11-09) en regard :

1. **Les mots de l'activité et leur ordre** (§ 4) : `awaits` avant `failed` ? `manual` à part, ou confondu avec `idle` ?
   → L'ordre entre `awaits` et `failed` est déclaré par le board (`[activity] first`). Les mots et `manual` : à confirmer.
2. **L'état de fin** : `end = true` sur l'état, ou une liste au niveau du board ? Un board peut-il n'en avoir aucun ?
   → Déclaré par le board ; proposé : `end = true` sur l'état, zéro, un ou plusieurs.
3. **Le périmètre des sessions comptées** : l'arbre de toutes les sessions que la carte possède, ou celui de son seul orchestrateur ?
   → Toutes les sessions.
4. **Relancer** : un clic (la phrase de la brique), ou le composeur de la page de la carte ?
   → Relancer contacte l'orchestrateur pour savoir où en est la carte : un clic, les mots de la brique.
5. **L'avancement et les questions** : maintenant, ou au premier board qui en a besoin ?
   → L'avancement maintenant ; les questions plus tard.
6. **Le seuil d'attente** : déclaré par le board, une constante de la brique, ou rien pour l'instant ?
   → Déclaré par le board (`[activity] late`).
