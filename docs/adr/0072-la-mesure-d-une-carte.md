# ADR 0072 — La mesure d'une carte : une ligne `measured`, calculée par Debussy, un rapport de nombres du dépôt

**Statut** : accepté (2026-11-20), carte 69 « Métriques de Qualité ». Amendé par la carte 198, T1 (voir « Amendement (carte 198, T1) » : D1, D8 et D9), par la carte 310 (voir « Amendement (carte 310) » : D4), par la carte 308 (le contrat promis), la carte 311 (le bloc du plan) et la carte 309 (les preuves d'un critère). Le cadrage est validé par le Directeur ; les décisions ci-dessous
suivent l'avis de l'architecte et **le Directeur peut les réviser au verdict**. Amende l'ADR 0063, D3 (une puce).

## Le problème

Le Directeur juge une carte sur son diff et sur ce qu'en dit l'agent. Il ne voit ni où le code s'entasse, ni ce que coûte un
changement, ni si la dette que le dépôt a déclarée lui-même diminue. Un chiffre déclaré par un agent n'est qu'une affirmation de sa
part : il faut que Debussy mesure.

## Les décisions

1. **La mesure est une ligne `measured` du journal de la carte** (ADR 0062). Ni un artefact (ADR 0060), ni une table : aucune migration,
   `schema.lock` ne bouge. Elle est écrite à la fin d'un `debussy test` qui passe en entier dans la session d'une carte, une seule fois,
   et ne se dit à personne. Elle porte les chiffres, le commit, l'état de l'arbre (commité ou non), la base et les fichiers touchés
   (chemin, genre, lignes, ajoutées, retirées), d'où se lisent les points chauds.
2. **Debussy calcule ; aucun agent ne déclare de chiffre.** Une session ne mesure que sa propre carte (ADR 0047, `NOT_YOURS`). Quand une
   étape échoue, ou quand la session n'a pas de carte, rien n'est écrit. **La mesure n'échoue jamais `debussy test`** : si git ne répond
   pas ou si la carte est archivée, c'est dit sur stderr et la sortie reste 0.
3. **Le core calcule les métriques 1 à 3 et les durées**, sur l'arbre et le diff, pour tout board et tout langage : lignes (source et
   test), concentration (p95 et part du top 5 %), points chauds, et la durée de chaque étape. Le **genre** d'un fichier suit une règle
   fixe : du code, ce qui a une extension d'une liste fermée ; un test, ce qui a un chemin de test (`tests/`, `__tests__/`, `e2e/`,
   `test_*`, `*_test.*`, `*.test.*`, `*.spec.*`) ; le reste (docs, lockfiles, configuration) n'est pas mesuré.
4. **Le dépôt fournit un rapport de mesure : un objet plat `nom → nombre`.** Il porte les métriques 4 à 7 (couverture, complexité,
   dettes déclarées, nombre de tests). Le core l'enregistre **sans l'interpréter** : il ne lit ni Cobertura, ni JUnit, ni ruff, ni
   ESLint. Une valeur qui n'est pas un nombre fini est ignorée ; un rapport illisible est noté illisible ; un nom hors du vocabulaire
   est gardé et pas affiché. **Une métrique que le rapport ne donne pas est absente, jamais 0.**
5. **Le script du rapport est celui du dépôt, hors des trois paquets** (pour Debussy, `core/tools/`). C'est une étape comme n'importe
   quelle `[[test]]` : il peut lancer git et les outils du dépôt, ce que le core ne fait pas (ADR 0063). La clé `[[test]]` pour
   *déclarer* ce rapport est repoussée au jour où un deuxième board en a besoin ; en attendant, les étapes par défaut de Debussy
   l'écrivent. Un rapport qui échoue ne fait pas échouer la suite : la mesure est prise sans lui.
6. **La référence.** C'est la dernière ligne `measured` de la dernière carte du même board finie en succès (selon son cycle), la carte
   mesurée exclue. Sans référence, le delta est absent. **Ce qui dépend de l'histoire se calcule à l'écriture et reste figé dans la
   ligne** : un delta se lit « contre `next` tel qu'il était au moment de la mesure ». Ainsi la carte ne se lit que par sa ligne, et
   le recap lit la même.
