# ADR 0052 — La file d'exécution : une brique pour les commandes longues

**Statut** : proposé (2026-11-11), cadrage de la carte 23 validé par le Directeur (« Go », et « `debussy test` me semble une bonne approche »), amendé par ses réponses : hook `PreToolUse`, capacité par défaut et délai configurables, seuil `warn` de Host configurable.
Ce premier jet n'en livre que le squelette ; chaque décision ci-dessous est livrée par la tranche qui l'écrit. S'appuie sur l'ADR 0014 (les
briques et leurs quatre places), l'ADR 0016 (une brique ne nomme que celles au-dessous d'elle), l'ADR 0017 (A9 : ce qu'une brique dit d'une autre
lui est remis par `build.py`), l'ADR 0018 (l'identité est déclarée, jamais prouvée), l'ADR 0019 (Host), l'ADR 0034 (D5 : baisser ne coupe personne)
et l'ADR 0049 (les plafonds, leur précédence).

## Le problème

Plusieurs sessions, d'une ou de plusieurs instances, lancent à la fois des commandes lourdes (`node --test` des e2e, une quinzaine de
`chrome-headless-shell`, `debussy test`, des builds) : la charge monte à ~29 et chaque exécution ralentit les autres. La porte `CAPACITY` de
Session (ADR 0049) plafonne les runs de `claude -p`, pas les commandes que ces runs lancent dans leur shell ; le niveau de Host n'est lu par
aucune porte.

## Les décisions

**D1. Une brique, `Queue` (« la file »), pas un outil.** La file est partagée par toute l'instance, survit aux sessions qui l'appellent, a un état
durable (en attente, en cours, terminée, annulée, expirée), une sortie, un code retour et un historique que la console montre ; elle demande une
table, un ordre de service et une passe : un contexte borné (ADR 0014). Un verrou de fichier ne dirait ni qui attend ni depuis quand, et ne tuerait
pas l'arbre d'un job annulé. Elle vit aux quatre places : `domain/debussy/queue/`, `debussy run`, `/queue`, `console/layers/queue/`.

**D2. Au niveau de Session, sans nommer aucune brique.** Comme Host (ADR 0019), la file est au pied de l'empilement : ses propriétaires sont des
clés opaques (`session:<id>`, `director`, ADR 0016) et elle ne lit pas les runs de Session. Elle lira le niveau de Host sans le nommer : `build.py`
lui remettra un rappel `Callable[[], Level]` (même recette que `commands_on_board`, ADR 0017 A9), si bien que le contrat des couches ne gagne
aucune arête. (Écarté : la placer au-dessus de Host, une arête de plus.)

**D3. Le job.** Une ligne de `jobs` : propriétaire, commande, répertoire, état, instants de dépôt, de départ et de fin, pid, code retour, délai. Un
job est exécuté par un superviseur dans son propre groupe de processus, sa sortie écrite dans `<runtime>/jobs/<id>.out`. Le propriétaire est
l'appelant dérivé (`DEBUSSY_SESSION_ID`, sinon le Directeur). Livré : la table (`SCHEMA_V1`, avec `group_key` et `timeout_s` pour la suite), les états (`model.STATES`), `Queue.list()` (tranche 1) ; `submit`, `get`, `wait`, `output`, la passe, le superviseur et `debussy run` (tranche 2).

**D3 bis. L'environnement du job est celui de son appelant, et un job ne fait pas la queue derrière lui-même** (livré, tranche 7.0). `debussy run` copie son
environnement sur la ligne du job au dépôt (`jobs.env`, JSON, `SCHEMA_V4`) et le superviseur le restitue, quel que soit le processus (la CLI, la passerelle) dont la passe
démarre le job : sans cela, un job parti par la passerelle n'aurait ni le `PATH` de la session ni ses variables. L'environnement entier est gardé, non une liste blanche, que
chaque variable utile aurait fait grossir ; il reste dans le grand livre, que seul l'utilisateur de la machine lit, et **n'est jamais montré** par une vue. Le superviseur pose
`DEBUSSY_JOB_ID` ; un `debussy run` lancé sous un job (cette variable posée) **exécute la commande en ligne**, sans file, avec son code retour et son `--timeout` : le job
tient la seule place qu'il attendrait, une file de plus serait un interblocage. `--detach` y est refusé (il n'y a rien à détacher). C'était le plus frugal : refuser aurait
cassé `debussy test` lancé comme job, dont la tranche d'adoption met les étapes en file. *Amendé par l'ADR 0075, D1 : le job reçoit
l'environnement de son appelant moins le contexte de l'instance, et le lanceur en tête de son `PATH`.*

