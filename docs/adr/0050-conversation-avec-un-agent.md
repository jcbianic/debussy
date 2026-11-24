# ADR 0050 — La conversation avec un agent : une affectation du Directeur, qui agit dans le dépôt de l'instance

**Statut** : proposé (2026-11-11), en attente de la confirmation du Directeur. Vient de la carte 9 : depuis la page d'un agent, le
Directeur ouvre une conversation qui agit (le cas typique : l'agent AIR qui crée ou change un agent). Étend l'ADR 0039 (les
conversations du master) à tout agent ; l'ADR 0042 règle l'affectation, dont elle est un cas.
**Amendé par l'ADR 0076 (2026-11-19)** : une conversation avec un agent se retrouve par le fil de son affectation (`talk`), pas en relisant son nom `talk-<id>`.
**Amendé par l'ADR 0092 (2026-11-23)** : D1, une colonne et sa migration (`assignments.outcome`, l'issue d'une conversation) là où D1 disait « ni table ni migration » ; « réveillée même archivée » est inchangé.

## Les décisions

**D1. Une conversation est une affectation du rôle de l'agent, dont le Directeur est l'owner.** Elle se nomme `talk-<id>`,
`talk-<id>.2`… ; elle n'ajoute ni table ni migration. Le verbe est `Assignments.converse(id, text, caller, conversation=, new=)`, sur
le modèle de `Boards.tell` : par défaut la conversation la plus récente non archivée, sinon une nouvelle ; `conversation` en nomme une
(réveillée même archivée ; `NOT_FOUND` `CONVERSATION` si elle n'existe pas) ; `new` en ouvre une autre. Un nom libéré par
l'archivage se réutilise, comme celui d'une session.

**D2. Tout agent déclaré se converse, sans drapeau.** Le core ou l'instance le déclare, ou une affectation le joue ; un agent que
personne ne connaît est `NOT_FOUND`. Aucun agent AIR n'est livré avec elle : c'est l'instance qui le déclare, dans `agents/`.

**D3. La conversation agit directement, dans le dépôt de l'instance, avec les outils de l'agent.** Son dossier de travail est le
parent de `agents/` ; elle ne passe pas par une proposition (celle de l'apprentissage, ADR 0042, D8, reste l'affaire de `hr`). Les
permissions sont celles que l'agent déclare (`allowed_tools`) : ce qu'il peut écrire est ce que son fichier l'autorise à faire.

**D4. C'est l'acte du Directeur seul, et il s'arrête avec Debussy.** Refusé à une session (`DIRECTOR`, exit 3) et pendant la pause
(`PAUSED`), avant que rien ne naisse. Le journal d'aucune brique au-dessus n'en garde de ligne : la conversation se lit dans ses
sessions.

**D5. Les conversations d'un agent se lisent dans `AgentDetail.conversations`**, la plus récente d'abord ; la console les montre dans
un panneau de la page de l'agent, comme celle du master d'un board. Par la CLI : `debussy agent talk --id ID [--conversation N]
[--new] TEXTE` ; par la passerelle : `POST /agents/{id}/conversations`.

*Amendé le 2026-11-18 (carte 23, le Directeur : tout agent doit pouvoir converser)* : D2 est enfin ce que fait le code. Le drapeau
`conversation` du fichier d'un agent (`conversation = true`, `AgentView.conversation`, `Recruit.conversation`) et le refus
`CONVERSATION` qui l'accompagnait sont supprimés ; la console propose « Converser » partout où l'identité d'un agent est montrée.
`converse` ne refuse plus que ce que D4 dit (le Directeur seul, pas pendant la pause). Un fichier qui écrit encore `conversation = …`
est refusé, la clé étant dite révolue (comme les clés révolues de l'ADR 0067) : on la retire, `false` n'interdit plus rien. Ce que D3 dit reste vrai et pèse davantage :
la conversation agit dans le dépôt de l'instance avec les outils que l'agent déclare (`allowed_tools`), et plus aucun agent ne peut s'y
soustraire par son fichier.

*Amendé le 2026-11-23 (carte 118, T1 : une seule porte)* : `converse` est la seule porte d'une conversation, quelle que soit la brique qui la
tient. Le Board Steward (ADR 0039), les recrues d'un board (ADR 0079) et la carte y passent ; aucune ne compose plus de nom ni ne cherche
son fil. `at` dit où elle se tient (owner, dossier, brief, titre, marque `read_only`, fil `thread`, et pour un poste le rôle tiré, le seuil
et la relève) ; un `id` vide est `at.role`, et le fil se cherche alors par owner et fil seuls. Agent compose les noms (`talk-[<ref>-]<id>`,
`steward-<ref>`) et dit les refus : `director_only` (vrai par défaut) porte D4 (`DIRECTOR`, `PAUSED`) et `UNKNOWN`, chacun en un seul texte,
les mêmes mots sur la page d'un agent, d'un board et d'une carte. Faux pour la conversation d'un poste (le steward d'un board), ouverte au
moteur et aux sessions, où la pause est celle de la session. La relève à l'instant est gardée : la conversation arrivée à son seuil retient
le message, et Board relève aussitôt celles de ce board qui sont à leur seuil avec un message en attente. Que la conversation d'une
recrue n'écrive sur aucune carte (D7 de l'ADR 0079) se lit dans sa marque `read_only`, jamais dans son nom.

*Amendé le 2026-11-23 (carte 118, T2 : les sujets de l'Instance Steward sont ses conversations)* : l'instance passe elle aussi par
`converse`. Un sujet (`Upkeep.start`) est une nouvelle conversation du steward de l'instance, jouée par son agent, fil `steward`, nommée
`steward-<ref du steward>[.n]` ; une discussion à propos d'un agent (`Upkeep.discuss`) est son fil `about:<id>`, nommé `agent-<id>[.n]`,
avec `director_only` par défaut, donc les refus d'Agent et non plus les siens. Le steward naît toujours une seule fois et reste propriétaire :
les anciens sujets (rôle `instance`) et les anciens fils `agent-*` restent dans ses fils, sans migration. Le droit de redémarrer l'instance
et la liste de ses sessions reposent sur « une session d'une affectation que possède le steward », anciennes comprises ; le rôle `instance`
et son template sont supprimés (un fichier tiré de ce template se lit toujours). Seul Agent trouve une conversation : `free` et `pick`
ne sont plus exportés, et un contrat `lint-imports` interdit à Board, Card, Instance, la CLI et la passerelle d'importer
`debussy.agent.conversation`.
