# ADR 0125 — Des liens mère-fille libres, et une mère que seul son handler déplace

**Statut** : proposé (2026-12-22). Carte 642 de l'instance medicis. Architecte : Farrenc. Précédents : ADR 0047, ADR 0069, ADR 0102,
ADR 0109, ADR 0124. Construit.

## Le problème

La carte 619 a reçu un Go avec des questions jamais posées, et son plan a trouvé des contradictions avec ses voisines : quinze cartes
avaient été cadrées chacune de son côté. Debussy ne sait relier des cartes qu'en découpant, une seule fois, à l'état de naissance, sans
retour. Et la règle de la carte 573 déplace la mère avec ses sous-cartes : avec un lien libre, rattacher une carte « À valider » à une mère
en cadrage l'enverrait en « À valider » sans verdict du Directeur.

## Les décisions

**D1. La mère reste où son handler la met.** La règle de la carte 573 est retirée en entier : plus de bornes, plus de refus `BOUNDS`,
plus de ramenage ni de ligne signée `clamp`, plus de contrainte de grammaire sur le chemin de `[split] parent`. Une mère prend une place
dans la file de son état comme toute carte, et le stage steward de cet état en est prévenu. Les anciens journaux se lisent tels quels.

**D2. Le lien se pose, se change et se retire à tout état** (`card parent --id <fille> --to <mère> | --off`, et `card create --parent`),
sans nombre imposé, sur un même board et un seul niveau, sans boucle avec un blocage (ADR 0124). Le peuvent : le handler de la fille, de la
mère actuelle ou de la mère visée, le steward et le Directeur. Posé par le Directeur, lui seul le change. Le journal de la fille dit chaque
geste ; la fille et les mères concernées sont prévenues, jamais l'auteur. Née fille, la carte prend le Directeur de sa mère (ADR 0102) et
reçoit sa mère dans son premier message ; la naître revient au handler de la mère, au steward et au Directeur.

**D3. `card split` et `[split]` disparaissent.** Le core garde le lien, pas la règle qui l'entourait. Un board qui déclare encore
`[split]` est refusé et renvoyé à `debussy update notes`. Le genre de journal `split` reste réservé : les anciens journaux se lisent.

**D4. Attendre ses sous-cartes reste une règle du board** (`children`), comme le réveil de la mère. Une gate ne se dit qu'une fois par entrée dans un
état : rattacher une sous-carte oublie ce qui a été dit des gates qui lisent les sous-cartes, et d'elles seules (celles des amonts
restent dites, carte 641). Rattacher et détacher redemandent les réunions. Une mère à qui on retire sa seule
sous-carte n'en attend plus aucune : elle reçoit « détachée », pas l'annonce d'une gate.

## Ce qui reste de l'ADR 0069

La colonne `parent` et aucune liste stockée ; un seul niveau ; la condition `{ children = … }` et ses deux formes ; le réveil de la mère ;
la veille qui épargne une mère au travail ; la sous-carte archivée hors du compte ; le `CardSplit` calculé par la brique et dessiné par la
console. Tombent : l'amendement de la carte 573 (D1), et avec D2 et D3 le `parent` fixé à la naissance, le verbe `split`, le découpage
avant le Go et le type des mères (`[split] parent`).

## Conséquences

- La colonne d'une mère ne dit plus où en est l'ensemble : la barre de ses sous-cartes le montre, et son handler la déplace.
- Une mère occupe une place dans un état à capacité limitée ; ses sous-cartes peuvent attendre derrière elle. C'est le choix de son handler.
- Changer de mère change la base du diff d'une sous-carte sans PR ni branche déclarée (ADR 0109). Accepté.
- À l'installation, une mère que l'ancienne règle avait ramenée à un état y prend sa place dans la file sans que son handler l'ait choisi,
  et le premier passage peut l'annoncer une fois au stage steward ou au réveil de cet état. Accepté : son handler la déplace.
