# ADR 0110 — Le plan : ce que le Directeur compte faire avant qu'une carte naisse

**Statut** : proposé (2026-12-01), carte 265 de l'instance medicis, « la brique Plan et la page Planification ». S'appuie sur les ADR 0014
(les quatre endroits d'une brique), 0029 (la création commune), 0063 (le core ne connaît pas de tag), 0065 (Board), 0069 (la carte mère),
0078 et 0104 (D3, la région, et la part de T2 construite au ticket 00 de la carte). Construit par tranches : T1 (saisir, trier, armer),
T2 (features, dépendances), T3 (releases).

## Le problème

Une idée ou une issue n'a aujourd'hui nulle part où attendre. Le Directeur la range dans sa tête, ou la transforme en carte trop tôt, et
une carte née part en production : elle consomme une ligne de son board, une session, un budget. Il manque un lieu pour ce qui précède la
carte : trier, préciser, regrouper, ordonner, viser une livraison. Le board ne peut pas l'être (il décrit l'exécution), et GitHub ne
couvre ni les idées sans issue ni les dépendances entre boards.

## Les décisions

**D1. Plan est une brique, au-dessus de Board, à côté du module instance.** Elle vit dans `core/domain/debussy/plan/` et nomme Card et
Board ; rien ne la nomme. Dans le contrat des couches, `debussy.instance | debussy.plan` forme une couche de deux modules indépendants.
Elle est présente aux quatre endroits de l'ADR 0014 : `domain/debussy/plan/`, `cli/debussy_cli/plan.py`, `gateway/debussy_gateway/plan.py`
et `console/layers/plan/`. Elle ne garde aucun état d'exécution : ni session, ni état de carte, ni journal de carte.
Exception (carte 491, choix du Directeur) : **la couche console du board nomme l'adresse du plan, et rien d'autre.** La page d'un board porte un
lien « Planification » vers la planification limitée à ce board ; il passe par `planBoardPath`, seul nom de `layers/plan/interface.json`
(garde : `debussy/layer-calls`, pin de `lint/interface.test.mjs`). La brique Board, côté domaine, ne nomme toujours pas Plan (`lint-imports`),
et la page du board ne lit rien du plan : ni compte, ni état.

**D2. L'intake : une idée ou une issue GitHub prise dans le plan avant toute carte.** Son tri a cinq états gardés : *raw*, *unclear*,
*ready*, *dropped* (avec un motif) et *merged* (dans une autre entrée). *Ready* exige un board, un type et un brief. *Fusionner* est
refusé vers soi-même, vers une entrée écartée ou vers une entrée déjà fusionnée. Tout le reste se calcule, jamais ne se garde : *armée*
(sa carte existe), *finie* (sa carte est à un état de fin avec l'issue *success*), *échouée* (l'issue *failure*) et *carte archivée*
(archivée sans être finie : ni finie ni en cours). Une issue écartée ne revient pas dans « À trier » : sa source est unique.

**D3. Une entrée a une seule carte, éventuellement une carte mère ; une sous-carte n'est jamais une entrée.** On arme par la création
commune de Card (ADR 0029) : une idée devient `NewCard(title, board, type, brief)`, une issue devient `Arm(board, group, issue)`. C'est
le seul pont vers l'exécution. Armer se fait sous le verrou de la brique et se refuse par `NOT_READY` (pas *ready*), `ARMED` (déjà une
carte) ou `BLOCKED` (T2, avec ses bloqueurs). Aucune variante de `Change` ne touche `card` : **annuler (Z) n'annule jamais Armer**, et
c'est le type qui le garantit. Card crée puis Plan inscrit, sans transaction commune ; une carte née sans être inscrite reste visible
sur son board et rien n'est perdu. **Armer est l'acte du Directeur seul** (amendement, carte 346) : armer lance la production et consomme du
budget, donc `arm` répond `DIRECTOR` à tout appelant qui n'est pas le Directeur, une session comprise, avant le verrou et avant Card.
*Amendé (carte 670)* : `plans.arm` reste au Directeur ; hors du plan, une routine qu'il a allumée arme aussi une issue, par
`Cards.create(Arm)` de sa carte, sous ce que son `arms` dit et sous la borne de l'instance (ADR 0041). Seul le Directeur l'allume.

**D4. Les horizons sont dans `plans/plan.toml`, et le ledger garde la dernière définition valide.** Le fichier déclare les horizons
dans l'ordre (par défaut *now*, *next*, *later*). `plans.sync()` le relit là où `boards.sync` relit les boards : si le fichier est
invalide, la dernière définition valide reste en service et le problème est gardé à côté. Un horizon n'est gardé que sur ce qui n'a pas
de contenant : rattacher un élément à une feature ou à une release efface le sien, dans la même transaction. L'horizon effectif est celui
de l'entrée, sinon celui de sa feature, sinon celui de sa release. Un horizon que le fichier ne déclare plus fait tomber son contenu dans
« Sans horizon », sans rien réécrire.

