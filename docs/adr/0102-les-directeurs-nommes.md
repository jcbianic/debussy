# ADR 0102 — Les Directeurs nommés : un login signe chaque acte, une carte a son Directeur, une décision dit ce qu'elle a vu

**Statut** : proposé (2026-11-28), carte 222 de l'instance medicis, « MDir T2 : des Directeurs nommés ». L'ADR 0018 garde son
amendement pour T3 (plusieurs logins, réseau local) ; l'ADR 0027 voit son login se scinder en identifiant et nom. Amendé par la carte 348 (ce que le glossaire ne dit plus).

## Le problème

Debussy ne connaît qu'un Directeur anonyme : le journal écrit « Directeur » sans dire lequel, « À vous » compte toutes les cartes pour
tout le monde, et deux décisions sur la même porte passent toutes les deux, même si la seconde a été prise sans voir la première.

## Les décisions

**D1. Un Directeur nommé est un appelant `Caller("director", login)`, de clé `director:<login>`.** `director(login)` le fait (le login
tient dans `[a-z][a-z0-9-]{0,31}`, sinon `ValueError`) ; `DIRECTOR` (`ref=''`) reste l'anonyme : la porte ouverte par la clé, un test de
passerelle, les lignes d'avant T2. `shown` montre un Directeur nommé par son login. *(Amendé par l'audit UX, point 109 : par son nom.)*

**D2. On reconnaît un Directeur par `is_director(...)`, jamais par une égalité.** Une égalité avec `DIRECTOR` ou `"director"` reste vraie
pour l'anonyme et devient fausse sans bruit pour un nommé. `is_director` accepte un `Party` et une clé (`director`, `director:<login>`).
`test_the_director_is_compared_only_through_its_predicate` lit l'AST du domaine, du CLI et de la passerelle ; la règle ESLint
`debussy/director-predicate` tient la console (`isDirectorKey`). Une comparaison écrite autrement (`.startswith("director")`, un `in`
construit ailleurs) leur échappe : la revue la tient.

**D3. Le journal.** `actor_of("director:alice")` rend `director("alice")`. Le filtre « Directeur » (`actor=director`, le bouton de la
console) prend tous les Directeurs, signés ou non ; `director:alice` ne prend que les lignes d'alice. Les lignes anciennes gardent `''`
et s'affichent « Directeur » (ADR 0062).

**D4. Le Directeur d'une carte** (`cards.director`, le login, `''` pour une carte partagée), jamais *owner*, mot de Session. Il naît
avec la carte : une sous-carte prend celui de sa mère ; sinon un Directeur nommé donne son login ; une session donne celui de sa carte,
ou `''` si elle n'en a pas ; une carte de routine naît `''` quel que soit celui qui la lance, comme celles du moteur et de l'anonyme. « À vous » compte une carte pour X si `director ∈ {X, ''}` ;
l'anonyme, une session et le moteur voient tout. (Construit au ticket b.)

**D5. `seen` et STALE.** Une décision porte `seen`, la dernière place lue du journal de la carte, obligatoire. Le contrôle appartient à
Card, sous la transaction existante, **avant** `allow` du board : si une ligne qui change la porte est passée depuis `seen`, le refus est
`STALE` (409, 3 en CLI). Changent la porte : `decision`, `state`, `artifact` (sauf un dépôt libre `free:<mot>`, carte 340), `demand`, `reply` et toute ligne **du Directeur** qui nomme celle à
laquelle elle répond (`to`) ; liste fermée : la réponse d'un handler à une ligne ne la change pas. `progress`, `comment`, un message ou
une `question` ne la changent pas non plus. `seen` au-delà de la dernière place du journal est `INVALID` (`SEEN`). La console reprend
`seen` sur la carte relue après un acte de sa page (`catchUp`) : une ligne d'un pair arrivée pendant l'acte est donc tenue pour vue, un
trou étroit que l'on accepte. (Construit au ticket c.)

**D6. Le login se scinde en identifiant et nom** (ADR 0027). Le fichier devient `{login, name, password}` ; un fichier d'avant T2 se lit
avec `login=''` et ouvre toujours la porte par son nom ; le nom d'un tel fichier est gardé quand le login est repris sans `--name`. Le cookie devient `<fin>.<login>.<signature>` : un cookie d'avant T2 ne se lit
plus, le Directeur rouvre la porte une fois. (Construit au ticket a2.)

**D7. Les relations gardent une seule partie « Directeur »** en T2 : les expéditeurs `director:*` s'y replient par le prédicat. Une
partie par login viendra en T3.

## Ce que cela coûte

Il reste 104 défauts `caller: Caller = DIRECTOR` dans les services : un appel interne qui oublie l'appelant signe en anonyme. La garde de
la passerelle (a2) tient les bords, là où l'appelant entre ; le reste est accepté en T2.

## Ce que cet ADR ne décide pas

Plusieurs logins, l'exposition réseau, la ligne « N chez un pair », une partie de relations par login, le changement de Directeur d'une
carte après sa naissance (T3).

## Amendement du 2026-12-04 (carte 348) : ce que le glossaire ne dit plus

Le glossaire garde ce que le mot est ; le détail qu'il portait vit ici.

- **Masquer un board (carte 287).** Un Directeur nommé sort un board de *sa* barre latérale, et l'y remet : le ledger le garde sous son
  login, si bien que le choix le suit d'une machine à l'autre ; un board est montré par défaut. Ce n'est ni une **pause** (qui arrête le
  board pour tous) ni un droit : le board tourne comme avant et tout autre accès reste ouvert. Le Directeur anonyme est refusé (`NO_LOGIN`),
  faute d'un login pour le garder (`Boards.hide`, `board/service.py`).

## Amendement du 2026-12-23 (audit UX #1482, points 98, 102 et 109) : un Directeur se lit par son nom, et une vue dit pour qui elle compte

**D1, amendé.** `shown` montre un Directeur nommé par le nom qu'il s'est donné ; par son login quand l'instance ne le connaît pas.
Le nom n'est toujours pas dans le registre : `Directors.names()` le lit dans `directors.json` (un `stat`), le câblage le donne à
`Sessions`, et `Sessions.names(clés)` le rend à côté des noms des sessions, sous la clé `director:<login>`. Une brique au-dessus demande donc
les noms de tous les tiers d'une vue, sans trier les sessions. La clé reste le login : c'est elle qu'une commande et une adresse prennent.

**D4, précisé.** Une vue de carte dit si elle compte pour qui la lit : `for_reader` sur `PlacedCard`, `CardDetail` et `WaitingCard`,
calculé par `counts_for`. La console n'habille en « à vous » qu'une carte où il est vrai, et dit sinon qui elle attend (`director_name`).
