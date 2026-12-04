# ADR 0060 — L'artefact a sa table : le journal garde l'événement, la table la chose

*Amendé par l'ADR 0062* (son option écartée « un journal générique avec une table de propriétaires ») : c'est la carte de l'ADR 0062 ;
elle garde les places du journal des cartes et renvoie celui des boards à son besoin. D3 tient : la place d'un artefact
est celle de sa ligne, désormais dans la table `journal`.

**Statut** : proposé (2026-11-13), cadrage de la carte 50 validé par le Directeur (« Go : on essaie avec une base de données. Ne t'en fais
pas pour les données en cours »). Le numéro : proposé d'abord en 0058, puis en 0059, il est passé à 0060 quand la carte 51 a pris 0057 et
0058 (les extensions, la voix) et la carte 88 0059 (la pause d'une carte) sur `v5`. **Amende** l'ADR 0021 (D3 et « Ce que la carte garde, et où ») et l'ADR 0014 (D3, une phrase) ; **confirme** l'ADR 0021 D5 et l'ADR 0045 D8.

## Le contexte

Il n'y a pas d'« artefact » dans le code : il y a des lignes de genre `artifact` dans `card_journal`, dont la colonne `data` (JSON) porte
tout le dépôt (type, fichier, adresse, jeton, questions, plan, capture, commit), et ≈ 830 lignes réparties entre `card/service.py`,
`card/journal.py`, `card/model.py`, `card/prune.py` et le vocabulaire de `board/model.py`. Le Directeur veut un module profond
pour Artefact, qui ne connaisse qu'Artefact, et qui possède ses données : une table à lui.

L'ADR 0021 avait écarté « des tables `card_artifacts` et `card_decisions` : deux vérités à garder en phase avec le journal ». La raison
tient toujours, et elle est précise : **Board juge sur les places du journal, pas sur l'horloge** (D5). Une décision est fraîche si sa
ligne vient après le dernier dépôt des artefacts qu'elle vise (`board/definition.py`, `awaited` : `last[1] < max(f.deposits[a] …)`) ;
une demande est remplie par un dépôt dont la place suit la sienne (`demands` : `f.deposits.get(a, 0) > ask.place`). Ces places, Board
les tire du repli d'un journal (`board.fold`), qui ne lit d'une ligne d'artefact que trois choses : sa place (`id`), son genre
(`artifact`) et la clé `type` de ses données. Ce qu'il fallait écarter, c'était une table qui **remplace** les lignes, avec son propre
ordre. Une table qui **complète** une ligne mince ne remet pas en cause cet ordre, à condition que chaque fait soit dit une fois.

## Les décisions

**D1. Un dépôt est deux lignes écrites ensemble : l'événement au journal, la chose dans la table.** Le journal du propriétaire garde une
ligne par dépôt, de genre `artifact`, dont les données se réduisent à `{"type": …}` et dont le texte est le nom déposé (le titre d'un
lien) : c'est l'**événement**, « un dépôt de ce type a eu lieu, à cette place ». La table `artifacts` garde la **chose** : ce qu'est ce
dépôt. Les deux s'écrivent dans **une** transaction, celle du propriétaire, ou aucune.

**D2. La table.** Elle appartient au module Artefact (D6), son store seul l'écrit :

    CREATE TABLE artifacts (
      owner_kind TEXT NOT NULL, owner_ref TEXT NOT NULL,  -- sur quoi il est déposé : `card` et `50`, opaques (ADR 0016)
      place INTEGER NOT NULL,                             -- la place de sa ligne au journal du propriétaire
      at TEXT NOT NULL,
      actor_kind TEXT NOT NULL CHECK (actor_kind IN ('director', 'session', 'engine')), actor_ref TEXT NOT NULL DEFAULT '',
      type TEXT NOT NULL,                                 -- le type d'artefact, tel que le déclarant le nomme
      name TEXT NOT NULL,                                 -- le nom déposé ; le titre d'un lien
      file TEXT NOT NULL DEFAULT '',                      -- son nom dans les médias (`Media`) ; vide pour un lien
      url TEXT NOT NULL DEFAULT '',                       -- l'adresse d'un lien
      token TEXT NOT NULL DEFAULT '',                     -- le jeton du dépôt : les fichiers d'un même appel ; vide avant les jetons
      interactive INTEGER NOT NULL DEFAULT 0,             -- il suspend le verdict jusqu'à sa réponse (ADR 0045)
      content TEXT NOT NULL DEFAULT '{}',                 -- ce qui est propre à sa forme, en JSON : les questions d'un
                                                          -- questionnaire, la prise d'une capture, le plan de preuves d'avant
      commit_sha TEXT NOT NULL DEFAULT '', commit_at TEXT NOT NULL DEFAULT '',  -- le commit d'une capture (sa version)
      pruned INTEGER NOT NULL DEFAULT 0,                  -- la place de la ligne qui a élagué son fichier ; 0 : gardé
      PRIMARY KEY (owner_kind, owner_ref, place));

Des colonnes pour ce que toutes les formes partagent et ce sur quoi on ordonne ou regroupe (le type, le jeton, le commit) ; un JSON pour ce
qu'une seule forme porte, qu'Artefact seul lit. **N'y sont pas** : la **forme** (l'ADR 0045 D8 la lit à la lecture, telle que le board la
déclare aujourd'hui : la stocker la figerait), le **libellé** et la **catégorie** (au board, aujourd'hui), le **numéro de version** (il se
calcule, D5), et les **réponses, retours et notes de prototype** : ce sont des événements du journal du propriétaire (`reply`, `comment`,
`prototype-answer`), qui nomment l'artefact par sa place.

