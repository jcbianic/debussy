# ADR 0069 — La carte mère : un lien explicite, un seul niveau, un seul verbe `split`

**Statut** : accepté (2026-11-19), carte 37 « Regrouper visuellement des cartes ». Réponses du Directeur au questionnaire de cadrage
(Q1 à Q7) ; la décision Q3 (découpage avant le Go) écarte l'avis de l'architecte.
L'amendement de la carte 573 (la mère bornée par ses sous-cartes) est **remplacé par** l'ADR 0125 (2026-12-22),
qui retire aussi le verbe `split` et la clé `[split]`.

## Le problème

Sur un board, chaque carte est isolée : quand un sujet se décline en plusieurs cartes, rien ne dit au Directeur qu'elles vont ensemble
ni où en est l'ensemble. Une carte (`CardEntry`) n'a ni parent, ni lien, ni dépendance. La V4 (branche `legacy`) avait des « familles » ;
la V5 ne les a pas reprises.

## Amendement du 2026-11-23 (carte 128) : jusqu'à 20 sous-cartes

La limite de **5** passe à **20**, portée par une seule constante, `MAX_SUB_CARDS` (`card/model.py`). Le minimum de 2 et le niveau unique
sont inchangés. Au-delà de 20, on décrit un board et non une carte. Un cadrage de 8 ou 12 livrables ne se regroupe plus artificiellement
et ne se répartit plus entre cartes mères sans lien : une sous-carte, un livrable. La décision est celle de l'architecte, prise sans
consulter le Directeur ; s'il préfère une autre valeur, seule la constante change. Les points **D1**, **D4**, **D5** et le **hors
périmètre** ci-dessous se lisent avec 20 là où ils disent 5 (« de 2 à 20 », « 2 à 20 sessions », « plus de 20 sous-cartes »). La barre de
découpage de la console a des cases flexibles (au moins 4 px) pour tenir 20 cases sur la carte.

**Risque assumé.** D5 demeure : les sous-cartes naissent avec leur orchestrateur, donc jusqu'à 20 sessions démarrent d'un coup sur un
cadrage que personne n'a validé si la capacité du board vaut 0 (aucune limite). Brider ces démarrages est le rôle de la capacité du
board, pas de la limite de découpage. Règle d'usage : **un board qui contient des cartes mères fixe sa capacité.** Aucun garde-fou
automatique n'est ajouté.

## Amendement du 2026-11-24 (carte 160) : replier une carte mère

Le repli propre aux cartes mères (Q4) entre dans le périmètre. Sur la page d'un board, le bandeau d'une mère porte un bouton qui replie
ou déplie d'un geste ses sous-cartes, chacune sur une ligne, où qu'elles soient dessinées ; le bandeau, le halo et son en-tête, la tuile
méta et le fantôme ne changent pas. Ce repli est l'affaire du lecteur, dans son navigateur : ni la brique Card ni `CardSplit` n'en
savent rien, la passerelle ne change pas, rien n'est écrit au registre. L'ordre d'une mère est mémorisé par board dans un cookie
(`board-parents-<id>`) qui ne garde que les mères encore sur le board. Il passe après le geste sur une carte, avant « Tout replier »
et le repli par défaut d'un état ; replier ou déplier une mère efface les gestes faits sur ses sous-cartes, et « Tout replier / Tout
déplier » remet à zéro les mères du board affiché. Le reste du hors périmètre tient.

## Amendement (audit UX, points 19 et 21) : la mère se dit une fois

Une mère était écrite jusqu'à quatre fois sur son board : le bandeau, l'en-tête du halo (« n° 16, 2 sur 3 ici »), un fantôme de sa tuile dans
chaque colonne où elle n'est pas, et sa tuile méta. **Le bandeau la dit seul** : son titre et sa barre. Le halo garde son contour et sa
couleur, sans en-tête ; le compte « 2 sur 3 dans cette colonne » reste au lecteur d'écran. **Le fantôme disparaît** ; chaque sous-carte porte
à la place une puce « ↑ n° 16 » vers sa mère. La tuile méta reste dans la colonne où la mère se trouve : c'est sa carte. Une sous-carte
repliée tient sur deux lignes, son titre puis ses signaux, et non plus sur une.

