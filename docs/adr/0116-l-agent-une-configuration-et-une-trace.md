# ADR 0116 — L'agent, une configuration et une trace : le fonds de l'instance, la reformulation et les documents sortent d'Agent

**Statut** : proposé (2026-12-07), carte 385 de l'instance medicis. Architecte : Farrenc. Construit en tickets de T0 (cette décision et la
garde des lectures) à T8. L'organigramme (T9) est hors carte : une carte suivante. Amende **ADR 0028**, **0063 D3**, **0066**, **0068**,
**0081**, **0088**, **0093** et **0096**, chacun par une ligne en tête.

## Le problème

Le module Agent porte plus que l'agent : le fonds de l'instance (skills, personas, avatars, templates), la reformulation, les documents
gardés et l'organigramme. Il expose 98 verbes, 76 noms et un `wire` à 17 paramètres. Près de la moitié des verbes ne parlent pas de
l'agent. Chaque carte qui touche un agent paie cette largeur, et le lecteur qui ouvre `debussy.agent` n'y apprend pas ce qu'est un agent.

## Les décisions

**D1. L'agent est une configuration et une trace.** La *configuration* : le fichier (provider, skills, MCP, permissions, rôle,
instructions), ses versions, ses modèles, ce qu'il cite. La *trace* : les affectations, les délégations, les sessions, les coûts. Son
interface est rangée ainsi, sur 52 verbes en fin de carte (98 aujourd'hui) : configuration (19), acte (6 : `tell`, `birth`, `archive`,
`retire`, `report`, `terms`), trace (12), noms pour les briques du dessus (5), ports vers ce qui est sorti (2 : `installs`, `kept`) et
organigramme laissé à T9 (2 : `kinds`, `unfilled`). La cible vaut jusqu'à T9 (~50 ensuite) ; le `wire` passe de 17 à 15 paramètres
(11 après T9). Le cadrage disait « ~25 » : l'avis comptait le cœur seul, sans les verbes des valeurs rendues (`reach`), les templates
(D3), les deux ports, `birth` (D5) ni le refus de `history` et `usage` (D6).
Le 52e verbe est `thread_of`, ajouté au pin : une lecture à une requête de `reworded`.

**D2. Le fonds vit dans `debussy.library`.** Skills, personas avec le cast, avatars. Le module ne nomme aucune brique (contrat
`The library's module names no brick`) : il ne nomme donc aucun agent, et son cast est indexé par un id opaque. L'agent l'atteint par
`upstream`, qui devient la poignée du fonds (il ne part pas de `wire` : l'agent lit toujours le fonds, pour le kit, la personnalité et
les visages). Le fonds demande à l'agent par des ports que donne `build.py`, des lambdas résolues à l'appel : `names`, `has_file`,
`holders` (inversé de `installs`). « Refusé tant qu'un agent installe ce skill » et « persona tenue » passent par eux. L'agent garde
l'acte de distribuer (`edit(persona=)`), pas le fichier ni le cast. Les verbes `rename`, `drop` et `list` d'une persona lisent et
réécrivent le cast dans le même acte : le couper entre deux modules écrirait une règle deux fois. Une conséquence : la largeur déménage,
elle ne disparaît pas (environ 39 verbes à la bibliothèque, (10, 24) → (20, 63) noms et verbes), c'est la surface des pages Library.

**D3. Les templates restent dans la configuration.** Chaque opération d'un template passe par la grammaire d'un agent (aperçu, diff,
commandes citées, tirage) ; les déplacer obligerait à faire de cette grammaire des ports, une couture large donc mince. `create` absorbe
`pull` et `preview` (`create(NewAgent | FromTemplate, caller, apply=True)`), et l'attribut `templates` devient privé.

**D4. La reformulation part dans Instance, les documents dans un module à côté, `committed` dans le brouillon.** `Rewording` et
`Reworded` passent à Instance, dont `Keeper` gagne `reword`, `reworded` et `sweep`. Les documents gardés vont à un module
`debussy.documents` dont le propriétaire est opaque (la trace reste `<runtime>/documents/<id>.jsonl`, sans migration) ; Agent garde le
port `kept`. `committed` devient une méthode de `Draft` (deux adaptateurs : `InPlace` et le `Worktree` de l'instance) ; **amendé (point
UX 62)** : elle dit désormais si le fichier est **publié** (`Draft.published` : rien n'en attend dans le brouillon), non s'il est commité. `converse` perd
`about` : la passerelle passe `preface=documents.question(id, path)`, seul bord concerné et seul enchaînement de deux verbes.

**D5. Une seule porte pour agir.** `tell` reçoit `AssignmentTell | Delegation | Relief | Conversation` et rend `Told` ; `close` entre
dans `archive`. **`birth` reste un verbe** : une naissance sans session ne produit pas de `Told`, la plier dans `tell` lui donnerait deux
formes de réponse.

**D6. La trace, en une seule montée interne.** Les lectures de trace se partagent une montée dans le store. **Ni `history` ni `usage`** :
fusionner `agent_assignments` avec `delegations`, ou `skill_usage` avec les connecteurs vus, cacherait deux formes de réponse derrière
un drapeau, et ajouterait une lecture à chaque page de l'agent. `owned` (alias d'`owned_by`) est retiré, `library_usage` va au fonds.

## Ce que la carte garde

- **Aucun changement visible** : pages, routes, noms de commandes et vues (donc composants OpenAPI et types de la console) restent
  identiques ; le diff de la surface OpenAPI et celui des commandes CLI, contre la base, est vide à chaque ticket.
- **Aucune migration** : aucun `SCHEMA_V*`, `schema.lock` inchangé, aucun fichier de l'instance réécrit.
- **Les lectures en boucle ne grossissent pas** : `core/domain/tests/test_agent_reads.py` (T0, `385:C6`) épingle les requêtes de
  `owned_by`, `reach`, `session_ids`, `roots`, `labels`, `list(owner=)` et `get`, les `stat` de `naming`, et les fichiers qu'un
  lancement lit pour le kit. Les nombres sont ceux de la base ; on ne les baisse que par un changement qui lit moins.
- **Les pins** (`INTERFACE`, `core/tests/test_architecture.py`) suivent la trajectoire du plan : chaque mouvement s'écrit dans son
  commentaire (`card 385 (Tn) : - … / + … : pourquoi`). Un écart de plus de 1 avec elle revient à l'architecte avant le merge.

## Ce qu'on a refusé

- Un module distinct pour les templates (D3) et la fusion de `birth` dans `tell` (D5).
- `history` et `usage` (D6).
- Faire descendre `wire` à 15 en retirant `upstream` : il reste, il est la poignée du fonds (D2).

## Une opportunité, pour une carte suivante

Les trois sortes du fonds (skills, personas, avatars) répètent chacune `pull`, `updates`, `replace` et `keep`. Un verbe générique par
action, au-dessus de `Declared`, en retirerait environ 8.
