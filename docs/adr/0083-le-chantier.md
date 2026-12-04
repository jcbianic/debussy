# ADR 0083 — Le chantier : où une carte travaille, à l'écart des autres, est un module

**Statut** : accepté (2026-11-21), le Directeur : « ok ça me va, commençons par chantier », puis « ok pour la purge et Worksite,
lance le code de Chantier ». Première des extractions qui
allègent la brique Card avant son remaniement (ADR 0065, tranches 6 à 8), comme le journal (ADR 0062) et l'artefact (ADR 0060) avant
elle. Reprend ce que l'ADR 0075 a mis dans Card (D3, D4) et ce que l'ADR 0063 y a laissé (le diff d'une branche, D3 ; l'état d'une
pull request, ADR 0065 D8) ; ne change rien à ce que fait un agent.

## Le contexte

Une carte travaille en parallèle de beaucoup d'autres : elle peut lire les autres cartes, elle ne doit jamais travailler sur leur
place. Ce qui la tient à l'écart est aujourd'hui éparpillé dans Card :

- **ses dossiers** (ADR 0075, D4) : `Pass.workplace` fait `<runtime>/cards/<n>/` et un dossier de travail vide par dépôt du board, et
  compose ce qu'en apprend le handler (`model.workplaces_brief`) ;
- **ce que sa branche a changé** : `Cards._branch` lit `card-<n>` dans le clone de chaque dépôt par le module Git
  (`branch_changes`) et en fait le diff de la carte ;
- **la mesure de son arbre** (ADR 0072) : `Cards.measure` lit l'arbre par le module Git (`git.tree`) et le mesure
  (`card/measure.py`) ;
- **l'état de ses pull requests** : `Cards.links` demande à GitHub, par le module Git, ce qu'il dit des liens déposés.

C'est pour eux que Card nomme le module Git, et une partie de ce qu'elle demande à Board (`workdir`, `repositories`). Rien de cela n'est
la fiche d'une carte : c'est l'endroit où son travail a lieu. Et ce qui manque encore à l'isolation (l'environnement du produit par
carte, repoussé par l'ADR 0075) n'a pas de place où arriver.

## Les décisions

**D1. Le chantier est un module, Chantier, qui ne nomme aucune brique.** Un **chantier** est l'endroit où un owner travaille, à l'écart
de tout autre : ses dossiers, ce que ses branches ont changé, ce que git dit d'un de ses arbres, l'état de ses pull requests. Un module
(*module* du glossaire), comme Artefact et Journal : pas de commande, de route ni de calque de console à lui ; il connaît son owner comme
une clé opaque qu'il ne lit pas, sous la racine que lui donne son appelant (Card lui donne son numéro sous `<runtime>/cards`).
En anglais, dans le code et le glossaire : *worksite*, `debussy.worksite`. Il se place à côté d'Agent dans les couches, comme le runtime : il se sert du module Git
et de rien d'autre. Pas de table : ce qu'il tient est sur le disque, ou lu à la demande.

**D2. Ce qu'il tient.**
- *Ses dossiers.* À l'ouverture du chantier d'un owner, le dossier de l'owner et un dossier de travail par dépôt, vides, sous la
  racine que lui donne son appelant (`<runtime>/cards` pour Card : rien ne bouge sur le disque). Ce qu'il en dit à l'agent est une
  donnée (les chemins, le clone de chaque dépôt), jamais une consigne (ADR 0017 A12) ; le worktree reste l'affaire de l'agent (ADR 0063).
- *Ce que ses branches ont changé.* Le diff de la branche qu'on lui nomme, lu dans le clone de chaque dépôt, les fichiers des dépôts
  connectés préfixés par leur id (ADR 0056). *Amendé par l'ADR 0105 : la tête et la base qu'on lui nomme, clone par clone, avec ce qui manque.*
- *Ce que git dit d'un de ses arbres* (son commit, s'il est sale, sa base, ce qu'il a changé), que l'owner mesure. Ce que la mesure
  calcule et compare reste à Card (`card/measure.py`) : elle se compare aux cartes du board finies en succès, une lecture de cartes, qui
  partira avec le board ; et la ligne `measured` est une ligne de son journal.
- *L'état de ses pull requests*, lu sur GitHub à la demande, jamais gardé.

**D3. On lui dit ses dépôts ; il ne les cherche pas.** Les dépôts d'un board et leurs clones lui sont donnés par son appelant, comme
données. Aujourd'hui Card les lit à Board et les lui passe ; demain ils font partie de ce que le board donne à la carte quand elle
arrive chez lui (sa configuration), et Card ne nomme plus Board pour eux.

**D4. Un chantier par owner, jamais partagé.** Deux owners n'ont jamais le même dossier ; une délégation travaille dans un dossier du
chantier de son owner (ADR 0075, D4). Ce qui s'ajoutera à l'isolation d'une carte (l'environnement du produit : ses ports, sa base, son
`.env`) arrivera ici, dans le module, et nulle part ailleurs. Déclaré, jamais prouvé (ADR 0018) : un agent peut sortir de son dossier,
le chantier évite l'erreur, il n'arrête pas une session hostile.

