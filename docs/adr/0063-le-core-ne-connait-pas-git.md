# ADR 0063 — Le core ne connaît pas Git : ce qu'un agent peut faire, il le fait ; le reste, un module Git

**D3 amendée par l'ADR 0116 (D4)** : `committed` quitte le `wire` d'Agent et devient une méthode de `Draft` (`InPlace`, `Worktree`),
qui dit depuis le point UX 62 si le fichier est publié : `published` (`git.published`).

**Statut** : accepté (2026-11-14), le Directeur l'ayant demandé « au centre et haut » : le principe ouvre `AGENTS.md`. Vient d'une discussion sur la revue du diff d'une carte
(« la carte n'a pas à connaître la notion de diff ») qui a remonté jusqu'à Git lui-même : « si on peut s'en passer, il faut s'en
passer » ; « un module Git pour vraiment ce qu'on n'arrive pas à déléguer à l'agent ». Inventaire et reliquat : issue #604.
**Amende** l'ADR 0056 (le clone n'est plus fait par Debussy), l'ADR 0033 (la version d'une capture est un commit déclaré), l'ADR 0015
(`instance init` n'initialise plus de dépôt ; le Product n'est plus vérifié). Amendé par la carte 348 (ce que le glossaire ne dit plus).

## Le contexte

Le core lançait `git` ou `gh` à onze endroits, dans cinq briques ou modules. La plupart faisaient le travail d'un agent qui avait
filtré dans le moteur, l'erreur de la V3 et de la V4 :

| Où | Ce que ça faisait |
|---|---|
| `instance/product.py` | « le Product répond-il ? » : `git ls-remote` à chaque ouverture de la page Instance |
| `instance/scaffold.py` | `git init` d'une nouvelle instance |
| `session/workspace.py` | le dépôt, la branche et le worktree du dossier d'une session, pour son rail |
| `board/clones.py` | `git clone` des dépôts d'un board, lecture de l'`origin` d'un clone |
| `card/git.py` | la tête de la branche d'une carte, pour dater une capture ; le diff de la branche |
| `board/github.py` | les issues d'un groupe (armer une carte), l'état d'une PR (un lien) |
| `instance/update.py`, `cli/checkout.py` | les versions de Debussy : tags publiés, commits du checkout, `git pull` ; la racine de l'arbre de `debussy test` |

## Les décisions

