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
