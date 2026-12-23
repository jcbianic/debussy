# ADR 0025 — La page d'une carte : son parcours, ses artefacts par catégorie et par version, le questionnaire

**Statut** : accepté (2026-11-09, le Directeur : « ok on squash-merge »). Vient du Directeur, devant la page de carte de la v5 : « je ne vois pas de navigation d'étape,
pas d'onglet pour naviguer entre les artefacts (regroupé par catégorie), je ne vois pas le footer de verdict, je ne vois pas non
plus d'artefact de type questionnaire », après avoir choisi, sur un prototype, la variante « Tableau de bord » (le portage de la
page de carte de la v4) et le fil comme seconde vue. Amende l'ADR 0022 (un type d'artefact d'un type de carte déclare sa forme et
sa catégorie ; `reply` rejoint les genres de ligne du core).

## Le contexte

La page de carte de la v4 tenait en quatre choses : une bande d'étapes, des onglets rangés en groupes (Cadrage, Revue, Livraison,
Observabilité), une barre de verdict en bas, et des questions que l'orchestrateur posait au Directeur, chacune avec ses options et
sa recommandation. Mais ses étapes, ses groupes et ses onglets étaient ceux du board self, écrits dans la console. En v5, le board
déclare ses états, ses artefacts et ses décisions (ADR 0017, 0021) : la page doit se tirer de ce qu'il déclare, et ce qu'elle montre
se calcule dans la brique (ADR 0016).

## Les décisions

**D1. Un type d'artefact déclare sa catégorie et sa forme.** `[[types.artifacts]]` (ADR 0022) prend deux clés facultatives : `group`, la catégorie
sous laquelle la console range ses onglets (« Cadrage », « Revue » ; sans elle, aucune) ; `form`, `file` (par défaut : un fichier
montré tel qu'il est) ou `questionnaire`. La catégorie ne veut rien dire pour la carte, comme une colonne.

**D2. Un questionnaire est un artefact.** L'orchestrateur le dépose comme tout artefact (`debussy card artifact`) : un fichier TOML
de `[[questions]]`, chacune avec `id`, `text`, deux `options` au moins, et au choix `context`, `recommend` (l'option qu'il conseille)
et `why`, et `after = { question = "<id>", option = "<id>" }` (D2 bis). La carte le lit et le vérifie au dépôt (une erreur est
refusée avec sa place) et garde ses questions dans la ligne du dépôt : la page les lit dans le registre, sans relire le fichier.

**D2 bis (amendement, carte 10). Une question peut suivre une option : le graphe de niveau 1.** `after` nomme une question **d'avant**
et une de ses options : la question n'est posée que si cette option a été choisie. Le dépôt refuse, avec sa place, une question ou une
option qui n'existe pas, une question qui dépend d'elle-même ou d'une question qui vient après (donc aucun cycle : l'ordre du fichier
est celui du graphe). Une question est posée si sa condition est remplie **et** que la question dont elle dépend est elle-même posée ;
une réponse libre (sans option) ne remplit aucune condition. La vue d'une question rend `after` et `asked` (sa condition est
remplie par les réponses d'à présent) ; une question non posée n'est pas ouverte : elle ne compte pas dans les questions ouvertes
et ne fait pas attendre le Directeur. La console cache ou montre les questions selon le brouillon (le « n / N » compte les questions
posées) et n'envoie que celles-là. **Le domaine refuse** (`QUESTION`, invalide) une réponse à une question non posée,
les réponses du lot comptant avec les précédentes : c'est le plus simple, et un envoi de la console ne s'y heurte jamais. Une
réponse donnée avant que son option parente change reste au journal, sans effet : la question cachée n'est plus ouverte.

