# ADR 0100 — Le relevé de temps : toujours actif, isolé, lu en JSON

**Statut** : proposé (2026-11-24), carte 162 de l'instance medicis, « relevé de temps local, lu par un agent d'optimisation ».
Premier ticket : les requêtes de la gateway et `debussy timing top`.

## Le problème

Sur l'instance vivante, rien ne dit où part le temps : quelle route, et si c'est le verrou du ledger ou le Python. Un agent chargé
d'optimiser n'a rien à lire, rien qui le mène au code.

## Les décisions

**D1. Le relevé est toujours actif.** Aucun interrupteur : chaque requête de la gateway est comptée (sauf le flux `/changes`),
agrégée à la minute par genre, nom et version, écrite toutes les 60 s et à l'arrêt, hors du verrou du ledger. Le coût est borné par
un test (une portée et son `record`, 20 µs au plus), et le relevé se chronomètre lui-même sous le nom `timing`. Une erreur du relevé
ne fait jamais échouer une requête : elle est signalée une fois dans `gateway.log`.

**D2. Il est isolé.** `debussy/timing/` n'est ni une brique ni un module : il n'importe que la bibliothèque standard
(`test_timing_imports_the_standard_library_alone`) et trois fichiers seulement l'importent, `gateway/app.py`, `cli/app.py` et
`cli/timing.py` (un contrat de `lint-imports`). Le retirer, c'est supprimer son dossier, `cli/timing.py`, les lignes des deux `app.py`,
sa page, ses lignes d'`AGENTS.md`, le contrat et l'entrée `NOT_BRICKS` avec ses deux tests.

**D3. Le kernel porte les compteurs, le relevé les lit.** Ce qu'une portée a coûté (`LedgerTime` : durée, attente, tenue du verrou)
est compté par `Ledger.metered()`, qui ne sait rien du relevé. L'appelant ouvre la portée et passe les nombres à `record`.

**D4. Le JSON est le contrat, les fichiers sont internes.** `top --json` est un document de schéma 1, dont chaque champ est décrit
dans l'aide de la commande ; un test le fige, et changer un champ oblige à changer `schema`. Les champs que les tickets suivants
rempliront sont déjà là, à `null`. Les fichiers de `<runtime>/timings/` ne sont lus par aucun agent ni aucun autre module.

**D5. Rien de personnel n'est gardé.** Ni texte SQL, ni paramètre d'URL (le chemin du plus lent est écrit sans sa query string), ni
argument de commande.
