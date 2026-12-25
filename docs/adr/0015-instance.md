# ADR 0015 — L'instance : un dépôt à elle, Debussy en dépendance épinglée, son état hors du dépôt

**Amendé par l'ADR 0117** : `instance init` pose trois questions et une confirmation, branche la bibliothèque par défaut et tire l'intendant.

**Statut** : accepté (2026-11-08, le Directeur : « Ça me va »). Première livraison : la définition et les versions (voir « Ce qui
est livré, ce qui suit »).

Avant la Carte, il faut l'**Instance** : démarrer une instance et la définir (un nom, une icône, sa configuration), savoir quelle
version de Debussy tourne et de combien elle est en retard, et la mettre à jour, depuis la console. Jusqu'ici l'instance vivait
dans le dépôt de Debussy (`instance/<id>/`, et sur `main` un `instance.conf` lu par `guildery.conf`) ; Debussy n'avait ni tag ni
version utile (`5.0.0` partout, figé).

## Les décisions

**D1. L'instance n'est pas une brique : c'est un module.** Une brique est une capacité *dans* une instance (« every instance has
every brick », `docs/GLOSSARY.md`), avec ses tables dans le registre. L'instance est ce pour quoi tournent toutes les briques ; sa
définition est un fichier versionné de son dépôt, pas une table. Elle n'a donc pas les quatre endroits d'une brique (ADR 0014) : sa
définition est dans le noyau (`debussy.kernel.instance`, que `Settings` lit), un nom au CLI (`debussy instance …`), une route à la
passerelle (`GET /instance`), et une couche dans la console (`layers/instance/`, sa page et son entrée de navigation), rangée comme
celle d'une brique sans en être une. Ce que Debussy fait pour l'instance est un module du domaine, le paquet `debussy.instance`,
derrière une seule interface comme une brique (`Keeper`, `wire`, `create`, `about`), que `build.py` câble (`Debussy.instance`) : la
création d'une instance, ce qui tourne, ses mises à jour, sa session et son redémarrage. Seule la lecture de sa définition reste au
noyau, parce que `Settings` en tire l'état. *Amendé le 2026-11-08 (le Directeur : « regroupe tout dans debussy/instance ») : les mises à
jour étaient un fichier, `debussy.update`, câblé à part (`Debussy.updates`).* *Amendé le 2026-11-09 (le Directeur : « J'aimerai que
le flag de dev aille dans le ledger ») : le module a une table, une seule, le mode de l'instance sur cette machine (`instance_mode`,
voir « L'instance de dev ») ; une table ne fait pas une brique, et l'instance reste un module.*

**D2. Chaque instance a son dépôt, hors de celui de Debussy.** `mauricio` et `guildery` deviennent deux dépôts ; celui de Debussy
ne garde aucune définition d'instance (le dossier `instance/` part quand les deux dépôts existent).

**D3. Debussy est une dépendance uv épinglée du dépôt de l'instance**, par son URL git et un tag (`debussy @ git+…@v0.1.0`) :
la version de Debussy qu'une instance fait tourner est versionnée avec elle et reproductible. Mettre à jour, c'est changer
l'épingle, `uv sync`, appliquer les migrations du registre, relancer.

**D4. Les versions sont des tags `vX.Y.Z`.** Debussy repart à `0.0.0` (v5 devient v0) : les quatre paquets du workspace portent
la même version, et chaque version publiée est un tag `vX.Y.Z` sur la branche de base. Le retard d'une instance, c'est le nombre de
versions publiées au-dessus de son épingle. L'instance a aussi sa version, déclarée dans sa définition et taguée de même dans son
dépôt.

**D5. La définition est `debussy.toml`, à la racine du dépôt de l'instance.**

    [instance]
    id = "mauricio"             # [a-z0-9][a-z0-9-]*, stable : il nomme le dossier de l'état
    name = "Mauricio"           # ce que montre la console
    version = "0.1.0"           # X.Y.Z, tagué vX.Y.Z dans le dépôt de l'instance
    icon = "imagery/logo.svg"   # facultatif : un fichier du dépôt, par un chemin relatif