7. **Les points chauds se comptent sur les 50 dernières cartes** du board finies en succès, sur leurs mesures finales : le poids d'un
   fichier est le nombre de cartes qui l'ont touché × ses lignes dans l'arbre mesuré. On garde les 5 premiers et leur part du poids
   total ; la carte montre ceux qu'elle touche ou fait grossir.
8. **La tendance du dépôt ne coûte aucun run de plus.** Le dernier `debussy test` d'une carte passe sur la PR fusionnée avec `next` :
   sa mesure finale est `next` après la fusion. La tendance se lit sur les mesures finales des cartes finies en succès, dans l'ordre
   de leur fin ; la médiane de la durée porte sur toutes les mesures des 7 derniers jours. « Finies en succès » se lit comme pour la référence (parmi
   celles qui ont une mesure), et la tendance garde les 50 dernières. Elle se lit du ledger seul (`Cards.trend`, `GET /cards/board/{board}/quality`,
   `debussy card trend`) : un point donne les valeurs de *dépôt* de la mesure finale, jamais le delta de la carte.
9. **On observe sans seuil pendant 4 semaines**, à compter de la fusion de T8 (la tendance dans la console). **Aucune transition n'est
   refusée à cause d'une mesure.** Ensuite seulement, deux conditions candidates du module Cycle, les seules assez déterministes et
   difficiles à tricher : la couverture du patch ≥ 90 %, et des dettes déclarées qui ne montent pas. Elles feront l'objet d'une
   décision à part.

## Amendement (carte 198, T1) : la mesure sort aussi de `--fast`

La suite complète à chaque carte coûterait environ 7 minutes de machine partagée, et la ligne `measured` manque depuis le 2026-11-20 :
`debussy test --fast` ne mesurait rien. La suite rapide ajoute en dernier une étape `report` légère (`tools/report.py --fast`), et mesure.

- **D1** : la mesure s'écrit à la fin d'un `debussy test` qui passe, complet ou rapide. En suite rapide, la couverture et la complexité de
  la console sont absentes, et les comptes de tests excluent les tests lents et l'e2e. Le rapport rapide ne lit ni la couverture, ni
  ESLint, ni le JUnit e2e, même si une suite complète antérieure en a laissé les fichiers. Rien d'autre ne change : un checkout isolé ne
  mesure rien, une étape en échec n'écrit rien, un rapport en échec ne fait rien échouer.
- **D8** : la mesure finale d'une carte est sa dernière ligne `measured` avant la validation, rapide ou complète. Elle porte sur `next` à
  la base de la carte, plus la carte, à un rebase près. Aucun test ne tourne après la fusion.
- **D9** : les 4 semaines d'observation repartent du premier jour mesuré après la fusion de T1. La première mesure rapide se compare à
  une référence prise par la suite complète : ses deltas de tests ne disent rien.

## Amendement (carte 198, T3) : la huitième métrique, `structure`

Une huitième métrique, `structure`, s'ajoute en dernier. Ce n'est **pas** un écart à la référence (D6) : c'est ce que la carte a fait
bouger **depuis sa merge-base**, calculé par le rapport du dépôt (`tools/report.py`), comme `coverage.patch_*`. Avec des cartes
construites en parallèle, un écart à la dernière carte finie ferait hériter une carte qui ne touche rien des mouvements des autres.

- **Les chiffres.** Le rapport donne `structure.interface.<module>` (la somme du couple `INTERFACE` de `tests/test_architecture.py`),
  `structure.deps` (les noms distincts des dépendances directes : manifestes Python hors paquets du workspace, plus `package.json` de la
  console) et `structure.edges` (les couples ordonnés de modules, enfants de `debussy`, `debussy_cli`, `debussy_gateway`, dont l'un
  importe l'autre, lus par grimp). Chacun vaut HEAD moins la merge-base, zéros compris. La merge-base est exportée par `git archive`
  dans un dossier temporaire, et un sous-processus met ce dossier en tête de `sys.path` et refuse de compter un autre `debussy`. Sans
  merge-base, ou sans grimp, la famille est écartée et dite : la valeur est absente, jamais 0. Ces chiffres sont calculés en suite rapide
  comme en suite complète.
- **Le core** ne connaît qu'un mot de plus (`Metric`). La lecture `card` de la métrique liste les `structure.*` non nuls (`deps`,
  `edges`, puis chaque `interface.<module>`) ; `[]` quand le rapport les donne et que rien n'a bougé ; `None` quand il n'en donne aucun.
  La lecture `repo` est `None` et aucun `_delta` n'est calculé. Pas de migration.
