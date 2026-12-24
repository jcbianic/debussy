# ADR 0033 — Les captures : la grammaire d'un artefact de preuves d'écran

**Statut** : proposé (2026-11-09), en attente de la confirmation du Directeur. Vient de la carte 16 : « un artefact est versionné, défini
par une clef, une config et un statut (avant / après) […] chaque clef aura une explication sur ce qu'il faut attendre de la capture […]
c'est l'orchestrateur, avec le Directeur, qui dépose les preuves à déposer […] et commenter une des captures. On définit ici la grammaire
de l'artefact de type capture, pas ce qu'il doit faire », puis, devant la grammaire seule : « je pensais plus à ce que tu me montres les
écrans de consultation dans la console ». Amende l'ADR 0022 (une forme de plus) et l'ADR 0025 (un genre de ligne du core de plus, comme
`reply`). **Amendé** (carte 34) : D2, D3 et D4 ci-dessous — la version est un commit, la clé, la description et le côté sont obligatoires, le
board déclare les axes, le manifeste n'a plus de plan de preuves. **Amendé** (carte 79) : D6 — la superposition sort, le balayage devient un rideau saisi et glissé sur l'image, le plein écran entre. **Amendé** (carte 126) : D5, partie console — un seul tampon de retours par carte (lignes d'un fichier, captures, boîtes d'un DAG), gardé dans `sessionStorage`, envoyé d'un coup par un seul `POST /cards/{id}/comments` ; le domaine ne change pas. **Amendé** (carte 126, T3) : D5, partie domaine — `line` 0 sans boîte vaut l'artefact entier, pour toute forme sauf le questionnaire (`COMMENT_FORM`) : un texte, jamais de verdict, qui reste celui d'une capture ; le journal écrit `nom : commentaire` (`data.comment`), le message cite le nom et, pour un lien, son adresse. **Amendé** (carte 164, T3) : D5, partie console — les configs se parcourent une à une (`cardCaptureSteps`), puis une étape « Tout vu » ; une barre de progression est collée au bas de la visionneuse. **Amendé** (carte 184, A) : D5 console et D6 — un seul navigateur, la barre du pied, avec sa liste des clés (`CardCaptureKeys`) et ⇧← ⇧→ qui sautent de clé en clé ; au-dessus de l'image, une seule ligne, celle de la clé et de ses configs ; plus de pastilles de clés ni de « autres configs », plus de ligne « Config n / N » (la barre la dit). Le domaine ne change pas. **Amendé** (carte 184, B) : D5, partie domaine — une zone d'une capture (`Comment.zone`), et l'option écartée « annoter une zone » levée. **Amendé** (carte 184, B2) : D5, partie console — le mode Zone, les quatre états d'une zone sur l'image, et seules les appréciations qui font avancer. **Amendé** (carte 507) : D2 — une capture peut être un clip MP4 ou WebM ; le nom dit vidéo (`.mp4`, `.webm`) si et seulement si les octets le disent (le code reste `IMAGE`, le message cite PNG, JPEG, GIF, WebP, MP4 et WebM) ; 50 Mo au plus par vidéo, pour les captures comme pour une pièce `file` (nouveau code `VIDEO`, `video()`) ; le GIF reste une image. D6 — ni rideau ni zone sur un clip : la console le dit (`cardCaptureOffer`), les marques et « Tout vu » restent. Lecture liée : une seule barre (lecture, position, `m:ss / durée`) agit sur les deux côtés, côte à côte comme entre commits (`cardClips`, une horloge, celle du clip le plus long), et la note d'un clip part de l'instant affiché (`cardClipNote`, `m:ss`). L'ADR 0104 n'est pas amendé. **Amendé** (carte 649) : D5 et D6, console — une version de deux captures ou plus s'ouvre sur une planche, et un choix par axe écarte des configs.
**Amendé** (carte 460) : D5, parties domaine et console — une zone se pose aussi sur un prototype (ADR 0045), en proportions du cadre
tel qu'il était affiché, avec sa taille en pixels ; les captures ne changent pas.

## Le contexte

