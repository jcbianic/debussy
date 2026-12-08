# ADR 0118 — La remise entre équipes : un destinataire sur l'entrée, une carte née chez lui, une version figée

**Statut** : proposé (2026-12-08), carte 424 de l'instance medicis. Architecte : Farrenc. Construit en six tickets (T1 à T6).

## Le problème

En mode hub, une feature passe d'une équipe à l'autre : le design livre maquettes et visuels, puis le backend et le frontend construisent.
La carte armée naît au nom de celui qui l'arme : elle tourne sur son atelier et sur son quota. La carte receveuse ne sait pas non plus
quelle livraison elle reçoit.

## Les décisions

**D1. Une remise est une dépendance du plan, franchie quand un Directeur arme la carte suivante.** Pas d'état « handoff », pas de Directeur de
board, pas de table ni de règle : une carte a un handler, un board, un Directeur et une branche. Le core n'a qu'une vue de lecture,
`Handoff` (carte, type, version de la dernière remise validée), et le verbe `Cards.handoffs` qui la donne ; le plan la lit pour la
frontière, rien ne la décide hors du drapeau du board (D3). Le mot est *remise*
(*handoff*) ; « passation » reste le mot de la relève d'un steward. Armer consomme du budget (carte 346) : la remise est manuelle.

**D2. Le destinataire est porté par l'entrée, et la carte naît chez lui.** `NewCard.director` et `Arm.director` fixent le login au nom
duquel la carte naît ; un champ vide garde la règle de l'ADR 0102. Le handler démarre sur l'atelier vivant de ce Directeur
(`Runners.of`), sinon au siège, jamais chez celui qui crée. La carte n'est pas créée puis transférée : la remise ne dépend donc pas du
transfert. Une sous-carte prend toujours le Directeur de sa mère. Une session qui fixe le champ est refusée (`DIRECTOR`) avant toute
écriture : sa carte naît au nom de celle de sa carte, jamais d'un autre.

**D3. La remise d'un board est un drapeau d'un type d'artefact.** Le board écrit `handoff = true` sur son type (au plus un par type de
carte ; formes `file`, `link`, `captures`) : le core ne connaît pas le vocabulaire d'une instance. L'exigence se pose par la gate de fin du
board émetteur (la remise et une décision verte), la réception par la gate de cadrage du board receveur : de la configuration.

**D4. La version est figée à l'armement.** C'est la dernière fermée par une décision verte, écrite dans le brief de la carte née avec les
commandes pour la relire (`debussy card show`, `debussy card artifact --version N`). Un dépôt ultérieur ne change pas ce texte : la
carte receveuse construit sur ce qui a été remis, pas sur un dépôt plus récent.

**D5. Pas de canal retour.** Un refus de réception reste sur la carte receveuse ; une question repasse par le Directeur ou devient une
nouvelle entrée. La carte émettrice rouverte n'est pas signalée.

## Conséquences

Les dépôts du board receveur doivent être présents sur l'atelier de son Directeur ; chaque remise ajoute une attente de ce Directeur.
Un login révoqué entre l'adressage et l'armement refuse l'armement (`ADDRESSEE`). Le ticket T1 pose D2 ; D3 à D5 suivent en T2 à T6.