**D4. Admission, pure** comme `session.gates.admit` (`queue/model.py`). Le PAUSE refuse ; la **capacité** retient (le job est gardé, la passe le démarre quand
une place se libère, dans l'ordre d'arrivée) ; **la machine retient** (livré, tranche 5) : un niveau au moins égal à `hold_at` (réglage d'instance, `bad` par défaut ;
`warn` le fait retenir dès `warn`) garde le job en attente, jamais un job qui court n'est interrompu ; à `warn`, quand la file retient à `bad`, la passe ne démarre
qu'**un** job par tour. Baisser la capacité n'interrompt rien (ADR 0034 D5). Queue ne nomme pas Host : `build.py` lui remet `queue_pressure(host)`, un rappel
`() -> Pressure` (niveau, et en mots ce qui est chargé) qui lit **le pire du CPU et de la mémoire** dans les mesures de Host, non son niveau global, qui compte aussi le swap
(en `warn` à lui seul, d'ordinaire) et le disque : attendre ne libère ni l'un ni l'autre. Le rappel est appelé **sans le verrou du grand livre**, une fois par passe et
par `get` ; `list`, que la console sonde, ne lit pas la machine : elle dit la capacité et **ce que la dernière passe en a vu** (celle de la passerelle, toutes les 2 s : « machine saturée : cpu 91 % : en attente »),
et « en attente de la passe du moteur » sinon ; `run show` lit la machine à l'instant. Limite connue : les mesures de CPU de Host retardent d'un échantillon, d'où le job par tour à `warn`.

**D5. Les réglages d'instance sont une ligne du grand livre** (livré, tranche 4). La table `queue_ceilings` (`id` = 1 ; `cap`, `timeout_s`, `hold_at`, `mem_mib` (D9, tranche 2 de la carte 54), nuls
tant que rien n'est réglé) est celle de la brique Queue. Précédence de l'ADR 0049 D2 : le grand livre, puis `DEBUSSY_QUEUE_CAP`, `DEBUSSY_QUEUE_TIMEOUT`,
`DEBUSSY_QUEUE_HOLD_AT`, `DEBUSSY_QUEUE_MEM`, puis le code : **cap 1** (de 1 à 8), **délai 30 min** (de 1 min à 24 h, `45m` ou des secondes), **niveau qui retient `bad`**
(`warn` ou `bad`). Une variable hors de ses bornes fait refuser le démarrage et se nomme. `Ceilings` dit d'où vient chaque valeur (`ledger`, `env`,
`default`) et les bornes ; rendre la main (`reset`) remet une valeur à l'environnement. Le Directeur règle (`DIRECTOR_ONLY`, exit 3), tout le monde lit
(ADR 0049 D3) : `debussy run ceilings [--cap N] [--timeout D] [--hold-at warn|bad] [--mem SIZE] [--reset NAME]`. Les bornes sont écrites deux fois, dans `model.py`
(le domaine, qui valide avant d'écrire) et dans les contraintes SQL de la migration (la borne dure). Baisser le plafond n'interrompt rien (ADR 0034 D5).
`hold_at` n'est que stocké et lu : la porte du niveau de Host est la tranche 5. Ce que le board peut déclarer par-dessus (une part, un délai, un seuil)
est la tranche 6 ; le délai d'un job reste borné par son seul `--timeout` (au moins une seconde), non par un plafond d'instance.

**D5 bis. La part d'un board est dans le grand livre** (livré, tranche 6), non dans `boards/<id>.toml` : comme la capacité d'un board (ADR 0034 D1), le Directeur la
retouche souvent et le fichier est versionné. Board détient le réglage (table `board_queue_share`, `Boards.set_queue_share` / `queue_share`, `debussy board queue-share`,
le Directeur seul, de 0 à 99, 0 pour rien) ; Queue ne lit aucun board : `build.py` lui remet `queue_terms(cards, boards)`, un rappel `owner -> Terms(group, share)` composé de
Session et de Card (`Cards.home` : la carte, ou le board dont le maître est la session) et de Board (la part). Les termes sont **copiés sur le job au dépôt** (`group_key` et
`group_share`, `SCHEMA_V3`) : un job garde ceux de son dépôt, et le callback est appelé sans le verrou du grand livre. La passe retient un job dont le groupe a atteint sa
part, **en plus** du plafond d'instance (qui parle d'abord : une part au-dessus du plafond ne le dépasse jamais) ; un job ainsi retenu ne bloque pas ceux qui le suivent
(un autre board, un propriétaire sans board), qui passent. Un propriétaire sans board, le Directeur ou une session inconnue n'ont que le plafond d'instance.

