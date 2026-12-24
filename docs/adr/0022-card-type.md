# ADR 0022 — Le type de carte : ce qu'une carte porte et ce qui s'inscrit à son journal, déclarés par son board

**Statut** : accepté (2026-11-09, le Directeur : « le type de carte se déclare dans le board » ; il porte « journal, artefacts,
décisions » ; une ligne de journal n'ouvre « pas encore » de condition). Amende l'ADR 0021 (où se déclarent artefacts, décisions et
orchestrateur) et répond en partie au ticket #165 (les genres de ligne du journal).

## Le contexte

Depuis l'ADR 0021, un board déclare ses types d'artefact, ses décisions et l'orchestrateur de ses cartes, communs à toutes ses
cartes. Le journal d'une carte n'a que les genres de ligne que le core écrit lui-même (création, état, archivage, dépôt, décision) :
l'orchestrateur n'a nulle part où écrire une phase, un blocage, une question au Directeur. Et chaque verbe de la carte écrit sa propre
ligne, sans interface d'écriture commune. Le Directeur propose une interface claire pour écrire au journal, où **le type de carte**
dit ce qui peut s'y inscrire et comment ; l'ADR 0017 (A5) annonçait déjà les types de carte.

## Les décisions

**D1. Un board déclare ses types de carte.** `[[types]]` dans `boards/<id>.toml` : un id (un mot), un libellé, et ce qu'une carte
de ce type porte. Un board en déclare un ou plusieurs ; une carte en a un, fixé à sa création (par défaut, le premier du board). Un
board qui n'en déclare aucun a un type implicite, `card` (« Carte »), qui ne porte rien : ses cartes avancent à la main, sans
artefact, ni décision, ni orchestrateur. Une carte hors de tout board n'a pas de type.

**D2. Le type porte ce qu'une carte porte** : ses types d'artefact (`[[types.artifacts]]`), ses décisions (`[[types.decisions]]`),
les genres de ligne de son journal (`[[types.journal]]`) et son orchestrateur (`[types.orchestrator]`). Le board garde ce qui est à
lui : ses états, d'où l'on entre dans chacun, ce qu'il faut pour y entrer (`when`), ses colonnes, son dépôt, son master. Les clés
`[[artifacts]]`, `[[decisions]]` et `[orchestrator]` au niveau du board (ADR 0021) sont refusées, avec la place où les écrire.
Un type d'artefact peut se déclarer `optional = true` : voir l'amendement de l'ADR 0021.

    [[types]]
    id = "idea"
    label = "Idée"

    [[types.artifacts]]
    id = "demo"
    label = "La démo"

    [[types.decisions]]
    id = "validation"
    on = ["demo"]
    options = [{ id = "ok", label = "Validé", green = true }, { id = "fix", label = "Corriger", note = true }]

    [[types.journal]]
    id = "question"
    label = "Question au Directeur"
    by = "session"

    [types.orchestrator]
    instructions = "…"

**D3. Une condition ne concerne que les cartes dont le type déclare ce qu'elle lit.** `when = { decision = "validation" }` est
vérifié au chargement : au moins un type du board déclare la décision. Pour une carte dont le type ne la déclare pas, la condition ne
la concerne pas et tient : deux types d'un même board peuvent passer par les mêmes états avec des portes différentes (une idée
validée par le Directeur, une correction de bug sans démo).

**D4. Le journal a une seule interface d'écriture.** Le core fixe ses propres genres (`created`, `state`, `archived`, `unarchived`,
`artifact`, `decision`), que ses verbes écrivent. Le type déclare les autres : un id (un mot qui n'est pas un genre du core), un
libellé, et qui l'écrit (`by` : `director`, `session`, ou rien pour l'un et l'autre). `Cards.write(carte, genre, texte, appelant)`
(`debussy card write`, `POST /cards/{id}/journal`) inscrit une ligne d'un genre que le type de la carte déclare, à un auteur qu'il
permet ; un genre que le type ne déclare pas, ou un genre du core, est refusé. Le droit de `by` garde d'une erreur, pas d'un
adversaire (ADR 0018). Une ligne écrite par un autre que l'orchestrateur de la carte lui est dite, comme une décision (ADR 0021, D7) :
la réponse du Directeur à une question le réveille.

**D5. Une ligne déclarée n'ouvre pas de condition, pas encore.** Le journal libre est lu : par le Directeur, le master,
l'orchestrateur. Les portes restent les artefacts et les décisions ; `{ event = … }` reviendra quand un board en aura besoin.

**D6. La vue d'une carte dit son type**, et les genres que le Directeur peut écrire à son journal : la console propose ceux-là, sans
connaître la règle de `by`. Une ligne d'un genre déclaré porte son libellé, calculé par la brique.

## Ce qui change dans le registre

Une colonne `cards.type` (le type fixé à la création ; vide pour une carte d'avant, qui prend le premier type de son board).

## Options écartées

- **Une brique Journal à part** : elle n'aurait qu'un utilisateur, la carte, et le journal est la vérité de la carte (le glossaire).
  Une interface d'écriture unique dans la brique Carte donne la clarté voulue sans une brique de plus.
- **Le type dans un fichier à lui** (`card-types/<id>.toml`), partagé entre boards : écarté par le Directeur ; il reviendra si deux
  boards veulent le même type.
- **Garder artefacts, décisions et orchestrateur au niveau du board, à côté des types** : deux endroits pour la même chose.
- **Une condition sur le journal dès maintenant** : écartée par le Directeur (D5).

## Ce qui est livré

La grammaire et la brique (#233) ; puis `debussy card write` et `card create --type`, `POST /cards/{id}/journal`, et dans la console
le type d'une carte dans son en-tête, l'écriture au journal depuis son rail (les genres que le Directeur peut écrire), le choix du type
à la création quand le board en déclare plusieurs.

## Amendement (card 670) : une option dit qu'elle ferme la carte

Une option de décision peut se déclarer `closes = true` : à l'écran, ses conséquences disent « Ferme la carte et sa PR » au lieu de
« Renvoie au handler », et, sur une carte qu'une routine a armée, que l'issue reste ouverte et que la routine ne la reprend pas. La clé
ne fait que le dire : le moteur ne ferme rien, c'est le handler qui ferme la carte et la PR. Une option verte la refuse.
