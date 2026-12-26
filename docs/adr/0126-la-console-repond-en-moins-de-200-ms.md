# ADR 0126 — La console répond en moins de 200 ms

**Statut** : proposé (2026-12-24), à la demande du Directeur : « que tout soit quasi-instantané, en dessous des 200 ms, avec tous les
leviers ». Amende les ADR 0014, 0020, 0087, 0095 et 0104 (voir *Ce que cela amende*).

## Le problème

Sur une instance au travail (14 boards, 612 cartes, 3 132 sessions, un ledger de 62 Mo), la console faisait attendre : le contenu de l'Accueil 597 ms
après un rechargement, celui d'un gros board 414 à 430, de la page Instance 472 ; 311 ms du clic à un board, 416 depuis une carte ; et de 200 à 700 ms
du clic à l'image qui montre ce qu'un acte vient de changer, 350 à 1 100 quand d'autres écrivent. Aucune cause unique. Une page faisait faire à la
passerelle un travail dont elle ne montrait rien ; le serveur puis le navigateur construisaient tout ce que la page peut ouvrir ; le navigateur ne
demandait ses lectures qu'une fois la page là ; et le moindre mouvement du ledger faisait relire et recalculer tout le reste.

Une mesure qui s'arrête au titre d'une page cache la suite. Reprise jusqu'au dernier changement visible, et sur une instance qui a une bibliothèque
branchée, elle a montré que le document, le diff ou les chiffres d'une carte, l'onglet d'un agent, les listes de la Bibliothèque ou le clone d'un board
venaient 60 à 200 ms après leur page, qui bougeait alors.

## Les décisions

**D1. La cible : 200 ms, du geste à ce qui se lit.** Du clic, de la touche ou du rechargement à la première image où le contenu demandé
se lit (ni la fin des lectures, ni l'hydratation), en médiane, machine au repos. Un acte compte de même : du clic qui l'envoie à l'image
qui le montre. `docs/agents/performance.md` dit comment le mesurer.

**D2. Une lecture ne fait que ce que la page montre.** La liste des boards, que toutes les pages lisent, ne dit d'un board que ce qu'une
liste en dessine ; le board entier se lit seul (`GET /boards/{id}`). Une page de lignes se coupe sur un index, puis lit ce qu'elle en
montre, par ses colonnes. Ce que possèdent de nombreux propriétaires se lit en une fois. L'Accueil demande les cartes qu'il peut montrer, en
dix mots chacune, pas les 200 dernières ; la page Cartes d'Observabilité en lit cinquante, puis cinquante de plus quand le lecteur descend. Le menu lisait
sur toute page le plan et les échanges de l'instance en entier, 105 Ko à chaque mouvement du ledger, pour en écrire deux chiffres : il demande ces deux
chiffres (`/plan/counts`, `/instance/conversations/counts`). Et les lectures d'une page se servent les unes des autres : ce qui attend le Directeur, ce que fait chaque carte de l'Accueil, l'équipe d'un board
viennent d'une seule lecture des cartes en cours, faite une fois par repère, gardée 15 s au plus.

Une bibliothèque branchée ne coûte plus à chaque lecture. Son fichier était analysé cinq à dix fois par page, la copie d'une source parcourue à chaque
question, et deux processus `git` lancés par palette offerte. L'analyse est gardée par le texte du fichier, ce qu'une copie offre par la version qu'elle
tient, un petit fichier à un commit par ce commit (`git.blob`) : rien de cela ne peut dire autre chose tant que sa clé tient. La préparation de
l'instance, que l'Accueil attend à chaque chargement, ne lit plus que les noms qu'elle dit. Les dix listes de la Bibliothèque passent de 60 à 28 ms de
travail, la préparation de 30 à 4, la page d'un agent de 28 à 4.

**D3. Ce qui a été jugé d'une carte est gardé tant qu'un repère, relu à chaque demande, dit qu'elle n'a pas bougé.** Un board se relit à
chaque écriture, et la passe du moteur relisait alors toutes les cartes vives, quand une seule a bougé. La brique Card garde le jugement de chaque
carte, ses attentes pour le digest et ce que la passe peut avoir à dire d'elle, avec tout ce dont ils dépendent (la place de la dernière ligne de
son journal, sa ligne, les cycles de son board, ses liens), et ne rejuge que celle qui a bougé. Le repère se lit au ledger : ce qu'un autre processus
écrit compte. Rien n'expire par une durée, et celui qui écrit n'a rien à oublier.
Ce que dit le temps qui passe se calcule à chaque lecture. Un test compare, après chaque sorte d'écriture, ce qui est gardé à ce
qu'une lecture neuve dirait (`test_card_kept.py`). La même règle garde ce que les runs ont dit des serveurs MCP, dans la brique Session.