**D3. L'identité d'un artefact est (propriétaire, place), et sa place est celle de sa ligne au journal.** La table n'a pas de numéro à
elle (pas d'`AUTOINCREMENT`). Toutes les références qui existent restent des places et ne bougent pas : l'adresse
`GET /cards/{id}/artifacts/{n}`, la question d'une réponse (`data.artifact`), la capture d'un retour (`data.artifact`), les lignes d'un
élagage (`data.lines`), `Facts.deposits`. Aucune renumérotation, aucune table de correspondance.

Les autres façons écartées, avec le code :

- **(b) Une colonne `artifact_id` sur le journal, clé étrangère vers la table** (l'idée du Directeur, un « lien ») : elle donne deux
  numéros à une même chose, il faudrait traduire toutes les références ci-dessus, et chaque journal qui reçoit des artefacts
  prendrait une colonne. Le sens serait permis (Card est au-dessus d'Artefact), mais rien ne le demande.
- **(c) Une séquence commune au journal et à la table** : SQLite n'en a pas ; il faudrait changer la numérotation des journaux.
- **(d) Board jugeant sur l'ordre de la table** : décisions et demandes restent au journal ; deux compteurs sans rapport ne se comparent
  pas, il ne resterait que l'horloge, que l'ADR 0021 D5 refuse.

**Pas de clé étrangère** de `artifacts` vers un journal : Artefact est au-dessous des briques qui le portent et ne nomme aucune de leurs
tables. Le propriétaire est opaque, comme celui d'une session ou d'une affectation (ADR 0016 D1, 0028). L'intégrité est tenue par la
transaction unique (D1) et par un test : un dépôt laisse une ligne et une rangée de même place et de même type, ou ni l'une ni l'autre.

**D4. Board juge comme avant, sans changer une ligne.** La fraîcheur d'une décision et le remplissage d'une demande comparent des places
du journal ; la place d'un dépôt est celle de sa ligne mince, que `board.fold` lit (genre `artifact`, `data["type"]`). Le **type est dit
deux fois**, dans l'événement (Board le lit) et dans la chose (Artefact la possède) : c'est le prix de laisser Board intact, et un test
les épingle ensemble. Le compte des dépôts par type de l'activité d'une carte, qui lit ces mêmes lignes, ne change pas non plus.

**D5. Les versions se calculent, sur l'ordre commun.** Une version d'un type est fermée par une décision prise sur lui ; deux captures au
même commit sont une version ; un dépôt rejoint la version ouverte quand il partage son jeton (une rangée sans jeton la rejoint, comme
avant). Artefact ordonne ses rangées par place ; le propriétaire lui donne les **places qui ferment une version, avec leurs types**
(pour une carte : ses décisions dont le `on` nomme le type) ; parce que place d'un artefact et place d'une décision sont de la même
séquence, la règle d'aujourd'hui (`card/journal.py`, `_versions`) se garde telle quelle. La page de la carte **et son récap** lisent
cette règle à un seul endroit : aujourd'hui le récap compte une version par jeton (`card/recap.py`), et deux dépôts de captures au même
commit font une version sur la page et deux dans le récap. Corrigé avec ce déplacement, test d'abord ; les récaps déjà écrits gardent
leurs chiffres.

**D6. Artefact est un module du domaine, pas une brique, rangé au plus bas.** Les quatre critères d'une brique (AGENTS.md, ADR 0014) :
ses mots, ses règles et sa part du registre, il les a (une table, donc un `SCHEMA_V1` dans `schema.MIGRATIONS`) ; mais le Directeur ne le
nomme pas comme une chose qu'on adresse seule : **on dépose sur une carte**, et la garde de la carte propre est à Card (ADR 0047) ; il
n'a donc ni nom de commande, ni routeur, ni couche de console, et les bords ne changent pas (`debussy card artifact`,
`/cards/{id}/artifacts/{n}`). Une table ne fait pas une brique : le module de l'instance en a une (`instance_mode`). `debussy.artifact`
entre dans `NOT_BRICKS` et `MODULES` (`core/tests/test_architecture.py`), ses adaptateurs dans `ADAPTERS` (`store`, `service`), sa
couche dans le contrat `layers` **à côté de Session, Host et Queue** (il ne nomme aucune brique), un contrat `protected` sur ses fichiers.
Rangé là, **Board l'importe** : le vocabulaire d'une déclaration d'artefact (`FORMS`, `INTERACTIVES`, `AXES_MAX`, la forme d'un type
déclaré) passe de `board/model.py` à Artefact, et Board n'en garde que la grammaire de son fichier. Card l'importe pour déposer et lire.

**D7. Artefact ne connaît qu'Artefact.** Il importe le noyau seul (`Caller`, `DomainError`, `Media`, `Ledger`, `View`). Il ne nomme ni
carte, ni board, ni session, ni agent, ni décision, ni demande, ni git : on lui passe un propriétaire opaque, un type déclaré,
des fichiers ou une adresse, un commit lu par d'autres, et les places qui ferment une version. Il ne rend que ses rangées et ses vues ;
il n'appelle personne (ADR 0016). Un test le tient (aucun de ces mots dans ses fichiers), avec le contrat `layers`.

**D8. Déposer se fait en deux temps, autour de la transaction du propriétaire.** `Ledger.transaction()` est un `BEGIN IMMEDIATE` qui ne
s'imbrique pas ; un dépôt est donc : (1) Artefact **vérifie** selon la forme et **copie** les fichiers dans les médias, verrou relâché ;
(2) le propriétaire, sous son verrou et dans sa transaction, écrit sa ligne mince, en tire la place, et demande à Artefact d'**ajouter**
la rangée à cette place — Artefact n'ouvre pas de transaction, il écrit dans celle qu'on lui donne ; (3) si quoi que ce soit échoue, les
fichiers copiés repartent. C'est l'ordre d'aujourd'hui (`Cards.deposit_set`), avec une écriture de plus. L'élagage (ADR 0055 D4) suit
la même forme : la ligne `pruned` au journal, et dans la même transaction la place de cette ligne dans la colonne `pruned` des rangées
dont le fichier part ; les fichiers sont retirés après.

**D9. Les données en cours sont reprises par la migration.** Le Directeur ne l'exige pas ; on le fait parce que c'est moins cher qu'un
second chemin de lecture gardé pour toujours. `artifact.SCHEMA_V1` crée la table, sans rien nommer d'autre ; la reprise est une migration
**de Card**, `card.SCHEMA_V13`, juste après : c'est Card, au-dessus, qui connaît son journal et la table d'Artefact (le précédent :
`agent.SCHEMA_V1` réécrit les propriétaires des sessions). Elle remplit la table en SQL seul (une migration n'exécute pas de
Python) : un `INSERT … SELECT` sur les lignes `artifact` de `card_journal` (propriétaire `card` et le numéro de la carte, place = numéro
de la ligne, chaque champ par `json_extract`, les questions, la prise et le plan assemblés dans `content`), puis un `UPDATE` qui
reporte les lignes `pruned` (`data.lines`, liste séparée par des virgules, lue par `json_each`). Les anciennes lignes gardent leurs
données, figées : on ne réécrit jamais une ligne du journal ; seul leur `type` est encore lu, par Board. Si la reprise échoue sur une
donnée réelle, la migration est annulée entière et le registre reste à sa version (`kernel/sqlite.py`). Une ancienne ligne `artifact` qui
n'aurait pas de rangée n'est pas un cas prévu : le test de la migration le tient.

## Ce que deviennent les ADR touchés

- **ADR 0021, D3** : « l'inscrit au journal (une ligne `artifact`, signée) » devient « l'inscrit au journal (une ligne `artifact` mince,
  signée : son type, sa place) et dans la table `artifacts` (ce qu'il est), dans une transaction ». **« Ce que la carte garde, et
  où »** : « Pas de table de plus » devient « Une table, `artifacts`, au module Artefact (ADR 0060) ; le journal garde l'ordre ». L'option
  écartée « des tables `card_artifacts` et `card_decisions` » reste écartée telle qu'elle était posée : une table qui remplace le journal
  et son ordre. **D5 est confirmée** : l'ordre est celui du journal.
- **ADR 0014, D3** : « chaque table appartient à une brique » devient « à une brique ou à un module du domaine » (l'instance l'était
  déjà) ; le reste (un registre, une liste de migrations, une transaction quand un acte touche deux propriétaires) tient.
- **ADR 0045, D8** : confirmée, la forme ne se stocke pas.
- **ADR 0055, D4** : l'élagage écrit aussi la colonne `pruned` (D8 ci-dessus) ; le récap, lui, n'est pas un artefact et reste à Card.

## Les gardes

- `test_what_stands_below_the_bricks_names_none` (`APART["artifact"]`) : aucun fichier de `debussy/artifact/` ne prononce une brique, une décision, une demande ni git.
- Le contrat `layers` (Artefact au plus bas) et un contrat `protected` ; la pureté de ses fichiers sans dehors.
- `schema.lock` : les lignes d'`artifact.SCHEMA_V1` et de `card.SCHEMA_V13`, jamais réécrites ; un test de la migration sur des lignes d'avant (sans jeton, avec un
  plan, sans commit, élaguées).
- Un test d'atomicité : un dépôt laisse une ligne et une rangée de même place et de même type, ou rien (ni ligne, ni rangée, ni fichier).
- Un test qui croise la page d'une carte et son récap : le même compte de versions.

## Options écartées

- **Pas de table** (la conception de l'architecte, puis la recommandation du cadrage par frugalité) : le Directeur a choisi que l'artefact
  possède ses données.
- **Une brique Artefact** : elle demanderait une commande, un routeur et une couche à elle, et un `debussy artifact --owner card:12`
  contournerait la garde de la carte propre (ADR 0047).
- **Un fichier `card/artifacts.py`** : Board, au-dessous de Card, ne pourrait pas lire le vocabulaire ; et la table serait celle de Card,
  pas d'Artefact.
- **Un journal générique avec une table de propriétaires** (l'idée du « contenant ») : il renumérote les journaux ;
  Artefact n'en a pas besoin. Une carte à part, s'il revient.
- **Stocker la forme ou le numéro de version** : la forme se lit au board d'aujourd'hui (ADR 0045 D8) ; la version se calcule (D5), et
  la stocker demanderait à la carte de dire, à chaque dépôt, si la dernière version est close.
- **Lire les anciens dépôts dans le journal, à côté de la table** : un second chemin de lecture pour toujours ; la reprise (D9) coûte une
  migration.

## Amendement (carte 333) : le sens de la colonne `file`

`file` ne dit plus « son nom dans les médias » mais **le chemin du fichier dans le dossier du propriétaire** (`<média>/<ref>/`) : un nom, ou un
dossier d'un niveau puis un nom.

- **Avant la carte 333** : `<uid>-<nom>`, à plat dans le dossier du propriétaire. **Après** : `<type>/<uid>-<nom>`, `<type>` étant le `type.id`
  assaini comme un nom de fichier. Artefact passe seulement le type à `Media` (`keep(…, under=type.id)`) ; il stocke ce que `Media` rend,
  sans le lire, et `file` reste opaque pour lui comme pour ses lecteurs.
- **Aucune migration.** Les deux formes se lisent par le même `path`, et `prune` puis `drop` retirent l'une comme l'autre. Les anciens
  dépôts restent à plat ; le schéma SQL ne change pas (`schema.lock` intact).
- **La garde de `drop`** (la seule voie qui supprime) passe d'« un nom, jamais un chemin » à « un ou deux segments » : elle refuse un
  segment vide, `.` ou `..`, un `\`, un chemin absolu et trois segments ou plus.
- **Dossier vide.** Un dépôt refusé après sa copie, ou élagué, laisse son dossier `<type>/` vide : `drop` ne retire que le fichier. Sans
  effet, et `clear` emporte tout avec la carte.
- **Inchangés** : le récap et les pièces jointes du propriétaire, qui restent à plat dans son dossier ; ils ne passent pas par `file`.