**D6. Délai : celui du job** (`timeout_s`, que `--timeout` fixe ; à défaut, le réglage d'instance de D5, copié sur la ligne au dépôt : un job garde le sien). À l'échéance le job est `expired` ; à l'annulation comme à
l'échéance, SIGTERM au groupe, puis SIGKILL après un répit de 5 s s'il reste des survivants, et la disparition du groupe est vérifiée. Un
processus qui quitte le groupe (`setsid`) échappe au groupe, mais non à D9 : le superviseur, que le SIGTERM du groupe prévient, arrête l'arbre qu'il connaît (livré, carte 54, arrêt de l'arbre) ; un processus jamais vu échappe, la file n'est pas un bac à sable. Livré (tranche 3) : le délai est celui du job (`timeout_s`) ; un job
en attente annulé ne démarre jamais ; un job marqué `cancelled` ou `expired` avant que son groupe soit arrêté (jamais lu comme perdu), sa place libre
pendant le répit (chevauchement borné) ; un job réservé dont le démarrage n'aboutit pas est perdu après une minute.

**D7. Contraindre les sessions : la consigne, et un `debussy test` que le board configure.** Le hook `PreToolUse` sur `Bash` (et les substitutions de commande qu'on
en avait déduites) est **abandonné pour l'instant** par le Directeur, **gardé de côté** : on essaie d'abord sans, avec des consignes et la possibilité de configurer
`debussy test` dans un board. La consigne dit aux sessions de lancer `debussy test` ou `debussy run --` ; `debussy test` rend la voie sûre aussi simple que la voie
dangereuse, ses étapes lourdes passant par la file. Les étapes de test d'un board sont **déclarées dans `boards/<id>.toml`**, table `[[test]]` (`id`, `run`, `cwd`, `heavy` ;
livré, tranche 7a, `Boards.test_steps`), et non au grand livre comme la part d'un board (D5 bis) : celle-ci est un réglage de la machine que le Directeur retouche
souvent, alors que les étapes changent avec le code, se relisent en PR avec le board et ne sont pas propres à une machine. Une étape se lance sans shell (ni tube, ni `&&`,
ni redirection : un script, `sh -c '…'` ou une étape de plus), dans un dossier du dépôt jamais au-dessus de sa racine ; une étape qui commence par `debussy run` est refusée,
`heavy = true` la met en file. Un board sans `[[test]]` laisse `debussy test` à ses étapes par défaut.

**`debussy test`** (livré, tranche 7b, `checkout.py`) : une session lit ses étapes par `Cards.home` puis `Boards.test_steps` (deux appels collés dans la CLI : Queue ne nomme ni carte ni board), le Directeur
par `--board ID` ; à défaut d'étape déclarée, ses étapes par défaut (`default_steps`, ex-`checks`) quand la racine du dépôt est un checkout de Debussy, sinon un refus qui dit où écrire
`[[test]]` (exit 1). Elles s'exécutent à la **racine du dépôt où la commande est lancée** (`git rev-parse --show-toplevel`), non plus au checkout où tourne Debussy : une session de carte travaille dans
le clone de son board (`Boards.workdir`) ou dans le worktree qu'elle s'est fait, et testait sinon le mauvais arbre ; hors dépôt, le checkout de Debussy, comme avant. Une étape légère
s'exécute là, une étape lourde (par défaut : mypy, pytest, typecheck, e2e) est **un job par étape**, en série, par la file (`debussy run`, suivi ici), y compris pour le Directeur ; sous un job (D3 bis)
tout est en ligne. La première étape en échec arrête le reste (exit 1, avec son nom et son code : 124 expirée, 130 annulée). `--list` dit ce qui tournerait et n'exécute rien ; `--detach` dépose
**un seul job** pour toute la suite (`debussy test` en ligne sous lui), imprime son id, et la session suit avec `debussy run wait --id N` : l'appel d'outil Bash a un délai, que la suite peut dépasser. **Déclarée, jamais prouvée** (ADR 0018) : rien n'empêche une session de
lancer `node --test` elle-même ; la file protège de l'oubli, pas d'une session hostile, et n'est jamais présentée comme une frontière.

**L'adoption** (livrée, tranche 9) : aucun hook, des consignes. La section « Tester » de `orchestration()` (le brief de l'orchestrateur d'une carte, écrite seulement quand son board déclare des
`[[test]]`) dit de passer par `debussy test`, `debussy test --list`, `debussy run -- <commande>` et, au-delà de deux minutes, `--detach` puis `debussy run wait --id N` ; elle ne copie pas les
étapes. Board nomme les commandes de Queue, au-dessous de lui, sans plomberie : la règle des commandes d'une brique au-dessus ne le concerne pas. « Test frugally » d'`AGENTS.md` et les `--help` de
`debussy run` et `debussy test` disent la même chose. Les étapes du board `debussy` (`docs/operating/test-steps-debussy.md`) sont à copier dans l'instance. **Limites** (ADR 0018) : rien n'empêche
un `pnpm e2e` nu ; sans hook, aucun rappel à l'erreur, seule la consigne lue au début agit ; le texte du dépôt cible la concurrence ; les sous-sessions ne la lisent pas forcément. On saura si elle suffit
en relevant, quelques semaines après, les pics de charge de Host contre `debussy run list` : s'il en reste sans job, **le hook revient** (son design est mis de côté, non supprimé).

