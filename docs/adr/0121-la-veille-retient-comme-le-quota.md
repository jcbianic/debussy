# ADR 0121 — La veille retient comme le quota

**Statut** : proposé (2026-12-12), carte 466 de l'instance medicis. Architecte : Farrenc. Précédent : ADR 0094, D4.

## Le problème

Quand le Mac se met en veille, Claude Code sort avec le code 1 et un message (« Your computer went to sleep mid-response », « Connection lost while your computer was asleep », ou « Request timed out » au réveil). Debussy enregistre un run `failed`, avertit le propriétaire, et rien ne relance la délégation. Debussy ne tue rien : la coupure vient de la CLI.

## Les décisions

**D1. La veille se mesure dans le superviseur du run** (ticket T2), pas avec `kern.sleeptime` : `_supervise.py` vit aussi longtemps que la CLI et lit deux horloges au départ et à l'arrivée, une qui avance pendant la veille et une qui s'arrête. Le résultat, en secondes, est écrit dans `<run>.slept` avant `.rc`. `kern.sleeptime` ne donne que la dernière veille, est propre à macOS et ne dit rien d'une machine d'atelier.

**D2. Le verdict se rend une fois, au settle, et reste sur le run : `runs.sleep_cut`** (0/1, migration 133). Le compte « d'affilée » et la mesure de l'OS ne sont pas sur le run : les dériver à chaque lecture obligerait tout lecteur à connaître l'historique. Pas de rattrapage : les coupures passées restent des échecs.

**D3. Une seule question : « ce run est-il une attente ? »** `model.cut(run)` répond `quota`, `sleep` ou `""`. `rollup`, `_settle`, `_rearm`, `ended()` et `store.cut()` passent par elle, avec `CUT_NOTES`, `CUT_SETTLED` et `resumable`. `cut_at` reste la coupure par le quota.

**D4. Le verdict est une fonction pure** (`model.sleep_cut`) : un run `failed`, code 1, sans outil manquant, dont le résultat contient une phrase de `SLEEP_SAID`, ou `Request timed out` quand la machine a dormi pendant le run (`SLEPT_S`). Au-delà de `SLEEP_CUTS` (3) coupures d'affilée, la suivante est un échec ordinaire, détail « coupé par la veille 4 fois de suite : échec », et le propriétaire est prévenu. Tout autre run, une coupure par le quota comprise, remet le compte à zéro.

**D5. La reprise prend le chemin du quota** : `store.cut()`, les barrières, `_rearm`, une note et `send`. Seul ajout : `_rearm` refuse tant que `SLEEP_RESUME_S` (60 s) ne se sont pas écoulées depuis la fin du run, le temps que le réseau revienne. Pendant ce délai, un mot du Directeur à la session retenue attend aussi.

## Écarté

`caffeinate` tant qu'un run vit : un choix d'énergie et de batterie qui revient au Directeur, et qui ne sauve pas un capot fermé. Le harnais Vibe, `queue._expire` et les runs `lost` par lots restent hors périmètre.
