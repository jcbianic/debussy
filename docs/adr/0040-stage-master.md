# ADR 0040 — Le stage master : l'agent qu'un état nomme, prévenu de chaque carte qui y entre

**Statut** : proposé (2026-11-10), en attente de la confirmation du Directeur. Vient de sa demande (carte 28) : un agent qui réagit à
l'arrivée d'une carte, par exemple, au board tempo, préparer ou mettre à jour la PR de promotion vers `main` quand une carte est livrée
en `staging` ; ou un agent de file de fusion à l'atterrissage. Le comportement reste à l'instance et au board ; la grammaire est dans
le core. Le cadrage de la carte a reçu un « Go » (questions 1 à 3 de la carte : un agent par état, l'entrée seule, l'orchestrateur de
la carte non concerné).

## Les décisions

**D1. Un état peut nommer un rôle : `[[states]] master = "<rôle>"`.** Le rôle se déclare comme les autres (ADR 0032 : le board,
l'instance ou le core ; un rôle inconnu refuse le fichier, `states[i].master`). Le core ne fournit aucun rôle par défaut : sans `master`, l'état ne prévient personne.

**D2. L'agent est un par état, possédé par le board.** Né à la première carte qui entre, owner `board:<id>`, nommé `stage-<board>-<état>`,
dans le `workdir` du board ; son brief est le board et l'état qu'il veille. Le même rôle peut servir deux états (deux agents). Un
agent né garde son rôle, comme les autres (ADR 0032, D3).

**D3. L'événement est l'entrée dans l'état, et rien d'autre.** La brique Card (qui connaît l'état d'une carte et son journal) dit à
l'agent la carte, d'où elle vient et les cartes déjà là ; une fois par entrée (`card_stage_told`, une ligne par carte, remplacée par
l'entrée suivante : une carte qui revient est redite). La passe (`Cards.sweep`) dit ce que la pause avait refusé. C'est un message, pas
une barrière : aucun déplacement n'attend l'agent ni n'est refusé à cause de lui, et l'agent n'a pas d'autre droit que n'importe quelle
session (l'identité est déclarée, pas prouvée, ADR 0018). L'orchestrateur de la carte garde ses propres messages.

**D4. Ce que ce n'est pas.** Le stage master n'a pas d'appartenance : il est la station d'un état, il voit toutes les
cartes qui y passent. Ce n'est pas non plus le `delivery master` écarté à l'ADR 0036 : le core n'en fournit pas, c'est l'instance qui
choisit d'en déclarer un.

## Amendement (carte 50) : l'état peut retarder l'avis

**D3 bis. `master_after = "<durée>"` retarde l'avis.** Un état qui nomme un `master` peut dire `master_after` (de `1m` à `7d`, la
grammaire de `every` des routines, ADR 0041) : le stage master n'est alors prévenu d'une carte qu'une fois qu'elle est restée dans
l'état ce temps, depuis son entrée (`state_at`), par la passe (`Cards.sweep`). Toujours une fois par entrée : une carte qui sort et
revient repart de zéro. Sans `master`, un `master_after` est refusé (`states[i].master_after`). Le cas qui l'a fait naître : un
archiviste, agent de l'instance, qui fait le post-mortem d'une carte restée sept jours à un état de fin puis l'archive ; le core ne
fournit aucun archiviste.

## Amendement (carte 63, ADR 0055) : l'instance déclare l'archiviste, qui tient le poste des états de fin

Le core ne fournit toujours aucun archiviste : c'est l'instance qui le déclare (`[archive] agent`, un agent de la fonction
`stage-master`). Ce qui change : quand l'instance le demande, cet agent tient d'office le poste de stage master des états de fin des
boards qui n'y nomment pas le leur, avec le délai `[archive] after` (jusqu'à 365 jours, plus que `master_after`). Un état qui nomme
son `master` garde le sien.

## Ce qui n'est pas décidé

Réagir à la sortie d'un état, au dépôt d'un artefact ou à une décision ; plusieurs stage masters pour un état.

## Amendement (2026-11-13, carte 74 « Agent du Core »)

*Proposé, à confirmer par le Directeur.*

**D5. Le brief du stage master est de son agent.** Le message de naissance (D2) et celui de chaque carte qui entre (D3) ne disent plus
« tu es le stage master » : c'est une consigne, que porte désormais le template `stage-master` du paquet Debussy, tiré par
l'instance (ADR 0032, D6 bis). Le message du Core garde la donnée (la carte, d'où elle vient, les cartes déjà là) et son pointeur,
`Relis-la : card show`. D1 est inchangé : le Core ne fournit toujours aucun rôle par défaut ; il propose un template, qui n'a pas de
poste.

