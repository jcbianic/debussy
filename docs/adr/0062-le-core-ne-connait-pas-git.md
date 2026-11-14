# ADR 0062 — Le core ne connaît pas Git : ce qu'un agent peut faire, il le fait ; le reste, un module Git

**Statut** : proposé (2026-11-14), en attente de la confirmation du Directeur. Vient d'une discussion sur la revue du diff d'une carte
(« la carte n'a pas à connaître la notion de diff ») qui a remonté jusqu'à Git lui-même : « si on peut s'en passer, il faut s'en
passer » ; « un module Git pour vraiment ce qu'on n'arrive pas à déléguer à l'agent ». Inventaire et reliquat : issue #604.
**Amende** l'ADR 0056 (le clone n'est plus fait par Debussy), l'ADR 0033 (la version d'une capture est un commit déclaré), l'ADR 0015
(`instance init` n'initialise plus de dépôt ; le Product n'est plus vérifié).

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
  périmé dès le commit suivant. Card garde son nom de branche (`card-<n>`, `model.branch`) ; le module ne connaît qu'un nom.
- **Les versions de Debussy** (`tags`, `run`, `PULL`, `repository.py`) : Debussy se met à jour lui-même ; ce n'est pas le travail
  d'un agent. L'instance ne fait plus que comparer des versions.
- **La racine de l'arbre de `debussy test`** (`root`) : un regard sur les dossiers, sans processus.

**D4. Un module, pas une extension, pour l'instant.** Une extension demanderait des prises que le core n'a pas (un panneau dans la page
d'une carte, une remarque à adresse opaque). Le module rassemble ce qui reste ; s'il devait sortir du core, ce serait d'un bloc.

## Ce qui n'est pas fait ici

Le core **dit** encore des commandes git à ses agents, en texte : `board/prompts.py` (`git add && git commit` d'une définition
réparée), `card/model.py` (`git -C <clone> worktree add …`, la branche `card-<n>`), `instance/upkeep.py` (vérifier le Product). Ce
sont des consignes, que l'ADR 0017 A12 renvoie aux gabarits ; ce n'est pas un processus lancé, et la garde de D1 ne les voit pas.
Elles partent avec le travail sur `STILL_SAID`.