**D4. Une réponse est redonnée tant que rien de ce qu'elle dit n'a bougé.** Une page rechargée, revue, ouverte deux fois ou lue par deux
Directeurs faisait relire au ledger ce qu'il venait de dire : la moitié d'un rechargement. La passerelle garde à sa porte
(`debussy_gateway/kept.py`) la réponse de toute lecture que la console redemande, sous le repère du ledger, relu à chaque demande pour le prix
d'un `PRAGMA`, sans attendre ni la passe ni une écriture : la moindre écriture, de ce processus ou d'un autre, les lâche toutes, et celui qui écrit
n'a rien à oublier. Il y en a une par Directeur là où la réponse dépend de qui demande ; qui demande ce qui est en train d'être lu attend cette
lecture-là. La liste n'est pas à la discrétion de qui écrit une route : toute lecture relue par la console y est, ou dit pourquoi non, et aucune ne
regarde un fichier que le repère ne regarde pas (`test_polled.py`). N'y sont donc pas un board lu seul (il dit si son clone est là, et personne
n'annonce le dossier qu'un agent vient de faire), la file (elle dit la charge de la machine) ni les derniers pas d'une session au travail (son flux).

Reste ce que l'horloge seule change, un retard ou une fenêtre de jours. Une réponse n'est gardée que 25 s : moins que les 30 s après quoi une page
au repos se relit, sans quoi cette relecture recevrait la réponse qu'elle vient remplacer. Un tel changement se voit donc en une minute, dans le pire
cas : 30 s de la page, 25 de la porte, et 15 de plus pour ce qui vient des cartes en cours. C'était 30 et 45.

Un rendu n'attend pas même la relecture. Sur une instance au travail le ledger bouge à chaque passe : une page rechargée trouvait presque
toujours ses réponses lâchées. Le serveur de la console dit donc à la porte qu'il dessine une page (`X-Debussy-Render`), et reçoit la dernière
réponse, vieille de 25 s au plus, même si le ledger a bougé depuis ; s'il n'a pas bougé, quel que soit son âge : elle est juste, à l'horloge près.
Elle le dit (`X-Debussy-Past`), et la page relit dès qu'elle vit ce que son serveur a
dessiné ainsi, cela seul : ce qui vient d'être lu, l'état du compte ou le journal, qui coûtent le plus, n'est pas relu pour rien. L'écran dit le
présent un quart de seconde après s'être dessiné, au lieu de le faire attendre. Jamais une réponse d'avant l'acte d'un Directeur à la console, une
écriture sur l'instance ou un « Vérifier » compris, que le repère ne dit pas toujours : qui agit puis recharge voit ce qu'il a fait. Un acte fait au
terminal, que la porte ne voit pas passer, se lit un quart de seconde plus tard.

