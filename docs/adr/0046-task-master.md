# ADR 0046 — Le task master : l'agent qui prévient l'orchestrateur d'une carte arrêtée sans un mot

**Statut** : proposé (2026-11-11), en attente de la confirmation du Directeur. Vient de sa demande (carte 57) : plus un board a de cartes
à la fois (ADR 0034), plus une carte dont l'orchestrateur s'est reposé ou a échoué, sans rien demander au Directeur, passe inaperçue ;
seul le Directeur la découvrait, en regardant le board, et relançait à la main (ADR 0023, D5). Le cadrage a reçu un « Go » : le core
calcule l'arrêt, la garde commence au premier signalement, un seul poste, le board seul, pas d'escalade.

## Les décisions

**D1. Le poste et `[watch]`.** Une fonction de plus, `task-master` (ADR 0042, D4), et une section facultative du board :
`[watch]` avec `master` (le poste, déclaré comme celui d'un état : ADR 0032, un agent inconnu ou d'une autre fonction refuse le fichier,
`watch.master`), `stalled` (obligatoire : de 1m à 7d, la grammaire de `every`; le board dit son seuil, comme `late` ne fixe rien de
lui-même) et `pool` (de 1 à 20, 5 par défaut). Sans `[watch]`, aucun task master : le core n'en fournit pas.

**D2. « Arrêtée » est un mot que Card calcule, une fois (`stalled`).** Dans la vue d'une carte, avec l'horloge de Card, comme `late`
(ADR 0023, D3) : jamais gardé, aucun nom d'état. Une carte est arrêtée quand son activité est `idle`, `failed` ou `unstarted`, depuis
plus de `stalled` minutes (l'instant que l'activité date déjà : la fin du dernier run de son orchestrateur, ou son entrée dans l'état), et
que rien ne l'explique : ni ligne `progress`, ni ligne d'un genre que son type déclare, écrite depuis. `unstarted` compte : c'est le cas où
la passe aurait dû démarrer la carte sans y parvenir. `awaits`, `queued`, `running`, `done` et `manual` ne le sont jamais.

Deux conséquences assumées. (1) Une ligne écrite *avant* l'arrêt n'explique rien : un orchestrateur qui écrit « j'attends la CI » puis
rend la main est signalé après `stalled` minutes, comme le cadrage le veut (l'explication suit l'arrêt) ; le Directeur peut préférer
compter aussi une ligne postérieure au début du dernier run, ce qui se change en une ligne de Card. (2) Sous la pause du Directeur, toute
carte armée est `unstarted` : la pause est la cause connue et voulue, mais Card ne la lit pas dans une lecture que la console sonde (le
fichier `PAUSE` n'est pas du grand livre), donc la carte est dite arrêtée ; aucun message ne part à tort (le tell est refusé par la même
pause, et la passe qui suit la levée démarre les cartes avant de relire leur activité).

**D2 bis. Un second seuil : `silent`, la carte qui travaille sans un mot (amendement, carte 70, 2026-11-19).** D2 ne voit que la carte dont
l'orchestrateur s'est arrêté : une carte `running` n'est jamais arrêtée, et un run qui ne finit pas (une délégation bloquée, une attente
longue dans la file des commandes) passe inaperçu. `[watch]` reçoit une clé facultative, `silent` (même grammaire que `stalled` : de 1m à 7d ;
sans la clé, le board ne guette pas ce silence ; il n'y a pas de valeur 0). Une carte est *silencieuse* quand son activité est `running`
(une délégation en cours y compte) et que son journal n'a reçu aucune ligne, de qui que ce soit, depuis `silent` minutes : une ligne
quelconque (un `progress`, une décision, une réponse du Directeur) remet le compteur à zéro. Aucun nom d'état n'entre dans la règle : on
ne dit pas qu'une carte « validée » doit bouger, on dit qu'une carte qui travaille doit laisser une trace. Une carte en pause (ADR 0059) est
`paused`, pas `running` : elle n'est pas signalée ; une carte arrêtée reste le fait de `stalled` seul, les deux mots s'excluent.

Le signalement réutilise D3 et D4 tels quels : le même poste `[watch]`, la même garde et le même pool, `card_told` au genre `watch` ; sa clé
est l'horodatage de la dernière ligne du journal (celle d'un arrêt reste l'instant où la carte s'est arrêtée), donc un silence est dit une fois,
et de nouveau après une ligne puis un nouveau silence. Le message dit « travaille sans un mot depuis … » puis le pointeur de relecture :
des données, jamais une commande à exécuter (ADR 0017, A12). Le calcul est fait par Card, avec son horloge, au moment de la passe : le mot
n'est pas gardé, et la vue d'une carte ne change pas.

**D3. La garde et le pool.** Elle commence au premier signalement, pas à l'armement. Une carte arrêtée a un gardien : l'agent
`task-<board>-<n>` qui la garde déjà, sinon le premier qui a moins de `pool` cartes, sinon un nouveau naît (possédé par `board:<id>`, dans
le `workdir` du board, né à son premier message, relevé à son seuil comme un master : ADR 0042, D5). Aucun plafond du nombre de task masters : il
suit `ceil(arrêtées / pool)`. La garde finit quand la carte est à un état de fin ou archivée ; sa place se libère (table `card_watch`).

**D4. Le contact : un message, jamais une barrière.** Card dit au task master, une fois par arrêt (`card_watch_told`, remplacé à l'arrêt
suivant : une carte qui repart puis s'arrête de nouveau est redite), la carte, depuis quand, et les commandes pour la relire et la
relancer ; la passe (`Cards.sweep`) dit ce que la pause avait refusé. Le task master juge, demande à l'orchestrateur de **dire pourquoi**
(`debussy card relaunch`) ; sa ligne `progress` ou sa question lève le signalement. Il n'a d'autre droit que n'importe quelle session
(ADR 0018) et ne déplace aucune carte. Sa session a pour owner `board:<id>`, hors de la règle de la carte propre
(ADR 0047, D5) : `card relaunch` d'une carte quelconque lui est permis, la garde de Card ne borne que les sessions d'une carte. Son brief, écrit par Board, ne nomme aucune commande de carte : ce sont celles du message de Card.

## Ce qui n'est pas décidé

L'escalade (au master du board ou au Directeur, si l'orchestrateur ne répond pas après deux contacts) ; plusieurs
rôles de task master par board ; un plafond du nombre de task masters.