Lue avec `tomllib` (bibliothèque standard). Un champ arrive avec son premier usage : la configuration des briques (le produit, ses
dépôts, sa base de livraison) viendra avec la Carte et le Board. Debussy trouve l'instance par `DEBUSSY_INSTANCE`, sinon en
remontant du dossier courant jusqu'au premier `debussy.toml` ; sans définition, il tourne nu (ses propres tests, son
développement). `debussy start` passe le dossier à la passerelle, dont les sessions héritent : une session qui lance `debussy`
depuis un worktree du produit parle à la même instance. *Amendé par l'ADR 0075, D1 et D2 : les sessions n'héritent plus du contexte de
l'instance ; leur `debussy` la joint par le lanceur, le code qu'elles construisent ne la trouve pas.*

**D6. L'état de l'instance (ses Data) vit hors de son dépôt**, dans `$XDG_STATE_HOME/debussy/<id>/` (par défaut
`~/.local/state/debussy/<id>/`), `DEBUSSY_RUNTIME` le remplaçant. L'état ne se change que par le CLI, jamais par un agent
directement ; les sessions travaillent dans le dépôt de l'instance et dans les worktrees du produit. Hors de ces dossiers, l'état
est hors de portée **par défaut** : le bac à sable de Claude Code ne laisse écrire que sous le dossier de travail, un `git clean
-fdx` ou un `git worktree` dans le dépôt ne l'atteint pas, et il n'y a pas de règle d'exclusion à écrire puis à tenir juste pour
chaque agent. Un `runtime/` dans le dépôt, même ignoré par git, serait sous le dossier de travail de toute session qui y tourne :
protégé seulement par exception. Limite assumée : tant que les sessions tournent sous le même utilisateur, en
`bypassPermissions` et sans bac à sable, rien n'est vraiment fermé ; activer le bac à sable des sessions est une décision à part.