**D5. Ce qui n'est pas au chantier.**
- *Git lui-même.* Cloner, brancher, committer, pousser restent à l'agent (ADR 0063) ; le chantier lit par le module Git, comme Card
  le faisait.
- *Le chevauchement entre cartes.* Deux cartes qui touchent le même sujet ne sont l'affaire ni du chantier ni de la carte.
- *La tendance d'un dépôt* (`Cards.trend`, les mesures finales des cartes d'un board) : une lecture du board, qui part avec lui.
- *Les commentaires de revue* (ADR 0053) : un échange entre le Directeur et le handler. Le chantier donne le diff ; Card y place les
  commentaires.

**D6. Card ne lit plus rien au module Git elle-même.** Ce qu'elle lui demandait sur sa place (le diff, l'arbre, l'état d'une pull
request) passe par le chantier. Elle garde de Git ses mots, ce que le chantier lui rend (`FilePatch`, `Tree`, `Pull`) et deux règles pures
(`locate`, `is_pull`), et l'armement depuis une issue (`Gh`, `Issue`) jusqu'à ce qu'il parte en extension (ADR 0065, D8).

**D7. Le chantier part avec son owner.** Quand une carte est purgée (son board supprimé), son chantier est retiré avec tout ce qu'il
tient, comme ses fichiers de média. L'archiver ne le touche pas : un archivage se défait. Ce que git garde d'un worktree dont le dossier
a disparu, git le marque lui-même comme à élaguer : le core ne lui demande rien.

## Amendement (carte 296) : l'établi

Le chantier tient un dossier de plus par carte : **l'établi** (*bench* dans le code), où l'agent prépare les fichiers qu'il dépose.