## Amendement du 2026-11-24 (carte 163) : le board déclare le type de ses mères, la veille les épargne

**Le constat.** La mère 146 du board Debussy est restée de type `work` après son découpage : elle portait une construction à elle, ne
bougeait qu'à la fin de la dernière sous-carte, et la veille a posé deux fois au Directeur une fausse question « carte arrêtée ». D6
voulait une mère d'un type sans construction, mais rien dans `split` ne l'obtenait : seule la consigne le demandait, et un orchestrateur
peut l'ignorer.

**D6 amendé.** Le board peut déclarer le type de ses mères : `[split] parent = "<type>"`, un type qu'il déclare (la clé est requise dans
`[split]`, qui n'admet rien d'autre ; un type inconnu refuse le fichier). `split` passe alors la mère sur ce type dans sa transaction, tout
ou rien, après les gardes et avant la naissance des sous-cartes, avec une ligne `type` à son journal (la ligne que `card type` écrit déjà :
pas de nouveau genre). Le découpage est refusé (`refused`, code 3, `why` en français) quand le chemin du type de mère ne tient pas l'état
de la mère ; rien n'est écrit. Un échec plus tard dans la transaction annule aussi le changement de type. Une mère déjà de ce type n'est
pas retypée. Un board sans la clé découpe comme avant, et `retype` reste la voie manuelle. Le core ne connaît toujours aucun type : il
applique celui que le board nomme. Le chemin du type de mère reste celui que le board écrit (sur Debussy, `framing → go → delivered`) :
la mère ne passe pas par `build`.

**La veille (ADR 0046, D2).** Une mère dont au moins une sous-carte non archivée n'est pas à un état de fin n'est pas arrêtée. La règle
est calculée une fois, dans le module Cycle, à partir des faits de la carte, et vaut pour le signal de la veille, la question au Directeur
et la marque `stalled` de la tuile. Les sous-cartes restent surveillées, et `silent` ne change pas. Risque assumé : une mère dont une
sous-carte reste bloquée n'est plus signalée ; la sous-carte, elle, l'est.

**Options écartées.**
- La mère qui suit la colonne de ses sous-cartes : elle sauterait la validation (ADR 0065) ; la règle de fin reste « toutes à un état de fin ». *Renversé par la carte 573, puis rétabli par l'ADR 0125.*
- La consigne seule : la 146 montre qu'elle n'est pas tenue.
- Un genre `retyped` au journal : un second mot pour l'événement que la ligne `type` dit déjà.
- La mère qui passe par `build` : elle prendrait une place de la capacité de `build`.

## Amendement du 2026-12-01 (carte 274) : D7 bis (a), la garde « sous-cartes cadrées »

**Le constat.** D7 ne laisse à un board qu'une seule lecture des sous-cartes : « toutes ont fini ». Une mère ne peut donc pas attendre
que ses sous-cartes soient *cadrées* pour passer à un état « En cours » : sa gate est ouverte dès son Go, ou seulement à la fin.

**D7 bis (a).** Une seconde forme de la même clé : `{ children = { decision = "<id>" } }`, où `<id>` est une décision déclarée par un type de
carte du board. Elle tient quand chaque sous-carte non archivée **est à un état de fin, ou a cette décision verte et fraîche**. Une
sous-carte dont le type ne déclare pas la décision compte (rien à y cadrer), et une carte sans sous-carte tient, comme pour `ended`.
La clé n'admet que `"ended"` ou la table à une clé `decision` : `"framed"` et toute autre valeur sont refusées, le refus nomme les deux formes.

- **`ended` implique `decided`.** Une sous-carte à un état de fin compte quelle que soit sa décision : la garde `decision` ne referme
  jamais une mère dont les filles ont fini. Un test le tient pour tout jeu de sous-cartes.
- **Une classe à part (`ChildrenDecided`), jamais un `Decided`.** `awaited`, `staged` et `course` lisent les `Decided` comme des verdicts
  que la *mère* attend du Directeur ; la garde lit ceux des filles, la mère n'en attend aucun pour elle.
