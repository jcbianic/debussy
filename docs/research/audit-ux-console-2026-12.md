# La console de Debussy, écran par écran : audit UX du 2026-12-14

Une note de recherche, pas une décision. Base lue : `359b5ac` (carte 518). Les `fichier:ligne` se relisent sur cette base.
Méthode en fin de note.

**Réponse courte : la console dit mal pour qui elle parle.** Le nombre de choses « à traiter » change d'un écran à l'autre, une carte d'un autre
Directeur s'affiche « Attend ta réponse », une décision est signée du nom de qui lit. Viennent ensuite des ids et des mots de fichier à la place
des noms, et des états vides ou en échec qui ne disent pas quoi faire. 116 points à corriger : 6 graves, 67 moyens,
43 légers ; 71 en effort S (quelques lignes), 44 en M (un composant ou une vue), 1 en L. Six chantiers transverses
en couvrent 78.

## 1. Par où commencer : les points graves

Ils induisent une décision en erreur ou rendent un écran inutilisable.

- **31.** « Répondue » affiché pour un brouillon pas encore envoyé (effort S)
- **32.** Sur téléphone, le fil de la carte fait 16 px (effort M)
- **33.** Diff illisible présenté comme vide, et « Validé » proposé quand même (effort M)
- **96.** Fuite CSS : navigation et boutons pleins écrits en rose d'erreur (effort S)
- **97.** Bulles d'un Directeur signées du nom du lecteur (effort S)
- **98.** Les cartes d'un autre Directeur s'habillent comme « à toi » (effort M)

## 2. Six chantiers transverses

Chacun, fait une fois, corrige des points sur plusieurs écrans. Les numéros renvoient aux sections 3 à 10.

### Une seule définition de « à vous »

Le compte « à traiter » change d'un écran à l'autre, et une carte d'un autre Directeur ressemble à la vôtre. Le lecteur ne sait plus ce qui l'attend vraiment.

À faire : La brique Card expose, pour l'appelant, `for_reader` et un compte unique (règle de l'ADR 0102 D4), avec le degré de retard calculé par Cycle (`late_by`). Barre latérale, accueil, board, rail et page de carte lisent ce champ. Un état terminal n'attend personne, et « Non lu » se distingue de « À vous ».

Points : 1, 4, 6, 20, 36, 37, 46, 87, 98, 102.

### Un nom lisible, jamais un id ni un login

Des ids émis, des logins et des clés internes s'affichent à la place des personnes, des agents et des cartes, contre l'ADR 0076. Une décision peut même être signée du mauvais nom.

À faire : Chaque vue porte `x` et `x_name` (Directeur, demandeur, agent, propriétaire) ; la console affiche le nom, et l'id passe dans BaseCopyId. ownerShown résout tout propriétaire en carte lisible, délégations comprises. Partout, un agent se lit « persona · poste ». Un e2e étend « la console ne montre aucun id émis ».

Points : 11, 22, 42, 60, 63, 73, 76, 80, 81, 82, 83, 89, 92, 95, 97, 99, 104, 109.

### Le domaine donne des données, la console écrit

Des phrases composées en français par le core, des ids d'état et des statuts bruts arrivent tels quels devant le Directeur, en anglais comme en français.

À faire : Les vues exposent des champs structurés : `state_label`, `type_label`, statut de session, attente {verb, label}, poste {genre, label}, compte rendu de délégation. La console compose chaque phrase par clé de catalogue, sans commande CLI ni clé de fichier. Un test cherche les mots français dans les en.json.

Points : 27, 29, 35, 43, 48, 70, 71, 77, 78, 79, 93, 103, 107.

### Une langue tenue : registre, pluriels, nombres, dates

Tutoiement et vouvoiement se mêlent, les pluriels sont faux, montants et dates suivent l'usage anglais en français, et les durées se lisent comme des heures.

À faire : Fixer le vouvoiement et le contrôler dans lint/catalogues.test.mjs, avec les pluriels vue-i18n (« {n} carte | {n} cartes »). format.ts devient la seule source : montant par Intl selon la langue, date courte selon la langue, durée avec ses unités et ce qu'elle mesure.

Points : 2, 9, 26, 69, 75, 94, 105, 106, 110, 112, 113.

### Chaque erreur et chaque vide disent quoi faire

Pages Nuxt brutes, chargement sans fin, diff illisible présenté comme vide, « aucune session ne peut tourner » : l'état réel se perd entre chargement, absence et erreur.

À faire : Un error.vue dans le shell, et un motif commun à chaque région : « en lecture » ; « vide », qui dit pourquoi et propose un geste ; « erreur », qui dit ce qui manque et propose « Relire » ou un retour. Une adresse inconnue (type, vue, skill, version) est réécrite, avec un avis.

Points : 33, 39, 51, 52, 56, 58, 65, 74, 84, 88, 91, 114.

### Mise en page gardée : contraste, surfaces, téléphone

Une règle CSS qui fuit, des fonds translucides, des textes de 8 px, un bouton flottant qui couvre le contenu et des écrans inutilisables à 390 px : aucun test ne les détecte avant le Directeur.

À faire : Stylelint refuse `[data-state]` nu, une taille sous 11 px et tout fond flottant autre que --sk-docked. Une variable --sk-fab-clear réserve la place du bouton « + ». Un style désactivé commun aux dialogues. Des e2e à 1440x900 et 390x844 vérifient chevauchements, fil visible et noms accessibles.

Points : 3, 19, 24, 25, 32, 34, 38, 59, 96, 100, 101, 108, 111, 116.

## 3. Accueil

*/*

L'accueil donne la place à des fils sans question et range les décisions dans des plis, et ses compteurs comptent des objets différents sans les nommer. La correction consiste à faire mener chaque chiffre à ce qu'il compte, à dire ce qu'une carte attend, et à expliquer en clair la page et ses deux portes d'entrée.

À garder :

- Dialogues « Demande » et « Nouvelle carte » : le focus arrive dans le champ de texte, Tab reste dans le dialogue, Échap le ferme et le focus revient sur le bouton qui l'a ouvert.
- Aucune erreur dans la console du navigateur sur les quelque 70 captures de l'accueil et des autres écrans.
- La palette Ctrl+K regroupe « Cette page », « Aller à » et « Console » avec le raccourci de chaque commande : une bonne porte d'entrée pour une nouvelle venue.

**1. Trois sens de « en cours », aucun compteur ne nomme son objet** — / (Accueil : bandeau, tuiles, panneau Boards)

Les tuiles affichent « 0 En cours · 0 En file · 0 Échoué » juste au-dessus de « À surveiller : sessions, 7/8 en cours ». « 0 Échoué » mène à « Aucun fil en échec. », alors qu'une carte et une session ont échoué. L'icône rouge « ⓘ1 » n'a pas de légende.

À faire : Nommer l'objet compté : « Fils en cours », « Fils en file », « Fils en échec ». Écrire le bandeau « Sessions : 7 sur 8 places, 2 en attente ». Ajouter une info-bulle « 3 fils + 4 cartes » sur « À toi », et l'entrée « échouées » à la légende du panneau Boards.

*Moyen · effort S · À qui* · `core/console/app/utils/home.ts:170-179`, `core/console/app/utils/home.ts:278-281`

**2. « Demande » et « + » : deux portes, rien ne dit laquelle** — / (Accueil), dialogues « Nouvelle demande » et « Nouvelle carte »

« Demande » ouvre « Nouvelle demande » (steward, liste native, « Envoyer »). Le « + » sans libellé visible ouvre « Nouvelle carte » : board réglé sur le premier de la liste, brief vide sans aide, verbe « Poser ». Aucun des deux ne dit quand choisir l'autre, et « demande » sert aux deux.

À faire : Renommer le bouton en « Demande au steward » et ajouter au dialogue : « Pour changer un board, l'instance ou un agent. Pour du travail à faire, créez une carte (+). » Ajouter une info-bulle « Nouvelle carte » sur le +, le verbe « Créer la carte », un texte indicatif au brief et le même sélecteur de board.

*Moyen · effort S · Mots* · `core/console/app/pages/index.vue:19`, `core/console/app/components/home/Demand.vue:1-4`

**3. Dialogue Demande : listes sans nom, bouton désactivé qui paraît actif** — / (Accueil), dialogue « Nouvelle demande », 1440 et 390 px

Les listes « Board » et « Agent » n'ont pas de nom accessible : le libellé vise un id qui n'existe pas. « Envoyer », désactivé tant que le champ est vide, garde son fond cyan plein. Le voile à 41 % laisse les fils lisibles derrière, et sur téléphone ils semblent cliquables.

À faire : Remplacer le select natif par USelect, ou lui donner l'id du UFormField. Dessiner le bouton désactivé en contour grisé, avec « Écrivez votre demande » sous le champ vide. Monter le voile à 60 % au moins dans les palettes sombres.

*Moyen · effort S · Lisibilité* · `core/console/app/components/home/Demand.vue:25-29`, `core/console/app/components/home/Demand.vue:31-35`

**4. Des fils sans question occupent la page, les décisions restent repliées** — / (Accueil : colonne Fils et panneau Boards)

La colonne « Fils » s'ouvre sur trois fils de steward « À toi », chacun avec « Vu, rien à signaler. » et le champ « Ta réponse à board-steward… » ouvert. Les quatre cartes à trancher restent cachées sous ✋2 / ✋1 / ✋1, et la tuile « 7 À toi » filtre sur « À toi 3 ».

À faire : Avec le filtre « À toi », afficher en tête des fils, même quand la liste n'est pas vide, « 4 cartes attendent votre verdict » avec leurs titres et un lien vers chacune. Replier le compositeur d'un fil à la main du Directeur derrière un bouton « Répondre ».

*Moyen · effort M · À qui* · `core/console/app/pages/index.vue:24-27`, `core/console/app/composables/useHome.ts:27-32`

**5. L'accueil n'explique rien et ses avis parlent jargon technique** — / (Accueil, premier contact après /welcome)

Rien n'explique ce que sont un board, une carte, un fil ou le Directeur. On lit « Fils Hors board » et des filtres en icônes seules (« Apprentissage », « Requête » au survol). Le bloc Instance, compté « à traiter » pour tous, affiche « Aucune clé mcp dans leur fichier. » et « sans épingle de tag (pyproject.toml…) ».

À faire : Écrire le nom des types à côté des icônes du filtre. Ouvrir chaque avis Instance par une phrase en clair et mettre le détail technique dans un pli « Détails ». Après /welcome, montrer une seule fois une note refermable : « Les agents demandent, vous décidez : ✋ marque ce qui vous attend. »

*Moyen · effort M · Mots* · `core/console/app/pages/welcome.vue:20-24`, `core/console/app/components/home/Threads.vue:29-35`

**6. Une carte en attente ne dit pas ce qu'elle attend** — / (Accueil : panneau Boards déplié)

Une fois dépliée, la ligne affiche « Purge RGPD des comptes inactifs · #36 · depuis 1 j 8 h · voir #36 » sans dire qu'un verdict de cadrage est attendu. Le board écrit « attend : Verdict de cadrage », avec « Trancher » et « EN RETARD ». Ici, le retard n'est qu'un liseré rouge.

À faire : Remplacer « voir #N » par le verbe de homeGesture (« Trancher → », « Répondre → »), comme dans Awaiting.vue, et ajouter une pastille « en retard ». Ensuite, faire porter « awaited » par la vue AwaitingCard pour afficher « attend : Verdict de cadrage », comme sur le board.

*Moyen · effort M · À qui* · `core/console/app/components/home/Boards.vue:51-52`, `core/console/app/components/home/Awaiting.vue:53`

**7. Les sessions ouvertes par le Directeur manquent dans les fils** — / (Accueil : colonne Fils, onglets Tout, Échoué, Clos)

Sous « Fils Hors board », seuls les stewards de board apparaissent. Le board y est nommé deux fois et la ligne finit sur « board-steward · ». Les sessions lancées par le Directeur (demo-vendredi, meili-typesense en échec) n'y sont pas, si bien que « Aucun fil en échec. » et « Aucun fil clos ces 7 derniers jours. » sont faux.

À faire : Inclure les sessions dont le Directeur est le demandeur et qui n'ont pas de propriétaire au-dessus, lues par find/names. À défaut, ajouter un lien « Vos sessions directes → Observabilité › Sessions ». Supprimer « Hors board », ne pas répéter le board, ne pas afficher « · » devant du vide, écrire « depuis 21 j ».

*Moyen · effort M · À qui* · `core/console/app/composables/useHome.ts:46`, `core/console/app/utils/home.ts:214-231`

## 4. Planification

*/plan, /plan/features/[n]*

La Planification montre ses propres données sous une forme brute ou en double : ids d'horizon pendant un changement de coupe, date ISO, « En cours » avec deux sens, board par son id, quatre « Armer » pour deux entrées. Elle remplit aussi des choix que le Directeur n'a pas faits. La correction : chaque chose montrée une fois, dans les mots du lecteur, une grille qui suit l'axe des données reçues, et des choix laissés vides tant qu'il n'a pas décidé.

À garder :

