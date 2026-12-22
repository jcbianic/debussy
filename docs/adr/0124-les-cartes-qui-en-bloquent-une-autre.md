# ADR 0124 — Les cartes qui en bloquent une autre

**Statut** : proposé (2026-12-22) ; T1 construit (déclarer). Carte 641 de l'instance medicis. Architecte : Farrenc. Précédents : ADR 0047,
ADR 0069, ADR 0109, ADR 0110 (D6).

## Le problème

Sur un board, 14 des 17 cartes d'une série en attendaient une autre, et Debussy ne le savait pas : la dépendance n'était qu'une phrase
dans la demande. Le Directeur suivait l'ordre de tête et relançait à la main ; des plans écrits trop tôt étaient refaits.

## Les décisions

**D1. Une carte déclare celles qui la bloquent.** `card block --id 608 --by 605 [--off]`, ou `card create --blocked-by 605` (répétable),
dans la transaction de la naissance : un lien refusé ne crée pas la carte. Les deux cartes sont d'un même board. Refus : une carte liée à
elle-même, inconnue, d'un autre board ou sans board, et un lien qui ferme une boucle (la carte mère attend ses sous-cartes, et cette arête
compte). Reposer un lien ne change rien. Le lien se lit des deux bouts (`card show` : `blocked by`, `blocks`).

**D2. Qui retire un lien.** Posé par un agent : l'agent de la carte aval, le steward du board ou le Directeur. Posé par le Directeur : lui
seul. Un lien d'agent que le Directeur repose devient le sien. Le journal de la carte aval dit chaque geste, et son agent est prévenu quand
ce n'est pas lui qui l'a fait.

**D3. Le lien tient une gate, il n'envoie pas un message** (T2). Une condition `blockers`, qu'un board choisit d'écrire sur une gate, se lit
comme celle des sous-cartes (ADR 0069). La carte attend avant son **plan**, pas avant son build. Un amont est levé à une fin de succès, à
l'état nommé ou plus loin dans l'ordre du board. Un board qui n'écrit pas `blockers` ne change pas.

**D4. Un seul réveil** (T2). Quand la gate s'ouvre à cause des amonts, l'agent de la carte reçoit un message, au dernier ; un lien posé après coup, qui la referme, en vaut un nouveau à sa réouverture. Un amont rouvert puis revenu, sans nouveau lien, ne dit rien (limite acceptée). Un amont fermé ou
archivé sans être levé lui en vaut un aussi, une seule fois par amont, tant que la gate qui l'attend est devant la carte ; la question au Directeur relève de la consigne du board (ADR 0017, A12). Une carte qui n'attend
que ses amonts n'est pas « à l'arrêt ».

**D5. Deux cartes liées se parlent** (T3), par `card tell`, dans les deux sens, sans autre verbe (amendement des ADR 0047 et 0109).

**D6. La console dit qui attend qui** (T4) : la tuile, la page de la carte (avec la croix qui retire un lien) et les verdicts attendus, où
seule la « Validation » dit ce qu'elle débloque. La brique le calcule : un verdict libère les états qui vont de sa gate au verdict
suivant du parcours ; les verdicts attendus sont rangés par le nombre de cartes libérées, puis par ancienneté.

## Écarté

La consigne seule (`card follow` imposé par le brief) : la gate reste fausse et rien ne s'affiche. Le flux piloté par une carte mère qui
adopte, avec des PR empilées : il renverse les ADR 0069 et 0109. Les liens entre boards et le champ de la console à la création : à ajouter
si le manque se confirme. Lire l'état des PR : Debussy lit l'état de la carte.
