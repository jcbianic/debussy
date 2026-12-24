# ADR 0087 — La console est avertie quand le ledger change, plutôt que de tout relire toutes les 2 s

**Statut** : proposé (2026-11-21). Amende la règle *What the console polls is cheap* d'AGENTS.md : ce que la console relit du ledger, elle
le relit quand le ledger a changé. D2, D3 et D9 amendées par l'ADR 0126 (2026-12-23), voir le dernier amendement.

## Le contexte

La console reste ouverte toute la journée et relit la passerelle toutes les 2 s, chaque lecture sur son minuteur. Mesuré sur une
instance de 80 cartes, au repos, après jcbianic/debussy#851 : de 2 à 5 lectures par seconde selon la page. Chacune prend le verrou du
ledger et coûte de 2 à 15 ms ; elles partent ensemble, au même tic, et se font la queue : de 20 à 60 ms vues du navigateur. Au repos, rien
n'a changé entre deux lectures : presque tout ce travail redit la même chose.

## Les décisions

**D1. La passerelle dit à la console que le ledger a changé, par un flux (`GET /changes`, `text/event-stream`).** Un événement par
changement, plus un commentaire toutes les 15 s qui garde la connexion ouverte. Le flux passe la porte du Directeur comme toute route
(ADR 0027) et le relais `/api/**` de la console tel quel : le proxy de Nitro (h3) transmet le corps par morceaux.

*Pas un WebSocket.* Le message ne va que dans un sens, et la console agit déjà par HTTP. Le relais de la console ne fait pas passer la
mise à niveau d'un WebSocket : il aurait fallu un relais à lui, pour rien de plus.

**D2. Le flux ne dit pas ce qui a changé : seulement que le ledger a bougé.** La console relit alors ce qu'elle montre. Le repère est
celui du fichier, `Ledger.mark` : `PRAGMA data_version` (un commit d'un autre processus, la CLI d'une session) et les lignes que la
connexion de la passerelle a changées (les actes du Directeur, la passe). Aucune table, aucune migration, aucune brique ne le connaît. La
passerelle le lit toutes les secondes (`Watch`, une boucle pour toutes les consoles ouvertes) et le préfixe de son démarrage : un
redémarrage est un changement.

*Un signal par zone (un board, une carte, les sessions) attend.* Il dirait mieux, sur une instance occupée, quelle lecture refaire ; il
faudrait savoir quelle zone a changé, donc un compteur par brique ou des déclencheurs par table : un chantier, pour un gain qui reste à
mesurer. Au repos, la passe n'écrit qu'un relevé de la machine et du quota toutes les 5 minutes : le signal global suffit à faire taire
la console. Sur une instance occupée, il bouge à chaque passe, et la console relit au rythme d'aujourd'hui, jamais plus vite (D3) : pas de régression.

**D3. Une lecture du ledger se relit quand il a bougé, jamais plus souvent que sa période, et au moins toutes les 30 s.** Les
minuteurs de la console restent (`usePolling`) ; leur horloge (`changing`, `utils/polling.ts`) tique quand le flux dit que le ledger a
bougé, à l'instant si sa période s'est écoulée depuis la dernière lecture, sinon au tic suivant de sa période : un ledger qui bouge
chaque seconde, une instance occupée, se relit au rythme d'avant, pas plus (relire à chaque mouvement doublait la charge de la
passerelle et retardait le rendu des pages). Tant que le flux est fermé, l'horloge tique sur sa période : la console sans flux est
celle d'avant. Flux ouvert, une lecture se refait au plus tard 30 s (ou sa période, si
elle est plus longue) après la dernière : ce qu'une vue juge au temps qui passe (une carte en retard, une attente qui dure) bouge sans
qu'aucune ligne s'écrive.

