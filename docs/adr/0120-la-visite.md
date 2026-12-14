# ADR 0120 — La visite : un récit de revue qui désigne la diff au lieu de la copier

**Statut** : proposé (2026-12-11), carte 457 de l'instance medicis. Architecte : Farrenc. Construit en quatre tickets (T1 à T4). D2 amendé par la carte 458 (2026-12-11) : le préambule est gardé. D2 amendé par la carte 525 (2026-12-14) : une étape sans ancre est refusée.

## Le problème

La diff dit ce qui change, jamais pourquoi. Le pourquoi s'éparpille dans les commentaires du code et la description de la pull request.

## Les décisions

**D1. Un type d'artefact que le board déclare.** `walkthrough = true` sur un artefact de forme `file` (au plus un par type de carte, ni le
plan, ni la revue, ni le contrat). Le cœur porte le mécanisme ; le board dit qui dépose, quand, et si le dépôt bloque un passage.
La condition `{ artifact = "walkthrough" }` d'un état vaut pour tout type qui déclare cet id (elle laisse passer les autres). Un board rend
donc la visite facultative sur un type en ne la lui déclarant pas, ou en la lui déclarant sous un autre id : ce type entre dans l'état sans
visite, alors qu'un type qui la déclare sous `walkthrough` y est refusé tant qu'il n'en a pas déposé une.

**D2. La grammaire est lue une seule fois, par Artefact (`walkthrough`).** Une étape s'ouvre sur `## titre` (hors d'un bloc clôturé) ; le préambule
est gardé (voir l'amendement ci-dessous). Elle porte :
- un **pourquoi** (le reste du texte, obligatoire) ;
- des **ancres** : ```` ```diff chemin:début[-fin] [old] ````, corps vide, côté `new` par défaut ;
- des **contextes** : ```` ```langage chemin:début[-fin] ````, corps non vide (un bloc sans `chemin:lignes` reste du code du pourquoi) ;
- au plus un **point d'attention** : une citation qui s'ouvre sur `> [!WARNING]` (la syntaxe d'alerte de GitHub : le cœur n'écrit pas de
  français dans une grammaire).

Refusé `WALKTHROUGH` (sortie 2), avec la ligne : aucune étape, une étape sans pourquoi, une étape sans ancre, une ancre avec un corps ou mal écrite, un contexte
vide, deux points d'attention, une clôture non fermée, plus de 64 Ko ou de 40 étapes. La console ne lit jamais le markdown : elle dessine des
champs.

> *Amendement de la carte 458 (2026-12-11) : le préambule est gardé.* Le texte qui précède la première étape n'est plus ignoré : c'est le
> **préambule**, ce que la visite dit d'elle-même avant de commencer. Artefact le lit dans la même passe que les étapes (`walkthrough(texte)`
> rend le préambule et les étapes), si bien que la règle qui dit où s'ouvre la première étape reste écrite une fois. Il le garde dans `content`
> (`preamble`, omis quand il est vide) et le renvoie dans la vue (`ArtifactView.preamble`). La première ligne non vide, si c'est un titre de niveau 1 (`# …`),
> n'en fait pas partie : c'est le titre du fichier, et la console montre déjà celui de la carte. Le préambule est facultatif. Il n'ajoute ni
> refus ni borne, puisque celle du fichier (64 Ko) suffit. Un dépôt d'avant se relit sans préambule. La console le rend en Markdown en tête de
> la visite, comme le pourquoi d'une étape : elle ne lit toujours pas la grammaire.

> *Amendement de la carte 525 (2026-12-14) : une étape sans ancre est refusée.* Depuis la carte 458, le texte général d'une visite a sa place
> dans le préambule : une étape sans ancre n'a donc plus de raison d'être. La console n'affichait rien à droite de cette étape (sa colonne ne
> montre que les ancres de l'étape), et le dépôt l'acceptait sans rien dire. Le refus `WALKTHROUGH` nomme l'étape et sa ligne, et rappelle la
> forme attendue. Il est étape par étape, pas seulement pour la visite qui n'aurait aucune ancre : c'est ainsi que le Directeur constate le défaut.
> Une étape de clôture (« Points ouverts ») n'a pas d'épilogue : son texte va dans le préambule ou dans le pourquoi de la dernière étape. Un
> dépôt d'avant se relit depuis son `content`, sans nouveau contrôle.

> *Amendement de la carte 527 (2026-12-14) : la légende d'une ancre.* Une ancre peut porter, sur sa ligne d'ouverture, une légende d'une ligne :
> ```` ```diff chemin:début[-fin] [old] : légende ````. Le séparateur est ` : ` (avec ses espaces), comme dans `chemin:10-14 : commentaire`
> au journal (ADR 0053 D2). Un `old` placé avant le séparateur reste le côté. Artefact garde la légende dans `content` (`legend`, omise quand
> elle est vide) et la rend dans la vue (`AnchorView.legend`). Elle est facultative dans le cœur : l'exiger relève de l'instance (D6). Elle
> n'ajoute ni refus ni borne, puisque celle du fichier (64 Ko) suffit ; un ` :` sans texte reste une ancre mal écrite. Le corps reste vide :
> la légende dit, elle ne recopie pas. Une visite déposée avant cet amendement n'avait rien après l'adresse (c'était refusé) : elle se relit
> à l'identique, sans légende. L'unité reste l'ancre : la console groupe les ancres par chemin et montre sous chaque fichier les légendes
> de ses ancres.

**D3. Une ancre désigne, elle ne copie pas** (ADR 0053 D2/D4). Elle porte chemin, côté et lignes ; son empreinte (le texte des lignes au
dépôt) est gardée dans `content`, jamais montrée. Une version par commit, sans rien ajouter.

**D4. Le contexte est statique en v1.** Le lire à la demande demanderait un verbe Git, un verbe Card et une route pour un seul usage.

**D5. La péremption suit la règle des commentaires de revue**, écrite une fois (une ancre dont l'empreinte a bougé est périmée ; l'étape
reste lisible).

**D6. La « PR avare » relève de l'instance.** Le pourquoi dans la visite, un commentaire de code ne dit que ce que le code ne dit pas, la
description de PR renvoie à la visite : c'est dans la recette du type et le gabarit du développeur de l'instance, pas dans le cœur. C'est un
contrat avec les agents de chaque instance, donc difficile à défaire.

**D7. La validation d'une étape s'écrit au journal de la carte.** Une ligne `walk` de la vie de la carte (ni gate, ni trace, ni intervention,
elle ne réveille personne), sous l'empreinte qu'Artefact calcule pour l'étape (`Step.print` : l'étape gardée, sans sa place, la légende d'une ancre omise
quand elle est vide). La dernière ligne d'une empreinte dit si elle est validée ; une étape validée dont une ancre est périmée ne l'est plus à
l'écran. Seul le Directeur valide, depuis la console ; pas de CLI. Un redépôt identique garde la validation, un texte changé la fait
tomber. L'agent lit la ligne, pas la péremption : celle-ci demande la diff.
