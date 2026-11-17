# ADR 0062 — Le journal est un module : une table pour les lignes de tout propriétaire, une seule suite de places

**Statut** : proposé (2026-11-14), à confirmer par le Directeur. Suite de l'extraction du module Artefact (ADR 0060) : la carte « un
journal générique », que l'ADR 0060 renvoyait à plus tard. **Amende** l'ADR 0024 (D10, sa première phrase) et l'option écartée de
l'ADR 0060 « un journal générique avec une table de propriétaires » ; **confirme** l'ADR 0021 D5 et l'ADR 0060 D3.

## Le contexte

Le Directeur veut continuer d'alléger Card, comme on l'a fait pour Artefact : ce qui n'est pas un mot de la carte n'a pas à vivre dans la
carte. Le journal en est un : Card le tient, mais le mécanisme (une table qu'on n'allonge que par la fin, des lignes signées, lues dans
leur ordre, à une portée) n'a rien de la carte. Ce qu'un audit du code a trouvé :

- **Le journal proprement dit** : la table `card_journal` (`card/store.py` : `SCHEMA_V1`, la colonne `data` en V3, la colonne `state` et
  son index en V6), les méthodes du store `write`, `journal`, `journals`, `progress`, `spoken`, `weighed` et `lines` (la lecture par
  page, à une portée : une carte, les cartes de son board par une jointure sur `cards`, un état, un auteur, `before` et `limit`), et la
  ligne `Entry` (`card/model.py`). Rien d'autre que le store de Card n'écrit cette table.
- **Deux frères de même forme** : `lane_journal` (`lane/store.py`) et `board_journal` (`board/store.py`), sans `data` ni `state`. Board lit
  déjà n'importe quel journal par le `Protocol` `Journaled` et `fold` (`board/model.py`) : une place, un genre, des données.
- **Les places** (`card_journal.id`, un `AUTOINCREMENT` global) sont ce sur quoi Board juge (ADR 0021 D5 : la fraîcheur d'une décision,
  le remplissage d'une demande) et ce que les références nomment : `artifacts.place` (ADR 0060 D3), les données `to` (ADR 0024 D13),
  `artifact` (une réponse, un retour) et `lines` (un élagage), les places de `Facts`. Elles ne doivent pas bouger.
- **« Une ligne du journal n'est jamais réécrite »** n'était tenu que par la revue.

L'ADR 0024 (D10) avait refusé « un outil journal au noyau, qui apprendrait `artifact` et `decision`, des mots du board ». L'ADR 0060
avait écarté « un journal générique avec une table de propriétaires … il renumérote les trois journaux et rouvre l'ADR 0024 D10 ;
Artefact n'en a pas besoin. Une carte à part, s'il revient ». Il revient : c'est cette carte. Elle tient les deux refus par ce qu'ils
craignaient — un journal qui apprend les mots des briques, et la renumérotation — et non par leur lettre.

## Les décisions

**D1. Le journal est un module du domaine, au plus bas.** `core/domain/debussy/journal/`, à côté d'Artefact, de Session, de Host et de
Queue : il importe le noyau seul et ne nomme aucune brique ni aucun de leurs mots (carte, board, lane, agent, artefact, décision,
demande, dépôt, git). Ce n'est pas une brique : le Directeur ne l'adresse pas comme une chose à part (on écrit au journal **d'une
carte**, et la garde de la carte propre, ADR 0047, est à Card) ; il n'a donc ni commande, ni routeur, ni couche de console, et les bords
ne changent pas (`debussy card journal`, `/cards/journal`, les mêmes schémas OpenAPI, `JournalLine.card` toujours un numéro). Ce n'est pas
le noyau non plus : le noyau n'a pas de table, le module en a une (`journal.SCHEMA_V1`). Il entre dans `NOT_BRICKS`, `MODULES`,
`ADAPTERS` (`store`, `service`), le contrat `layers` à côté d'Artefact, un contrat `protected`, et sa règle pure (`model.py`) sous le
premier contrat de pureté.

**D2. Ce qu'il ne lit pas : le genre et les données.** Une ligne (`Entry`) est son **propriétaire** (`<kind>:<ref>`, opaque, ADR 0016),
quand, qui (`Caller`, déclaré, ADR 0018), son **genre**, son texte, sa **place** (`id`, `None` avant d'être écrite), ses **données**
(`dict[str, str]`, gardées en JSON) et l'**état** du propriétaire quand elle a été écrite (son mot, opaque ; une lane a des états, un
board le laisserait vide). Le module garde le genre et les données comme on les lui donne et n'en lit rien : c'est ce qui le sépare de
l'« outil » que l'ADR 0024 refusait. Le repli (`fold`) reste à Board ; les genres, ce que chacun dit, leurs constructeurs et leurs
décodeurs restent à Card (`card/journal.py`, `card/model.py`). Deux noms gardés exprès : la ligne s'appelle `Entry` (Board a déjà un
`Line`, la ligne placée de `Facts`, que `card/journal.py` importe ; Card et Lane appelaient déjà la leur `Entry`), et la place garde le nom
de colonne `id`, celui que lit le `Journaled` de Board : le mot du glossaire reste **place**.

