# ADR 0018 — L'identité est déclarée, jamais prouvée : un droit du domaine garde d'une erreur, pas d'un adversaire

**Statut** : accepté (2026-11-09, le Directeur ; proposé le 2026-11-08). Vient de la revue de la qualité du code de
`v5`. Ne change aucun code : il dit ce que les droits d'aujourd'hui valent, et ce que les prochains devront dire d'eux-mêmes.
Amendé par l'ADR 0023 : la passerelle demande désormais la clé du Directeur, un obstacle pour une session, pas une preuve.

Le glossaire dit déjà de l'**appelant** qu'il est « déclaré, jamais prouvé », et le journal d'une carte signe chaque ligne de « qui
(déclaré, jamais prouvé) ». Mais Session a commencé à refuser selon l'appelant, et l'instance aussi : un lecteur peut croire que ces
refus protègent quelque chose. Ils ne le peuvent pas, et voici pourquoi.

## Le contexte : ce que le code fait

- **La passerelle agit en Directeur, pour tout le monde.** Chaque route passe `DIRECTOR` à la brique (`debussy_gateway/session.py`,
  `board.py`, `card.py`), ou laisse le défaut, qui est le Directeur (`instance.py`). Elle écoute sur `127.0.0.1`, sans
  authentification ; la console la relaie (`/api/**`). Tout processus de l'hôte qui ouvre une connexion locale est le Directeur.
- **Le CLI déduit l'appelant de son environnement** (`debussy_cli/common.py`, `caller_of`) : la session dont `DEBUSSY_SESSION_ID`
  donne l'id, si le registre la connaît ; sinon le Directeur. Une variable absente, vide, ou un id que le registre ignore (une
  session d'une autre instance, une faute de frappe) donnent le Directeur.
- **Une session reçoit cette variable et tourne comme le Directeur sur l'hôte.** Le runner lance chaque run avec
  `DEBUSSY_SESSION_ID` et `DEBUSSY_RUN_ID` dans l'environnement (`session/runner.py`), sous le même utilisateur du système que
  Debussy, et Claude Code avec `--permission-mode bypassPermissions` par défaut (`DEBUSSY_PERMISSION_MODE`) : ses outils ne demandent
  rien à personne.
- **Une session peut donc être qui elle veut.** Le Directeur, par `curl http://127.0.0.1:<port>/…` ou `env -u DEBUSSY_SESSION_ID
  debussy …` ; une autre session, en mettant son id dans la variable. Et elle tient le reste, avec les droits du même utilisateur :
  le registre (`<runtime>/debussy.sqlite`, que `sqlite3` écrit), les fichiers que `debussy start` surveille (`<runtime>/PAUSE`,
  `RESTART`, `UPDATE`), le dépôt de l'instance et ses boards.