Un artefact de forme `file` est montré tel quel : une capture est une image dans une liste. Rien ne dit de quel écran elle est, dans
quelle configuration, si c'est l'avant ou l'après, ni ce qu'on doit y voir ; et personne ne dit à l'avance quelles preuves rapporter.
Un dépôt était une version (plusieurs `--file` d'un appel, #315) : pour des captures, chaque dépôt en ouvrait une, sans que rien dise qu'il complétait le précédent (D2). La console ne peut ni passer d'un écran à l'autre, ni apparier avant et
après, ni dire ce qui manque : ce sont des règles du domaine (ADR 0016), à calculer dans la brique.

## Les décisions

**D1. Une forme `captures`.** Un type d'artefact peut déclarer `form = "captures"` (avec `file` et `questionnaire`).

**D2. Un dépôt de captures : un manifeste et ses images ; la version est un commit.** Un fichier TOML, le manifeste, et les images qu'il
décrit, déposés d'un seul appel : un `[[shots]]` par image (`file`, `key`: un mot, `description`: une ligne, 120 au plus, `side`: `before`
ou `after`, tous obligatoires ; `config`, `expect`: ce qu'on doit y voir, et `ref`: le commit ou la branche dont elle est tirée, un
libellé, facultatifs). Il n'y a plus de plan de preuves : ni `[axes]` ni `[[keys]]` (refusés, `PLAN`, avec le renvoi au board) ; les clés
naissent des captures, et ce qui manque à voir n'est que ce que l'appariement montre (un côté absent). La **version** d'un type de captures
est le **commit** de la branche de la carte au dépôt, lu par la brique Card dans le clone du board : deux dépôts au même commit sont la
même version, un commit nouveau en ouvre une, une décision sur le type la ferme. Un commit introuvable refuse le dépôt (`COMMIT`) : une
version sans commit recréerait « un dépôt, une version ». Les dépôts d'avant, sans commit, gardent leur règle (un jeton, une version).

