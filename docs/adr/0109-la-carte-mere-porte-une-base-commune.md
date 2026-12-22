# ADR 0109 — La carte mère porte une base commune : ses filles en partent, et elle leur écrit par `tell`

**Statut** : proposé (2026-11-29), carte 231 de l'instance medicis, « la carte mère pilote ses filles ». Renverse le paragraphe « Ce qu'un
découpage n'est pas : une lane » de l'ADR 0069 et le point D8 de l'ADR 0099. Amende l'ADR 0047 (D4, le `tell`), l'ADR 0099 (D1, D7) et
l'entrée *Parent card* du glossaire. Construit aux tickets T1 (messages), T2 (navigation) et T3 (base commune) de la carte.

## Le problème

Une fois découpée, une carte mère ne pilote rien. Son brief lui demande d'écrire à ses filles, mais le core refuse le message (ADR 0047 :
`card tell` vers une autre carte est refusé). Une fille qui part de la branche par défaut atterrit seule : il n'y a ni moment où le sujet se
voit en entier, ni étape propre à la mère. Les lanes retirées en 2026-11-17 donnaient cela, au prix d'une brique ; on veut l'utile sans la brique.

## Les décisions

**D1. `tell` seul, entre une mère et ses filles, dans les deux sens, jamais entre sœurs.** Une session dont le home est une carte peut
`tell` la carte de sa mère ou celle de l'une de ses filles. Tout autre verbe d'écriture d'une carte sur une autre reste refusé
(`NOT_YOURS`), ainsi que `tell --line` (redire une réponse reste réservé à la carte elle-même). Deux sœurs ne s'écrivent pas : le refus
nomme la mère comme chemin. Ces échanges ne comptent plus comme `lateral` (`card/relations.py`) : ce sont ceux d'une même famille de
travail, pas un contact hors de la carte.

**D2. La base d'une fille suit l'ordre déclaration > PR déposée > tête déclarée par la mère > défaut.** La source `parent` s'ajoute au
vocabulaire de l'ADR 0099 (D7), entre `pull` et `default`. La tête de la mère se lit dans **son journal** (la dernière ligne `branch` de
chaque dépôt, ADR 0099 D2), sans `gh` ni `fetch` : le core ne crée, ne rebase ni ne fusionne rien (ADR 0063). Seule la **base** de la
fille la prend, dépôt par dépôt ; sa tête reste `card-<n>`. Il n'y a pas de base de secours : si la branche de la mère est absente du
clone, la diff le dit (`missing_from = parent`, ton `warn`) et ne lit aucune autre base. Une mère qui ne déclare aucune branche ne change
rien pour ses filles, ni pour les autres boards et instances.

**D3. Le premier message d'une fille donne la branche de sa mère.** Le brief d'une fille ajoute, par dépôt déclaré par la mère, une ligne
de donnée (« Sa branche : `card-231` (dépôt `product`). »). C'est une donnée, jamais une consigne (ADR 0017, A12) : ce que la fille en fait
(ouvrir sa PR vers cette branche) est écrit par l'instance.

**D4. La destination est la base que la mère déclare.** Une mère déclare sa tête **et** sa base par `card branch` (ADR 0099 D2) : la base
est l'endroit où elle atterrira, sa diff se lit contre elle et montre l'ensemble assemblé. Ce n'est pas un concept de plus : ni colonne
de destination, ni clé `branch` dans le fichier du board, ni nom de branche choisi ou stocké par le core.

**D5. La politique de fusion appartient à l'instance** (réponse du Directeur : « ça dépend de la politique de l'instance »). Ni cet ADR ni
le core ne figent un mode (rebase-merge ou squash) : l'agent d'atterrissage applique la politique que l'instance déclare, à la fille dans
la branche de sa mère comme à la mère sur sa destination. La phrase « one squash commit » d'`AGENTS.md` reste la politique de l'instance
Debussy tant que le Directeur ne la change pas. Risque à garder en tête quand l'instance choisira : un squash unique de la mère peut
dépasser 10 000 lignes, impossible à relire ou à reverter en partie.

**D6. La validation propre de l'ensemble est un usage de l'instance** (réponse du Directeur : oui). Une démo de la branche assemblée, une
suite verte et une décision « Atterrir » du Directeur avant l'atterrissage ; la revue de code n'est pas refaite. Le core ne connaît ni
`next`, ni wayfinder, ni le chemin de la mère : ils s'écrivent dans le fichier du board et les consignes de l'instance, avec les
conditions déjà existantes (`children = "ended"`, une décision, un artefact).

## Les amendements

- **ADR 0069, « Ce qu'un découpage n'est pas : une lane »** : renversé en partie. Le core ne connaît toujours ni lane, ni destination, ni
  atterrissage ; le lien ne porte toujours ni ordre ni dépendance. Mais une mère peut déclarer une branche que ses filles prennent pour
  base, et lui écrire par `tell`. Un amendement daté renvoie ici.
- **ADR 0099, D8** : renversé. Une sous-carte compare sa branche à la tête que sa mère a déclarée, quand elle ne déclare rien et n'a pas
  de PR. **D1** : l'ordre devient déclaration > PR > mère > défaut. **D7** : le vocabulaire de `source` et de `missing_from` gagne `parent`.
- **ADR 0047, D4** : `tell` (sans `--line`) est libre entre une mère et ses filles ; l'exception ne vaut ni pour un autre verbe, ni entre
  sœurs. D2 reste : la garde évite l'erreur de carte, elle n'est pas une frontière.
- **Glossaire, *Parent card*** : le lien sert aussi aux messages et à la base par défaut des filles.

## Options écartées

- **Une brique, ou le mot « lane ».** Trois règles pures dans la brique Card suffisent.
- **Une clé `branch` dans le fichier du board**, ou une colonne de destination : la déclaration de la mère suffit et active tout.
- **Un nom de branche choisi par le core** : le core ne lit pas un nom qu'il a fait (carte 58) ; la mère déclare le sien.
- **Un verbe qui écrit à toutes les filles d'un geste** : ce sera plus tard un verbe de la brique, s'il le faut.
- **Déplacer les filles automatiquement quand la mère atterrit**, **réveiller la mère à chaque fille terminée**, **ouvrir `tell` entre
  sœurs** : le message entre sœurs passe par la mère.
- **Une base de secours quand la branche de la mère manque** : la diff le signale et ne devine pas.

## Hors périmètre

Des dépendances ou un ordre entre sous-cartes ; plusieurs niveaux de découpage ; la mesure (`git/tree.py`) et la référence « avant » des
captures, toujours comparées à `origin/HEAD` (une carte à part).

## Preuves

Aux tickets T1 à T3 : `test_card_ownership.py` et `test_card_relations.py` (D1), `test_card_branch.py` (D2, D4), le brief de la fille (D3).
Les pins `INTERFACE` de Card, Git, Chantier, Cycle et Board ne bougent pas.

## Amendement (carte 641) : des sœurs liées se parlent

Deux sous-cartes que `card block` lie directement s’écrivent par `tell` (ADR 0124, D5). Sans lien, le message entre sœurs passe toujours
par la mère.
