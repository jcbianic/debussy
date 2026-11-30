# ADR 0069 — La carte mère : un lien explicite, un seul niveau, un seul verbe `split`

**Statut** : accepté (2026-11-19), carte 37 « Regrouper visuellement des cartes ». Réponses du Directeur au questionnaire de cadrage
(Q1 à Q7) ; la décision Q3 (découpage avant le Go) écarte l'avis de l'architecte.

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
- La mère qui suit la colonne de ses sous-cartes : elle sauterait la validation (ADR 0065) ; la règle de fin reste « toutes à un état de fin ».
- La consigne seule : la 146 montre qu'elle n'est pas tenue.
- Un genre `retyped` au journal : un second mot pour l'événement que la ligne `type` dit déjà.
- La mère qui passe par `build` : elle prendrait une place de la capacité de `build`.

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

*Amendé par l'ADR 0105 (2026-11-29)* : une mère peut déclarer une branche (`card branch`, ADR 0099), que ses filles prennent pour base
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
