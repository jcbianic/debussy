# ADR 0099 — La recette : une commande que le board nomme une fois, et que ses types d'artefact citent

**Statut** : accepté (2026-11-26), le Directeur : Go du cadrage de la carte 187. Décidé en tranches (T1 : le catalogue et le serveur qui
cite sa recette ; T2 : déclarer et consulter les recettes de `captures` et `file` ; T3 : produire ; T4 : `{ tested = true }` ; T5 : la
console) ; cet ADR est écrit avec T1 et dit déjà ce que T2 à T4 tiendront. Amende l'ADR 0097, D1. Ne change rien à ce que fait un agent
(ADR 0063).

## Le contexte

Les commandes que le board exécute (le serveur de dev, les tests, les captures) sont dispersées dans son fichier, chacune dans sa clé,
et l'écran de confiance d'un board tiré d'une bibliothèque n'en montrait qu'une partie. Deux types qui lancent la même commande la
recopient et peuvent diverger.

## Les décisions

**D1. Le catalogue, un mot par recette.** Le board déclare `[[recipes]]` : un `id` (un mot), un `label`, `run` (découpé comme un
`[[test]]` et lancé sans shell), `cwd`, `repository` et `ready`. Une recette qu'aucun type ne cite est refusée.

**D2. Le renvoi va du type vers la recette, et la forme décide qui lance.** Un type d'artefact cite une recette par `recipe =`. Pour un
`server`, c'est le Directeur qui lance (ADR 0097, D7) ; pour `captures` et `file` (T2, T3), c'est Debussy, par la file.

**D3. Le `server` cite sa recette ; `ready` vaut 60 s par défaut.** La grammaire résout la recette dans le type (`run`, `cwd`,
`repository`, `ready`) : Card, le Chantier et la gateway lisent la commande là où ils la lisaient. `ready` va de 1 à 30 minutes et est
gardé dans l'enregistrement du serveur (`Record.within`, 0 : le défaut du Chantier), si bien qu'un enregistrement écrit avant se relit
tel quel. Les clés à plat (`run`, `cwd`, `repository`) d'un `server` sont l'ancienne forme : relues une version encore et signalées
(`Former`), refusées combinées avec `recipe`. `{out}` est refusé dans une recette qu'un `server` cite.

**D4. La règle de `{out}`** (T2). Une recette citée par `captures` ou `file` contient `{out}`, le dossier où elle produit ses fichiers ;
une recette citée par un `server` n'en contient pas.

**D5. « Vérifié » veut dire « Debussy a lancé la commande du board et a vu 0 à ce commit »** (T3). Les refus : `RECIPE` (un dépôt à la
main sur un type lié à une recette), `DIRTY` (l'arbre a des modifications non commitées), `COMMIT` (le manifeste n'est pas au commit lu),
`MOVED` (le board a changé entre le job et le dépôt).

**D6. `{ tested = true }`** (T4) : la condition se compte depuis l'entrée de la carte dans l'état.

## Amendement de D2 (carte 471) : un `link` lancé par le Directeur, lien par lien

Un type de forme `link` peut citer une recette : la commande qui **fusionne une PR**. Le Directeur la lance depuis l'onglet Changements
d'une carte ou par `debussy card merge`, une PR à la fois ; aucun agent ne la lance.

**Pourquoi cette exception à « ce qu'un agent peut faire, il le fait » se défend.** La fusion est irréversible, et la règle de fusion est
celle de l'instance (squash, script maison) : elle ne se délègue pas à la session qui a écrit le code. La ligne que le core ajoute à la
description du type (`prompts._typed`) dit au handler que la recette n'est pas la sienne, car il lit la commande et il a `gh`. Un droit
ne fait pas frontière : c'est une consigne, comme pour `server`.

**A1. L'établi, hors de tout dépôt.** La commande tourne dans l'établi de la carte (*bench*), qui existe aussi pour une carte à un atelier.
`gh pr merge {url}` agit sur la forge par l'adresse et n'a besoin d'aucun arbre ; lancé dans un worktree, il échoue à son checkout local
après avoir fusionné. La recette refuse donc `cwd` et `repository`. Un script maison se cite par son chemin absolu ou par le PATH.