**D5. La feature et sa destination (T2).** Une feature rassemble des entrées sous une destination : ce qui est vrai une fois qu'elles sont
finies, au travers des boards et avant que leurs cartes naissent. Ce n'est pas une carte mère. Son avancement est compté en entrées
(finies, échouées, en cours, à armer, sans les écartées ni les fusionnées) et se replie depuis `Cards.progress`, une lecture en lot que
Card expose : l'interface de Card grandit d'un verbe, sans `list` des sessions. L'avancement n'est jamais gardé, il n'aurait que deux
vérités.

**D6. Les dépendances (T2).** Une entrée peut être *bloquée par* une autre : elle ne s'arme qu'une fois son bloqueur fini avec succès.
Une dépendance ne règle que le moment d'armer et ne touche jamais une carte née. Elle est gardée telle qu'on l'a saisie et se résout à la
lecture : les bloqueurs d'une entrée sont les siens plus ceux des entrées fusionnées en elle, ramenés à l'entrée qui reste. Le graphe
résolu est sans cycle, vérifié dans la transaction à `blocked_by` comme à `merged`. Une entrée écartée sort du graphe à la lecture :
annuler l'écart ou la fusion rétablit tout. `blocked_by` est refusé sur une entrée armée, écartée ou fusionnée. Un bloqueur en échec ne
libère rien (la raison dit « son bloqueur a échoué »).
Amendement (carte 641, ADR 0124) : **D6 reste le blocage des entrées**, qui ne règle que l'armement ; une carte née a désormais le sien,
déclaré dans Card, que Plan ne lit ni n'écrit. La **frontière** (les entrées prêtes dont tous les bloqueurs sont finis) se
calcule, jamais ne se garde.

