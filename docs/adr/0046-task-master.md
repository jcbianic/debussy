# ADR 0046 — Le task master : l'agent qui prévient l'orchestrateur d'une carte arrêtée sans un mot

**Statut** : proposé (2026-11-11), en attente de la confirmation du Directeur. Vient de sa demande (carte 57) : plus un board a de cartes
à la fois (ADR 0034), plus une carte dont l'orchestrateur s'est reposé ou a échoué, sans rien demander au Directeur, passe inaperçue ;
seul le Directeur la découvrait, en regardant le board, et relançait à la main (ADR 0023, D5). Le cadrage a reçu un « Go » : le core
calcule l'arrêt, la garde commence au premier signalement, un seul poste, le board seul, pas d'escalade.

**D2 amendé par ADR 0069, 2026-11-24 (carte 163)** : une mère dont une sous-carte non archivée n'est pas à un état de fin n'est pas arrêtée.

**D5 amendé par la carte 660, 2026-12-23** : le steward interroge le Directeur, le core seulement à défaut.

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

*Amendement (carte 46, T3).* « Arrêtée » exige aussi que **rien ne travaille pour la carte** : ni run, ni délégation (même sous un orchestrateur
`failed` ou `lost`, que le mot d'activité place avant `running`), ni message en attente d'une place, ni job en file ou en cours d'une de
ses sessions ou de leurs délégations (un job détaché, un `debussy test` en file). Un orchestrateur qui ne tourne pas et dont un message
attend une place donne `queued`, quel que soit son statut. Sans cela, un seuil court signalerait à tort une carte qui attend un job de
sept minutes. Card ne nomme pas Queue : la racine lui remet le décompte (`wire(jobs=…)`).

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

**D5. Les essais et l'escalade.** Le contact de D4 est compté par entrée dans un état : `[watch] tries` (de 1 à 5, 2 par défaut, donc
rien à écrire dans un board). La clé de `told("watch")` est `(state_at, n, since)` : même `since`, déjà dit ; même `state_at`, `n` suit le
précédent ; un nouvel état, ou une ancienne clé `(since,)`, repart à `n = 1`. De `n = 1` à `tries`, le task master est prévenu (« essai n/N »).
À `n == tries`, **le core écrit lui-même la question au Directeur**, dans la même transaction que la preuve : la garantie « plus de carte
muette » ne tient pas à l'obéissance d'un agent. Le genre est déduit du type, sans clé de grammaire : celui auquel répond un genre
`by = "director"` (`question` sur nos deux boards) ; l'écriture, `engine` au journal, ne passe pas par `allow_write`, qui refuse `engine` sur un genre
`by = "session"`. Un type sans tel genre ne pose rien, et le message dit « dernier essai ». La carte est alors `asks`, puis `late` selon
`[activity] late`. Au-delà de `tries` (possible seulement après la réponse du Directeur, qui relance la carte) : la question seule, sans
task master. Le coût d'une entrée est borné par `tries × (run du task master + run de l'orchestrateur)`.

*Amendement (carte 660).* Le core n'écrit plus la question au dernier essai : il ne l'écrit **qu'à défaut**. Au dernier essai, puis
une fois après chaque réponse du Directeur (à une question ou à un questionnaire), le task steward est appelé et le core n'écrit rien. Le
core pose sa phrase fixe, une fois, si le même arrêt dure encore `stalled` minutes après l'appel, ou si la carte s'arrête de nouveau
dans le même état sans qu'une question ait été posée depuis. La garantie « plus de carte muette » tient toujours sans l'obéissance d'un
agent : elle arrive plus tard. Rien de neuf n'est gardé : la preuve `watch` dit l'essai et l'arrêt, la ligne `watch` du journal dit
l'heure de l'appel, la dernière ligne dit si le Directeur a répondu. `n` ne dépasse plus `tries` ; l'appel qui suit une réponse se dit
« après une réponse du Directeur ». Carte silencieuse (D2 bis) : la ligne `watch` remet le silence à zéro, le secours attend `silent`
minutes, pas `stalled`. Debussy en pause, ni appel ni question : les deux partent à la reprise. Le coût d'une entrée gagne un
run du task steward par réponse du Directeur.

**D6. La visibilité : la ronde est lisible, et ne fait pas taire `stalled`.** Chaque signalement que le task master reçoit laisse une ligne
au journal de la carte, d'un genre du core, `watch` (« signalée à task-veille-1, essai 2/2 (arrêtée depuis 14:44) »), écrite par `engine`
dans la même transaction que la preuve, donc jamais sans elle, ni deux fois. Ce n'est pas une explication : `_spoke` ne lit que `progress`
et les genres du type, et le genre du core est refusé à un type (`CORE_KINDS`), donc la carte reste `stalled`. Une lecture dédiée,
`Cards.watch(board) -> BoardWatch`, rend les gardiens (nom, session, statut) et leurs cartes (état, `since`, `told_at`, `n` sur `tries`,
`asks`), plus `unsaid` : les cartes arrêtées pas encore dites (la pause). Elle ne lit que `card_watch`, les clés `told("watch")`, la
dernière ligne `watch` et les affectations du board, et ne dit rien à personne. `debussy board watch --id <b>` (texte ou `--json`) et
`GET /boards/{id}/watch` la servent ; un board sans `[watch]` rend une vue vide. Décision du Directeur (carte 46, Q1) : « visualiser les
watchers et leurs rondes ».

## Ce qui n'est pas décidé

Plusieurs rôles de task master par board ; un plafond du nombre de task masters.

## Amendement (carte 56) : l'instant de l'arrêt

`Watch.stalls_at` dit quand une carte candidate sera arrêtée (`since + stalled`, vide si elle n'est pas candidate), et `stalls` se
calcule dessus (D2 : une seule règle). La vue `masters` liste les candidates avec leur instant, dites ou non ; la passe garde celles dont
l'instant est venu, son comportement ne change pas. Lire ne tire aucun agent et ne fait naître personne (D3 : la garde commence toujours
au premier signalement).

Qui garde une carte arrêtée se lit sur son activité (`kept_by`, le nom de l'affectation du task master à qui l'arrêt en cours a été
dit, tel que `card_watch` le garde) : vide quand la carte n'est pas arrêtée, pas encore dite, ou qu'elle a repris, même si `card_watch`
la garde encore (même règle que `stop_told`). La console le montre sur la tuile et y mène : le clic ouvre le panneau du task master sur
Cartes. Elle ne calcule rien.

## Amendement (carte 56) : suspendre la garde

Un interrupteur de la machine, par poste (`watch` : tous les task masters du pool), dans `card_off (board, what, since)` : sans ligne, le poste est allumé. Il ne dit rien du
fichier du board ; le Directeur le tourne par `PUT /boards/{id}/masters/{post}` (`Cards.switch_master`, qui rend la vue `masters`) ou
`debussy board master on|off`, sans rien écrire au journal (comme une routine, ADR 0041 D5). Suspendue, la passe ne dit rien à la garde et ne juge rien (ni `stalled`, ni `deliver`) ; les gardes et la marque « arrêtée » restent, et `clear_watch` tourne toujours : une carte gardée qui finit pendant la suspension libère sa place. Reprise, de nouveaux task masters peuvent naître, un par tranche de `pool` cartes.

Ce qui est dû reste dû : la preuve (`card_told`) ne s'écrit qu'à la livraison, donc ce que la suspension a retenu part **une fois** à la reprise,
d'un coup. Une session déjà au travail continue : on n'arrête rien. La vue dit `off` (qui prime sur le statut) et `off_since` ; la console
barre la puce ou la pastille, montre le bandeau et le bouton Suspendre / Reprendre, et ne calcule aucun nombre.

## Amendement (carte 641) : une carte qui attend n'est pas arrêtée

`blocked` (ADR 0023) n'est pas un mot d'arrêt : la garde ne voit pas la carte. Les amonts arrivés, ou l'un d'eux perdu, elle redevient
`idle` et le délai court de nouveau depuis le dernier repos de son handler.