Une page que le navigateur reprend de sa propre copie (Retour, un onglet qu'il avait endormi, une session qu'il restaure) n'a rien demandé au serveur :
elle est vieille comme cette copie. Elle se dessine aussitôt, puis relit tout ce que son serveur avait dessiné. Ce qu'une page ne lit qu'une fois (les
chiffres d'un board, un skill) restait sinon, pour toute la visite, celui de la copie. Le serveur seul répond à ces lectures : tant que la page n'a pas
fini de charger (une image qui tarde), le navigateur redonnerait la réponse qu'il garde de la même adresse, d'aussi loin qu'elle date (`useGateway`).

L'image du Directeur n'est plus demandée à chaque page : son adresse dit sa version, donc son login, et le navigateur la garde pour de bon
(`/director/avatar?v=`). L'en-tête, les cartes, les conversations et la page Instance la tiennent d'une seule lecture, qu'une image posée ou retirée fait
relire : tous changent ensemble, sans rechargement. Deux Directeurs d'un même navigateur n'ont aucune adresse en commun, et celle d'une image passée donne
celle du moment, que rien ne garde alors. Une écriture part à l'adresse de l'image qu'elle remplace, dont le navigateur lâche la copie : une page qu'il
reprend de la sienne dessine la nouvelle.

Une page quittée ne relit plus rien, sauf ce qu'une autre dessine. Un geste dont la réponse arrivait après son départ faisait sinon lire pour personne, et la
visite suivante dessinait cette lecture-là sans rien demander, d'aussi loin qu'elle date (`useRead`).

Ce que dit la machine (sa charge, la version de Debussy, l'entretien de l'instance) n'a pas de repère, et toute page le montre dans son en-tête. Un rendu
reçoit donc ce qui en a été dit il y a moins de 25 s (`AGO`), et la page le relit de même dès qu'elle vit. Qui le demande pendant qu'on le lit attend
cette lecture-là, et échoue avec elle : une page le demande deux fois (son serveur, puis son navigateur), et GitHub, quand il ne répond pas, tient un fil
de la passerelle trente secondes.

Un compte, c'est son CLI qui le dit, un processus de 0,15 à 1,3 s. La page Compte se dessine donc sur ce que Claude Code en a dit la dernière fois, que le
ledger garde (`AccountProvider.last`), et le lui redemande aussitôt.

Une page que personne n'a lue depuis une heure attendait toutes ses lectures, 100 ms de plus pour l'Accueil, et c'est ainsi qu'on ouvre la console le
matin. La passerelle se redemande donc à elle-même, toutes les 20 s environ et seulement si le ledger a bougé, ce dont les dernières pages ont été
dessinées (`Kept.refresh`) : trente-deux réponses, où tiennent ce qui entoure toute page, l'Accueil et deux boards. Cela coûte 0,2 s de calcul toutes les 20 s quand le ledger bouge, rien au repos.

Et ce qui coûte moins que son tour est répondu tout de suite. La porte, le Directeur et l'instance, que toute page attend, et quatre lectures de la page
Instance demandaient 0,02 ms de travail et en attendaient 4 à 8 : leur tour dans la file (ADR 0095), puis le verrou de Python. Elles sont répondues sur la
boucle de la passerelle (`lanes.AT_ONCE`). La suite tient qu'elles n'y lisent que quelques petits fichiers, ni une ligne du ledger ni un processus.

Ce qu'une page fixe pour la durée de la visite ne se fixe pas sur la réponse d'avant. Une carte, une page de missions attendent la leur (`fresh`). Un
board n'attend pas : ce qu'il épingle à l'ouverture et les blocs que montre chaque tuile suivent jusqu'à ce que soit dessiné ce que la visite a
demandé elle-même (`readAnswered`), puis ne bougent plus.

**D5. Une page dit ce qu'elle lit d'abord.** Les lectures dont se dessine son premier écran sont dans sa méta (`reads`), chacune écrite une fois. Le
serveur les demande dès qu'il sait quelle page il dessine, derrière celles de la coque et sans attendre de savoir qui demande : une réponse de la
porte ne retient plus la première lecture. Le navigateur les demande dès que le lecteur s'arrête 60 ms sur un lien, au plus tard quand il y va. À
l'arrivée, une réponse qui tient encore (le ledger n'a pas bougé, l'onglet n'a rien fait, moins de 30 s) est dessinée sans être redemandée si un
minuteur la suit ; sinon elle est dessinée, puis relue. Ce que la coque lit pour l'Accueil seul part de même au clic, et l'Accueil l'attend un instant
(`readSoon`) : il se dessinait vide, puis se remplissait. Un acte de l'onglet périme ce qui a été lu avant lui : la page qui le montrerait attend
l'état présent. Une lecture hors du ledger n'attend que celui qui y va : un pointeur qui passe ne lance pas de processus. Une lecture dont une autre
dit la clé (le document sur lequel une carte s'ouvre, qui parle dans une session) dit laquelle elle suit (`after`), et le serveur la demande dès que
celle-là a répondu : il ne suit pas une clé qui change, et la laissait au navigateur.

**D6. Le serveur dessine la page entière : ce pour quoi elle est ouverte, et ce qui l'entoure.** Toutes les pages, l'Accueil dès que la console en a
dessiné une et que la passerelle répond ; un démarrage à froid garde le rideau. Le rendu demande ses lectures à la passerelle elle-même, sans repasser par le
relais de la console. Une lecture sans réponse est `undefined`, une lecture refusée `null` : l'écran dit « lecture en cours », jamais « tout va
bien », tant qu'il ne sait pas. Un test retient tour à tour les lectures des pages qui les déclarent, et de quatre autres, et refuse ce qu'elles
diraient alors et ne disent plus une fois lues : « Rien ne vous attend », « 0 skill », un quota illisible, un id à la place d'un nom.

Ce que montre la vue demandée est dans la page : le document d'une carte, son diff, ses chiffres et le récit de sa livraison ; l'onglet d'un agent ; les
listes d'une vue de la Bibliothèque, la page d'un skill ou d'un connecteur ; qui parle dans une session ; le clone d'un board, son workflow ; la version et
le dépôt de l'instance. Beaucoup de ces lectures parcourent des fichiers, lancent git ou atteignent le réseau : le serveur ne les attend que 80 ms
(`soon`), et le navigateur lit, dans une place gardée, celle qui a tardé. Une page où l'on va depuis la console les attend de même, pour n'être dessinée
qu'une fois (`readSoon`). Un document de plus de 40 000 caractères est laissé au navigateur : en deçà, son texte se lit avec la page en moins de 200 ms ;
au-delà, il retiendrait la page elle-même. Ce que la vue ne montre pas (les autres listes de la Bibliothèque, que comptent ses onglets) reste au navigateur.

Ce qui entoure la vue vient avec elle : l'en-tête et ses mesures, le menu et ses comptes, les icônes du rail replié, le fil d'Ariane avec les noms, la place
d'une carte dans sa colonne et ce qui attend à côté d'elle. Le navigateur lisait tout cela une fois la page là, et elle se complétait sous les yeux du
lecteur pendant 60 à 200 ms. Le serveur le demande d'un seul tenant, derrière les lectures de la page, et ne l'attend, là aussi, que 80 ms. La page dont
c'est la matière (le Compte, le Quota, la Machine, les Raccourcis, l'Instance) le déclare parmi ses lectures, et l'attend. Le fil d'Ariane, lui, attend la
page, qui en sait les noms : tout part d'un bloc, il ne retient rien. Le serveur y met 5 à 20 ms de plus, et un board, un agent ou l'Accueil sont entiers à
leur première image. Reste au navigateur ce que lui seul sait, ce que le lecteur y a déjà lu (les marques « nouvelle » et « non lu »).

