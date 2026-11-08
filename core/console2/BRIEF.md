# Chantier : console v2 de Guildery

> **2026-11-08.** `bin/land` n'existe plus (voir `AGENTS.md` § Procédure). Ce brief est historique.

Console v2, en parallèle de la v1 (`bin/console`, :8905). Branche `console-v2`, worktree `../guildery-console-v2`.

## Contexte

Debussy (`../debussy`, commit 791c1b0) a une console Nuxt 4 + Nuxt UI dans `proto/console`. Elle parle à son cœur par une passerelle : snapshot, stream et commandes, définis dans `core/src/gateway/contract.ts` et `contract/*.ts` (ADR 0002). La console sait déjà tourner avec un adaptateur http (`CONSOLE_CORE_URL`) ou un mock. On ne touche pas à la v1. On construit un adaptateur « passerelle » côté Guildery qui parle ce contrat, et on reprend la console Nuxt telle quelle.

## Périmètre (4 écrans, rien d'autre)

Header, sidebar gauche, board d'auto-amélioration, page de détail d'une carte. Tout le reste (home, control, conversations, réglages, chat dock) est masqué via le champ `unavailable` du snapshot, pas simulé.

## Règles du dépôt (AGENTS.md)

- Worktree : `git -C "$GUILDERY_HOME" worktree add ../guildery-console-v2 -b console-v2 main` (déjà créé). Tout commit se fait dans ce worktree. Atterrissage : `bin/land console-v2`. `bin/land` refuse si le nombre de tests baisse ou si un test est supprimé : chaque jalon ajoute ses tests dans `core/tests/` (hermétiques).
- Guildery est EN PAUSE (`operating/PAUSE`) : ne pas le reprendre. Le worktree a un runtime vide ; pour lire le vrai état, la passerelle prend une variable `GUILDERY_STATE_HOME` (lecture seule) qui pointe vers le checkout vivant.
- Ne toucher QUE : `core/console2/`, `bin/gateway`, `core/tests/gateway*`. Le glossaire (`docs/GLOSSARY.md`, `docs/`) et les skills (`.claude/`) sont faits dans une autre session : zéro chevauchement.
- Ports : passerelle 8910, Nuxt dev 3150 (éviter 8902-8905 et 3200-3299, pris par les stacks). Node 24 (`core/ops/systemd/guildery-.service.d`). Hôte 127.0.0.1, sans en-tête Origin (le client http de Debussy l'exige).
- Mots affichés : classiques (Board, Cadrage, Release, Session...), PAS le lexique musical (`docs/operating/lexicon.md` est abandonné). Tous les libellés dans UN fichier `core/console2/app/utils/labels.ts`, pour que le glossaire puisse les changer ensuite sans toucher aux composants.

## Jalons (un landing par jalon, chacun utilisable)

**J0 - Découverte (aucun code).** Écrire `console2/MAPPING.md` : correspondance carte Debussy ↔ objet Guildery. Pistes à vérifier, pas à croire :
- carte = proposition d'amélioration : `memory/log/proposals/*.json` (296 fichiers ; champs `id`, `kind`, `title`, `problem`, `evidence`...) + sa session `improve-<id>` (`runtime/sessions/*.json`, role `improve-*`) + événements `land.ok` / `land.refused` (`memory/log/events/<jour>.jsonl`). Depuis 2026-11-06 : un seul chemin, orchestré (journal `memory/log/cards/<id>.jsonl`, session `card-<id>`) ; les anciennes cartes sont des archives en lecture seule, les contextes de production sont refusés.
- étapes du board (`steps`) : à dériver de cet état (proposée, en file, en cours, atterrie, refusée...). Lire `bin/tick`, `bin/guildery`, `bin/land` et `bin/console` (8400 lignes, endpoints `/api/proposal`, `/api/state`...) pour trouver où et comment la v1 donne le « go ».
- Lister aussi ce qui manque pour chaque champ du contrat et décider s'il va dans `unavailable`.

**J1 - Copie.** Copier `proto/console` vers `core/console2/` et vendre le contrat (`core/src/gateway/contract*` vers `core/console2/contract/`, avec le commit source en en-tête) : pas d'import entre dépôts. `pnpm install`, typecheck, tests, et la console tourne en mock sur :3150.

**J2 - Passerelle en lecture.** `bin/gateway` sert : `/api/state`, `/api/stream` (SSE, battement 15 s, `rev` strictement croissante qui suit le contenu), `/api/card/:id`, `/api/sessions`, `/api/session/:id`, `/api/host`. Lecture seule, dérivée des fichiers de J0. Le même test de contrat que Debussy (`server/gateway/gateway.test.ts`) passe contre elle. Critère : la console v2 branchée sur le vrai état (`GUILDERY_STATE_HOME`) affiche header, sidebar, board et détail de carte, avec les vraies propositions.

**J3 - Commandes.** Seul le go/verdict sur une carte, et en passant par le même chemin que la v1 (appeler le script ou l'endpoint existant, ne JAMAIS réimplémenter la règle). Refuser toute autre commande avec « unsupported ».

**J4 - Service.** Unité systemd `guildery-console2` (`core/ops/systemd/`), dans le même esprit que `guildery-console.service`. Ne se lance que sur demande du Director.

## Définition de terminé (par jalon)

`bin/test` vert ; smoke test réel dans le worktree décrit dans le message de commit ; le board v2 et le board v1 montrent le même nombre de cartes par étape sur le même état.

## Ne pas faire

Modifier l'état vivant depuis un worktree ; reprendre Guildery ; écrire dans `memory/`, `bridge/` ou `operating/` depuis la passerelle, sauf par les commandes servies (le go, J3, `release-*`) et par les boucles de fond de la v1 (`loops.py`, Directeur 2026-10-31 : la passerelle n'est plus « lecture seule » ; `GATEWAY_LOOPS=auto`, seulement si `guildery-console` est inactif) ; copier le superviseur/mise à jour de Debussy (ADR 0013) ; simuler une donnée absente.

## À vérifier en J0 (non vérifié à la rédaction)

- La correspondance carte ↔ proposition est une hypothèse (seule la structure d'un fichier de proposition et d'un enregistrement de session a été lue).
- Où la v1 donne le « go » (`/api/proposal` est une piste).
- `pnpm` et Node 24 disponibles sur la machine.
