# ADR 0068 — Le gardien d'un document : `owns`, un agent seul à écrire ses chemins

**Amendé par la carte 420** : le premier message d'une session ne liste plus les chemins gardés par les autres, il renvoie à `debussy agent documents` (voir la note sous D5).

**Amendé le 2026-12-22** : la consigne sur les documents vient après le brief de la naissance, plus avant (voir la seconde note sous D5).

**Amendé par l'ADR 0116 (D4)** : les documents gardés vont à un module à côté, propriétaire opaque ; `converse` perd `about`.

**Statut** : accepté (2026-11-17), carte 28 (volet B de la carte 24), avec le Directeur. Le cadrage (artefact 586) proposait deux modes de
lecture après le doute du Directeur sur la lecture des documents gardés ; l'emplacement par défaut est `repo:`.

## Le problème

N'importe quel agent peut écrire dans n'importe quel document : rien ne dit qui répond de la roadmap, de l'architecture ou du design
system. Les documents dérivent, et deux agents se contredisent en les modifiant en parallèle.

## Les décisions

1. **`owns`, dans le fichier de l'agent** (`agents/<id>.toml` de l'instance) : la liste des chemins qu'il garde. Chaque entrée est une
   chaîne (`"repo:docs/architecture/"`) ou une table `{ path = "instance:roadmap/", mode = "strict" }`. Le fichier de l'instance est la
   seule déclaration : un board ne l'écrit pas (comme le département et la ligne). Il ne fait pas la version de l'agent (comme eux).
2. **La portée** : `repo:<chemin>` (le dépôt du Product) ou `instance:<chemin>` (le dossier de l'instance). **Sans préfixe, `repo:`** : la
   vérité sur le Product vit avec le code, passe en pull request et se lit hors de Debussy ; `instance:` reste explicite pour les
   notes propres à l'agent. Un chemin est relatif, sans `..`, normalisé (`docs//a/` vaut `repo:docs/a`).
3. **Un seul gardien par chemin.** Deux agents qui gardent le même chemin, ou des chemins imbriqués (comparés par dossier : `docs` tient
   `docs/x`, pas `docs2`), de la même portée, sont refusés : le fichier de chacun est illisible (`BAD_AGENT`, dit par `debussy agent list`),
   l'agent n'est pas lancé, et le message nomme les deux. Les chemins d'un même agent peuvent s'imbriquer.
4. **Le mode**, choisi par le gardien, par chemin :
   - `shared` (défaut) : les autres agents lisent, n'écrivent pas ; pour un changement, une requête au poste du gardien (ADR 0051), qui
     décide, écrit et répond ;
   - `strict` : les autres ne lisent ni n'écrivent ; toute question passe par une requête au gardien, seule porte, seul point de vérité,
     sans pollution du contexte des autres.
5. **L'application est une consigne** : le premier message de la session d'un agent (avant le brief de sa naissance) liste les chemins
   que les **autres** gardent, avec leur mode, et au gardien les siens. Elle est relue à la relève (le brief est redit). Une session qui
   a déjà commencé garde sa consigne : un `owns` changé vaut pour les affectations nées après.
   > **Note (carte 420)** : le premier message ne liste plus les chemins des autres. Une seule ligne, présente quand un autre agent garde
   > au moins un chemin, renvoie à `debussy agent documents`. Sans `--name`, cette commande rend les documents que gardent les agents de
   > l'équipe de l'appelant (ADR 0079 : titulaires et `recruits`), groupés par agent ; `--owner <kind>:<ref>` en choisit une autre. C'est
   > `--owner` et non `--board`, parce que la brique Agent ne nomme aucune brique au-dessus (ADR 0016). `conflict()` reste global : un
   > chemin n'a qu'un gardien dans toute l'instance. Le bloc « Documents que tu gardes » du gardien ne change pas.

   > **Note (2026-12-22)** : un premier message dit d'abord qui est l'agent et ce qu'il doit faire. Son ordre est : le brief de l'agent,
   > le brief de sa naissance, la consigne sur les documents, la ligne vers `debussy help`. Le contenu de la consigne ne change pas.
6. **Hors de cette carte** : le refus mécanique (l'outil d'écriture, de lecture, de recherche, le shell, qui refusent un chemin gardé).
   Un `strict` n'est pas étanche tant qu'il n'est pas fait ; c'est la carte suivante, plus lourde pour `repo:` dont les fichiers sont dans
   le clone.

## Amendement (2026-11-18) : les documents se voient, se lisent, s'éditent et s'interrogent depuis la page de l'agent

Le Directeur, devant la première démo : ce qu'il veut, c'est voir sur la page de l'agent les documents qu'il garde, les consulter, les
éditer, et lui poser des questions, en général ou sur un document (cadrage v3, avec ses recommandations).

7. **Un document est un fichier Markdown sous un chemin de `owns`.** Le fichier reste la vérité : `repo:` se lit dans le clone du Product
   (celui d'un board dont le dépôt par défaut est le `product` de l'instance, trouvé à la demande par la racine, `build.product_clone` ; sans
   clone, le chemin le dit et ne se lit pas), `instance:` dans le dépôt de l'instance. La page liste les `.md` sous chaque chemin (pas les
   dossiers cachés, 500 au plus), ouvre un fichier (512 Ko au plus) et le rend. Un chemin hors de ceux que l'agent garde, avec `..`, qui
   n'est pas du `.md`, ou qui sort du dépôt (lien) est refusé. D'autres types (diagramme, page HTML) viendront par le suffixe du fichier.
8. **Le Directeur édite directement** (il est au-dessus du gardien) : le texte est écrit tel quel dans le fichier (à committer, comme
   un `skills` installé), et l'édition est tracée dans le runtime (`<runtime>/documents/<agent>.jsonl` : quand, qui, combien). La page
   montre la dernière. Le gardien en est **informé à sa prochaine affectation** : le premier message liste les documents que le Directeur a
   modifiés depuis la naissance de la dernière. Aucun autre agent n'édite par cette voie.
9. **La question** passe par la conversation de l'agent (ADR 0050), pas par un nouveau canal : `POST /agents/{id}/conversations` prend un
   `document` ; le texte actuel du document part avec la question, et la réponse s'affiche dans le panneau de conversation de la page. Tout
   agent se converse (ADR 0050, D2) : la question est toujours offerte.
10. **`strict` reste déclaratif** : il ne concerne que la lecture par les *autres agents* ; le Directeur lit et édite tout par la page. Le
    canal « requête adressée au poste du gardien » entre agents (ADR 0051, encore « proposé ») n'est pas branché : c'est la carte suivante.

Ce que ça ajoute : `agent/documents.py` (`Assignments.documents` : `listing`, `read`, `write`), les routes `GET /agents/{id}/documents`,
`GET /agents/{id}/documents/read?path=`, `PUT /agents/{id}/documents`, `debussy agent documents`, l'onglet « Documents » de la page de l'agent.

## Ce que ça change

`Agent.owns` (`identity.py`) ; `identity.conflict` et `identity.owning` (purs) ; `Assignments` refuse à la naissance et à la lecture
d'un fichier en conflit, et ajoute la consigne au brief de l'affectation. Ni le schéma du registre ni la version d'un agent ne bougent.
