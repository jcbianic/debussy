# ADR 0079 — La recrue d'un board : l'équipe se déclare, se lit, et borne ce que le board délègue

**Statut** : proposé (2026-11-19, numéroté 0079 (après 0077 et 0078, pris sur `next`), d'abord 0077 à la troisième mise à jour de la pile sur `next`, le 2026-11-21 : 0068, 0075 puis 0076 y étaient pris), carte 42 de l'instance medicis,
« Recrutement des Agents ». Amende l'ADR 0039 (les recrues d'un board, lues dans ses postes seuls), l'ADR 0050 (les conversations d'un
agent), l'ADR 0067 (le recrutement propose tous les postes du board) et l'ADR 0071 (D2 : un troisième refus de délégation, voir D6).
Le premier ticket (B1) livre la lecture de l'équipe ; les autres (recruter et renvoyer, les missions, le filtre, la conversation de
board, le brief, la borne) suivent ce modèle sans le changer.

## Le contexte

Une recrue était un agent qui tenait un poste du board, et « recruter » voulait dire le mettre dans un poste, donc dans le tirage des
affectations de ce poste. Un agent qu'on voulait seulement avoir sous la main (le consulter, lui confier une mission ponctuelle) n'avait
aucune place dans le board, et le board ne disait nulle part qui pouvait recevoir une délégation.

## Les décisions

**D1. L'équipe d'un board est ses titulaires et ses recrues.** Une **recrue** est un agent de l'équipe d'un board. Un **titulaire** est
une recrue qui tient un poste du board (master, état, veille, type de carte). Les autres recrues sont listées dans `[board] recruits =
["id", …]`. Un titulaire peut y figurer aussi : il ne compte qu'une fois. Un poste se pourvoit depuis la page Configurer, jamais depuis
la liste des recrues.

**D2. `recruits` est facultatif, et sa clé absente n'est pas une liste vide.** Le domaine lit `Definition.recruits`, `None` quand la clé
est absente (le board ne dit rien de son équipe, rien ne la borne) et `()` quand la liste est vide (l'équipe est ses seuls
titulaires). Un id deux fois est refusé. Chaque id doit être un agent que l'instance déclare, comme pour un poste : sinon le fichier est
invalide, et `debussy board check` le dit. Depuis l'ADR 0076 cet id est émis et opaque : `recruits` cite des ids d'agent, comme un poste, et la migration des fichiers les réécrit avec eux.

**D3. L'ordre de la brique est celui de tous.** `Boards.recruits(key)` rend le titulaire du master, puis les autres titulaires dans
l'ordre du fichier, puis les autres recrues dans l'ordre de `recruits`. Ni la CLI ni la console ne trient. Une recrue qui ne tient aucun
poste a `posts` vide et dit son `department` (celui de son fichier) : c'est son sous-titre.

**D4. Recruter n'est pas pourvoir un poste.** Recruter écrit la seule clé `recruits` du fichier du board, et ne met l'agent dans aucun
tirage. Renvoyer retire l'agent de la liste ; un titulaire n'est pas renvoyé, son poste se libère depuis la page Configurer. Le premier
recrutement d'un board sans clé écrit la clé, avec un avertissement : la clé crée la borne de D6.

**D5. Les missions et le travail se lisent par l'agent et par le board.** Une **mission** est une carte vivante (ni archivée ni dans un
état de fin) que l'agent sert : comme orchestrateur ou par délégation, à toute profondeur ; pour un master s'ajoutent ses relèves. Un
agent est **au travail** quand une session de ses missions ou de ses relèves, sur ce board, tourne. Le nombre de missions filtre les
cartes du board par agent.

*2026-11-23 (carte 131).* Le mot « mission » ne désigne plus que l'affectation : le nombre que D5 appelle « missions » est celui des cartes que l'agent sert, `Recruit.cards` (et non plus `Recruit.missions`), et la console dit « sert N cartes ». Le port de Board, `served=`, prend le nom du verbe de Card.

**D6. L'équipe borne la délégation, à la naissance seulement.** Quand le board de la racine de la chaîne écrit `recruits`, une
délégation qui va **naître** vers un agent hors de l'équipe est refusée (`OUT_OF_TEAM`, de type refusé, code de sortie 3), et le refus
nomme les agents permis (l'équipe moins la chaîne). Les trois refus se lisent dans cet ordre : `UNKNOWN_AGENT`, `IN_CHAIN`, puis
`OUT_OF_TEAM`. Une reprise (l'affectation de ce nom existe, non archivée, sous l'appelant) n'est pas une naissance et n'est pas bornée ;
un board sans clé n'est pas borné ; ni la racine `director` (l'Instance Master), ni l'apprentissage de `hr`, ni les conversations de
l'ADR 0050 : leur racine n'est pas celle d'un board.