- **L'affichage.** La console dit des chiffres signés (« liens d'import +1 », « interface card +2 »), « inchangée » pour `[]`, « absente »
  pour `None` ; la CLI dit `unchanged` pour `[]`.
- **D9** : la taille de l'interface et les dépendances directes quittent la liste « à observer » ; le couplage devient le nombre de liens
  d'import. Toujours aucun seuil.

## Amendement (2026-11-30) : un board déclare son rapport

D5 repoussait la clé qui déclare le rapport « au jour où un deuxième board en a besoin ». Ce jour est venu : un board de produit (une
appli web, ses tests par `npm test`) n'avait que les lignes et la concentration, et cinq métriques « absentes » à jamais.

- **Une étape `[[test]]` nomme le fichier qu'elle écrit : `report = "chemin.json"`**, relatif à son `cwd`, jamais au-dessus du dépôt.
  C'est l'étape du rapport, après les tests qu'elle lit : son fichier est effacé avant la suite, son texte part à la mesure tel quel, et
  son échec ne fait rien échouer, comme pour l'étape `report` de Debussy. Le script reste celui du dépôt (D5) : le core ne lit toujours
  aucun format d'outil (lcov, JUnit), c'est le script qui les traduit en `nom → nombre`.
- **Deux noms de plus dans le vocabulaire affiché** : `tests.total` et `complexity.total`, pour un dépôt qui compte ses tests ou sa
  complexité une fois. `tests.pytest`, `.console`, `.e2e`, `complexity.python`, `.console` restent, ce sont ceux de Debussy.
  `coverage.*` et `debts.*` étaient déjà sans outil dans leur nom.
- La base de la mesure suit la branche par défaut comme la diff (ADR 0103, amendement du même jour).
- **La carte dit ce que vaut sa mesure** (`CardDetail.measure`, qui porte `based` et `report` depuis la carte 259) : le commit mesuré, quand, si l'arbre était commité, si une base a été
  trouvée, et ce qu'est devenu le rapport (donné, illisible, aucun). L'onglet Métriques l'écrit en tête (« Suite verte sur 97e8d67, arbre
  commité »), ou « Carte non mesurée » et pourquoi ; les métriques sans lecture tiennent en une ligne, « Non mesuré », au lieu de deux
  lignes « absente » chacune. Aucun seuil, aucun score : c'est la provenance des chiffres, pas un jugement (D9 ne bouge pas).

## Amendement (carte 259) : la provenance et le chiffre de tête

- **D1** : la ligne `measured` garde aussi la **suite** (`fast` : la voie rapide de Debussy ; `full` : le reste, les étapes propres
  d'un board comprises) et la **référence** (le numéro de la carte dont la mesure finale sert de référence, D6 ; vide : aucune, la
  première mesurée du board). Une ligne écrite avant ne les a pas : elle se lit « référence et suite non enregistrées », rien n'est
  deviné ni recalculé.
- La carte porte sa mesure (`CardDetail.measure`) ou rien : « pas encore mesurée ». Sinon, la provenance (date, commit, non commité,
  suite, référence) précède les huit métriques.
- Chaque métrique a un **chiffre de tête**, ce que la carte change, calculé une fois par la brique (`measure.heads`). Il se lit d'une
  de quatre façons : une valeur ; `0`, une valeur lue nulle ; « inchangée », un écart nul ; « absente », avec sa cause quand la mesure
  la connaît (suite rapide, rapport illisible, sans référence, aucune ligne de patch). D4 tient.