**D8. L'interface.** `debussy run -- <commande>` dépose, attend dans le terminal et rend la sortie en direct et le code retour de la commande
(`--detach` rend l'id) ; `run list|show|cancel|output|ceilings`. La console liste ce qui tourne et ce qui attend, la raison de l'attente, la sortie
(un verbe à part, `output`, hors de ce que la console sonde) et annule.

**La passerelle** (livrée, tranche 8a, `gateway/queue.py`) : `GET /queue/jobs` (la liste que la console sonde : le grand livre seul, chaque job avec son rang et, de la capacité, pourquoi il attend),
`GET /queue/jobs/{id}` (lit aussi la charge de la machine pour dire qu'elle retient : pas fait pour être sondé), `GET /queue/jobs/{id}/output?offset=` (la lecture du fichier, le verrou relâché),
`POST /queue/jobs/{id}/cancel`, `GET|PUT /queue/ceilings` ; et, sur les routes d'un board, `GET|PUT /boards/{id}/queue-share` et `GET /boards/{id}/test` (ses étapes de test). Elle agit comme le Directeur
(ADR 0027) : régler est à lui, une session qui passe par la CLI est refusée (`DIRECTOR_ONLY`, 409). Annuler est au **propriétaire du job ou au Directeur** (`NOT_YOURS`, 409/exit 3, pour une autre
session : une garde contre l'erreur, jamais une frontière, ADR 0018). La liste est bornée : les jobs qui attendent ou courent et les derniers qui sont terminés (`?history=N`, 50 par défaut, 500 au plus, `Queue.list(history)`), la console demande les 20 derniers.

**La console** (livrée, tranche 8b, `console/layers/queue/`) : l'onglet **File** de la page Observabilité, comme Machine et Quota (la meta `observability` de sa page) : ce qui tourne (depuis quand, le délai
restant avant son timeout), ce qui attend (son rang et pourquoi, dit par la brique : la console ne le recalcule pas), l'historique récent, la sortie du job choisi et « Annuler » en deux étapes. La liste
est relue toutes les 5 s (le grand livre seul, et une réponse identique n'est pas redessinée) ; la sortie, un verbe à part, est lue par son offset quand un job est choisi, quand son état change (sa fin
apporte les dernières lignes) et tant qu'il tourne, jamais au tic d'un job qui ne tourne pas. **Le rail et l'instance** (livrés, tranche 8c) : le rail de l'onglet File lit les réglages d'instance (plafond, délai en minutes, niveau qui retient, chacun avec son origine, ses bornes lues de la
passerelle) et le Directeur les règle ou rend la main à l'environnement ; une session ne passe pas par la console. Ce que **l'instance** dit au Directeur : une ligne `queue_held` (ton `warn`,
sans acte) quand la machine retient la file, c'est-à-dire qu'un job attend et que la dernière passe a vu la machine au niveau qui retient (`Queue.held`, la mémoire et le grand livre, rien d'extérieur :
la page de l'instance est sondée) ; `build.py` la lui remet (`queue_held=`), l'instance ne nomme pas Queue.

**D9. Un plafond mémoire par job, gardé par son superviseur** (carte 54). *Livré, tranche 1 : le garde-fou, le pic et la cause. Livré, tranche 2 : le réglage au grand livre (`run ceilings --mem`) et la console. Livré, tranche 3 : l'arrêt de l'arbre à l'annulation et à l'expiration. Livré, tranche 4 : `nice 10`.*

- **Le pourquoi.** Un test qui lisait la mémoire a fait plier la machine du Directeur. Une consigne ne suffit pas : une instance écrira un jour un test qui la contourne. macOS refuse `RLIMIT_AS` et
  `RLIMIT_DATA` (EINVAL, vérifié sur la machine du Directeur) et n'a pas de cgroups : le suivi est la seule voie sans privilèges.
- **L'arbre, et pourquoi pas le groupe.** Playwright lance Chromium avec `detached: true` : le groupe d'un job e2e ne contient que 3 à 4 de ses quelque 15 processus. Le superviseur tient pour
  l'*arbre du job* : les descendants du superviseur (par `ppid`), son groupe, et chaque processus déjà vu (un pid et son instant de départ, qui écarte la réutilisation d'un pid), même rattaché
  ensuite à `launchd` ou `init`. Un orphelin jamais vu avant d'être orphelin échappe, comme un `setsid` à D6 : une ligne, pas un bac à sable.
- **La mesure.** Le superviseur lit `ps` toutes les secondes (`every`, 0,1 s dans les tests) et pèse l'arbre par la somme des RSS. Limites : un dépassement possible d'une seconde, les pages partagées
  comptées deux fois, la mémoire compressée de macOS sous-comptée. Une lecture ratée (commande absente ou en échec) ne tue rien : le tour est sauté.
- **L'arrêt.** Au-delà du plafond, SIGKILL immédiat à chaque pid de l'arbre (pas `killpg`, qui tuerait aussi le superviseur), code 137, `stopped_by = "memory"`. **Pas de nouvel état** : le job finit `done`
  (un état de plus obligerait à reconstruire la table `jobs`, dont `state` porte une contrainte CHECK).
- **Le pic.** Le plus grand poids lu, `peak_mib`, enregistré pour chaque job : par le superviseur dans `<job>.mem` (réécrit de façon atomique à chaque hausse), recopié au grand livre à la fin du job (`list`,
  que la console sonde, ne lit toujours que le grand livre). Un job fini avant sa première lecture, ou d'avant la migration, n'a pas de pic (`null`). Le pic d'un job annulé ou expiré est celui que le
  superviseur avait écrit quand la file l'a marqué.
- **Le réglage.** Précédence : grand livre (livré, tranche 2 : `queue_ceilings.mem_mib`, `run ceilings --mem 8G`, le rail de la console, `--reset mem`), puis `DEBUSSY_QUEUE_MEM` (`8G`, `512M`, ou des Mio), puis le quart de la RAM. `0` désactive ; bornes de 64 Mio à 1 Tio, sans comparaison à la
  RAM. Copié sur le job à son dépôt (`mem_limit_mib`, `SCHEMA_V5`). Pas de demande par job ni par board.
- **L'annulation et l'expiration** (livré, tranche 3). `Local.stop` envoie SIGTERM au groupe ; le superviseur lève un drapeau que sa boucle lit, envoie SIGTERM à chaque membre de l'arbre, attend `grace`, relit l'arbre et SIGKILL les survivants, écrit `<job>.mem` puis `<job>.rc` (143) : la fin normale ne passe pas avant l'arrêt de l'arbre. `stop` attend jusqu'à `grace` + 2 s que le groupe disparaisse ; le SIGKILL du groupe n'est plus qu'un repli (superviseur mort ou bloqué). Un processus né et parti entre deux lectures, jamais vu, échappe : une limite assumée.
- **Le CPU** (livré, tranche 4) : la commande du job, et tout ce qu'elle lance, tournent à `nice 10` (`os.nice` dans l'enfant, avant l'exec : `preexec_fn`, sûr, le superviseur n'ayant pas de fil) ; la priorité est celle de l'appelant plus 10, bornée par le système (19 sous Linux, 20 sous macOS). Le superviseur garde celle de son lanceur : en basse priorité, le garde serait affamé quand la machine sature, c'est-à-dire quand il sert. Sans arrêt, rien de réglable.
- **Ce que la file ne garde pas** : une commande lancée hors de la file (ADR 0018).