**D7. La release (T3).** Un jalon nommé du plan, en ordre, qui contient des features ; sa date est indicative. *Prête* se calcule : chaque
entrée de ses features est finie, écartée ou fusionnée, et il y en a au moins une. *Livrée* est un acte du Directeur seul
(`is_director` ; une session reçoit `DIRECTOR`, code de sortie 3), parce que le core ne connaît pas de tag (ADR 0063). Une release livrée
a une composition figée (`in_release` vers elle ou hors d'elle est refusé) et sort de la lecture courante. Une carte qui quitte son état de
fin après la livraison apparaît comme un écart (`reopened`) ; rien n'est réécrit.

**D8. La coupe : une liste fermée, la règle de tuile dans `read`, l'adresse `?coupe=`.** Une coupe dit les colonnes (horizon ou release),
les lignes (feature, board ou aucune) et la portée. Les combinaisons admises sont une liste fermée, tranche par tranche (T1 :
horizon × aucune ; T2 : horizon × feature, horizon × board, la vue d'une feature ; T3 : release × aucune, feature, board) ; toute autre est
refusée par `INVALID` (code 2). Le plan décide ce qu'est une tuile : la plus petite unité qui n'est pas déjà un axe (les features et les
entrées libres quand les lignes sont `none`, des entrées sinon). Toutes les colonnes et lignes déclarées sont présentes même vides, avec
« Sans horizon », « Sans release », « Sans feature » et « Sans board ». La coupe est dans l'adresse de la page, pas dans un état local. Amendement (carte 491) : **une coupe peut se limiter à des boards** (`Cut.boards`, vide : tous), la portée de la page Planification, dans son adresse `?board=<id>,<id>`. La console propose chaque board et chaque groupe de l'instance (ses `[[groups]]`), qu'elle traduit en liste de boards ; le plan ne connaît que la liste. La règle est calculée une fois, dans `read` : une entrée est gardée si son board est de la liste ou si elle n'en a pas (une idée sans board n'est perdue dans aucune portée ; au tri, elle vient après celles des boards, sous « Sans board ») ; une feature l'est si l'une de ses entrées est sur la liste, et elle est montrée entière, avec son avancement complet (D5) ; une release l'est si l'une de ses features l'est ; les lignes `board` sont celles de la liste, puis « Sans board » ; `yours` et les issues offertes au tri suivent la même liste. Un board inconnu, ou des boards joints à la vue d'une feature (qui se montre toujours entière), sont refusés `INVALID` (`CUT`). Une idée notée dans une portée d'un seul board naît brute sur ce board (`NewIdea.board`). Un seul plan par instance : la portée est une lecture, jamais un état ; l'équipe du plan, sa conversation et le badge de la barre latérale restent ceux de toute l'instance.

**D9. L'ordre du plan ne pilote jamais l'exécution.** L'ordre d'affichage est un champ `seq` ; il ne devient ni un état, ni une Priorité
(ADR 0038), ni une place dans une file. Le glossaire ne nomme pas cet ordre : *Order* est celui du Hub (ADR 0106), on écrit « in order »
et le code dit `seq`. Une session peut réordonner le plan : le cadrage l'accepte et ne réserve que « livrée ». Amendement (carte 346) : une
session, dont une recrue du plan (D11), trie le plan (`create`, `set`, `take`) ; la clause « si un agent en abuse » est levée pour le tri
et tenue pour armer, que D3 réserve au Directeur.

**D10. La console du plan naît en régions (ADR 0104, D3).** La page Planification orchestre ; ses régions passent par leurs composables et
n'appellent pas la passerelle. Elle ne reprend ni `BaseColumns` (l'exécution) ni les habitudes de la page du board. `GET /plan` ne lit que
le ledger, sondé et relu sur `/changes`, avec un seul `Cards.progress` en lot ; `issues` (« À trier » côté GitHub) n'est jamais sondé.

**D11. Le plan a une équipe : des recrues, pas des postes (carte 346).** `recruits = ["<agent>", …]` au premier niveau de
`plans/plan.toml`, à côté de `horizons` : de la définition, versionnée avec l'instance, lue à `sync` et gardée dans le ledger comme les
horizons (une liste fausse laisse debout la dernière définition valide, avec son problème ; sans clé, l'équipe est vide). Une recrue est
un agent déjà déclaré, rattaché au plan sans poste, sans tirage et sans droit (ADR 0079). Le Directeur lui parle (`Plan.talk`,
`Plan.talks`) dans une conversation que `plan:plan` possède, nommée `talk-plan-<agent>` et attribuée à « Planification » : elle travaille
dans le dossier de l'instance, en lecture seule *déclarée* (les mêmes outils retirés que pour une recrue de board, Bash restant entier :
ADR 0079, D7, risque accepté), avec un brief qui ne donne que des données et des pointeurs (`debussy plan show`) et le fait qu'armer lui
est refusé. Un agent hors de l'équipe est refusé par `NOT_RECRUIT` ; la page de l'agent lui parle toujours (ADR 0050). Recruter et
renvoyer depuis la console, et la trace de qui a *trié* une entrée (`created_by` ne garde que qui l'a notée), viennent à la carte suivante.

## L'interface et le ledger

Onze verbes, épinglés dans `INTERFACE` et ajoutés tranche par tranche, chaque fois par décision : `read(cut)`, `issues(fresh)`,
`create(new, caller)`, `set(id, change, caller)` qui rend `Changed(before, after)`, `arm(id, caller)` (le Directeur seul : `DIRECTOR`),
`arming(id)` et `sync()`, puis, à la carte 346, `recruits()`, `talk(agent, text, caller)`, `talks(agent)` et `named(owners)` (D11). Les
variantes de `Change` : T1 `triaged`, `dropped`, `merged`, `placed` ; T2 `attached`, `blocked_by` ; T3 `in_release`, `delivered`. Annuler
se fait par l'acte inverse, grâce à `Changed.before`.

Les tables sont écrites par le seul store du plan, une migration par tranche, jamais réécrite une fois fusionnée : `SCHEMA_V1`
(`plan_intakes`, avec `card`, `horizon` et `seq` d'emblée ; `plan_definition`), `SCHEMA_V2` (`plan_features`, `plan_blocks`, et `feature`
sur les entrées), `SCHEMA_V3` (`plan_releases`, et `release` sur les features). Une issue est unique par sa source,
`issue:<owner/name>#<n>`.

## Options écartées

- **Le plan comme onglet ou vue du board.** Le board décrit l'exécution ; le plan la précède et traverse les boards.
- **Un board de planification.** Une carte née part en production : le plan ne doit rien faire naître.
- **Les milestones GitHub comme releases.** Le core ne connaît pas de tag (ADR 0063), et un milestone est celui d'un dépôt.
- **L'avancement gardé.** Deux vérités : il se calcule depuis les cartes.
- **Un journal des décisions du plan pour annuler.** On annule par l'acte inverse, grâce à `Changed.before`.
- **Des coupes libres.** Une liste fermée se teste et se lit ; la combinaison libre ne donne que des pages que personne n'a vues.

## Hors périmètre

Armer une feature en carte mère ; les milestones, sous-issues et dépendances de GitHub ; les demandes d'évolution ; plusieurs plans ;
tout calendrier ; toute action sur une carte née.

## Preuves

Aux tickets de la carte : les tests purs de `model`, `cut` et `graph` (D2, D6, D8), `test_plan_arm.py` dont le double armement (D3), le
refus `DIRECTOR` (D7), le pin `INTERFACE` de Plan, `layer-calls` (aucune couche ne nomme `plan` hors de la sienne), et
`test_every_brick_and_module_is_named_where_a_reader_looks` pour les mots.