- **Où.** `<instance>/.cards/<n>/` (`Settings.benches` ; sans instance, `<runtime>/.cards`, la règle de `claude_dir` et de `vibe_dir`). Le
  dossier `.cards/` porte son propre `.gitignore` (`*`, écrit s'il manque, jamais réécrit) : il s'ignore lui-même et `git status` ne le voit
  jamais. Pas une ligne dans le `.gitignore` de la racine : le scaffold ne l'écrit qu'à `init`, les instances existantes ne la recevraient pas.
- **Pour toute carte réveillée**, avec ou sans dépôt : l'établi ne dépend ni de la racine du chantier ni d'un dépôt.
- **Un pointeur, jamais un cwd.** Le brief le donne comme une donnée (`bench_brief`), sans commande. Le cwd de la carte ne change pas.
  Tension avec l'ADR 0075 : le chemin de l'instance est ainsi révélé au travail, mais comme un pointeur, pas un accès ; `IN_THE_WORK` tient.
- **Il part avec la carte** : `clear` le supprime toujours, même quand un dossier de travail est gardé (il ne contient pas de git, il n'y a
  rien à protéger) ; le `.gitignore` reste. L'archivage ne le touche pas.
- **Un verbe, pas `Place`.** `Worksites.bench(key) -> str` (vide : pas d'établi). `open` rend `None` sans dépôt et trois appelants de Card
  s'y appuient ; lui faire porter l'établi aurait changé son sens. L'interface passe de 13 à 14 noms.
- Accepté : `git add -f` passe outre le `*` ; les cartes déjà en cours n'ont pas l'établi dans leur brief.

## Amendement (carte 333) : l'établi dans le runtime

L'établi quitte la racine de l'instance pour le runtime, hors de tout dépôt.

- **Où.** `<runtime>/benches/<n>/` (`Settings.benches`, `~/.local/state/debussy/<instance>/benches/<n>/` ; sans instance,
  `<runtime>/benches`). `CARDS_FOLDER` disparaît.
- **Plus de `.gitignore`.** Le runtime n'est dans aucun dépôt : Chantier n'écrit plus rien dans `benches/` que le dossier de la carte, et un
  `.gitignore` posé à la main y est laissé tel quel. Sans instance, `<runtime>/benches` est couvert par le `runtime/` du `.gitignore` racine.
- **La tension est déplacée, pas levée.** Le brief (`bench_brief`) dit « hors de tout dépôt » : le chemin révélé au travail n'est plus
  celui d'un dossier de l'instance, et `git add -f` n'a plus de sens. Mais c'est maintenant un chemin du runtime, où sont le ledger et la
  clé (ADR 0015). Elle reste acceptable au même titre qu'avant : un pointeur, pas un accès (`IN_THE_WORK` tient).
- **Pourquoi `.cards/` n'a jamais servi.** Il était à la racine de l'instance, où le hook bloque toute écriture : l'agent ne pouvait
  pas y déposer ses brouillons. Le runtime n'est pas sous le hook, et les sessions tournent en `bypassPermissions`.
- Inchangé : un pointeur et jamais un cwd, `clear` supprime l'établi avec la carte, `Worksites.bench(key) -> str`. Le rangement par type
  dans l'établi (`<n>/<type>/`) est une convention de l'instance (ADR 0061), pas du core.

## Les gardes

- Le module dans les couches de `lint-imports`, un contrat « Chantier ne nomme aucune brique » et un qui garde ses fichiers à
  l'intérieur ; `test_what_stands_below_the_bricks_names_none` lit ses mots, dans son code et ses tests. Que Card ne lise rien à Git elle-même : la
  revue, jusqu'à ce que l'armement parte et qu'un contrat « Card ne nomme pas Git » le tienne.
- Son fichier pur (`model.py`) sous le contrat de pureté ; son adaptateur (`service.py`) dans `ADAPTERS`.
- Ses noms et ses verbes comptés dans `INTERFACE` ; ses fichiers sur leur ligne de la carte d'`AGENTS.md`.
- Les tests de Card qui couvrent les dossiers, le diff, la mesure et les liens passent tels quels : l'extraction ne change aucun
  comportement.

## Ce qui reste ouvert

- **Ce que la carte dit à son handler de ses dossiers** (`model.workplaces_brief`) reste à Card : c'est une carte qui parle à son
  handler ; le chantier lui donne les chemins.
- **L'environnement du produit.** La forme de ce que le chantier donnera au travail pour qu'une carte ait ses ports et sa base à elle
  (un numéro réservé tant que la carte vit ?), à trancher quand un produit en aura besoin.

## Options écartées

- **Laisser tout cela dans Card.** C'est la raison pour laquelle Card nomme Git et demande ses dépôts à Board ; et l'isolation, le
  point dont dépend tout le travail en parallèle, resterait sans endroit à elle.
- **Le donner au module Git.** Git dit ce que dit git ; il ne sait pas qu'un owner a un dossier, ni ce qu'est une mesure.
- **En faire une brique.** Le Directeur ne s'adresse pas à un chantier : il regarde une carte. Pas de commande ni de page à lui.
