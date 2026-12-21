# ADR 0097 — Le serveur d'une carte : un processus que le Directeur lance à la demande, au chantier de la carte

**Statut** : accepté (2026-11-25), le Directeur : Go du cadrage de la carte 182. Décidé en trois tranches (T1 : déclarer, déposer, lancer,
arrêter ; T2 : consulter dans la carte et l'écart avec le dépôt ; T3 : aucun processus oublié) ; cet ADR est écrit avec T1 et dit déjà ce
que T2 et T3 tiendront. Répond en partie à « Ce qui reste ouvert » de l'ADR 0083 (l'environnement que le chantier donne au travail) ;
ne change rien à ce que fait un agent (ADR 0063).

**Amendé le 2026-11-26 (ADR 0099, carte 187)** : D1. Le type `server` ne porte plus `run`, `cwd` et `repository` : il cite une
recette du board (`recipe =`), qui les porte et gagne `ready`. Les clés à plat sont relues une version encore et signalées ; avec
`recipe`, elles sont refusées.

**Amendé le 2026-12-21 (carte 585)** : A1. Une page servie peut charger l'overlay d'un helper que l'agent lance sur la boucle locale.
D7 tient.

## Le contexte

Pour juger un travail web, le Directeur n'a que des artefacts figés : des captures, un prototype, un lien https. Pour voir l'application
tourner, il la lance lui-même dans le dossier de la carte, hors de la console. Il faut qu'il puisse la lancer d'un clic depuis la page
d'artefact, la regarder, l'arrêter, sans que Debussy ne laisse un processus oublié ni n'ouvre une porte à une session.

## Les décisions

**D1. Un serveur n'est pas un artefact.** L'agent dépose « prêt à regarder, à ce commit » : un artefact de forme `server`, qui ne porte
qu'un `commit` (obligatoire, la règle d'une capture) et un `path` facultatif (la page où s'ouvre l'application, `/…`, 200 caractères).
Un dépôt à un nouveau commit ouvre une nouvelle version, par la règle des captures. Le board déclare la forme et trois clés qui lui sont
propres : `run` (la commande, découpée comme un `[[test]]` et lancée sans shell, `{port}` admis), `cwd` et `repository`. Le **serveur**
est le processus que le Directeur lance : un dépôt dit ce qu'on regarde, pas ce qui tourne.

