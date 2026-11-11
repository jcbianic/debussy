# ADR 0048 — La pause d'un board : il ne démarre plus rien de nouveau, sa capacité reste ce qu'elle était

**Statut** : proposé (2026-11-11), en attente de la confirmation du Directeur. Vient de sa demande (carte 61) : une affordance dans la
console pour mettre un board en pause puis revenir au réglage de capacité précédent, dont l'effet serait « le même que de passer en
capacité 0 ». Or la capacité 0 est « aucune limite » (ADR 0034, D1) : la poser lèverait la limite, l'inverse de l'effet voulu. La pause
ne s'exprime donc pas par la capacité. Amende l'ADR 0034 (D5 : la pause est l'autre manière de ne rien démarrer) ; l'ADR 0037 règle la
pause d'un état, qui reste à part.

## Les décisions

**D1. La pause d'un board est un drapeau à part ; la capacité n'est pas touchée et 0 reste « aucune limite ».** Le grand livre garde
depuis quand : une table `board_pause` (`SCHEMA_V9`) a une ligne par board en pause, avec l'heure de sa pause ; remettre en pause un
board déjà en pause garde la première. Reprendre efface la ligne ; la capacité, ou l'absence de limite, n'a jamais bougé : rien à
mémoriser ni à restaurer. Une table à elle, et non une colonne de `board_capacity`, parce que fixer la capacité à 0 supprime sa ligne
(« 0 lifts it ») : le drapeau y aurait été effacé quand le Directeur lève la limite pendant la pause. La brique Board la garde
(`Boards.set_pause` sans état, `Boards.paused`) et la dit dans sa vue (`BoardView.paused`).

**D2. Une pause ne retient que ce qui est nouveau.** La brique Card donne à un board en pause zéro place libre (`Turns.paused` :
`free` et `spare` valent 0) : toutes les cartes qui attendent font la file, dans l'ordre de leurs numéros, et la passe
(`Cards.sweep`), la naissance d'une carte et le message d'attente restent tels quels. Les cartes au travail finissent, et gardent leur
place dans le compte : la pause n'interrompt rien, comme une capacité baissée (ADR 0034, D5). À la reprise, la passe démarre ce que
la capacité permet : elle repart toute seule.

**D3. Une routine est retenue tant que le board est en pause.** `Cards.routines` dit `paused` (« le board est en pause »), comme pour
la pause de Debussy (`PAUSE`, qui est testée avant) ; la routine due repart à la reprise, sans rattrapage (ADR 0041).

**D4. Le réglage est celui de la machine, pas du fichier du board ; il ne laisse pas de ligne de journal.** Comme les capacités et la
pause d'un état : rien ne garde qui l'a posée. Il se règle de la page du board (un bouton à côté de la pastille de capacité, qui dit
« En pause » et garde la capacité lisible), par `debussy board capacity --id ID --pause|--resume` sans `--state`, et par
`PUT /boards/{id}/pause` avec `state` facultatif.

## Ce qui n'est pas décidé

Une trace de la pause au journal du board ; une pause qui se lève d'elle-même à une heure donnée ; l'historique des pauses.
