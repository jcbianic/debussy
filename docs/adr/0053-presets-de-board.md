# ADR 0053 — Les presets d'un board : un jeu nommé de réglages d'allure, posé d'un coup

**Statut** : proposé (2026-11-11), en attente de la confirmation du Directeur. Vient de la carte 47 : passer de « je cadre » à « je
construis » coûte plusieurs gestes (capacité du board, capacité de chaque état, pause de chaque état) et il faut se souvenir de ce
qu'on a changé pour revenir en arrière. Le numéro 0052 était déjà pris par deux branches ouvertes, d'où 0053. Ne change ni la file de
la brique Card (ADR 0034, 0036, 0037) ni la pause du board (ADR 0048).

## Les décisions

**D1. Un preset est une écriture groupée des réglages qui existent déjà, pas un mécanisme de plus.** Il nomme une capacité du board
(0 : sans limite), la capacité de certains états (0 lève la limite de l'état) et l'ensemble des états en pause. `Boards.apply_preset`
les pose en une transaction du grand livre, avec les mêmes écritures que `set_capacity` et `set_pause`. La brique Card n'apprend rien.

**D2. Un preset est complet sur ce qu'il nomme, et ne touche que cela.** Une capacité qu'il ne nomme pas reste ce qu'elle était. Pour
la pause d'état, sa liste dit les états en pause : ceux qui n'y sont pas sont repris, sinon deux presets ne s'inverseraient pas. Qui
ne nomme pas `paused` laisse les pauses telles quelles.

**D3. Il vit dans la définition du board** (`[[presets]]` de `boards/<id>.toml`), lu et validé par la grammaire comme les routines :
id unique, état connu, aucun état final en pause (il n'en a pas, ADR 0037), capacité de 0 à 99. Il se versionne avec le board et dit
les états de l'instance. Appliquer un preset ne réécrit jamais le fichier : les réglages restent ceux de la machine, dans le grand livre.

**D4. La pause du board n'en fait jamais partie** (ADR 0048) : un preset ne relance pas un board que le Directeur a arrêté exprès. Les
plafonds de Session (ADR 0049) non plus, ni les routines.

**D5. Revenir en arrière, c'est appliquer l'autre preset ; le grand livre ne garde que le dernier appliqué.** Une table `board_preset`
(`SCHEMA_V10`), une ligne par board, pour que la console le dise. La brique calcule dans sa vue `modified` : un réglage que ce preset
nomme a bougé depuis (`BoardView.presets`, `preset`, `modified`). Un preset que le fichier ne déclare plus n'est plus montré. Pas
d'historique, pas d'« annuler ».

**D6. Le core ne livre aucun preset nommé d'après un board** : il ne connaît pas les états d'un board d'instance. « Cadrage » et
« Construction » s'écrivent dans les boards des instances.

## Ce qui n'est pas décidé

Un éditeur de presets dans la console ; des presets sans définition (« tout ouvert ») ; une trace de l'application au journal du board.