- Aucun seuil, aucun ton : D9 ne bouge pas. La plage vient avec la carte 261 (amendement plus bas).

## Amendement (carte 261) : la plage habituelle figée

- **D9, précisé : une plage n'est pas un seuil.** La plage habituelle d'un chiffre suivi par le board (ADR 0078, D12) dit ce qui est
  normal sur ce board ; elle ne juge rien. Aucune transition n'est refusée, aucun ton n'est donné, aucun message ne part au steward : la
  plage se montre, la tendance la dessine, et seule une décision à part (carte 4 de la carte 256) pourra en lire un écart. Elle ne rend
  pas `Targets` vrai et le pass n'en lit rien.
- **La plage est figée dans la ligne `measured`** (`usual` : par chiffre, `[bas, haut, n]`, `null` sous 8 valeurs), comme l'est la
  référence (D6) : elle dit contre quoi la carte a été mesurée, même si l'histoire a bougé depuis. Seule la plage est figée ; le côté
  qui inquiète se lit dans le board à la lecture. Une ligne écrite avant n'en a jamais : elle n'est ni réécrite ni recalculée.
- **L'histoire d'une plage** est choisie par Card : les mesures finales (D8) des cartes du même board finies en succès, **de la même
  suite** (jamais une suite rapide mêlée à une complète), la carte mesurée exclue ; une ligne sans suite n'entre dans aucune histoire. Le
  filtre précède la coupe de la fenêtre, pour qu'une suite rare ne soit pas affamée par l'autre. Le chiffre d'une carte est le chiffre de
  tête (`measure.figures`, au-dessus de `heads`) : une seule définition, à l'écriture comme à la lecture.
- **D8, étendu : la tendance porte aussi ce que la carte change.** Elle ne porte plus seulement le niveau du dépôt (les points de
  `QualityPoint`) : elle porte, par chiffre suivi, le chiffre de tête de chaque carte (ticket 2 de la carte 261), sans coût en runs.
- Les amendements se renvoient : la règle qui calcule la plage est l'ADR 0078, D12.

## Amendement (carte 310) : la structure par brique, une clé typée du rapport

D4 voulait un objet plat `nom → nombre`. Les arêtes, les noms d'interface et les fichiers d'une carte sont des listes : codés dans les
noms, le chiffre de tête et la ligne Structure de l'onglet Métriques les compteraient comme des mouvements.

- **D4, amendé : le rapport reste plat, plus une clé `structure` de forme fermée.** Le core la valide et la garde (`Measure.structure`)
  sans savoir ce qu'est une brique du dépôt ; une `structure` mal formée est écartée entière, le rapport reste lisible et ses nombres
  sont gardés.
- **La forme** : `bricks` (brique → fichiers touchés), `edges` et `names` (`added`, `removed` : des paires), `unmeasured` (famille →
  raison, `console` ou `tool`). Chaque famille est donnée, ou dite `tool` : une liste vide ne dit jamais « non mesuré ». Calculée entre
  la merge-base et l'arbre mesuré, non commité compris, en suite rapide comme complète ; sans merge-base, la clé n'existe pas.
- **Brique** (au sens de la mesure) : un enfant direct de `debussy`, plus `cli` et `gateway`, le nœud du graphe de `structure.edges`.
  Ce n'est pas la brique de l'ADR 0014 : `artifact` en est une ici. Une seule unité pour les trois familles.
- **Arête** : `(a, b)`, `a` importe `b` (grimp, `as_packages`). `structure.edges` vaut toujours les arêtes ajoutées moins les retirées.
- **Nom d'interface** : `brique:Nom`, chaque nom de `exported(m) ∪ verbs(m)` pour `m` de `interfaces()`, lus dans le
  `tests/test_architecture.py` de chaque arbre : une seule définition du verbe.
- **Fichiers par brique** : `git diff --name-only --no-renames <merge-base>`, rangés par préfixe de paquet ; tests, docs, outils et
  console hors brique.
- **`console`** est non mesuré, sans condition : aucun code ne mesure encore une couche TS, la carte qui le fera retire l'entrée. La
  phrase « non mesuré : console » appartient à l'affichage (ADR 0070, D6).
