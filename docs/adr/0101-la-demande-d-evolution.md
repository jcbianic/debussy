# ADR 0101 — La demande d'évolution : une carte du board self, créée par un seul verbe

**Statut** : proposé (2026-11-27), carte 206 de l'instance medicis, « toute demande d'évolution passe par une carte du board self ».
Amende l'ADR 0042 (D8 : l'apprentissage est une demande), l'ADR 0029 (la provenance d'une carte) et l'ADR 0051 (le board self prend les
requêtes des postes : décidé ici, construit au ticket T5 de la carte).

## Le problème

Une demande d'évolution (sur un agent, un board, un type…) finissait de trois façons : une carte du board self, une requête sur un board de
poste (ADR 0051), ou, le plus souvent, une conversation sans carte. Le Directeur ne savait plus ce qu'il avait demandé, où, ni où cela en
était. Seul « Apprendre » (ADR 0042, D8) passait par une carte du board self, par un verbe qui lui était propre.

## Les décisions

**D1. Une demande d'évolution est une carte du board self.** `Cards.request(NewRequest(text, files, asked_from), caller) -> Requested`
crée la carte sur `Boards.own()`, au type d'accueil du board (son premier type). Son titre est provisoire, tiré du texte (comme `create`
sans titre) ; le texte devient son brief, avec ses pièces jointes ; son handler démarre. `Requested` porte la carte et la session de son
handler, vide quand la capacité du board la retient (le handler part dès qu'une place se libère). La conversation menée dans la carte est
celle de la carte : elle entre dans sa timeline et son coût.

**D2. Le verbe est ouvert à tout appelant.** Le Directeur ou une session : créer une carte est libre (ADR 0047, D4). Un agent qui voit
passer une évolution peut ouvrir la carte lui-même.

**D3. La provenance est une clé, gardée sur la carte.** `asked_from` vaut `board:<id>`, `agent:<id>`, `card:<n>` ou `instance`. Elle est
écrite dans la colonne `cards.asked_from` (migration 106, `card.SCHEMA_V23`, un index partiel) et dans le `data` de la ligne `created` du
journal. Sa forme est vérifiée par une fonction pure de `card/model.py` (`asked_from`), son existence par la brique qui connaît le lieu :
Card pour une carte, `Boards` pour un board, `Assignments.known` pour un agent. Card ne nomme aucune autre brique pour cela : aucune
nouvelle dépendance. Refus : `ORIGIN` (forme invalide : INVALID ; lieu inconnu : NOT_FOUND), `NO_SELF_BOARD`, `TEXT`.

**D4. On lit la provenance par son nom, et on liste par provenance.** `CardView.asked_from` et `asked_from_name` (le nom à lire, la clé
quand le lieu a disparu). `Cards.list(asked_from=…, open=…)` : `open` veut dire « ni archivée, ni à un état de fin de son board », la règle
dont `learn` se sert déjà pour « un apprentissage est ouvert ».

**D5. « Apprendre » est une demande.** `Cards.learn` garde sa signature et ses refus (`DIRECTOR`, `LEARNING`, `NO_SELF_BOARD`) et partage
le refus `NO_SELF_BOARD` avec `request`. La carte d'apprentissage est demandée depuis son agent (`asked_from = agent:<id>`) ; la
migration remplit la provenance des cartes d'apprentissage existantes. `cards.learns` reste ce qui trouve l'apprentissage d'un agent.

**D6. Les bords sont minces.** Une route `POST /cards/requests` (201, `Requested`) et la commande `debussy card request "…" --from <origine>`
(par défaut `instance`) ; `GET /cards` et `card list` filtrent par `asked_from` et `open`.

**D7. Le filet est une donnée du core, la consigne est celle de l'instance** (ADR 0017, A12). Le core ne dit pas à un agent quoi faire de
ses évolutions. Il lui donne l'id du board self et la clé d'où il demande : le brief du Board Steward (`board:<id>`), celui d'un handler
(`card:<n>`) et celui de l'Instance Steward (`instance`) portent une ligne « le board de l'instance », quand il existe. Une discussion
sur un agent dit de demander l'évolution par `card request --from agent:<id>`. Ce que les agents en font est écrit dans leurs
instructions, par l'instance.

**D8. Les instances sans board self ne changent pas.** Le verbe est refusé (`NO_SELF_BOARD`), aucun brief ne nomme de board self et les
requêtes de poste de l'ADR 0051 y restent.

**D9. Le board self prend les requêtes des postes** (décidé ici, construit en T5). Une instance qui a un board self n'a plus de boards de
poste : leurs requêtes vont au board self. Le modèle de poste reste dans le core pour les instances sans board self.
Construit (T5) : `Boards.sync` n'écrit aucun fichier de poste tant que `own()` existe et n'en refait aucun ; `Boards.delete` ne refuse plus `POSTE` ;
`posts()`, `_requests_of` et `Upkeep._requests` renvoient `own()` ; le brief d'un Board Steward ne répète pas la ligne des requêtes quand elle nomme
le board self. La recopie des requêtes ouvertes et le retrait des boards existants sont l'affaire de l'instance (opération), pas du core.

## Amendement (carte 669) : une demande porte les dernières cartes d'un board

- **D1.** `NewRequest.last` (0 : demande libre ; 1 à 100) fait relire les N dernières cartes terminées du board d'où l'on demande, réussies
  ou non, archivées après leur fin comprises, rangées par la date où elles sont entrées dans leur état de fin. Le brief porte le texte
  du Directeur, facultatif dans ce cas, puis le board et son fichier, puis une ligne par carte : type, issue, durée, coût. Refus : `ORIGIN`
  (INVALID : l'origine n'est pas un board), `NOTHING` (REFUSED : aucune carte terminée).
- **D6.** Même verbe, même route : `debussy card request --from board:<id> --last 10`.

## Ce qui n'est pas décidé ici

- GitHub : aucune issue n'est surveillée (une suite possible).
- Les éditions directes d'un agent (instructions, persona, skills) ne créent pas de carte : ce sont des actions déjà tracées par leur commit.
- La classification automatique des messages, la reprise des conversations passées, le contexte d'origine recopié dans la carte.