Et la console reste prête entre deux pages. Quelques secondes après la dernière, Node rend sa mémoire au système et jette le code qu'il a compilé : au
rythme d'un lecteur, une page toutes les dix secondes, le serveur dépensait deux fois plus de calcul que pour des pages qui se suivent, et son premier octet
partait 35 ms plus tard. `debussy start` lance la console sans ce repli (`--no-memory-reducer`) : elle garde 60 Mo de plus.

Rien ne se dessine deux fois. Une page nomme dans son en-tête les polices de son style (`modules/fonts`) : un onglet neuf ne les découvrait qu'à son
premier calcul de style, dessinait la page dans la police du système, puis la recommençait, 20 à 28 ms plus tard. Les autres graisses sont demandées
une fois la page au repos : la première page à s'en servir les attendait. Et son script part une fois sa première image peinte
(`server/utils/painted.ts`) : le navigateur l'évaluait avant, et retenait de 5 à 17 ms ce qui était déjà là.

Et la première image est la page vivante : rien n'y vient, n'en part, n'y bouge ni n'y change de mot ensuite. Une liste déroulante montrait son premier
choix au lieu du sien (Vue ne dessine pas au serveur le `:value` d'un `<select>`) : le board et le type du plan, l'horizon d'une tuile, le lot d'une carte
étaient faux un instant. Une conversation s'ouvrait à son début puis sautait à sa fin, un champ grandissait, l'en-tête d'un téléphone se décalait de 36 px,
les onglets de la Bibliothèque se poussaient à mesure que leurs comptes arrivaient. Ce que décident la fenêtre ou le pointeur est à la feuille de style ; un
script de deux lignes, dans la page, place la conversation à sa fin ; un cookie retient ce que les onglets ont dit la dernière fois ; le compte d'un diff, que
le navigateur lit, a sa place. Un test de bout en bout compare avant et après ses scripts chaque page qui déclare ses lectures, à la largeur d'un bureau,
et les principales à celle d'un téléphone. Une exception : les issues du tri, sur la page du plan, viennent quand GitHub les dit, et poussent les idées. Les attendre au serveur donnerait à GitHub les
fils de la passerelle ; retenir leur place demanderait d'en savoir le nombre.

**D7. Un lien, un bouton : une fonction.** Ce qui se dessine par centaines n'est pas un composant à état. `<NuxtLink>`, `<UButton>` et
`<UIcon>` sont ceux de la console, sous le même nom et avec les mêmes classes : aucun appel ne change, et un test les compare à ceux de
Nuxt UI, pour qu'une mise à jour qui les sépare se voie. Les types refusent ce que la console n'en demande jamais.

**D8. Ce qui s'ouvre, ou n'est pas à l'écran, se construit quand on y vient.** Une bulle, un menu, un dialogue, un panneau, une section du rail : la
page n'en dessine que ce qui l'annonce, le premier événement qui le veut le construit, et il reste. Ce que seule une section montre, une région de
cette section le lit. Une colonne de board dessine ses tuiles entières sur la hauteur d'un écran, quels que soient leurs états, et les autres par leur
titre (0104). Une longue liste, les fils de l'Accueil compris, se dessine depuis son début, deux écrans environ, puis par tranches aux moments creux
du navigateur, jusqu'à être entière (`fromTop`) : la recherche du navigateur, le clavier et un lecteur d'écran trouvent tout. Qui fait défiler la page
de lui-même la fait d'abord dessiner jusque-là (`listsDrawnTo`), et ce qui la prend en entier (la touche Fin, la recherche du navigateur, une
impression) la trouve entière. Une page rechargée revient ainsi où on la lisait.

