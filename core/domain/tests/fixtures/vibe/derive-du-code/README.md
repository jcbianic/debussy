# Dérivé du code, non observé : à confirmer avec une clé

Ces fixtures ont été **fabriquées à la main** (carte 101, T3) d'après le code installé de `mistral-vibe` 3.1.4 : les modèles
`PublicMessageEntry`, `PublicEffectEntry` (`vibe/app_server/models.py`, `_effect_models.py`) et le schéma de `export.json` observé sans clé
(`../refused-key/export.json`). Aucun run réel n'a produit ces fichiers : il n'y avait pas de `MISTRAL_API_KEY`.

Ce qui est supposé, donc à confirmer avec une clé : que le flux `--output streaming` porte, comme son premier événement mesuré, les
entrées publiques en camelCase (`message`, `effect` avec `detail.toolName`, `detail.input`, `state.status`, `state.outputText`, `toolCallId`) ;
que chaque entrée n'y est écrite qu'une fois, à l'état fini (le lecteur retient pourtant la dernière version de chaque `id`) ; les valeurs de
`cost_usd`, `steps` et `outcome` d'un run réussi, et l'issue `terminated` avec le code de sortie 3 d'un SIGTERM.

Un dossier par cas : `new-run`, `resume` (même `sessionId`, coût du run seul), `sigterm`, `tools` (bash, écriture, remplacement, lecture, skill,
et un `bash` en échec), `probe`. Chacun : `stdout.jsonl` (le flux) et `export.json`.