**D2. Le processus est au chantier** (ADR 0083, D4 : l'environnement du travail arrive au chantier « et nulle part ailleurs »). Card lit la
déclaration et le dépôt, puis passe au Chantier une clé, un nom, un `argv` et un dossier ; le Chantier ne sait pas ce qu'est une carte.
Quatre états, une règle pure (`judge`) : `off`, `starting`, `up`, `failed`. *Pourquoi `off`* : `manual`, `expired`, `verdict`, `archive`,
`stop`, `lost`. *Pourquoi `failed`* : `exit` (avec son code), `timeout`, `exposed`. Rien n'est en table : `<runtime>/cards/<n>/serve/<type>.json`
(l'enregistrement), `.log` et `.rc`, chaque lecture-modification-écriture sous un `flock` de `<runtime>/cards/.serve.lock`, écrite par un
fichier temporaire puis `replace`.

**D3. Un groupe de processus par serveur, jamais lu par un shell.** `["/bin/sh", "-c", '"$@"; echo $? > "$0"', <rc>, *argv]` avec
`start_new_session=True` : le `argv` du board passe en paramètres positionnels, il n'est jamais interprété. `sh` mène le groupe et écrit
le `.rc` quand la commande sort d'elle-même. Arrêter : `killpg(TERM)`, un délai de grâce de 5 s, `killpg(KILL)`. Pas de superviseur Python
de plus : celui de `queue` reste à `queue`. Le `lstart` du meneur (`ps -o lstart=`) est enregistré au lancement ; il n'est vérifié qu'en T3.

**D4. Le port est demandé à l'OS.** Lier `127.0.0.1:0`, lire le port, fermer ; il est passé en `PORT`, `HOST=127.0.0.1` et `{port}`. Un
numéro dérivé de la carte serait faux : la carte 182 existe dans plusieurs instances. Le serveur est `up` quand `127.0.0.1:port` accepte
une connexion (0,3 s), `failed` `timeout` après 60 s sans réponse.

**D5. L'autre hôte.** Un cookie ne tient pas compte du port : un serveur sur l'hôte de la console recevrait celui du Directeur. Si la
console est sur `127.0.0.1`, le serveur s'ouvre sur `localhost:port` ; sur `localhost` ou un autre nom, sur `127.0.0.1:port`. Le lien
« Ouvrir dans un onglet » (T1) et l'iframe (T2) suivent cette règle. Risque résiduel, assumé : un Directeur qui a ouvert la console sur
les deux hôtes dans la journée a un cookie sur chacun ; la console s'imprime sur `127.0.0.1` (`stack.py`), et une redirection de
`localhost` serait un ticket à part.

**D6. L'environnement est plus strict que celui du travail** (ADR 0075). Celui de la gateway, sans aucune variable `DEBUSSY_*`, sans
`CONTEXT` et sans le lanceur `<runtime>/bin` ni le `bin` du virtualenv dans le `PATH` (`Work.apart`) : un `debussy` appelé par un serveur
lancé depuis la gateway serait le Directeur. `Work.env`, qui garde qui demande et donne le lanceur, ne convient pas.

**D7. Le Directeur seul lance et arrête** (`DIRECTOR_ONLY`), jamais une session : il n'y a pas de commande de lancement, et `debussy card
artifact --commit [--path]` ne fait que déposer. Déclaré, jamais prouvé (ADR 0018) : cela évite l'erreur, cela n'arrête pas une session
hostile. Le dossier est le worktree de la carte (la racine du dossier de travail du dépôt, plus `cwd`) ; s'il manque, `SERVER_CWD`.

**D8. Les arrêts (T1 : le geste ; T3 : le reste).** T1 n'a que « Arrêter » : on ne l'ouvre pas largement avant T3. T3 ajoute une durée de
vie de 1 h (`until`, posé dès T1), l'arrêt à n'importe quelle décision de la carte, à l'archivage, à la purge, par `debussy stop`, le
nettoyage des orphelins au passage suivant sans tuer un pid réutilisé (le `lstart`), un plafond de 2 serveurs vivants par instance
(`SERVERS`, qui nomme les deux autres ; « ■ » peut arrêter le serveur d'une autre carte, la seule façon de débloquer sur place), et le
contrôle de l'adresse d'écoute (`lsof` : hors boucle locale, `failed` `exposed`). Pas de « +1 h » en v1 : relancer suffit.

**D9. Ce que T2 tient** (noté ici pour qu'il ne se rediscute pas). *La sandbox* de l'iframe : `allow-scripts allow-same-origin allow-forms
allow-popups`, `referrerpolicy="no-referrer"` ; sans `allow-same-origin` la plupart des applications cassent, et l'onglet de T1 donne
déjà sa pleine origine à l'application : c'est l'autre hôte, pas la sandbox, qui protège le cookie. *L'écart* avec le dépôt : le serveur
sert le dossier tel qu'il est (le core ne fait aucune écriture git), et un badge dit `at`, `ahead`, `modified` (qui l'emporte) ou
`elsewhere` (le commit déposé n'est plus dans l'histoire du dossier, après un rebase) ; on ne refuse jamais de lancer.

## Ce qui reste ouvert

- **Installer les dépendances** reste le travail de l'agent : un serveur dont elles manquent est `failed`, avec la fin de son log.
- **Une collision** avec un serveur de l'agent dans le même dossier (`.next/`, cache Vite) : l'agent le sait, rien ne la détecte.
- **La mémoire** : seul le plafond protège en v1.

## Options écartées

- **Un lien `link` vers localhost** : il n'y a rien à lancer, et rien ne dirait que cela tourne.
- **Un serveur lancé par l'agent** : ce serait le lancer sans le Directeur, hors de tout plafond et de tout arrêt.
- **La file `queue`** : elle ne connaît ni port ni état `up`, et sa capacité est celle des commandes longues, pas celle d'un serveur qu'on
  regarde.
- **Un proxy par la gateway, sur la même origine** : le serveur recevrait le cookie du Directeur.
- **Un bloc dans le rail** : un serveur se juge dans la page de l'artefact, à la place d'un prototype.
- **Un numéro de port dérivé de la carte** (D4), **un superviseur Python** (D3).

## Les gardes

- `test_what_stands_below_the_bricks_names_none`, `test_every_file_is_named_on_its_line_of_the_map`, les pins d'`INTERFACE` de `worksite` et `card`,
  `TOUCHING` pour la route lue à chaque tick.
- `test_a_server_carries_no_debussy_variable_and_finds_no_launcher` (D6) ; les tests de `Worksites` sur de vrais processus (D2 à D4) ; le
  refus `DIRECTOR_ONLY` (D7).

## Amendement A1 (carte 585) : une page servie peut charger l'overlay d'un helper de l'agent

**Le cas.** Un outil de conception (impeccable, son mode live) sert une page de variantes que le Directeur vise, compare et accepte. Il
tourne en deux morceaux : un helper local que l'agent lance, et un script d'overlay que la page charge depuis ce helper. Le serveur que
le Directeur lance (D1, D7) sert la maquette ; l'overlay vient du helper, sur la boucle locale. Le mécanisme est celui-là, pas l'outil :
tout skill dont la map le permet peut s'en servir.

**A1.1. Une page servie peut charger un script du helper de l'agent.** Relevé par la carte 585 : le helper écoute sur `127.0.0.1` en IPv4
seul, alors que le script injecté appelle `http://localhost:8400` ; un navigateur qui essaie d'abord `::1` doit se rabattre sur IPv4. Le
core ne le vérifie pas et ne le lance pas. La page l'appelle depuis l'autre hôte de D5 : c'est une requête entre origines, que le helper
permet en renvoyant l'origine reçue comme origine autorisée, et la requête préalable obtient un 204. Cela est testé à `curl` seulement :
**non vérifié** dans le cadre de la console. Le cadre de D9 (sandbox, `no-referrer`) ne change pas.

**A1.2. Le helper est borné par le skill, pas par le Chantier.** Ce n'est pas un serveur de D2 : il n'a ni état, ni durée de vie de 1 h, ni
place parmi les deux de `SERVERS`, ni contrôle d'adresse. Sa borne est écrite dans la map du skill : il n'est lancé que si la délégation
le demande, et le skill l'arrête à la sortie (`live-server stop`). Debussy n'en sait rien et n'en saura rien (ADR 0063) ; on n'ajoute au
core ni code ni commande.

**A1.3. D7 tient.** Le Directeur seul lance et arrête le serveur de la maquette. L'agent ne le lance jamais et ne lance jamais un serveur
de dev à sa place : il lance le helper et dépose « prêt à regarder » (`--commit`, `--path`), comme D1.

**A1.4. Un « accept » est un avis, pas un verdict.** Comme un retour de prototype (ADR 0045, D7), il ne déplace pas la carte et n'ouvre
aucune condition. L'agent l'écrit au journal en `progress`, jamais en `answer` ni `prototype-answer` : rien ne s'écrit au nom du
Directeur. Ce qui est accepté est figé ensuite, en prototype au cadrage, en commit à la construction ; aucun commit ne se fait tant que le
script est injecté dans la page.

**A1.5. Les limites, assumées.**
- **Au hub seulement.** Depuis le réseau (ADR 0107), l'URL du helper pointe sur le poste du Directeur, pas sur celui du lecteur.
- **Deux places.** La maquette occupe l'une des deux places de serveur (D8) ; le helper n'en prend aucune.
- **Un helper orphelin.** Si la session de l'agent meurt avant `live-server stop`, rien dans Debussy ne l'arrête : il écoute jusqu'à ce
  qu'on le tue.
- **Le cadre démonté.** Si le Directeur quitte la page, le cadre disparaît et le helper sort quelque temps après ; l'onglet séparé
  (« Ouvrir dans un onglet ») le contourne.
- **Sans serveur de dev.** Le démarrage automatique du helper répond `config_missing` quand la page n'est pas servie par un serveur de dev ;
  on écrit alors sa configuration à la main, et le démarrage passe (sans adresse de dev, `devUrl` nul).
- **L'attente au premier plan.** L'attente d'un événement du helper (`live-poll`) rend la main à son délai de 600 s, exactement la limite
  d'un appel Bash. Le troisième appel l'a dépassée : il est passé en fond, s'est terminé seul et sa notification a réveillé la session. Cela
  marche, de justesse ; la reprise ne perd rien, puisque l'appel suivant reprend la file.
- **Dans une session `-p`.** Le helper a survécu 30 minutes à la fin du tour de l'agent, sous le même processus : c'est ce qui rend le helper
  orphelin possible.
- **Non vérifié.** Le rechargement de la page sans HMR, et l'entête CORS dans le cadre de la console ; un constat contraire amende ce
  texte.
