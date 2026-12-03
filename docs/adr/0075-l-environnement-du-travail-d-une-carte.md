# ADR 0075 — L'environnement du travail d'une carte : sans le contexte de l'instance, le handler hors du code, un dossier par carte

**Statut** : accepté (2026-11-20), le Directeur : « l'orchestrateur ne devrait-il pas être en dehors de la carte ? Pour rester sur le
runtime de l'instance. Toujours. Tout en déléguant dans le worktree de la carte », puis « écris l'ADR et commence par l'étape 1 ».
D1 et D2 sont livrées par #783, D3 et D4 ensuite. Le handler (ADR 0073) est l'agent que cet ADR appelait d'abord l'orchestrateur. **Amende** l'ADR 0015, D5 (les sessions n'héritent plus du dossier de l'instance),
l'ADR 0052 (un job ne reçoit plus le contexte de son appelant) et l'ADR 0056, D8 (une carte ne travaille plus dans le clone de son board).
Laisse l'ADR 0063 intact : Debussy fait un dossier, jamais un worktree.

## Le problème

L'environnement d'une carte n'était décidé nulle part ; il se composait de trois choses fixées à trois endroits.

- **Ses variables.** `debussy start` donne à la passerelle `DEBUSSY_RUNTIME`, `DEBUSSY_INSTANCE`, `DEBUSSY_GATEWAY_PORT` (et
  `DEBUSSY_HOME` depuis un checkout) ; chaque session en héritait (`session/runner.py`), chaque job recevait l'environnement de son
  appelant tel quel (`queue/runner.py`). Quand une carte travaille sur Debussy lui-même, le code de sa branche lit ces variables et ouvre
  le ledger de l'instance : il l'a migré (#610), et l'instance n'a plus démarré. #753 et #762 refusent depuis la migration
  (`LEDGER_BEHIND`, `LEDGER_NOT_ITS_DEBUSSY`) : l'instance est protégée, mais la carte est bloquée, et une branche sans nouvelle migration
  ouvre et écrit toujours le ledger de l'instance ; `uv run debussy stop` depuis son arbre arrêterait l'instance.
- **Son dossier.** Le handler, les sessions qui lui succèdent au seuil et ses délégations démarrent dans le clone du board
  (`Boards.workdir`), le même pour toutes ses cartes : le dossier d'une affectation est fixé à sa naissance, et une délégation prend
  celui de l'affectation qui délègue. Le worktree que le handler se fait n'est connu que de sa session ; celle qui lui succède et
  ses délégués repartent du clone, où une autre carte a pu changer de branche (commentaire de #610).
- **Le `debussy` qu'elle appelle.** Celui du PATH passe la main à la version de l'instance (`relay.py`) ; `uv run debussy` dans un arbre
  de Debussy lance le code de cet arbre.

## Les décisions

**D1. Le travail ne porte pas le contexte de l'instance.** Le *travail* est ce que Debussy lance pour qu'un agent fasse quelque chose :
le processus d'une session, la commande d'un job, une étape que `debussy test` ou `debussy run` lance en ligne. Le *contexte de
l'instance* est ce qui dit où elle est : `DEBUSSY_HOME`, `DEBUSSY_INSTANCE`, `DEBUSSY_RUNTIME`, et les réglages de cette machine pour elle
(`DEBUSSY_GATEWAY_PORT`, `DEBUSSY_CONSOLE_PORT`, `DEBUSSY_CLAUDE_DIR`, ceux de `.env.local`). Le travail les perd tous. Restent l'identité
de qui demande (`DEBUSSY_SESSION_ID`, `DEBUSSY_RUN_ID`, `DEBUSSY_JOB_ID` : qui demande n'est pas où est l'instance) et les autres réglages
(`DEBUSSY_CLAUDE`, les plafonds…), qui ne désignent aucune Donnée. Le code d'une branche lancé dans un clone ne trouve donc aucune
instance : il travaille sur des Données à lui, comme l'e2e le faisait déjà (`cleanEnv`).
Le travail perd aussi l'environnement Python du Debussy qui le lance : `VIRTUAL_ENV`, et l'entrée `<VIRTUAL_ENV>/bin` de son PATH, celle-là
seule (un autre `.venv` du PATH, ou le dossier d'un Debussy installé dans un Python système, reste) ; un `pip install` du travail
n'atterrit pas dans le virtualenv de l'instance.

**D2. L'instance se joint par son lanceur.** Le *lanceur* est le `debussy` que le travail trouve en premier sur son PATH :
`<Données>/bin/debussy`, un script qui lance le Debussy qui fait tourner l'instance (le `debussy` à côté de l'interpréteur qui lance le
travail) avec le contexte de l'instance, résolu (son dossier, ses Données, le checkout s'il y en a un, son dossier Claude Code). Celui qui
lance du travail l'écrit, et ne le réécrit que quand ce qu'il dit change. Ainsi `debussy card show` joint l'instance de n'importe quel
dossier, et `uv run debussy …` dans un arbre de Debussy lance le code de cet arbre sur ses propres Données.

**D3. Le handler reste hors du code de la carte, toujours.** Il naît dans le dossier de sa carte, `<Données>/cards/<n>/`, jamais
dans un dépôt : il pilote la carte par `debussy`, lit les arbres par leurs chemins, et délègue le code. La session qui lui succède au
seuil ne perd donc rien.
« Toujours » est une consigne de son gabarit (ADR 0017 A12), pas une preuve : sous `bypassPermissions` il a Bash. Restreindre ses outils
dans son fichier est le choix de l'instance, une fois mesuré qu'un motif comme `Bash(debussy *)` tient dans une définition d'agent
(`agent/identity.py` note qu'un motif interdit y retirait Bash en entier).

**D4. Une carte a un dossier de travail par dépôt, où travaillent ses délégations.** Debussy fait, à la naissance du handler, un dossier
par dépôt du board, `<Données>/cards/<n>/<id du dépôt>/`, vide, et le dit au handler avec le clone de chacun (des données, pas une
consigne). Le handler y fait le worktree de sa branche `card-<n>` depuis le clone (ADR 0063 : git est à l'agent) et délègue le code
avec `debussy agent delegate --cwd <dossier de travail>` : une délégation travaille où le dit celui qui délègue, sinon où il travaille.
Ce que le handler fait de ces dossiers est son gabarit (`card-handler`), que l'instance tire à nouveau. Un agent qui l'oublie se trouve dans un dossier
vide : l'erreur se voit, au lieu de travailler sans bruit sur l'arbre d'une autre carte. Le diff se lit toujours sur `card-<n>` dans le
clone.

- **`debussy test` lancé depuis un checkout tourne dans un runtime à lui** (carte 72) : un runtime temporaire, sans instance, supprimé à la fin ; le ledger de l'instance n'est ni ouvert ni migré, rien n'est mesuré (dit sur stderr) et `--detach` est refusé : c'est le `debussy test --detach` de l'instance qui détache et mesure.
  Amendé le 2026-11-30 : « depuis un checkout » veut dire sans instance. Le checkout qu'une instance fait tourner (`debussy instance init --dev`) est le Debussy de cette instance : `debussy test` y lit les étapes du board et mesure la carte, comme un Debussy installé. Sans cela, une instance de développement ne mesurait jamais rien et refusait la suite de ses boards.

## Les gardes

- D1, D2 : à chaque endroit qui lance du travail (le lanceur de Session, l'exécuteur de la file, `debussy run` en ligne, les étapes de
  `debussy test`), un test vérifie que la commande lancée n'a aucune variable du contexte et trouve le lanceur en premier ; un autre lance
  le lanceur et vérifie qu'il joint l'instance. Le scénario de #610 est tenu : le code d'une branche lancé dans l'environnement du travail,
  depuis un clone, ne résout pas les Données de l'instance.
- D3, D4 : leurs gardes arrivent avec elles.
- #753 et #762 restent : un filet si le contexte revient par un autre chemin.

## Les limites

- **Déclaré, jamais prouvé** (ADR 0018) : un agent peut lire le lanceur ou poser `DEBUSSY_RUNTIME` lui-même. D1 garde de l'erreur, pas
  d'une session hostile.
- **Un clone sous le dossier de l'instance la retrouverait** par son `debussy.toml` (Debussy cherche l'instance en remontant du dossier
  courant). Le clone vit hors du dépôt de l'instance : dans ses Données par défaut.
- **Ce que le produit a de local** (une base, des ports, un `.env`) n'est pas le contexte de l'instance : D1 n'en dit rien.

## Repoussé

- **L'environnement du produit par carte** (base, ports, `.env` d'Inklyne), à déclarer par le board ou l'instance comme ses `[[test]]`,
  quand on saura ce que touchent ses migrations.
- **La fin du dossier d'une carte** : qui retire le worktree, quand le dossier part (avec la carte, à la purge ?), à trancher avec D4.
- **Les stewards du board** (le sien, ceux de ses étapes et de ses tâches) gardent le clone du board : ils ne construisent pas.

## Options écartées

- **Le core fait le worktree** (module Git, `git worktree add` avant la première session) : plus sûr côté agent, mais il ramène dans le core
  le fetch, la branche qui existe déjà, le nettoyage et les erreurs réseau au lancement, ce que l'ADR 0063 a sorti.
- **Garder le contexte et le refuser au ledger** (#753, #762 seules) : l'instance est protégée, la carte bloquée, et une branche sans
  migration écrit toujours le ledger de l'instance.
- **Une consigne : `DEBUSSY_RUNTIME=$(mktemp -d)` avant chaque test** (#610, piste 3) : une règle de pratique, sans garde ; c'est
  l'oubli qui a cassé l'instance.
- **Retirer tout `DEBUSSY_*`, comme l'e2e** : le travail perdrait l'identité par laquelle `debussy test` trouve sa carte et y dépose sa
  mesure (ADR 0072).
- **Le dépôt de l'instance comme dossier du handler** : il y pourrait écrire les fichiers `agents/` et `boards/` de l'instance.

## Les mots

*Instance context* / contexte de l'instance, *launcher* / lanceur (glossaire) ; *work folder* / dossier de travail (d'une carte) arrive
avec D4. On évite *shim*, *wrapper*, *sandbox* (rien n'est fermé), *workspace*.

## Amendement du 2026-11-28 (carte 221, T1 : le CLI d'une session passe par `POST /cli`)

Le Directeur a décidé que le CLI d'un agent n'ouvre plus jamais le ledger. Cet amendement change D1 et D2 ; le reste tient.

- **Le travail ne porte qu'une URL et un jeton de run.** Il perd tout `DEBUSSY_*` sauf `DEBUSSY_TOKEN` (le *run token* du glossaire) et
  `DEBUSSY_JOB_ID`, qui reste déclaré, jamais prouvé, jusqu'à T5. Le lanceur ne dit ni le runtime ni l'instance : seulement l'URL de la
  passerelle (`http://127.0.0.1:<port>`). `DEBUSSY_SESSION_ID` et `DEBUSSY_RUN_ID` ne viennent plus du travail : la passerelle les tire du jeton.
- **Le lanceur devient un client de la passerelle.** Un script Python de la bibliothèque standard envoie chaque commande à `POST /cli` avec
  `Authorization: Bearer <run token>` ; la passerelle lance le vrai CLI en sous-processus, avec la session que le jeton prouve, et
  rend le flux et le code de sortie tels quels. Aucun verbe ne change pour l'agent. Le terminal du Directeur reste direct.
- **`IN_THE_WORK` remplace `NOT_ITS_DEBUSSY`** (ADR 0064, carte 77) : avec `DEBUSSY_TOKEN`, une instance trouvée en remontant depuis le dossier
  courant est refusée (`IN_THE_WORK`, sortie 1) ; seul un `DEBUSSY_RUNTIME` nommé passe (`debussy test`, l'e2e). Le runtime propre d'un
  checkout reste permis. `runtime.own` et son appel dans `relay.py` disparaissent.
- **Limite inchangée** : même utilisateur du système, un agent hostile peut encore chercher le fichier du ledger ; l'ADR 0018 ne change pas.
  La séparation physique vient avec T4.
- **Les mots** : *run token* / jeton de run, *Hub* / siège et *Runner* / atelier entrent au glossaire. Le code de T1 n'emploie ni Hub ni Runner.

## Amendé (2026-12-03, carte 334) : la pompe d'un harnais cloud (ADR 0115)

- **La pompe est un processus du siège, pas le travail de l'agent.** Le superviseur la lance comme le CLI d'un harnais local, avec
  `Work.env` : le jeton du run, et rien d'autre de Debussy. Le travail de l'agent est la session de la plateforme : elle ne connaît ni
  l'URL de la passerelle ni le jeton, et ne joint le siège que par l'outil `debussy`, que la pompe exécute.
- **Elle parle `POST /cli` comme le lanceur** : le jeton du run en `Bearer`, les fichiers en `files` (ADR 0106 D12), à l'URL de la
  passerelle que lui donne sa configuration (`Work.url`).
- **La clé d'Anthropic n'est dans l'environnement de personne** : la variable du shell est retirée de celui de la pompe, qui lit la clé
  dans le dossier du harnais et ne l'envoie qu'en en-tête.
- Les gardes de D1 et D2 valent pour elle sans changement.
