# ADR 0111 — Le thème d'une carte : un nom court, qu'un agent pose et que le Directeur corrige

**Statut** : proposé (2026-12-01), carte 280 de l'instance medicis, « ce qui a été livré, vu en grappes ». Construit au ticket T1 ; les
grappes (T2), le classement (T3) et la lentille release (T4) viennent ensuite.

## Le problème

Le Directeur n'a que des listes et des frises, toutes chronologiques, pour voir ce que le produit a gagné. La question « qu'a-t-on livré
sur la conversation ? » ne trouve de réponse qu'en relisant 219 titres. Il faut un mot, sur chaque carte, qui dise le sujet du produit
qu'elle a fait avancer.

## Les décisions

**D1. Le thème est un champ de la carte, sur le modèle du type.** Une colonne `cards.theme` (`card.SCHEMA_V25`, vide par défaut : les
cartes d'avant n'en ont pas) et une ligne de journal `theme` (le texte : le nouveau thème ; `data.from` : l'ancien). Aucune table
nouvelle. Un thème est un nom court : une ligne, 40 caractères au plus (`THEME_MAX`), ses espaces repliés. Vide est permis : « sans
thème ».

**D2. Il passe par la porte qui existe, `Cards.set`.** Aucun verbe n'est ajouté : l'interface ne grandit que d'un constructeur,
`Change.themed`. La règle de propriété (ADR 0047) vient seule : une session d'une autre carte est refusée (`NOT_YOURS`). La CLI
(`debussy card theme --id N --to "…"`, `--to ""` le retire) et la passerelle (`POST /cards/{id}/theme`) le disent ; `card show` et
`card list --json` le portent.

**D3. Un thème donné par le Directeur, lui seul le change.** Si la dernière ligne `theme` est d'un Directeur et que l'appelant n'en est
pas un, le refus est `DIRECTOR_THEME` (REFUSED, exit 3), sur le modèle de `DIRECTOR_TITLE`. Un agent peut donc proposer, et le Directeur
a le dernier mot sans avoir à le défendre.

**D4. Une carte archivée reçoit un thème.** C'est l'exception : `_themed` n'appelle pas `_unarchived`. Une carte archivée a été
livrée, et son thème est ce qui la retrouve ; son état et son titre restent refusés (`ARCHIVED`).

**D5. Un thème se plie sur ceux du board.** S'il se plie (minuscules, sans accent, espaces simples) comme un thème que porte déjà une
carte du board, archivées comprises, il en prend l'écriture : « la Conversation » devient « La conversation ». C'est un garde-fou bon
marché contre les variantes de casse et d'accents, lu dans la transaction par un seul `SELECT DISTINCT`. Il ne fusionne pas deux thèmes
qui diffèrent d'un mot ; renommer ou fusionner un thème reste hors périmètre.

**D6. Le thème ne réveille personne.** Même thème qu'avant : aucune ligne. Sinon, une ligne `theme`, rangée parmi les lignes de vie
(`LIFE` : ce n'est pas une intervention du Directeur) ; son rôle est `edits`. Le handler n'est pas prévenu : la carte est finie, et un
message réveillerait une session pour rien.

**D7. « Livrée » veut dire : l'issue de son état est `success`.** Une carte livrée est une carte dont l'état est une fin réussie de son
board (`outcome == "success"`), archivée ou non (une carte archivée avant sa fin n'en est pas). Plusieurs états de succès peuvent
exister sur un même board. La règle sera calculée une fois, dans Card (`Cards.delivered`, T2), jamais par la console ni par un bord.

**D8. Un état final qui a son steward ne reçoit plus l'archiviste (piège, ADR 0055).** Le classement (T3) se fait par un stage steward
déclaré sur `delivered` : l'archiviste, inactif sur l'instance de medicis, ne visite plus un état qui a le sien. L'instance qui active
l'archiviste (récap) et classe par un steward du même état doit choisir l'un.

## Ce que cela change

- `card.SCHEMA_V25`, `Change.themed`, `Field` gagne `"theme"`, `EntryKind` gagne `"theme"` (aussi dans `CORE_KINDS` du board : un type de
  carte ne peut pas le déclarer), `CardView.theme`.
- Le pin `INTERFACE` de Card monte d'un nom (`SCHEMA_V25`, qu'une migration doit exporter) et d'un verbe (`themed`).
- La console : un pli « Thème » dans le rail de la page d'une carte, et la phrase de la ligne `theme` au journal.