*Amende l'ADR 0071, D2.* L'ADR 0071 dit « deux refus seulement » et laisse la délégation ouverte vers tout agent déclaré. D6 ajoute un
troisième refus, plus étroit : il ne vaut que si le board l'a demandé en écrivant `recruits`, et que pour une naissance. Sans la clé, D2
de l'ADR 0071 tient à la lettre.

*Ce que ce n'est pas : la liste `delegates` sur l'agent que l'ADR 0071 a écartée.* Celle-là était une liste d'autorisations portée par
chaque agent, à tenir à jour pour chaque agent ajouté. L'équipe est la liste **du board**, une seule, que le Directeur lit et édite sur
le board qu'il gouverne ; l'agent ne porte rien, et un même agent peut être borné sur un board et libre sur un autre. C'est aussi la
borne que l'ADR 0071 laissait ouverte (« rien ne la ferme »), portée par le board et non par le poste, et facultative.

**D7. Une conversation de board est en lecture seule.** Le Directeur peut parler à une recrue depuis le board : la conversation est
propre à ce board et à cet agent, et l'agent y lit les cartes et l'équipe sans rien écrire. Ce n'est ni une relève du master, ni une
affectation d'une carte : elle ne compte dans aucun nombre de missions.

*2026-11-20.* La lecture seule est **déclarée**, non prouvée. Mesure (claude 2.1.328, `bypassPermissions`, 2026-11-19) : un motif
`Bash(…)` dans `tools` laisse Bash entier, et le placer dans les interdits retire Bash entier ; Write, Edit, NotebookEdit et Agent se
retirent bien. La conversation naît donc sans ces quatre outils, Bash lu comme les motifs de lecture du module Git, et le brief de
l'agent demande de ne rien écrire ; le panneau dit « lecture seule déclarée » (`Boards.talks`). Elle est une affectation de l'agent, de
propriétaire `board:<id>`, nommée `talk-<board>-<agent>`, dont l'agent reste celui de son fichier : aucune version n'en naît. Côté
cartes, la lecture seule est tenue : Card refuse (`READ_ONLY`) toute écriture à une session issue d'une telle conversation, là où le
master du board garde les siennes.

**D8. L'équipe se dit à la naissance.** Le brief de naissance d'un orchestrateur et celui d'un master portent les ids des titulaires et
des recrues, sans les noms que `debussy board show` donne.

> **Amendement (2026-12-01, carte 277) : la recrue d'un état.**
> **D1 bis.** Un état peut nommer les recrues qu'on y attend : `[[states]] recruits = ["<agent>", …]`. C'est une intention, dessinée sur le workflow de la page de configuration. Elle ne donne aucun droit, n'entre dans aucun tirage, ne prévient personne quand une carte entre dans l'état et ne change pas la borne de délégation (D6). Chaque id est un agent déclaré et membre de l'équipe : un titulaire, ou un agent listé dans `[board] recruits`. Un board sans cette clé ne peut donc nommer que ses titulaires, et pour nommer une autre recrue il doit d'abord l'écrire, ce qui le borne. Un id n'apparaît qu'une fois par état, et le Stage Steward de l'état n'en est pas la recrue. Le refus nomme l'état et l'agent. La déclaration appartient à Board : elle reste hors de `cycle.State`, que le juge et la passe des cartes lisent.
> **D4 bis.** Un agent déclaré sur un état ne se renvoie pas : on retire d'abord sa déclaration. Le refus nomme l'état.
> **D8 bis.** La déclaration n'entre ni dans le brief de naissance ni dans `WorkflowText` : le brief du handler reste la seule instruction. Le diagramme montre l'intention, le brief décide.

> **Amendement (2026-12-14, carte 530) : ce qu'on produit dans un état, et le texte du workflow.**
> **D1 ter.** Un état déclare ce qu'on y produit : `[[states]] produces = ["<artefact>", …]`. C'est une attente affichée, sur le workflow de la page de configuration et dans `board show --workflow` ; rien ne la refuse au dépôt (décision A1) et elle reste hors de `cycle.State`. `board check` a deux refus : l'artefact est inconnu du board, ou aucun type de carte dont le chemin passe par l'état ne le déclare. Le refus nomme l'état et l'artefact.
> **D8 ter.** D8 bis est levé pour `WorkflowText` seul : sous chaque état, le texte dit « on y produit » et « y interviennent (déclarés) », où figurent les recrues de l'état et le stage steward, avec leur nom ; il marque « (verdict du Directeur) » après chaque décision, dit « à la demande » pour ce que le Directeur peut demander, et nomme le handler de chaque type. Les briefs de naissance ne changent pas, et le brief du handler reste ce qui décide.