Les modèles de Queue ont leur nom (`QueueCeilings`, `SetQueueCeilings`) : ceux de Session, `Ceilings`
et `SetCeilings`, les masquaient dans le contrat OpenAPI.

## Amendement (2026-11-19, carte 46) : la fin d'un job détaché est dite à son propriétaire

Un job lancé avec `--detach` (`debussy run --detach`, `debussy test --detach`) est marqué `detached` : son propriétaire est parti faire autre chose, ou a terminé son run. Quand il se termine (`done`, perdu, `expired` ; pas `cancelled`, que son propriétaire sait), la passe du moteur (`Debussy.sweep`, après celle de la file) le remet **une fois** à son propriétaire : `Queue.report(tell)`, sur le modèle de `assignments.report()` pour une délégation. Si le propriétaire est une session, elle reçoit un message (le code, la durée, où lire la sortie) et se réveille, même si son run était fini ; tout autre propriétaire (le Directeur, une entrée du moteur) est marqué prévenu sans message. `told_at` n'est écrit que si `tell` a dit oui (la pause le refuse) : une passe suivante le redit. Un job en ligne n'est jamais dit : son propriétaire l'attend. Un `run` en ligne que le timeout de Bash interrompt n'est pas détaché ; la surveillance (`[watch]`) reste le filet. Migration : `jobs.detached` et `jobs.told_at` (`SCHEMA_V5`).