**D2 ter (amendement, carte 61). Une question a quatre éléments, bornés au dépôt.** Le titre (`text`, une ligne, 300 caractères
au plus, sans numéro en tête), la description (`context`, **obligatoire**, `CONTEXT_MAX` = 600 caractères au plus ; la cible, environ
250, est écrite dans la grammaire `QUESTIONNAIRE` seulement, aucune règle ne la lit), le contexte élargi (`background`, facultatif,
Markdown, `BACKGROUND_MAX` = 4000) et les options. Le titre et la description se suffisent, contexte élargi replié : le Directeur
répond souvent plus tard, sans la session ni le cadrage sous les yeux. **Seul le dépôt vérifie ces bornes** : `held` ne revalide
rien, et une ligne d'avant se relit et s'affiche telle quelle, avec un `context` vide ou trop long. La console a un présenteur
unique, `CardQuestionHead` (question à l'étape et question répondue) : titre, description, puis le contexte élargi dans un
`BaseDisclosure` replié ; le Récapitulatif garde le seul titre. La commande `c` (`card.question.context`) déplie ou replie tous les
contextes élargis du **dépôt courant** ; elle n'a d'acte que si ce dépôt en contient un, sinon `c` reste « Nouvelle carte ». L'état
déplié est celui de la page (clés `<dépôt>:<question>`), jamais persisté.

**D3. Le Directeur répond question par question, et une réponse ne déplace rien.** `debussy card answer --id N --artifact L
--question Q [--option O] [--note …]` (`POST /cards/{id}/answers` ; la console : un bouton par option, une note) écrit une ligne
`reply` au journal, signée, et la transmet à l'orchestrateur, comme une décision (ADR 0021, D7). `reply` est un genre du core : un type
de carte ne peut pas le déclarer (ADR 0022, D4), et reste libre de déclarer ses propres genres, une question en texte libre par
exemple. La dernière réponse à une question compte. Une réponse n'ouvre
aucune condition : c'est un avis que l'orchestrateur lit, comme les questions de la v4 (« un go reste possible »). Une question qui
gate un état reste une décision du board.

**D4. La brique calcule ce que la page dessine.** La carte rend, dans sa vue : son **parcours** (chaque état de son board, dans
l'ordre, avec ses passages lus dans les lignes `state`, le temps passé, et s'il est l'état courant, traversé ou jamais atteint) et
depuis quand elle est où elle est ; ses **artefacts par catégorie puis par type**, chaque type avec ses **versions** (un dépôt = une version,
ses fichiers ensemble ; une décision prise sur ce type la clôt, le dépôt suivant ouvre la suivante, décision ou non entre les deux) et le nombre de questions
ouvertes ; chaque **décision attendue** avec les dépôts sur lesquels elle porte et depuis quand ; le temps que le Directeur a pris pour
les décisions prises. La console ne fait que les dessiner.

**D3 bis (amendement, carte 10). Les réponses partent en lot, et un questionnaire incomplet fait demander la carte.**
`Cards.answer` accepte une réponse ou plusieurs (`POST /cards/{id}/answers` : un objet ou une liste ; `debussy card answer --batch FILE`) :
une ligne `reply` par question, écrites ensemble ou pas du tout, et **un seul** message à l'orchestrateur. Une réponse libre (une
note, sans option) vaut réponse à toute question, avec ou sans options. Tant qu'une question de la version courante d'un questionnaire
(le dernier dépôt de son type) n'a pas de réponse, la carte demande : activité `asks` (ADR 0023, D15 et D16 : une réponse est due, avant le verdict ; une séance interactive est
attendue, pas un verdict), datée de la plus ancienne question ouverte ; elle cesse quand tout est répondu. Ce n'est **pas** un gate : aucun
déplacement n'en dépend, et l'ADR 0044 ou le board restent seuls à en poser.

