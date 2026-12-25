# ADR 0070 — Le journal se lit à toute portée : des lecteurs, une page par jour UTC, des bords à lui

**Statut** : proposé (2026-11-19), carte 45 « Journal du Board » (tranche T1a). La « Validation » du Directeur vaut confirmation.
**Amende** l'ADR 0062 D1 (le module n'a ni commande, ni routeur, ni présentation) ; **confirme** ses D2 à D5 et D6 pour l'écriture.
Le numéro est le premier libre à la date de la pull request (0069 est pris par la carte 40) : à revérifier au moment de la fusion.

## Le contexte

Le Directeur veut lire le journal d'un board comme celui d'une carte : les lignes des cartes du board et les siennes dans un même fil,
dans l'ordre des places, puis celui de l'instance. Aujourd'hui `Cards.journal` ne lit que les cartes (une carte, un board, un état, tout),
refuse un board dont la définition ne se lit plus, rend des lignes qui disent « carte » et ne dit rien des boards, et la console relit
une page entière toutes les 2 secondes (500 lignes, 290 Ko). La question « le journal, un module à part » (Q5) tranche : ce qui est
commun à toutes les portées est la règle du journal lui-même ; le sens d'une ligne reste à son propriétaire.

## Les décisions

**D1. Le module lit à toute portée.** Une **portée** est `card:12`, `board:debussy` ou `*` (l'instance), une chaîne opaque pour lui. Il
la passe à des **lecteurs**, qu'on lui donne (`Journal(ledger, readers=…)`, câblés par `build.py`) : un lecteur dit le genre de
propriétaire qu'il lit (`kind`), les propriétaires de ce genre qu'une portée atteint (`owners(scope)` : une liste, `ALL` pour tous, ou
rien ; un propriétaire qu'il ne trouve pas, il le refuse : `NOT_FOUND`) et ses lignes (`read(entries)`). Une portée dont aucun
lecteur ne lit le genre est refusée (`INVALID SCOPE`). Le module ne nomme toujours aucune brique : il reste un module, l'écriture
reste chez le propriétaire (ADR 0062 D6), et il gagne une lecture, un routeur et une commande (D5).

**D2. La ligne lue, un vocabulaire fermé.** `Line` : la place (`id`), l'heure, l'auteur (`actor`, `actor_name`), le propriétaire
(`owner`, `owner_name`) et celui sous lequel elle tombe (`parent`), le genre (opaque), le texte, la note, `to`, le `label` du genre, un
**poids** (`fact` ou `trace`), un **rôle** (`opens`, `moves`, `edits`, `holds`, `keeps`, `attaches`, `reports`, `judges`, `asks`, `answers`,
`says`, `hands`, `closes`), un **ton** (`green`, `not_green` ou vide), l'état (`state`, `state_label`, `state_rank`, `state_ranks`,
`state_end`) et le fichier d'un dépôt (`file` : nom, libellé, image). Le module définit la liste, les lecteurs la remplissent. Le
rôle donne l'icône ; les ids de genres propres à une instance n'entrent jamais dans le code de Debussy : un genre déclaré qui répond
donne `answers`, un genre qu'un autre répond donne `asks`, tout autre `says`.

*Amendé le 2026-11-23 (carte 116) : le rôle `flags` (« signale ») s'ajoute à la liste. `Line` gagne `about`, le propriétaire dont parle la ligne (`<genre>:<réf>`, opaque, vide : le sien), que le lecteur du board remplit avec la carte d'un incident ; la cause passe dans `note`.*

*Amendé le 2026-12-25 (carte 671) : la ligne dit qui joue et vers où. `Line` gagne `player` (identifiant opaque de qui joue la session
qui a écrit ; vide : personne, le Directeur et le moteur n'ont pas de session), `player_name` et `has_face`. `file` gagne `url` (vide : pas
un lien) et `form`, la forme que le type déclare (`file`, `link`, `captures`, `prototype`…) ; un dépôt libre la tient de son adresse, un
type retiré du board vaut `file`. Les deux lecteurs les remplissent par une seule lecture des sessions et de leurs affectations.*

**D3. La page est un jour civil UTC.** `page(scope, actor, state, day | before | after)` rend au plus 500 lignes dans l'ordre des
places. Sans fenêtre, le dernier jour qui a des lignes ; `day`, ce jour ; `before` une place, les lignes avant elle en remontant jusqu'au
début du jour de la ligne qui la précède (la suite d'un jour de plus de 500 lignes, ou la veille, les jours vides sautés) ; `after` une
place, les lignes écrites depuis, les plus anciennes d'abord, pour rafraîchir sans relire la page. `more` dit qu'il en reste (de plus
anciennes ; de plus nouvelles pour `after`). Un seul des trois ; `PAGE` sinon. Pas de migration : l'index sur `at` (SCHEMA_V3) ne se justifie
que mesuré (voir « Ce qui reste »).

**D4. Les bords remplacent les anciens.** `GET /journal?scope=&actor=&state=&day=&before=&after=` et `debussy journal --scope S
[--actor A] [--state S] [--day D | --before P | --after P] [--json]` remplacent `GET /cards/journal` et `debussy card journal`,
retirés. Aucun gabarit d'agent ne cite les anciens. `Cards.journal` et `JournalPage` disparaissent ; `BoardDetail.journal` reste,
`debussy board show` l'imprime.

*Amendé le 2026-11-23 (carte 116) : `page(scope, actor, state, kinds, day | before | after)`. `kinds` est une liste de genres opaques, filtrés en SQL (vide : tous) ; le jour par défaut, `more` et les curseurs se lisent dans ces genres. Les bords sont `GET /journal?kind=` et `debussy journal --kind`, répétables ; `INVALID KIND` pour un genre mal formé. Le digest ne se filtre pas. L'index `journal_kind (kind, id)` arrive avec `journal.SCHEMA_V3` ; l'index sur `at`, si on le mesure un jour nécessaire, prendra le numéro suivant.*

**D5. Les lecteurs de Card et de Board.** `Cards.reader()` : sous `card:N`, la carte ; sous `board:X`, ses cartes, archivées comprises,
**sans lire son cycle** ; sous `*`, toutes. Il lit les lignes avec les mots du board de la carte (états, rang, issue de l'état de fin,
genres déclarés) : un board illisible ou disparu laisse ces mots vides, jamais une erreur, ce qui ôte le bogue du board à définition
illisible. `Boards.reader()` : `board:X` (refusé s'il n'existe pas, sans lire sa définition), tous les boards sous `*`. `build.py` les
branche et `Debussy.journal` porte le module.

**D6. La phrase est la console.** Une ligne porte son texte brut et ses mots ; la phrase qui la dit (« a clos la carte : … ») est
écrite par la console, pas par le domaine. Le module Journal ne parle pas français.

**D7. Une seule définition de l'attente** (livrée en T3a, la Chronologie de la carte) : les décisions qu'elle compte, le cadrage
compris, plus les questions ouvertes. Le digest (agrégats d'une portée) viendra du module sur ce socle.

## Ce qui reste

- La console lit encore `/cards/journal` : T1b la fait lire `/journal`.
- La mesure : `scope=board:debussy` sur un jour sous 50 ms, `scope=*` sous 150 ms, sur la copie du ledger du bac à sable.