**D4. Une lecture hors du ledger le dit (`outside: true`) et garde sa période.** Rien ne dit qu'une trace de run, la machine, la sortie
d'un job, le fichier de l'instance ou les fichiers d'un dossier de boards ont bougé : ce sont les routes que `TOUCHING` nomme
(core/tests/test_polled.py). `test_a_polled_read_outside_the_ledger_says_so_and_only_it_does` tient les deux sens : une lecture d'une
route de `TOUCHING` dit `outside: true`, et aucune autre.

**D5. Arrêter Debussy n'attend pas les flux.** Un flux ne finit jamais de lui-même : la passerelle (uvicorn,
`timeout_graceful_shutdown`) et la console (Nitro, `NITRO_SHUTDOWN_TIMEOUT`), qui le relaie, l'attendent une seconde puis le coupent,
au lieu d'attendre que `debussy stop` les tue au bout de 5 s. Le navigateur rouvre un flux perdu de lui-même (`retry`, 2 s) ; la porte
(`/login`) n'en ouvre pas, la passerelle le refuserait ; un flux refusé (la session finie, une passerelle absente), le plugin de la
console le rouvre au bout de 5 s ou à la page suivante.

**D6. Une passe qui n'a rien à faire n'écrit rien.** Sinon le repère bougerait à chaque passe et réveillerait toutes les consoles
ouvertes, toutes les 2 s, au repos : c'était le cas du curseur de l'Agent (`assignment_ended`), réécrit tel quel à chaque passe. Une
écriture qui ne change rien ne s'écrit pas ; `test_a_pass_with_nothing_to_do_writes_nothing_so_the_ledgers_mark_stays` le tient.

## Amendement (2026-12-14, la passe au repos)

D6 est la prémisse d'une décision de plus ; le reste tient.

**D7. Une étape de la passe dont les décisions ne lisent que le ledger ne se refait que lorsque son repère a bougé.** Au repos, la
passe n'écrit rien (D6) : ce qu'une étape lirait du ledger est ce qu'elle a lu au tour d'avant, et elle déciderait de même, c'est-à-dire
rien. La passe des cartes (`Pass.run`) relisait pourtant à chaque passe toutes les cartes vivantes de tous les boards, leur file et
l'activité de chaque carte au repos : 70 ms de CPU toutes les 2 s sur une instance de 600 cartes, 420 ms sur une de 3 000, pour rien.
Elle garde maintenant le repère (`Ledger.mark`, lu avant ses lectures) de son dernier tour qu'aucun refus n'a touché (`Settled`,
`kernel/sqlite.py`) ; tant que le repère n'a pas bougé, elle ne lit que lui. Un commit qui tombe pendant un tour fait bouger le repère
au-delà de celui qu'elle garde : le tour suivant relit. Un tour qui a agi (un handler lancé, un message dit) a écrit : il est suivi d'un
tour de plus, qui ne trouve rien et se règle. La passe des reformulations (`Keeper.sweep`), qui archive la session d'une
reformulation dont le run a fini, suit la même règle : la fin d'un run est écrite par la passe de Session, avant elle.
Aussi celle d'Agent qui dit à son propriétaire la fin du run d'une délégation (`Assignments.report` ; la pause la laisse non réglée)
et celle de la file qui dit la fin d'un job détaché à sa session (`Queue.report` ; un refus la laisse non réglée) : plus aucune
transaction vide n'est ouverte au repos.

*Un refus défait le réglage.* Ce que le ledger ne dit pas peut refuser un acte : la pause de Debussy (le fichier `runtime/PAUSE`), le
fichier d'un agent qui ne se lit pas. Un lancement ou un message refusé (une `DomainError`, un réveil qui répond non) laisse le tour
non réglé, et la passe suivante réessaie, comme avant ; un tour qui lève aussi. Un message que personne ne peut recevoir (pas de
handler) n'est pas un refus : c'est l'état du ledger, qui ne change que par une écriture.