**D1. Le core ne lance `git` et `gh` que dans le module Git.** `debussy.git`, un module à côté de Session (il ne nomme aucune brique et
n'a pas de table, comme Artefact), est le seul endroit du domaine, de la CLI et de la passerelle qui nomme la commande `git`, la
commande `gh` ou le `.git` d'un arbre. `test_the_core_runs_git_only_in_its_module` le tient (et sa garde se prouve).

**D2. Ce qu'un agent peut faire, il le fait ; le core le supprime.**

- **Le Product répond-il ?** Supprimé : l'agent qui clone le dépôt le découvre, et l'agent de l'instance a déjà la consigne de le
  vérifier. Partent `Keeper.product`, `GET /instance/product`, l'attention `unreachable` et la vérification de la console.
- **`git init` d'une nouvelle instance.** Supprimé : `instance init` écrit des fichiers ; faire du dossier un dépôt est à qui crée
  l'instance.
- **Le dossier d'une session lu par git.** Supprimé : la trace dit le dossier (`cwd`) ; le dépôt et la branche, l'agent les dit.
- **Le clone d'un board.** Supprimé : `Boards.clone`, `POST /boards/{id}/clone`, `debussy board clone` et « Cloner » partent. Le board
  dit toujours où est chaque clone (désigné, ou dans le runtime) et si son dossier est là ; l'agent y clone.
- **Le commit d'une capture.** Déclaré : le manifeste porte `commit` en tête, déclaré par qui dépose, jamais lu (ADR 0018). Deux
  dépôts au même commit sont une version ; sans `commit`, chaque dépôt est sa propre version (il n'est plus refusé).

**D3. Ce qui reste, et pourquoi, est dans le module Git.**

- **Armer une carte depuis une issue, et l'état d'une PR** (`Gh`, `github.py`) : une lecture de GitHub que le Directeur fait depuis la
  console, à la demande ; aucun agent n'est là pour la faire.
- **Le diff de la branche d'une carte** (`branch_diff`, `head`, `branch.py` ; `parse_diff`, `locate`, `patch.py`) : la console le
  lit en direct, et la revue (ADR 0053) vérifie chaque ligne commentée contre le diff d'à présent. Un dépôt du diff par l'agent serait
  périmé dès le commit suivant. Card garde son nom de branche (`card-<n>`, `model.branch`) ; le module ne connaît qu'un nom. *Amendé par l'ADR 0105 : le module ne connaît que les refs qu'on lui nomme (`Ref`) ; Card garde les noms : le défaut, ce qu'elle a déclaré, ce que dit la PR (`gh pr view` lit aussi `headRefName` et `baseRefName`, dans le même appel et le même cache).*
- **Les versions de Debussy** (`tags`, `run`, `PULL`, `repository.py`) : Debussy se met à jour lui-même ; ce n'est pas le travail
  d'un agent. L'instance ne fait plus que comparer des versions.
- **La racine de l'arbre de `debussy test`** (`root`) : un regard sur les dossiers, sans processus.
- **La mesure de l'arbre de `debussy test`** (`tree`) : le commit, l'état non commité, le diff contre la base et les lignes de chaque
  fichier suivi, lus par Debussy ; un chiffre déposé par un agent ne serait qu'une affirmation de sa part (ajouté par l'ADR 0072).
- **La position du dossier de l'instance** (`position`, et `refresh` sur le distant de la branche suivie) : le commit qui tourne, la
  branche suivie, les commits à tirer et non poussés, les fichiers suivis modifiés, lus par Debussy (ajouté par la carte 343). Savoir ce
  qui tourne revient à Debussy, comme sa propre version : aucun agent n'est là en continu, et un chiffre déposé par un agent ne serait
  qu'une affirmation (ADR 0072). La lecture ne change ni HEAD, ni une branche locale, ni l'arbre ; le `fetch` ne déplace que des refs
  distantes, sans élaguer, sous un verrou du dépôt qu'il partage avec le `push` de l'épingle.

*Amendement du 2026-12 (carte 331) : une troisième exception, les écritures de Debussy dans la définition de l'instance. Quand le
Directeur édite un board, un agent, la bibliothèque ou l'instance, aucun agent n'est là. Debussy écrit donc dans un brouillon, un
worktree du dépôt de l'instance (`<runtime>/draft`, branche `debussy/draft`), y commite chaque geste, puis le publie : il pousse la
branche, ouvre la PR, la fusionne en squash, et aligne la racine (ADR 0064, D5). Cela vaut sur le dépôt de l'instance seulement,
jamais sur le Product. Il ne rebase jamais : un brouillon en conflit est refusé (`CONFLICT`) et reste, sa résolution est un travail
d'agent. Tout passe par le module Git ; les deux gardes de D5 tiennent sans exception, et une troisième s'ajoute : les verbes de Git
qui écrivent n'ont qu'un appelant, le module de l'instance (`test_debussy_writes_git_in_the_instance_repository_alone`). Le commit
demandé à l'Instance Steward (carte 193) part avec T4.*

*Amendement du 2026-12-25 (carte 677) : chaque commit du brouillon dit qui a fait le geste, une ligne `Debussy-By: <type>[:<réf>]
<fichier>` par fichier, et la publication la garde : le corps du squash reprend les messages des gestes. Sans cela l'auteur est perdu,
tous les commits portant le nom du Directeur. La ligne se suffit, puisqu'un squash mêle les gestes ; elle est déclarée, jamais prouvée
(ADR 0018). La lecture : le module Git lit l'historique d'un fichier de la racine (`git.history`), que
`build.py` remet à Board ; Board ne nomme toujours pas Git.*

*Amendement du 2026-12-17 (carte 554) : une quatrième exception, le retrait des worktrees des cartes livrées. Depuis la vue Clone, le
Directeur retire en un geste les worktrees de son clone dont la carte est livrée, propres, sans opération en cours ni session vivante.
Aucun agent n'est là pour le faire. Debussy relit chaque worktree juste avant, le retire sans forcer (`git worktree remove`, jamais
`--force` : git garde le dernier mot et refuse un fichier modifié ou non suivi, un verrou, l'arbre principal), et ne touche ni à une branche
ni à un commit. Un seul verbe du module Git écrit dans le Product, `retire`, et il n'a qu'un appelant, `Worksites` : la garde des écritures
l'admet nommément (`RETIRERS`, `test_debussy_writes_git_in_the_instance_repository_alone`) et ne l'admet pour aucun autre verbe ni aucun autre
fichier. Les fichiers ignorés du worktree (dépendances, caches) partent avec le dossier : c'est la sémantique de git, et la confirmation le dit.*

**D4. Un module, pas une extension, pour l'instant.** Une extension demanderait des prises que le core n'a pas (un panneau dans la page
d'une carte, une remarque à adresse opaque). Le module rassemble ce qui reste ; s'il devait sortir du core, ce serait d'un bloc.

**D5. Le core ne dit aucune commande git, et deux gardes le tiennent, sans liste d'exceptions.** Le travail construit est celui des
agents, qui connaissent git et gh ; ce qu'un agent fait avec eux (cloner, faire sa branche et son worktree, commiter, pousser, ouvrir sa
PR, lire son issue) est dit dans son fichier, tiré d'un gabarit (ADR 0017 A12), jamais par le core. Les consignes qui restaient partent :
`board/prompts.py` dit « commite le fichier », sans commande ; `card/model.py` dit la branche `card-<n>` où Debussy lit le diff, sans
`git worktree`, et l'adresse d'une issue, sans `gh issue view` ; `instance/upkeep.py` ne dit plus comment vérifier le Product. Le gabarit
`card-orchestrator` dit, lui, que le code de la carte est à l'agent.

*Amendé par la carte 343 :* une seule commande est dite au Directeur : celle qui tire le dossier de l'instance. Le module Git la compose
(`Position.pull`) et la transmet comme une donnée ; la console la copie sans la composer, et aucune chaîne hors du module ne la nomme.
Les deux gardes restent sans exception.

*Amendé par la carte 652 :* quand le dossier de l'instance est seulement en retard, la console le tire elle-même. Elle demande `align`
(ADR 0064, D5), jamais la commande affichée. Celle-ci reste à copier, comme recours : divergence, autre branche, alignement refusé.

- `test_the_core_runs_git_only_in_its_module` : hors du module Git, ni le domaine, ni la CLI, ni la passerelle ne nomment `"git"`,
  `"gh"`, `".git"`, une commande shell `"git …"` ou une bibliothèque git ; la console ne lance aucun processus et n'importe aucune
  bibliothèque git.
- `test_the_core_tells_no_agent_a_git_command` : aucune chaîne du domaine, de la CLI ou de la passerelle (hors docstring) ne nomme une
  commande git ou gh, à un agent comme au Directeur ; ce que la CLI disait de la mise à jour d'une instance de dev nomme
  `debussy update apply`.

Une garde qui échoue est git qui revient : on retire la fuite, on n'ajoute pas d'exception.

## Amendement du 2026-12-04 (carte 348) : ce que le glossaire ne dit plus

Le glossaire garde ce que le mot est ; le détail qu'il portait vit ici.

- **Un dossier qui n'est pas un dépôt n'a pas de brouillon** (D3, carte 331). Quand le dossier de l'instance n'est le dépôt de personne, le
  brouillon (`<runtime>/draft`, branche `debussy/draft`) n'existe pas : la définition s'écrit sur place, et `NO_DRAFT` refuse ce qui en
  demanderait un (`instance/service.py`). Avec un dépôt, un geste fait un commit dans le brouillon et la racine n'a qu'un écrivain, `align`.
