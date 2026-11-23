# ADR 0039 — Les conversations du master : un agent chacune, archivées comme une session

**Statut** : proposé (2026-11-10), en attente de la confirmation du Directeur. Vient de sa demande (carte 27) : le master d'un board
n'est qu'une seule conversation ; il en faudrait plusieurs, et pouvoir les archiver. S'appuie sur l'ADR 0028 (un agent est un rôle tenu
pour un owner ; il est archivé quand toutes ses sessions le sont ; son nom est libéré par l'archivage).
**Amendé par l'ADR 0076 (2026-11-19)** : une conversation du steward se retrouve par le fil de son affectation (`steward`), pas en relisant son nom.
**Amendé par l'ADR 0092 (2026-11-23)** : D2, clore est un acte d'Agent qui pose une issue (faite ou abandonnée) ; un message à une conversation close efface l'issue sans la désarchiver.

## Les décisions

**D1. Une conversation avec le master est un agent.** Un agent de rôle `board-master` dont l'owner est `board:<id>`. Les briques Agent
et Session ne changent pas : la première conversation garde le nom `master-<id>`, les suivantes sont `master-<id>.2`, `.3`… (le premier
nom que ne tient aucune conversation non archivée). Écarté : une nouvelle session du même agent, qui ferait partager le nom et rendrait
l'archivage ambigu (l'agent n'est archivé que si toutes ses sessions le sont).

**D2. Archiver une conversation, c'est archiver sa session** : un seul acte, celui de Session (ADR 0028, D3) ; le board n'a pas de verbe
d'archivage. La conversation sort de la liste par défaut, son nom est libre, un message qui la nomme la réveille.

**D3. Où va un message.** `Boards.tell(key, text, caller, conversation=, new=)` : la conversation nommée (archivée ou non ; inconnue :
`NOT_FOUND`/`CONVERSATION`) ; une nouvelle si `new` ; par défaut la plus récente non archivée, et s'il n'y en a aucune, une conversation
naît. C'est le board qui le décide ; la console ne fait que nommer celle que le Directeur a choisie. `ask_type` et la réparation d'un
fichier illisible suivent le défaut.

**D4. Le board les rend** : `BoardDetail.conversations` (les agents, archivés aussi, la plus récente d'abord) et `BoardDetail.master`,
la session courante de la conversation par défaut.

**D5. Le titre d'une conversation est celui de sa session.** Le master l'écrit (`debussy session annotate --title "…"`, que Session
permet déjà à la session elle-même), le brief le lui demande (après sa première réponse, et quand le sujet change), une relève le
garde : la nouvelle session naît avec le titre de l'ancienne, sinon avec `Master du board …`. Ni verbe, ni table, ni migration. Déclaré,
jamais prouvé (ADR 0018) : rien ne force le master à titrer, une conversation non titrée garde le titre par défaut. Écarté : un titre
tenu par l'affectation, qu'il faudrait accorder à celui de la session.

## Ce qui n'est pas décidé

L'archivage automatique d'une conversation qui se remplit ; nommer la conversation dans la ligne `told` du journal du board ; un titre
donné par le Directeur depuis la console (la route `annotate` existe déjà).