*N'y entre qu'une étape dont chaque entrée est dans le ledger ou refuse.* L'inventaire en est fait pour la passe des cartes : la
définition d'un board est lue dans sa ligne du ledger, où son fichier n'arrive que par `boards.sync`, une écriture, juste avant ; les
capacités, les pauses d'un board, les sessions (dont Session écrit la fin d'un run avant), les assignations, les preuves de ce qui a été
dit, les jobs de la file sont au ledger ; l'horloge ne nourrit que le retard d'une carte (`late`), jamais le mot qu'elle décide. Ce qui
lit l'horloge, un fichier ou un processus reste hors du saut et tourne à chaque passe : le balayage des serveurs du Chantier
(`Cards.sweep`), la passe de Board (routines, délais d'un steward), `boards.sync` (les fichiers), la passe de Session (les processus),
celle de la file (la charge de la machine). Une entrée nouvelle d'une étape réglée, qui ne serait ni au ledger ni un refus, attendrait la
prochaine écriture : la revue le tient. `test_the_card_pass_at_rest_reads_the_ledger_s_mark_alone_for_one_board_as_for_ten` et
`test_the_card_pass_acts_on_the_next_pass_after_a_commit_by_another_connection` tiennent le saut ; un lancement, un message au handler
et un réveil refusés sans rien écrire (`test_card_pass_at_rest.py`) tiennent le refus. La pause, elle, inscrit son refus au ledger, ce
qui fait bouger le repère : ses propres tests ne tiennent pas la règle.

## Amendement du 2026-12-15 : la première marque ne réveille rien quand le ledger n'a pas bougé depuis le rendu

À chaque chargement d'une page rendue par le serveur, la première marque du flux réveillait toutes les lectures du ledger de la page :
une lecture faite avant que le flux s'ouvre a pu manquer un mouvement, et rien ne le dirait avant la lecture de 30 s (D3). Mesuré sur une
instance de 600 cartes : de 4 à 9 lectures refaites environ 2 s après chaque chargement, pour rien quand le ledger n'avait pas bougé.

**D2, précisée.** Chaque réponse à un GET dit le repère que la passerelle tenait quand la requête est arrivée (`X-Debussy-Mark`, celui
que `/changes` envoie) : lu avant la lecture, un mouvement pendant la lecture le laisse plus ancien que ce qu'elle a lu, jamais plus
récent. Seul un appelant que la porte a reconnu (un badge, ou pas de Directeurs) l'entend : `/changes` est derrière la porte, son
repère aussi, ni le refus de la porte ni une route ouverte répondue sans badge ne le disent. Le serveur de la console garde celui de
son rendu quand toutes ses lectures ont dit le même, aucun sinon (le ledger a bougé pendant le rendu, ou une lecture n'a pas dit de
repère), et le navigateur fait partir de ce repère ce qu'il sait du ledger : une première marque égale ne réveille rien, une autre
réveille comme avant. Une page que le navigateur rend seul (l'Accueil) n'a pas de repère : sa première marque réveille comme avant.

## Amendement du 2026-12-15 : le repère tient aussi les fichiers de l'instance que l'enveloppe de la console lit

L'enveloppe de la console (l'en-tête, la barre latérale) lit sur chaque page trois routes qui lisent des fichiers, pas le ledger : la
liste des boards (`/boards`, dont les fichiers du dossier qui ne sont pas encore un board), l'entretien de l'instance (`/instance/upkeep`)
et son brouillon (`/instance/draft`) ; la page Planification lit encore la liste des boards pour elle. Rien ne disait qu'ils avaient
bougé : ils gardaient leur période (D4), et chaque onglet ouvert les relisait toutes les 2 s, au repos. Mesuré sur une instance de 600
cartes, un onglet sur `/agents` : de 110 à 112 lectures par minute, dont 90 de ces trois routes, et 12 ms de CPU par seconde à la
passerelle pour l'onglet (médiane de trois tours) ; 26 à 28 lectures et 4 ms après. Dans une instance qui est un dépôt et tient un
brouillon, chaque lecture de l'entretien lançait 9 processus git (le brouillon remis sur sa base), chaque lecture du brouillon 2 (son
`git log`) : 391 processus git par minute pour un onglet ouvert, 27 après.