**D9. Un acte montre d'abord ce qu'il a fait.** La réponse d'une écriture dit le repère qu'elle laisse (`X-Debussy-Mark`). Pendant l'acte, ce que le
flux réveille attend ; l'acte relit d'abord ce qu'il a changé, puis réveille le reste, sans redemander ce qu'il vient de lire. Ce que la coque écrit
d'elle-même et qui ne déplace rien n'est pas un acte : la sonde du quota, à chaque chargement, faisait tout relire. Une écriture ne coûte que 3 à 13
ms à la passerelle, ce qu'elle réveille 260 (un board et la coque) : relire le tout d'abord faisait attendre son propre résultat.

**D10. Un geste n'est ni perdu, ni retardé.** Un clic ou un texte donnés à une page que le serveur vient de dessiner, avant qu'elle vive, sont
gardés dès le premier octet (`app/utils/early.ts`) et joués une fois qu'elle vit : ils étaient perdus. Elle apprend alors ce qui a déjà le
clavier ou le pointeur, dont le menu ou la bulle s'ouvre comme si elle avait toujours vécu. Une recherche part à la première touche, non quand la
frappe s'arrête (`asTyped`) : une seule question à la fois, et la dernière frappe a toujours sa réponse. Ce qu'un geste ouvre, plie ou déplace est
à sa place en moins de 0,2 s : un dialogue qui se fermait en 200 ms, un tiroir ou une page qui glissaient 220 ms faisaient attendre plus que la
lecture. Un défilement qu'un geste demande arrive d'un coup : lissé, il en prenait 0,3 à 1,5. stylelint refuse une transition plus longue et le
défilement lissé, ESLint aussi dans le code ; un éclat ou un battement sur ce qui est déjà entier garde sa durée.

**D11. Un changement ne restyle que ce qui change.** L'attribut qui dit un pli, une arrivée ou une attente se pose sur le bloc qui change, jamais
sur la page ni sur la coque, et aucune règle ne pend à un sujet que rien ne nomme : une arrivée restylait 4 923 éléments d'un board, un
défilement 4 235 ; il en reste 60 et 223. stylelint refuse les deux formes. Ce qui s'arrime sous l'en-tête d'une page reçoit d'elle le pied de cet
en-tête (`underHead`), au lieu d'une propriété dont toute la page hérite. Les icônes sont vingt-cinq par image : une image SVG est un document pour
le navigateur.

## Ce qu'il faut tenir

Ce que gardent les briques est juste tant que ces règles le sont. Leurs tests les tiennent, sauf où la revue est nommée.

- Toute écriture d'un dépôt écrit une ligne du journal de sa carte, dans la même transaction. Une carte ne change pas de board, et ses liens
  y restent.
