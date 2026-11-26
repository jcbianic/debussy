# ADR 0071 — Sans hiérarchie : `reports_to` retirée, la délégation ouverte, bornée par la chaîne

**Statut** : proposé (2026-11-19) ; D4 remplacé par l'ADR 0091, carte 64 de l'instance medicis, en attente de la confirmation du Directeur ; D4, dernière phrase, amendée par la carte 194 (2026-11-26). Amende l'ADR 0042 (D7 :
les deux hiérarchies ; D10 : les vues de la page Organisation) et l'ADR 0067 (D1 : les clés du fichier de l'agent).

## Le problème

`reports_to` coûte cher : une clé à déclarer, des contrôles (la ligne cassée, hors ligne), un calcul de profondeur et deux vues de la
console (Arbre, Constellation). Pour un seul effet réel : autoriser la délégation (`agent delegate` ne passe que vers un subordonné
direct ou indirect). Dans medicis, la ligne ne décrit plus d'organisation : `architect` et `product-owner` « rendent compte » à
l'orchestrateur pour la seule raison qu'il doit pouvoir leur déléguer. C'est une liste d'autorisations déguisée en organigramme.

## Les décisions

**D1. `reports_to` est retirée.** La clé quitte le fichier de l'agent et rejoint `FORMER_KEYS` (`identity.py`) : un fichier qui l'écrit
encore ne se lit plus, et l'erreur dit de retirer la clé (le précédent de `function` et `template`, ADR 0067, D1). Le calcul de la ligne
(`Place`, `line`, `under`) et les refus `NO_LINE` et `OUT_OF_LINE` disparaissent avec elle.

**D2. La délégation est ouverte vers tout agent que l'instance déclare.** « Connu » se lit comme la règle des postes (ADR 0067, D2) :
`Assignments.declared()`, les fichiers de l'instance plus les templates du paquet. Deux refus seulement, de type refusé (code de sortie
3 comme avant) :
- `UNKNOWN_AGENT` : l'agent n'est pas déclaré ; le message liste les agents connus, pour repérer une faute de frappe ;
- `IN_CHAIN` : l'agent est déjà dans la chaîne des owners `assignment:<id>` qui mène à l'appelant, soi compris ; le message montre la
  chaîne (`card-orchestrator → architect`).

Ce n'est pas une frontière de sécurité : l'identité est déclarée, non prouvée (ADR 0018), et un agent qui peut lancer une commande peut
déjà nommer qui il veut. La règle protège d'une boucle, pas d'un abus. Les chaînes se terminent toujours : un agent n'apparaît qu'une
fois dans une chaîne, donc sa profondeur est bornée par le nombre d'agents. `RETIRE_DEPTH` (8), qui borne le suivi des délégations au
retrait d'un owner, ne change pas.

**D3. `department` reste une étiquette de regroupement**, sans tête ni profondeur. Le besoin d'un chef de département est déjà couvert :
tout agent se converse (ADR 0050), il suffit de nommer un `head-of-marketing` et de lui parler.

**D4. La console garde Postes · Départements · Liste.** *(Remplacé par l'ADR 0091, D1 : une seule vue, Agents.)* Départements devient plat : une colonne par département, « Sans département » en
dernier, les agents triés par nom affiché avec leurs chiffres (affectations, coût). Arbre et Constellation sont retirées, sans
remplaçant ; les anciennes adresses `?view=tree` et `?view=constellation` sont redirigées (vers Départements et Postes), qu'elles
viennent de l'URL ou de la vue mémorisée. La vue des délégations observées vit dans l'onglet Délégation de
l'agent, sous la forme d'un classement par partenaire (carte 194).

**D5. Migration : aucun état à migrer.** `fingerprint` et `changed` ne lisent que les clés qui font une version, et `learning._what` ne
lit le JSON gardé d'une affectation qu'avec `.get` : une affectation ancienne, dont l'agent gardé contient `reports_to`, reste lisible
(un test le garantit). Le piège est l'ordre : retirer les lignes `reports_to` des fichiers de l'instance avant la version qui porte la
délégation ouverte casse la délégation (`NO_LINE`) ; les garder après la version qui refuse la clé rend les fichiers illisibles. Les
lignes partent donc dans le commit qui monte la version épinglée, un acte du Directeur.

## Les options écartées

- **Une liste d'agents sur l'agent** (`delegates = [...]` dans son fichier) : la même liste d'autorisations sous un autre nom, à tenir à
  jour pour chaque agent ajouté.
- **Un chef de département** : voir D3.
- **Garder la clé pour l'affichage** : elle n'aurait plus aucun effet, et un champ sans effet dit autre chose que ce qui est.
- **Une borne dure** : `delegates` sur le *poste* (ce que le poste peut déléguer) viendra plus tard si le besoin se montre. Rien ne la
  ferme.

## Ce que ça change

`Assignments.delegate` (le contrôle d'agent connu et de chaîne, un `_chain` sous le verrou), `identity.py` (`FORMER_KEYS`, `LINE` ne garde
que `department`, `Agent.reports_to` disparaît), `model.py` (`Place`, `line`, `under`, `tree`, `departments` à plat), `views.py` et la
CLI (`agent list`, `agent show`), la fiche lue par `hr`, la passerelle, le rail de l'agent, la page Organisation, le glossaire et la
recherche `agents-identites-et-organisation.md` (une note en tête). Le schéma du registre et la version d'un agent ne bougent pas.
