# ADR 0037 — La pause d'un état : plus aucune carte n'y est placée, celles qui y sont gardent leur place

**Statut** : proposé (2026-11-10), en attente de la confirmation du Directeur. Vient de sa demande (carte 14) : « pouvoir définir la
capacité d'une colonne et pouvoir en mettre une en pause », par exemple pour « une session de cadrage qui va vite et accumule plein
d'idées, qui ensuite va les construire à la file ». La capacité d'un état existe déjà (ADR 0036) ; reste sa pause, et un réglage qui
tienne dans l'en-tête de la colonne.

## Les décisions

**D1. Un état peut être mis en pause, réglage de la machine gardé par le grand livre (`board_state_pause`).** Le grand livre garde
depuis quand : un état en pause n'a qu'une ligne, avec l'heure de sa pause ; remettre en pause un état déjà en pause garde la
première. La brique Board la garde (`Boards.set_pause`, `Boards.state_pause`) et la dit dans sa vue (`BoardView.state_pause`). Seul
un état déclaré du board et qui n'est pas un état de fin se met en pause (`STATE`).

**D2. Une pause ne place aucune carte nouvelle, et ne déplace personne.** La brique Card compose la pause avec la capacité de l'ADR
0036 (`lined(capacity, entered, paused_since)`) : les cartes arrivées à l'état *avant* la pause gardent leurs places (dans la limite
de sa capacité, s'il en a une) ; celles qui arrivent après font la file derrière, dans l'ordre où elles sont arrivées, quelle que
soit la place qui reste. Le rang se lit sur la carte (`CardActivity.turn`, `paused`) et sur le board (`StateLineView.paused`).
Rien n'est refusé, rien n'est interrompu.

**D3. Reprendre fait avancer la file, par la même passe.** Les cartes en file à un état en pause sont dites une fois à leur
orchestrateur (le motif : l'état est en pause) ; quand la pause est levée, la passe (`Cards.sweep`) dit à chacune, une fois, que
c'est son tour (ADR 0036, D3). Un état dont la capacité ou la pause a été levée garde ce devoir envers ses cartes en file : la
passe le lit dans ce qui a été dit (`card_in_line`), non plus dans les réglages seuls.

**D4. Le réglage est dans l'en-tête de la colonne.** Une pastille y dit les cartes placées sur les places et ce qui est en file (une
icône de pause quand l'état l'est) ; son popover donne la capacité (un moins et un plus, d'une carte à la fois) et la pause. La
colonne d'un seul état la porte dans son en-tête, celle de plusieurs dans l'en-tête de chaque état. `debussy board capacity --state S
--pause|--resume` et `PUT /boards/{id}/pause` sont les mêmes réglages pour la CLI et la passerelle.

## Ce qui n'est pas décidé

Que la pause retienne aussi une carte dont l'orchestrateur tourne : comme pour la capacité, c'est un message, pas une barrière
(ADR 0018). Une reprise programmée ; l'historique des pauses.