- Rien n'écrit sur une vue rendue par `Cycles`, ni sur ce que garde un jugement. Ce dont un jugement dépend de neuf entre dans `_Kept.holds`.
- Le registre des runners en retire, il n'en efface jamais.
- Une réponse gardée ne regarde rien que le repère ne regarde, et sa route ne prend que son chemin, sa requête et qui demande (D4).
- Une clé dit tout ce que sa lecture demande, et une lecture déclarée (`reads`) a son lecteur dans la page. Celle qui va hors du ledger le dit (`outside`).
- La console n'écrit aucune erreur en dessinant une page. Ce que la passerelle lui refuse est dessiné comme tel, avec sa raison : une lecture suivie le
  redemande à son tour, sauf un 404, qui est une réponse, et ce qui n'est relu que tant qu'il bouge (`when`) ; une autre le dit tant que la page reste
  ouverte. Mais une lecture faite là où Nuxt ne la note pas, le navigateur la refait, et personne ne voit l'erreur.
- Le déclencheur d'un `UPopover`, d'un `UTooltip` ou d'un `UDropdownMenu` est un seul élément, qui laisse passer les attributs. La revue.

## Ce que cela amende

- **ADR 0014** : la liste des boards (`GET /boards`, `debussy board list --json`) ne rend plus les boards entiers. Et la coque, qui ne nommait les
  briques que dans son layout (D6), nomme aussi leurs lectures (`<brique>Reads`) aux deux endroits qui les demandent avant toute page : la méta de
  l'Accueil et `plugins/first.server.ts` (`debussy/reads-first` tient la liste).
- **ADR 0020, D1 et D9** : le ledger garde aussi ce que Claude Code a dit de son compte la dernière fois (qui, quelle offre, jusqu'à quand ; ni jeton, ni
  identifiant), pour en dessiner la page tout de suite. Elle le lui redemande toujours, et rien d'autre ne le lit.
- **ADR 0087, D2, D3 et D9** : une écriture dit aussi son repère, et l'onglet qui agit lit d'abord ce qu'il a changé (D9). Une réponse lue d'avance
  compte comme une lecture : son minuteur part de l'instant où elle a été demandée. L'Accueil a désormais le repère de son rendu. Le repère se lit
  sur une connexion à lui, qui n'attend rien, et dit aussi les noms des Directeurs, que des réponses gardées montrent.
- **ADR 0095** : « un cache des lectures » y est écarté parce qu'il « traite le symptôme route par route ». D4 garde des réponses, mais d'une seule
  façon pour toutes, sous un repère que l'ADR 0087 a posé depuis : aucune route n'a de cache à elle, aucune écriture n'a de réponse à oublier. Une
  réponse redonnée ne prend pas de tour dans la file. Et `OUTSIDE`, « une liste qui ne fait que rétrécir », gagne `/skills/sources/usage` : une
  lecture qui parcourt des fichiers par milliers y entre sur une mesure (19 s, qui tenaient la file et la place à côté), et en sort quand elle
  n'attend plus. À côté d'elle naît `AT_ONCE`, ce que la boucle répond elle-même (D4) ; `/instance` y va, qui ne lit plus son commit qu'une fois, au
  démarrage de la passerelle.
- **ADR 0104, D1 et D6** : la coque gagne `<NuxtLink>`, `<UButton>` et les cinq qui ouvrent ; la méta d'une page gagne `reads` ; l'Accueil, qui
  se dessinait dans le navigateur, se dessine au serveur, et avec lui ce que montre la vue demandée d'une page et ce qui l'entoure (D6), que la carte 596
  laissait au navigateur.

## Les alternatives écartées

- **Garder la page entière au serveur, ou dans le navigateur (un service worker)** : une page dit l'heure, qui la lit, sa langue et son pli, et
  tout y bouge dès qu'une de ses lectures bouge ; garder les réponses (D4) sert toutes les pages, et la relecture qui les suit. Le second
  écrirait en clair, sur le disque du lecteur, ce que la porte garde.
- **Qu'un acte lâche tout ce que la porte garde**, par prudence : le repère dit déjà si une écriture a changé quelque chose.
- **Lire le repère dans l'heure des fichiers du ledger**, sans ouvrir de connexion : elle bouge avant que le commit se voie. Sur 74 000 lectures
  faites pendant qu'un autre écrit, 22 gardaient l'état d'avant sous le repère d'après.
- **Envoyer la page par morceaux**, le cadre d'abord : le premier octet de l'Accueil part 100 ms plus tôt, son contenu se lit 9 ms plus tôt ; la page
  d'un board ne devenait jamais vivante, et une passerelle qui échoue laissait une page blanche.
