# ADR 0062 — Le board au-dessus de la carte : la carte est une fiche libre, le board juge après coup et fait le contrôle aérien

**Statut** : proposé (2026-11-14), en attente de la confirmation du Directeur. Vient d'une revue de la brique Board comme module
profond : son cœur, le règlement, est profond, mais il est entouré d'une couronne large et peu profonde (des réglages verbe par verbe,
git et GitHub pour le compte de Card, une question d'activité à neuf paramètres). Renverse l'ordre de Card et de Board (ADR 0016) ;
amende les ADR 0017, 0021, 0022, 0023, 0029, 0030, 0034, 0036, 0040, 0046, 0053, 0056 et 0059. Les lanes (ADR 0024) restent hors de
cette décision : le concept sera retravaillé à part.

## Le contexte

Aujourd'hui Card est au-dessus de Board. Avant d'écrire un état, une décision ou une ligne, la carte demande à son board s'il
l'admet (`Boards.rules(board).cards.admit`, et une trentaine d'autres questions), et un refus laisse le journal tel quel. Pour
répondre, le board lit ce que la carte lui rassemble (`Facts`, `Works`) : il connaît d'avance le vocabulaire de la carte (ses genres
de ligne, son orchestrateur, sa pause). Board porte aussi ce qui n'est pas le règlement : les clones git, les issues et les pull
requests de GitHub, le dossier où travaille un orchestrateur, un agent auteur distinct de son master, et il lit Session.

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

**D7. Un seul journal, module sous les briques.** Même forme pour la carte, la lane, le board et l'instance : des lignes typées et
signées, rattachées à un propriétaire opaque (`card:12`, `board:livraison`), sur le modèle du module Artefact (ADR 0060). Chaque
propriétaire y écrit selon ses règles ; le journal n'en connaît aucune. Le board ne gère pas son journal : il en a un.

**D8. Git et GitHub quittent Board.** Le diff d'une carte et ce que lit la revue (ADR 0053, 0056) passent dans un module Git à part ;
le dossier où travaille un agent est l'affaire de l'agent. L'armement depuis une issue (ADR 0029) est une extension (ADR 0057) qui
crée une carte par le même chemin que la console : le board ne sait pas d'où vient une carte, et les groupes d'issues sont les mots
de l'extension.

**D9. Un seul agent par board : son Board Master.** L'auteur (`board-author`, ADR 0017, 0032) disparaît. L'Instance Master initie un
board ; son Board Master écrit son fichier, le tient, et agit sur le board dans son ensemble.

## Ce qui reste ouvert

- **Les lanes.** Lane est au-dessus de Card et demande aujourd'hui ses règles à Board ; elle le reste le temps de la refonte de son
  concept.
- **Où vit le module Git** (un module sous Card, comme Artefact, ou une extension), et ce que devient le clone d'un board (ADR 0056).
- **Ce que devient le rythme verbe par verbe** (capacité, pauses, presets, part de la file) : une seule lecture et une seule écriture,
  et la part de la file rendue à la Queue.
- **L'ordre des tranches** : chaque décision est une pull request à part, sous les 800 lignes ; le renversement (D1) vient après le
  journal commun (D7) et la sortie de git et GitHub (D8), qui le préparent.

## Options écartées

- **Un objet de transition sous Card, le type de carte résolu, que la carte consulte avant d'écrire.** Il garde la carte dépendante
  du règlement et un refus qui n'a jamais rien empêché ; la carte libre jugée après coup le rend inutile.
- **Une fonction « puis-je démarrer ? » passée à Card par `build.py`**, comme pour la Queue. Le rythme vit dans le board : c'est au
  board de l'appliquer.
- **Interdire une option précise d'une décision dans le rôle de l'agent.** Les permissions de Claude Code filtrent les commandes par
  motif, et l'ordre des options varie : seule une règle sur le verbe entier est fiable, d'où D6.
