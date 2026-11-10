# ADR 0036 — La capacité d'un état : au plus n cartes à la fois, les autres y font la file

**Statut** : proposé (2026-11-10), en attente de la confirmation du Directeur. Vient de sa demande (carte 22) : plusieurs cartes
arrivent à l'atterrissage ensemble, la première qui fusionne force les autres à rebaser et à refaire tourner toute la suite ; « le
premier arrivé passe, les autres se mettent en file ». Suite de l'ADR 0034, qui laissait « une capacité par état » à son second usage.

## Les décisions

**D1. Un état peut avoir sa capacité**, réglée comme celle du board (ADR 0034, D1) : par le grand livre (`board_state_capacity`), pas
par le fichier du board ; de 0 (aucune limite, le défaut) à 99, par `SetCapacity(value, state)` (sans `state`, la capacité du board
reste ce qu'elle était). Un état que le board ne déclare pas est refusé (`STATE`). La brique Board la garde et la dit dans sa vue
(`state_capacity`) ; elle ne sait pas ce qu'est une carte.

**D2. La brique Card tient la file, une fois.** Les cartes de l'état (non archivées) y entrent dans l'ordre où elles y sont arrivées
(`state_at`, puis le numéro) : les n premières ont leur place, les autres font la file, leur rang se lit sur la carte (`CardActivity.turn`,
l'activité `queued`) et sur le board (`CardsOnBoard.state_lines`). Aucun déplacement n'est refusé : la capacité gouverne qui avance, pas où
va une carte. Une carte qui sort de l'état libère sa place ; si elle y revient, elle passe en fin de file. Baisser la capacité n'écarte
personne.

**D3. L'orchestrateur est prévenu, une fois à chaque fois.** Une carte qui entre en file est dite à son orchestrateur (son rang, qui a
la place, de ne rien rebaser ni lancer de long) ; quand sa place se libère, la passe du board (`Cards.sweep`) lui dit que c'est son
tour et de mettre sa branche à jour. Ce qui a été dit est gardé (`card_in_line`, par entrée dans l'état) : la passe ne le redit pas,
et un message que la pause a refusé est redit à la passe suivante. C'est un message, pas une barrière : l'identité est déclarée, pas
prouvée (ADR 0018).

**D4. `queued` passe avant `running`** : une carte en file à un état dont l'orchestrateur tourne encore est d'abord « en file ».

## Ce qui n'est pas décidé

Une capacité par type de carte ; réordonner la file ou passer devant ; un `delivery master` (écarté : un rôle et une session de plus,
un point unique de blocage ; la file lui donne déjà son entrée, une carte à la fois) ; redire son rang à une carte quand celles qui la
précèdent avancent ; que la capacité de l'état compte aussi les cartes sans orchestrateur est le choix du moment (elles prennent une place).