## Amendement (carte 56) : ce que veille un stage master se lit

`Cards.masters` dit chaque stage master du board, l'archiviste compris :

- son poste, lu sans tirage (`Posts.masters` : aucun agent n'est tiré, aucun brief n'est composé), ses titulaires et leurs parts ;
- ses affectations, rattachées à lui par la règle des noms, dite une fois (`master_name`, `master_of` : `stage-<board>-<état>`) ;
- les cartes dites et à dire ;
- la prochaine échéance, `state_at + after`, la règle même de `staged`.

Lu par `GET /boards/{id}/masters` et `debussy board masters`. Lire ne fait naître aucune affectation ni session.

La console le dessine (carte 56) : **chaque état veillé porte sa marque** dans l'en-tête de sa colonne, les états repliés et les
états de fin compris. Un état veillé, l'archiviste compris, porte la pastille de son stage master (son agent, son délai `master_after`,
les cartes en charge, son statut), qui ouvre son panneau ; un état sans stage master ne porte rien (amendement carte 91). La bande « Veille » de la page résume (« N états veillés sur M ») et mène aux colonnes. La console ne
porte aucune règle : elle cherche l'entrée `stage:<état>` de `Masters` et dit ce que le core a dit.

## Amendement (carte 56) : suspendre un stage master

Un interrupteur de la machine, par poste (`stage:<état>`, l'archiviste d'un état de fin compris), dans `card_off (board, what, since)` : sans ligne, le poste est allumé. Il ne dit rien du
fichier du board ; le Directeur le tourne par `PUT /boards/{id}/masters/{post}` (`Cards.switch_master`, qui rend la vue `masters`) ou
`debussy board master on|off`, sans rien écrire au journal (comme une routine, ADR 0041 D5). Suspendu, le poste ne reçoit aucun avis : la passe retire de `staged` ceux de son état avant `deliver`, et le budget de l'archiviste ne les compte pas.

Ce qui est dû reste dû : la preuve (`card_told`) ne s'écrit qu'à la livraison, donc ce que la suspension a retenu part **une fois** à la reprise,
d'un coup. Une session déjà au travail continue : on n'arrête rien. La vue dit `off` (qui prime sur le statut) et `off_since` ; la console
barre la puce ou la pastille, montre le bandeau et le bouton Suspendre / Reprendre, et ne calcule aucun nombre.

## Amendement (carte 91) : un état sans stage master n'affiche rien

La carte 56 donnait à chaque état une marque, et « sans veille » à ceux qu'aucun stage master ne veille. Sur un board sans master, ou peu veillé,
cette marque se répétait dans toutes les colonnes et noyait les vraies pastilles sans rien apprendre. Désormais un état sans stage master n'affiche
**rien** dans l'en-tête de sa colonne ; les états veillés (l'archiviste et le master suspendu compris) gardent leur pastille, inchangée. `StageMark`
ne rend rien sans master, et la page l'appelle toujours : c'est aussi le cas tant que la Veille n'est pas lue, ou si sa lecture échoue (plus de « sans
veille » faux). Pour savoir quels états sont veillés, le Directeur a la Veille du rail (« États veillés »). Rien ne change au core, à l'API ni à la CLI.

## Amendement (carte 188) : une réponse va à qui a posé la question

La réponse du Directeur à une ligne du journal (`answer`, `--to N`) n'est plus dite au seul handler : elle va à l'auteur de la ligne N, quand il est hors de la portée du handler (le handler et ses délégations). Le steward d'un poste `stage:<état>` du board de la carte la reçoit par son poste (le titulaire actuel, même après une relève, même poste coupé), un autre agent par son affectation ; un auteur introuvable ou dans la portée du handler laisse le handler, comme avant. La ligne garde sa décision dans `data.for` (l'affectation de l'auteur). Rien ne change à l'API ni à la structure.