- Ne changent pas : le chiffre de tête de `structure`, la ligne Structure de l'onglet Métriques, `schema.lock`. La carte 311 lit
  `measurement(e).structure`.

## Amendement (carte 309) : la preuve d'un test voyage jusqu'à la mesure

- **D1** : une preuve de test est un **nom du rapport**, pas un format nouveau : `proof:<carte>:<Cn>:<suite>:<test>`. Le rapport reste un
  objet plat `nom → nombre` et le cœur ne lit toujours pas JUnit : c'est `tools/report.py` qui le lit. Le nom vaut `1` quand la suite a
  lancé le test (une mesure ne s'écrit que si `debussy test` passe : un test présent et non ignoré a passé), `0` quand les sources le
  déclarent et que la suite ne l'a pas lancé (voie rapide : l'e2e et les tests `slow`). Ces noms sont hors de `REPORTED` : ils ne font ni
  écart à la référence ni chiffre de tête.
- **D2** : « seule la carte courante compte » s'écrit une fois, à l'écriture : `measure(…, card=n)` ne garde que les noms `proof:<n>:`.
  Les déclarations des cartes passées, qui restent dans le code, n'alourdissent pas la ligne `measured`.
- **Déclarer** : pytest, `@pytest.mark.proves("309:C1")` (le marqueur est déclaré, `--strict-markers`) ; le crochet de `proves_plugin`
  le recopie dans `user_properties`, donc dans le JUnit. node:test, le titre du test s'ouvre par la déclaration (`test("309:C2 …")`),
  pour la suite de la console comme pour l'e2e. Un test peut déclarer plusieurs critères.

## Amendement à l'ADR 0063, D3

Une puce de plus, ce que Debussy lit lui-même de git parce qu'un chiffre déposé par un agent ne serait qu'une affirmation :
**La mesure de l'arbre de `debussy test`** (`tree`) : le commit, l'état non commité, le diff contre la base et les lignes de chaque
fichier suivi. Les deux gardes git restent sans liste d'exceptions : `tree` est une lecture du module Git, rien de plus. La puce est
aussi notée dans l'ADR 0063.

## Les mots

*Measurement* / mesure, *measurement report* / rapport de mesure, *baseline* / référence, *hotspot* / point chaud, *trend* / tendance
(glossaire), *usual range* / plage habituelle (carte 261), *brick* / brique (au sens de la mesure), *edge* / arête, *interface name* /
nom d'interface (carte 310). On évite *score*, *grade*, *KPI*, *dette technique* (seules les dettes que le dépôt a déclarées sont
comptées), et pour la plage : *seuil*, *intervalle de confiance*, *anomalie* (une plage est apprise et ne juge pas).

## Hors périmètre, repoussé

- La clé `[[test]]` qui déclare le rapport (un deuxième board en aura besoin) ; la couverture de la console ; les cartes sur plusieurs
  dépôts (ADR 0056) ; tout seuil bloquant (décision 9).