- **Les droits que le domaine fait respecter reposent sur cet appelant** : `may_annotate` (`NOT_YOURS` dans `Sessions.annotate` :
  le Directeur, le propriétaire, la session elle-même) ; `Keeper.restart` (`NOT_YOURS` : le Directeur et la session de l'instance)
  et `Keeper.update` (`DIRECTOR_ONLY`) dans `instance/upkeep.py`. Ailleurs, l'appelant n'ouvre aucun droit : il est le
  **demandeur** inscrit, l'auteur d'une ligne du journal ou de la trace, l'expéditeur d'un message, et le propriétaire par défaut
  d'une session créée sans en nommer (`default_owner`).

## La décision

**D1. L'identité est déclarée.** Debussy croit l'appelant qu'on lui annonce : le Directeur pour la console et un terminal hors de
toute session, la session que l'environnement déclare au-dedans. Il le garde (le demandeur, le journal, la trace) comme un fait
déclaré, pas comme une preuve.

**D2. Un droit du domaine protège une partie honnête de son erreur, jamais Debussy d'une partie hostile.** `NOT_YOURS` empêche une
session de retitrer par mégarde une session qui n'est pas à elle ; `DIRECTOR_ONLY` empêche une session de mettre Debussy à jour sans
qu'on le lui ait demandé. Une session qui veut passer outre le peut, et le refus n'en a pas été un obstacle. Ces droits restent
utiles : un agent qui se trompe est le cas courant, et le refus, inscrit dans la trace, le lui dit.

**D3. Aucun droit n'est présenté comme une frontière de sécurité.** Un nouveau droit s'écrit comme les trois d'aujourd'hui : il dit
qui le domaine attend, refuse les autres avec un code et une raison, et ne se décrit jamais, dans le code, les docs ou la console,
comme ce qui empêche quelqu'un. Un droit qui devrait tenir face à une session hostile demande d'abord de remplacer cet ADR.

## Les options pesées

Toutes butent sur le même fait : une session tourne comme le Directeur, sans que ses outils demandent rien, et le CLI qu'elle appelle
écrit le registre lui-même. Une preuve demanderait qu'elle ne puisse lire aucun secret du Directeur ni écrire le registre, et que son
CLI parle à un processus qu'elle ne tient pas.

- **Un jeton pour la passerelle** (un secret que la console présente à chaque requête). Il ferme le `curl` d'un autre processus,
  mais le jeton est un fichier de l'utilisateur, qu'une session lit ; et `env -u DEBUSSY_SESSION_ID debussy …`, ou `sqlite3` sur le
  registre, ne passent pas par la passerelle. Aucune preuve.
- **Un jeton par session** (un secret par run, dans son environnement, que le CLI présente). Une session lit l'environnement des
  autres runs du même utilisateur (`/proc/<pid>/environ`) et le registre où le jeton serait gardé ; et pour se faire passer pour le
  Directeur, elle n'a qu'à ne rien présenter, tant que l'absence de jeton vaut le Directeur. Aucune preuve, sauf ajouté à l'option
  suivante.
- **Un autre utilisateur du système, ou un bac à sable, pour les sessions.** C'est la seule qui prouve : les sessions sous un
  utilisateur sans accès au registre, au dossier du runtime, aux secrets de la passerelle ; un jeton par session ; un CLI qui, dans une
  session, devient un client HTTP de la passerelle au lieu d'ouvrir le registre. Le coût est grand pour un outil qu'une personne fait
  tourner chez elle : un deuxième utilisateur à installer (droits d'administrateur), ses propres identifiants Claude Code, git et ceux
  du **produit**, des dépôts partagés entre deux utilisateurs, et un CLI à deux chemins. Écartée tant que rien ne la demande (plus bas).
- **Les modes de permission de Claude Code** (`default`, `acceptEdits`, des règles `allow` et `deny`, son bac à sable pour Bash).
  Hors `bypassPermissions`, un outil non permis attend qu'une personne l'approuve : une session autonome resterait bloquée. Les règles
  portent sur le début d'une commande, qu'on contourne (`python -c`, `sqlite3`, un script écrit puis lancé). Le bac à sable de Bash
  restreint les fichiers et le réseau, mais une session doit pouvoir lancer `debussy`, qui écrit le registre. Ces modes réduisent les
  accidents ; ils ne prouvent rien tant que le CLI d'une session tient le registre.

## Ce qui ferait revenir sur cette décision

- Debussy sert plus d'une personne, ou sa passerelle écoute ailleurs que sur `127.0.0.1` : le Directeur lui-même devrait alors se
  prouver.
- Un droit dont la violation coûte plus qu'une erreur réparable (dépenser, publier, supprimer des données, fusionner sur une branche
  protégée) doit tenir face à une session détournée, par exemple par un texte qu'elle a lu (une issue, une page web).
- Une extension écrite par d'autres que le Directeur tourne dans les sessions.

D'ici là, ce qui protège d'une session détournée est hors de Debussy : ce que le Directeur donne à lire à ses sessions, et les droits
de l'hôte du code (les jetons, les branches protégées).

## Conséquences

- Les droits d'aujourd'hui restent, avec leurs tests, et leurs refus restent dans la trace : une erreur d'agent se voit.
- Le CLI et la passerelle ne changent pas : la passerelle locale sans authentification et le Directeur par défaut du CLI sont
  cohérents avec D1.
  (Amendé par l'ADR 0023 : la passerelle demande la clé du Directeur, que son navigateur présente ; une session qui la lit
  passe, et D1 à D3 tiennent.)
- Le glossaire (Directeur, Appelant), `kernel/caller.py` et `AGENTS.md` le disent là où on écrit un droit.
