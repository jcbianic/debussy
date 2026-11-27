# ADR 0051 — Le board de poste : un modèle du core, que le fichier d'un board prend par son nom

**Statut** : proposé (2026-11-11), en attente de la confirmation du Directeur. Vient de la carte 30 : un poste (ADR 0042, D3) donne des
affectations à ses agents, mais on ne peut ni lui adresser une demande ni suivre ce qu'il a à faire. Cette décision pose le modèle et
les deux clés de grammaire qu'il demande ; l'écriture des fichiers, le réveil du poste et la console sont les tranches suivantes de la
carte.
**Amendé par l'ADR 0101 (2026-11-27), D9** : une instance qui a un board self n'a plus de boards de poste : le core n'en écrit aucun, n'en réécrit aucun, laisse supprimer ceux qui restent, et les requêtes de ses postes sont les cartes du board self. Le modèle reste pour les instances sans board self.
**Amendé par l'ADR 0076 (2026-11-19), D5** : le board de poste dit `for` (à qui il est) ; plus de préfixe `poste-` réservé ni d'id composé, son id est émis.

## Les décisions

**D1. Un board de poste est un board ordinaire dont la définition est celle du core.** Son fichier (`boards/<id>.toml`, ADR 0017) ne dit que
`model = "poste"` et un nom ; `grammar.parse` en lit la définition dans `board/poste.py`, la même pour tous les postes. Rien n'est copié
dans le dépôt de l'instance : une évolution du modèle (un état de plus) arrive par le code et se lit au prochain `_parsed`, sans réécrire un
fichier ni écrire une ligne `defined` au journal. Elle garde lisibles les cartes existantes : des états s'ajoutent, aucun ne se retire ni se
renomme sans migration.

**D2. Ce que le fichier garde, ce qui est du modèle.** Le fichier garde son allure : `name` (obligatoire), `description`, `icon`, `color`.
Tout le reste est le modèle (`repository`, `master`, `[[states]]`, `[[types]]`, `[[columns]]`, `[activity]`, `[agents.*]`,
`[[routines]]`, `[watch]`) : un fichier qui le dit est invalide, et dit quelle clé (« ce board prend le modèle poste : … est celle du
modèle »). Un `model` inconnu est refusé avec les modèles connus ; `poste` est le seul. Les réglages de la machine (pause, capacité) ne sont
pas la définition : ils restent permis.

**D3. Quatre états, un type sans orchestrateur.** Le type `requete` n'a ni orchestrateur, ni artefact, ni décision : le titre est la demande,
le brief son détail, le journal le suivi. Les états : `cadrage` (naissance ; vient de `en-cours` ou `sans-suite`), `en-cours` (de `cadrage` ou
`fait`), `fait` (de `en-cours` ; fin `success`, replié), `sans-suite` (de `cadrage` ou `en-cours` ; fin `failure`, replié). L'avance se fait
d'un cran ; on revient d'un cran ; `fait` rouvre sur `en-cours` ; `sans-suite` rouvre sur `cadrage` ; jamais de `fait` à `sans-suite`. L'id d'un
état est écrit au journal des cartes : il ne se renomme pas. Le mot « demande » est pris (ADR 0044) : la carte est une **requête**.
Le board les groupe en **trois colonnes** (`[[columns]]` du modèle, ADR 0017) : `cadrage`, `en-cours`, et `termine`, qui tient `fait` et `sans-suite`. La
colonne est commune, les états restent deux, avec leurs deux issues : chaque carte dit toujours le sien.

**D4. `master = false`, une clé générale de la grammaire.** `[board] master = false` dit que le board n'a pas de Board Master ; la valeur est
`false` ou un poste, rien d'autre. `Definition.master` vaut alors `None`, `posts()` ne liste pas de Board Master, la vue du board dit
`master: null`, `board show` dit « no master », et `Boards.tell` et `Boards.ask_type` sont refusés (3, `NO_MASTER`). Le modèle de poste
l'emploie, et tout board peut le dire. Cela coûte au board qui le dit sa relève et ses conversations de master, et la réparation de son
fichier par `tell` tant que sa définition se lit (si elle cesse de se lire, la définition n'est plus connue : le chemin de réparation reste
ouvert). Cela règle aussi la récursion : le Board Master d'un board est ce qui lui donne un board de poste ; un board sans master, tel un
board de poste, n'en a pas.

**D5. Les ids des boards de poste sont ceux du core.** `poste-instance` pour l'Instance Master, `poste-master-<board>` pour le Board
Master d'un board : l'id est l'adresse de la requête. Le préfixe `poste-` est réservé au core.

## Ce qui n'est pas décidé ici

L'écriture du fichier de trois lignes par `Boards.sync`, la réservation du préfixe à la création d'un board, la vue qui dit le modèle ; le
réveil du poste par un message de Card, une fois par entrée dans `cadrage` ; qui peut adresser une requête (tout appelant, sans garde :
l'ADR 0047 n'est pas amendé) ; la console ; l'archivage du board d'un poste avec son poste. Ce sont les tranches suivantes de la carte 30.