**D2, élargie.** Le repère que la passerelle surveille (`Debussy.mark`) est celui du ledger suivi d'un tampon des fichiers de
l'instance que l'enveloppe lit (`Keeper.stamp`, que `build.py` y ajoute : `marking`) : les fichiers `*.toml` de la racine
(`debussy.toml`, `library.toml`, `cast.toml`, `mcp.toml`), les entrées des dossiers de la définition (`boards/`, `agents/`), les
personas, dont les équipes montrent les noms (`Personas.stamp`, que la bibliothèque tient déjà), la pause, les fichiers du cycle de
redémarrage et de mise à jour (`Runtime.stamp`), et du brouillon ses deux fichiers sous le runtime et son arbre de travail : sa `HEAD`,
la réf de sa branche, celle de la branche par défaut du distant (la base de ce qui attend) et les réfs empaquetées, que le module Git
seul lit (`git.stamp`, ADR 0063). Le tampon se lit par `stat` seul, jamais un processus : le nom, l'inode, l'heure et la taille de
chaque fichier, de 100 à 250 µs de CPU par lecture sur ces instances (la seconde valeur quand l'instance est un dépôt au brouillon armé),
une par seconde pour toutes les consoles ouvertes (et une par seconde à la porte des runners, qui surveille le même repère). Une
lecture de ces routes ne le fait pas bouger, sans quoi chacune réveillerait la suivante : un brouillon remis là où il est déjà ne
réécrit pas la réf de sa branche, un `fetch` qui n'apporte rien ne réécrit pas celle du distant, et le tampon lit le fichier d'une réf,
jamais son dossier, dont un verrou change l'heure. Les étapes de la passe gardent le repère du ledger seul (D7) : ce qu'elles décident
ne lit pas ces fichiers. Exception (amendement du 2026-12-23) : la lecture des fichiers des boards, qui ajoute ce tampon à son repère.

**D4, précisée.** Une lecture de fichiers que le repère tamponne ne dit pas `outside: true` : elle se relit quand le repère bouge, comme
une lecture du ledger (D3). Ce sont les routes que `MARKED` nomme (core/tests/test_polled.py), chacune avec ce qu'elle lit et ce que le
tampon n'en tient pas. Ce qui lui échappe se relit au plus tard 30 s après (D3), au lieu de 2 s : ce que les boucles de la passerelle
gardent en mémoire (la dernière vérification des mises à jour, la veille du dépôt de l'instance), les copies de la bibliothèque
auxquelles l'attention compare les personas et les avatars (que leur mise à jour, sous le runtime, déplace), et ce qu'un geste écrit dans le
brouillon avant de le committer. `test_what_a_marked_read_reads_moves_the_mark_and_the_reads_themselves_move_nothing` tient les deux
sens : chaque fichier que ces lectures lisent fait bouger le repère, et les lire encore ne le fait pas bouger.

## Amendement du 2026-12-23 : une lecture ne court jamais après elle-même

Une passerelle plus lente que la période d'une lecture n'était jamais lue : chaque tour du minuteur annulait la lecture en cours et en
lançait une autre, si bien que la charge montait et que l'écran ne changeait pas.

**D8. Une lecture qui part attend la réponse de la précédente, et souffle.** Un minuteur ne relance pas une clé dont la lecture est en
cours. Sa réponse reçue, il attend quatre fois ce qu'elle a duré, sans dépasser 30 s : une passerelle lente est moins demandée,
au lieu de l'être deux fois. Si ce repos tient dans la période, elle suffit, et aucun tour du minuteur n'est sauté. Une lecture sans réponse au bout de 30 s est tenue pour perdue, et la suivante
part. Les lectures `outside` suivent la même règle.

**D9. La coque lit à son pas, un acte lit tout de suite.** Ce que la coque compte sur toutes les pages (les cartes des boards, les
sessions qui tournent, le brouillon, les conversations de l'instance) se relit au plus toutes les 10 s (`SHELL_MS`), sauf là où c'est la
page : l'accueil relit ses conversations à la période ordinaire. Quand l'onglet vient d'écrire, le mouvement du ledger qui suit fait
relire tous ses lecteurs aussitôt, sans attendre leur période : un geste du Directeur se voit partout au même moment.

Une clé que plusieurs lecteurs tiennent se relit à la plus courte de leurs périodes. Tests : `app/utils/polling.test.ts`,
`usePolledRead.test.ts`.

**D10. Un onglet caché rend son flux.** Il ne lit rien (`whileShown`), mais son flux gardait une connexion : en HTTP/1.1 un navigateur en
ouvre six vers un hôte, tous ses onglets réunis. Au sixième onglet ouvert, plus aucune lecture d'aucun onglet n'avait de réponse, et le septième
ne s'affichait pas. Remontré, l'onglet rouvre le flux ; la première marque dit si le ledger a bougé entre-temps, et ne réveille les lectures que
s'il a bougé (`streaming`, `utils/polling.ts`). Le relais de la console ferme alors celui de la passerelle, ce que h3 ne fait pas de lui-même
(`server/utils/watched.ts`). Restent bornées à cinq les fenêtres montrées ensemble.

**La page d'un board se place une fois.** `/cards/board/<id>`, `/waiting` et `/awaiting?board=` plaçaient chacune les cartes du board.
La première, qui le lit entier, donne maintenant sa lecture aux deux autres tant que le ledger n'a pas bougé. Une carte en liste ne porte
plus son brief (`CardHead`) : rien ne borne sa taille, et seule la page de la carte le montre. `card list --json`, que lisent les
agents, le garde.

## Amendement du 2026-12-23 : la passe de Board se règle, avec un âge maximal

La passe de Board (`Boards.sweep`) relisait les boards à chaque tour : mesurée avec la lecture des fichiers des boards, 71 % du temps de la
passe (carte 653).

**D7, élargie.** Une étape qui lit aussi l'horloge peut se régler si elle a un âge maximal : `Settled`, à qui l'on donne l'horloge de la
brique, la refait quand le repère a bougé, après un refus, ou 30 s (`AGE_S`) après le **début** de son dernier tour ; une horloge qui
recule la refait aussi. La passe de Board quitte la liste de ce qui « reste hors du saut ».

| Ce que la passe lit | Ce qui la réveille |
|---|---|
| Cartes, sessions, jobs, preuves, capacités, postes et routines coupés, pauses d'un board | le repère du ledger : au tour suivant |
| Un message ou une carte de routine refusés (la pause, un agent illisible) | `refused()` : au tour suivant |
| L'heure : `every`, `after`, `stalled`, `silent`, les cibles | l'âge : 30 s au plus |
| Le quota ou la pause qui retient une routine, `[archive]` | l'âge : 30 s au plus |

Une routine retenue (quota, pause) n'est pas un refus : elle peut l'être des heures, et la passe ne se réglerait jamais. Le retard de 30 s
au plus sur ce que l'heure seule dit est accepté : les délais d'un board se règlent en minutes, 1 min au plus court.

*Pas d'échéance calculée par règle.* Elle serait plus précise, mais une échéance oubliée ferait taire un steward sans que rien ne le dise ;
avec un âge maximal, une entrée oubliée ne coûte que 30 s.

**La lecture des fichiers des boards** (`Boards.sync`) se règle aussi, sur le repère du ledger **et** le tampon des fichiers (`Keeper.stamp`,
que `build.py` lui donne : `boards/`, `agents/`, la racine, le brouillon), avec le même âge maximal.

| Ce que la lecture lit | Ce qui la réveille |
|---|---|
| Les fichiers de `boards/` et d'`agents/`, le brouillon enregistré | le tampon : au tour suivant |
| Les sessions et les postes, pour les relèves | le repère du ledger : au tour suivant |
| Une relève refusée (la pause, un agent illisible) | `refused()` : au tour suivant |
| Les templates d'une bibliothèque, un brouillon écrit mais pas encore enregistré | l'âge : 30 s au plus |

Un fichier refusé pour de bon (un id non émis, un agent sans fichier) n'est pas un refus : il tiendrait la lecture éveillée pour toujours.
C'est le tampon qui la réveille quand le fichier manquant arrive. `POST /instance/reload`, qui appelle la même lecture, ne lit donc rien
quand rien n'a bougé ; un refus perdu parce qu'il croise la passe attend au plus 30 s.

`test_board_sync_at_rest.py` tient le saut, le réveil par le tampon et par une relève refusée ; `test_settings_build.py` tient le réveil par
le tampon sur l'assemblage réel. `test_board_pass_at_rest.py` tient le saut, le réveil par l'âge et les refus ;
`test_a_step_settled_with_a_clock_runs_again_once_it_is_30_s_old_or_the_clock_went_back` tient l'âge.

## Amendement du 2026-12-23 (ADR 0126) : un acte lit d'abord ce qu'il a changé

**D2, précisée.** La réponse d'une écriture réussie dit aussi le repère, celui qu'elle laisse (`Watch.left`) : l'onglet qui a agi sait qu'une lecture
partie après sa réponse voit ce qu'il a écrit.

**D3 et D9, précisées.** Pendant un acte, ce que le flux réveille attend, une seconde au plus. L'acte relit ce qu'il a changé, puis réveille le reste,
sans redemander ce qu'il vient de lire. Avant, l'écriture réveillait dix-sept lectures de la coque et de la page, et celle qui montrait son
résultat prenait son tour parmi elles (`ledgerFeed`, `app/utils/polling.ts` ; `useAct`).

Une réponse demandée d'avance (les `reads` d'une page) compte comme une lecture : si elle tient encore à l'arrivée, un lecteur qui se relit la
dessine sans la redemander, et ses 30 s partent de l'instant où elle a été demandée. Un lecteur sans minuteur la dessine, puis relit.

Une écriture qu'aucun geste n'a demandée et qui n'a rien déplacé n'est pas un acte de l'onglet : la sonde du quota, que la coque envoyait à chaque
chargement, faisait relire tout ce qui l'avait été avant elle. Un quota frais n'est d'ailleurs plus sondé.

**D3, étendue à la passerelle.** Tant que le repère n'a pas bougé, une relecture dirait la même chose : la passerelle redonne alors la réponse déjà
faite (0126 D4). Elle relit pour cela le repère du ledger à chaque demande, sans attendre le tour de la veille, et tient celui des fichiers de
l'instance de cette dernière.

Un rendu peut n'avoir aucun repère : le ledger a bougé pendant qu'il lisait, ou la porte lui a donné sa dernière réponse sans attendre (0126 D4). Dès
qu'elle vit, la page relit alors ce que son serveur a dessiné sur une réponse d'avant, ses lectures sans minuteur comprises, et laisse en place ce qui
dit la même chose ; ce qui a été lu pour elle ne l'est pas deux fois.

**D2, le repère n'attend plus rien.** Il se lisait sur la connexion d'écriture, donc sous le vrai verrou : la passe ou une écriture en cours le
retenaient. Il se lit maintenant sur une connexion à lui, qui n'écrit rien et pour laquelle tout commit est celui d'un autre : `PRAGMA
data_version` y suffit, en 3 µs. Une écriture qui ne change aucune ligne ne le bouge plus. Le lire dans l'heure des fichiers du ledger a été
écarté sur une mesure : elle bouge avant que le commit se voie, et une lecture faite entre les deux restait gardée sous le repère d'après. La
brique Card garde sous ce même repère, fichiers de l'instance compris, ce qu'elle lit des cartes en cours : un agent, une persona ou un
Directeur renommé s'y voit aussitôt.

**Le repère des fichiers** dit aussi `directors.json` : le nom d'un Directeur se lit dans des réponses gardées, et changer le sien ne touche ni le
ledger ni la définition.