- Le tri « À trier » affiche ses raccourcis (J K, R, P, M, X, Z, N) et dit ce qui suffit pour armer une entrée (« Son board, son type et son brief suffisent pour l'armer »).
- Aucune erreur dans la console du navigateur sur les captures du plan et des pages feature.

**8. La coupe « Release » affiche un instant now / next / later** — /plan?vue=route&coupe=release:none:all, Feuille de route, coupe Release

Juste après le clic sur « Release », la grille montre « En cours · now · next · later · Sans release ». Les features restent rangées par horizon, et « Compte client v2 » tombe dans « Sans release ». Sur une passerelle lente, cet état dure et trompe.

À faire : La grille prend son axe dans la réponse qu'elle dessine (`data.cut.columns`, exposé par usePlanRoadmap), pas dans l'adresse. L'ancienne grille reste estompée (aria-busy) jusqu'à l'arrivée de la nouvelle réponse. Un test de région interdit tout mélange d'ids d'horizon et de releases.

*Moyen · effort S · Mots* · `core/console/layers/plan/app/components/plan/RoadmapRegion.vue:29`, `core/console/layers/plan/app/utils/planRoad.ts:15`

**9. Release : date ISO brute, aucun repère, aucune alerte quand elle est vide** — /plan?vue=route, Feuille de route, coupe Release

« 2.4 « Avant Noël » 2026-12-18 · En cours · Aucune entrée » : rien ne situe le 18 décembre par rapport au 14. Une release vide à quatre jours de sa date se présente comme n'importe quelle autre.

À faire : Date dans la langue du lecteur, avec l'écart tiré du `now` de la page : « ven. 18 déc. · dans 4 j », « dépassée de 2 j » (util de format.ts). Release vide : « Aucune feature rangée : glissez-en une dans sa colonne », en ton warn à moins de 7 jours. Aucun calcul de retard (ADR 0110 D7).

*Moyen · effort S · Lisibilité* · `core/console/layers/plan/app/components/plan/Release.vue:18-19`, `core/console/layers/plan/i18n/locales/fr.json:190`

**10. Board et type présélectionnés pour une idée sans board** — /plan, Planification, À trier

L'idée brute « Un tableau de bord des ventes… » s'ouvre avec « Board : Boutique », « Type : work » et « Son board, son type et son brief suffisent pour l'armer. ». « Ranger : prête » (R) la range sur un board que personne n'a choisi.

À faire : planForm garde le board de l'entrée, sinon celui d'une portée à un seul board, sinon rien. Decide.vue ajoute « Choisir un board… » et un type vide. « Ranger : prête » et R restent désactivés sans board et type, avec « Choisissez son board et son type pour la ranger prête. ».

*Moyen · effort S · Divers* · `core/console/layers/plan/app/utils/plan.ts:77-78`, `core/console/layers/plan/app/components/plan/Decide.vue:27-35`

**11. Le board d'une entrée s'affiche par son id** — /plan/features/[n], page d'une feature ; /plan?vue=route, tuiles de la Feuille de route

Chaque tuile d'entrée affiche « fnmcdm » à la place du nom du board, contre l'ADR 0076 (la console ne montre aucun id émis). Le lecteur ne sait pas sur quel board l'entrée sera armée.

À faire : Ajouter `board_name` à IntakeView (la clé et le nom, comme ArmLoad.board_name) et l'afficher dans Tile.vue avec la pastille du board. L'id reste copiable par BaseCopyId. La correction vaut pour la page feature et pour la feuille de route.

*Moyen · effort S · Noms* · `core/console/layers/plan/app/components/plan/Tile.vue:25`, `core/domain/debussy/plan/views.py:53-68`

**12. Page feature : titre doublé, quatre « Armer » pour deux entrées** — /plan/features/[n], page d'une feature

« Moyens de paiement » paraît en en-tête, puis en h2 « Moyens de paiement 0/2 finies ». Chaque entrée paraît dans « Frontière » puis dans « Entrées », chaque fois avec son « Armer » : quatre boutons pour deux entrées. Ni horizon ni release ; le fil d'Ariane s'arrête à « Planification ».

À faire : Retirer le h2 de FeatureRegion. Mettre la progression et « Horizon : Ensuite · Release : 2.5 « Soldes d'hiver » » dans le #meta de la page. Garder un seul « Armer », sur la tuile, et réduire la Frontière à un badge « armable maintenant ». Ajouter la feature au fil d'Ariane, comme dans agents/[id].vue.

*Moyen · effort M · Densité* · `core/console/layers/plan/app/pages/plan/features/[id].vue:15`, `core/console/layers/plan/app/components/plan/FeatureRegion.vue:24`

**13. « En cours » désigne une release et la colonne des entrées armées** — /plan?vue=route, Feuille de route, axes Horizon et Release

Sur le même écran, « 2.4 « Avant Noël » … En cours / Aucune entrée » décrit une release ouverte, tandis que la colonne « En cours 0 » ne compte que les entrées armées depuis le plan. Le lecteur y cherche les cartes qui avancent sur les boards et croit le plan arrêté.

À faire : Renommer plan.release.open en « Ouverte » (EN « Open ») et plan.road.horizons.live en « Armées depuis le plan » (EN « Armed »). Note de la colonne : « Les cartes nées d'une entrée de ce plan. Les cartes créées sur un board n'y paraissent pas. ».

*Léger · effort S · Mots* · `core/console/layers/plan/i18n/locales/fr.json:190`, `core/console/layers/plan/i18n/locales/fr.json:102`

**14. Axe Release : l'indice parle encore d'horizons et de « carte »** — /plan?vue=route&coupe=release:none:all, Feuille de route, axe Release

Au-dessus des colonnes de releases reste « Glissez une entrée d'un horizon à l'autre, ou choisissez son horizon sur la carte. ». Sur cet axe, glisser range une feature dans une release. « Carte » y désigne une tuile du plan, pas ce qui naît en armant.

À faire : Deux clés, choisies selon cut.columns : plan.road.hint « …ou choisissez son horizon sur sa tuile. » et plan.road.hintRelease « Glissez une feature dans une release pour l'y ranger, ou dans « Sans release » pour l'en sortir. », en FR et en EN, testées dans RoadmapRegion.test.ts.

*Léger · effort S · Mots* · `core/console/layers/plan/app/components/plan/RoadmapRegion.vue:21`, `core/console/layers/plan/app/components/plan/Grid.vue:14`

**15. Deux rangées de pastilles sans libellé visible** — /plan?vue=route, Feuille de route

Sous l'indice, une rangée « Libre · Par feature · Par board » puis une rangée « Horizon · Release », de même style. Leur rôle n'est dit que dans les aria-label « Regrouper » et « Colonnes ». « Libre » ne dit pas « sans regroupement ».

À faire : Un libellé court devant chaque groupe, « Lignes : » et « Colonnes : », relié par aria-labelledby. rows.none devient « Sans regroupement » (EN « Ungrouped »). Le style du libellé va dans assets/css.

*Léger · effort S · Lisibilité* · `core/console/layers/plan/app/components/plan/RoadmapRegion.vue:22-27`, `core/console/layers/plan/i18n/locales/fr.json:108-123`

**16. « Équipe du plan » vide reste dépliée à chaque visite** — /plan, Planification, rail

« Le plan n'a pas encore d'équipe », l'extrait « # plans/plan.toml recruits = ["ravel"] » et « Elle passe par la PR de l'instance » occupent un quart de l'écran. Une section repliée se rouvre au rechargement.

À faire : pages/plan/index.vue passe `v-model:open` à false quand l'équipe est vide (lue par usePlanTeam), avec un compteur « 0 ». L'état vide tient en une ligne, « Pas d'équipe du plan », suivie du lien « comment en déclarer une ». L'extrait plans.toml n'apparaît qu'au dépli.

*Léger · effort S · Densité* · `core/console/app/components/base/Fold.vue:7`, `core/console/layers/plan/app/pages/plan/index.vue:68`

## 5. Board

*/boards/[id], stats, vues Livré et Journal*

Le board compte beaucoup mais nomme peu : chiffres sans unité ni légende, une alerte « en retard » posée sur tout, la carte mère répétée dans chaque colonne, des titres coupés à dix lettres. La correction : écrire chaque chiffre avec ce qu'il compte, graduer le retard dans le domaine et retirer les traces en double.

À garder :

- Le rail « En attente » regroupe ce qui attend le Directeur par geste (« Répondre », « Trancher »), avec le n° de chaque carte et son ancienneté : on sait quoi faire en premier.
- Une carte qui pose une question l'affiche en entier sur le board avec « Répondre », et « Trancher » ouvre la carte directement sur le bon artefact avec sa barre de décision.
- Séjours par état annonce sa fenêtre exacte (« Du 14 nov., 17:11 au 14 déc., 17:11 ») et définit sa mesure (« Séjour net = travail + système, hors attente Directeur »).
- Les états des cartes ne passent pas par la couleur seule : chacun porte un libellé (EN RETARD, EN COURS, À L'ARRÊT) et une icône.

**17. « Armer une carte » demande une PR, même sans dépôt de code** — /boards/[id], board (colonne de naissance) ; /plan

Sur le board Design (maquettes, aucun dépôt déclaré), « Armer une carte » ouvre « Aucun groupe de PR : collez l'adresse ou le numéro d'une PR… ». Au plan, « Armer » crée une carte depuis une idée. Trois entrées de création coexistent, et Nouvelle carte se valide par « Poser ».

À faire : Nommer le bouton d'après sa source (« Armer depuis une PR ») et le ranger dans « Plus d'actions » quand le board ne déclare ni groupe d'issues ni dépôt explicite. Ne laisser dans la colonne que « Nouvelle carte ». Remplacer « Poser » par « Créer la carte » (EN « Create card »).

*Moyen · effort S · Mots* · `core/console/layers/board/app/utils/boards.ts:111-114`, `core/console/layers/board/i18n/locales/fr.json:654-655`

**18. Rail Stats : taux sans effectif, chiffres sans unité** — /boards/[id], rail du board (section Stats)

« Failure rate (30 d) 33% » pour une carte en échec sur trois ; « Succeeded 2 · Failed 1 · Running 8 » sans dire « cartes », « Running » comptant les cartes ouvertes ; « not followed » sous une frise sans axe.

À faire : « Échec (30 j) : 1 carte sur 3 terminées » ; « Cartes : 2 livrées · 1 en échec · 8 ouvertes » (EN « 8 open ») ; « pas de cible » (EN « no target ») avec un lien vers les Cibles ; frise bornée min/max ou retirée du rail. Le bouton flottant est traité en I18.

*Moyen · effort S · À qui* · `core/console/layers/board/app/utils/boardStats.ts:17-18`, `core/console/layers/board/app/components/board/StatsFacts.vue:2-4`

**19. Titres des cartes livrées et bandeaux d'état coupés** — /boards/[id], colonnes de fin (Remis, Livrée, Fermée)

Repliés, les titres tombent à une dizaine de lettres : « Maquettes … ✓ $6.75 », « Galerie pro… », « Audit de co… » ; coût et icône prennent 40 % de la ligne. Les bandeaux d'état aussi : « À L'ARR… », « EN CHAR… », « VERD… ».

À faire : En vue repliée, titre sur deux lignes (`line-clamp: 2`, comme la tuile dépliée), coût et signaux sur une seconde ligne plus petite. Bandeau d'état : retour à la ligne autorisé ou interlettrage réduit, au lieu de l'ellipse.

*Moyen · effort S · Lisibilité* · `core/console/app/assets/css/components/base.css:527-528`, `core/console/app/assets/css/components/base.css:441`

**20. « En retard » partout : la pastille rouge ne distingue rien** — /boards/[id], rail « En attente » et tuiles

Les six entrées du rail « En attente » portent « en retard », de « depuis 2 h 09 » à « depuis 4 j 6 h », et les tuiles le même bandeau « EN RETARD », de même teinte. Avec un seuil de 60 min, une heure et quatre jours se ressemblent.

À faire : Calculer dans le module Cycle un degré de retard (`late_by` = attente ÷ seuil), exposé par la vue ; la console le montre en trois tons : neutre sous le seuil, ambre jusqu'à quatre fois, rouge au-delà. Seuil du modèle `debussy-product` porté à une demi-journée.

*Moyen · effort M · À qui* · `core/domain/debussy/cycle/model.py:634`, `core/console/layers/board/app/components/board/Line.vue:26`

**21. La carte mère répétée dans chaque colonne, avec des notes énigmatiques** — /boards/[id], colonnes du board

Bande « CARTE MÈRE 16 … 0/3 · 1 vous attend », puis dans chaque colonne « n° 16 1 sur 3 ici », « Carte mère n° 16 0/3 », une tuile fantôme, et les notes « 1 carte épinglée en tête », « 1 plus haut, avec sa mère ». Quatre traces d'une famille encombrent les colonnes.

À faire : Garder la bande en tête ; dans les colonnes, un liseré de la teinte de la famille et la puce « ↑ n° 16 » sur les sous-cartes. Supprimer l'en-tête « 1 sur 3 ici », la tuile fantôme quand la bande est visible, et la note « 1 plus haut, avec sa mère ». La note d'épinglage reste (I39).

*Moyen · effort M · Densité* · `core/console/app/components/base/Columns.vue:63-70`, `core/console/app/components/base/Columns.vue:83-84`

**22. En-tête du board : chiffres, initiales et menus sans légende** — /boards/[id], en-tête du board et en-tête compact

« Boutique ⓘ 15 » (ouvertes, au survol seulement) face à « 20 carte(s) » dans la barre latérale ; équipe en initiales « L C U D A +1 » nommées par leur modèle (« ux-designer ») ; « Capacité : aucune · 1 actives » ; « 0/7 » nu ; « ··· » et « ••• » côte à côte.

À faire : « 15 ouvertes » à côté du nom ; « 20 cartes · 15 ouvertes » dans la barre latérale, avec un vrai pluriel. « Sans limite · 2 actives ». Membres nommés « Chopin · ux-designer ». « 0/7 au travail » dans l'en-tête compact. Un seul « … » : menu de l'équipe fusionné dans « Plus d'actions ».

*Moyen · effort M · À qui* · `core/console/layers/board/app/pages/boards/[id]/index.vue:180`, `core/console/layers/board/app/pages/boards/[id]/index.vue:188`

**23. Séjours : attente du Directeur cachée, colonnes vides, médianes anonymes** — /boards/[id]/stats, Séjours par état

« En attente du Go · 1 min · 100 % » alors que l'attente brute est de 4 j 16 h (au survol seulement) ; ligne « En cours », colonnes « VS 30 J PRÉC. » et « CIBLE » entièrement vides ; « work · Coût $0.49 » sur une frise sans axe, points « carte 8 » sans titre, archivée comprise.

À faire : Écrire « 4 j 16 h · 100 % » dans la cellule d'attente. Remplacer une colonne vide par une note (« aucune cible de séjour : en fixer une dans [targets] »). Libeller « Coût médian », « Délai médian ». Borner la frise, nommer les points par leur titre, exclure les archivées, rappeler les totaux du rail.

*Moyen · effort M · Densité* · `core/console/layers/board/app/utils/boardStats.ts:103`, `core/console/layers/board/app/utils/boardStats.ts:34`

**24. Sur téléphone : colonnes coupées, consigne du diff fausse** — /boards/[id], /cards/[n]?vue=diff et ?vue=demo, à 390 px

À 390 px, la bande « CARTE MÈRE 16 Tunnel de commande : p » et la colonne Cadrage débordent ; le diff dit « un fichier à gauche, son diff à droite » alors que tout est empilé ; en Avant/Après, le « + » flottant chevauche la barre de revue fixe.

À faire : Sous 640 px : une colonne par écran avec défilement aimanté (`scroll-snap`) et onglets de colonnes ; bande de découpe qui passe à la ligne. Consigne neutre : « la liste des fichiers, puis le diff du fichier choisi ». Bouton flottant remonté au-dessus de toute barre d'action fixe.

*Moyen · effort L · Téléphone* · `core/console/app/assets/css/components/base.css:377`, `core/console/app/assets/css/components/base.css:388-396`

**25. La barre du haut laisse voir les cartes en transparence** — /boards/[id], après défilement

Après défilement, « Attend le rapport de zax93m… » et « EN RETARD depuis 8 h » restent lisibles derrière le fil d'Ariane « Design » : le fond est à 92 % sans flou dans le style « orbite », et les textes se superposent.

À faire : Fond de `.topbar` opaque : `var(--sk-docked)`, opaque par règle des palettes, ou 100 % de `--sk-ground` quand `--sk-glass` vaut `none`.

*Léger · effort S · Lisibilité* · `core/console/app/assets/css/components/topbar.css:3`, `core/console/app/assets/css/theme/styles/orbite.css:23`

**26. Pluriel faux, espace manquante, bouton en double** — /boards/[id]?view=journal (Journal), ?view=delivered (Livré), /instance/boards/[id] (Définition)

Journal : « 1 ont bougé » et « maintenant· aujourd'hui », sans espace. Livré : la légende « Release » est suivie d'un bouton « Release ».

À faire : Pluriel i18n « {n} a bougé | {n} ont bougé » ; espace dans la clé `waitsToday` ; bouton « Lire les releases ». Les puces sans titre relèvent de I103, la tuile Dépôts de I104, « 20 carte(s) » de I37.

*Léger · effort S · Langue* · `core/console/i18n/locales/fr.json:662`, `core/console/i18n/locales/fr.json:688-690`

**27. Tuile Activité : « passe d'abord : awaits » non traduit** — /instance/boards/[id], Définition du board

La tuile Activité affiche « 60 min avant retard » puis « passe d'abord : awaits » (EN « first: awaits ») : la valeur brute de `[activity] first`, visible sur tous les boards puisque c'est le défaut.

À faire : Deux clés selon la valeur, choisies par une table dans boardSettings.ts, sans clé dynamique : `firstAwaits` « les cartes qui vous attendent passent d'abord » / « cards awaiting you come first », `firstFailed` « les échecs passent d'abord » / « failures come first ».

*Léger · effort S · Mots* · `core/console/layers/board/app/utils/boardSettings.ts:174`, `core/console/layers/board/i18n/locales/fr.json:1285`

**28. En anglais, « Delay » pour le seuil de retard** — /boards/[id], rail du board (section Définition), en anglais

En anglais, le rail dit « Definition 24/11 09:40 · Delay after 60 min waiting for the Director », juste sous « Lead time » : « Delay » se lit comme un délai de livraison. Le français dit bien « Retard ».

À faire : Clé EN `board.rail.late` : « Late after », avec `lateText` « {n} min waiting for the Director ». Le français reste « Retard ».

*Léger · effort S · Langue* · `core/console/layers/board/i18n/locales/en.json:207`, `core/console/layers/board/app/components/board/Rail.vue:16`

**29. « 1 out of range » ne dit pas quelle mesure dépasse** — /boards/[id], tuiles des cartes

Les tuiles 42, 39, 34 et 40 portent « ⚠ 1 out of range » sans nommer la mesure ; seuls l'anneau ambre sur « 3 d » et son survol (« Over target: the card's lead time exceeds its board's target ») le disent, sans lien visible entre les deux signaux.

À faire : La vue tuile porte le nom des chiffres hors plage (`out: ["lead"]`) ; pour un seul, écrire « Délai hors plage » (EN « Lead time out of range ») ; au-delà, « n hors plage » avec la liste au survol. Clés FR/EN par mesure.

*Léger · effort M · Mots* · `core/console/app/utils/tile.ts:124-134`, `core/console/i18n/locales/fr.json:343-348`

**30. Vue Livré : quatre points anonymes, aucune liste** — /boards/[id]?view=delivered, onglet Livré

Des filtres plus grands que le reste de la page (« Thème Sans thème 4 », « Type quick 3 work 1 »), puis un cadre « Réseau » presque vide : quatre points sans titre, « Sans thème 4 ». Rien ne dit quelles cartes ont été livrées.

À faire : Une forme « Liste » par défaut (titre, date de livraison, coût, lien vers la carte), Réseau et Îlots en option. Filtres à 12–13 px, comme `.cardtile` et `.board-tools`.

*Léger · effort M · Densité* · `core/console/app/assets/css/components/board.css:1059-1062`, `core/console/layers/board/app/components/board/DeliveredFilters.vue:56-66`

## 6. Carte

*/cards/[n] et ses vues, pages d'artefact*

La page de la carte affiche des signaux qui se contredisent : des comptes d'attente qui ne désignent aucune ligne, des ids d'état bruts, un diff illisible présenté comme vide, une carte livrée qui se dit encore en cours. Sur téléphone, la conversation est même hors d'atteinte. Le correctif : un seul libellé par état, des comptes qui désignent une ligne visible, des états d'erreur nommés, et un Parcours replié sur petit écran.

À garder :

- La barre de décision en bas de carte : qui a déposé et depuis quand (« Déposée le 13/12 09:13 par Bach… attendue depuis 1 j 8 h »), la note pour le handler, et le repli « Conséquences » qui dit ce que fait chaque choix.
- La vue Questions : le contexte de chaque question, l'option « CONSEILLÉE » argumentée, l'auteur de chaque réponse, Précédent / Suivant et « Trancher sans attendre les réponses ».
- La revue Avant / Après : côte à côte, balayage, configurations clair / sombre / mobile, outil Zone, zoom, rappel du critère « À attendre ».
- Quand le diff échoue, la console dit où elle a cherché (refs/heads/…, refs/remotes/origin/…) et propose « Relire ». Une version ancienne est signalée « ancienne · Voir la dernière ».

**31. « Répondue » affiché pour un brouillon pas encore envoyé** — /cards/[n]?vue=questions, vue Questions

Sur la carte 35, les questions 1 et 2 sont cochées ✓ et la question 1 dit « Répondue », alors que rien n'est parti : « Revoir et envoyer » attend en bas et la barre dit « 3 questions ouvertes ». Le Directeur peut croire avoir répondu.

À faire : Distinguer réponse envoyée et brouillon : nouvelle clé card.steps.stateDraft « Brouillon · pas encore envoyé », coche creuse dans la liste, en tête « 2 brouillons · 3 sans réponse ». « Répondue » seulement quand la question porte une réponse.

*Grave · effort S · États et erreurs* · `core/console/layers/card/app/components/card/QuestionSteps.vue:3-7`, `core/console/layers/card/app/components/card/QuestionSteps.vue:79-81`

**32. Sur téléphone, le fil de la carte fait 16 px** — /cards/[n] (vue Échange), page de la carte sur téléphone et tablette en portrait

À 390x844 et 768x1024, le Parcours remplit l'écran, le fil mesure 16 px, le compositeur est sous le bas de l'écran et la page ne défile pas. Le Directeur ne peut ni lire la conversation ni écrire au handler.

À faire : Sous 900 px de large, replier le Parcours derrière le bouton « Parcours ▾ » du mode focus, laisser la page défiler, donner au fil une hauteur propre (au moins 20rem) et coller le compositeur en bas. Un e2e à 390x844 vérifie un fil d'au moins 200 px et un compositeur visible.

*Grave · effort M · Téléphone* · `core/console/app/assets/css/components/card.css:87-90`, `core/console/app/assets/css/components/card.css:246-249`

**33. Diff illisible présenté comme vide, et « Validé » proposé quand même** — /cards/[n]?vue=diff, vue Diff et barre de verdict

Quand la branche manque au clone : « 0 fichier +0 −0 », coche verte « 0/0 », « Rien à comparer » au centre, et un encadré neutre « normal tant que la branche n'est pas poussée » alors que la PR #464 existe. En bas, « Validé · Corriger » reste offert sans avertissement.

À faire : Si la source manque : total « — », pas de coche, au centre un avis orange « Le diff ne se lit pas : la tête de la branche manque dans ce clone », « Relire » et « Lire le diff sur la PR #n ». Dans la barre de verdict, une ligne « Le diff n'a pas été lu », sans bloquer « Validé ».

*Grave · effort M · États et erreurs* · `core/console/layers/card/app/components/card/Changes.vue:30`, `core/console/layers/card/app/components/card/Changes.vue:41-42`

**34. Le titre de la carte recouvre son n° et son Directeur** — /cards/[n], en-tête de la page de la carte (1440 px, rail ouvert)

À 1440x900, rail ouvert, « Tunnel de command… » s'imprime par-dessus « Directeur camille » (cartes 16, 5, 21, 32). Le n°, le type et le Directeur deviennent illisibles à la largeur d'écran la plus courante. Seul le fil d'Ariane garde le titre lisible.

À faire : Appliquer à toutes les largeurs les règles du téléphone : min-width:0 sur .card-title, .card-title__text et .page-head__main, titre élidé, crayon hors de l'élision. Sous 1040 px de conteneur, masquer le type puis le Directeur. Ajouter un e2e de non-chevauchement titre / méta à 1440x900.

*Moyen · effort S · Lisibilité* · `core/console/app/assets/css/components/card-page.css:6-7`, `core/console/app/assets/css/components/card-page.css:12-15`

**35. Barre « Réponse attendue » : puces collées et état brut** — /cards/[n], barre du bas « Réponse attendue »

La barre lit « Boutiquen° 35framing⓪Réponse attendue: Questions — 3 questions ouvertes → Répondre ». Les puces n'ont pas d'espace, l'état est l'id « framing », il manque l'espace avant les deux-points et le bouton touche le texte. Le n° et le board répètent l'en-tête.

À faire : Retirer de la barre les puces board, n° et état, que l'en-tête montre déjà. Donner à .card-expected la mise en page de la barre de verdict (flex, écart de 12 px, bouton à droite). Écrire « Réponse attendue : Questions · 3 questions ouvertes ».

*Moyen · effort S · Lisibilité* · `core/console/layers/card/app/components/card/Expected.vue:13-22`, `core/console/app/assets/css/components/card.css:423`

**36. « 1 attend » au-dessus de conversations toutes « done »** — /cards/[n], rail de la carte, pli Conversations

Le pli dit « CONVERSATIONS · 1 attend · 3 » au-dessus de « Bach · 1 intervention · done » et « Vivaldi · 4 interventions · done ». Aucune ligne ne dit laquelle attend, et le statut reste en anglais brut.

À faire : Dans RailAgents, poser sur la ligne du handler la pastille « vous attend » quand il attend une réponse. Traduire le statut par des clés : « terminée », « en échec », « en cours ». Le drapeau du pli désigne alors une ligne visible.

*Moyen · effort S · À qui* · `core/console/layers/card/app/components/card/Rail.vue:38`, `core/console/layers/card/app/components/card/RailAgents.vue:40`

**37. « À vous : 3 » et « À TOI 5 » comptent deux choses** — /cards/[n], en-tête et colonne « À toi » de la page de la carte

L'en-tête dit « À vous : 3 · suivante → » (les cartes du board qui attendent), la colonne « À TOI 5 » (les pièces non lues de cette carte). Deux comptes voisins, deux formes d'adresse : le catalogue mêle « vous » et « tu » (« attend ta réponse », « Ranger la traitée »).

À faire : Renommer le groupe de la colonne en « Non lu · 5 » et réserver « À vous » à ce qui demande un geste. Le choix du vouvoiement et son contrôle relèvent de I8.

*Moyen · effort S · À qui* · `core/console/layers/card/i18n/locales/fr.json:50`, `core/console/layers/card/i18n/locales/fr.json:1166`

**38. Menu Parcours translucide, dates des entrées coupées** — /cards/[n], menu « Parcours ▾ » du mode focus

Ouvert sur les cartes 5 et 31, le menu laisse lire les captures et le tableau à travers « Le cadrage v2 », « Le plan », « Questions ». Les dates sont coupées (« 28/11 11:3 »). Le fond --sk-raised est translucide dans la palette orbite.

À faire : Fond var(--sk-docked), opaque dans toutes les palettes, avec l'ombre --sk-elevation. Largeur min(400px, 90vw), ou date renvoyée à la ligne. Vérifier dans appearance.test.ts qu'aucun popover n'utilise --sk-raised.

*Moyen · effort S · Lisibilité* · `core/console/app/assets/css/components/card.css:90`, `core/console/app/assets/css/theme/palettes/orbite.css:36-37`

**39. Type d'artefact inconnu : page blanche « 500 Server Error »** — /cards/[n]/artifacts/[type]/[n], pleine page d'un artefact

/cards/5/artifacts/nope/1 affiche la page d'erreur de Nuxt, « 500 Server Error », en anglais, sans en-tête ni retour. Un lien périmé suffit (type renommé dans le fichier du board), alors qu'une version ou une carte absente a son message propre.

À faire : Quand le type manque, dessiner la page comme pour une version absente : « Cette carte n'a pas d'artefact « nope » » et un bouton « Retour à la carte ». Ne plus passer shelf! aux composants enfants.

*Moyen · effort S · États et erreurs* · `core/console/layers/card/app/pages/cards/[id]/artifacts/[type]/[n].vue:33`, `core/console/layers/card/app/pages/cards/[id]/artifacts/[type]/[n].vue:46-51`

**40. La barre des artefacts range les pièces sous la mauvaise étape** — /cards/[n]/artifacts/[type]/[n], barre des artefacts

Sur la carte 5, la barre lit « En cours · Questions · Le cadrage | Cadrage · Le plan », alors que le Parcours range Questions, Le cadrage et Le plan sous « Cadrage ». Chaque étiquette d'étape se lit décalée d'un cran.

À faire : Pour chaque type, prendre le groupe où le Parcours le dessine (le premier), pas le dernier écrit dans la Map. Ajouter un test : cardArtifactBar et cardCourseRows donnent les mêmes étapes pour une même carte.

*Moyen · effort S · Divers* · `core/console/layers/card/app/utils/cardCourse.ts:90`, `core/console/layers/card/app/utils/cardCourse.ts:92-97`

**41. Pleine page d'un artefact texte : aucun accès aux versions** — /cards/[n]/artifacts/[type]/[n], cadrage, plan ou remise en pleine page

Sur /cards/5/artifacts/framing/2, rien ne mène à la version 1, alors que l'onglet de la carte montre « Version 2, 28/11 11:32, validée » et « Version 1, 28/11 09:59 ». Le Directeur qui ouvre la pleine page pour relire perd l'historique.

À faire : Reprendre sur la pleine page la rangée de puces de version de l'onglet (clés card.versions.row et « Version {n}, {time} » déjà au catalogue), à côté de Formaté / Source.

*Moyen · effort S · Divers* · `core/console/layers/card/app/components/card/ArtifactPage.vue:17`, `core/console/layers/card/app/components/card/ArtifactPage.vue:69-73`

**42. « Modifier mes réponses » offert à qui n'a pas répondu** — /cards/[n]/artifacts/questions/[n], questionnaire répondu

Camille ouvre le questionnaire de la carte 5, livrée depuis 3 jours : les réponses sont signées « ines a répondu », et le bouton dit « Modifier mes réponses ». Le « mes » est faux, et rouvrir les réponses d'une carte livrée n'a plus de sens.

À faire : Masquer le bouton une fois passé le verdict que ces réponses préparent. Ailleurs, écrire « Modifier les réponses » quand le lecteur n'en est pas l'auteur. Signer par le nom (« Inès Haddad »), pas par le login.

*Moyen · effort S · Noms* · `core/console/layers/card/app/components/card/QuestionSteps.vue:35-36`, `core/console/layers/card/app/components/card/QuestionSteps.vue:116-120`

**43. En-tête surchargé : id d'état brut, compteurs sans libellé** — /cards/[n], en-tête de la page de la carte

L'en-tête aligne « n° 36 · work · Directeur camille · À vous : 1 · go · depuis 2 j 6 h · Geler · 1 / 4 · Cadrage ‹ › ». L'état est l'id du board (« go », « delivered ») quand le Parcours dit « En attente du Go », et « 1 / 4 » ne dit pas ce qu'il compte.

À faire : Montrer le libellé d'état du board avec sa durée dans une seule pastille (« En attente du Go · 2 j 6 h », l'id en title) et supprimer la pastille « depuis ». Libeller les compteurs : « Carte 1 sur 4 · Cadrage ».

*Moyen · effort M · Densité* · `core/console/layers/card/app/pages/cards/[id]/index.vue:37-46`, `core/console/layers/card/app/components/card/State.vue:1-10`

**44. Revue des captures : trois circuits d'avis, quatre noms** — /cards/[n]?vue=demo, vue Avant / Après et barre de verdict

Sur la carte 30 : « Conforme · À ajuster · Ajouter à la revue » par capture, « Terminer la revue 0 » sur un bouton vert, « Envoyer le lot » dans le Diff, « REVUE EN ATTENTE » au rail, puis « Validé · Corriger ». Le pied collé cache à moitié le champ de commentaire.

À faire : Un seul mot (« la revue ») et un seul envoi : la barre de verdict annonce « 3 commentaires partiront avec ce verdict ». « Terminer la revue » reste neutre tant que rien n'est noté. Marge basse du champ égale au pied collé, pas de barre de progression pour une seule capture.

*Moyen · effort M · Densité* · `core/console/layers/card/app/components/card/ReviewBar.vue`, `core/console/layers/card/app/components/card/ReviewFinish.vue:2`

**45. Revue des captures encore ouverte sur une carte déjà validée** — /cards/[n]?vue=demo, vue Avant / Après d'une carte livrée

Sur la carte 5, livrée et validée, la revue offre encore « Conforme / À ajuster / Ajouter à la revue » et « 3 sans avis », sans rien dire du verdict « Validé ». « 1 / 4 » (images) et « 1/3 » (configurations) comptent deux choses sans libellé.

À faire : Quand la version a un verdict, écrire en tête « v2 · Validée par Inès Haddad le 08/12 ». Une fois la carte livrée, passer la revue en lecture seule, sans boutons d'avis. Nommer les compteurs : « capture 1 sur 4 », « config 1 sur 3 ».

*Moyen · effort M · États et erreurs* · `core/console/layers/card/app/components/card/Captures.vue:11`, `core/console/layers/card/app/components/card/Captures.vue:21`

**46. Une carte livrée se dit encore en cours et en attente** — /cards/[n], rail d'une carte livrée

Sur la carte 5, livrée : « EN COURS · delivered il y a 3 j », « CONVERSATIONS · 1 attend », « À TOI » avec « attend ta réponse » et des pièces « nouvelle », et « Relever le handler » proposé. Le Directeur croit qu'on l'attend sur une carte finie.

À faire : Pour un état terminal (aucune transition n'en sort) : pli titré « Livrée le 11/12 », pas de drapeau « 1 attend », « À toi » replié en « Non lu · 5 » sans pastille d'action, « Relever le handler » rangé sous un menu « Rouvrir… ».

*Moyen · effort M · À qui* · `core/console/layers/card/app/components/card/Rail.vue:38-39`, `core/console/layers/card/app/components/card/RailSummary.vue:17`

**47. Carte mère dite « À l'arrêt », sous-carte sans lien visible** — /cards/[n], carte mère (16) et sous-carte (21)

La carte 16 dit « À l'arrêt depuis 6 j » et « En attente du Go » alors que le Go est donné et que son handler suit les sous-cartes. Le découpage répète « En cours · en cours ». Sur la sous-carte 21, ni l'en-tête ni le fil d'Ariane ne nomment la mère.

À faire : Carte avec sous-cartes ouvertes et handler au repos : « Suit ses sous-cartes · 0/3 finies · 1 attend un Directeur ». Une seule mention par ligne du découpage. Ajouter « Sous-carte de n° 16 » (lien) dans la méta de l'en-tête et la mère dans le fil d'Ariane.

*Moyen · effort M · États et erreurs* · `core/console/layers/card/app/components/card/RailSummary.vue:15-17`, `core/console/i18n/locales/fr.json:315`

**48. Compte rendu de délégation : id émis, statut brut, commande CLI** — /cards/[n], vue Échange et rail Conversations

La bulle « Vivaldi » dit « La délégation menu-accessible-focus-et-evitement (sh4b0a) a fini son run 1 : done. … `debussy session show --name …` ». Le run s'étiquette « run 4 6 s 3 tours $0.00 sonnet $0.00 0.0.0+untagged ». Un id émis, un statut anglais et une commande arrivent devant le Directeur.

À faire : Le message du core reste tel quel (ADR 0017 A12). La console le reconnaît par un champ structuré du MessageView et le dessine en compte rendu : « Vivaldi a fini · terminée », un <SessionLink> à la place de la commande, le reste replié. Run : « run 4 · 6 s · 3 tours · 0,00 $US » (format de I19).

*Moyen · effort M · Mots* · `core/domain/debussy/agent/model.py:373-376`, `core/domain/debussy/session/model.py:747-750`

**49. Onglets d'artefact coupés sans signe de défilement** — /cards/[n]/artifacts/[type]/[n], barre des artefacts

À 1440 px, la barre n'a que 469 px pour 645 px d'onglets : « Avant / Après » devient « Ava », « Diff » et « La PR » disparaissent, sans flèche ni ombre. À côté, « 2 / 6 » reste le même en version 1 et en version 2, et se lit comme un numéro de version.

À faire : Passer l'auteur et l'heure sur une seconde ligne ou dans le rail, pour laisser la ligne aux onglets. Ajouter un fondu et des flèches quand la bande déborde. Écrire « Artefact 2 sur 6 », ou retirer le compteur : les flèches ‹ › suffisent.

*Moyen · effort M · Lisibilité* · `core/console/layers/card/app/components/card/ArtifactBar.vue:20`, `core/console/layers/card/app/components/card/ArtifactBar.vue:28`

**50. Carte de design : l'onglet Diff affiche des refs git** — /cards/[n]?vue=diff, carte du board Design

La carte 9 (type « Écrans », sans code) a un onglet « Diff » : « 0 fichier », « origin/main ← card-9 », « Tête card-9 introuvable · Cherchée dans : refs/heads/card-9… » et « Envoyer le lot ». Le board ne déclare aucun dépôt : une designer lit une erreur git sans objet.

À faire : N'ajouter l'onglet Diff que si le board lit un dépôt ou qu'une branche a été vue. Sinon, une ligne neutre « Cette carte ne touche pas de code », sans aucune ref.

*Moyen · effort M · Mots* · `core/console/layers/card/app/utils/cardCourse.ts:63`, `core/domain/debussy/card/service.py:1246-1256`

**51. « Aucun run n'a encore coûté » pendant la lecture du coût** — /cards/[n]?vue=metrics, vue Métriques

Pendant le chargement, la section Coût dit « Aucun run n'a encore coûté. » alors que le rail affiche déjà « Coût $8.98 ». La même phrase s'afficherait si la lecture échouait. Une fois la page lue, les chiffres sont justes.

À faire : N'écrire « Aucun run n'a encore coûté » que si le coût est lu et vaut 0. Tant qu'il n'est pas lu, afficher card.metrics.reading, comme la section Temps.

*Léger · effort S · États et erreurs* · `core/console/layers/card/app/components/card/Figures.vue:35-39`, `core/console/layers/card/app/components/card/Figures.vue:44-49`

**52. Vue Contrat vide, sans message** — /cards/[n]?vue=contract, vue Contrat

Sur la carte 5, la vue montre « Contrat · Ce que le cadrage promet : un critère par ligne, et les preuves qu'il annonce. » puis une page vide. Rien ne dit que le cadrage ne déclare aucun critère. L'absence d'entrée au Parcours est voulue.

À faire : Dans ContractRegion, un BaseEmpty quand la carte n'a pas de contrat : « Le cadrage de cette carte ne déclare pas de critères ». Ou bien refuser la vue sans contrat et revenir à la vue par défaut avec un avis.

*Léger · effort S · États et erreurs* · `core/console/layers/card/app/components/card/ContractRegion.vue:2-9`, `core/console/layers/card/app/utils/cards.ts:137`

**53. La palette Ctrl+K ignore les vues de la carte ouverte** — Palette Ctrl+K sur /cards/[n]

Sur la carte 5, « Cette page » propose artefact précédent et suivant, carte de la colonne, prochain « À toi » et Geler, mais rien pour aller au Diff, à Avant / Après, à La PR, au Journal ou à la Chronologie.

À faire : Ajouter à CARD_COMMANDS une commande par vue fixe (Diff, Journal, Chronologie, Métriques, Échange), sans touche par défaut (ADR 0031), et une ligne « Aller à l'artefact… » qui ouvre la liste des artefacts.

*Léger · effort S · Divers* · `core/console/layers/card/app/utils/cardCommands.ts:27-50`

**54. Tableau de la remise rogné sans indice de défilement** — /cards/[n], La remise en mode Formaté

Sur la carte 31, la prose tient dans 540 px avec 500 px vides à droite. Le tableau « Écrans couverts » est coupé (« Vous n'avez pas encore passé de command ») et la colonne « Action principale » n'apparaît pas, sans signe qu'on peut défiler.

À faire : Laisser .md__table dépasser la mesure de la prose jusqu'au bord du cadre (width:max-content, max-width du cadre), et marquer un débordement restant par un dégradé de bord (mask-image).

*Léger · effort S · Lisibilité* · `core/console/app/assets/css/components/base.css:185-186`, `core/console/app/assets/css/components/card-artifact.css:160`

**55. Chronologie : étiquettes de barres collées, dates coupées** — /cards/[n]?vue=timeline, vue Chronologie et colonne Parcours

« Par phase » lit « $0.67 · 7 %$0.01 · 0 %$6.43 · 72 %… » d'un seul tenant, et « Sonnet » est répété sur les bornes de l'axe. Au Parcours, « Le cadrage v2 · 28/11 1: » est coupé par la pastille « tranchée ».

À faire : Dans BaseBars, n'écrire la valeur d'une barre qu'au-delà de 5 % (sinon en title). Masquer les bornes de l'axe quand il n'y a qu'une ligne. Au Parcours, « tranchée » en icône (i-lucide-gavel avec title) pour garder la date entière.

*Léger · effort S · Lisibilité* · `core/console/layers/card/app/components/card/CostSplit.vue:24-28`, `core/console/app/components/base/Bars.vue:13-18`

**56. Pages d'artefact sans issue : lien et version absente** — /cards/[n]/artifacts/pr/[n] et /cards/[n]/artifacts/framing/9

/cards/5/artifacts/pr/1, atteinte par la flèche ›, dit seulement « Un lien n'a pas de page : il s'ouvre depuis l'onglet de la carte. ». /cards/5/artifacts/framing/9 dit « Cette version n'existe pas. » sans lien vers la dernière.

À faire : Pour un lien, montrer le lien lui-même (titre, URL, « Ouvrir la PR ») et « Ouvrir l'onglet de la carte ». Pour une version absente, ajouter « Voir la dernière version (v2) ».

*Léger · effort S · États et erreurs* · `core/console/layers/card/app/components/card/ArtifactPage.vue:60`, `core/console/layers/card/app/components/card/ArtifactPage.vue:61`

**57. Carte à l'arrêt : pas de « Relancer », geste au ras du bouton** — /cards/[n], rail d'une carte à l'arrêt (24, 39)

Le rail dit « À l'arrêt depuis 2 j · Son handler doit déposer « Avant / Après » » sans la cause. Son seul geste, « Relever le handler », est tout en bas, sous le bouton « + ». Le board offre « Relancer » pour la même carte. Le compositeur « Où en est la carte ? » reste au centre.

À faire : Ajouter relaunch à l'API de la couche card (même route que le board) et, dans le pli « En cours », un bouton « Relancer » pour une carte à l'arrêt ou en échec, « Relever le handler » en lien dessous. Résumé avec la cause : « son dernier run a fini sans déposer « Avant / Après » ».

*Léger · effort M · États et erreurs* · `core/console/layers/board/app/composables/useBoardsApi.ts:112-113`, `core/console/layers/board/app/composables/useBoard.ts:86-87`

**58. Fil d'Ariane « Observabilité › Cartes » pendant le chargement** — /cards/[n]?vue=*, fil d'Ariane de la page de la carte

Pendant 1,5 s, le fil d'Ariane lit « Observabilité › Cartes › 5 », puis « Boutique › Mode sombre de la boutique › Avant / Après ». Le serveur dessine le fil générique : on croit un instant être sur un autre écran.

À faire : La carte est déjà dans le payload : composer le fil côté serveur, en retirant pour ce cas la garde import.meta.server de useCrumbs. À défaut, un fil neutre dans la meta de la page : « Carte n° 5 ».

*Léger · effort M · Divers* · `core/console/layers/card/app/pages/cards/[id]/index.vue:6`, `core/console/app/composables/useShell.ts:186-195`

**59. Sur téléphone, artefact en colonne étroite et consigne « Survolez »** — /cards/[n]/artifacts/[type]/[n], pleine page d'un artefact sur téléphone

À 390x844, l'en-tête collant prend 230 px. Le cadrage tient dans 190 px, 3 ou 4 mots par ligne, avec des marges inégales (28 et 52 px). La consigne reste « Survolez une puce : ✓ ✗ 💬 » sur un écran tactile.

À faire : Sous 640 px : marge du cadre à 12 px, texte en pleine largeur, en-tête repliable au défilement. Sous (hover: none), une consigne tactile : « Touchez une ligne pour la commenter ».

*Léger · effort M · Téléphone* · `core/console/app/assets/css/components/card-artifact.css:160`, `core/console/app/assets/css/components/card-artifact.css:203`

## 7. Agents et Bibliothèque

*/agents, /agents/[id], /library/**

Les écrans Agents et Bibliothèque montrent des chiffres sans dire ce qu'ils comptent, et mettent en alerte l'état normal d'un agent. Ils affichent aussi des ids, des clés de fichier et des gestes git là où le domaine a des mots (poste, brouillon, publier). S'y ajoutent deux bugs nets : des portraits cassés et un skill inconnu qui reste en chargement sans fin. La correction : nommer chaque chiffre et sa période, réserver l'alerte à ce qui demande un geste, parler avec les mots du glossaire.

À garder :

- Rail Réglages d'un agent : contrôles segmentés Harnais, Modèle et Effort, avec la provenance de la valeur (« fixé pour l'agent », « sonnet · défaut de l'instance ») et la portée du changement (« Vaut pour ses prochaines sessions. »).
- Fiche d'un skill (/library/skills/manage-agent) : le SKILL.md bien rendu, avec la source, la version et la liste des agents qui l'ont, sur une seule page.
- Un connecteur inconnu (/library/connectors/<name>) répond par une phrase précise : « ni défini, ni nommé par un agent, ni vu dans les runs ». C'est le modèle à suivre pour un skill inconnu.

**60. « Sur aucun lieu » en alerte sur les agents les plus actifs** — /agents — Agents (tableau par lieu)

« Sur aucun lieu » s'affiche en ambre sous Vivaldi (71,25 $), Chopin et Farrenc, sans infobulle, et l'en-tête compte « 7 sur aucun lieu ». Ces agents reçoivent des délégations, ce qui n'a rien d'anormal. En anglais, on lit « On no place ». Le mot du domaine est « poste », pas « lieu ».

À faire : Reprendre le libellé du rail, « Sans poste : reçoit des délégations » (EN « No post: receives delegations »), en ton neutre. Garder l'ambre et le compte d'en-tête pour le seul agent sans poste ni mission : « 3 sans poste ni mission ».

*Moyen · effort S · Mots* · `core/console/layers/agent/app/utils/roster.ts:50`, `core/console/layers/agent/app/components/agent/Roster.vue:53`

**61. Skills absents : bordure rouge sans conséquence, invisibles ailleurs** — /agents/[id]?view=skills — onglet Skills d'un agent, et son rail

Trois tuiles rouges disent « plus au catalogue », avec une corbeille sans libellé, mais rien ne dit la conséquence. L'onglet compte « Skills · 3 » comme si les trois étaient présents. Le rail dit « tdd (absent) ». /agents ne signale rien.

À faire : Un seul libellé, sur la tuile et dans le rail : « absent du catalogue : ses sessions ne l'ont pas ». La corbeille porte le libellé « Retirer ». L'onglet affiche « Skills · 0 · 3 absents » à partir de skills_missing. Sur /agents, un drapeau « 3 skills absents » calculé dans roster.ts.

*Moyen · effort S · États et erreurs* · `core/console/layers/agent/app/components/agent/Skills.vue:56`, `core/console/layers/agent/app/components/agent/Skills.vue:79`

**62. « Écrit » et « Réessayer le commit » sans aucune modification** — /agents/[id]?view=instructions — onglet Instructions d'un agent

Sans rien modifier, l'onglet affiche « Écrit » et un bouton « Réessayer le commit », sans raison. Le bouton est un vestige du commit de l'Instance Steward : il réécrit le même texte et ne commite rien. Le Directeur croit à un échec.

À faire : Supprimer « Réessayer le commit » et la branche retry. Brouillon en place : n'afficher aucun état. Fichier modifié mais pas encore publié : « Dans le brouillon, pas encore publié », en ton neutre, avec un lien vers l'indicateur de brouillon. Fichier publié : « Publié · <hash> ».

*Moyen · effort S · États et erreurs* · `core/console/layers/agent/app/components/agent/Instructions.vue:46-53`, `core/console/layers/agent/app/composables/useAgentInstructions.ts:60-67`

**63. Un agent sans persona est titré par son id émis** — /agents/[id] — page d'un agent

Sur /agents/whexj9, le titre est « whexj9 », le fil d'Ariane « Agents > Whexj9 », l'onglet du navigateur « (7) whexj9 · … », et l'avatar affiche « W ». La liste et les sessions disent pourtant « board-steward ». C'est un écart à l'ADR 0076.

À faire : Dans [id].vue, remplacer partout `agent.name || agent.id` par `agent.shown` : titre, useHead, fil d'Ariane, initiale de l'avatar, BaseTalkButton, panneaux SessionTalk. L'id ne reste que dans BaseCopyId.

*Moyen · effort S · Noms* · `core/console/layers/agent/app/pages/agents/[id].vue:58`, `core/console/layers/agent/app/pages/agents/[id].vue:69-73`

**64. Les portraits des personas sont des images cassées** — /library/personas — Bibliothèque › Personas

Bach, Chopin, Clara Schumann, Farrenc et Vivaldi s'affichent avec une icône d'image cassée. La console demande avatars/musiciens/bach.png (404), alors que la Bibliothèque range les avatars à plat. Il n'y a aucun repli sur l'initiale.

À faire : La vue PersonaView donne le nom d'avatar déjà aplati (identity.flat), sans réécrire la règle dans la console. Dans LibraryPersonas, un @error retombe sur l'initiale, et chaque image porte un alt au nom du persona.

*Moyen · effort S · États et erreurs* · `core/console/layers/agent/app/utils/library.ts:64-67`, `core/console/layers/agent/app/components/agent/LibraryPersonas.vue:17`

**65. Skill inconnu : « Lecture du skill… » sans fin** — /library/skills/[name] — fiche d'un skill

/library/skills/nope reçoit un 404 du gateway, mais la page affiche « Lecture du skill… » indéfiniment. Un connecteur inconnu, lui, reçoit une phrase claire.

À faire : Lire l'erreur de useAgentSkill. Sur un 404, afficher « Aucun skill « nope » dans la bibliothèque. » avec un lien « Tous les skills », sur le modèle des connecteurs.

*Moyen · effort S · États et erreurs* · `core/console/layers/agent/app/composables/useSkill.ts:9-21`, `core/console/layers/agent/app/pages/library/skills/[name].vue:41-44`

**66. Coûts d'agent sans période, deux totaux différents pour Bach** — /agents, /agents/[id]?view=costs — Agents et onglet Coûts

La colonne « COÛT CUMULÉ » ne dit pas sa période. Le sous-total de « Sans département » est caché sous le bouton « + ». Bach affiche « 68,04 $ » en tête et « 154,97 $ » dans Coûts : coût propre sur tout l'historique d'un côté, propre et délégué sur 30 jours de l'autre. Aucun ne le dit.

À faire : En-tête de l'agent : « {n} missions · {cost} en propre · tout l'historique ». Onglet Coûts : « {total} dont {delegated} délégués · 30 j ». Colonne « Coût propre (tout l'historique) », sous-total dans la colonne coût, ligne « Toute l'équipe », marge basse sous le tableau. Le sélecteur de période attend l'ADR 0091.

*Moyen · effort M · À qui* · `core/console/layers/agent/app/components/agent/Roster.vue:46`, `core/console/layers/agent/app/components/agent/Roster.vue:60`

**67. Page d'agent : onglets coupés, Missions et Délégations en double** — /agents/[id] — page d'un agent (barre d'onglets, Missions, Délégations)

À 1440 px, la barre d'onglets s'arrête sur « Co », et « Instructions » n'apparaît qu'après défilement. Le tableau des missions coupe la colonne session : statut et coût sont hors champ. Pour Vivaldi, « Missions · 59 » et « Délégations · 59 » montrent les mêmes lignes.

À faire : Garder Missions, Délégations, Coûts et Instructions dans la barre, et passer Versions, Skills, Connecteurs et Documents dans « Plus ▾ ». Masquer Délégations quand l'agent ne délègue rien, ou n'y montrer que la synthèse avec un renvoi à Missions. Statut en pastille sur la ligne du titre, coût avant la session.

*Moyen · effort M · Densité* · `core/console/layers/agent/app/pages/agents/[id].vue:62-68`, `core/console/layers/agent/app/pages/agents/[id].vue:81`

**68. Connecteurs du compte jamais nommés, état par défaut en alerte** — /agents/[id]?view=connectors, /library/connectors — onglet Connecteurs et Bibliothèque › Connecteurs

Sur chaque agent sans clé, un encart ambre dit « Pas de clé mcp : reçoit les 2 connecteurs du compte », puis « 2 jamais appelés, masqués », sans moyen de les voir. La Bibliothèque affiche « Connecteurs 0 ». Personne ne sait quels sont ces deux connecteurs, et l'état normal ressemble à une panne.

À faire : « 2 jamais appelés, masqués » devient un bouton « Afficher les 2 » qui liste leurs noms (la vue doit les donner). Dans la Bibliothèque, une section « Du compte (2) » et l'onglet « Connecteurs · 0 définis · 2 du compte ». Encart noKey en tone="info", l'ambre réservé aux échecs et aux fuites.

*Moyen · effort M · À qui* · `core/console/layers/agent/app/components/agent/Connectors.vue:57`, `core/console/layers/agent/app/components/agent/Connectors.vue:63`

**69. « Données » se lit « data », « 1 agents »** — /agents/[id]?view=delegations — onglet Délégations d'un agent

L'onglet affiche « ↗ 0 · ↙ 59 · 1 agents », une colonne « ↗ DONNÉES » et une section « ↗ Données · 0 ». Seul, « Données » se lit comme « data ». Le pluriel est figé.

À faire : « Confiées · {n} », « Confiées à {name} · {n} », colonne « ↗ CONFIÉES ». Clé summary.agents au pluriel vue-i18n, « {n} agent | {n} agents », et de même « {n} mission | {n} missions », en FR et en EN. La liste en double relève de l'item des onglets.

*Léger · effort S · Langue* · `core/console/layers/agent/app/components/agent/DelegationSummary.vue:32`, `core/console/layers/agent/i18n/locales/fr.json:160`

**70. Des phrases ont pour sujet les clés des fichiers** — /agents/[id]?view=documents|connectors, /library/connectors — onglets Documents et Connecteurs, Bibliothèque

On lit « Cet agent ne garde aucun document : {owns} dans son fichier le dit. », « Pas de clé mcp : … » et « Aucun serveur défini. mcp.toml se modifie à la main ou par l'Instance Steward. ». La clé de fichier passe avant l'état qu'elle décrit.

À faire : « Cet agent ne garde aucun document. », « Il reçoit tous les connecteurs du compte : rien n'est restreint. », « Aucun serveur défini. Demandez-en un à l'Instance Steward. », avec un lien vers sa page. La clé (`owns`, `mcp`, `mcp.toml`) passe en sous-texte, dans un <code>. FR et EN.

*Léger · effort S · Mots* · `core/console/layers/agent/i18n/locales/fr.json:196`, `core/console/layers/agent/i18n/locales/fr.json:605`

**71. « à committer » demande un geste git au Directeur** — /library/sources, /agents/[id]?view=skills, /library/skills/[name] — Sources, onglet Skills, fiche d'un skill

On lit « inscrits à leur version dans library.toml (à committer) », « le fichier de l'agent est écrit, à committer » et « Cocher écrit skills = […] dans le fichier de l'agent (à committer) ». Or le Directeur ne commite pas : Debussy écrit dans le brouillon, et le Directeur publie.

À faire : Remplacer « (à committer) » par « écrit dans le brouillon, à publier » (EN « written to the draft, to publish »), avec un lien vers l'indicateur de brouillon de l'en-tête. Après une case cochée, une confirmation brève : « Écrit dans le brouillon · Annuler ».

*Léger · effort S · Mots* · `core/console/layers/agent/i18n/locales/fr.json:410`, `core/console/layers/agent/i18n/locales/fr.json:452`

**72. Avatars nommés par leur fichier, tronqués** — /library/avatars — Bibliothèque › Avatars

Les tuiles affichent « berthe-mori… », « marie-bashk… », « documentali… » : le nom de fichier sans extension, coupé sur une ligne. Le nom complet n'apparaît que dans l'infobulle.

À faire : avatarLabel produit un nom lisible (tirets remplacés par des espaces, majuscules : « Berthe Morisot »), et la tuile passe sur deux lignes.

*Léger · effort S · Lisibilité* · `core/console/layers/agent/app/utils/library.ts:47`, `core/console/layers/agent/app/components/agent/LibraryAvatarTile.vue:14`

**73. « Identifiant · » suivi d'une icône seule se lit comme vide** — /agents/[id] — rail Persona d'un agent

Le rail affiche « Identifiant · » puis une petite icône de copie, sans texte : on croit à une valeur manquante. La même copie figure déjà dans l'en-tête de la page. Ne pas montrer l'id est voulu (ADR 0076), mais pas cette présentation.

À faire : Retirer la ligne du rail, puisque l'en-tête porte déjà la copie. Sinon, ajouter à BaseCopyId une prop `labelled` qui affiche « Copier l'identifiant » (EN « Copy the id ») à côté de l'icône.

*Léger · effort S · Noms* · `core/console/layers/agent/app/components/agent/Rail.vue:85`, `core/console/app/components/base/CopyId.vue:10-12`

**74. L'état vide renvoie à un bouton « Vérifier » absent** — /library/updates — Bibliothèque › Mises à jour

L'onglet dit « Tout est à jour. « Vérifier » relit les sources. », mais n'a pas de bouton « Vérifier » : celui-ci n'existe que sur /library/sources.

À faire : Placer le bouton « Vérifier » (clé agent.libraryPage.check) dans updates.vue, à côté de l'état vide, avec la date de la dernière lecture si la vue la donne. LibraryUpdates reste un présentateur et émet « check ».

*Léger · effort S · États et erreurs* · `core/console/layers/agent/app/components/agent/LibraryUpdates.vue:60`, `core/console/layers/agent/app/pages/library/sources.vue:36`

**75. Skills : trois comptes discordants, pastilles « S » et « ? » muettes** — /library/skills, /library/skills/[name] — Bibliothèque › Skills et fiche d'un skill

Sur un même écran : onglet « Skills 11 », en-tête « 9 skill(s) de l'instance ou tirés », groupe « 0 skill », et une source « jcbianic/debussy-templates (99) » sans dire ce qu'elle compte. Les pastilles de 12 px « S » ou « ? » n'ont pas de libellé. « Faire sien » ne dit pas qu'il copie le skill.

À faire : Un seul compte dans l'en-tête : « 11 skills · 9 en service · 2 à tirer ». Sélecteur de source sans nombre, ou « 99 éléments ». Pastille remplacée par « 1 agent » en texte. « Faire sien » devient « Copier dans l'instance pour le modifier ».

*Léger · effort S · À qui* · `core/console/layers/agent/app/pages/library/skills/index.vue:24`, `core/console/layers/agent/app/utils/agentSkills.ts:125`

**76. « À tirer » sur des modèles que l'instance fait déjà tourner** — /library/agents — Bibliothèque › Agents

On lit « board-steward · À tirer · Voir et tirer » et « card-handler · À tirer », alors que Bach (card-handler, 48 missions) et board-steward (4 postes) tournent déjà. La Bibliothèque ne relie jamais un agent existant à son modèle. La partie palettes n'est pas reproduite.

À faire : Quand un agent de l'instance porte déjà ce mot : pastille « Déjà dans l'instance : Bach », avec un lien vers sa fiche par son nom, et « Comparer » à la place de « Voir et tirer » (ou un bouton désactivé qui donne la raison).

*Léger · effort M · États et erreurs* · `core/domain/debussy/agent/templates.py:263-275`, `core/console/layers/agent/app/components/agent/LibraryAgents.vue:21-26`

**77. Postes composés en français par le core, même en anglais** — /agents — Agents (tableau par lieu)

Les cellules disent « Handler des cartes « work » », « Handler des cartes « M » » et « Stage Steward de l'état « Atterrissage » ». La phrase est figée en français par le domaine et le reste quand la console est en anglais. Les libellés bruts « work » et « M » viennent des boards.

À faire : La vue donne le genre du poste et le libellé, la console compose la phrase : FR « Prend les cartes « {label} » », EN « Handles “{label}” cards » ; FR « Garde l'état « {label} » », EN « Keeps the “{label}” state ». Cellule sur deux lignes au plus.

*Léger · effort M · Langue* · `core/domain/debussy/cycle/judge.py:168-170`, `core/domain/debussy/board/definition.py:172`

## 8. Observabilité

*/observability/**

Les données d'Observabilité sont justes, mais elles s'affichent dans les mots et les clés du moteur : ids émis, « card-46 », « pour Bach » écrit en dur, valeurs brutes. La colonne Activité, elle, tait ce qui attend le Directeur. La correction : résoudre chaque propriétaire en une carte lisible et toujours montrer l'activité. Il faut aussi dater ce qui est passé et dire ce que compte chaque nombre.

À garder :

- Les pastilles « running / failed / done » du rail Sessions filtrent la liste (?status=failed) : un vrai raccourci d'exploitation.
- File : le détail d'un job (commande, dossier, pic mémoire, attente, durée, sortie cherchable et copiable) et des états vides courts et justes (« Rien ne tourne. », « Rien n'attend. »).
- Machine : jauges avec unités et contexte (« 1,1 Gio / 15,7 Gio », « charge 2,51 / 4 cœurs », « 58,6 Gio libres ») et heure du relevé dans le fuseau du lecteur.
- Page d'une session : contexte, coût, runs, tours, permissions et résultat réunis, de quoi diagnostiquer une fois les clés brutes remplacées. Tableau Cartes compact, avec ses filtres et des états vides explicites (« Aucune carte gelée. »).

**78. File : aucune heure, réglages affichés en valeurs brutes** — /observability/queue (et ?job=N, rail Réglages), Observabilité › File

« TERMINÉS RÉCEMMENT 20 » ne donne aucune heure. Le détail d'un job donne l'attente et l'exécution, mais pas quand. Le rail affiche « 3.9267578 » Gio et « À bad / Dès warn ». Chaque ligne dit « terminé, code 0 ». Les liens de POUR ne se distinguent pas du texte.

À faire : Ajouter une colonne « Terminé » à l'heure du lecteur (useFormat) et les heures de dépôt, de début et de fin dans le détail. Écrire « 3,93 Gio (par défaut : ¼ de la mémoire) », « Quand la machine sature » / « Dès qu'elle est chargée », « réussi » / « échoué (code 2) ». Souligner au survol les liens de POUR.

*Moyen · effort S · Mots* · `core/console/layers/queue/app/components/queue/History.vue:2-12`, `core/console/layers/queue/app/components/queue/Rail.vue:20`

**79. Le badge « hors plage » cache l'activité des cartes** — /observability/cards et /boards/[id]/cards, Observabilité › Cartes

Pour les cartes 42, 40 et 39, Activité n'affiche que « ⚠ 1 hors plage ». Rien ne dit que la 40 attend la validation du Directeur ni que la 39 est à l'arrêt. Les cartes d'une découpe (16, 21, 27, 28) affichent « — ». Le filtre « Actives » inclut les cartes livrées et fermées.

À faire : Toujours afficher l'activité (« Verdict attendu », « À l'arrêt ») et mettre la mesure hors plage dans un second badge, nommé comme sur la tuile (« Délai hors plage », I40). Dans Cards._activities, lire les cartes par _every_placed (découpes comprises), avec un test de la brique. Renommer « Actives » en « Non archivées ».

*Moyen · effort M · À qui* · `core/domain/debussy/card/service.py:2270-2283`, `core/domain/debussy/card/reading.py:135-142`

**80. Tableau des sessions trop large : coût et début hors écran** — /observability/sessions, Observabilité › Sessions

À 1440 px avec le rail ouvert, COÛT est coupée (« $0 », « C… ») et DÉMARRÉE n'apparaît qu'en faisant défiler. DOSSIER montre « /home/user/debussy-sim/runtime/car… », coupé avant le numéro de carte. FIL vaut « — » partout. La recherche annonce « Nom, ID, owner, rôle, fil, dossier… ».

À faire : Remplacer DOSSIER par « Pour », dessiné par ownerShown (« #48 Click & collect… » en lien), avec le chemin en title. Masquer FIL quand aucune ligne n'en a. Placer COÛT et DÉMARRÉE avant. Placeholder : « Nom, agent, carte, fil… » / « Name, agent, card, thread… ».

*Moyen · effort M · Lisibilité* · `core/console/layers/session/app/components/session/Table.vue:12-16`, `core/console/layers/session/app/components/session/Table.vue:39-40`

**81. Missions : « card-46 » pour une délégation, titre répété trois fois** — /observability/assignments et /agents/[id] (Missions, Délégations), Observabilité › Missions

Dans le même tableau, POUR dit « #48 Click & collect… » pour un handler mais « card-46 » ou « card-14 » pour une délégation. Le titre de la carte revient trois fois par ligne (sous-titre, POUR, SESSION). On lit « Stage Steward de l'état landing du board Boutique ». SESSION est coupée et COÛT hors écran.

À faire : Donner à une délégation l'owner_name de la carte de sa mission mère et ajouter un cas assignment à ownerShown (« pour #46 Limiter le débit… », en lien). Retirer la colonne SESSION et placer le coût à côté de l'état. Titres de poste composés par les clés de I85 (« Garde l'état « Atterrissage » · Boutique »).

*Moyen · effort M · Noms* · `core/console/app/utils/owner.ts:19`, `core/console/layers/agent/app/components/agent/Table.vue:17-39`

**82. Des dizaines de sessions s'appellent « Clara Schumann · pour Bach »** — /observability/sessions et /observability/assignments, Observabilité › Sessions et Missions

Des dizaines de lignes s'intitulent « Clara Schumann · pour Bach » ou « Vivaldi · pour Bach », sans carte ni mission : impossible de les distinguer. En anglais, la session reste « Vivaldi · pour Bach », car le mot est écrit en dur dans le domaine.

À faire : Nommer une délégation par son travail : « Vivaldi · #34 CI : passer de 14 à 8 minutes », avec le titre de carte remonté par la mission mère. La vue porte un champ for_name, et la console écrit « pour {name} » / « for {name} » depuis le catalogue session.

*Moyen · effort M · Noms* · `core/domain/debussy/agent/service.py:1725-1729`, `core/domain/debussy/agent/model.py:66`

**83. Clés internes et logins dans l'en-tête et l'aperçu d'une session** — /observability/sessions (aperçu du rail) et /observability/sessions/[key], page Session

L'en-tête affiche « owner assignment:113 · requested by ines · Bach · thread — ». L'aperçu affiche « Role dny773 », un id émis, contre l'ADR 0076. Le rail affiche « 26.4k / 200.0k » et « bypassPermissions », les runs « 0.0.0+untagged ». On ne sait pas pour quelle carte la session travaille.

À faire : Dans Meta et Peek, dessiner le propriétaire par ownerShown (« Mission de Bach sur #41… », en lien) et le demandeur par son nom (« Inès Haddad »). « Role » devient « Agent », avec son nom et l'id dans BaseCopyId. Écrire « 26 400 / 200 000 tokens » et « toutes permissions » ; valeur brute et version en title.

*Moyen · effort M · Noms* · `core/console/layers/session/app/components/session/Meta.vue:16-17`, `core/console/layers/session/app/components/session/Peek.vue:14-20`

**84. Session en échec : erreur brute cachée sous le composeur** — /observability/sessions/[key] (session failed), page Session

À l'ouverture d'une session « failed », la dernière bulle « API Error: 529 overloaded_error » est cachée sous le composeur : il faut faire défiler. Le résultat n'apparaît, brut, qu'en bas du rail. On lit « DURATION 46 h 50 » pour trois runs qui totalisent 10 min. Rien ne dit quoi faire.

À faire : Faire tenir le fil et le composeur dans la fenêtre (test e2e : dernière bulle visible à 1440x900). Pour une session failed, poser sous l'en-tête un BaseNotice tone="bad" : résultat du dernier run, heure locale, « Un message relance un run ». Renommer Durée en « Ouverte depuis » et ajouter « Temps de run ».

*Moyen · effort M · États et erreurs* · `core/console/layers/session/app/components/session/Chat.vue:13`, `core/console/layers/session/app/components/session/Chat.vue:28-29`

**85. Les compteurs des onglets d'Observabilité ne comptent pas pareil** — /observability (onglets et rail), Observabilité

« Sessions 7 » compte les sessions en cours, alors que la liste et le rail en montrent 135. « Cartes 47 » et « Missions 130 » sont des totaux, et Machine, Quota et File n'ont aucun compteur. Dans le rail, « siège », « travail partagé » et « Remettre la valeur de l'environnement » ne sont pas expliqués.

À faire : Une seule règle : compter ce qui demande l'attention (sessions en cours, jobs en attente, cartes bloquées), ou rien. Un title et un aria-label disent ce qui est compté (« 7 sessions en cours »). Infobulles : « siège », « la machine qui héberge l'instance » ; « valeur de l'environnement », « celle de DEBUSSY_… au démarrage ».

*Léger · effort S · À qui* · `core/console/app/layouts/default.vue:57`, `core/console/app/composables/useObservabilityCounts.ts:1-3`

**86. Graphiques Coûts et Machine : courbe trompeuse, axes sans graduation** — /observability/host (Machine) et /agents/[id]?view=costs (Coûts d'un agent)

Coûts : une ligne relie toutes les sessions et plonge à zéro pour celles à « $0.00 ». L'axe court jusqu'au « 15 déc., 00:59 », au-delà de maintenant. Machine : quatre séries en points épars, sans graduation ; seule la légende « de 0 à 100 % utilisé » donne l'échelle (les trous viennent surtout de la simulation).

À faire : Dans agentCosts, une pièce par session (des points isolés), une session en cours en point creux, et une fenêtre arrêtée à maintenant. Étiqueter 0 / 50 / 100 % sur l'axe vertical de BaseLineChart. Pour Machine, garder les trous et permettre d'isoler une série en cliquant sur sa légende.

*Léger · effort S · Lisibilité* · `core/console/layers/agent/app/utils/agentCosts.ts:38`, `core/console/layers/agent/app/utils/agentCosts.ts:46`

**87. « 0 % en délégations » contredit « Délégations · 59 »** — /agents/[id]?view=costs, onglet Coûts d'un agent

Pour Vivaldi, la tuile dit « 0 % en délégations » et l'onglet voisin « Délégations · 59 ». L'onglet additionne les délégations données et reçues. Le pourcentage ne mesure que la part du coût confiée à d'autres agents. La barre d'onglets coupée (« sions · 59 ») relève de I76.

À faire : Libellé de agent.costs.delegatedShare : « confié à d'autres agents » / « handed to other agents ». L'onglet ne compte que les délégations confiées (« Délégations · 0 »), puisque les reçues figurent déjà dans Missions (I76), avec le mot « Confiées » de I81.

*Léger · effort S · À qui* · `core/console/layers/agent/app/utils/agentCosts.ts:14`, `core/console/layers/agent/i18n/locales/fr.json:137`

## 9. Instance, compte et porte

*/instance/*, /extensions, /account, /login, /welcome*

Sur ces écrans, plusieurs messages disent le contraire de la réalité. La page Comptes annonce qu'aucune session ne peut tourner alors que sept tournent, et le lien « Instance Steward » arrive sur un titre caché. Gérer les boards repousse ses actions hors de l'écran, et la porte charge Spotify avant la connexion. Le correctif : écrire l'état réel, garder visible ce qu'on vise, et sortir de l'écran les ids et le contenu tiers.

À garder :

- Page Instance, bloc « À votre attention · 3 » : chaque point dit le problème en une phrase et propose son geste (« Nouvelle session », « Voir les agents »). C'est le modèle à suivre pour les autres écrans.
- Gérer les boards : la chaîne d'états « Cadrage → En attente du Go → … → Fermée » rend le cycle d'un board lisible d'un coup d'œil. À garder, même résumée ou passée à la ligne.
- La page Raccourcis documente la grammaire (une touche, un accord, deux touches) et donne des conseils pour le clavier AZERTY.
- La porte garde le lien demandé (/login?then=/cards/5?vue=diff), avec les bons autocomplete et une erreur en role=alert. /welcome efface le secret de la barre d'adresse et ne l'envoie jamais au serveur dans l'URL.

**88. « Aucune session ne peut tourner » alors que sept tournent** — /account (Comptes) et /observability/quota (Observabilité › Quota)

Comptes affiche « Aucun provider : aucune session ne peut tourner. » alors que sept sessions tournent. Quota affiche « jamais lu : aucune session n'a tourné » et propose quand même « Mesurer maintenant ». En réalité, sans provider ajouté, les sessions tournent sous le CLI de la machine (ADR 0020 D13). Le fil dit « Compte », le titre « Comptes ».

À faire : Écrire « Aucun provider ajouté : le quota n'est pas suivi. Les sessions tournent sous le compte du CLI de cette machine. » Sans provider, Quota affiche un avis avec un lien vers /account à la place du mode, du bouton et du graphe. seen.never devient « pas encore lu ». Le fil et la barre disent « Comptes ».

*Moyen · effort S · États et erreurs* · `core/console/layers/account/i18n/locales/fr.json:72-73`, `core/console/layers/account/app/utils/account.ts:154`

**89. Instance Steward : titre caché sous l'en-tête, quatre noms** — /instance#instance-sessions (Instance, section des sessions)

Le lien « Instance Steward » mène à une section dont le titre « SESSIONS DE L'INSTANCE » reste caché sous l'en-tête collant. On ne voit que la fin du texte d'aide. Le même agent porte quatre noms : « Instance Steward », « Sessions de l'instance », « Instance : à démarrer » et « Satie ». La pastille se lit comme si Debussy n'était pas démarré.

À faire : Donner un scroll-margin-top à #instance-sessions, ou ajouter un router.options.ts qui lit le scroll-padding-top de html (toutes les ancres en profitent). Titre de section « Satie · Instance Steward », comme la pastille de l'en-tête corrigée en I12. Liste vide : « Aucun sujet ouvert » avant l'aide.

*Moyen · effort S · Lisibilité* · `core/console/layers/instance/app/utils/instance.ts:279`, `core/console/layers/instance/app/components/instance/Sessions.vue:15-19`

**90. Gérer les boards : colonnes Barre et Actions hors écran** — /instance/boards (Gérer les boards)

À 1440 px, la colonne « Dans ma barre » est coupée (« Affiché | Masqu… »). La colonne Actions (configuration, « Supprimer le board ») est hors de l'écran, sans indice de défilement. En cause, la chaîne de huit états, qui ne passe pas à la ligne. La recherche « id ou nom » invite à taper un id que la console ne montre jamais.

À faire : Mettre `.board-states { white-space: normal }`, ou un résumé « 8 états, de Cadrage à Fermée » avec la chaîne en infobulle. Placer le menu « … » dans la cellule du nom. Placeholder : « Nom du board ». Compte : « {n} board | {n} boards · {m} de poste ».

*Moyen · effort S · Lisibilité* · `core/console/app/assets/css/components/base.css:105-108`, `core/console/app/assets/css/components/board.css:7`

**91. /welcome sans invitation garde un formulaire actif** — /welcome (invitation, lien sans secret)

La page dit « Ce lien ne porte aucune invitation : demandez-en un nouveau. ». Elle affiche pourtant « Mot de passe », « Mot de passe, encore » et « Poser le mot de passe et entrer », avec le focus dans le premier champ. Aucun lien ne mène vers /login, et rien ne dit à qui demander une invitation.

À faire : Sans secret, remplacer le formulaire par « Ce lien ne contient pas d'invitation. Demandez à un Directeur de l'instance de vous en envoyer une. », suivi d'un bouton « J'ai déjà un compte » vers /login.

*Moyen · effort S · États et erreurs* · `core/console/app/pages/welcome.vue:29-31`, `core/console/app/pages/welcome.vue:38`

**92. Journal de l'instance : des numéros de carte sans titre** — /instance (Instance, bloc Journal)

Le Journal affiche « 10 ont changé d'état » suivi de « n° 40 n° 46 n° 45… », puis « n° 33 depuis 3 j 1 h ». On n'y lit ni le titre de la carte ni son board : le titre n'apparaît que dans une infobulle native, lente à venir. Sur une page qui mêle quatre boards, un numéro seul ne dit rien.

À faire : Ajouter à JournalToday une prop `titled`, passée par Instance et Accueil. Les puces disent alors « Refonte du pied de page · 3 j 1 h », avec « n° 33 · Boutique » en petit. Remplacer le title natif par un UTooltip. Au-delà de six puces, afficher « et 8 autres » avec un lien vers le journal filtré.

*Léger · effort S · Noms* · `core/console/app/components/base/JournalToday.vue:14`, `core/console/app/components/base/JournalToday.vue:27`

**93. Configuration du board : « à surveiller » confondu avec « Watch »** — /instance/boards/[id] (configuration d'un board)

La légende « set · default · to watch » (« à surveiller ») colore en jaune la tuile Repositories, voisine de la tuile « Watch ». La raison du jaune (pas de clone) n'apparaît que dans le bandeau. La tuile Repositories affiche « — » alors que le rail dit « REPOSITORY 1 ». Restent aussi « families » et « recruits with no post ».

À faire : status.warn devient « à vérifier » / « check ». Une tuile en avertissement écrit sa raison (« product : pas cloné ici »). Sans [[repositories]], la tuile affiche « Product ». Une tuile réglée sans chiffre montre son nom. Libellés : « 13 sections · 7 réglées · 6 par défaut », « 7 membres sans poste ».

*Léger · effort S · Mots* · `core/console/layers/board/app/utils/boardSettings.ts:61`, `core/console/layers/board/i18n/locales/en.json:1135-1137`

**94. Porte : « Login », erreur brute, envoi vide muet** — /login (porte)

Le premier champ s'appelle « Login ». Un mauvais mot de passe donne « login ou mot de passe incorrect », texte du gateway en minuscule, rattaché au seul champ mot de passe. Un envoi vide déplace le focus sans aucun message. Un navigateur en anglais affiche la porte en français, sans choix de langue.

À faire : Libellé « Identifiant ». La console écrit le message à partir du code d'erreur, « Identifiant ou mot de passe incorrect. », et le relie aux deux champs. Envoi vide : « Saisissez votre identifiant. ». Lire Accept-Language tant qu'aucun cookie de langue n'existe.

*Léger · effort S · Langue* · `core/console/i18n/locales/fr.json:101`, `core/gateway/debussy_gateway/director.py:84`

**95. Raccourcis : commandes en double, ids de commande affichés** — /instance/shortcuts (Raccourcis)

« Contexte élargi », « Revenir au DAG » et « Supprimer la sélection » sont listés deux fois. « card.focus » vaut « aucun » sous Page artefact et « F » sous Page carte, mais les deux lignes partagent un seul champ : en modifier une change l'autre. Chaque ligne affiche son id (« go.boards.kvpd7v », un id émis), qui coupe les libellés.

À faire : Une ligne par id, avec ses pages (« Page carte, Page artefact »). Si la touche diffère : « F sur la page carte, prise par Plein écran sur la page artefact ». L'id passe dans un BaseCopyId, et un board se lit par son nom. « Enregistrer » prend la variante contour tant que rien n'a changé.

*Léger · effort M · Densité* · `core/console/app/utils/keys.ts:119-126`, `core/console/layers/instance/app/components/instance/ShortcutTable.vue:20`

## 10. Partout : barre, en-tête, mots

*toutes les pages*

Le shell ne dit pas de façon constante à qui s'adresse ce qu'il montre : le compte « à traiter » change d'un écran à l'autre, une carte d'un autre Directeur s'habille en « à toi », une bulle est signée du nom du lecteur, et une fuite CSS peint toute la navigation en rose d'erreur. La correction consiste à calculer « pour qui » et les libellés dans les briques, puis à montrer partout le nom plutôt que l'id ou le login.

À garder :

- Le focus clavier est visible partout (contour de 2 px), le lien « Aller au contenu » vient en premier, et les accords marchent (g b ouvre le board Boutique, / met le focus dans la recherche).
- La palette Ctrl+K regroupe « Cette page », « Aller à » et « Console », avec le raccourci de chaque commande ; taper « stripe » mène droit à la carte #30 à valider.
- Sur la page de carte, la barre latérale se replie en icônes et garde ses badges : la place va au travail.
- Les états des cartes ne passent pas par la couleur seule : chacun porte un libellé (EN RETARD, EN COURS, À L'ARRÊT) et une icône.

**96. Fuite CSS : navigation et boutons pleins écrits en rose d'erreur** — toutes les pages (barre latérale), /boards/[id] (« Nouvelle carte », « Armer une carte »), /library/sources

Tous les liens de la barre latérale munis d'une info-bulle (Accueil, Planification, Agents…) s'écrivent en rose d'erreur, sauf l'entrée active. « Nouvelle carte » est rose sur cyan, contraste d'environ 1,8:1. Toute la navigation se lit comme une alerte et l'action principale du board devient illisible.

À faire : Scoper les quatre règles d'état de PR de board.css (`.pull-row__state[data-state=…]`, `.pill[data-state=…]`), ou passer à un attribut propre (`data-pull`) que Reka n'écrit jamais. Une règle stylelint refuse tout sélecteur `[data-state]` nu ; un test vérifie qu'un lien de la barre et « Nouvelle carte » n'ont pas la couleur --sk-bad.

*Grave · effort S · Lisibilité* · `core/console/app/assets/css/components/board.css:60-64`, `core/console/app/assets/css/main.css:10-29`

**97. Bulles d'un Directeur signées du nom du lecteur** — /cards/[n] (Échange), /observability/sessions/[key] (Conversation)

Sur /cards/16, Inès voit la décision « Verdict de cadrage : Go (verte) » titrée « Inès Haddad » avec son avatar, alors que le pied dit « camille · 08/12 09:30 ». Avec plusieurs Directeurs, une décision est attribuée à qui ne l'a pas prise.

À faire : Dans senderSpeaker, comparer m.sender à la clé du lecteur : le lecteur garde sa voix à droite ; un autre Directeur est titré par m.sender_name (« Camille Renaud »), avec son initiale et une teinte « autre Directeur » ; un anonyme reste « Directeur ». Cas de test dans chat.test.ts.

*Grave · effort S · Noms* · `core/console/layers/session/app/utils/chat.ts:32-34`, `core/console/app/utils/persona.ts:40`

**98. Les cartes d'un autre Directeur s'habillent comme « à toi »** — /cards/[n] (onglets, rail, barre de décision), /boards/[id] (tuiles)

Camille ouvre /cards/30, dont le Directeur est theo : l'onglet dit « Attend ta réponse », la barre propose « Validé » en bouton plein. Sur le board, les tuiles de Nora et Inès ont la main levée, « EN RETARD » rose et « Trancher ». Cela pousse à trancher pour un autre.

À faire : La vue de Card expose `for_reader` (règle de l'ADR 0102 D4) et `director_name`. Quand il est faux : onglet « Attend la réponse de Théo Marchand », rail « attend Théo Marchand », barre de décision repliée en boutons secondaires ; tuile neutre, sans rose ni « en retard », bouton « Ouvrir » au lieu de « Trancher ».

*Grave · effort M · À qui* · `core/console/layers/card/app/utils/cardRail.ts:39-46`, `core/console/layers/card/app/components/card/Rail.vue:38-39`

**99. « Instance : à démarrer » fait croire l'instance arrêtée** — en-tête global (couronne), barre latérale, /agents, /instance

Le bouton à couronne de l'en-tête dit « Instance : à démarrer » alors que l'accueil affiche « 7/8 en cours » : il signifie seulement que l'agent de l'instance n'a pas de conversation. Ce même agent s'appelle « Satie », « Instance Steward » ou la couronne selon l'endroit.

À faire : Libellé et aria-label « Satie (Instance Steward) : pas encore de conversation » (clé instance.stewardPill.toStart), icône de conversation au lieu de la couronne. Partout, barre latérale comprise, la persona puis le rôle : « Satie · Instance Steward ».

*Moyen · effort S · États et erreurs* · `core/console/layers/instance/app/utils/instance.ts:337-343`, `core/console/layers/instance/i18n/locales/fr.json:228-231`

**100. Liens repliés et boutons à icône sans nom accessible** — barre latérale repliée (/cards/[n]), en-tête global

Barre repliée, les liens vers Agents, Bibliothèque, Observabilité ou Extensions n'ont ni texte ni aria-label ; ceux à badge se nomment « 7 7 à traiter » ou « 6 6 ». Les puces « Machine » et « Instance » n'ont pas d'info-bulle. Un lecteur d'écran ne sait pas où mène le lien.

À faire : En repli, chaque lien porte aria-label = libellé + badge (« Planification, 6 en attente ») et une info-bulle immédiate. L'aria-label de /account reprend le texte visible « Compte ». Les puces Machine, Instance et version reçoivent un title. Un contrôle e2e : tout lien de la barre repliée a un nom accessible.

*Moyen · effort S · Lisibilité* · `core/console/app/components/app/RailLink.vue:14-15`, `core/console/app/components/app/RailLink.vue:19`

**101. Textes porteurs d'état sous 11 px sur le board** — /boards/[id] (tuiles, en-têtes de colonnes), /cards/[n]

Sur /boards/m01adh, « naissance » mesure 8,4 px, « EN RETARD » 10 px, les noms d'états « CADRAGE », « EN ATTENTE DU GO » 10,5 px en capitales monospace espacées, « n° 45 », « 1 j », « $0.46 » 11 px. L'état et le retard, l'essentiel, sont les plus durs à lire.

À faire : Plancher de 12 px pour tout texte qui porte un état, un retard ou un compte ; capitales espacées réservées aux titres de section, à 12 px au moins. Une règle stylelint refuse font-size sous 11 px dans app/assets/css.

*Moyen · effort S · Lisibilité* · `core/console/app/assets/css/components/base.css:382-384`, `core/console/app/assets/css/components/base.css:444-445`

**102. « À traiter » vaut 7, 10 ou autre selon l'écran** — / (Accueil), barre latérale, /boards/[id] (rail « En attente »)

Camille lit « Accueil 7 » dans la barre, « Accueil · 10 à traiter » en titre, « 7 À toi » sur la tuile. Le titre ajoute en silence trois avis de l'instance. Sur /boards/fnmcdm, « À vous : 2 » mais le rail « EN ATTENTE 6 » compte les cartes d'autres Directeurs.

À faire : Un seul nombre « à traiter » (la main du lecteur), identique dans la barre, la tuile et le titre ; le titre ventile : « 7 à vous · 3 avis de l'instance ». Card.reads.waiting reçoit l'appelant ; le rail se scinde en « Pour vous (n) », rose et compté, et « Pour Nora Lefèvre (n) », neutre.

*Moyen · effort M · À qui* · `core/console/app/composables/useHome.ts:46-51`, `core/domain/debussy/card/reads.py:351-379`

**103. Ids bruts d'état, de type et statuts de session** — /cards/[n] (en-tête, rail Conversations), /boards/[id]/cards, /observability/sessions, /agents, /instance/boards/[id]

La pastille d'état de /cards/30 dit « validation », celle de /cards/5 « delivered » avec le type « work », le rail Conversations « lander … done », alors que le Parcours dit « Cadrage », « En attente du Go ». Une ligne du cœur écrit « Elle ouvre les gates de ongoing et build ».

À faire : La vue de carte expose `state_label` et `type_label` (labels du board, connus du cycle) ; CardState les affiche, l'id reste en title et dans BaseCopyId. Un util sessionStatusLabel(status, tongue) traduit « en cours », « terminée », « en échec », « arrêtée ». lines.py cite les labels des états.

*Moyen · effort M · Mots* · `core/console/layers/card/app/components/card/State.vue:1-10`, `core/console/layers/card/app/pages/cards/[id]/index.vue:39`

**104. Une attente de délégation dite par un id de session** — /boards/[id] (tuiles), /cards/[n] (Échange, Chronologie), /plan/features/[n], /agents/[id]

Une tuile dit « Attend le rapport de zax93m (session icones-lucide-icones) » ; en anglais, « Waiting for the rapport de sh4b0a ». Le Directeur ne sait ni qui il attend ni pour quel travail.

À faire : CycleWait porte des données ({kind: 'delegation', agent, session}) et la console compose « Attend le rapport de Vivaldi », avec un <SessionLink> titré par la mission. Le compte rendu de délégation dans l'Échange est traité en I67.

*Moyen · effort M · Noms* · `core/domain/debussy/card/journal.py:1519`, `core/domain/debussy/agent/model.py:370-376`

**105. Tutoiement et vouvoiement mêlés, parfois sur la même ligne** — / (Accueil), /boards/[id], /cards/[n], /plan, dialogues

Sur /cards/30, « À vous : 1 · suivante → » voisine avec « Attend ta réponse ». Sur l'accueil, « À toi » et « Ta réponse à board-steward… » côtoient « 2 cartes vous attendent ». Aucun registre n'est fixé ; la console paraît faite de pièces rapportées.

À faire : Fixer le vouvoiement, déjà majoritaire, dans l'ADR 0082 ou PRODUCT.md. Réécrire les clés au tutoiement des fr.json (card fr.json:120, 909, 1166…). Ajouter à lint/catalogues.test.mjs un contrôle qui refuse \b(ta|ton|tes|toi|tu|t')\b dans les fr.json.

*Moyen · effort M · Langue* · `core/console/layers/card/i18n/locales/fr.json:120`, `core/console/layers/card/i18n/locales/fr.json:909`

**106. Durées sans libellé, lues comme une heure, discordantes** — /boards/[id] (tuiles, rail), /cards/[n] (en-tête, rail), /

La tuile 45 dit « depuis 8 h », le rail « depuis 8 h 31 », qui se lit comme une heure. Sur /cards/32, l'en-tête dit « for 4 d 8 h », le rail « for 1 d », la bulle « for 1 d 1 h » : trois mesures, aucune nommée.

À faire : Une seule fonction de durée, unités toujours écrites (« 8 h 31 min »), même précision pour une même carte sur la tuile et le rail. Chaque chiffre dit ce qu'il mesure : « dans Construction depuis 4 j 8 h », « vous attend depuis 1 j 1 h », « âge 5 j ».

*Moyen · effort M · Lisibilité* · `core/console/app/utils/format.ts:101-119`, `core/console/app/utils/tile.ts:102-116`

**107. En anglais, des phrases du domaine restent en français** — /boards/[id] (tuiles), /cards/[n] (Échange, rail), /agents, /observability/sessions/[key], en anglais

En anglais : « Its handler must déposer « La démo » », « Décision, Verdict de cadrage : Go (verte). Elle ouvre les gates de ongoing et build. » et la voix « Moteur ». Le domaine compose ces phrases en français.

À faire : Le domaine expose des données, la console compose par clé : waits_on devient {verb: deposit|redeposit, label}. ENGINE_VOICE prend tk("shell.engine.name") (« Engine »). Un test de catalogue cherche des mots français (déposer, vous, pour) dans les en.json. Les postes relèvent de I85, la signature des délégations de I92.

*Moyen · effort M · Langue* · `core/domain/debussy/cycle/judge.py:54-58`, `core/console/i18n/locales/en.json:334`

**108. Sur téléphone, l'en-tête et les tableaux débordent** — en-tête global et tableaux à 390 px : /agents, /observability/sessions, /plan, /instance

À 390 px, le fil d'Ariane n'a que 17 px (« Ag » sur /agents), le bouton de palette, la puce machine, la couronne et les versions (82 px) prennent la place, l'avatar est coupé. On ne sait plus où l'on est. /observability/sessions fait 874 px : seuls STATUT et NOM, tronqué, sont visibles.

À faire : Sous 640 px, regrouper machine, instance et versions derrière un seul bouton d'état et rendre sa place au titre de la page. Les tableaux de sessions et d'agents deviennent des listes de cartes : nom, statut et coût sur deux lignes.

*Moyen · effort M · Téléphone* · `core/console/app/components/app/Header.vue:13-23`, `core/console/app/assets/css/components/topbar.css:7`

**109. Directeur affiché par son login au lieu de son nom** — /cards/[n] (en-tête, pieds de messages), /plan, /instance

L'en-tête de /cards/30 dit « Directeur theo », le pied des messages « camille · 08/12 09:30 », alors que la barre du haut affiche « Camille Renaud ». La même personne porte deux noms.

À faire : La vue de carte expose `director_name` (règle x / x_name) ; l'en-tête dit « Directeur : Théo Marchand », le pied des messages utilise sender_name. Le login ne reste qu'en title ou dans BaseCopyId.

*Léger · effort S · Noms* · `core/console/layers/card/app/pages/cards/[id]/index.vue:33`, `core/console/layers/card/i18n/locales/fr.json:268`

**110. Traduction anglaise inachevée : pluriels faux, calques du français** — /cards/[n], /agents/[id], /observability/*, /instance/boards/[id], en anglais

En anglais : « Tidy the one dealt with », « 1 works » (pluriel inversé), « 59 mission(s) · $71.25 », « Course » pour Parcours. Le lecteur anglophone bute sur des calques du français.

À faire : Corriger card en.json:630 (« {n} is working | {n} are working »), écrire « Clear handled », « Path », « {n} mission | {n} missions ». Ajouter à lint/catalogues.test.mjs un contrôle des pluriels dont la première forme finit en « s » et pas la seconde.

*Léger · effort S · Langue* · `core/console/layers/card/i18n/locales/en.json:630`, `core/console/layers/card/i18n/locales/en.json:1168`

**111. Le bouton flottant « + » cache les compteurs du rail** — /boards/[id], /cards/[n], /agents, /observability/cards, /observability/assignments

Sur /boards/m01adh, le « + » rond couvre la fin de la ligne « QUALITÉ » et son compteur ; sur /cards/32, il couvre « ▸2 » et l'icône de la ligne Vivaldi du rail Conversations. Le dernier chiffre de chaque rail devient illisible.

À faire : Une variable --sk-fab-clear (hauteur du bouton plus 16 px) dans page.css, appliquée en padding-bottom aux conteneurs défilants des rails et des tableaux. À défaut, ancrer le bouton dans la colonne centrale.

*Léger · effort S · Lisibilité* · `core/console/layers/board/app/components/board/NewCardFab.vue:19`, `core/console/app/assets/css/components/board.css:274`

**112. Montants en dollars au format anglais en français** — /boards/[id], /boards/[id]/stats, /cards/[n], /agents

En français, /boards/m01adh affiche « $0.46 », « Coût total $23.60 » à côté de « 33 % » et « 5 j 9 h » à la française. Les nombres changent de convention d'une ligne à l'autre.

À faire : usd(n, tongue) passe par Intl.NumberFormat(langue, {style: 'currency', currency: 'USD'}) : « 0,46 $US » en français, « $0.46 » en anglais. useFormat() le lie à la langue du lecteur.

*Léger · effort S · Langue* · `core/console/app/utils/format.ts:97-98`

**113. Deux formats de date selon l'écran** — /observability/host, /agents/[id]?view=costs, conversations

En anglais, /observability/host écrit « since Dec 13, 18:30 » et la conversation « 14/12 08:55 », ambigu pour un anglophone (jour ou mois ?). shortTime ignore la langue du lecteur.

À faire : shortTime prend la langue : « 14/12 » en français, « Dec 14 » en anglais. Une règle écrite dans format.ts : l'heure seule pour le jour courant, sinon le jour court puis l'heure.

*Léger · effort S · Langue* · `core/console/app/utils/format.ts:47-51`, `core/console/app/utils/format.ts:67-73`

**114. Page 404 par défaut de Nuxt, en anglais, hors console** — toute route inconnue (/nope, /library/agents/card-handler)

/nope affiche la page Nuxt brute « 404 / Page not found: /nope » et « Go back home », en anglais, sans barre latérale ni thème. Le lecteur sort de la console sans repère.

À faire : Un app/error.vue qui dessine <AppPage> dans le layout par défaut, avec la clé shell.error.notFound (« Cette page n'existe pas » / « This page does not exist ») et des liens Accueil, Agents, Observabilité.

*Léger · effort S · États et erreurs* · `core/console/app/error.vue (absent)`

**115. Info-bulle des flèches de colonne : position lue comme numéro** — /cards/[n] (flèches ‹ › de l'en-tête)

Sur /cards/5, la flèche ‹ dit « Précédente : 5 · Header : supprimer le saut de mise en page au chargement ({) » : la voisine est la n° 20, et « 5 » est une position. La touche s'affiche brute, « ({) ».

À faire : Passer place.prev.id et place.next.id au lieu de place.at ∓ 1, et écrire « Précédente : n° {n} · {title} » / « Previous: #{n} · {title} ». Afficher la touche comme un raccourci, pas « ({) ». Test dans ColumnRegion.test.ts.

*Léger · effort S · Divers* · `core/console/layers/card/app/components/card/ColumnRegion.vue:10`, `core/console/layers/card/app/components/card/ColumnRegion.vue:18-19`

**116. Nouvelle carte : board sans libellé, aides en jargon** — bouton flottant « + » / dialogue Nouvelle carte

Le choix « Boutique · API & données · Design · Maintenance » est le seul contrôle sans libellé visible. Les aides disent « le handler le posera » et « le cadenas l'exige avant « Construction » », à côté d'une puce et d'un cadenas : deux contrôles pour une décision. « Poser » désactivé est dessiné plein.

À faire : Libellé visible « Board » au-dessus des boards. Aides en mots du Directeur : « Laissez vide : l'agent proposera un titre », « Le prototype : facultatif · exigé avant la construction » avec une case « Exiger » libellée au lieu du cadenas seul. « Poser » désactivé prend le style atténué.

*Léger · effort S · Mots* · `core/console/layers/board/app/components/board/NewCardFab.vue:22`, `core/console/app/components/base/Segmented.vue:22`

## 11. Hors plan : voulu, artefacts, non reproduit

Écartés après vérification. Les choix « voulus, à rediscuter » sont fondés (ADR ou carte) mais gênent encore un persona : ils demandent une décision, pas un correctif.

| Statut | Constat | Piste |
|---|---|---|
| Voulu, à rediscuter | **Entrée envoie ici, va à la ligne dans le champ voisin** Sous les fils, « Entrée envoie · Maj+Entrée : nouvelle ligne » ; sous le commentaire de capture de la même carte, « ⌘/Ctrl+Entrée valide · Entrée : nouvelle ligne ». Les deux modes de BaseComposer sont voulus, mais le geste commun n'est jamais mis en avant : un envoi par erreur reste possible. | Garder les deux modes. L'aide du mode conversation dit « Entrée ou ⌘/Ctrl+Entrée envoie · Maj+Entrée : nouvelle ligne », pour que ⌘/Ctrl+Entrée apparaisse comme le geste sûr partout. |
| Voulu | **La console s'ouvre en sombre malgré un système en clair** Avec un navigateur réglé en clair, toutes les pages s'ouvrent en sombre. C'est voulu (nuxt.config.ts : « Dark for whoever has chosen nothing »), sans ADR, et cela gêne peu. | Garder le choix, mais le dire dans le menu Apparence : « Sombre (par défaut) » et, juste à côté, « Auto (système) ». |
| Voulu, à rediscuter | **Le plan ignore les cartes nées sur les boards** La feuille de route affiche « En cours 0 » et « Maintenant 0 » alors qu'une trentaine de cartes avancent sur les boards. Ces cartes sont nées hors du plan, qui ne voit que les cartes armées depuis lui (ADR 0110 D1/D3). Aucune carte existante ne se rattache à une feature. | Décision de domaine, hors de l'ADR 0110 (« toute action sur une carte née »). Deux voies : rattacher une carte existante à une entrée, ou afficher sous la grille « 0 carte armée depuis le plan · 32 en cours sur les boards ». À trancher par un amendement de l'ADR 0110, avant tout code. |
| Voulu | **Carte épinglée en tête pour sa seule destinataire** Pour Nora, la carte 45 monte en tête de la colonne Cadrage sous « À VOUS · ÉPINGLÉES », et sa section dit « 1 carte épinglée en tête » ; pour Camille, elle reste sous « EN ATTENTE DU GO ». Elle ne change pas de colonne, son état figure sur la tuile. | L'épinglage reste : une carte due au lecteur monte en tête, et un Directeur nommé ne compte que ses cartes (ADR 0102). Au plus, préciser la trace : « 1 carte épinglée en tête (à vous) ». |
| Voulu, à rediscuter | **« Journal 51 » s'ouvre sur une seule ligne** Le Parcours annonce « Journal 51 » ; la vue montre une ligne du 11 décembre puis « Lignes plus anciennes ». La lecture par dernier jour actif (ADR 0070) fait croire que le journal de la carte est presque vide. | Garder la pagination. Écrire sur le bouton « 50 lignes plus anciennes ». Si la première page a moins de 10 lignes, lire tout de suite la page précédente. |
| Non reproduit | **La vue La PR montre « Lien » avant l'état de la PR** Une fois lue, la vue montre bien « PR GitHub », la pastille « Fusionnée », « Ouvrir » et « Actualiser ». Le constat d'origine venait d'une capture prise pendant le chargement, où la source s'affiche « Lien » sans état. | En option : tant que l'état n'est pas lu, déduire « PR GitHub » de l'URL (github.com/…/pull/N) et afficher « état en lecture… » au lieu de « Lien ». |
| Artefact de la simulation | **Remise de design sans planches ; vue inconnue gardée dans l'adresse** La carte 31 demande un verdict de remise sans onglet « Les planches » : l'artefact est optionnel dans le fichier du board simulé et n'a pas été déposé. Sur la carte 9, ?vue=prototype retombe sur l'Échange mais l'adresse garde la vue inconnue. | Rien à changer dans le modèle. Quand ?vue= ne désigne aucune vue, réécrire l'adresse (navigateTo avec replace) et afficher un avis discret : « Cette carte n'a pas de vue « prototype » ». |
| Artefact de la simulation | **« Remise validée » nomme à la fois un état et un bouton** Sur la carte 31, « Remise validée » est à la fois l'onglet d'étape, la ligne du Parcours « jamais atteinte » et le bouton vert du verdict. Les deux libellés viennent du fichier du board simulé, pas de la console. | Rien à changer dans le core. En option, marquer les étapes à venir de la barre d'onglets (icône i-lucide-arrow-right, ton ink3) pour qu'on ne les lise pas comme acquises. |
| Voulu | **Personas décrits en anglais, rôle absent : choix assumés** Les personas se décrivent en anglais (« Chopin: an economical, refined touch… »), et la page de Chopin ne montre aucun rôle. | Rien à changer. La description est le texte de la source jcbianic/debussy-templates, que l'instance peut réécrire. Le rôle est une clé facultative (ADR 0091 D5), et « Ajouter un rôle » est déjà proposé. |
| Artefact de la simulation | **Un run « running » depuis 101 h, sans tour ni coût** Le run 1 affiche « 101 h 23 … running », TURNS 0 et COST $0.00, et la carte « nothing for 1 min ». C'est la simulation qui tient ces runs ouverts : un vrai run dure quelques minutes, ou finit et la carte passe « À l'arrêt ». Mais aucun seuil ne signalerait un harnais réellement bloqué. | Peu prioritaire. Dans l'en-tête du run, afficher la dernière activité réelle lue dans la trace (« dernier tour il y a 4 j ») et la durée en jours au-delà de 24 h. |
| Voulu, à rediscuter | **La porte charge un lecteur Spotify avant la connexion** La porte intègre un iframe open.spotify.com (« Clair de lune », Lecture, « Preview »). Avant toute authentification, elle charge un contenu tiers qui peut poser des cookies et contacte Spotify à chaque ouverture. Après « Ouvrir la console », Tab passe par six iframes. Sur téléphone, le lecteur passe en tête d'écran. Choix délibéré (carte 320, ADR 0114). | Garder seulement le lien « Clair de lune — Debussy (Spotify, nouvel onglet) », qui existe déjà. Sinon, ne charger l'iframe qu'après un clic sur « Écouter », avec tabindex=-1 avant ce clic. Permettre de couper la musique dans Apparence. |
| Voulu | **Le quota nomme Claude Code alors que deux providers existent** Le sous-titre dit « Le quota du compte Claude Code », et « chez Mistral » est écrit en dur dans le catalogue, alors que Comptes propose deux providers. Le texte est pourtant exact : l'ADR 0090 D9 ne suit que le quota de Claude. | Rien à changer aujourd'hui. Quand un second quota arrivera, prendre le nom du harnais dans sa vue (About) et le passer en paramètre {provider} de account.meta et account.seen.byProvider. |

## 12. Méthode

- **Instance.** Une boutique de luminaires fictive (storefront Nuxt, API FastAPI), hors du dépôt, peuplée sur deux semaines virtuelles par un harnais factice :
  4 Directeurs, 4 boards, 47 cartes (nées, cadrées, construites, revues, livrées, fermées, en échec, à l'arrêt), 11 agents, délégations, file, plan à deux
  releases, fils du Directeur, 7 runs en cours. Aucun vrai modèle n'a tourné : ce que disent les agents et leurs coûts sont synthétiques et n'ont pas été jugés.
- **Parcours.** Six explorateurs : une CTO qui trie et décide, une développeuse front (revue, démos, clavier, téléphone), un développeur back en anglais
  (observabilité, agents), une designer arrivée il y a deux jours en mode clair, et deux inspecteurs systématiques. 178 constats sur les 43 pages et leurs
  dialogues, en 1440, 1280, 1920 et 390 px, sans rien soumettre.
- **Vérification.** Fusion en 104 problèmes ; chaque groupe d'écrans repris par un vérificateur adverse qui reproduisait en direct et cherchait la cause dans
  le code. Les dix points notés graves relus par deux sceptiques (reproduction, cause), qui en ont ramené six à moyen ; une relecture croisée en a remonté
  deux. Les 33 problèmes ajoutés en passant vérifiés à leur tour (12 confirmés, 19 doublons) ; un explorateur a couvert les écrans restants (pages
  d'artefact, porte, skills, téléphone).
- **Limites.** Contrastes lus sur le rendu calculé, pas avec un outil WCAG complet. Aucun lecteur d'écran essayé, seulement les noms accessibles.