**D3. Lu et vérifié au dépôt, tout ou rien ; les axes sont ceux du board.** Le board déclare, sur l'artefact de forme `captures`, ses
`axes` (un axe est un mot, ses valeurs des mots uniques ; les combinaisons sont leur produit). Une erreur est refusée avec sa place et son
code (`CONFIG`, `SHOT`, `MANIFEST`, `IMAGE`, `COMMIT`, `PLAN`) : une config quand le board ne déclare aucun axe, ou qui ne donne pas une valeur
à chaque axe, ou qui en nomme un inconnu ; une clé, une description ou un côté manquant ou mal formé ; une image que le manifeste ne décrit
pas (ou qu'il décrit deux fois) ; un fichier qui n'est pas une image (reconnue à ses premiers octets : PNG, JPEG, GIF, WebP) ; plusieurs
manifestes ; un manifeste sans `[[shots]]`. La config est gardée canonique (par nom d'axe). Chaque ligne du journal garde sa part : une
image sa clé, sa description, sa config, son côté, sa ref, son commit et sa date.

**D4. La brique calcule l'appariement, et rend le commit.** Chaque version d'un type de captures rend son commit (hash complet et date) et
ses `proofs` : pour chaque clé et chaque config déposées, la dernière capture `before` et la dernière `after` de la version (une capture
absente est `None` : ce qui manque). La console ne fait que le dessiner.

**D5. Un retour porte sur une capture : un texte, une appréciation, ou les deux.** *(Console, carte 126 : un retour est d'abord mis dans le tampon de la carte, `useCardFeedback`, qui garde son texte, sa citation et les noms de ses pièces jointes ; un élément dont le fichier est élagué ou l'artefact disparu est marqué, exclu de l'envoi, et reste dans le tampon ; un envoi refusé garde tout le tampon. Le tampon est la revue en attente d'une revue de code : il part par « Terminer la revue (n) », dont la fenêtre ajoute, si le Directeur l'écrit, un commentaire de synthèse, envoyé en tête du même lot comme un commentaire d'ensemble sur l'artefact du premier retour. Le commentaire d'une boîte de DAG passe lui aussi par le tampon : il ne part plus tout de suite. Domaine, T3 : `--line 0` sur un artefact qui n'est pas une capture le commente dans son ensemble — texte seul, sauf un questionnaire ; la console l'offre sur une image, une vidéo, le rendu d'un prototype et une ligne de lien : « Commenter l'ensemble », `WholeComment`. Console, carte 164, T3 : la visionneuse parcourt les configs dans l'ordre des clés, la config de référence d'abord, puis une dernière étape, « Tout vu » ; tout retour (👍, 👎 ou « Ajouter à la revue ») met la revue en attente à jour et passe à la config suivante (une ligne dit « puis … », « Revenir » défait le pas), et ← →, ‹ ›, un segment, une pastille ou une clé vont n'importe où, ← → par le `step` de la visionneuse, qui compte les configs et l'étape de revue. La barre du bas (`CaptureProgress`, `--sk-docked`) montre où l'on en est, un segment par config groupé par clé, le compte et « Terminer la revue (n) » ; l'état d'une config est l'appréciation en attente la plus récente, sinon `ProofView.mark` : le seul calcul que la console ajoute, parce que seule elle connaît les retours en attente, sans refaire la règle « la dernière fait foi ». « Tout vu » (`CaptureSeen`) liste les configs avec leur état et un « Revoir » chacune, le champ de synthèse et « Envoyer la revue », par le même `send(summary)`.)* `debussy card comment --id N --artifact L [--mark conform|adjust] "…"`
(`POST /cards/{id}/comments`) écrit une ligne du genre `comment`, signée, sur la capture désignée (sa ligne) : un texte, une appréciation
`mark` (`conform` ou `adjust`), ou les deux. `comment` est un genre du core, qu'un type de carte ne peut pas déclarer ; il ne déplace rien et n'ouvre aucune
condition (un avis, comme ADR 0045, D7). Le **Directeur seul** apprécie (`NOT_YOURS` sinon) ; un texte reste ouvert à qui l'écrivait.
La capture porte déjà son commit, sa clé et sa config : un retour est donc **à un commit** (un commit nouveau repart sans appréciation) et
la console désigne, pour une clé et une config, la capture « après » (à défaut, « avant »). Une appréciation : `mark` seul, sans clé quand il n'y en a pas (« rien » n'est jamais `"mark": ""`) ; une ligne d'avant, écrite
`validated: "1"`, se lit `conform`, sans réécriture (le journal ne s'écrit qu'en ajoutant). La clé `validated` est refusée à l'envoi (422, code 2 de `--batch`), avec
un message qui renvoie vers `mark`. **La dernière appréciation fait foi**, l'avant et l'après confondus, dans l'ordre du journal (`CommentView.id`) et non
l'heure ; un lot en porte une au plus par capture. Elle ne déplace rien et ne décide rien : ce n'est pas un verdict. Les retours s'envoient **en lot**, tout ou rien (`--batch`, ou une liste au gateway), comme les réponses d'un
questionnaire : une ligne chacun, puis **un seul message** à l'orchestrateur, qui les récapitule (clé, config, commit, appréciation, texte ; un « à ajuster » dit l'attendu de la capture, et le message se clôt, une fois, sur un constat : redéposer au nouveau commit ouvre une nouvelle version, et un dépôt partiel y laisse manquer les écrans conformes).
La brique rend, par clé et config, `mark` (au commit de la version, `proofs()` en est l'unique lieu) et, par version, `conform` et `adjust` ; la console dessine une file des
retours (apprécier, commenter une config, un compteur, **Envoyer** : un lot), perdue à un rechargement comme les brouillons d'un
questionnaire ; ce qui a été envoyé est montré, non éditable.

**D6. La console consulte.** La page d'un type de captures est une consultation : le cadre a le focus à l'ouverture (flèches du clavier
d'emblée) et compte les clés (n / N) ; la version se choisit par son commit (hash court, date), et la clé et la config sont gardées d'une
version à l'autre ; les configs de la clé, ce qu'il faut y attendre, les deux côtés côte à côte ou balayés (un rideau saisi et glissé sur l'image, sa place gardée d'une clé à l'autre et tenue au
zoom, grisé quand un côté manque ; la superposition est retirée : ses mélanges ne montraient qu'un côté, ce que fait « côte à côte », et le balayage
montre mieux le reste), ou, entre commits, la même clé, config et côté de deux
versions ; chacun sous un bandeau de sa couleur qui dit sa ref, un zoom par paliers, un commentaire sous chaque côté, et le plein écran
(bouton de la visionneuse, `f` sur la page de l'artefact, Échap pour en sortir : tout le cadre, ses clés, ses configs, son retour et sa file
d'envoi, la scène défilant entre les deux). Le plein écran revient : il avait été retiré le 14/11 (c7e3e5ebe) parce que « la page de
l'artefact est la grande vue », et il ne mettait que le cadre en plein écran, avec un `f` lié hors du keymap ; ici c'est le document qui passe en
plein écran (la palette ⌘K et la discussion restent visibles) et `f` est une commande du keymap (ADR 0031). La console ne calcule
rien : elle dessine ce que la brique rend.

*(Amendement, carte 184, A.)* **Le navigateur est la barre du pied, et rien d'autre.** Les clés ne sont plus des pastilles au-dessus de l'image : on les
atteint par la barre (segments, ‹ ›, liste numérotée et filtrée au-delà de 8 clés) et par ⇧← ⇧→ (clé précédente ou suivante, sur sa config de référence ;
après la dernière, « Tout vu »). Au-dessus de l'image, **une ligne** (`card-captures__id`) : `n. Nom de la clé`, ses configs en icônes (six au plus, la
référence en tête, un menu `+n` pour les autres, la config courante gardant une place visible ; chacune porte son état en `aria-label` et en `title`), puis
l'attendu replié sur une ligne, qu'un clic déplie. Les icônes viennent d'une table de présentation (`cardConfigIcons` : `desktop`/`bureau`, `mobile`,
`light`/`clair`, `dark`/`sombre` ; toute autre valeur s'affiche en texte), jamais d'une règle : les axes restent ceux du board (D3).

*(Amendement, carte 184, B.)* **Une zone est l'adresse qui manquait au retour sur une capture.** `Zone { x, y, w, h }` : des flottants de 0 à 1, en
proportions de l'image d'origine, arrondis à 4 décimales, `x, y` le coin haut-gauche, `x + w ≤ 1` et `y + h ≤ 1` ; `w = h = 0` désigne un point. Le type est
défini une fois, dans le module Artefact (`artifact/views.py`, comme `Mark`) : `Comment.zone` et `CommentView.zone` l'utilisent, et son analyseur lit aussi la
forme texte `x,y,w,h` (`--zone`, `--batch`, relecture du journal). Une zone porte **un texte** et **jamais d'appréciation** ; elle ne va ni avec `line`,
`end_line` ni `box` (`COMMENT`), se pose sur une capture et rien d'autre (`COMMENT_FORM`), et une zone hors de l'image est refusée (invalid) ; tout ou rien. Une
session peut en poser une (c'est un texte) ; l'appréciation reste au Directeur. Une zone ne compte pas dans « une appréciation au plus par capture » et laisse
`ProofView.mark` tel qu'il était. Le **côté** se lit dans `deposit.shot.side` et le **commit** dans `deposit.commit` : rien de déclaré. Le stockage est une ligne
`comment` du journal, ni table ni migration : `data = { artifact, zone: "0.3400,0.1200,0.2400,0.0800", comment }`, son texte se lisant seul (`clé · config (commit),
après, zone 34–58 % × 12–20 % : note`, ou `point 34 % × 12 %`) ; une valeur mal formée se relit `None`, jamais une erreur. Le handler reçoit le message du lot (« Retour : »
et un tiret par élément), la ligne de la zone, le chemin de la capture et ceux des pièces jointes : les coordonnées seules, aucune image recadrée, aucune
commande ; une zone seule n'ajoute pas la note « à ajuster ». Le journal garde le texte de la zone, pas sa vignette (son vocabulaire est fermé, ADR 0070).
`debussy card comment --zone X,Y,W,H`.

*(Amendement, carte 184, B2 : D5 console.)* **Le mode Zone.** Un bouton **Zone** (`z`, sur la page d'un artefact comme `f`) dans la barre du viewer : actif en côte à côte et
entre commits (chaque volet porte les zones de son propre artefact), désactivé en rideau avec sa raison ; un côté absent ou élagué ne prend pas de zone. Dans un calque posé
sur chaque image (`CardCaptureZones`), glisser trace un rectangle, un clic ou un déplacement de moins de 6 px pose un point, un second doigt annule le tracé ; les
coordonnées sont normalisées sur la boîte de l'image (`cardZoneOf`), donc indépendantes du zoom. Une note s'ouvre à côté de la zone, dans l'image : Entrée ajoute au
tampon, Échap annule, une note vide n'est pas ajoutée ; l'item part avec `artifact` du côté, `zone` et jamais de marque, et **la config affichée ne change pas**.
Quitter la capture avec un brouillon le met au tampon s'il a un texte et l'abandonne sinon. **Quatre états** : en cours de tracé (contour pointillé, sans numéro),
brouillon (plein, numéroté), dans le tampon (pointillé et point d'accent, un clic rouvre sa note), envoyée (neutre, relue dans `CommentView.zone`). La liste « Zones de
cette capture » (`CardCaptureZoneList`) donne à chacune son numéro (`cardZones` : les envoyées dans l'ordre du journal, puis celles du tampon), son côté, son état et sa
note ; une zone du tampon y a un crayon (`amend`) et une corbeille (`discard`). **Seuls 👍 et 👎 font avancer** : une zone, et désormais un texte seul, laissent le
Directeur sur la capture. La zone part dans le même lot que les appréciations (« Tout vu » les compte). Le tampon garde la zone de l'item (valide, sinon l'item est écarté à
la relecture) et son côté, dit mais jamais envoyé. Reste les poignées du brouillon et la feuille du bas sur mobile.

*(Amendement, carte 184, B3 : D5 console.)* **La vignette d'une zone.** Un recadrage fait en CSS sur l'URL de l'artefact, sans nouveau fichier ni dimensions d'image
(`CardCaptureZoneThumb`) : `cardZoneFrame(zone)` donne des propriétés personnalisées (`--sk-zt-*`) — l'image prend `1 / largeur du recadrage` fois la boîte (la largeur de la
zone plus une marge, un quart de l'image au moins), centrée par une translation en pourcentage de sa propre taille, centre tenu à l'intérieur de l'image — et le contour est
dessiné dans la boîte de l'image. Elle paraît dans la liste des zones et dans « Tout vu », qui liste les zones en attente (vignette, place, note). **Un clic** sur la
vignette (ou sur le numéro de la liste) ouvre la capture sur la zone : son étape, le côte à côte, le palier de zoom qui lui donne environ 70 % de la scène
(`cardZoneZoom(zone, VIEWER_ZOOMS)`), la scène défilée pour la centrer, la zone clignotant trois fois ; rien n'est mis au tampon. `BaseViewer` expose son zoom en
`v-model:zoom`, local quand personne ne le lie.

*(Amendement, carte 649 : D5 et D6, console.)* **La planche et le choix.** Une version de deux captures ou plus s'ouvre sur une planche de
vignettes, l'avant et l'après côte à côte ; une vignette ouvre la capture en grand, Échap ou « Planche » en revient, à la même place. La console ne
montre d'abord que la config de référence du board. Un choix, par axe, dit les valeurs regardées (une au moins) et vaut pour la planche,
← →, ⇧← ⇧→, la barre du pied et le décompte ; il dure le temps de la page de la carte. Une capture est désignée par sa clé et sa config :
un lien, le menu `+n` (les écartées de l'écran) ou un écran absent du choix ouvre une écartée, marquée « Écartée », sans changer le choix.
Un axe à une seule valeur n'est pas proposé, et une capture qui ne dit pas un axe n'est pas écartée par lui. Rien n'est tu : le bouton
compte les écartées et celles qui ont un avis en attente, « Choix vu » remplace « Tout vu », et ces avis partent avec la revue. Le domaine ne
change pas : la console filtre l'affichage de `proofs`, sur `reference` et `config` que la brique rend.

*(Amendement, carte 460 : D5, domaine.)* **Une zone sur un prototype.** Une zone se pose sur une capture **ou sur un prototype** ;
sur tout autre artefact, elle reste refusée (`COMMENT_FORM`). Sur un prototype, `Zone` garde sa forme et ses règles, mais ses
proportions sont celles du **cadre tel qu'il était affiché**, pas celles d'une image : le cadre est vivant et sans origine (ADR 0045
D3-D4), et personne n'en lit le défilement ni l'état. Le commentaire porte donc en plus la **taille du cadre**, quand elle est connue :
`Comment.frame = {w, h}`, des pixels CSS entiers de 1 à 10 000, défini une fois à côté de `Comment`. Elle ne va qu'avec une zone
(`COMMENT`) et que sur un prototype (`COMMENT_FORM` sur une capture, dont la zone est en proportions de l'image). Elle est
facultative : une session qui pose une zone par la CLI n'a pas de cadre affiché (`--zone` seul ; `--batch` la porte). Le stockage
reste une ligne `comment` : `data = { artifact, zone, frame: "960x480", comment }`. Son texte se lit seul :
`maquette.html (v2), cadre 960 × 480 px, zone 34–58 % × 12–20 % : note` (ou `point 34 % × 12 %` ; sans taille, le cadre n'est pas
dit). Le **nom** est celui du dépôt, et la **version** son rang dans `versions` (`version_of`) : rien n'est déclaré. Le handler
reçoit la ligne entre « » et, dessous, `prototype : <chemin du fichier>`. Il ne reçoit ni image ni commande, et une zone seule
n'ajoute pas la note « à ajuster ». Une zone appartient au dépôt sur lequel elle est tracée : une version nouvelle repart sans zones,
une ancienne garde les siennes. Une zone de prototype n'a jamais d'appréciation, ni de vignette, ni d'« ouvrir sur la zone » : il n'y
a pas d'image à recadrer, et la page ne fait pas défiler le cadre. `debussy card comment --zone X,Y,W,H` sur un prototype. *(Console.)* Le mode Zone (bouton **Zone**, `z`) s'ouvre aussi sur la page d'un prototype (`CardPrototypeStage`). Un calque couvre
le cadre et prend le pointeur ; le cadre est `inert` (ADR 0045 D10). La taille est celle de la boîte du cadre au moment du tracé,
mesurée par la page. Les zones ne sont dessinées sur le cadre qu'en mode Zone, parce qu'hors de ce mode le cadre a pu bouger et
qu'une zone dessinée par-dessus tromperait. La liste « Zones de ce prototype · n » reste toujours visible. Les règles sont celles
d'une capture, écrites une fois (`cardZoneDraft`) : un point sous 6 px, Entrée, Échap, une note vide non ajoutée, une zone du
tampon qu'un clic rouvre, et un brouillon écrit qui part au tampon quand on quitte la page ou le mode. Le pied de la note rappelle
« zone du cadre tel qu'affiché : dites ce qui est ouvert ou défilé ». L'onglet de la carte n'a pas de mode Zone, pas plus que pour
les captures.

## Options écartées

- Une capture déposée seule avec ses métadonnées en options (`--key`, `--side`…) : un dépôt est une version, un appel par capture
  éclaterait la version ; le manifeste dit tout d'un coup, et se relit.
- Des métadonnées libres dans le fichier (EXIF, nom) : rien ne les vérifie.
- Des axes fixés dans le core (mobile/desktop, fr/en, dark/light) : ce sont les besoins d'un board, qui les déclare (D3).
- Un plan de preuves dans le manifeste, dépôt après dépôt : il ne vivait que dans son dépôt, et deux dépôts d'un même travail donnaient deux
  versions à moitié vides (D2).
- Que la console déduise l'appariement et les preuves manquantes : une règle du domaine (ADR 0016).
- ~~Annoter une zone de l'image : le commentaire porte sur la capture entière ; une zone attend sa seconde utilisation.~~ Levée par la carte 184 (B) : voir l'amendement de D5.