- **Mettre dans la page le texte même de la passerelle**, sans le relire ni le récrire : 5 à 16 ms sur le premier octet, rien sur le contenu.
- **Réveiller par zone** (0087 D2) : attend toujours. Ce qu'une écriture réveille coûte 260 ms au lieu de 480, et l'acte n'attend plus.
- **Une liste virtuelle, `content-visibility` sur ses lignes, des pages par décalage** : la première retire de la page ce qu'elle ne montre pas,
  donc de la recherche du navigateur et du clavier ; la seconde fait bouger une liste qu'on remet où elle était ; la troisième montre deux fois une
  carte née entre deux pages.
- **Demander les lectures d'une page en une seule requête** : 1 à 7 ms de moins quand les pages se suivent, rien au rythme d'un lecteur, pour un protocole de
  plus entre la console et la passerelle.
- **Régler les moteurs** au-delà de ce que dit D6 : le compilateur à la volée de Python, son ramasse-miettes, le tour de parole de ses threads, la jeune mémoire de Node, un
  autre analyseur HTTP : mesurés, de rien à 0,1 ms par requête, pour de la mémoire ou une dépendance. Les indications précoces (103) demandent HTTP/2.
- **Lire le ledger par projection en mémoire** (`PRAGMA mmap_size`) : le gain tombe avec les index (de −10 à +6 % selon la route), et une erreur
  de lecture du disque tuerait la passerelle au lieu de lever une exception. Un index du journal par propriétaire et par sorte : 0,7 ms de
  gagnée sur une page, un tiers de plus à payer à chaque ligne écrite.
- **Un index de texte, ou des textes pliés d'avance, pour la recherche** : une migration ou de la mémoire sans borne pour 20 à 40 ms ; peser
  chaque mot une seule fois en rend 1 500.
- **Demander au serveur les dix listes de la Bibliothèque**, pas les seules que la vue montre : le premier octet passe de 35 à 85 ms, et l'onglet neuf
  de 151 à 196 ms à 225 à 273. **Une image d'icônes par page**, les premières vues d'abord : 4 à 15 ms dans un onglet neuf, rien au rechargement, pour
  une liste à tenir à la main. **Une lecture plus légère du journal pour son digest** : 20 ms de moins sur 43, pour une seconde lecture à écrire dans
  chaque brique, quand la réponse gardée (D4) l'épargne déjà.
- **Un second processus qui lit**, pour échapper au verrou de Python : non essayé. Il doublerait ce que la passerelle garde en mémoire, pour des
  lectures que D3 et D4 ne font plus.

## Conséquences

- `GET /boards` et `debussy board list --json` disent moins : qui lisait les types d'un board dans la liste lit le board.
- Le ledger gagne trois migrations. Deux ne posent que des index (quatre neufs, un cinquième élargi) : 0,2 s à la mise à jour, 0,3 Mo sur 62. La
  troisième ajoute une colonne : ce qu'un CLI a dit de son compte (D4).
- Ce qui est gardé pèse 24 à 27 Mo à sa borne de 2 048 cartes, 3,4 Mo pour 283 (D3), et une vingtaine de Mo au plus pour deux fois 64 réponses (D4).
- Une mise à jour de Nuxt ou de Nuxt UI se vérifie contre ce que la console redessine elle-même (D7, D8) : des tests le tiennent.
- Une page neuve dit ses `reads`, ou s'en passe : elle attend alors un aller-retour de plus. Une lecture neuve que la console relit entre dans
  `KEPT`, ou dit ce que le repère ne dit pas d'elle : la suite refuse le silence.
- Mesuré sur la même instance, une bibliothèque branchée, avant puis après, en médiane : une page rechargée, de 101 à 1 619 ms, puis de 74 à 164 ; du clic
  à la page suivante, 335 ms au plus, puis 134 ; un acte, 666 ms au plus, puis 105. La page Compte, dont le CLI met 1,3 s à répondre : 1 500 ms, puis 115.
- Restent au-dessus de 200 ms une page lourde ouverte dans un onglet neuf (un board 250 à 270 ms, une carte, un agent ou une session 200 à 220), un document
  de plus de 40 000 caractères (390 ms à 49 000), la première page après un redémarrage de la passerelle, le premier chargement d'un démarrage à froid,
  derrière le rideau, et ce que seuls disent GitHub, le réseau ou un CLI jamais interrogé.
