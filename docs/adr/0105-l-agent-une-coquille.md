# ADR 0105 — L'agent, une coquille : moins de verbes, un seul pour l'écrire

**Statut** : proposé (2026-11-29), à la demande du Directeur. D1 est construit avec cet ADR ; D2 à D6 le seront chacun dans une pull
request à part. Amende l'ADR 0096 (D1 : `cast` devient une clé de l'édition) et l'ADR 0066 (D1 : installer un skill aussi).

Les mots du Directeur : « l'agent, c'est une coquille prête à recevoir des tâches, avec une persona, des instructions, des skills
prédéterminés, qui garde une trace de toutes les missions qu'il reçoit pour apprendre et évoluer, qu'on affecte à différents endroits et
qu'on recrute sur les boards. Normalement, ça doit se limiter à ça. »

## Le contexte

La brique Agent a grandi carte après carte. Son service `Assignments` avait 48 verbes publics, et cinq sous-services lui étaient
accrochés : `skills` (21), `templates` (16), `personas` (15), `avatars` (7) et `documents` (4), soit environ 110 verbes, 72 noms
exportés et 58 routes. Rangés selon la définition du Directeur :

- **la coquille** s'écrivait par cinq verbes (`edit`, `set_title`, `set_instructions`, `cast`, `install_skills`, plus
  `skills.uninstall`), alors qu'il n'y a qu'un seul fichier et une seule ligne de distribution ;
- **une mission** entrait par sept portes (`tell`, `birth`, `relieve`, `delegate`, `converse`, `reword`, `reworded`) et sortait par
  trois (`archive`, `close`, `retire`) ;
- **la trace** est le grand livre des affectations (`agent_assignments`, `costs`, `delegations`, `skill_usage`) et l'apprentissage,
  une carte du board de l'instance (`learning_brief`, carte 168). C'est conforme : l'agent ne garde pas de mémoire d'une affectation à
  l'autre (glossaire), il évolue par son fichier ;
- **affecter et recruter**, c'est Board. Agent reçoit pourtant les postes d'en haut (`posts`, `recruits`, `works`) pour les montrer et
  calculer `declared`, `kinds` et `unfilled` ;
- **le catalogue de l'instance** (tirer, mettre à jour, garder un template, un skill, une persona, un avatar), soit une cinquantaine de
  verbes, n'est pas l'agent : c'est ce que l'instance tire d'une source, le module Library (ADR 0093).

## Les décisions

**D1. Un seul verbe écrit un agent : `edit`** (construit). `Assignments.edit(id, AgentEdit, caller)` prend tout ce que le Directeur
change d'un agent. Un champ absent n'est pas touché, et un champ vide est « la valeur par défaut » : `harness`, `model`, `effort`,
`title`, `description`, `instructions` (avec `fingerprint` et `message`), `install` et `uninstall` (des skills), et `persona` (un mot, ou
`""` pour aucune, c'est-à-dire une ligne de `cast.toml`). Tout ce qui se vérifie avant d'écrire est vérifié d'abord (DIRECTOR,
NO_FILE, CHANGED, HARNESS), puis les parties s'écrivent dans cet ordre : les instructions (commitées par l'Instance Steward), les clés du
fichier, les skills, la persona. Chaque partie refuse avant d'écrire, et une partie refusée arrête celles qui la suivent. `AgentEdited`
répond l'agent, ce qu'a ôté un changement de harnais, les instructions si elles ont été écrites (avec leur nouvelle empreinte), les
skills s'ils ont bougé, et ceux qui ne pourraient pas être appelés.

`set_title`, `set_instructions`, `cast` et `install_skills` disparaissent, ainsi que les vues `Installed` et l'export `AgentView`. Côté
gateway, `PATCH /agents/{id}` remplace `PUT /agents/{id}/title`, `PUT /agents/{id}/instructions`, `PUT /agents/{id}/persona`,
`POST /agents/{id}/skills` et `POST /agents/{id}/skills/remove`. Côté CLI, `debussy agent edit --persona | --no-persona | --add-skill |
--remove-skill` remplace `agent cast` et `agent skill add|remove`. La lecture reste à part (`instructions`, `agent`).

**D2. Une seule porte donne une mission : `tell`.** `birth` devient un `tell` sans texte ; `relieve` devient un `tell` dont la
naissance dit quelle affectation elle relève ; `reword` devient une conversation avec l'agent qui reformule, lue par `get`, ce qui fait
disparaître `reworded`. `delegate` reste le verbe propre aux agents (sa règle de chaîne, ADR 0071), et `converse` celui qui retrouve un
fil (ADR 0050).

**D3. Une seule sortie : `end`.** `end(key, outcome="")` remplace `archive` et `close`. `retire`, qui sert quand l'owner d'en haut
disparaît, devient `end` sur des owners.

**D4. Les verbes d'une transition finie s'en vont.** `rekey` (migration des ids, ADR 0076 : « to remove once every instance has
passed it ») et `personas.migrate` (ADR 0096). `merge` reste : fusionner deux agents est un geste du Directeur, pas une transition.

**D5. Le catalogue sort d'Agent pour le module Library, et s'y unifie.** Tirer, mettre à jour et garder sont le même geste pour toutes
les sortes (Library le fait déjà une fois pour toutes : `offered`, `stale`, `keep`). Les verbes par sorte (`templates.pull`,
`skills.pull|upgrade|drop`, `personas.pull|replace|keep`, `avatars.pull|replace|keep`, le `pull` des boards) deviennent
`debussy library pull|upgrade|keep --kind …` et leurs routes. Agent garde ce qu'un agent *a* (ses skills et sa persona, par `edit`) et
ce qu'il lit au lancement.

**D6. Agent ne connaît plus les postes.** Les ports `posts`, `recruits` et `works`, et les verbes `declared`, `kinds` et `unfilled`,
passent au-dessus : c'est Board qui dit où un agent est posté ou recruté, et la page d'un agent compose les deux lectures. Les ports qui
parlent de l'owner d'une affectation, qui reste opaque (`team`, `paused`, `labels`, `places`, `threads`), restent. Ce que devient une
délégation vers un agent qu'un poste nomme sans fichier (l'agent générique) se tranche dans la pull request de D6.

## Ce qui est écarté

- **Fusionner les lectures « ce qu'un owner a »** (`owned`, `owned_by`, `reach`, `session_ids`) : elles viennent d'un travail de
  performance (carte 150), et se mesurent avant d'y toucher (`debussy timing`).
- **Une mémoire de l'agent entre deux affectations** : la trace est le grand livre, et l'évolution passe par le fichier (carte 168).
- **Garder les anciens verbes en alias** : deux noms pour le même geste, c'est justement ce que cet ADR retire.
