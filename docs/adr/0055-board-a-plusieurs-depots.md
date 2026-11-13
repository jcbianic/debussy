# ADR 0055 — Un board a des dépôts : une liste `[[repositories]]`, un dépôt par défaut

**Statut** : proposé (2026-11-12), en attente de la confirmation du Directeur. Vient de la carte 69 : un produit en deux dépôts (l'app et
l'API, le code et la doc) oblige aujourd'hui à deux boards, donc deux jeux de colonnes, deux capacités, deux files d'attention, pour un
seul flux. Amende l'ADR 0017 (A6 : « un board a un dépôt et un clone ») et l'ADR 0024 (D7 : la lane et sa branche vivent dans le
dépôt du board). Cette ADR est livrée en tranches (cadrage de la carte 69) ; la première pose la forme du fichier et sa lecture. Le
numéro 0045, prévu par le plan, était déjà pris (le prototype) ; le suivant libre est 0055.

## Les décisions

**D1. Un board déclare ses dépôts dans une liste `[[repositories]]`, dont un seul est par défaut.** Chaque dépôt a un `id` (un mot,
unique dans le board), un `repository` (`owner/name`, distinct d'un dépôt à l'autre), un `role` d'une ligne (ce qu'on y trouve, pour
les agents) et `default = true` pour l'un d'eux, exactement. Le **dépôt par défaut** est celui que les cartes du board font avancer
d'abord, celui de ses lanes (D4) et celui qu'on entend quand on ne dit rien ; les autres sont ses **dépôts connectés**. Un board qui
ne déclare rien a pour dépôt par défaut le Product de l'instance, comme avant : il ne bouge pas.

**D2. L'ancienne forme, `[board] repository = "owner/name"`, se lit encore, et se dit « à migrer ».** Le registre garde le **texte** de
la définition de chaque board et le relit au démarrage : un lecteur qui refuserait d'un coup l'ancienne clé rendrait illisible tout
board qui la porte. Elle est donc lue comme un seul `[[repositories]]` à `default = true`, d'id dérivé du nom du dépôt (ramené à un
mot), et la définition dit `legacy_repository`. Les deux formes dans un même fichier sont refusées. Le core n'écrit jamais les
fichiers de l'instance : `board check`, `board show`, la console et le brief du Board Master donnent le texte à écrire, une session ou le
Directeur le réécrit. La coupure (l'ancienne forme refusée) est une tranche à part, à lancer quand les dépôts d'instance sont passés.

**D3. Le core ne coordonne pas les dépôts entre eux.** Ni ordre de fusion, ni PR liées : l'orchestrateur le fait et le dit au journal
(ADR 0021). Une carte n'est liée à aucun dépôt dans le registre : elle touche ceux où existe sa branche `card-<n>`.

**D4. Les lanes restent à un seul dépôt, le dépôt par défaut, pour l'instant.** Une lane à plusieurs dépôts est une suite voulue. Rien
ici ne la ferme : la brique Lane ne lit aucun dépôt, la définition n'expose que `default_repository`, et les ids de dépôt sont stables.

**D5. Un clone par dépôt ; le chemin désigné se garde par dépôt, et le dépôt par défaut est la clé `''`.** Le dépôt par défaut garde le
dossier `<runtime>/clones/<board>` : les clones existants ne bougent pas. Un dépôt connecté est à `<runtime>/clones/<board>+<id>` (le `+`
n'est ni dans un id de board ni dans un id de dépôt). Le chemin désigné (propre à la machine : ADR 0017, A6) vit dans
`board_repository_clones (board, repository, path)`, où `repository` vaut `''` pour le dépôt par défaut : c'est un rôle, pas un nom, si
bien que le Directeur peut renommer ou changer le dépôt par défaut sans perdre le chemin désigné. `board_clones` reste, plus lue ni
écrite : ses lignes sont reprises à `''` par la migration (`INSERT OR IGNORE`). `Boards.workdir` reste le clone du dépôt par défaut.

**D6. La garde de l'origine ne vaut que pour un dossier fait par Debussy, et seulement quand on clone.** Si le dépôt par défaut du
board change, `<runtime>/clones/<board>` contient le clone de l'ancien : `Boards.clone` compare le `owner/name` de son `origin` (https ou
ssh, `.git` facultatif, sans la casse) à celui du fichier, et refuse (`CLONE`, avec le chemin) au lieu de s'en servir en silence. Ni `get`
ni `workdir`, que la console sonde, ne lisent `git` ; ni un chemin désigné, dont le clone est celui d'un humain (origine ssh, fork). Une
origine qui n'est pas une adresse GitHub lisible est acceptée.

**D7. Un groupe d'issues nomme son dépôt ; on ne lit pas d'issues hors d'un groupe.** `board_issue_groups.repository` vaut `''` pour le dépôt par
défaut (comme D5 : un rôle), sinon l'id d'un dépôt du board. `Boards.issues` lit le dépôt du groupe ; `board group --repository` refuse un id qui
n'est pas un dépôt du board (`invalid`), et un groupe dont le dépôt a quitté le fichier est refusé à la lecture (`refused`, code `REPOSITORY` : la demande est bien formée, c'est le fichier qui a changé). Les groupes déjà là
prennent `''` : même lecture qu'avant, rien n'est réécrit. Un dépôt connecté qui change d'id perd ses groupes (clé = id), comme son chemin désigné. Un groupe posé sans dépôt (`''`) suit le dépôt
par défaut : si le fichier déplace `default = true` d'un dépôt à un autre, il lit le nouveau défaut, et un groupe posé sur l'id du nouveau défaut lit la même
chose : la vue ne les distingue plus.

**D8. L'orchestrateur d'une carte est dit les dépôts et leurs chemins ; une carte touche les dépôts où sa branche `card-<n>` existe.** Un board à
plusieurs dépôts ajoute à son brief la liste des dépôts (id, `owner/name`, rôle, par défaut ou non, chemin du clone, présent ou non, et
`debussy board clone --id B --repository R` s'il manque) et la consigne : sa branche `card-<n>` et son worktree sont dans le clone du dépôt concerné ;
une carte qui touche deux dépôts a une branche dans chacun. Un board à un dépôt : le brief est inchangé, octet pour octet. Le core ne lie pas la carte
à un dépôt, ni les PR entre elles : l'ordre de fusion est à l'orchestrateur, qui le dit au journal (ADR 0021). `Cards.diff` lit la branche dans
le clone du dépôt par défaut (le dépôt de l'instance tant qu'il n'a pas de clone, comme avant) puis dans chaque clone présent d'un dépôt connecté, dont
les fichiers sont nommés `<id>/<chemin>` ; un dépôt connecté sans clone n'est pas remplacé par celui de l'instance. La brique Lane ne lit aucun dépôt
(D4) : `test_the_lane_reads_no_repository_so_that_a_lane_on_several_stays_open` le tient.

## Retour arrière

Un cœur plus ancien refuse un ledger plus récent que son code (`kernel/sqlite.py`) : il ne tourne pas sur la base migrée. Rien dans le
code ne copie le ledger. **Avant le premier `debussy start` du cœur qui porte les migrations 54 et 55 (`board_repository_clones`, puis `board_issue_groups.repository`), copier `runtime/debussy.sqlite`**
(`cp runtime/debussy.sqlite runtime/debussy.sqlite.avant-0055`) ; revenir à l'ancien cœur, c'est rétablir cette copie. Chaque migration est
transactionnelle : un échec laisse la base à la version d'avant. Les fichiers de board se rétablissent par `git revert` (l'ancienne
forme, `[board] repository`, reste lisible).
