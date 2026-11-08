# Console Debussy : prototype Nuxt et feuille de route

Prototype jetable (Nuxt 4 + Nuxt UI, données simulées) qui sert de spec visuelle et fonctionnelle. Les écrans de ce dossier décrivent ce que la console doit faire ; le branchement au cœur vient après validation.

## Lancer

```
pnpm install
pnpm dev                 # http://localhost:3150, données simulées
```

En service, la console tourne comme un service systemd (`guildery-console2`, avec la passerelle `guildery-gateway`) : le superviseur Debussy (`npm run supervise`, ADR 0013) n'est pas repris. Instance › Machine › Services la redémarre, sans terminal.

Liens de démonstration : `?skin=strip|partition` et `?mode=light|dark` forcent le skin et le thème.

## Principes

- Le go humain est le moment central : « À trancher » est la colonne mise en avant, le compteur « à toi » est dans l'en-tête partout.
- Intervenir sans changer de contexte : une conversation s'ouvre en dock depuis n'importe quel écran ; une session se rejoint depuis la carte ou le dock.
- L'état du flux se lit d'un coup d'œil : l'étape colore la carte, les signaux (session, PR, non-lus) sont sur la carte.
- Un skin est un jeu de jetons : `app/assets/css/skins.css`. Aucun composant ne lit une couleur en dur ; ils lisent `--sk-*`, et les `--ui-*` de Nuxt UI en sont dérivés. Ajouter un skin d'instance = deux blocs CSS (clair, sombre).

## Skins

| Skin | Parti pris | Signature |
|---|---|---|
| Strip | Bandes de progression de contrôle aérien : dense, factuel, sombre d'abord | La carte est une bande teintée par étape, avec un pavé d'identité ; la colonne « À trancher » est cerclée d'ambre |
| Partition | Mesures et notes : calme, éditorial, clair d'abord | Les colonnes sont des mesures séparées par des barres ; chaque carte porte une tête de note (vide = cadrage, pleine = en cours) |

Seuls la typographie, la palette, la densité et le rendu de carte et de colonne changent. Navigation, structure et contrôles restent ceux de Nuxt UI.

## Écrans