**D3. L'interface.** `Journal(ledger)` :

    journal.write(entry)                     # placée : la ligne et sa place ; dans la transaction que tient son propriétaire
    journal.of(owner)                        # son journal, dans l'ordre
    journal.of_each(owners, kinds=None)      # le journal de chacun, lu d'un coup ; `kinds` : ces genres seuls
    journal.last(owners, kinds)              # la dernière ligne de ces genres de chacun
    journal.lines(owners=… | of_kind=…, state=, actor=, before=, limit=)   # une page des dernières lignes à une portée, et s'il en reste

- **`write` se fait dans la transaction du propriétaire**, comme `Artifacts.add`, et refuse d'écrire hors d'elle : toutes les écritures
  de Card le faisaient déjà (vérifié : chacune est dans un `with self._lock, self._store.transaction()`, avec ce sur quoi elle décide).
  `Ledger.transaction` ne s'imbrique pas, le module n'en ouvre donc pas.
- **Ce qui a été coupé** : `spoken` (quand une carte a parlé pour la dernière fois) est `last(…).at` ; `weighed` (les lignes de certains
  genres que lit la page d'un board) est `of_each(owners, kinds)` ; `journal` et `journals` sont `of` et `of_each`. Cinq verbes, chacun
  avec son usage en production (`test_every_name_and_verb_of_an_interface_has_a_user_outside`).
- **La portée sans jointure** : la page d'un board joignait `cards` pour trouver ses lignes ; le module ne nomme pas la table d'une brique.
  Card lui passe donc les propriétaires des cartes du board (archivées comprises), et la lecture de toute l'instance est `of_kind="card"` :
  tous les propriétaires du genre `card`, pas « toutes les lignes », qui demain compteraient celles d'une lane. Les index
  `(owner_kind, owner_ref, id)` et `(state, id)` servent ces lectures (le plan de requête l'a vérifié).

**D4. « Jamais réécrite » devient une structure.** Le module n'offre aucun verbe qui modifie ou retire une ligne, et la table le refuse
elle-même : deux déclencheurs, `BEFORE UPDATE` et `BEFORE DELETE`, lèvent `RAISE(ABORT, …)`. Le store n'écrit que des `INSERT`.

**D5. La table, puis la reprise des lignes de Card, sans bouger une place.** `journal.SCHEMA_V1` (la 60ᵉ migration) crée la table, sans
rien nommer d'autre :

    CREATE TABLE journal (
      id INTEGER PRIMARY KEY AUTOINCREMENT, owner_kind TEXT NOT NULL, owner_ref TEXT NOT NULL, at TEXT NOT NULL,
      actor_kind TEXT NOT NULL CHECK (actor_kind IN ('director', 'session', 'engine')), actor_ref TEXT NOT NULL DEFAULT '',
      kind TEXT NOT NULL, text TEXT NOT NULL DEFAULT '', data TEXT NOT NULL DEFAULT '{}', state TEXT NOT NULL DEFAULT '');
    CREATE INDEX journal_owner ON journal(owner_kind, owner_ref, id);
    CREATE INDEX journal_state ON journal(state, id);
    -- et les deux déclencheurs de D4

Puis une migration **de Card**, `card.SCHEMA_V14` (la 61ᵉ), juste après, comme l'ADR 0060 D9 l'a fait : c'est Card, au-dessus, qui
connaît sa table et celle du module. Elle copie chaque ligne de `card_journal` **à sa place** (`INSERT INTO journal (id, …) SELECT id,
'card', CAST(card_id AS TEXT), … ORDER BY id`), ses données et son état tels quels ; elle reporte la séquence (`sqlite_sequence` de
`journal` prend le plus grand de la sienne et de celle de `card_journal`), pour que la place suivante suive la dernière jamais donnée,
même perdue ; puis `DROP TABLE card_journal`. Aucune migration ancienne n'est touchée : celles qui nomment `card_journal` (V1, V3, V5, V6,
V13) restent l'histoire, et les tests qui bâtissent un registre d'avant y écrivent encore. Les références (`artifacts.place`, `to`,
`artifact`, `lines`, `Facts`) ne bougent pas : leurs places sont celles qu'elles étaient.

**D6. Card s'en sert.** `Cards` câble `Journal(ledger)` lui-même, comme il câble `Artifacts` : un seul utilisateur aujourd'hui, et le
module est sans état (deux briques peuvent en avoir chacune un sur le même registre ; `build.py` ne s'en mêle pas). Le store de Card perd
le SQL du journal ; l'`Entry` de Card disparaît au profit de celle du module, sans traducteur entre deux types (Card lit le numéro de sa
carte dans le propriétaire, `model.number`, et le forme, `model.owner`). Card garde la garde de la carte propre (ADR 0047), ses genres,
ses constructeurs, ses décodeurs et ses lectures (la page, le parcours, l'attente, les revues…). Deux fichiers portent le mot : le
module `debussy.journal` (la table, `Journal`, `Entry`) et `debussy.card.journal`, la lecture que Card fait de ses lignes, importée
partout sous le nom `j` ; il n'est pas renommé ici, pour garder la carte petite. `card/model.py` et `card/timeline.py`, qui lisent
désormais le paquet du module, passent au second contrat de pureté (celui des règles pures qui lisent un module ou une brique d'en
dessous par son paquet), comme `card/journal.py`.

**D7. La lane et le board viendront à leur besoin.** Rien ne les y oblige aujourd'hui : `lane_journal` et `board_journal` restent à leur
brique. La lane rejoindra le module le jour où elle reçoit des artefacts (l'ADR 0024 D10, amendée par l'ADR 0060 : une ligne mince à son
journal, déposée avec le propriétaire `lane:<id>`), le board quand un besoin le dira. Chacun le fera par une migration à lui, du même
patron que D5, mais **sans garder ses numéros** : ses lignes prennent de nouvelles places, ajoutées après les dernières, dans l'ordre de
son journal (propriétaire `lane:<id>` ou `board:<id>`, état vide pour le board). C'est sans danger : rien ne nomme une place de
`lane_journal` ni de `board_journal` par son numéro (ni l'une ni l'autre n'a de colonne `data`, donc ni `to` ni `artifact` ; `lane_cards`
indexe des cartes, pas des lignes ; Board ne replie que les journaux des cartes ; la page d'une lane montre la place de ses lignes,
que rien ne garde). Une lane qui recevra des artefacts écrira directement
dans le module, à la suite.

**Amendement (2026-11-16, carte 15, suppression d'un board).** « Jamais retirée » vaut tant que le propriétaire existe. Quand un
propriétaire est supprimé (les cartes d'un board qu'on supprime), son journal part avec lui : `Journal.purge(owners)`, dans la transaction
de la suppression, et rien d'autre. Le déclencheur `journal_never_removed` reste, mais ne refuse plus la suppression d'un propriétaire que
`journal_purged` annonce (`journal.SCHEMA_V2`) : une rangée posée et reprise dans la même transaction, la table est vide hors d'une purge.
Un propriétaire garde ses lignes et ne peut en retirer une seule ; seul son départ les emporte, toutes.

## Ce que deviennent les ADR touchés

- **ADR 0024, D10** : sa première phrase (« Chaque table reste à sa brique : pas d'outil journal au noyau, qui apprendrait `artifact` et
  `decision`, des mots du board ») tient dans son esprit : rien n'apprend `artifact` ni `decision`, et le journal n'est pas au noyau. Elle
  change dans sa lettre : la table du journal d'une carte n'est plus à Card, mais au module Journal ; `lane_journal` reste à la lane
  jusqu'à son besoin (D7). Le reste de D10 (le repli au board sur un `Protocol`, les vues partagées, les médias au noyau) tient.
- **ADR 0060, option écartée « un journal générique avec une table de propriétaires »** : c'est cette carte. Elle ne renumérote pas le
  journal des cartes (D5) et renvoie celui des lanes et des boards à leur besoin, sans place à garder (D7). **D3 est confirmée** : la place
  d'un artefact est celle de sa ligne, désormais dans `journal`.
- **ADR 0021, D5** : confirmée, Board juge sur les places, une seule suite pour tous les journaux.
- **ADR 0014, D3** : rien à changer, elle dit déjà, depuis l'ADR 0060, qu'une table appartient « à une brique ou à un module du domaine ».

## Les gardes

- `test_the_journal_names_no_brick` : aucun fichier de `debussy/journal/`, ni ses tests, ne prononce une brique ni l'un de leurs mots.
- Le contrat `layers` (Journal au plus bas, à côté d'Artefact), un contrat `protected` sur ses fichiers, `model.py` sous le contrat de
  pureté.
- `test_a_line_is_never_rewritten_nor_removed` : l'interface n'a que ses cinq verbes, et le registre refuse `UPDATE` et `DELETE`.
- `test_a_line_is_written_only_in_its_owners_transaction` : hors transaction, refusé ; une transaction qui échoue ne laisse rien.
- `schema.lock` : les lignes de `journal.SCHEMA_V1` et de `card.SCHEMA_V14`, jamais réécrites ;
  `test_the_migration_hands_every_line_to_the_module_journal_at_its_place` : des lignes d'avant (avec données, avec état, une ligne
  `artifact` dont la rangée est dans `artifacts`, une séquence plus haute que la dernière ligne) gardent leur place, et la suivante suit.
- `test_every_name_and_verb_of_an_interface_has_a_user_outside` : chaque verbe de `Journal` a son usage dans Card.

## Options écartées

- **Une colonne `owner` sur le journal de chaque brique** (trois tables gardées, chacune avec son propriétaire) : trois copies du même SQL,
  rien de partagé, et trois suites de places qu'on ne compare pas entre elles.
- **Fusionner les trois journaux maintenant** : la lane et le board n'en ont pas besoin ; ce serait renuméroter leurs lignes et toucher
  deux briques de plus pour rien. À leur besoin (D7).
- **Card garde sa table** : le statu quo ; Card resterait propriétaire d'un mécanisme qui n'est pas son mot, et « jamais réécrite » resterait
  tenu par la seule revue.
- **Garder l'`Entry` de Card, avec un traducteur vers la ligne du module** : deux types à garder en phase, pour un champ (`card`) que lit
  une petite fonction.
- **Le journal au noyau** : le noyau n'a pas de table, et c'est ce que l'ADR 0024 D10 refusait.
- **Garder la jointure sur `cards` dans la lecture d'un board** : le module nommerait la table d'une brique (D3).
