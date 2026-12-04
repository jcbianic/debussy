# ADR 0021 — L'artefact, la décision et l'orchestrateur : le board déclare, la carte garde, l'orchestrateur fait avancer

**Statut** : accepté (2026-11-09, le Directeur : « ok tu peux créer la PR, squash merge »). Vient de la question du Directeur : « le module board permettrait-il de définir dans une instance
un board qui se comporterait à peu près comme le board self de la v4 ? ». Amende l'ADR 0017 (A1 : les conditions d'entrée
reviennent, deux formes sur quatre).
*Amendé par l'ADR 0022* : artefacts, décisions et orchestrateur se déclarent dans un type de carte (`[[types]]`), que le board déclare.
*Amendé (carte 55)* : la clé `optional` d'un type d'artefact (voir « L'artefact optionnel » en fin de page).
*Amendé (carte 67)* : le `on` d'une décision peut nommer un artefact optionnel (voir « L'artefact optionnel dans une décision » en fin de page).
*Amendé (carte 340)* : le dépôt libre `free:<mot>` (voir « Le dépôt libre » en fin de page).
*Amendé par l'ADR 0060* : un dépôt est une ligne mince du journal **et** une rangée de la table `artifacts` (voir « L'artefact a sa table » en fin de page) ; D5 confirmée.

## Le contexte

Le board de la v4 (`core/etc/board-self.yaml` sur `main`) décrivait huit étapes, mais ses règles vivaient dans le code : le moteur
faisait passer une carte d'une étape à l'autre en lisant des faits qu'il fabriquait (un fichier de cadrage, une session qui tourne,
un `land.ok`, un verdict `go` dont le core connaissait le mot). C'est ce qui empêchait de séparer le core du fonctionnement de
l'instance : chaque nouveau board demandait du code (`docs/research/inventaire-regles-transition.md`).

En `v5`, un board déclare ses états et d'où l'on entre dans chacun ; il déclare des types d'artefact, mais rien ne les porte, et il
n'a plus de condition d'entrée (ADR 0017, A1) faute de ce qu'elle lirait. Une carte ne bouge que si quelqu'un appelle `card state`.

## Les décisions

**D1. L'orchestrateur fait avancer la carte ; le core ne fait rien bouger de lui-même** (le Directeur, 2026-11-09 : « c'est vraiment
une session d'orchestration qui délègue le travail et qui fait avancer la carte »). Pas de passe de la carte, pas de transition
automatique, pas de session déclarée par état, pas de rôle de livraison dans le core : l'orchestrateur d'une carte délègue, dépose
les artefacts, demande les décisions et déplace la carte (`debussy card state`). Le core tient la grammaire et les conditions : le
board refuse un déplacement qui ne tient pas, c'est tout.

**D2. L'orchestrateur est une session que la carte possède, démarrée à sa création** (le Directeur, 2026-11-09). Un board qui le
déclare (`[orchestrator]`, `model` et `instructions`, comme `[master]`) en donne un à chacune de ses cartes : owner `card:<id>`, rôle
`card-orchestrator`, nommée `card-<id>`, dans le clone du board s'il est là (ADR 0017, A6), sinon dans le dépôt de l'instance. Son
premier message dit ses instructions, la carte, son board en quelques lignes (états, conditions, artefacts, décisions) et les
commandes pour la lire et la faire avancer. Un board sans `[orchestrator]` n'en donne pas : ses cartes avancent à la main. Le
démarrage suit la création de la carte, hors de sa transaction (le verrou du registre ne garde que la connexion) : s'il est refusé
(la pause), la carte reste, sans orchestrateur, et le premier message qu'on lui dit (`debussy card tell`, la console) le démarre.

**D3. Un artefact est un fichier déposé sur la carte, gardé là où vit l'état** (le Directeur, 2026-11-09 : « en dehors du worktree
de la carte, probablement là où vit l'état, comme un stockage media »). `debussy card artifact --id N --type demo --file x.gif` copie
le fichier dans `<runtime>/media/cards/<id>/` et l'inscrit au journal (une ligne `artifact`, signée) ; le type doit être déclaré
par le board (`[[artifacts]]`). Un dépôt ne remplace rien : plusieurs fichiers d'un même type (un GIF et des captures) sont plusieurs
dépôts, et le dernier date le type. Le worktree d'une session peut disparaître ; l'artefact, non. La console le sert
(`GET /cards/{id}/artifacts/{n}`).

**D4. Une décision est déclarée et nommée par le board ; le core n'en connaît que la forme.** Le core ne sait pas ce que veut dire
« Go », « Réviser le cadrage », « Validé » ou « Corriger ». Le board déclare chaque décision : son id, son libellé (« Verdict de
cadrage »), les artefacts sur lesquels elle porte (`on`), qui la prend (`by`), et ses options, chacune avec son libellé, si elle est
**verte** (`green = true` : elle ouvre la condition) et si elle demande une note (`note = true`) :

    [[decisions]]
    id = "framing"
    label = "Verdict de cadrage"
    on = ["framing"]
    by = "director"
    options = [
      { id = "go", label = "Go", green = true },
      { id = "revise", label = "Réviser le cadrage", note = true },
    ]