### Sidebar
- Rôle : identité, contexte, navigation. Repliable en rail d'icônes (⌘B, mémorisé) ; en largeur étroite, tiroir ouvert par le menu du header.
- Marque : logo et nom de l'instance (MAURICIO). Debussy n'apparaît qu'en sous-titre.
- Contexte (Tous, Self, contextes de l'instance) : sélecteur sous la marque, raccourci C puis 0-2. Il filtre ce que la barre montre (compteurs, board de production), les sessions et les fils.
- Source des contextes : « Self » existe toujours ; l'instance déclare les autres dans `contexts.json` à sa racine (`{"contexts":[{"id":"libon","label":"Libon"}]}`). Le cœur les sert dans le snapshot (capacités `contexts` et `production-board`, absentes sans déclaration, donc sélecteur masqué). Une tâche naît dans le contexte actif (commande `problem` avec `context`) ; « Tous » et « Self » la laissent dans Self. Le contexte étiquette la carte : le dépôt de livraison reste unique.
- Flux : « Prochain à trancher » (le plus ancien cadrage en attente, tous boards) et total « N à trancher ou répondre » ; Production, Auto-amélioration, Conversations. Badge plein = à toi, badge en contour = non lus.
- Signature : sous Production et Auto-amélioration, un mini-pipeline segmenté (Cadrage, À trancher, Construction, Review, Atterrissage), largeur proportionnelle au nombre de cartes ; l'ambre est ce qui attend l'humain.
- Bas de barre : Panneau de contrôle et Réglages (point d'alerte si un composant est en retard de version).
- À faire : piégeage de focus complet du tiroir ; teinte du rail selon le contexte ; état « mise à jour échouée ».

### Header
- Fil d'Ariane qui part toujours d'Accueil. À droite : recherche (⌘K), deux pastilles de santé (quota, machine, détail au clic), interrupteur d'arrêt « Agents : actifs / suspendus » (un geste, annulable par toast, bandeau rouge persistant), volet de discussion avec les agents.
- Le contexte n'y est plus : il filtre aussi la navigation, donc il vit dans la sidebar.

### Accueil
- Rôle : le hub, la première page. Il dit ce qui attend l'humain, laisse le faire d'ici quand c'est sûr, et renvoie à la fiche, au board ou au panneau de contrôle pour le reste. Il suit le contexte choisi ; « Tous » n'ajoute aucun filtre. Un seul compte « à toi » (`needsHuman` : cadrage à trancher ou carte bloquée) pour l'Accueil, la sidebar et le filtre « À moi » du board.
- « À toi » : en tête, le héros, le plus ancien cadrage à trancher du contexte (identifiant, contexte, version, « attend depuis », ambre au-delà d'une heure, effet attendu, « non indiqué » s'il manque). Dessous, « À trancher » (les suivants, du plus ancien au plus récent) et « Bloquées » (livraison arrêtée avec sa cause en français, ou cadrage en échec avec sa raison ; « Relancer » si le cœur offre `retry`, sinon « Ouvrir »). Les titres sont coupés en ellipse, avec l'entier en info-bulle. Une ligne « N en attente ailleurs (contextes) » bascule sur « Tous ». Rien n'attend : état calme (« Rien ne t'attend », sessions en cours, dernière livraison), jamais un zéro.
- Go annulable, sur le héros seulement (jamais sur les lignes de la file ni sur les bloquées) : « Go » retient le verdict 5 s, annulable par un toast (« Annuler », au clavier) et par le bouton du héros ; la console compte elle-même (`duration: 0`, le toast Nuxt UI suspend son minuteur au survol). Puis la commande `verdict` (validate) part, un reçu `ok` donne un toast de succès, un refus un toast d'erreur avec son libellé. Un seul Go en attente à la fois. Garde-fous :
  - le nombre de questions ouvertes (détail de la carte) reste affiché à côté du bouton ; tant qu'il est inconnu, pas de Go ;
  - des questions ouvertes : « Répondre d'abord », lien profond vers l'onglet Questions ;
  - détail en erreur, ou cœur sans `verdict` : « Ouvrir » la fiche ;
  - juste avant l'envoi, la console relit la carte : disparue, déjà tranchée ou bloquée, ou cadrage de version différente, rien ne part et un avertissement « Go non envoyé » le dit ;
  - quitter la page pendant le compte à rebours ne l'interrompt pas, le toast global reste annulable ; fermer l'onglet l'interrompt (rien ne part, sans invite).
- Santé, limitée à l'auto-amélioration : « Auto-amélioration · 30 j » (stats et incidents du cœur ne couvrent que celle-ci, le contexte choisi ne les filtre pas). Médiane de livraison contre la cible, attentes du verdict en moyenne par jour et par semaine, compteurs non nuls (livrées, rejetées, annulées après atterrissage). Les seuils 2 h et 8 h sont les défauts du cœur, codés en dur dans la console (`WAIT_THRESHOLDS`), étiquetés « par défaut » ; les moyennes sont dérivées du cumul de 30 j, pas des mesures sur 24 h ou 7 j, et l'interface le dit. Pas de cause inventée.
- Incidents agrégés par type : « N en cours » (les cartes encore en vie, trois au plus nommées) et « N anciens ». Ils n'ont ni date ni état clos : le cœur les recalcule sur tout le journal.
- « Reprendre » : la dernière fiche ouverte sur cet appareil (`localStorage`, jamais envoyée au cœur), tant que sa carte existe dans le contexte choisi.
- « Nouveau » : pastille texte, sans animation, sur une attente apparue depuis la dernière ouverture de l'Accueil (héros, file, bloquées). La clé d'une attente change avec le cadrage (`task:vN`) ou le blocage (`task:b:<date>`) ; les 200 dernières clés vues sont gardées dans `localStorage`. Jamais de « nouveau » à la toute première visite, ni quand le stockage est illisible : la page fonctionne sans. La visite précédente est figée au montage ; ce qui apparaît pendant que la page est ouverte reste « nouveau » jusqu'à la prochaine ouverture.
- Sessions en cours (rôle, tâche, durée) et agents suspendus : le bandeau de l'instance est dans la mise en page ; l'Accueil y ajoute une ligne quand seul le contexte est en pause.
- Sur un vrai cœur, ce qui n'existe pas est masqué, jamais simulé : sessions sans `sessions`, santé sans `stats`, incidents seulement s'il y en a, « Relancer » sans `retry`, Go sans `verdict`.
- Logique pure dans `app/utils/` avec tests : `home.ts` (file, clés), `homeGo.ts` (offre, minuteur, garde), `homeHealth.ts`, `homeMemory.ts`, `refusal.ts` ; le Go différé est dans `useDeferredGo`.
- À faire, côté cœur : date et état « traité » des incidents (aujourd'hui sans date, comptés sur tout le journal, ils ne font que croître) ; les seuils d'attente 2 h et 8 h dans `StatsView` (la console les code en dur) ; la version du cadrage dans le verdict (`verdict` ne la porte pas : la garde de la console réduit la course entre un Go différé et un nouveau cadrage, sans la fermer) ; les post-mortems à écrire dans le snapshot (aujourd'hui il faut ouvrir chaque fiche livrée).

### Panneau de contrôle
- Rôle : outil individuel (pas de vue équipe). Voir ce qui consomme des ressources, machine et cloud, comprendre pourquoi, et agir au plus près des chiffres. Une carte reste si elle aide à décider ou à comprendre.
- « Regrouper par » (Contexte, Activité, Tâche), partagé par les deux onglets. Activités : cadrage, production, review, orchestration, discussion, moteur. Onglet dans le hash (`#historique`).
- Onglet « Maintenant » : bandeau de pilotage (sessions, quota 5 h et projection de fin de fenêtre, interrupteur d'arrêt, leviers plafond de sessions avec aperçu « 6 → 4 : 2 sessions passeront en file », stratégie de quota, réserve auto-amélioration) ; À traiter (incidents, sessions qui attendent l'humain, bloquées, budget ou tours presque épuisés) ; Qui consomme (part de la fenêtre 5 h par groupe, pause ou plafond du groupe) ; Machine et cloud (slots par modèle, file avec raison, pression, budget cloud, « Lancer sur le cloud », « Rapatrier ») ; Sessions groupées avec sous-totaux et gestes (pause, arrêt, déplacement).
- Onglet « Historique » (7, 30, 90 j au jour, 60 j disponibles) : recommandations calculées avec « Appliquer » (modèle trop cher, plafond atteint avec attente, sessions cloud trop courtes, tours max trop hauts) ; Quota (utilisé, non utilisé perdu, réserve, fenêtres de 7 j closes) ; Consommation par groupe dans le temps (coût ou quota) ; Machine et cloud (parts, attente subie, placement par défaut par activité) ; Modèle par activité (coût par réussite, réussite, usage, modèle par défaut) ; Échecs (taux par jour, par activité et lieu, causes et coût gaspillé, récents, tours max par activité).
- Leviers : une seule source (`useControl`), partagée avec Réglages (Quota, Machine, Instance). Chaque changement est une commande simulée côté console, annulable par toast. L'historique est celui du compte, il ne suit pas le filtre de contexte.
- Passerelle : `sessions` (maintenant) et `consumption` (historique) sont deux capacités distinctes ; absentes, les blocs affichent « arrive avec le cœur ».
- Agrégations, recommandations et logique des leviers : fonctions pures dans `app/utils/` avec tests (`pnpm test`).
- À faire : spécifier côté cœur les commandes de levier et le journal de consommation ; panneau de détail riche d'une session ; plafond de groupe persistant (aujourd'hui une action ponctuelle) ; placement et modèle par défaut réellement appliqués au lancement ; seuils de « bloquée » et de dépassement réglables.

### FAB et nouvelle tâche
- Bouton flottant à droite (⌘J) qui ouvre une modale : contexte et description du problème. Crée une carte au cadrage. Il se décale quand le volet de discussion est ouvert.

### Réglages (instance)
- Sous-navigation : Général, Apparence, Profils de session, Extensions ; Quota et consommation, Machine.
- Quota : stratégie, objectif de fin de fenêtre, réserve pour l'auto-amélioration, seuils, comportement à la limite, projection. Machine : ressources, qui consomme, limite de pression et plafond de sessions, et un bloc Services : le commit sur lequel tournent la console, la passerelle et le cœur et tick face à la pointe de `origin/main` (en avance, à jour ou en retard ; `GET /api/services`), et « Redémarrer » la console ou la passerelle (commande `services-restart`, avec confirmation, refusée pendant un atterrissage).

### Board d'auto-amélioration
- Rôle : voir le flux, trancher vite.
- Contenu : délai moyen contre cible, livrées sur 7 j, filtres Tout / À moi / En cours, colonnes par étape du workflow, bouton « Décrire un problème ».
- États : colonne vide, filtre sans résultat, carte bloquée, flux lent (délai au-dessus de la cible en ambre).
- À faire : glisser pour réordonner ; condensation des colonnes Livré et Rejeté ; flux temps réel (`/board/<workflow>/stream` existe déjà dans le cœur).

### Carte
- Identifiant copiable au clic (coche de confirmation). Titre ultra court : 48 caractères au plus, une étiquette plutôt qu'une phrase (appliqué à la création d'une tâche ; à imposer au cadrage).
- Durée : toujours le temps passé dans l'étape courante (info-bulle : « Dans l'étape X depuis… ») ; sur une carte livrée, le délai de livraison (« livré en 17 min », ambre au-dessus de la cible de 15 min) ; sur une carte en attente de verdict depuis plus d'une heure, la durée passe en ambre.
- Signaux : session active ou en attente, PR et checks, messages non lus.
- Ce qui attend l'humain : bande pleine « À toi : trancher / répondre » au pied de la carte.
- État replié : une ligne (id, titre, pastille « à toi », non-lus, session active). Replier une carte avec le chevron, ou toutes avec le bouton de densité du board.
- Regroupement par thème sur les colonnes terminales (Livré, Rejeté) : groupes repliés par défaut avec la liste de leurs identifiants.
- À faire : thème attribué par le cadrage ; durée « depuis la création » en option ; glisser pour réordonner.

### Fiche d'une carte
- Étapes du workflow, cadrage champ par champ (« Ce que je n'ai pas compris » mis en avant), panneau Verdict (Go avec ⌘↵, Ajuster, Rejeter ; note obligatoire sauf pour Go), session, PR, conversation intégrée.
- À faire : comparaison entre versions de cadrage ; journal des événements de la carte ; liens vers les lignes de journal citées en preuve.

### Conversations
- Fils par carte, par session, ou directs avec un agent ; liste triée avec « attend ta réponse » en tête ; vue pleine page et dock global.
- Messages : texte, verdict, intervention, outils appelés, événements système.
- Sur une session, deux modes d'envoi : « Au prochain tour » (intervention lue avant le prochain tour) et « Message ».
- À faire : pièces jointes ; mentions de cartes ; réponses citées ; état de lecture par agent.

### Sessions
- Liste (agent, tâche, profil, lieu, état, tours, coût) ; page de session avec le fil en direct, pause, arrêt, et l'intervention (simulé). Sur un cœur : liste et détail en lecture seule, avec le fil (les 200 dernières étapes du transcript, relues toutes les 5 s tant que la session tourne ; écart local n° 2).
- À faire : intervention, pause et arrêt sur un cœur ; diff en cours ; reprise après redémarrage du cœur.

## Redémarrage, pas de blue/green

Le superviseur Debussy (`core/src/supervisor`, ADR 0013 : proxy stable, `GET /__bg/state`, bascule blue/green, page Versions et déploiement, « Mettre à jour ») est volontairement laissé de côté : Guildery déploie par `bin/land`, qui redémarre les unités systemd, et l'état `/__bg/state` n'existe pas. Retirés de la console : la page Versions, la pastille de version du header, l'alerte de dérive et la commande `update`. Pour redémarrer, Instance › Machine › Services propose « Redémarrer » pour la console et pour la passerelle : la commande `services-restart` répond d'abord, relance les unités une seconde après (la passerelle en dernier), se refuse pendant un atterrissage et au double clic, et la page se recharge quand `/api/health` répond de nouveau.

## Branchement au cœur : réel, simulé, masqué

La console parle au cœur par la passerelle (ADR 0002) : `CONSOLE_CORE_URL` choisit le cœur, son absence choisit le mock. Ce que le cœur ne produit pas encore est listé dans `unavailable` du snapshot (`FUTURE_FEATURES`).

**Règle : une fonctionnalité qui n'est pas produite par le cœur est masquée, jamais simulée sur un vrai cœur.** Le simulé n'existe que dans la démo mock, où `unavailable` est vide et où tout est visible.

| Écran | Vrai cœur | Démo mock |
|---|---|---|
| Board, verdict (Go, Ajuster, Rejeter), nouvelle tâche | réel | tout visible |
| Accueil : héros et file « à toi » (cadrages, cartes bloquées, « N en attente ailleurs »), Go annulable, « Reprendre », « nouveau » | réel (snapshot ; le Go lit le détail de la carte et envoie `verdict`) ; « Relancer » sans `retry` devient « Ouvrir », le Go sans `verdict` ou sans détail lisible aussi | tout visible, avec cartes bloquées et relance |
| Accueil : sessions en cours, santé de l'auto-amélioration (`stats`), incidents agrégés | réel quand le cœur les sert (`sessions`, `stats`, incidents) ; seuils d'attente par défaut codés en dur ; sinon le bloc est masqué | simulé |
| Quota, incidents | réel | tout visible |
| Fiche : tête, cadrage, barre de verdict | réel | complète |
| Fiche : étapes et durées (passages, attente humaine, étape courante qui avance), journal, sessions et graphe (orchestration = le moteur), délai de livraison | réel (ADR 0004, `GET /api/card/:task`) | simulé |
| Fiche : tests (un run par itération de build, toujours terminé : vert ou rouge, nombre, durée, échecs détaillés avec fichier, ligne, message, attendu/obtenu, trace) | réel (`card-runs`) ; ni « Relancer » ni progression en direct (le temps réel n'existe pas) ; pas de commit ni de suites | simulé, avec relance et runs en direct |
| Fiche : livraison (itérations de build, review, atterrissage, arrêt, délai contre la cible) | réel (onglet « Livraison ») | absent |
| Livraison arrêtée (`delivery.stopped` : branche principale avancée, plafond d'itérations, 5 builds de suite sans commit…) : « Livraison arrêtée » avec la cause en français sur la fiche, la barre du bas et la tuile du board (`CardView.stopped` du snapshot, sans ouvrir la fiche) ; « Relancer » (commande `retry`) redonne un go à la livraison quand le cœur l'offre, sinon la console dit que ce cœur n'offre pas la commande | réel | cartes de démonstration |
| Fiche : tokens et coût par étape, par session et au total (`card-usage`) ; estimation des étapes à venir (médiane des cartes livrées) | réel quand le journal porte l'usage (sinon rien, jamais zéro) | simulé |
| Fiche : diff (`card-diff`, branche en cours ou plage livrée, tronqué au-delà des bornes du cœur) | réel, en **lecture seule** (pas de « + », pas de « Renvoyer », pas de brouillons : `card-comments` indisponible) ; masqué si le cœur n'a pas de dépôt configuré | simulé, avec commentaires |
| Fiche : métriques (`card-metrics`) | réel ; colonne Repère « — » tant que moins de 5 cartes livrées sont mesurées | simulé |
| Fiche : questions du cadrage (options, recommandation, une réponse par question), demandes de précision sur plusieurs tours, choix d'une piste (textuelle, une fois) | réel (ADR 0005 : commandes `answer`, `clarify`, `choose-piste`) ; la précision n'est offerte que si le cœur a l'effet `onClarify` (sinon la ligne l'explique) ; « l'agent répond… » tant que le dernier tour est le nôtre, et un message après 90 s sans réponse ; après un recadrage les questions repartent ouvertes (« Question du cadrage vN ») ; sur une carte close, une question sans réponse n'attend plus rien | simulé |
| Fiche : retours sur le diff (« + », lot « Renvoyer à la session »), fil de la tâche (messages, événements du moteur, « pris en compte à l'itération N ») | réel (`comment` : un seul lot de 50 retours au plus, les brouillons restent locaux jusqu'à l'envoi ; `message`). Tout est **consultatif** : lu à la prochaine itération de build, rien n'est bloqué ni relancé. L'onglet « Orchestration » s'appelle « Fil de la tâche » : le moteur est un orchestrateur, pas un agent à qui parler en direct | simulé (conversation d'orchestration dans le dock) |
| Fiche : écrans et preuves visuelles (`card-visual`) : captures avant/après réelles par appareil, langue et thème, périmées quand la branche avance, revue (ok / à revoir), commentaires ancrés (x, y en %) | réel **quand l'instance fournit `DEBUSSY_PROOF_COMMAND`** (ADR 0006) : vraies images relayées par le BFF (`/api/card/<tâche>/artifact/<chemin>`, 400 sur `..`, `\`, `%2e`, NUL ; 404 ; 502 si le cœur ne répond pas), `proof-review` refusée sur une clé périmée (`conflict`), `proof-comment` un envoi par commentaire (lu à la prochaine itération de build), `proof-regenerate` seulement si le cœur l'annonce ; sans commande ni capture, l'onglet dit comment en produire | simulé : fils de fer (`MockScreen`), régénération et revue locales |
| Fiche : post-mortem (`card-postmortem`, ADR 0005 et 0007) : pour une carte livrée, le bloc déterministe du cœur (effet attendu du cadrage, délai contre cible, coût), puis le **formulaire** (issue atteint / partiel / manqué, « Ce qu'on constate » obligatoire, « Ce qui a bien marché », « À améliorer », « Suites » carte ou issue) qui envoie `postmortem`, ou le post-mortem **écrit** avec « Modifier » (le dernier enregistrement fait foi ; une suite reprise telle quelle garde sa carte, une suite nouvelle de type carte en ouvre une, en lien `/board/tasks/<id>`). Un résultat partiel ou manqué devient une leçon pour les prochains cadrages. L'onglet n'existe que pour une carte livrée | réel (`postmortem` dans `capabilities`) | simulé : bilan proposé, non modifiable |
| Fiche : pistes avec écrans (explorateur, commentaires de piste ou d'écran), conversations en direct (dock, bouton « Orchestration » de la barre) | masqué (une ligne liste ce qui manque vraiment) ; les pistes du cœur sont textuelles | simulé |
| Interrupteur d'arrêt (`agents-switch`) : l'état vient de `snapshot.agents` (journal), jamais d'un état local ; pendant l'envoi l'interrupteur montre « … » puis l'état du cœur ; bandeau rouge « Agents suspendus depuis HH:MM » (avec le motif) ; annulable par toast ; **portée dite** : « Aucune nouvelle session ne démarre ; les sessions déjà en cours terminent » | réel ; masqué si `agents` n'est pas dans `capabilities` | simulé (« les sessions s'arrêtent à leur prochain tour ») |
| Machine (`host`) : CPU, charge, mémoire, disque libre, sessions en cours / emplacements, pression calculée (pire de CPU et mémoire), relue toutes les 10 s seulement quand un écran qui l'affiche est monté et l'onglet visible (jamais en démo, jamais sans `host`) ; note « La mémoire compte les caches du système comme utilisés (macOS) » ; swap et disque absents quand l'OS ne les dit pas (jamais inventés) | réel (`GET /api/host`) ; « qui consomme », processus par session et plafond réglable masqués : le cœur ne les donne pas | simulé, avec processus et limites |
| Sessions (`sessions`) : liste dans le panneau de contrôle (rôle, carte liée, état, durée, coût d'usage), détail en **lecture seule** (profil, rôle, état, début, fin, durée, code de sortie, usage, événements liés, carte, **fil**), compteur « N sessions en cours » (`sessionsRunning`) ; la liste est relue quand ce compteur change ; le lien « Entrer dans la session » du graphe de la fiche est actif quand le nœud porte un `sessionId` | réel (`GET /api/sessions`, `GET /api/session/<id>`) ; le fil en lecture (écart local n° 2, `GET /api/session/<id>/thread` relayé par le BFF comme le détail : 400, 404, 502) : les 200 dernières étapes du transcript, textes coupés comme en v1, relu toutes les 5 s tant que la session tourne et l'onglet visible, une fois quand elle est finie ; la pause, l'arrêt et l'intervention sont retirés | simulé, avec fil, pause et arrêt |
| Conversations directes avec le maestro et les départements (page Conversations : liste avec « attend ta réponse » en tête et en badge, fil en bulles, « l'agent répond… », envoi, nouvelle conversation, archivées repliées) | réel quand le cœur sert le courrier (`GET /api/mail`, commande `mail-send`, MAPPING § 22) ; pas de non-lus par fil ni de pièces jointes | simulé |
| Conversations (dock global, fils de carte, intervention dans une session), contextes autres que self, board de production, thèmes | masqué | simulé |

La décision pour la fiche passe par un seul endroit : `useCardDetail`. En démo mock (aucune fonctionnalité de fiche indisponible), `detailFor` donne la fiche complète simulée. Sur un vrai cœur, `/api/card/<tâche>` est lu à l'ouverture puis rechargé quand le `rev` de la carte change dans le snapshot ; `toCardDetail` (`app/utils/cardView.ts`, pure et testée) le traduit en minutes pour la fiche. Pendant le chargement ou en cas d'erreur du détail, `reducedDetail` (`app/utils/cardGuard.ts`) garde cadrage et verdict, qui viennent du snapshot. Chaque onglet de la fiche n'existe que si sa donnée existe : Journal, Sessions, Tests, Livraison, Diff, Métriques, Questions, Pistes selon ce que le détail contient (un cadrage sans question ni piste n'a pas ces onglets), Fil de la tâche dès que le cœur offre `message`, les autres selon `has("card-…")`. Les interactions passent par `useCardDetail` (`answer`, `askClarification`, `choosePiste`, `sendComments`, `sendMessage`) : sur un cœur, chacune envoie une commande par `/api/command`, affiche le reçu (`invalid`, `conflict`, `unsupported`, `unavailable` en français, jamais en silence), puis relit le détail du cœur sans mise à jour optimiste ; une action absente de `capabilities` n'est pas offerte. En démo mock, les mêmes fonctions restent locales et simulées. Pour montrer tout cela sans dépôt ni session, `scripts/demo-core.ts` écrit des événements réalistes (`session.*` avec `id` et `usage`, `build.tested` avec `failures`, `diff.stats`, six cartes livrées pour qu'une référence existe) et injecte un effet `diff` factice (fixtures, dont un diff tronqué) et un effet `onClarify` factice (session « clarify » journalisée puis tour de l'agent après ~1,5 s). Le cadrage de si-0142 porte 2 questions et 2 pistes textuelles, celui de si-0143 une question, si-0141 un retour et un message déjà « pris en compte à l'itération 2 ». Le mock répond `undefined` à `card()` : la démo n'appelle pas le BFF pour le détail.

Tranche 5 : le BFF relaie `GET /api/host`, `GET /api/sessions` et `GET /api/session/<id>` (`server/gateway/relay.ts`, pur et testé : 404 si le cœur ou le mock ne sert pas la route ou ne connaît pas la session, 400 pour un identifiant invalide, avant tout relais, 502 si le cœur ne répond pas). Le mock n'implémente ni `host()`, ni `sessions()`, ni `session()`. « Démo » veut dire « pas de `CONSOLE_CORE_URL` » (`useGateway().live`), jamais « le cœur produit tout » : un vrai cœur qui produit toutes les sections de fiche (la démo de `scripts/demo-core.ts` en est un) ne montre pas la fiche simulée. `scripts/demo-core.ts` journalise une pause puis une reprise des agents, une session en cours (si-0141), un post-mortem écrit (si-0133, avec une suite carte reliée) et des cartes livrées « à écrire », et donne des emplacements de sessions au cœur ; la machine est celle qui fait tourner la démo, mesurée pour de vrai.

États de liaison (`connectionState`, `app/utils/connection.ts`, affichés par `layouts/default.vue`) : pas de données et pas d'erreur = chargement ; pas de données et erreur = écran « Le cœur ne répond pas » avec Réessayer, jamais un board vide ; flux coupé après des données = bandeau persistant « reconnexion… dernières données il y a N s » ; flux refusé (version de contrat inconnue, snapshot invalide) = même bandeau avec le message. `error.vue` couvre 404 et 500. En production, la pastille « Données simulées » devient rouge : c'est presque toujours `CONSOLE_CORE_URL` oubliée.

## Questions ouvertes

1. Où vit la console en production : processus séparé du cœur (proxy + Nuxt) ou servie par le cœur ?
2. Contrat de données : les mocks de `app/data/mock.ts` suivent `Board`, `Card`, `FramingState` du cœur ; à figer comme API JSON.
3. Temps réel : SSE (comme `/board/<workflow>/stream`) ou WebSocket pour les sessions.
4. Skins d'instance : où vit le skin (dépôt de l'instance, dossier `skins/`) et comment il se charge.