- **À observer** : profondeur des briques (lignes / taille de l'interface : mesurée depuis la carte 198, T3), taille des fonctions. Les tests les plus lents par leur nom : le rapport ne porte que des nombres, donc `tests.slow`, le nombre de tests de plus
  d'1 s.
- Le constat que l'e2e fait 78 % de la durée de `debussy test` : une carte à part.

## Options écartées

- **Un artefact `measure`.** Un artefact est déposé par un agent (ADR 0060) ; la mesure ne l'est pas, et sa ligne suffit.
- **Une table de mesures.** Une seconde vérité à garder d'accord avec le journal ; la tendance se lit sur les lignes.
- **Le core lit les formats d'outils** (Cobertura, JUnit, ruff). Il faudrait les suivre à chaque version et nommer les outils d'un
  dépôt : le rapport plat laisse cela au dépôt.
- **Un chiffre déclaré par l'agent.** Une affirmation, pas une mesure.
- **Docstrings, mypy, lint-imports, durée comme seuil, duplication, code mort, mutation, commits ou lignes par jour** : récompensent la
  paraphrase, sont déjà des portes binaires, ne sont pas déterministes, demandent une dépendance lourde, ou mesurent l'activité.

## Amendement (carte 308) : le contrat promis

La carte 305 fait du contrat d'une carte la grille de ses critères et de leurs preuves : le cadrage la promet, la mesure la remplira
(cartes 309 à 311). La 308 en pose la promesse.

- **Un type d'artefact porte le contrat quand son board le dit** : `contract = "<titre de section>"` sur un `[[types.artifacts]]`
  de forme `file`. Le cœur ne nomme ni le cadrage ni un type de carte ; l'instance pose la clé sur le cadrage des types qu'elle
  contrôle. Le contrôle suit ainsi le type de la carte au dépôt, par la déclaration que Card passe à Artefact.
- **La promesse est lue au dépôt et gardée avec lui** (comme `[Pn]`, ADR 0113, D2) : un seul fichier `.md` ; dans la section dont
  le titre est la valeur de la clé (la première, jusqu'au titre suivant de même niveau ou plus haut), hors des blocs de code, chaque
  puce de premier niveau est un critère, `- [Cn: preuves] intitulé`, ses preuves parmi `test`, `capture`, `structure`, au moins
  une, chacune une fois. La revue ne se promet pas : elle conteste. Refusé `CONTRACT` (exit 2) avec la ligne : une puce sans repère
  ou sans intitulé, un `Cn` deux fois (les deux lignes), une preuve inconnue, absente ou répétée, une section absente ou sans
  critère. Les `Cn` n'ont pas à se suivre : une sous-carte continue la numérotation de sa mère. Les critères vont dans le `content`
  de l'artefact : pas de migration. Rien n'est rétroactif.
- **`Card.contract()` du cadrage 305 s'écrit `CardDetail.contract`** : une `ContractView` calculée une fois par la règle pure
  `card/contract.py` (`grid`), sur le dernier dépôt du type qui porte le contrat pour le type de la carte. Une ligne par critère dans
  l'ordre du fichier, ses seules cases promises, et le décompte (`criteria`, `promised`) ; `None` sans contrat déclaré ou sans
  critère. `debussy card show` (`contract: 4 criteria · 6 proofs promised`, et `--json`) et `GET /cards/{id}` la lisent telle
  quelle ; la console la dessine (`CardContractRegion`) sans rien calculer. Aucun verbe nouveau.
- **D9 tient.** Une case « promis » ne juge rien et ne bloque rien : seul le dépôt d'une promesse mal formée est refusé.

## Amendement (carte 311) : le bloc du plan

La 311 donne au plan de construction de quoi répondre au cadrage : quel ticket porte quel critère, et quelle structure il promet.

- **Un type d'artefact porte le plan quand son board le dit** : `plan = true` sur un `[[types.artifacts]]` de forme `file`, dans un
  type de carte dont un autre artefact porte `contract` (sinon il n'y aurait rien à recouper), au plus un par type de carte. Le cœur
  ne nomme ni le plan ni un type de carte : un type qui ne déclare rien est exempt (la carte `quick`).
- **Le bloc** : un seul bloc de code clôturé dont la chaîne d'information est exactement `toml contract`, un seul fichier `.md`. Un
  exemple de syntaxe dans un plan s'écrit en bloc `toml` simple. Il contient `[[tickets]]` et rien d'autre ; chaque ticket a `id` (un
  mot, unique), `criteria` (au moins un `Cn`) et, facultatifs, `bricks`, `edges` (`+a→b`, `-a→b` : `a` importe `b`) et `interfaces`
  (`+brique:Nom`, `-brique:Nom`), dans le vocabulaire du rapport de mesure (310). La forme est fermée : une autre clé, `tests`
  comprise (c'est la preuve qui déclare son critère), est refusée `CONTRACT` avec le ticket en cause. Une brique ou un nom inconnus ne
  sont pas refusés : la promesse n'est pas tenue et finit « sans preuve ».
- **Lu au dépôt, gardé avec lui** (`content`, comme les critères : ni colonne ni migration), puis recoupé dans `Cards.deposit`, dans
  le bloc `prepare` : un refus jette les fichiers copiés. Le contrôle ne s'applique que si le dernier cadrage de la carte porte des
  critères : un cadrage d'avant la 308, ou un type sans contrat, n'a rien à recouper, et rien n'est rétroactif.
- **Quatre refus `CONTRACT`** (`card/contract.py`, `crossed`) : pas de bloc ; un ticket cite un `Cn` que le cadrage ne promet pas ; un
  `Cn` n'a aucun ticket ; un critère promis `structure` dont aucun ticket ne promet de brique, d'arête ni d'interface. Le plan ne liste
  pas de preuves : il ne peut retirer que `structure`, et en ajoute dès qu'un ticket en promet. Le contrôle porte sur la forme de la
  promesse, jamais sur l'état des preuves.
- **Une limite.** Une promesse de structure dit ce que la carte fait bouger, jamais ce qu'elle laisse en place : un critère négatif
  (« schema.lock ne bouge pas ») se prouve par un test.

## Amendement (carte 309, suite) : les cases se remplissent, la revue conteste, le relevé compte

La 309 remplit la grille de la 308. Une seule règle la calcule (`card/contract.py`, `grid`), et la console ne calcule rien.

- **D4 : une capture cite son critère dans `expect`.** On lit le `expect` de la capture, ou à défaut celui de sa clé dans le plan (la règle
  de l'onglet Captures, `artifact.proofs`) : `C2` comme mot entier, ou `309:C2` ; `308:C2` ne compte pas. Seule la dernière version de chaque
  type de forme `captures` compte, et seule une clé dont la capture « après » existe. La case Capture passe à `to_see`, jamais à
  `verified` : seul l'œil du Directeur prouve une capture. La case Test suit D1 : `verified` avec ses tests et le commit mesuré, `unmeasured`
  (raison `fast`) quand les sources déclarent un test que la suite rapide n'a pas lancé.
- **D5 : un constat est un repère `[Rn]` ou `[Rn: C3, C5]`**, le premier mot d'une puce ou d'un titre Markdown, hors bloc de code. Le board
  marque l'artefact qui porte la revue par `findings = true` (forme `file`, un seul par type de carte ; le cœur ne nomme pas la revue). Le
  repère est lu au dépôt et gardé dans `content` comme `[Pn]` (ADR 0113) : ni colonne ni migration. Un même `Rn` posé deux fois refuse le
  dépôt (`FINDING`, avec les deux lignes). Seul le dernier dépôt du type compte. Un constat qui nomme un critère du contrat **conteste** sa
  ligne, quel que soit l'état de ses cases ; un constat qui n'en nomme aucun (ou seulement des inconnus) va **hors contrat**. La gravité
  n'est pas lue. Ce que l'agent affirme ailleurs (« C1 tenu », un test dont le nom cite C1 sans le déclarer) ne colore aucune case.
- **D6 : le relevé.** Une fois la carte à sa validation (`Cycle.validating`, déjà celle de la structure : la décision de clôture est attendue
  ou prise depuis le dernier dépôt de ses pièces, ou la carte a fini en succès), une case promise qu'aucune preuve n'a jugée est `unproven`
  (« sans preuve »). Après un « Corriger », la carte repasse en `promised`. Aucune condition de Cycle ne lit le contrat : aucune transition
  n'est refusée.
- **D7 : l'état d'une ligne est celui de sa pire case**, dans l'ordre `contested`, `unproven`, `unmeasured`, `promised`, `to_see`,
  `verified` : un trou ne se cache jamais derrière une case verte. Le décompte (`ContractView.tally`) compte des lignes par état, puis les
  constats hors contrat (`off`), un zéro omis. `ContractView.judged` dit que la carte est à sa validation : la console montre alors le
  bandeau du verdict (`Contrat : 5 vérifiés · 1 à voir · 1 contesté · 1 sans preuve · 2 hors contrat`), et `debussy card show` ajoute la même
  chose à sa ligne de contrat.
- **D8 : le vocabulaire.** Chez Artefact, `Proof` désigne une clé de capture : la preuve du contrat reste une *case* (`ContractCell`).
  Mots nouveaux au glossaire : constat, relevé, hors contrat.
