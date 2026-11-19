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
