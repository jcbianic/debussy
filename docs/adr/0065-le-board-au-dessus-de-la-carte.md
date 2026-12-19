# ADR 0065 — Le board au-dessus de la carte : la carte est une fiche libre, le board juge après coup et fait le contrôle aérien

**Statut** : accepté (2026-11-15), le Directeur l'ayant confirmé et lancé en tranches. Vient d'une revue de la brique Board comme module
profond : son cœur, le règlement, est profond, mais il est entouré d'une couronne large et peu profonde (des réglages verbe par verbe,
GitHub pour le compte de Card, une question d'activité à neuf paramètres). Suit l'extraction du journal (ADR 0062) et celle de git
(ADR 0063), qui la préparent. Renverse l'ordre de Card et de Board (ADR 0016) ; amende les ADR 0017, 0021, 0022, 0023, 0029, 0030,
0034, 0036, 0040, 0046, 0056, 0059, 0062 (D7) et 0063 (D3) ; reprend une option qu'il écartait d'abord, l'objet de transition, comme
étape (D10).

## Le contexte

Aujourd'hui Card est au-dessus de Board. Avant d'écrire un état, une décision ou une ligne, la carte demande à son board s'il
l'admet (`Boards.rules(board).cards.admit`, et une trentaine d'autres questions), et un refus laisse le journal tel quel. Pour
répondre, le board lit ce que la carte lui rassemble (`Facts`, `Works`) : il connaît d'avance le vocabulaire de la carte (ses genres
de ligne, son orchestrateur, sa pause). Board porte aussi ce qui n'est pas le règlement : les issues et l'état des pull requests,
lus par le module Git (ADR 0063), où est le clone de chacun de ses dépôts, le dossier où travaille un orchestrateur, un agent
auteur distinct de son master, et il lit Session. Et c'est Card qui applique ce que le board règle : la passe de Card démarre les
cartes selon la capacité et les pauses du board, ouvre ses routines, prévient ses stage masters et ses task masters.

Le refus n'a pourtant jamais rien empêché : refuser à l'orchestrateur de *déclarer* l'état `landing` ne l'empêche pas de merger
(l'identité est déclarée, jamais prouvée, ADR 0018). Ce qui protège vraiment, c'est ce qui suit l'entrée dans un état : le stage
master prévenu, la place accordée, l'orchestrateur démarré.

## Les décisions

**D1. Board est au-dessus de Card ; Card ne nomme pas Board.** La carte garde son board, son type et son état comme des mots
qu'elle ne lit pas. Le règlement (la grammaire, la définition, les règles) redevient l'intérieur de Board : plus personne ne lui pose
de questions. Board lit ses cartes par l'interface de Card.

**D2. La carte est une fiche libre.** Un déplacement n'est jamais refusé par le board : la carte prend l'état qu'on lui donne.
Ce que Card garde de ses propres règles : sa forme (ce qui est malformé est refusé), la carte propre (ADR 0047), la pause (ADR 0059),
le journal et ses artefacts. Son **origine** est un lien qu'elle affiche et ne lit pas (`github:owner/name#12`) : l'agent sait quoi
en faire.

**D3. Le board juge après coup ; une carte qu'il n'admet pas est égarée.** Égarée (*stray*) : déplacée vers un état où elle ne peut
pas entrer, qui que ce soit qui l'ait déplacée (un agent ou le Directeur), ou laissée à un état que le board n'admet plus après un
changement de son fichier (un état retiré, une condition ajoutée, un type qui n'est plus déclaré). Les deux cas sont un seul
mécanisme, toujours jugé sur la définition active. Un délai entre le déplacement et le jugement (une passe) est accepté.

**D4. « Égarée » est une étape du board, qui a son agent.** Une carte qui devient égarée est signalée à un agent qui la remet sur
son chemin, par le mécanisme du stage master (ADR 0040) : par défaut le Board Master, qui relance l'orchestrateur.

**D5. Le board fait le contrôle aérien.** Quand une carte arrive à un état, elle y attend sa file ; le board démarre son
orchestrateur quand sa capacité, celle de l'état, ses pauses et celle de la carte le permettent (ADR 0034, 0036, 0037, 0048, 0059).
Il prévient les stage masters et les task masters (ADR 0040, 0046) des seules entrées qu'il admet. Il calcule l'activité d'une carte
(ADR 0023) en lisant la carte et le statut de son orchestrateur, que donne Agent : Board ne nomme plus Session.

**D6. Le Directeur décide, et n'écrit rien lui-même au journal.** Une décision est toujours celle du Directeur : un agent la demande,
ne la prend jamais ; le `by` d'une décision disparaît (dans les fichiers du dépôt, les huit décisions déclarées sont déjà
`by = "director"`). La restriction est injectée dans le rôle de l'agent (ses `disallowed_tools`, une règle simple : pas de
`debussy card decide`). Une ligne du Directeur est toujours ce que laisse un de ses actes (une décision, une réponse, une demande,
un commentaire) ; il n'écrit pas de note au journal d'un board. Le geste « déplacer une carte » quitte la console.

