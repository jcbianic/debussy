# ADR 0029 — Armer une carte depuis une issue : le board déclare ses groupes d'issues, la carte garde l'issue d'où elle vient

**Statut** : proposé (2026-11-09), en attente de la confirmation du Directeur ; amendé par l'ADR 0101 (la provenance d'une carte n'est plus seulement l'issue : une demande d'évolution garde le lieu d'où elle vient, `cards.asked_from`). Vient de sa demande : « qu'un board ait la possibilité
de définir d'aller armer une carte depuis un groupe d'issues […] une nouvelle modale d'armement capable d'aller chercher des issues
(GitHub) selon des critères définis (assignee, statut, milestone) et de la sélectionner pour en faire une carte qui rentre dans le
processus ». Revu le même jour avec lui : « on sélectionne une issue à la fois », « le dépôt se définit au niveau de l'instance, les
filtres se définissent dans le ledger du board », plusieurs groupes, l'assigné au registre.

## Le contexte

En `v5`, une carte ne naît que de la main du Directeur ou d'une session (`debussy card create`, « Nouvelle carte ») : un titre et un
brief tapés. Le travail d'un Product est pourtant souvent déjà écrit ailleurs, dans les issues de son dépôt. La v4 avait les
**Entrées** d'un contexte (`intake.groups` dans `contexts/<id>.json` sur `main`) : les issues ouvertes de son dépôt, assignées à
quelqu'un, rangées en groupes ; un Go en faisait une idée, puis une carte « armée », et une issue déjà lancée n'était pas relancée.
Le mot **armer** vient de là. Ses critères étaient codés dans le moteur (un projet GitHub, un statut de projet), et l'issue lancée
n'était retrouvée qu'en relisant le texte des messages.

## Les décisions

**D1. Un board a des groupes d'issues, réglés à l'avance et gardés par le registre, pas par son fichier.** Le dépôt où il pioche est
défini au niveau de l'instance : c'est le **dépôt du board** (ADR 0017, A6 : le Product de l'instance, ou celui que son fichier
nomme ; son dépôt par défaut quand il en déclare plusieurs, ADR 0056). Les groupes et leurs filtres sont ceux de la machine, comme le chemin du clone : une table `board_issue_groups`, réglée depuis
la configuration du board (console), `debussy board group|ungroup` ou `PUT /boards/{id}/groups`, `DELETE /boards/{id}/groups/{g}` ;
rien n'est commité dans l'instance. Un groupe a un id (un mot), un libellé, et ses filtres, les trois que `gh issue list` sait
appliquer :

    state      open | closed | all (défaut : open)
    assignee   un login GitHub, ou @me (celui sous lequel gh est connecté) ; @me par défaut ; vide : n'importe qui
    milestone  le titre d'un milestone ; vide : n'importe lequel

Un board en a zéro, un ou plusieurs, dans l'ordre où ils ont été posés ; le premier est le défaut. Un `[[issues]]` écrit dans son
fichier est refusé (clé inconnue). Les filtres, en mots (« ouvertes · assignées à vous (@me) · milestone « v5 » »), sont calculés par
la brique Board et portés par sa vue (`IssueGroupView.criteria`) : la console et le CLI les montrent sans les recomposer ; le master
du board les apprend dans son premier message.

**D2. GitHub est lu par `gh`, connecté sur la machine ; Debussy ne garde ni jeton ni issue.** Comme pour le compte Claude Code
(ADR 0020), l'outil de la machine porte l'identité : `gh issue list --repo <dépôt> --state … [--assignee …] [--milestone …] --json …`,
100 issues au plus, les plus récentes d'abord (l'ordre de `gh`). La lecture est un verbe à part (`Boards.issues`), faite verrou
relâché, quand la console ou le CLI la demande, jamais à chaque tic ; rien n'en est gardé au registre. Un `gh` absent ou muet est
NOT_FOUND (`GITHUB`) ; un `gh` qui répond une erreur (non connecté, dépôt illisible, milestone inconnu) est REFUSED (`GITHUB`, 409,
sortie 3), avec ce qu'il a dit. `DEBUSSY_GH` nomme l'exécutable (défaut : `gh`).