**A2. Quatre variables.** `{url}` (l'adresse de la PR), `{number}`, `{repository}` (`owner/name`) et `{card}`. Toute autre variable est
refusée, `{out}` et `{port}` avec leur raison ; `ready` aussi (c'est le délai d'un serveur). Une recette n'a qu'un usage : citée par un
`link`, elle n'est citée par aucune autre forme, et réciproquement ; le refus tombe là où le second la cite.

**A3. Un délai fixe de 2 min, et le résultat est celui que dit la forge.** Pas de clé `timeout` (écartée plus haut). L'état de la PR est
relu après la commande : fusionnée, c'est un succès quel que soit le code ; hors délai ou en échec et non fusionnée, c'est un échec ;
code 0 et PR encore ouverte (fusion automatique programmée), c'est « non fusionnée ».

**A4. Le handler n'est réveillé que sur une fusion réussie**, par un message qui porte des données et un pointeur, sans instruction
(ADR 0017, A12). Un échec reste au journal de la carte et dans la console, pour ne pas griser le bouton d'un réessai.

**Les gardes de la fusion** (carte 471, T2) : appelant Directeur ; carte vivante ; PR d'un dépôt du board ; type qui cite une recette ;
aucun agent au travail sur la carte ; PR ni fusionnée ni fermée ; pas de fusion de cette PR déjà en cours.

Ce que T1 livre : la grammaire (un board déclare la recette, `board show` refuse une recette mal formée) et la ligne du handler. Rien ne la
lance encore.

## Amendement de D2 (carte 545) : la recette de publication

**A5. Une seconde clé sur le `link`, `publish = "<id>"`**, à côté de `recipe`. Elle cite une recette du board qui publie sur la PR la revue
que le Directeur a écrite sur la diff. Mêmes règles que pour la fusion (l'établi, hors de tout dépôt : ni `cwd`, ni `repository`, ni `ready`,
ni `{out}`, ni `{port}`) et **cinq variables** : les quatre de A2 plus `{review}`, le chemin du fichier JSON de la revue. `{review}` est
refusé dans une recette de fusion. Une recette n'a qu'un usage : une recette de fusion ne se cite pas non plus comme recette de publication.

**A6. L'établi porte la revue.** Avant de lancer la commande, Debussy écrit `review-<artefact>.json` dans l'établi de la carte : le corps
que GitHub attend (`commit_id`, `event`, `body`, `comments[]`), que le module Git compose. La recette ne fait que l'envoyer
(`gh api … --input {review}`) ; elle ne choisit ni les lignes ni le texte.

**A7. Même délai de 2 min, et le code est le seul résultat.** Debussy ne lit pas les revues de GitHub : code 0, la publication est
`published` ; hors délai, `timeout` ; autre code, `failed`. Un échec laisse les commentaires à publier.

**A8. Le verrou `PUBLISHING` et `--settle`.** Un début sans fin se lit comme une publication en cours, et il ne s'en lève pas avec le temps :
une fin ne manque que si le processus est mort. `debussy card publish --settle published|unpublished` écrit la fin que le Directeur dit
avoir vue sur la PR : `published` compte les commentaires du début comme publiés, `unpublished` les laisse à publier.

## Options écartées

- **Un parcours moqué** : il demande une gateway de fixtures ; le parcours réel moque déjà l'extérieur.
- **Une recette à deux modes** : une recette est une seule commande, que Debussy compare à celle du job.
- **Les clés `heavy` et `timeout`** sur la recette.
- **`[[test]]` absorbé dans le catalogue** : un changement de format des boards des instances, à cadrer dans une carte à part.

## Les gardes

- Les tests de la fusion (`test_card_merge.py`), de la grammaire (`test_board_model.py`, dont la recette d'un lien), du Chantier (`test_worksite_server.py`), de Card (`test_card_server.py`), de l'écran
  de confiance (`test_board_library.py`, `Screen.test.ts`) et de `board show` (`test_board_cli.py`).
