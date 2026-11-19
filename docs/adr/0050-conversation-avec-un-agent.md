# ADR 0050 — La conversation avec un agent : une affectation du Directeur, qui agit dans le dépôt de l'instance

**Statut** : proposé (2026-11-11), en attente de la confirmation du Directeur. Vient de la carte 9 : depuis la page d'un agent, le
Directeur ouvre une conversation qui agit (le cas typique : l'agent AIR qui crée ou change un agent). Étend l'ADR 0039 (les
conversations du master) à tout agent ; l'ADR 0042 règle l'affectation, dont elle est un cas.

## Les décisions

**D1. Une conversation est une affectation du rôle de l'agent, dont le Directeur est l'owner.** Elle se nomme `talk-<id>`,
`talk-<id>.2`… ; elle n'ajoute ni table ni migration. Le verbe est `Assignments.converse(id, text, caller, conversation=, new=)`, sur
le modèle de `Boards.tell` : par défaut la conversation la plus récente non archivée, sinon une nouvelle ; `conversation` en nomme une
(réveillée même archivée ; `NOT_FOUND` `CONVERSATION` si elle n'existe pas) ; `new` en ouvre une autre. Un nom libéré par
l'archivage se réutilise, comme celui d'une session.

**D2. Tout agent déclaré se converse, sans drapeau.** Le core ou l'instance le déclare, ou une affectation le joue ; un agent que
personne ne connaît est `NOT_FOUND`. Aucun agent AIR n'est livré avec elle : c'est l'instance qui le déclare, dans `agents/`.

*2026-11-19.* Une clé `conversation` d'agent a existé un temps (« l'agent se converse s'il l'écrit ») : elle est retirée, D2 reprend
sa lettre. Un fichier qui l'écrit encore est refusé, avec un message qui dit de la retirer (ADR 0067).

**D3. La conversation agit directement, dans le dépôt de l'instance, avec les outils de l'agent.** Son dossier de travail est le
parent de `agents/` ; elle ne passe pas par une proposition (celle de l'apprentissage, ADR 0042, D8, reste l'affaire de `hr`). Les
permissions sont celles que l'agent déclare (`allowed_tools`) : ce qu'il peut écrire est ce que son fichier l'autorise à faire.

**D4. C'est l'acte du Directeur seul, et il s'arrête avec Debussy.** Refusé à une session (`DIRECTOR`, exit 3) et pendant la pause
(`PAUSED`), avant que rien ne naisse. Le journal d'aucune brique au-dessus n'en garde de ligne : la conversation se lit dans ses
sessions.

**D5. Les conversations d'un agent se lisent dans `AgentDetail.conversations`**, la plus récente d'abord ; la console les montre dans
un panneau de la page de l'agent, comme celle du master d'un board. Par la CLI : `debussy agent talk --id ID [--conversation N]
[--new] TEXTE` ; par la passerelle : `POST /agents/{id}/conversations`.