## Amendement (2026-11-21, carte 88) : la pause de la file

D4 connaît le PAUSE de Debussy (`<runtime>/PAUSE`), qui **refuse** tout nouveau job. La file a désormais sa propre pause, distincte :
le Directeur seul la pose (`Queue.pause`, `POST /queue/pause`) et la lève (`Queue.resume`, `POST /queue/resume`), une session est refusée
(`DIRECTOR_ONLY`). Elle **retient** et ne refuse pas : un job déposé est accepté, `queued`, avec la raison « file en pause » (`Held("PAUSED")`,
juste après le PAUSE global, avant la capacité, le groupe et la machine), et la passe ne le démarre pas. Elle n'arrête aucun job en cours.
Elle est rangée au grand livre (`queue_ceilings.paused_at`, qui garde le premier horodatage d'une pause répétée) : elle survit à un
redémarrage. Ce n'est pas un plafond (`reset` n'y touche pas). `resume` lance la passe aussitôt. La CLI n'a pas de verbe `pause` : elle
dit la pause (`debussy run`, une seule fois, quand un job attend ; `run ceilings`, « paused since »).

## Amendement (2026-12-23) : une machine que la file a pour elle seule

`DEBUSSY_QUEUE_HOLD_AT=never`, que l'environnement seul peut dire (le grand livre et la console gardent `warn` ou `bad`) : la charge de la machine ne retient aucun job (ni `MACHINE`, ni `MACHINE_STEP`). La capacité, la part
d'un groupe, la pause et le plafond de mémoire restent. Deux machines le disent. Le runner de la CI n'a que cette file : la charge que Host y voit est celle de l'étape qui vient de finir (la moyenne sur une minute retombe après elle),
et la file y retenait l'e2e de 26 à 37 s pour rien. Et les instances de l'e2e, dont plusieurs tournent côte à côte (`core/console/scripts/e2e.mjs`) : ce que les autres chargent n'y retient aucun job.

