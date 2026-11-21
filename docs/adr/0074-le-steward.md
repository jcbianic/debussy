# ADR 0074 — Le steward : le nom des quatre postes « Master », et le sort des ids des boards de poste

**Statut** : proposé (2026-11-19), carte 43 de l'instance medicis, tranche T2.1. Les mots du Directeur : « Steward pour les quatre postes
(Instance, Board, Stage, Task), une seule clé `steward` à chaque portée ». Applique la politique de renommage de l'ADR 0073 (D2). Amende
l'ADR 0040 (le stage master), l'ADR 0042 (le type de poste, `[instance] master`), l'ADR 0046 (le task master), l'ADR 0038 (`[priority]
functions`) et l'ADR 0051 (le nom du board de poste). Les ADR passés restent tels quels : ils disent « master », et c'était le mot de
leur temps.
**Amendé par l'ADR 0076 (2026-11-19), D4** : un id de board de poste est émis comme les autres, et `for` dit à qui il est ; les ids `poste-master-<board>` ne sont plus gardés que le temps de la transition, lus par `poste.master_of` seul.

## Le contexte

Quatre postes veillent sur une portée : l'instance, un board, un état, le guet d'un board. Ils s'appelaient « Master » : Instance Master,
Board Master, Stage Master, Task Master. Le mot dit un maître là où il s'agit d'un poste qui veille et rend compte : il ne commande aucun
agent, il tient une portée. L'ADR 0073 a donné au poste de la carte son mot, `handler`, et une politique de renommage ; il reste à
nommer les quatre autres, une fois, d'un seul mot.

## Les décisions

**D1. Le mot est « steward », pour les quatre postes.** Les types de poste s'appellent `instance-steward`, `board-steward`,
`stage-steward` et `task-steward` ; les libellés, « Instance Steward », « Board Steward », « Stage Steward », « Task Steward ». En
français dans les textes : « le steward du board », « le steward de l'état ». Le glossaire met « Master » en _Avoid_ à chacun.

**D2. Une seule clé, `steward`, à chaque portée.** `[instance] steward`, `[board] steward` (et `steward = false` : le board n'en a pas),
`[[states]] steward` avec `steward_after`, `[watch] steward`. Les anciennes clés, `master` et `master_after`, sont lues une version
comme les nouvelles et signalées ; les deux formes à la fois sont refusées (`invalid` pour un board, `BAD_INSTANCE` pour
`debussy.toml`), avec un `why` qui dit de garder `steward`. Le `master` au niveau racine d'un board (ADR 0032) reste refusé, et le
message dit maintenant `steward`.

**D3. `[priority] functions` devient `posts`.** Le mot dit de quoi la liste est faite, et se lit à côté de `boards` et de `states`.
`functions` est lue comme `posts`, et les mots anciens (`board-master`, `stage-master`, `task-master`, `instance-master`, et
`orchestrator` de l'ADR 0073) comme ceux qui les remplacent. Chaque forme ancienne ajoute un `Former` à la définition de l'instance : la
clé (`priority.functions` → `posts`), et chaque mot, à sa place (`priority.functions[1]` → `board-steward`). Cela précise l'ADR 0073 D6,
qui ne donnait qu'une place pour toute la clé. Une liste qui porte un mot et celui qui le remplace est refusée.

**D4. Les ids des boards de poste, `poste-master-<board>`, sont gardés.** Un id de board ne change pas : il nomme le fichier, le
propriétaire `board:<id>` et toutes les lignes du ledger du board. Le renommer, c'est re-clefer chaque table d'un board et renommer les
fichiers de l'instance dans le même redémarrage, sans transition. L'id reste donc une clé stockée : le code le compose par une
constante nommée, et c'est la seule exception de la garde contre l'ancien mot (ticket T2.7). Seul ce qu'on lit change : le libellé du
board, « Requêtes du Board Steward de … » (« Requêtes de l'Instance Steward » pour celui de l'instance). Un fichier de poste que
l'instance a déjà écrit garde son nom : le core n'écrit un board de poste que s'il manque.

**D5. La transition tient entre deux nightlies.** La première nightly lit les anciennes formes et les signale ; la suivante les refuse.
`Former` ne sert qu'à signaler : le refus est un ticket à part (R1), qui retire alors ce que `Former` ne garde plus. Aucun alias d'API
(ADR 0073, D2) : les routes et les champs des vues se renomment avec leur seul client, la console, dans leur tranche.

**D6. Les valeurs stockées que le core compose sont migrées, pas le journal.** Les rôles des quatre templates (`board-master`…) et les
noms composés (`master-<board>`, `instance-master`) passent aux mots nouveaux par un `UPDATE` du moteur, à la tranche suivante ; les
lignes du journal ne se réécrivent pas, l'histoire garde l'ancien mot. Cette tranche ne renomme que les clés, les mots des types de
poste et leurs libellés : les rôles, les noms et les attributs Python (`Definition.master`…) suivent avec le moteur.

## Les conséquences

- Un board ou un `debussy.toml` qui écrit encore `master`, `master_after`, `[priority] functions` ou un mot `*-master` se lit pendant
  la transition, et `debussy board check`, `board show`, `debussy instance show` et le prompt du Board Steward (qui réécrit chaque
  place) le disent, exit 0.
- Le mot d'un type de poste, que les vues servent (`function`), change de valeur (`board-steward`…) : la console n'en compare aucun.
- Les fichiers que Debussy livre (`docs/examples/*.toml`, le board `meta`, le modèle du board de poste) disent `steward` et aucune
  ancienne forme ; un test le tient.
- Le modèle du board de poste dit `steward = false` ; un fichier qui prend le modèle ne dit que son aspect (ADR 0051) : il n'a aucune
  ancienne forme à réécrire, seulement son nom, à sa convenance.
