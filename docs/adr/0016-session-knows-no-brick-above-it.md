# ADR 0016 — Session ne connaît aucune brique au-dessus d'elle ; les règles restent dans la brique, les bords les montrent

**Statut** : proposé (2026-11-08), à confirmer par le Directeur dans la pull request. Amende l'ADR 0025 (les liens ; numérotée 0015 jusqu'au 2026-11-09) et précise
l'ADR 0014 (D1, D2, D5). Vient de la revue de l'architecture de `v5` avant Card et Board.

Session est la première brique, et toutes les autres reposeront sur elle : une carte est menée par une session, un board possède
les sessions de ses cartes. La revue a trouvé quatre endroits où la V5 contredisait déjà ses principes, alors qu'il n'y a encore
qu'une brique. Ce qui suit les corrige, et dit comment on évite qu'ils reviennent.

## Les décisions

**D1. Session ne nomme aucune brique au-dessus d'elle.** Elle ne connaît que ses propres propriétaires : `director`, `session`,
`external`. Tout autre propriétaire est quelque chose d'une autre brique, une référence opaque `<genre>:<ref>` (une carte dira
`card:12`) que Session garde telle qu'on la lui donne, montre et filtre, sans jamais l'interpréter. Le genre est un mot en
minuscules (`[a-z][a-z0-9-]*`, sauf `engine`, qui est un appelant et jamais un propriétaire). C'est la brique du dessus qui sait ce
que sa référence désigne, et qui la vérifie avant de la donner.

- La migration 3 reconstruit la table `sessions` sans la liste `CHECK (owner_kind IN (..., 'card', 'board', ...))` (SQLite ne
  sait pas retirer un `CHECK`). Le `Ledger` du noyau exécute donc une migration clés étrangères coupées, comme SQLite le demande
  pour reconstruire une table, et ne la garde que si `PRAGMA foreign_key_check` ne trouve aucune ligne orpheline.
- `core/tests/test_architecture.py` (`test_session_names_no_brick_above_it`) échoue dès qu'un fichier de la brique (domaine, CLI,
  passerelle, couche console et leurs tests) écrit card, carte ou board. Seule exception : le texte de `SCHEMA_V1`, une migration
  déjà livrée, qu'on ne modifie jamais.

**D2. Une brique apprend ce qui arrive dans une autre en la lisant, jamais en étant appelée par elle.** Session n'appelle pas les
briques du dessus, ne garde aucun rappel et ne publie aucun événement vers elles. Card lira Session par son interface, dans sa
propre passe : `Debussy.sweep()` passe les briques dans l'ordre, Session d'abord. `sessions.list(owner="card:12")` suffit pour
commencer. Si cette relecture ne suffit plus, la lecture qui manque (par exemple les runs finis depuis un curseur que Card garde
dans sa table, tirés du journal `events`) arrivera avec Card, son premier utilisateur, et pas avant : un seam arrive avec son
deuxième usage.

**D3. Une règle du domaine est calculée dans la brique, une seule fois ; les bords la montrent.** Le **lien** est un mot du
glossaire, pas un choix d'affichage. `Sessions.tree` renvoie donc les liens (`Tree.links` : pour chaque sous-session dont le
propriétaire est dans l'arbre, ses étapes dans l'ordre, messages et résultats, et ses comptes ↓ ↑), et chaque message et chaque
session dit à quel lien il appartient. Le CLI et la console ne refont plus ce calcul. La console ne regroupe elle-même que ce qui a
été dit hors lien (le Directeur, une sœur), pour l'afficher.

**D4. Une partie a un seul rendu.** Un propriétaire, un demandeur et l'expéditeur d'un message sont tous des **parties**
(glossaire). Chaque vue en donne deux champs, `x` et `x_name` : la clé (`kernel.caller.key` : une session par son id, `director`,
`engine:sweep`, `ticket:12`) et ce qu'on montre (`shown` : une session par son nom). Les trois rendus d'avant (`label`,
`tree.word`, `_sender`) disparaissent, tout comme la colonne `messages.sender`, qui figeait un nom.

**D5. Ce qui coûte se lit à part, sans tenir le verrou.** `get` lit le registre et rien d'autre : c'est la lecture que la console
relit toutes les 2 s. `trace(key)` est la lecture coûteuse (les flux de tous les runs, `git`) : la console ne la relit que tant
qu'un run tourne, et quand un run commence ou finit. Le verrou de `Sessions` ne sert qu'à la connexion du processus. Ce qui se lit
dans le runner ou dans un dossier se lit verrou relâché, pour qu'une lecture lente ne bloque ni les autres routes ni la passe.
`ClaudeLocal` ne relit un flux que s'il a changé, et ne cherche le transcript qu'une fois le run fini.

**D6. La console n'écrit jamais la forme d'une vue.** Ses types sont générés depuis l'OpenAPI de la passerelle dans
`app/utils/gateway.gen.ts`, qui n'est pas versionné : `pnpm typecheck` le régénère avant de vérifier, `pnpm gen:gateway` seul sert à
l'éditeur. Le build n'en a pas besoin, puisque les types s'effacent. Les vues de sortie héritent de `kernel.views.View`, qui déclare
tous leurs champs comme présents (`json_schema_serialization_defaults_required`) : le type généré est donc exact.

## Conséquences

- Card et Board s'ajouteront sans toucher à Session : un nouveau genre de propriétaire ne demande ni migration ni code chez elle.
- `debussy session show --full` disparaît au profit de `debussy session trace`, et `GET /sessions/{key}?full=` au profit de
  `GET /sessions/{key}/trace` : un verbe de l'interface, un verbe du CLI, une route.
- Les consignes qui empêchent ces dérives de revenir sont dans `AGENTS.md` (« Rules »), chacune avec le test ou le linter qui la
  tient.

## Options écartées

- **Garder la liste des propriétaires en dur et l'allonger à chaque brique** : chaque nouvelle brique modifierait Session, sa table
  et sa migration, la brique du dessous dépendrait de celles du dessus, et l'ADR 0025 (« Session never knows the card ») serait
  faux dans le code.
- **Pousser des événements de Session vers les autres briques** (des rappels, un bus) : Session connaîtrait ses lecteurs. Un
  événement en mémoire se perdrait aussi entre deux processus (la passerelle, un CLI dans une session), alors que le registre, lui,
  est partagé.
- **Laisser chaque lecteur faire les liens** (le choix de l'ADR 0025) : deux implémentations de la même règle, en Python et en
  TypeScript, qui divergeaient déjà dans leur façon de les ordonner.
- **Écrire les types de la console à la main, en miroir de `views.py`** : la dérive avait commencé (un commentaire pointait vers un
  chemin supprimé).