*Amendé (carte 568, ADR 0123 D5) : le port gagne `lots` : la lecture des lots que le board déclare, au ledger seul, comme `issue_group`. Une carte n'en porte un que parmi les lots ouverts de son board. Le verbe remonte avec la passe quand elle passera à Board.*

*Amendé (carte 544) : une décision ne se prend que recevable. `allow` refuse `NOT_RECEIVABLE` toute décision que le board n'attend pas : une pièce manque (`on` ou demandée, ADR 0044), un retour du Directeur n'a pas été suivi d'un redépôt, une ligne attend sa réponse, ou un message du Directeur à son handler n'est pas encore traité. « Trancher sans attendre » (`Cycle.ahead`) disparaît. L'archivage reste possible.*

*Amendé le 2026-11-23 (carte 116, cadrage validé par le Directeur) : D6 tient pour le genre `incident`. Le Directeur n'en écrit pas ; il signale le problème au steward (`board tell`, sa ligne `told` garde la demande), qui le qualifie et le consigne. `Boards.incident` refuse le Directeur comme `note` (`NOT_AN_ACT`).*

**D7. Le journal du board rejoint le module Journal.** Le module existe (ADR 0062) et tient déjà celui des cartes ; son D7 attendait
un besoin pour le board : le voici, le board ne gère pas son journal, il en a un (`board:<id>`, état vide). L'instance suivra quand elle aura des lignes à elle.

*Amendé le 2026-11-23 (carte 116) : le journal du board gagne un genre du core, `incident` : un accroc du cadre (board, environnement, instance), écrit par la session qui le rencontre (`debussy board incident --id B [--cause C] [--card N] TEXTE`). Données : `cause`, un mot libre, et `card`, la carte où il a été rencontré, facultative (D1). Un verbe à part plutôt que `note --kind`, pour une permission à part et un genre filtrable. La carte n'a pas de genre `incident` ; un incident qui ne relève d'aucun board va au board `self`. L'instance n'a toujours pas de journal à elle, et le core n'écrit pas encore d'incident.*

**D8. Board ne nomme plus le module Git.** Le diff est déjà au module Git (ADR 0063). Ce que Board y lisait encore le quitte : l'état
d'une pull request est celui d'un lien de carte, que Card lit au module Git ; l'armement depuis une issue (ADR 0029) crée une carte
par le même chemin que la console, et le board ne sait pas d'où vient une carte. L'armement sera une extension (ADR 0057) dès que le
core aura les prises qu'elle demande (ADR 0063, D4) ; d'ici là, le board garde ses groupes d'issues (des réglages de la machine) et
Card lit GitHub au module Git. Le dossier où travaille un agent est l'affaire de l'agent ; le board dit encore où est le clone de
chacun de ses dépôts, le seul endroit où Debussy lit le diff d'une carte (ADR 0063, D3).

**D9. Un seul agent par board : son Board Master.** L'auteur (`board-author`, ADR 0017, 0032) disparaît. L'Instance Master initie un
board ; son Board Master écrit son fichier, le tient, et agit sur le board dans son ensemble.

**D10. Le règlement est un module, Cycle, sous Card.** Les états d'un cycle, leur ordre, leurs colonnes, les états de fin et leur
issue, les chemins des types, les conditions et leur jugement, la pondération de l'activité : un module pur du domaine
(`debussy.cycle`), comme Artefact et Journal, qui ne nomme aucune brique ; ses mots sont ceux du fichier d'un board. Board le lit dans
son fichier (la grammaire reste à Board). Il sert la transition : tant que
Card juge encore, elle lit le cycle de son board par une fonction que `build.py` lui passe (`cycle_for(board)`, comme `terms_for`
pour la Queue), sans nommer Board ; c'est ce qui permet de renverser l'ordre (D1) avant que la carte soit libre (D2). Nommé Cycle et
non State : un **état** est le mot où se trouve une carte ; le module tient l'ensemble des états et ce qu'il faut pour aller de l'un
à l'autre.

