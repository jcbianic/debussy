# ADR 0067 — Le gardien d'un document : `owns`, un agent seul à écrire ses chemins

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
6. **Hors de cette carte** : le refus mécanique (l'outil d'écriture, de lecture, de recherche, le shell, qui refusent un chemin gardé).
   Un `strict` n'est pas étanche tant qu'il n'est pas fait ; c'est la carte suivante, plus lourde pour `repo:` dont les fichiers sont dans
   le clone.

## Ce que ça change

`Agent.owns` (`identity.py`) ; `identity.conflict` et `identity.owning` (purs) ; `Assignments` refuse à la naissance et à la lecture
d'un fichier en conflit, et ajoute la consigne au brief de l'affectation. Ni le schéma du registre ni la version d'un agent ne bougent.