- **Le refus numérote** : « il faut que toutes ses sous-cartes aient une décision verte « … » : 12, 13 ne l'ont pas ». La gate est tenue
  par `children` ; le Go propre de la mère reste tenu par `director` (la garde s'ajoute à `{ decision }`, elle ne le remplace pas).
- **Les faits lisent la famille d'eux-mêmes.** `CardService._facts` lit les sous-cartes quand l'appelant ne les donne pas, en un seul
  endroit (`_families` : un `sub_states`, un `of_each` des journaux des filles encore au travail). Sans cela, `decision_told` aurait
  annoncé comme ouverte, au Go de la mère, une gate dont les filles ne sont pas cadrées.

**D7 bis (b).** Le réveil de la mère suit la gate, non plus la fin des filles. La mère reçoit, une fois, un message quand une gate **ouverte
qui lit ses sous-cartes** (`ended` ou `decision`) se présente devant elle ; il la nomme, avec ce qu'elle demande des filles.
- **Une seule lecture** : `Cycle.reunion` se calcule sur `gates(f)` (ADR 0108, D4), ce que la mère voit déjà ; aucune `Condition` ne sort du module.
- **La clé** est `(state_at de la mère, *états des gates ouvertes triés)`, un seul message par mère et par passage, même si deux gates s'ouvrent
  ensemble. Une gate qui se referme puis se rouvre dans la même entrée de la mère ne se redit pas ; une nouvelle entrée donne une nouvelle clé.
- **Le déclencheur** est aussi la décision d'une sous-carte (`_decided`, le verrou relâché) : un Go ne déplace pas la fille, il ouvre pourtant la
  gate de la mère. La mère reste où elle est : le message ne la déplace pas.
- **Les risques acceptés.** Un message en double au basculement du déploiement (l'ancienne clé était l'instant de fin de la dernière fille, la
  nouvelle ne lui ressemble pas). Un Go de la mère peut être annoncé deux fois (par `decision_told`, qui nomme les gates qu'il ouvre, puis par le
  passage) : un message en trop, jamais un manquant.

## Amendement du 2026-12-08 (carte 418) : une mère a devant elle, dès son découpage, une porte qui lit ses sous-cartes

**Le constat.** `split` ne découpe qu'à l'état de naissance, et la réunion (D7 bis b) ne réveille une mère que pour les portes **devant elle**.
La 387 (board mojenn) arrivait de Cadrage avec `delivered ← go` : Livrée n'était pas devant elle, personne ne la réveillait, et elle restait bloquée.

**La règle.** Au découpage, la mère (au type `[split] parent`, sinon le sien) doit avoir devant elle, depuis l'état où elle est, un état qui lit ses
sous-cartes (`{ children = "ended" }` ou `{ children = { decision = … } }`). « Devant elle » est celui de `gates` : un état du chemin de son type, autre que le sien,
que son `from` lui laisse atteindre **en un pas**. Une accessibilité dans le graphe ne suffit pas (c'est le cas de la 387).
- **Un seul endroit** : `Cycle.reunites(type, état)`, la lecture structurelle de `reunion`, sans carte et sans tenir compte de l'ouverture de la porte.
- **La grammaire** (`board check`, `board edit`, le tirage d'un modèle) refuse un `[split] parent` dont le type n'a pas, depuis sa naissance, un état qui lit ses sous-cartes (INVALID, `split.parent`).
- **`card split`** refuse sinon (`NO_REUNION`, REFUSED), avant toute écriture : aucune sous-carte, aucune ligne `type`.

## Amendement du 2026-12-18 (carte 573) : la mère est bornée par ses sous-cartes

*Remplacé par l'ADR 0125 : la mère reste où son handler la met. Ce qui suit est l'histoire.*

**Le constat.** Une mère reste en Cadrage ou en « En attente du Go » pendant que ses sous-cartes construisent, puis ne bouge qu'à la fin de la dernière.
Le board lit un sujet « pas encore lancé » alors que ses pièces sont en validation. Cet amendement **renverse l'option écartée** « la mère qui suit
la colonne de ses sous-cartes » (carte 163) : la mère ne saute pas la validation, puisque la règle de fin ne change pas (D7 : toutes à un état de fin) et que
les fins n'entrent pas dans le calcul.

**La règle** (la règle du Directeur, appliquée par le core).
- **Les sous-cartes comptées** sont celles qui ne sont pas archivées et pas à une fin (D9). Le rang d'un état est sa position dans `[[states]]` ; une fin n'est jamais une borne, donc une sous-carte `closed` ne tire pas la mère.
- **Les bornes** : de la sous-carte comptée la moins avancée à la plus avancée (`Cycle._bounds`). Sans sous-carte au travail, il n'y a pas de bornes.
- **Le refus** (T1) : `card state` vers un état qui n'est pas une fin et qui sort des bornes est refusé, REFUSED / `BOUNDS`, après `PATH` et `FROM` et avant `CONDITION`. Le `why`, en français, nomme les deux bornes et les sous-cartes qui s'y trouvent ; rien n'est écrit. Les fins échappent aux bornes : `closed` reste possible, `delivered` reste régi par `{ children = "ended" }`. Passant par `admit`, le refus est aussi ce que `moves` montre à la console.
- **Le ramenage** (T2) : quand la mère est avant la borne basse ou après la borne haute, le core la met sur la borne franchie, **sans `admit`** (ses sous-cartes ont passé leurs conditions, la mère n'a pas à produire son verdict de cadrage). Une ligne `state` signée par le moteur nomme les sous-cartes. Il se fait au mouvement, à l'archivage ou au désarchivage d'une sous-carte, à une décision sur elle, et au passage du moteur (idempotent). Il ne touche pas une mère à une fin ni archivée, et laisse la mère où elle est quand la borne n'est pas sur le chemin de son type.
- **Pas de place dans une file** (T3) : une mère ne tient aucune place dans la file d'un état à capacité limitée et n'y attend pas (sinon interblocage avec ses propres sous-cartes, comme `Reads.stays`). La capacité du board ne change pas.
- **Le silence des stage stewards** (T3) : un ramenage ne prévient pas le stage steward de l'état d'arrivée : la mère n'a ni PR ni session de construction.
- **La grammaire** (T4) : `[split] parent` doit contenir tous les états, hors fins, que parcourent les autres types, et avoir depuis chacun un état qui lit les sous-cartes en un pas (`reunites`, carte 418). Sans cela, une mère ramenée à `landing` ne pourrait plus atteindre `delivered` (la panne de la 387). Le steward de l'instance élargit le `large` des boards avant l'installation de cette grammaire.

**Ce qui ne change pas.** La réunion (D7 bis b) réveille la mère une fois quand plus aucune sous-carte n'est au travail ; son orchestrateur la mène à sa fin. La règle ne s'applique alors plus.

**Une conséquence.** La mère ne peut pas devancer ses sous-cartes : à la naissance, tant que toutes sont à `framing`, elle ne peut pas entrer dans `go`. Elle y est ramenée dès que l'une d'elles y arrive.

## Les décisions

1. **Un lien explicite, sur un seul niveau.** Une **carte mère** est découpée en 2 à 20 **sous-cartes**. Une sous-carte ne se découpe pas.
   Le regroupement libre (étiquette, thème) est un autre besoin, hors de cette décision.
2. **`parent` est fixé à la naissance de la sous-carte et ne change jamais.** Une colonne `parent` sur la carte (0 : pas de mère).
   **Aucune liste `children` n'est stockée** : les sous-cartes se lisent par `parent`, dans l'ordre des numéros. Une seule source de vérité.
3. **Un seul verbe, `split`, transactionnel.** `debussy card split` crée les N sous-cartes en une transaction, sur le board de la mère
   (Q6 : jamais entre deux boards), puis démarre leurs orchestrateurs dans l'ordre. Tout ou rien. Il n'y a pas de création d'une
   sous-carte isolée, ni de route de passerelle : le découpage ne se fait pas depuis la console.
4. **Les invariants que `split` tient** : de 2 à 20 sous-cartes (sinon `invalid`, code 2) ; la mère n'a pas de mère ; elle n'est pas déjà
   découpée ; elle est encore à l'état de naissance de son type ; elle n'est pas archivée ; elle a un board (sinon `refused`, code 3).
   Seuls l'orchestrateur de la mère et le Directeur peuvent découper : une session d'une autre carte, ou un master, est refusée.
   Le refus dit pourquoi, en français (`why`).
5. **Le découpage se fait avant le Go** (Q3). Le Directeur a écarté l'avis de l'architecte, qui voulait découper après le Go : les
   sous-cartes naissent avec leur orchestrateur, donc 2 à 20 sessions démarrent sur un cadrage que le Directeur n'a pas validé. Le coût est
   assumé et **à surveiller** (la démo du lot 1 mesure celui des sessions nées avant le Go). L'invariant porte sur l'**état** de la mère,
   non sur le Go : un découpage reste possible entre le Go et le passage en `build`, tant qu'elle est à son état de naissance.
6. **Pas de « méta » dans le core.** Le core ne sait pas qu'une carte mère se valide sans construction : c'est le **board** qui le
   déclare, par un type de carte (un chemin qui saute `build`), atteint par `retype`. Le core ne connaît que le lien.
7. **La condition `{ children = "ended" }`.** Le module Cycle apprend une condition « toutes les sous-cartes sont à un état de fin », vraie
   pour une carte sans sous-carte. Elle permet à un board de verrouiller la validation de la mère. Le core réveille une fois l'orchestrateur
   de la mère quand la dernière sous-carte atteint un état de fin. La clé garde le mot `children`, validé par le Directeur.
8. **Terminée veut dire « à un état de fin »** (Q5), quelle que soit l'issue : la couleur suit l'outcome (livrée, échec). Le core ne
   nomme aucun état (`delivered`, `closed`) ; que le board range une carte fermée en échec est son affaire.
9. **Une sous-carte archivée sort du compte** (`done`, `total`, `waiting`) et garde son `parent`.
10. **Le découpage est lu, jamais calculé par la console** : la brique Card calcule le `CardSplit` (la mère, les sous-cartes dans l'ordre
    avec état, outcome et activité, `done`, `total`, `waiting`) ; la console le dessine.

## Ce qu'un découpage n'est pas : une lane

Les lanes ont été retirées (2026-11-17) et on ne les réintroduit pas. Le core ne connaît ni lane, ni destination, ni atterrissage commun :
chaque sous-carte est une carte entière, avec son cycle, sa branche `card-<n>` et sa livraison. Le lien ne porte ni ordre d'exécution, ni
dépendance entre sous-cartes : il dit « ces cartes sortent de celle-là », pour que le Directeur voie d'où elles viennent et où en est
l'ensemble.

*Amendé par l'ADR 0109 (2026-11-29)* : une mère peut déclarer une branche (`card branch`, ADR 0099), que ses filles prennent pour base
quand elles n'en déclarent pas, et la mère et ses filles s'écrivent par `tell`. Ce n'est pas une lane : aucun mot, aucune brique, aucune
destination connue du core.

## Les mots

*Parent card* / carte mère, *sub-card* / sous-carte, *split* / découpage (glossaire). On évite *family* (écarté par le glossaire ;
`CostFamily` existe déjà), *child*, *epic*, *subtask*. Restent tels que validés : le token de thème `--sk-family` (Q7) et la clé
`{ children = "ended" }`.

## Hors périmètre

Plusieurs niveaux, plus de 20 sous-cartes, le regroupement libre, les dépendances entre sous-cartes, un découpage entre deux boards, le
découpage depuis la console.

## Options écartées

- **Une liste `children` stockée sur la mère.** Deux vérités à garder d'accord ; `parent` suffit, et l'ordre des numéros est l'ordre.
- **Créer une sous-carte isolée.** Elle ne tiendrait pas le 2 à 20 ni le « tout ou rien » ; `split` les tient d'un coup.
- **Découper après le Go** (avis de l'architecte). Écarté par le Directeur (point 5).
- **Un type « méta » dans le core.** Le core ne connaît pas les types de carte d'un board ; il garde ce que le board déclare.