`debussy card decide --id N --decision framing --option revise --note "…"` l'inscrit au journal (une ligne `decision`, signée). La
carte refuse une décision que son board ne déclare pas, une option qu'elle n'a pas, une note manquante, une décision dont un
artefact de `on` n'a jamais été déposé, et la décision d'une session quand le board dit `by = "director"` (le Directeur,
2026-11-09 : « si le gate dit verdict du directeur, la session ne peut pas override »). Sans `by`, le Directeur ou une session la
prend. Ce droit garde d'une erreur, pas d'un adversaire (ADR 0018). Une option qui n'est pas verte ne déplace rien : la carte
transmet la décision et sa note à son orchestrateur, qui lit et ramène lui-même la carte où il faut.

**D5. Les conditions d'entrée reviennent, en deux formes** : `when = { artifact = "demo" }` (un artefact de ce type a été déposé) et
`when = { decision = "framing" }` (la décision est **verte et fraîche**). Une liste de conditions vaut toutes. **Fraîche** : la
dernière décision `framing` est postérieure au dernier dépôt de chaque artefact de son `on` ; une validation ancienne ne laisse pas
passer une démo refaite depuis. L'ordre est celui du journal, pas l'horloge (à la seconde). Une option est verte selon la définition
active du board. `children` et `event` restent absents : leurs tickets (le graphe de cartes, #165) les ramèneront.

**D6. Ce qui attend une décision est calculé par la brique.** La carte dit, dans sa vue, les décisions qu'on attend d'elle : celles
qu'une condition d'un état où elle peut aller (par `from`) demande, dont les artefacts sont déposés, et qui n'ont pas été prises
depuis leur dernier dépôt. La console les dessine avec leurs options, sans rien calculer (ADR 0016) ; c'est ce qui remplace l'étape
« Attente du verdict » de la v4 : attendre le Directeur n'est pas un état, c'est une décision attendue.

**D7. La carte transmet chaque décision à son orchestrateur**, sauf celle qu'il a prise lui-même : un message à sa session, qui la
réveille même archivée. Le journal reste la vérité ; le message est un réveil. S'il est refusé (la pause), la décision reste au
journal, et l'orchestrateur la lit en relisant sa carte.

## Ce que la carte garde, et où

Le journal reste la seule vérité (le glossaire) : un dépôt et une décision sont des lignes du journal, avec leurs données (une
colonne `data` en JSON : le type et le fichier d'un artefact ; la décision, l'option et la note d'une décision). Pas de table de
plus. Les fichiers sont dans `<runtime>/media/cards/<id>/`, nommés par le numéro de leur ligne.

## Options écartées

- **Un verdict à mots fixes** (`go`, `reframe`, `close` de la v4, ou `{ verdict = "go" }` de la première grammaire de l'ADR 0017) :
  le core connaîtrait le sens d'une décision, et chaque board parlerait les mots de self.
- **Une option qui dit où va la carte** (`to = "framing"`) : le core déplacerait la carte lui-même, ce que D1 écarte. L'orchestrateur
  lit la décision et déplace ; le board refuse ce qui ne tient pas.
- **Une passe de la carte qui fait entrer une carte dans un état dès que sa condition tient** : c'est le piège de la v4, le core qui
  fait le travail de l'instance.
- **Distinguer « Go transmis » et « Construction »** : c'est le statut de la session de l'orchestrateur, que la carte montre déjà,
  pas un état de la carte.
- **L'artefact dans le worktree ou le dépôt** : un worktree disparaît, et une capture n'a rien à faire dans l'historique du produit.
- **Des tables `card_artifacts` et `card_decisions`** : deux vérités à garder en phase avec le journal.

## Ce qui suit

Le graphe de cartes (`children`), les genres de ligne qu'un board déclare (#165), le réveil du master par la passe ; le dépôt d'un
artefact depuis la console ; un artefact qui n'est pas un fichier (un lien vers une PR), à sa deuxième utilisation.

## L'artefact optionnel (amendement, carte 55)

Un type d'artefact se déclare `optional = true` (défaut `false`) quand une carte peut ne jamais le porter : les captures d'un changement
sans écran. Sa carte ne le montre alors qu'à son premier dépôt (`Cards.get` ne le met pas dans `groups` tant que son compte est nul ;
une catégorie sans type est omise) ; versions et compte ne changent pas, ni la forme de la vue, donc ni la console ni ses types.

- **Une garde à la lecture du board** : un type `optional` que nomme une condition `{ artifact = … }` ou le `on` d'une décision est refusé
  (« un artefact optionnel ne peut pas être exigé »). Il serait à la fois caché et bloquant ; une contradiction se dit à l'écriture.
- **Il réapparaît au premier dépôt seulement**, pas quand l'orchestrateur l'attend : attendre, c'est exiger, et la garde l'exclut.
- **Écartée** : lever l'exigence de `demo` pour que les changements backend passent. Le board sépare plutôt la preuve (`demo`, exigée) des
  captures (`screens`, optionnelles).

## L'artefact optionnel dans une décision (amendement, carte 67)

La garde de la carte 55 reste pour une condition d'entrée `{ artifact = … }` ; elle est levée pour le `on` d'une décision. `on` dit ce que
le verdict couvre ; il n'exige rien : le caractère facultatif reste porté par le type d'artefact (`optional`), les deux notions sont
indépendantes. La contradiction « caché et bloquant » disparaît, puisque l'artefact ne bloque plus.

- **Les pièces d'une décision**, pour une carte : les types requis de son `on`, plus les facultatifs **déjà déposés** (`cycle.model.pieces`,
  un seul calcul). Un facultatif non déposé est ignoré : le verdict est demandé, pris et reste vert sans lui.
- **Un facultatif déposé est couvert** : le verdict l'attend, la carte le montre parmi les pièces du verdict, la décision clôt sa version.
  Un seul verdict pour l'ensemble ; une remarque sur une pièce se fait par un commentaire d'artefact.
- **Toute pièce déposée après la décision la périme**, un facultatif déposé pour la première fois aussi : le Directeur ne l'avait pas vu.
  C'est le calcul de `green`, inchangé.
- **La fraîcheur ne se juge qu'à l'entrée d'un état** et pour dire ce qui est attendu, jamais rétroactivement : une carte déjà passée plus
  loin dont on dépose le plan n'est pas égarée. Si l'on rejugeait un jour le `when` de l'état courant (ADR 0065, D3), ce redépôt la rendrait
  égarée : à écrire alors, pour s'en garder.
- **La règle interactive s'applique à chaque pièce déposée** : un plan déposé avant un questionnaire est redéposé avec les autres pièces
  avant que le verdict soit redemandé.
- **Exiger le plan sur une carte** reste la demande de l'ADR 0044 (`demandable`) : les deux mécanismes se combinent.
- **Compatibilité** : un relâchement strict. Sans facultatif dans `on`, les pièces sont `on` ; ni migration ni changement du ledger.

## L'artefact a sa table (amendement, ADR 0060)

- **D3** : `debussy card artifact` inscrit le dépôt au journal par une ligne `artifact` **mince**, signée (son type, sa place), et dans la
  table `artifacts` du module Artefact par une rangée (ce qu'il est : fichier ou adresse, jeton, contenu de sa forme, commit, élagage), à
  la même place, dans une transaction. L'identité d'un artefact reste la place de sa ligne.
- **« Ce que la carte garde, et où »** : « Pas de table de plus » ne vaut plus pour l'artefact ; la décision, elle, reste une ligne du
  journal avec ses données. L'option écartée « des tables `card_artifacts` et `card_decisions` » reste écartée telle qu'elle était posée :
  une table qui remplace le journal et son ordre.
- **D5 confirmée** : l'ordre est celui du journal ; Board juge sur les places des lignes minces, sans changer.

## Le dépôt libre (amendement, carte 340)

Un handler qui doit laisser un livrable que le board ne prévoit pas était refusé (`ARTIFACT`) : il s'arrêtait, ou rangeait la pièce sous
un type déclaré qui n'était pas le bon.

- **D3 amendée** : le type d'un dépôt est déclaré par le board, **ou** `free:<mot>`, toujours déposable sur une carte de board. `<mot>`
  suit la règle `WORD` des types déclarés ; comme `WORD` interdit `:`, aucun type déclaré ne porte ce préfixe. Forme : un fichier
  (`--file`) ou un lien (`--url`, `--title`), jamais interactif, sans recette ni plan. Mêmes droits qu'un dépôt déclaré (ADR 0018) ; deux
  dépôts du même `free:<mot>` font deux versions. Une carte sans board reste refusée (`NO_BOARD`). Un type inconnu **sans** préfixe reste
  refusé : le contrôle des types déclarés ne change pas.
- **D5 amendée** : un type libre ne satisfait aucun `when = { artifact = … }` et n'entre dans aucun `on` ni aucune demande : le dépôt
  libre n'ouvre aucune porte et, côté ADR 0102, ne change pas celle d'une décision en cours.
- La console affiche ces dépôts à part, sous « Hors déclaration ».
- **Option écartée : le repli automatique** d'un type inconnu vers un dépôt libre. Une faute de frappe sur un type déclaré partirait en
  dépôt libre sans bruit, et le livrable attendu manquerait à sa porte.