**D3. Armer, c'est créer une carte depuis une issue d'un groupe de son board.** `Cards.arm(Arm(board, group, issue, type))`
(`debussy card arm`, `POST /cards/arm`) relit le groupe sur GitHub : l'issue doit y être encore (sinon refusé, `NOT_IN_GROUP` :
fermée, réassignée ?). Le titre de l'issue devient celui de la carte (sur une ligne, coupé à 120 caractères), son texte devient le
brief ; la carte naît ensuite comme toute carte de son board (son premier état, le type choisi ou le premier, son orchestrateur
démarré si son type en donne un), et son journal dit qui l'a créée.

**D4. La carte garde l'issue d'où elle vient, et une issue n'arme qu'une carte non archivée.** Une colonne `cards.issue`
(`owner/name#12`), fixée à la création comme le board et le type ; vide pour une carte qui n'est pas armée. Armer une issue qui a déjà
une carte non archivée est refusé (`ARMED`, avec son numéro) ; une fois cette carte archivée, l'issue peut en armer une autre. *Amendé
(carte 670) : pour la carte d'une routine, une issue ne s'arme qu'une fois (voir en fin de document).* La vue
d'une carte porte l'issue et son adresse (`issue`, `issue_url`), et son orchestrateur l'apprend dans son premier message, avec la
commande pour la lire (`gh issue view`). La lecture d'un groupe dit, pour chaque issue, la carte qu'elle a armée (`Cards.armable`) :
c'est la brique Carte qui le calcule, au-dessus de Board (ADR 0016).

**D5. Dans la console, on choisit une issue à la fois, et on la voit avant de l'armer** (le Directeur, 2026-11-09, sur prototype :
« approche B », parmi trois). La configuration du board montre ses groupes en tableau, au-dessus de sa définition (groupe, statuts,
assigné, milestone), et une ligne de champs en dessous en pose un ou change celui que « Modifier » remplit ; « Retirer » l'enlève. Sur
la page de ses cartes, « Armer depuis une issue » ouvre une modale à deux volets. À gauche, les groupes (au choix s'il y en a
plusieurs) et leurs filtres en mots, puis les issues du groupe, lues à l'ouverture (et sur « Relire ») ; une issue déjà armée montre sa
carte et ne se choisit pas. À droite, l'issue choisie : ses étiquettes, ses assignés, son milestone, son texte, son lien, et un seul
bouton, « Armer #N ». Le Directeur n'y choisit pas le type : la carte prend le premier type du board (une session peut en nommer un
autre, `debussy card arm --type`). La page d'une carte armée montre son issue, un lien vers GitHub.

**Question ouverte.** Le Directeur voudrait que le type soit « choisi par l'orchestrateur » ; mais le type est fixé à la création et
c'est lui qui donne l'orchestrateur (ADR 0022). Il faudrait un type qui change après la création, à trancher dans un amendement de
l'ADR 0022.

## Ce qui change dans le registre

