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

## Options écartées

- **Un parcours moqué** : il demande une gateway de fixtures ; le parcours réel moque déjà l'extérieur.
- **Une recette à deux modes** : une recette est une seule commande, que Debussy compare à celle du job.
- **Les clés `heavy` et `timeout`** sur la recette.
- **`[[test]]` absorbé dans le catalogue** : un changement de format des boards des instances, à cadrer dans une carte à part.

## Les gardes

- Les tests de la grammaire (`test_board_model.py`), du Chantier (`test_worksite_server.py`), de Card (`test_card_server.py`), de l'écran
  de confiance (`test_board_library.py`, `Screen.test.ts`) et de `board show` (`test_board_cli.py`).