**D3 ter (amendement, carte 546). Une réponse tient sur la version suivante du questionnaire tant que sa question ne change pas.**
Redéposer un questionnaire déjà répondu effaçait les réponses du Directeur, même quand les questions n'avaient pas bougé, et
l'orchestrateur, qui redépose ses pièces après chaque réponse, relançait le cycle (carte 20 : trois fois les deux mêmes questions).
La règle du DAG vaut désormais pour le questionnaire simple : une réponse reste acquise tant que sa question a le même id, le même
texte, les mêmes options et le même `after` (`question_print`) ; l'ordre, `context`, `background`, `recommend` et `why` peuvent changer.
Elle est écrite une seule fois, `answers_kept` (module Artefact), que `dag_states` et Card appellent. Card la lit sans rien écrire :
aucune ligne `reply` n'est copiée ; chaque dépôt montre les réponses qui tiennent sur lui (la dernière donnée sur lui ou sur un dépôt
plus ancien du même type, jamais sur un plus récent). Le verdict, le décompte « attend le Directeur » et la console lisent ces
réponses reprises. Effet de bord assumé : une réponse envoyée sur une version remplacée prend effet sur la suivante si sa question est
inchangée (c'est la règle du DAG ; la refuser est hors périmètre).

Un dépôt de questionnaire ne repousse plus le point après lequel les pièces doivent être redéposées (`interactive_at`) que s'il pose
une question sans réponse qui tienne. Un redépôt qui ne laisse rien ouvert ne périme donc pas le cadrage : le verdict est demandé sans
nouveau dépôt. Un seul prédicat (`_asks`) sert au calcul des faits et à son rejeu ligne à ligne (`awaits`). Un prototype et un DAG
comptent toujours, comme avant.

**D2 quater (amendement, carte 55). Le DAG : des boîtes reliées par leurs besoins, chacune avec ses questions.** Une troisième forme
d'artefact, `form = "dag"`, pour un cadrage long où les questions dépendent les unes des autres et où l'agent précise la suite au fil
des réponses. Elle exige `interactive = "always"` : les boîtes non traitées suspendent toujours le verdict.

*Le vocabulaire.* La **boîte** (`node` dans le fichier et le code) porte un groupe de questions et ses **besoins** (`needs` : les boîtes
qu'elle attend). Son **empreinte** dit ce que le Directeur a eu sous les yeux. L'**envoi** est la réponse du Directeur à une boîte
entière. Une boîte a cinq états, chacun avec son id : **en pointillé** (`dashed`, que la console affiche « À préciser » : sans question),
**bloquée** (`blocked`), **prête** (`ready`), **traitée** (`done`), **rouverte** (`reopened`). « Traitée » remplace « validée ».

*Les deux niveaux.* Le fichier est TOML : des `[[nodes]]` (`id`, `label`, `needs`, `context`) et leurs `[[nodes.questions]]`, au format
du questionnaire (D2). `after` (D2 bis) n'est permis qu'entre les questions d'une même boîte ; les ids de question sont uniques dans
tout le fichier. Bornes : 16 boîtes au plus, 6 questions au plus par boîte ; une boîte sans question est en pointillé. La grammaire demande
3 besoins au plus par boîte (ce que le fil d'Ariane de la console peut montrer) : **demandés, non contrôlés**. Le dépôt refuse, avec une
place qui nomme le fautif, un cycle, un besoin inconnu, un id en double (de boîte ou de question), un dépassement des bornes, un `after`
qui vise une autre boîte.

*L'empreinte.* Celle d'une **question** est `(id, text, options, after)` ; celle d'une **boîte** est l'ensemble de celles de ses
questions, triées par id. L'ordre des questions, `label`, `needs`, `context`, `why` et `recommend` changent sans rien rouvrir. L'empreinte
d'une question découle de celle de la boîte : la console reçoit la première toute faite.

*Le report des réponses.* Une question **compte** si sa dernière réponse a été donnée sur une version où sa boîte avait la même
empreinte. Une boîte est **traitée** quand chacune de ses questions posées (D2 bis) compte. Une question dont la propre empreinte n'a
pas changé garde sa dernière réponse dans la vue : c'est le préremplissage d'une boîte rouverte, qui se renvoie entière.

*La règle d'état, calculée par la brique, une fois.* Par priorité : **en pointillé** (sans question), puis **traitée**, puis **bloquée**
(un besoin n'est pas traité), puis **rouverte** (déjà envoyée, plus traitée), puis **prête**. Une boîte traitée le reste quand l'un de
ses besoins est rouvert : **pas de cascade**, c'est à l'agent de rouvrir ce qui ne tient plus. Le verdict, « attend le Directeur », le
contrôle d'un envoi, la console, `card show` et le message à l'agent lisent tous cette règle ; l'agent ne garde aucun état.

*L'envoi.* Le Directeur seul envoie, une boîte à la fois, entière : toutes ses questions posées, sinon l'envoi est refusé (« la boîte
attend 5 réponses, l'envoi en porte 3 »). Une réponse de session est refusée. Une boîte bloquée ou en pointillé s'ouvre en lecture et se
commente (`comment`, avec `box`), mais ne s'envoie pas. L'envoi est refusé si la boîte a été réécrite depuis la version que le Directeur a
sous les yeux (« réécrite depuis, relisez-la »), sinon il est porté sur la version courante. Un renvoi est permis (« renvoyée »). Une note
seule est une réponse (D3 bis) ; si l'agent y lit un refus, il rouvre la boîte. Un envoi réveille l'orchestrateur une fois, avec un seul
message : la boîte, ses réponses, ce qu'elle débloque.

*Le redépôt.* L'agent redépose le fichier entier. Pour changer l'empreinte d'une boîte traitée, il écrit `reopen = true` sur la boîte, ou
`dropped = ["id"]` pour retirer une question ; sinon le dépôt est refusé. Un `reopen` ou un `dropped` sans objet est refusé aussi. Ces
contrôles se font sous le verrou.

*Le rédacteur.* L'orchestrateur est le seul à rédiger le DAG ; un délégué fournit du contenu et ne dépose rien. C'est le contrat de
l'agent, donné par la grammaire : la brique ne le contrôle pas.

*Le verdict et l'attente.* Le verdict n'est demandé que lorsque chaque boîte est traitée et que les pièces ont été redéposées après le
dernier envoi. La carte attend le Directeur s'il existe une boîte prête ou rouverte, sinon l'agent. Cela garde la règle actuelle d'`interactive_at` :
un redépôt du DAG compte comme tout dépôt interactif.

*La lecture.* `debussy card artifact --show` relit le fichier déposé, pour toutes les formes (un verbe de la brique : la CLI reste
mince et le verrou est relâché).

*Les coutures pour l'analyse.* Le contrôle du graphe ignore les questions ; le dessin ne connaît que des boîtes avec un état ; « en
pointillé = sans question » reste dans la couche interactive. Un graphe d'analyse viendra plus tard comme une forme `graph` avec un
`status`, **pas** comme un mode de `dag`.

**D4 bis (amendement, carte 105). Le parcours est découpé par les décisions, non par les colonnes.** Les colonnes rangent mal le même
parcours d'un board à l'autre (Medicis met « À valider » dans Construction) : `CardDetail.course` n'est plus par colonne, et il n'y a
pas un second parcours à côté. Le module Cycle construit la **forme** du parcours d'un type, à partir de sa seule définition (une
fonction pure, `cycle/course.py`, lue par `CycleRules.course`) ; aucune `Condition` n'en sort, la console et Card ne refont pas la règle
du cycle. Card remplit cette forme avec ce que la carte a vécu : ses visites, ses dépôts, ses décisions.

- **Les étapes.** Une étape commence à l'état de naissance du type, puis à chaque état de son chemin qui exige une décision verte ; elle
  porte le nom de son premier état. Un état entré sur un dépôt reste dans l'étape en cours (sa salle d'attente). Un type sans décision
  fait de chaque état une étape. Les décisions se placent avant l'état qu'elles ouvrent.
- **L'étape de résultat.** La dernière décision juge le résultat : son étape commence à la salle d'attente entrée sur le dépôt de la
  pièce qu'elle juge (à la décision elle-même sans salle), va jusqu'à la fin du chemin, et contient la décision et l'état qu'elle ouvre.
  Elle est marquée (`result`), pour que la console y range le Diff et la mesure.
- **Les pièces**, la première règle qui s'applique : une pièce sur laquelle porte une décision se range sous elle (`judged`) ; une pièce
  interactive sous la décision suivante (`answer`) ; une pièce exigée pour entrer dans un état, dans l'étape de cet état (`entry`) ;
  une pièce que le Directeur peut demander pour un état, dans l'étape de l'état d'avant (`demand`) ; une pièce libre dans l'étape où la
  carte l'a déposée, c'est-à-dire l'`state` de la ligne de son premier dépôt (rien à ajouter au ledger), la première tant qu'elle ne l'est pas
  (`free`).
- **Ce que remplit Card.** Chaque étape a ses états (visites, durée) et son statut ; chaque décision est attendue, tranchée (avec l'option et
  son verdict vert ou non) ou à venir, et nomme l'étape qu'ouvre son option verte ; un état visité que le board ne déclare plus va dans une
  dernière étape. Le mot « gate » ne passe ni dans le code ni dans le glossaire (il y désigne le contrôle d'une session) : on dit
  *décision*.

**D4 ter (amendement, carte 141). Ce qui est « à répondre », et ce dont la carte se passe.** Précise les pièces de D4 bis, sans
champ nouveau ni vue qui change de forme.

- **Le rôle `answer`** n'est plus `interactive != "never"` : c'est `ArtifactType.answered`, une forme à laquelle le Directeur répond dans
  la console (`questionnaire`, `dag`, `prototype`) **ou** un type dont le dépôt peut suspendre le verdict. L'union est un sur-ensemble
  strict de l'ancien rôle : seul le prototype entre (il est `interactive = "never"`, et passer à `optional` changerait le verdict).
  `interactive` garde son sens : un dépôt suspend le verdict, et la suspension ne se contourne plus (carte 544) : le verdict est refusé, il n'est pas proposé en avance. `answer` l'emporte sur `entry` et `demand`, et suppose une décision placée
  (sur un type sans décision qui ouvre un état, la pièce reste `free`).
- **La pièce épargnée.** Une pièce `answer` d'une décision `x` sort de la forme (`course.spare`, appliquée par `CycleRules.course`, pure,
  sur la copie que reçoit la carte : la forme en cache n'en dépend pas) quand : (1) elle n'a aucun dépôt ; (2) `model.green(x, facts)`
  est vrai, la règle même qui ouvre `{ decision = … }` ; (3) aucune demande (`Facts.demands`, requise ou souhaitée, pour n'importe quel
  état) ne la nomme. Après « Go » elle disparaît ; après « Réviser » elle reste ; après « Corriger » à la validation elle reste épargnée ;
  si ce qu'elle juge est redéposé après le Go, `green` tombe et elle revient.
- *(Remplacée par D4 quater, carte 523.)* **L'ordre de la frise est à la console**, pas au domaine : les pièces `answer` sous un titre « Interactif » juste avant leur décision,
  donc en tête de l'étape qui précède ; les pièces libres de cette étape (le plan, l'architecture) se dessinent sous la décision, après
  la pièce qu'elle juge ; l'étape de résultat et sa décision unique ne font qu'un seul bloc (la ligne d'étape porte l'état de la
  décision, puis la pièce jugée, Diff, Métriques, les pièces de l'étape, le groupe à répondre ; avec plusieurs décisions, les losanges
  la ferment) ; et un pied « Observabilité » (Échange, Journal, Chronologie, vues de toute carte).

Écartés : un champ `group` (le mot désigne déjà la catégorie du board, et il redirait `role` + `result`) ; un drapeau « masqué » (la pièce
épargnée sort de la forme, aucun lecteur n'a de filtre à ajouter) ; la règle dans Card (une seconde définition du vert, sans fraîcheur) ;
détourner `interactive`.

**D4 quater (amendement, carte 523). La console dessine le parcours en rail, et ses pièces dans une barre.** Remplace la puce
« L'ordre de la frise est à la console » de D4 ter. L'ordre reste à la console, et le domaine ne change pas (D4 bis et D4 ter tiennent),
mais il n'y a plus de frise.

- **Le rail** ne porte que les étapes et les décisions, le même en focus et hors focus (ADR 0104, amendement de la carte 523). Le losange
  d'une décision se dessine avant l'étape qu'elle ouvre, ou après la ligne de son étape quand il en fait partie (l'étape de résultat).
  Plus de titre « Interactif », de bloc de résultat ni de pied « Observabilité ».
- **Les pièces d'une décision appartiennent à l'étape dessinée au-dessus de son losange** (la première étape s'il n'y en a aucune
  au-dessus) ; les pièces d'une étape y restent. Cette règle remplace les quatre cas de placement de la frise. Le cadrage et son
  questionnaire passent ainsi sous « Cadrage », et non plus sous l'étape que la décision ouvre.
- **La barre des artefacts**, en tête du contenu, montre les pièces déposées de l'étape choisie dans le rail, puis, hors de toute
  étape, les vues de la carte : Diff, Métriques, Contrat, Échange, Journal, Chronologie. La page d'un artefact garde sa barre groupée
  par étape, selon la même règle.

`cardCourseRail` (`layers/card/app/utils/cardCourse.ts`) porte ces deux règles, et ses tests de `cardCourse.test.ts` les tiennent.

**D4 quinquies (amendement, carte 650). Les pièces se rangent par le groupe du type, et la console dessine les états.** Remplace les
règles de placement et le rail de D4 quater. Le domaine ne change pas.

- **Le parcours décide toujours quelles pièces la carte doit ou peut demander**, mais non plus où elles se rangent : une pièce est là si
  elle est déposée ou si le parcours la place ; la carte en est dispensée sinon.
- **Elles se rangent par le groupe que déclare le type de carte** (`group`), dans l'ordre du type, le groupe sans nom en dernier.
  `[artifacts] first` passe en tête de chaque groupe. Une seule fonction le dit, `cardPieces`
  (`layers/card/app/utils/cardPieces.ts`), lue par le rail, les barres, `[` `]` et « À toi ».
- **La console dessine les états et non les étapes** : l'avancement nomme l'état de la carte, chaque décision avant l'état qu'elle
  ouvre (`cardProgress`, `cardCourse.ts`). La coupe en étapes reste au domaine (`cycle.course`).

## Options écartées

- **Une question comme décision dynamique** (une décision dont l'orchestrateur donne les options) : la décision reste ce que le board
  déclare et ce qui ouvre une condition ; la question est un avis, portée par un artefact.
- **Le questionnaire comme genre de ligne déclaré** (ADR 0022) : une ligne n'a qu'un texte ; un questionnaire pose plusieurs questions,
  chacune avec ses options et une recommandation, et la réponse doit dire laquelle.
- **Des catégories tirées des colonnes** : une colonne range des états, pas des artefacts ; un cadrage peut servir à plusieurs états.
- **Relire le fichier d'un questionnaire à chaque lecture de la carte** : la page relit la carte souvent ; ce qui touche un fichier est
  un verbe à part. Les questions sont lues une fois, au dépôt.
- **Le prototype HTML comme produit** (D2 quater) : l'état serait calculé par la page, et rien ne se garderait d'une version à l'autre.
- **Le questionnaire étendu** (D2 quater) : il repart de zéro à chaque dépôt et ne donne qu'un parent par question.
- **Un patch au lieu du redépôt entier** (D2 quater) : le fichier entier se contrôle sous le verrou d'un coup ; `reopen` et `dropped`
  disent ce qui change.

## Ce qui suit

Le fil (le journal mêlé à la conversation de l'orchestrateur), seconde vue de la page ; un artefact lien (une PR).
