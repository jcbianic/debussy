# ADR 0017 — Le board : un fichier TOML de l'instance qui pilote, sa définition active dans le registre, la carte qui lui demande

**Statut** : accepté (2026-11-08, le Directeur : « Je confirme l'ADR 0017 et le glossaire ») ; son premier amendement (A1 à A4), confirmé (2026-11-09, le Directeur). Première livraison : la brique Board, ses quatre endroits, la grammaire
de son fichier, les déplacements d'une carte jugés par son board, son master. *Amendé le 2026-11-08* (voir « Amendement ») : pas
encore de condition d'entrée (`when`), les déplacements offerts à une carte sont ceux que son board admet, une carte hors du board
peut aller à n'importe lequel de ses états.
**Amendé par l'ADR 0076 (2026-11-19), D1** : l'id du fichier est émis par le système, au format de cet ADR, jamais choisi ni tapé ; `board create` ne prend plus d'id (D1 bis se lit sans).

La carte est une coquille (ADR 0014, ticket #136) : son état est un mot que le core garde sans le comprendre. Le **board** lui donne
son sens. Les décisions déjà prises (#76, #134, #136) : une instance est une collection de boards ; un board est **un seul fichier
texte qui pilote** (fin du `board-self.yaml` qui décrit sans piloter) ; il déclare les états, les types d'artefact et, par état, des
conditions d'entrée en quatre formes ; un board invalide est refusé au chargement et l'ancienne version valide reste active ; le board
possède les sessions de ses superviseurs. Cet ADR fixe la forme du fichier et la place de la brique.

## Les décisions

**D1. Le fichier d'un board est du TOML, `boards/<id>.toml` dans le dépôt de l'instance.** Son id est le nom du fichier. TOML et non
YAML : la bibliothèque standard le lit (`tomllib`, sans dépendance), la définition de l'instance l'est déjà (`debussy.toml`), et sa
grammaire ne laisse pas de place aux ambiguïtés de YAML (types implicites, indentation). Le Directeur l'édite à la main, depuis la
console (la page du board, onglet « Définition ») ou par `debussy board edit`. **Un board n'existe que dans une instance** (le
Directeur, 2026-11-08) : sans instance, il n'y a pas de dossier des boards, rien ne se crée ni ne s'édite.

**D1 bis. Créer un board, c'est demander à une session de l'écrire** (le Directeur, 2026-11-08 : « la session fait tout »). Le
Directeur donne un id, un nom et ce que le board doit faire, en mots (console, `debussy board create`). Debussy démarre une session
d'**auteur** dans le dépôt de l'instance : owner `board:<id>`, rôle `board-author`, nommée `author-<id>`, à qui il donne la grammaire,
un exemple et la marche à suivre : écrire `boards/<id>.toml`, le vérifier (`debussy board check --file …`) jusqu'à ce qu'il passe, le
commiter seul. Le board existe dès que son fichier est là et valide : la passe l'enregistre (D3). D'ici là, la liste des boards le
montre « en création », avec sa session. Une deuxième demande pour le même id est refusée tant que sa session d'auteur n'est pas
archivée.

**D2. La grammaire est fermée.** Toute clé est connue, une clé inconnue est une erreur (une faute de frappe ne passe pas en silence) :

    [board]        name (requis), description
    [[states]]     id (un mot, la valeur que l'état d'une carte prend), label, start = true, from = [états], when = condition
    [[columns]]    id, label, states = [états]      facultatif ; sans : une colonne par état ; avec : chaque état dans une colonne
    [[artifacts]]  id, label                        les types d'artefact que les cartes du board portent
    [master]       model, instructions              la session que le board possède pour veiller sur lui

Une carte naît dans le premier état (ou celui qui porte `start = true`). `from` dit d'où l'on peut entrer dans un état (sans : de
partout). `when` dit ce qui doit tenir pour y entrer, dans les quatre formes de #136, combinables :

    { artifact = "diff" }                 un artefact de ce type (déclaré dans [[artifacts]]) est sur la carte
    { verdict = "go", by = "director" }   ce verdict a été posé (by : director | session | engine, facultatif)
    { children = "done" }                 toutes les cartes enfants sont à cet état (vrai sans enfant)
    { event = "note" }                    le journal de la carte a une ligne de ce genre
    { all = [...] }, { any = [...] }      et, ou ; une liste de conditions vaut `all`

Le fichier est lu en entier et vérifié en entier (états, colonnes, types référencés) ; la première erreur est refusée avec sa place
(`states[2].from : 'x' n'est pas un état du board`). La grammaire est dans `core/domain/debussy/board/model.py`.

**D3. Le registre garde que le board existe et sa définition active.** La table `boards` (id, nom, la définition active, qui l'a créé,
quand) : la définition active est le dernier texte valide du fichier. Le fichier est ce que le Directeur édite ; le registre, ce sur
quoi Debussy tourne. Un fichier édité en une erreur ne laisse donc jamais un board sans ses états : la page du board montre le fichier
à côté de sa définition active (`same`, `changed`, `invalid` avec la raison, `missing`). La passe du moteur lit le dossier : un
fichier valide sans board est enregistré (par le moteur), un fichier valide modifié est adopté, un fichier invalide laissé de côté.
Éditer par la console ou le CLI vérifie, écrit et adopte d'un coup, ou refuse sans rien changer.

**D4. La carte demande à son board ; le board ne connaît pas les cartes.** Dans les couches du domaine, Card est au-dessus de Board,
lui-même au-dessus de Session. À la création, une carte posée sur un board doit nommer un board qui existe, et naît dans son premier
état. Pour changer d'état, la carte rassemble ses faits (son état, les genres de son journal ; ses artefacts, verdicts et enfants
quand ils existeront) et le board juge (`Boards.admit`) : un état qu'il déclare, depuis là où est la carte, ses conditions tenant. Une
carte sans board prend toujours n'importe quel mot. Les cartes d'un board rangées dans ses colonnes, chacune avec les états où elle peut
aller (le `from` de son board : `Boards.targets`), sont une vue de la Carte (`Cards.on_board`, `GET /cards/board/{id}`) : la console
les dessine sans rien calculer (ADR 0016), et la couche Board n'importe rien de la couche Carte.

**D5. Le master du board est une session qu'il possède.** Owner `board:<id>`, rôle `board-master`, nommée `master-<id>`, démarrée au
premier message (`debussy board tell`, ou le rail de la page du board) avec les instructions du fichier et un résumé du board (ses
états, ses règles, les commandes pour lire et déplacer ses cartes) ; les messages suivants vont à la même session, réveillée même
archivée. Rien n'est stocké sur le board : son master est trouvé parmi les sessions qu'il possède, comme les sessions d'une carte.

## Ce qui est livré, ce qui suit

Livré : la brique (`debussy board create|check|show|list|edit|tell|sync`, `/boards`, la page des boards avec sa recherche et les boards
en création, la demande d'un board à sa session d'auteur, la page d'un board avec ses colonnes de cartes à déplacer, l'éditeur de sa
définition, son master dans le rail) ; les déplacements d'une carte jugés par son board.

Suit : les artefacts, les verdicts et le graphe de cartes (les conditions `artifact`, `verdict`, `children` sont lues et vérifiées
dès maintenant, mais tant que la carte n'a ni artefact, ni verdict, ni enfant, elles ne tiennent pas, ou pour `children`, toujours) ;
les genres de ligne du journal que le board déclare (#165) ; les autres rôles d'un board (orchestrateur, superviseurs, `deliverer`,
#76) ; le réveil du master par la passe (aujourd'hui, seul un message le réveille) ; qui a le droit d'éditer un
board (le Scope d'un rôle, #76).

## Amendement (2026-11-08, revue « Board et Carte doivent mieux fonctionner ensemble »)

D2 et D4 sont amendés ; le reste tient. **Confirmé** (2026-11-09, le Directeur) : le retrait des conditions d'entrée est définitif
jusqu'aux tickets qui donnent à la carte ce qu'elles lisent.

**A1. Pas encore de condition d'entrée.** *(Remplacé par l'ADR 0021 : les conditions `artifact` et `decision` reviennent.)* Une carte n'a aujourd'hui ni artefact, ni verdict, ni enfant, et son journal n'a que deux
genres de ligne, que le core écrit lui-même (`created` à sa création, `state` à chaque état, y compris le premier sur un board). Les
quatre formes de D2 jugeaient donc toujours de la même façon : `artifact` et `verdict` ne tenaient jamais (l'état était
inatteignable), `children` tenait toujours, `event` tenait toujours pour `created` et `state` et jamais pour un autre mot. Un board
pouvait sembler garder une entrée et ne rien garder. `when` est retiré de la grammaire (et `all`, `any` avec lui) : un fichier qui
l'écrit est refusé avec sa place et la raison (`states[1].when : pas de condition d'entrée…`). `event` aussi : les genres de ligne
qu'un board pourrait déclarer sont la question ouverte de #165 ; tant qu'elle n'est pas tranchée, une condition sur le journal ne
lirait que ce que le core écrit à coup sûr. Les conditions reviennent, chacune avec le ticket qui donne à la carte ce qu'elle lit
(artefacts, verdicts, graphe de cartes, genres de ligne du board). `[[artifacts]]` reste, purement déclaratif (le Directeur,
2026-11-09) : il ne garde rien.

**A2. Les déplacements offerts sont ceux que le board admet.** `Boards.targets` calculait les états où une carte pouvait aller par
`from` seul, quand `Boards.admit` jugeait aussi `when` : la console offrait des déplacements que le board refusait ensuite. La
brique Board calcule désormais, pour chaque autre état, le jugement de `admit` lui-même (`Boards.moves` : l'état, son libellé, et la
raison du refus, vide quand il admet) ; la carte le porte dans ses vues (`PlacedCard.moves` sur le board, `CardDetail.moves` pour
une carte seule), le CLI l'écrit (`debussy card show`), la console grise un déplacement refusé avec sa raison et ne laisse pas
glisser une carte sur un état refusé. La règle est calculée une fois, dans la brique (ADR 0016). La carte ne rassemble plus de
faits : le board ne lit que son état (`Boards.admit(board, état, vers)`).

**A3. Une carte hors du board va à n'importe lequel de ses états.** Un board édité peut retirer l'état où sont des cartes (elles
sont alors « hors du board ») ; si tous ses états ont un `from`, aucune ne pouvait plus bouger. Une carte à un état que son board ne
déclare pas (ou à aucun) peut donc entrer dans n'importe lequel de ses états, quel que soit leur `from` ; une fois sur un état du
board, son `from` s'applique de nouveau (le Directeur, 2026-11-09 : non plus seulement l'état où une carte naît).

**A4. Une carte posée sur un board encore en création** est refusée en le disant (la session d'auteur qui l'écrit), et non par un
simple « pas de board ».

## Amendement (2026-11-09, le Directeur : « le board est une sous-page de l'instance »)

**A5. Dans la console, un board a deux pages, et une carte se crée et se voit dans son board.** *(Son « sans rail » est remplacé
par A7.)* Ses cartes (`/boards/<id>`), que son
entrée de la barre latérale ouvre (un board défini, une entrée : la plupart des instances n'en ont qu'un), sur toute la largeur, sans
rail ; une carte y est posée (« Nouvelle carte ») et s'y voit (`/boards/<id>/cards/<n>`, l'entrée du board restant la page courante).
La liste des boards et la configuration de chacun sont des pages de l'instance (`/instance/boards`, `/instance/boards/<id>` : sa
définition, et dans le rail ses états, son master et les sessions qui le configurent). La liste des cartes n'en crée plus ; elle
deviendra l'exploration des types de carte, quand ils seront conçus. Une carte sans board reste vue parmi les cartes.

**A6. Un board a un dépôt et un clone** (le Directeur, 2026-11-09 : « le Product par défaut, on peut désigner un chemin »). Son
dépôt est celui que ses cartes font avancer : le Product de l'instance par défaut, un autre s'il le nomme (`repository =
"owner/name"` dans `[board]`, que la session d'auteur écrit quand le Directeur en donne un à la création). Son clone est une copie
git de ce dépôt sur la machine : au chemin désigné pour lui (à la création, ou sur sa configuration), sinon Debussy le fait dans le
runtime de l'instance (`<runtime>/clones/<id>`). Le chemin désigné est propre à la machine : il est gardé dans le registre
(`board_clones`, une ligne par id, posée dès la demande, avant que le board existe), pas dans le fichier versionné. Le clone est fait
à la demande (`debussy board clone`, le bouton « Cloner »), verrou relâché ; un échec de git est un refus (409, sortie 3). Les
sessions des cartes y travailleront quand elles existeront ; aujourd'hui, l'auteur et le master travaillent dans le dépôt de
l'instance. *Amendé par l'ADR 0056 : un board a des dépôts, un par défaut ; ce qui précède vaut pour le dépôt par défaut.*

## Amendement (2026-11-09, le Directeur : « on aura la plupart du temps trois colonnes, tu peux prévoir un rail à droite rétractable »)

**A7. Les cartes d'un board prennent toute la largeur, à côté d'un rail repliable.** Ses colonnes (la plupart des boards en ont
trois) se partagent à parts égales la largeur de la page, au lieu d'une largeur fixe, et ne défilent de côté que lorsqu'elles ne
tiennent plus. À droite, le rail du board, celui de sa configuration sans son dépôt : ses faits, ses états et leurs règles, son
master (à qui l'on parle d'ici aussi) et les sessions qui le configurent. Son bouton le replie en une gouttière qui rend sa largeur
aux colonnes ; le pli vaut pour toutes les pages, comme ailleurs. Cela remplace le « sans rail » de A5.

## Amendement (2026-11-09, le Directeur : « que chaque board ait une petite identité visuelle, notamment une icône, pour les repérer et les distinguer »)

**A8. Un board a une allure : une icône et une couleur, que son fichier déclare.** `icon` et `color` dans `[board]`, facultatives :
sans icône, celle d'un board (`kanban`) ; sans couleur, aucune. Chacune se prend dans une liste fermée, que la brique tient
(`model.ICONS`, une cinquantaine de noms d'icônes de Lucide, celles que dessine la console ; `model.COLORS`, huit couleurs) : comme le
reste de la grammaire (D2), un nom hors de la liste est une erreur refusée avec sa place et les choix possibles, pas une case vide
dessinée en silence. La vue du board la porte (`BoardView.icon`, `color`), le CLI l'écrit (`debussy board show`), la console la
dessine : l'icône sur une tuile de sa couleur dans l'entrée du board de la barre latérale, à côté du titre de ses deux pages, dans la
liste des boards. Une couleur est une **teinte** que chaque skin définit, dans ses deux modes (`--sk-tint-<couleur>`) : elle reste
lisible quel que soit le skin. La session d'auteur la choisit à la création, pour distinguer le board des autres boards de
l'instance ; le Directeur la change en éditant le fichier. Un test du core tient l'accord des deux côtés : chaque couleur est une
teinte de chaque skin, chaque icône une icône que la console embarque.

## Amendement (2026-11-09, le Directeur : « Card, via build.py »)

**A9. Le brief du master ne nomme aucune commande de la carte.** D5 donnait au master, avec ses instructions et le résumé du board,
« les commandes pour lire et déplacer ses cartes » : la brique Board écrivait donc `debussy card list|show|state`, des verbes de la
brique Carte, au-dessus d'elle (D4 : le board ne connaît pas les cartes). Ces lignes sont désormais celles de la brique Carte
(`debussy.card.commands_on_board`), que la racine de composition donne au board (`board.wire(…, cards=…)`) : elles changent avec les
commandes qu'elles nomment. Le board de départ (`starter`) ne nomme plus de commande non plus. `core/tests/test_architecture.py`
(`test_a_brick_names_no_command_of_a_brick_above_it`) échoue dès qu'une brique nomme, dans son domaine, la commande d'une brique ou
d'un module au-dessus d'elle.

## Options écartées

- **Une icône libre, n'importe quel nom de Lucide** (A8) : une faute de frappe passerait la vérification et laisserait une case vide
  dans la console ; le core ne connaît pas les quelque 1 600 noms de Lucide, et la console ne peut pas dire qu'une icône manque. Une
  couleur libre (`#1d6f7d`) ne suivrait ni le skin ni le mode sombre.
- **YAML** : il faudrait une dépendance (ou le lecteur maison de `main`, un sous-ensemble à maintenir) pour un format plus ambigu.
- **La définition seulement dans le fichier, relue à chaque acte** : un fichier cassé casserait le board, et rien ne dirait sur
  quelle définition une carte a bougé. Seulement dans le registre : le Directeur ne pourrait plus l'éditer ni la versionner avec
  son instance.
- **Le board au-dessus de la carte** (il lirait ses cartes et les déplacerait) : la carte pourrait alors changer d'état sans lui
  par son propre verbe ; pour l'empêcher, il faudrait injecter la règle du board dans la carte, une dépendance circulaire.

## Amendement (2026-11-09, le Directeur : « le board master un peu plus visible, dans le header, pour ouvrir les discussions avec lui ; que le board se dote d'un journal »)

*Proposé, à confirmer par le Directeur.*

**A10. Le master a sa pastille dans l'en-tête de la page du board, et son panneau est la conversation avec lui.** Le Directeur : « le
board master un peu plus visible, avec un peu d'espace dans le header, pour pouvoir ouvrir les discussions avec lui », puis, à la
question de l'endroit : « header de la page du board » — pas celui de l'application, déjà chargé (la machine, le quota, la version) et
commun à toutes les pages. La page du board (ses cartes, sa configuration) porte donc, en premier de ses actions, la pastille de son
master : une couronne, « Master », le statut de sa session et ce qui l'attend, ou « à démarrer » ; un clic ouvre un panneau où se lit
la conversation, dessinée par les composants de la couche Session (une session ne se montre que par eux), avec de quoi lui parler en
dessous (le premier message le fait naître, par le board) et un lien vers sa page. Le master est celui que la lecture du board porte
déjà (`BoardDetail.master`) : le panneau ne lit sa session que tant qu'il est ouvert. Le rail du board garde son champ « Dire au master ».

**A11. Un board a un journal.** Comme celui d'une carte, c'est la liste ordonnée, en ajout seul, de ce qui lui est arrivé, chaque ligne
typée et signée par qui l'a déclarée (`board_journal`, une table de la brique Board). Le core écrit quatre genres : `created` quand la
passe l'enregistre (les boards déjà là reçoivent la leur à la migration, signée par qui les avait enregistrés), `defined` à chaque
définition adoptée, par une édition (signée par qui l'édite) ou par la passe (signée par le moteur), avec les états gagnés et perdus
(`+review -qa`, calculés dans la brique) ; `told` pour chaque message dit à son master, signé par qui le dit ; `note`, une ligne libre
écrite par son master ou le Directeur (`debussy board note`, `POST /boards/{id}/journal`, la console). Le journal vient avec le board
(`debussy board show`, `GET /boards/{id}`) ; dans la console, il est une vue de la page du board, choisie dans son en-tête à côté de
ses cartes (`?view=journal`), avec de quoi y noter. Le brief du master lui dit comment noter. Le journal du board ne lit pas celui de
ses cartes : la brique Board ne nomme pas la brique Carte (ADR 0016) ; rassembler les deux serait une vue de la Carte. C'est le « journal du board » qu'annonce l'ADR 0028 (D3 : les agents d'un board partagent un rôle, jamais une
mémoire ; la mémoire qu'ils partagent vit là) : le master y note ce qu'il apprend d'une carte à la suivante.

## Amendement (2026-11-13, carte 74 « Agent du Core »)

*Proposé, à confirmer par le Directeur.*

**A12. Aucun envoi du Core ne porte plus de consigne : A9 change d'objet.** A9 faisait écrire à la brique Carte les commandes du master
et la racine de composition les donnait au board (`card.commands_on_board`, `board.wire(…, cards=…)`), pour que le board ne nomme pas
une commande d'au-dessus. Le Directeur (carte 74) en va à la source : le Core ne déclare plus d'identité d'agent ni de consigne ; ce
qu'un agent doit faire, et les commandes `debussy …` qui le disent, s'écrivent dans l'agent de l'instance, qu'elle tire d'un template
(ADR 0032, 0042). La règle, dans ses mots : « seules les consignes et les grammaires partent des envois du Core ; les pointeurs de lecture restent dans le Core ; le Core ne déclare plus aucune identité d'agent ni consigne ; il fournit des templates que l'instance tire ; la doc calculée est le follow-up #536 ». Ce qui reste d'un envoi : la **donnée** (ce qui change à chaque naissance), ses
**pointeurs** de lecture et, le temps que cette documentation n'existe pas, ses **grammaires** (celle d'un board, d'un agent, de
`debussy.toml`, le format des artefacts), des « grammaires poussées » que #536 retirera. `card.commands_on_board` et `cards=` n'ont donc
plus d'objet et seront supprimés ; `test_a_brick_names_no_command_of_a_brick_above_it` et `…_no_option_that_only_a_brick_above_it_takes`
restent, contre un prompt réintroduit. `NAMED_ABOVE` ne se vide pas : de trois entrées il passe à une, les deux messages de refus
`INVALID TO` de `board/definition.py`, que lit le Directeur.

*Amendé par la carte 456.* #536 a été fermée sans suite : les grammaires restent poussées et tirées du code, il n'y a pas de documentation calculée qui les retire.
La carte 456 a vidé puis supprimé la liste des consignes encore envoyées : la méthode passe dans les skills, et toute commande nommée hors de `IN_RUN` et de `PERMISSIONS` échoue.