**D7. La mise à jour est un acte du Directeur, depuis la console.** `update check` (la version qui tourne, les versions publiées
au-dessus) et `update apply` (changer l'épingle, synchroniser, migrer, relancer) sont l'un et l'autre accessibles depuis la passerelle
et depuis la console, sur la page de l'instance, autant que depuis le CLI (`debussy update check|apply`). `apply` est refusé à une
session (l'appelant doit être le Directeur).

## Ce qui est livré, ce qui suit

Livré :
- `debussy.toml` et sa lecture (`kernel.instance` : `find`, `read`), `Settings.instance`, l'état par défaut hors du dépôt,
  `debussy instance show`, `GET /instance`, `Debussy.instance.about()`, les versions à `0.0.0` ;
- `update check` : les tags `vX.Y.Z` lus au dépôt de Debussy (`git ls-remote --tags --refs`, `DEBUSSY_UPSTREAM`, par défaut
  `github.com/jcbianic/debussy`), comparés comme des nombres à la version qui tourne ; `debussy update check`, `GET /instance/update`,
  et la page Instance de la console (le nom, les versions, « Vérifier les mises à jour », le retard en badge dans la barre). Le
  `debussy update` de #159 devient `debussy update apply` (seul, `debussy update` le lance toujours) : il met à jour le checkout,
  en attendant l'épingle.
- La console dans le paquet : installé comme dépendance (une ligne `tool.uv.sources` sur `debussy-cli`, uv tire `debussy` et
  `debussy-gateway` du même dépôt), Debussy n'a pas de checkout (`Settings.home` vaut None). Ses sources (`app/`, `layers/`,
  `public/`, la config et le lockfile, pas les tests ni l'e2e) voyagent dans la roue de `debussy-cli` (`force-include`, 215 Ko) ;
  `debussy start` les pose dans l'état de l'instance (`<runtime>/console`) une fois par version de Debussy, en gardant ses
  `node_modules`, puis les installe et les construit comme dans le checkout. `--dev`, `update apply` et `test` veulent le checkout et
  le refusent ailleurs. Installé, Debussy sans instance n'a pas d'état : `NOT_FOUND` (`NO_INSTANCE`).
- `PAUSE` passe de `<maison>/operating/PAUSE` à `<runtime>/PAUSE`, l'état de l'instance (D6), puisqu'un Debussy installé n'a pas de
  maison.

Écartés pour la console : la construire dans la roue (le build cuit l'adresse de la passerelle, propre à chaque instance, et un
`uv sync` de plusieurs minutes, muet), la télécharger construite d'une release (une CI de publication pour rien encore).

- `debussy instance init` et `start` qui le propose : `debussy start` ne démarre que pour une instance. Là où il n'en trouve pas,
  sur un terminal, il propose d'en créer une ici et demande son nom (par défaut celui du dossier) et son **Product** (le dépôt
  qu'elle fait avancer, `[instance] product = "owner/name"`, glossaire) ; `init` écrit le `debussy.toml` (id tiré du nom, version
  0.1.0), un `pyproject.toml` qui épingle la version qui tourne (`debussy-cli`, tag `v<version>`, sauf s'il y en a déjà un) et fait
  `git init` hors d'un dépôt, dans un dossier neuf ou vide seulement (un dossier qui contient déjà des fichiers : si la personne dit
  oui) ; puis `start` démarre pour elle. Dans un dossier qui contient déjà des fichiers, la question de `start` suppose non. `start`
  dit d'abord quel Debussy tourne, pour quelle instance (`debussy 0.0.0 for mauricio (…/mauricio)`).
- **L'instance de dev** : le développement de Debussy passe sur une instance, dont le Product est Debussy lui-même. Elle épingle le
  checkout local au lieu d'un tag (`debussy-cli = { path = "<checkout>/core/cli", editable = true }`) : elle fait tourner le code du
  clone tel qu'il est, et un `git pull` dans le clone la met à jour, sans tag. `instance init --dev`, ou la question que pose la
  création quand Debussy tourne depuis un checkout (non par défaut : une instance de production épingle la version publiée). La
  première ligne de `start` et la page Instance disent le checkout d'où Debussy tourne.
  *Complété le 2026-11-08 (le Directeur : « un tag qui la marque comme telle, et des mises à jour sur un commit, pas un tag ») :*
  elle est marquée dans sa définition, `dev = true` (facultatif, faux par défaut ; écrit par `init --dev`), et sa vérification des
  mises à jour compte des commits, non des tags : `git fetch` dans le checkout (ses branches distantes seulement, jamais son arbre),
  puis les commits de la branche qu'il suit (`@{upstream}`, par exemple `origin/v5`) qu'il n'a pas encore, du plus ancien au plus
  récent, ce que tirerait « Mettre à jour Debussy ». `UpdateCheck.by` dit ce qu'est une version (`tag` ou `commit`) ; `running` et
  `latest` sont alors des hashes courts, `source` la branche suivie. `instance show`, `update check` et la page Instance (une pastille
  « instance de dev », « 2 commits en retard sur origin/v5 ») le disent, et la console la marque partout : une étiquette « dev » posée sur le logo de la barre latérale, dépliée ou repliée, et `[dev]` devant le titre de l'onglet. Une instance sans la marque se compte toujours en tags.
  *Amendé le 2026-11-09 (le Directeur : « J'aimerai que le flag de dev aille dans le ledger ça me permettrait par exemple d'avoir
  une instance mauricio qui pour mes collab sont en mode prod, et pour moi en mode dev ») :* la marque quitte la définition pour le
  registre. `debussy.toml` est celui du dépôt, le même pour tous ceux qui font tourner l'instance ; être une instance de dev est le
  choix d'une machine, le **mode** de l'instance sur cette machine : une ligne de la table `instance_mode` de son registre
  (`instance.SCHEMA_V1`, migration 19), le checkout de Debussy d'où elle tourne ici, et sans ligne, la production. `debussy instance
  dev [--checkout C]` la met en dev depuis C (par défaut, le checkout d'où tourne ce Debussy ; installé, il faut le nommer),
  `--off` en production : le Directeur seul (refusé à une session, 3), sans redémarrage (la vérification suivante compte les commits
  ou les tags, et chaque façon de compter garde sa dernière vérification). `About.dev` le dit, le checkout ou rien (`instance show`,
  qui ouvre donc le registre, `GET /instance`, la console) ; `Instance.dev` n'est plus. `instance init --dev` épingle toujours le
  checkout dans le `pyproject.toml` (tant qu'aucun tag n'est publié, l'instance de dev de Debussy en a besoin), et marque le
  registre de la nouvelle instance. Un `dev = true` resté dans un `debussy.toml` n'est plus lu.
  *Complété le 2026-11-09 (le Directeur, à « il faut que l'instance puisse être épinglée en tag tout en visant en réalité un clone,
  en fonction du flag du registre » : « ok ça me va ») :* le mode choisit aussi le code qui tourne. L'épingle reste le tag pour tout
  le monde ; sur une machine où l'instance est en dev, toute commande `debussy` lancée pour elle (`start` compris) passe la main au
  checkout que nomme son registre, dans le même processus (`uv run --project <checkout>/core debussy …`, `DEBUSSY_HOME`,
  `DEBUSSY_INSTANCE` et `DEBUSSY_RUNTIME` posés : même instance, même état), sauf si elle en est déjà le code
  (`debussy_cli.relay`, appelé par `main` avant tout). Le mode se lit donc sans ouvrir le registre en tant que tel : une lecture
  seule de sa table, sans migration (`instance.runs_from`), pour que tout Debussy le lise, plus ancien ou plus récent que le
  registre ; c'est la seule lecture du registre hors de `Ledger`. Un checkout disparu, ou `uv` absent, est dit, et la commande tourne
  là où elle a été lancée (pour que `debussy instance dev --off` puisse encore défaire le mode). Sans cela, l'épingle et le clone se
  disputaient le registre : le clone le migrait au-delà de ce que connaît le tag, qui refusait ensuite de l'ouvrir. Le relais ne
  passe la main que depuis un Debussy qui le contient : jusqu'à la première version publiée qui l'a, on lance depuis le clone
  (`uv run --project <checkout>/core debussy start` dans le dossier de l'instance).
- **Le retard vu dès l'ouverture** : la passerelle vérifie seule les versions publiées, à son démarrage puis toutes les 6 h
  (`create_app(update_every=)`), et garde la dernière vérification (`Updates.last`) ; `GET /instance/update` la rend,
  `?fresh=true` en refait une (le bouton « Vérifier »). La console la lit dès l'ouverture et la relit toutes les 5 min : une pastille
  dans l'en-tête, « Debussy 0.2.0 disponible », mène à la page Instance, et le badge de la barre est là sans vérification à la main.
  *Complété le 2026-11-09 (le Directeur : « que la version m'affiche le hash du commit », « que la pill s'affiche dans le header à
  tout instant ») :* la pastille est sur chaque page, en retard ou non : la version de Debussy qui tourne et, depuis un checkout, son
  commit (`0.1.0+4853a38` ; `About.commit`, lu une fois par processus : le code qui tourne ne change pas sous lui), un point teinté
  par la dernière vérification, et le nombre de versions (ou de commits) au-dessus. Son popover dit cette vérification et quand elle
  a été faite, et offre « Vérifier maintenant » et « Mettre à jour » (depuis un checkout, en deux temps) ; la page Instance suit
  ensuite la mise à jour. `instance show`, la page Instance, sa barre et le lien de l'instance en bas de la barre latérale disent le
  commit aussi, connu dès le démarrage, sans attendre une vérification.
- **La console reconstruite quand ses sources changent** : le build retient l'adresse de la passerelle et l'empreinte des sources
  (`app/`, `layers/`, `public/`, la config, le lockfile) ; après un `git pull`, une modification ou une nouvelle version, `start` le
  refait, et réinstalle les dépendances quand le lockfile change. Avant, un checkout tiré servait l'ancien build. Sans terminal, `start` ne démarre pas (1) ; dans le checkout de
  Debussy, qui n'en contient aucune, ni `start` ni `init` n'en créent (1, 2). C'est la fin du mode nu au démarrage ; les autres
  verbes (`session`, `instance show`) lisent encore un checkout sans instance, pour les tests.

- **La session de l'instance et le redémarrage**, depuis la page Instance de la console (`debussy.instance`, upkeep.py, derrière
  `Debussy.instance` : `state`, `tell`, `restart`). La session de l'instance est la plus récente des sessions non
  archivées de rôle `instance` ; la première parole du Directeur la démarre dans le dossier de l'instance, à lui, nommée `instance`
  si le nom est libre, et son premier message est sa consigne (de quoi l'instance est faite, ce qu'il faut mettre en place : la
  définition, l'accès au Product, le README et le `CLAUDE.md` ; ne pas toucher à l'état ni à l'épingle ; comment redémarrer). Elle
  édite le dépôt de l'instance, jamais son état. Le redémarrage est un fichier de l'état, `<runtime>/RESTART`, que `debussy start`
  surveille : il arrête la passerelle et la console, relit la définition (son état reste où il est, même si l'id change ; une
  définition qui ne se lit plus garde l'ancienne), applique les migrations, relance tout, puis efface le fichier. Les sessions qui
  tournent continuent (leurs processus sont détachés). Demandé par le Directeur (`POST /instance/restart`, le bouton de la page) ou
  par la session de l'instance (`debussy instance restart`), refusé à toute autre session (3) et tant que la définition ne se lit
  pas (2). `GET /instance/upkeep` dit la session, la définition telle que le fichier la dit maintenant, si elle diffère de celle qui
  tourne (la page invite alors à redémarrer), et si un redémarrage est en cours ; `POST /instance/session` lui parle.

- **`update apply` sur une instance qui tourne** (Debussy tiré d'un checkout : une instance de dev) : il ne s'arrête plus à « debussy
  stop first ». Il demande la mise à jour au `debussy start` qui tourne (`<runtime>/UPDATE`, `Keeper.update`, le Directeur seul : refusé
  à toute session, celle de l'instance comprise), comme le bouton « Mettre à jour Debussy » de la page Instance (`POST
  /instance/update`). Ce `start`, pendant que tout tourne, tire le checkout (`git pull --ff-only`), resynchronise le projet dont
  l'environnement le fait tourner (le `core/` du checkout, `--locked`, ou le dossier de l'instance de dev) et, si les sources de la
  console ont changé, construit la prochaine console à côté de celle qui sert (`.output-next`, par `CONSOLE_OUTPUT_DIR` : du
  blue-green) ; puis il arrête la passerelle et la console, met la nouvelle console à la place de l'ancienne et se relance sur le
  nouveau code, dans le même processus (`os.execv`), qui migre le registre et trouve sa console déjà construite : une seconde
  d'interruption environ, au lieu d'une vingtaine quand la console était reconstruite à l'arrêt. Une étape qui échoue (un pull qui
  n'est pas une avance rapide, un build qui casse) n'arrête rien : Debussy continue de tourner tel qu'il était et dit pourquoi. Les sessions qui
  tournent continuent, comme pour un redémarrage. Arrêté, `update apply` fait tout lui-même, comme avant.

- **Ce qui attend le Directeur, et les sessions de l'instance** (le Directeur, le 2026-11-08 : « go pour A et on livre tout » ; le
  2026-11-09 : une discussion efficace ne tient pas dans une carte d'un quart de l'écran). Le module calcule ce qui attend le Directeur
  (`attention.py`, pur ; `UpkeepState.attention`), le plus pressant d'abord, chaque chose avec son acte : `debussy.toml` illisible,
  le dernier redémarrage ou la dernière mise à jour en échec, une session de l'instance en erreur ou perdue, la pause, le Product qui ne
  répond pas ou absent, un Debussy plus récent (mise à jour possible depuis un checkout : `About.updatable`), une définition changée
  (les champs qu'un redémarrage changerait : `UpkeepState.changes`), aucune session encore. La console le montre, ne le calcule pas.
  - **Une session par sujet** : l'instance n'a plus une session mais une série, toutes de rôle `instance` et non archivées
    (`UpkeepState.sessions`, la plus récente d'abord). `Keeper.start` en démarre une nouvelle, sa consigne puis le texte du Directeur,
    titrée de sa première ligne ; le Directeur lui parle ensuite sur sa page de session, en pleine largeur. Le droit de redémarrer va avec
    le rôle (une garde contre l'erreur, pas une frontière : ADR 0018). `POST /instance/sessions` remplace `POST /instance/session`.
  - **Le Product vérifié** : `Keeper.product` (`product.py`) demande sa tête au dépôt (`git ls-remote` sur `github.com/<product>`, sans
    invite de mot de passe), `GET /instance/product` ; un verbe à part, puisqu'il touche le réseau ; le dernier résultat est gardé pour
    `state`.
  - **L'icône servie** : `Keeper.icon` (le fichier de `icon`, dans le dossier de l'instance, lien symbolique compris), `GET
    /instance/icon`.
  - **L'icône changée depuis la console, la marque et la favicon** (le Directeur, le 2026-11-09 : « le fichier suffit, mais il faut
    pouvoir l'éditer depuis la console ; on génère aussi le favicon depuis »). Le fichier reste la vérité : `Keeper.set_icon`
    (`icon.py`, `PUT /instance/icon`, l'image en corps) reconnaît l'image à ses premiers octets (PNG, JPEG, GIF, WebP, ICO, SVG ;
    512 Kio au plus), l'écrit sur l'icône déclarée quand elle est du même genre (servie aussitôt), sinon à côté (`icon.<genre>` quand
    aucune ne l'est), et la nomme dans `debussy.toml`, le reste du fichier tel qu'il était ; un redémarrage l'applique alors, comme
    toute définition changée. `Keeper.favicon` (`GET /instance/favicon`) en tire la favicon : un SVG, l'icône posée sur une tuile
    blanche comme celle de Debussy. La console est celle de l'instance : la marque de la barre latérale (son nom, son icône, Debussy
    dessous), le titre de l'onglet (`<page> · <instance>`) et la favicon ; ceux de Debussy quand il tourne nu ou sans icône.
  - **Le redémarrage tenu** : `debussy start` tient comment il se passe dans un fichier de l'état, `<runtime>/RESTARTED` (`taken`
    quand il prend un redémarrage ou une mise à jour, `failed` quand une étape échoue, `settled` une fois tout relancé ;
    `UpkeepState.last`) ; un échec reste dans ce qui attend jusqu'au suivant qui passe.

- **La page Instance, un poste de contrôle**. Elle répond d'abord à « qu'est-ce qui m'attend ? » : en tête, l'instance (son icône, son
  nom, sa version, son Product en lien, le Debussy qui la fait tourner et d'où) ; puis ce qui attend le Directeur, chaque chose avec son
  acte (redémarrer et mettre à jour se confirment d'un second clic) ; puis des panneaux : la définition (les champs qu'un redémarrage
  changerait marqués, et le redémarrage), Debussy (la frise des versions, la dernière vérification, le dernier redémarrage, la mise à
  jour), les sessions de l'instance (une ligne par session, qui mène à sa page, et « Nouvelle session », qui l'ouvre) et ses boards. Le
  rail garde le dépôt, le moteur et l'état. Un redémarrage ou une mise à jour se suit sur la page (demandé ; en cours tant que la
  passerelle et la console ne répondent plus ; revenu), puis dit ce qu'il a donné. Le Product est vérifié à l'ouverture de la page,
  jamais en boucle ; l'icône remplace la boîte dans la barre latérale (`NavItem.image`), qui revient si elle ne se charge pas.

- **Les ports de l'instance** *(amendé le 2026-11-11, carte 59, cadrage validé par le Directeur)*. Ce qui fait qu'une instance occupe
  tel port s'écrit dans son `debussy.toml`, la table facultative `[ports]` (`gateway`, `console`, des entiers de 1 à 65535, distincts ;
  défauts 3151 et 3150, sur 127.0.0.1), pour que deux instances d'une machine ne se heurtent plus. Chaque port se résout seul, du plus
  fort au plus faible : l'option de `debussy start` (`--gateway-port`, `--console-port`), l'environnement (`DEBUSSY_GATEWAY_PORT`,
  `DEBUSSY_CONSOLE_PORT`), le fichier, le défaut. Le fichier est celui du dépôt, partagé : l'environnement et l'option restent la
  dérogation d'une machine. Un redémarrage relit la définition et applique ses ports, sauf ceux qu'une option du lancement a fixés ;
  le lien de la porte du Directeur est réaffiché, sur la nouvelle origine. Un port déjà pris reste refusé (`start`, code 1), avec
  l'origine de la valeur ; Debussy ne choisit jamais seul un port libre, qui casserait le lien et les favoris. `Instance.ports` est
  servi à la console, qui montre les deux ports dans la définition et marque un changement ; elle ne les édite pas (changer le port de
  la page qu'elle sert couperait la branche sur laquelle elle est assise). Le panneau compare deux lectures du fichier : un port
  tenu par une option ou l'environnement ne s'y voit pas. `debussy instance init` n'écrit pas les ports (les défauts valent) : un bloc
  `# [ports]` commenté les fait découvrir.

À suivre, dans l'ordre :
1. Démarrer la session de l'instance juste après `init`, et lui donner l'accès au Product (aujourd'hui elle le vérifie et dit ce qui
   bloque).
2. `update apply` pour un Debussy installé : l'épingle du `pyproject.toml` de l'instance sur la version publiée choisie, `uv sync`,
   puis la même relance sur le nouveau code (aujourd'hui `INSTALLED`, 409).
3. Le dossier `instance/` quitte ce dépôt quand `mauricio` et `guildery` ont le leur ; le premier tag `v0.0.0` est posé sur `v5`
   après la fusion.

## Options écartées

- **Une brique Instance** (quatre endroits, une table) : une table sans usage, une couche Nuxt pour un en-tête.
- **Debussy installé en outil global** (`uv tool`) : la version qui tourne ne serait plus versionnée avec l'instance.
- **Deux checkouts côte à côte** : la version de Debussy dépendrait de l'état d'un dossier, pas d'une épingle.
- **L'état dans `<instance>/runtime/`** : sous le dossier de travail des sessions (voir D6).
- **Le retard en commits de `v5`** : sans versions, ni l'instance ni le Directeur ne savent ce qu'ils prennent en mettant à jour.

## Amendement (2026-11-13, carte 74 « Agent du Core »)

*Proposé, à confirmer par le Directeur.*

**Les agents sont à l'instance ; Debussy lui propose des templates.** Une instance neuve ne déclare aucun agent et tourne en
générique ; `init` n'en écrit pas et rien n'est copié au démarrage. Le paquet Debussy porte des **templates d'agent** ; l'instance les
**tire** quand le Directeur le demande (`debussy instance agents list|pull|diff`) : le template est copié dans `agents/<id>.toml` avec
`template = "<id>@<n>"`, refusé si le fichier existe, et le fichier fait foi à partir de là. Mettre à jour Debussy peut changer un
template, jamais un fichier tiré : un diff, laissé au Directeur, montre l'écart avec la version tirée. L'attention de l'instance liste
les templates à tirer pour les postes non pourvus, et une mise à jour appliquée le dit. Les commandes d'un template vieillissent
avec le CLI : `instance agents check` les relit.

## Amendement (2026-11-14) : le canal d'une instance, et comment Debussy avance

*Accepté (2026-11-14, le Directeur : « ok avec tes reco »).* **Complète** D4 (les versions) et D7 (la mise à jour) ; ne touche pas au
mode de l'instance sur une machine (« L'instance de dev ») : le mode dit d'où vient le code sur cette machine, le canal quels tags
l'instance prend.

**C1. Une instance a un canal, `stable` ou `nightly`, dans sa définition.** `[instance] channel = "nightly"` (facultatif, `stable`
par défaut) : un choix de l'instance, le même pour tous ceux qui la font tourner, donc dans `debussy.toml` et non dans le registre.
Une instance `stable` compte son retard en versions publiées `vX.Y.Z`, comme avant. Une instance `nightly` le compte sur l'union des
versions publiées et des **nightlies** : elle n'est donc jamais en retard sur `stable`, et quand `0.2.0` sort, elle la voit au-dessus
de sa dernière nightly et la prend. Le canal ne change que ce que compte `update check` ; une instance de dev compte toujours les
commits de son checkout.

**C2. Une nightly est un tag de pré-version, `vX.Y.Z-nightly.N`, et le paquet porte `X.Y.Z.devN`** (PEP 440). L'ordre se fait seul :
`0.1.0 < 0.2.0-nightly.1 < 0.2.0-nightly.3 < 0.2.0 < 0.3.0-nightly.1`. Le tag dit `nightly`, non `dev`, pour ne pas se confondre avec le
mode de dev d'une machine ; le paquet, lui, n'a que les mots de PEP 440. Un tag d'une autre forme n'est ni une version ni une nightly
(ignoré, comme aujourd'hui). Les instances `stable` ne voient pas les nightlies : rien ne change pour elles.

**C3. Debussy avance sur une branche longue, `next` ; `main` ne porte que les versions publiées.** Toute pull request vise `next`,
squashée comme aujourd'hui. Le Directeur décide d'une nightly : le tag `vX.Y.Z-nightly.N` sur un commit de `next`, rien d'autre. Une
version publiée : `main` avancée en avance rapide (`--ff-only`) jusqu'au commit choisi sur `next`, puis le tag `vX.Y.Z`. `main` reste
un ancêtre de `next`, l'avance rapide est toujours possible. Un correctif part du tag publié, entre dans `main` par une pull request, devient `vX.Y.Z+1`, et `main`
est fusionnée dans `next`. `next` est la branche par défaut du dépôt : une pull request la vise d'office ; installer lit les tags, la
branche par défaut n'y change rien.

*Amendé le 2026-11-21 (le Directeur : « the tag should be the source of truth. The unique one. otherwise it will be out of sync on a
regular basis ») :* le tag est la seule source de la version. Aucun `pyproject.toml` ne l'écrit : les quatre la déclarent `dynamic`, et
Hatchling la lit au build dans `core/tools/version.py`, qui la tire de `git describe` (`v0.2.0-nightly.8` donne `0.2.0.dev8`, C2). Le
commit qui portait la version avant le tag disparaît : il pouvait manquer, et `v0.2.0-nightly.8` a été posé sur un commit qui disait
encore `0.2.0.dev7` ; l'instance qui l'épinglait se croyait en nightly.7, se voyait toujours en retard et ne publiait pas son épingle.
Un checkout au-dessus d'un tag dit de combien et à quel commit (`0.2.0.dev8+3.g0fed43a`), compte comme ce tag pour ses mises à jour, et
`instance init` y épingle ce tag ; un arbre sans tag joignable (pas de git, un clone sans ses tags) dit `0.0.0+untagged`. uv relit la
version à chaque commit ou tag (`cache-keys`).

**C4. Un tag publié, version ou nightly, ne bouge ni ne disparaît.** Une instance l'épingle : le déplacer changerait le code d'une
épingle sans changer l'épingle, le supprimer casserait son `uv sync`. Supprimer une branche ne supprime pas ses tags, qui gardent leurs
commits.

**C5. Une migration est figée dès la première nightly qui la porte**, non dès la version publiée : une instance `nightly` l'a
appliquée à son registre, et `schema.lock` refuse qu'on la réécrive. C'est pourquoi `main` reçoit les commits mêmes des nightlies (une
avance rapide) et jamais un squash de `next` : ce que la version publiée contient est exactement ce que les nightlies ont fait tourner.

**Options écartées.**
- *Une branche datée par cycle, fusionnée dans `main` quand elle est prête* : la cible des pull requests et les consignes des agents
  changent à chaque cycle, sans rien gagner (les tags survivent à la branche) ; et fusionnée en squash, elle réécrirait les migrations
  que les nightlies ont appliquées (C5).
- *Un tag `nightly` qui se déplace* : une épingle qui change de code sans changer (C4).
- *L'instance qui développe Debussy en mode dev plutôt qu'en `nightly`* : elle tournerait sur le code qu'elle est en train de changer ;
  sur une nightly que le Directeur a choisie, elle ne se casse pas elle-même en plein travail. Le mode dev reste pour une machine qui
  veut le checkout.
- *Le tag `vX.Y.Z.devN`, identique à la version du paquet* : rien à traduire, mais « dev » est déjà le mode d'une machine.

## Amendement (2026-12-24, carte 670 « garder un board actif en l'absence du Directeur »)

**D5 : `debussy.toml` gagne une table facultative, `[routines]`**, avec une clé, `live` (un entier de 1 à 999) : le nombre de cartes
vivantes d'un board à partir duquel une routine qui arme n'en ouvre plus (ADR 0041). Lue à chaque demande, comme `[artifacts] first` :
un changement vaut à la passe suivante, sans redémarrage ; ce qui ne se lit pas n'est aucune borne, donc rien ne s'arme seul, et la
raison est dite (`kernel.instance.routines_live`). L'ADR 0049 avait écarté des plafonds dans le fichier de l'instance ; le Directeur a
voulu celui-ci ici, parce qu'il borne la dépense de l'instance.