## L'ordre des tranches

Chaque tranche est une pull request à part, sous les 800 lignes, contre `next`.

1. **D7** : le journal du board rejoint le module Journal.
2. **D8, et Session (D5)** : Board ne nomme plus ni le module Git ni Session.
3. **D9** : un seul agent par board ; l'Instance Master initie un board.
4. **D6** : le Directeur décide (le `by` d'une décision retiré, la restriction injectée au rôle, le geste « déplacer » retiré).
5. **D10** : le module Cycle extrait de Board ; Card le lit par `build.py`.
6. **D1** : le renversement, Card ne nomme plus Board ; les contrats d'import suivent.
7. **D5** : la passe de Card passe à Board, le contrôle aérien.
8. **D2, D3, D4** : la carte libre, jugée après coup ; l'égarée et son agent.

Les tranches 1 à 5 sont indépendantes ; 6 suit 5, 7 suit 6, 8 suit 7.

*Tranche 6 faite le 2026-11-30 (D1).* Card n'importe plus Board : elle lit son board par un port qu'elle déclare, `card/board.py`
(`Board`, seize verbes, et ce qu'ils répondent, lu champ par champ), que `build.py` remplit avec la brique elle-même ; les contrats
d'import placent Board au-dessus de Card. Les mots d'un board qu'une carte garde sans les lire (la forme d'un id de board et d'un
état, `post_of`, `steward_name`) et les deux vues que ses propres vues portent (`RoutineView`, `IssueGroupView`) sont à Card, où
Board les lit ; ils remonteront avec la passe (tranche 7). Rien ne change à l'exécution : Board reçoit encore de `build.py` ce qu'il
demande à ses cartes (`held`, `purge`, `served`, `entered`), jusqu'à ce qu'il les lise lui-même, tranche 7. Le port ne fait que
rétrécir : chaque verbe en sort quand ce qui l'appelle passe à Board (D5) ou disparaît avec le jugement de la carte (D2).

*Tranche 7, première partie, faite le 2026-11-30 (D5) : les routines.* Board fait tourner ses routines : `Boards.routines`,
`Boards.switch_routine` et sa passe, `Boards.sweep`, que le moteur appelle après celle de Card (l'étape `routines`). Ce qu'une routine lit
des cartes de son board est une lecture de Card, `Cards.routined` (les places prises, la dernière carte de chaque routine), et sa
carte naît par le verbe de Card. L'interrupteur d'une routine est une table de Board (`board_routine_off`), qui reprend les lignes
`routine:` de `card_off`. Le quota et la pause de Debussy, que seules les routines demandaient, ne sont plus passés à Card. Les
commandes et les routes n'ont pas changé : elles étaient déjà celles du board. Reste de la tranche 7 : les stewards, puis la file
(capacité, pauses, démarrage des handlers) et les lectures de la page d'un board.

*Tranche 7, deuxième partie, amendement de la carte 410 : les stewards montent à Board, pour eux seuls.* Board prend les verbes (`stewards`,
`switch_steward`, `relieve_steward`), les vues, la règle de nommage (`steward_name`, `post_of`) et la part de la passe qui les concerne.
**La frontière** : les lectures de la page d'un board (`on_board`, `stats`, `delivered`, `waiting`…) lisent des cartes et restent à Card ;
les déplacer ferait de Board un simple relais. **La forme du déplacement** : Board lit l'activité de Card en **une seule lecture**
(`Cards.signals`), qui grandit par champs et jamais par verbes, sur le modèle de `Cards.routined` ; ses traces (`told`, `watched`) et ses
interrupteurs vivent dans des tables de Board ; en retour, Card demande à son board ce que ses stewards tiennent par **une lecture du port**,
`holding`, une lecture du ledger seul, car l'activité d'une carte (`handed`, `kept_by`, `missed`) en dépend. Le port gagne donc `holding`
(et `tell_post`, tranche suivante) et perd `relieve`, `end_rotation`, `tell`, `steward_name` et `post_of` : il continue de rétrécir
au total. L'ordre de la passe reste « Card puis Board ». Board appelle Card par son nom (`held`, `purge`, `served`, `entered`) : les
quatre lambdas de `board.wire` tombent ; la liaison tardive `cards=lambda: cards` reste, Card étant câblée après Board.
*Première étape faite* : l'interrupteur d'un steward est une table de Board, `board_post_off`, qui reprend les lignes de `card_off` qui ne
sont pas des routines ; `Boards.switch_steward` écrit, `Boards.holding` dit, et Card supprime `card_off`.
*Deuxième étape faite* (T2, les stage stewards) : Board prévient chaque entrée à son steward (ou à l'archiviste, avec son budget, `ARCHIVED_PER_PASS`),
dans `board/stewards.py`, ses règles pures dans `board/notices.py`. La preuve `stage` est une table de Board, `board_told`, qui reprend les lignes
`stage` de `card_told` ; Board écrit la ligne `staged` au journal de la carte, avec la preuve, dans une seule transaction. `Cards.signals(board)`
naît : l'entrée de chaque carte vivante, celles mises à part, et les états traversés des cartes demandées. **Le port gagne trois verbes, et le dit** :
`holding` dit en plus l'entrée de chaque carte prévenue à son stage steward (`staged`), car l'activité d'une carte (`handed`) en dépend ;
`tell_post` porte à un steward la réponse à une question qu'il a posée ; `entered_state` est ce que Card demande quand une carte change d'état, pour
que le steward soit prévenu tout de suite, comme avant, et non à la passe suivante (Card ne peut pas nommer Board, et le cadrage n'autorise aucun
changement visible). Même justification que `holding` : sans ces lectures et ces appels, il faudrait garder les preuves et la passe à Card, et la
frontière tomberait. **Bilan du port** : il a maintenant 18 verbes. Il perd `tell` et `end_rotation` en T3 et `relieve` en T4 : **15 à la fin de T4**,
`holding`, `tell_post` et `entered_state` restant, le plus bas que cette frontière permet. L'ordre de la passe devient « Card (start, announce, wakes,
reunions), puis Board (stage, puis routines) » : une entrée qui réveille un post et nomme aussi un stage steward est dite d'abord au post.
*Troisième et quatrième étapes faites* (T3, T4) : la ronde des task stewards et les écarts aux cibles passent à Board (`board_told`, `board_watch`),
puis **la vue et la relève**. `Boards.stewards` et `Boards.relieve_steward` remplacent ceux de Card ; la vue, ses règles pures (`board/reliefs.py`)
et la règle de nommage (`steward_name`, `post_of`) montent avec eux. Board lit les cartes par `Cards.signals`, qui grandit par champs (`asking`, et
`archived=` pour les cartes archivées que la vue des relèves nomme), jamais par verbes ; il lit lui-même les lignes `staged` et `watch` qu'il écrit au journal
des cartes. Card reçoit `post_of` de `build.py` (comme `cycle_for`) pour ses lectures propres (la route d'une réponse, les reçus, les relations) et ne
compose ni ne coupe plus aucun nom ; `Holding.off` quitte le port, remplacé par `handed` (le steward de stage qui tient la carte, son poste allumé),
ce que l'activité d'une carte lit. **Bilan du port : 15 verbes**, le plus bas que la frontière permet (`holding`, `tell_post`, `entered_state` restent) ;
un garde (`test_card_has_no_steward_verb_view_or_naming_rule`) tient C1.

## Ce qui reste ouvert

- **La forme d'un dépôt.** Card vérifie aujourd'hui un dépôt selon la forme que le type de carte déclare (un questionnaire, des
  captures, un prototype : ADR 0060). Une carte qui ne lit pas son board ne la connaît plus : qui dépose la dit, et le board juge
  après coup un dépôt d'un type qu'il ne déclare pas, ou pas sous cette forme ?
- **La page d'une carte.** Elle montre ce que le board en pense (ses déplacements possibles, les étapes d'une demande, les types
  qu'elle peut prendre) : Board offre cette lecture, et la console la lit à côté de celle de Card.
- **Ce que devient le rythme verbe par verbe** (capacité, pauses, presets, part de la file) : une seule lecture et une seule écriture,
  et la part de la file rendue à la Queue.

## Options écartées

- **Un objet de transition sous Card, que la carte consulte avant d'écrire, comme état final.** Il garderait la carte dépendante du
  règlement et un refus qui n'a jamais rien empêché ; la carte libre jugée après coup le rend inutile à la fin. Il reste une étape de
  la transition (D10), qui permet de renverser l'ordre avant de libérer la carte.
- **Une fonction « puis-je démarrer ? » passée à Card par `build.py`**, comme pour la Queue. Le rythme vit dans le board : c'est au
  board de l'appliquer.
- **Interdire une option précise d'une décision dans le rôle de l'agent.** Les permissions de Claude Code filtrent les commandes par
  motif, et l'ordre des options varie : seule une règle sur le verbe entier est fiable, d'où D6.