## Amendement (2026-12-28) : hors d'une instance, pas de file

Lancé depuis un checkout, pour aucune instance (un contributeur, le runner de la CI), `debussy test` n'a personne avec qui partager la machine : la
file n'y protégeait rien et mettait les étapes lourdes l'une derrière l'autre. Les étapes y tournent côte à côte (`debussy_cli/abreast.py`), autant
que les cœurs et la mémoire en tiennent ; `Step.after` dit celles qui en attendent une autre. L'e2e, qui prend toute la machine, reste seul, et lance
alors plus de jobs que dans une tâche de la file (`processes`, `core/console/scripts/e2e.mjs`). Dans un job, une étape à la fois. Pour une instance,
rien ne change : une étape lourde est une tâche de la file. La CI ne pose donc plus `DEBUSSY_QUEUE_MEM`, `DEBUSSY_QUEUE_HOLD_AT` ni `DEBUSSY_QUEUE_TIMEOUT`.

## Le découpage

1. Le squelette, cette ADR et les mots *Job* et *File* du glossaire (livré ici). 2. Le cœur : modèle, `submit`/`get`, la passe, le superviseur,
`run --` bloquant. 3. L'annulation et le délai. 4. La capacité et le délai configurables. 5. La porte du niveau machine. 6. La part d'un board (grand livre). 7. Les étapes de test d'un board (`[[test]]`) puis `debussy test` qui les lit. 8. La passerelle et la console. 9. L'adoption :
consignes, `debussy test` et l'e2e par la file.

## Écarté

- Un outil sans état (verrou fichier, pidfile) : ni file visible, ni ordre garanti, ni historique.
- Étendre Session : elle ne porte que les runs de Claude (ADR 0013).
- Un outil restreint (`--disallowedTools`) : le hook suffit.
- Hors périmètre : les priorités entre jobs, plusieurs files, plusieurs machines ; l'arrêt sur le CPU ; un plafond global sur la somme des jobs ; les cgroups sous Linux ; la mesure par `phys_footprint`.

## Amendé (2026-12-08, carte 428, ADR 0118) : D7, le hook de l'agent

Le hook `PreToolUse` mis de côté devient possible, agent par agent (`hooks` dans son fichier, définitions dans `hooks.toml`) ; la consigne et `debussy test` restent la voie de l'instance.