Une colonne `cards.issue` (l'issue d'où la carte est armée ; vide sinon) et un index sur elle ; une table `board_issue_groups` (le
board, l'id du groupe, son libellé, ses filtres).

## Options écartées

- **Des filtres tapés dans la modale** plutôt que réglés à l'avance : deux armements du même board ne liraient pas les mêmes issues.
  Une recherche dans un groupe reviendra si un groupe devient trop grand pour se parcourir.
- **Les groupes dans le fichier du board** (`[[issues]]`, la première version) : l'assigné est celui de la machine (qui pioche), pas
  de l'instance ; le Directeur les veut au registre, non commités.
- **Un jeton GitHub gardé par Debussy** (l'API REST par la bibliothèque standard) : une identité de plus à garder et à renouveler,
  quand `gh` est déjà là pour les sessions.
- **Une brique ou une extension « GitHub »** : un seul utilisateur, le board, pour une lecture ; elle viendra avec un deuxième.
- **L'issue seulement dans le brief** : retrouver la carte d'une issue reviendrait à chercher dans du texte libre, comme la v4.
- **Le statut d'un projet GitHub** comme critère de lecture (la v4) : il demande GraphQL et le scope `read:project` ; le statut ouvert /
  fermé de l'issue suffit au premier usage. *Amendé (carte 34) : voir « Amendement : recherche et statut dans la modale ».* Les étiquettes (`labels`) suivront le même chemin si un board en a besoin.
- **Fermer ou commenter l'issue depuis Debussy** : rien n'est écrit sur GitHub ; l'orchestrateur le fait s'il le faut, avec `gh`.

## Amendement : recherche et statut dans la modale (carte 34, 2026-11-10)

À la demande du Directeur, la modale gagne une recherche et le **statut de l'issue sur son projet GitHub** (la colonne : Todo, In
progress…). `gh issue list --json projectItems` le donne (le projet et le statut de chaque place de l'issue), sans GraphQL écrit à la
main ni jeton gardé ; `IssueView.projects` le porte, `IssueListing.statuses` dit les statuts présents (chacun une fois).

- **Le statut n'est pas un filtre de la lecture** : `gh` ne filtre toujours que l'état, l'assigné et le milestone ; armer relit le
  groupe et accepte donc une issue quel que soit son statut. Le statut filtre la **liste de la modale**, que le Directeur change sur
  place (« Tous les statuts » ou l'un de ceux lus) ; la recherche (numéro, titre, texte, étiquettes) y porte sur ce qui a été lu, sans
  nouvel appel.
- **Un groupe peut nommer un statut** (`board_issue_groups.status`, `debussy board group --status`, la configuration du board) : c'est
  celui sur lequel la modale s'ouvre, tant que le Directeur n'en a pas choisi un autre. Vide : tous.

**Amendement (ADR 0056).** Un groupe d'issues nomme le dépôt qu'il lit : l'id d'un dépôt du board, ou, vide, son dépôt par défaut (un rôle, pas
un id : si le fichier renomme le défaut, le groupe le suit). Un groupe d'avant garde sa lecture. Un groupe dont le dépôt a quitté le fichier est
refusé à la lecture, pas lu ailleurs. `card issues` et `card arm` ne changent pas : le groupe porte le dépôt, et une carte armée garde `owner/name#N`.

**Amendement (2026-11-25, carte 168).** Une carte peut naître d'un agent comme d'une issue : `cards.learns` garde l'agent, fixé à la
naissance, comme `origin` garde l'issue. C'est la carte d'un apprentissage (*Learning card*), et seulement sur le board `self`
(`Boards.own`). Une seule carte ouverte par agent : la suivante est refusée `LEARNING`, sur le modèle de `ARMED` ; une carte terminée
par son board ou archivée n'est plus ouverte.

## Amendement : armer depuis une pull request (carte 442, 2026-12-10)

Une carte naît aussi d'une **pull request qui existe**, au point du processus où elle en est. Une PR ouverte par une autre équipe, une
autre instance ou à la main entre ainsi dans un board sans recopier son contexte, sans nouvelle branche et sans hub (ADR 0119).

- **Reprendre seulement.** La carte pousse sur la tête de la PR ; on n'empile pas de PR sur elle. Elle garde `owner/name#N` (`cards.pull`,
  un index partiel comme `cards.issue`), son titre est celui de la PR et son brief est le corps de la PR suivi du brief ajouté. Elle
  déclare à sa naissance une ligne `branch` (la tête et la base de la PR, dans le dépôt du board) : sa diff montre la PR dès sa naissance,
  et le handler ne crée pas `card-<n>`. Une naissance de plus sous `Cards.create` (`Pulled`), pas un verbe.
- **L'adresse** : `42`, `#42` (le dépôt par défaut du board), `owner/name#42` ou l'URL de la PR. Le dépôt est celui d'un dépôt du board,
  écrit comme le board le déclare.
- **Les refus.** `PULL` (adresse illisible : INVALID ; PR inconnue de GitHub : NOT_FOUND), `REPOSITORY` (INVALID), puis REFUSED :
  `FORK` (pousser sur un fork demande des droits que Debussy ne gère pas), `CLOSED`, `MERGED` (rouvrir se fait sur GitHub), `ARMED` (une
  carte non archivée l'a déjà ; archivée, la PR peut en armer une autre) et `HELD` (une carte ouverte la tient par un artefact `pr` :
  deux handlers sur une branche se marchent dessus). Une PR en brouillon est armée. `--pull` et `--issue` ensemble sont refusés.
- **Un état d'entrée par un type de reprise**, pas par une option : le type déclare son chemin (`states = [...]`, `docs/examples/reprise.toml`
  naît en revue) et ses gates suivantes (`demo`, `pr`). Le core ne change pas et les gates restent cohérentes. Le corps de la PR tient lieu
  de cadrage.
- **Des groupes de PR** : un groupe se déclare par labels, facultatifs depuis la carte 473 (et un assigné, un dépôt ; l'état « ouverte » est fixé) à côté des groupes
  d'issues, pour qu'un board voie les PR qu'une autre équipe lui adresse en posant un label. Ils sont livrés après la reprise par adresse.

Écartés : empiler une PR sur la PR (le besoin est de reprendre) ; une option « état d'entrée » sur l'armement (elle casserait les gates
et `verdicts()` ; *revenu dessus par l'amendement de la carte 473*) ; reprendre une PR de fork ou fermée ; transférer la tenue d'une PR tenue par une autre carte.

## Amendement (carte 473)

- **Groupe de PR sans label.** Les labels d'un groupe de PR sont facultatifs : aucun label, alors toutes les PR ouvertes du dépôt, 100 au
  plus. Le critère se dit « toutes les PR ouvertes (100 au plus) », par la brique `board` seule : ni la CLI ni la console ne recalculent la
  règle ou le libellé. Un groupe d'issues refuse toujours les labels.
- **Un état d'entrée choisi à l'armement, en revenant sur l'option écartée plus haut.** Le Directeur veut faire entrer chaque PR là où elle en
  est, sans un type par état : le type et l'état d'entrée sont deux choix indépendants. `--state <id>` (`Pulled.state`) est facultatif, ne
  vaut que pour `--pull`, et se limite aux états du chemin du type qui ne sont pas des fins ; sinon `STATE` (exit 2), le message listant les
  états permis. Pourquoi l'option ne casse plus rien : les portes d'entrée ne sont jamais jugées à la naissance (`_born` écrit l'état sans
  juger son `when`, déjà vrai de « Reprise » en `review`) ; les portes suivantes dépendent du type, de l'état et des faits, jamais du lieu de
  naissance, donc une décision sautée reste **due** (une carte `work` née en Revue doit encore le « Verdict de cadrage ») ; `verdicts()` ne
  décrit que le chemin d'un type depuis son état de naissance, qui ne change pas. Le cœur dit ce qui reste dû par état d'entrée
  (`CardTypeView.births`, règle de Cycle : décisions demandées plus loin et dont la porte est avant l'état choisi) : on avertit, on ne refuse
  pas. Quand l'état choisi diffère de la naissance du type, la ligne `state` de naissance dit « choisi à l'armement » et le premier message du
  handler le dit aussi ; sinon rien ne change. Ne s'ouvre pas : changer le type ou l'état d'une carte après sa naissance (D5, toujours ouvert).

## Amendement : les labels d'un groupe d'issues (carte 670, 2026-12-24)

Un groupe d'issues se filtre aussi par **labels** (`debussy board group --labels framed`), pour que le Directeur marque d'avance les
issues qui peuvent partir. Plusieurs labels : l'issue les porte tous (`gh issue list --label`, un par label) ; aucun : pas de filtre, comme
avant. La modale d'armement et `card arm` ne voient que ces issues : une autre est refusée (`NOT_IN_GROUP`). L'assigné reste `@me` par
défaut ; `--assignee ""` lit toutes les issues du label. Le nom du label est celui que l'instance choisit, le moteur n'en impose aucun.
« Un groupe d'issues refuse toujours les labels » (amendement de la carte 473) tombe. La colonne `labels` existait : aucune migration.
**Le label vaut le Go du Directeur** : un groupe d'issues que cite `arms` d'une routine est au Directeur seul (ADR 0041).

## Amendement : une routine n'arme une issue qu'une fois (carte 670, 2026-12-24)

D4 tient pour le Directeur et les autres sessions. La carte d'une routine (ADR 0041) est refusée (`ALREADY_CARDED`, avec le numéro)
dès que l'issue a eu une carte, **même archivée** : une issue abandonnée garde son label et n'est pas reprise seule. La lecture d'un
groupe le dit (`ArmableIssue.past`, la carte archivée née de l'issue) et compte ce qu'une routine peut encore prendre
(`ArmableIssues.left`).
