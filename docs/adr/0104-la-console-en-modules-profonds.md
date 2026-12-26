# ADR 0104 — La console en modules profonds : une interface par brique, des régions qui lisent, des pages qui composent

**Statut** : proposé (2026-11-26, Farrenc, à la demande du Directeur) ; D3 et la part de T2 qui l'admet : construits par la carte 265
(ticket 00, 2026-12-01) ; `narrow-interface` et `WIDE` restent à T2 ; D1 amendé par la carte 304 (2026-12-02) : la coque lit le code en
couleur ; D1 amendé par la carte 317 (2026-12-03) : la coque porte l'écran d'attente de l'instance ; T6 : construit par la carte 332, en
deux régions ; D1 amendé par la carte 446 (2026-12-10) : la part de la coque offerte aux extensions est épinglée ; D1 amendé par la carte 459 (2026-12-11) : `AppPage` gagne `focus`, le mode
d'une page ; D2 amendé par la carte 476 (2026-12-12) : une couche peut offrir une lecture ; D1 amendé par la carte 523 (2026-12-14), qui remplace l'amendement de la carte 522 : en focus, la carte garde son parcours, le même qu'hors focus ; D1 amendé par la carte 539 (2026-12-14) : `AppPage` gagne `railWide` ; D1 amendé par la carte 532 (2026-12-14) : `needs` décide au premier rendu, et une page arrivée par `move` garde le pli de la précédente; D1 amendé par la carte 536 (2026-12-14) : le rail porte aussi les pièces de chaque étape, là où le Directeur les demande ; T7, `CardVerdictRegion` : construite par la carte 560 (T0, 2026-12-17), `CardDashboard` passe de 67 à 60 dans `WIDE` ; D1 et D3 amendés par la carte 596 (2026-12-21) : au serveur, la coque ne lit que son cadre, et une région annexe lit dans le navigateur sans être attendue ; D1 et D2 amendés par la carte 656 (2026-12-23) : dans le navigateur aussi, les premières lectures d'une clé se partagent, et l'alerte du clone attend la page ; D1 amendé par la carte 650 (2026-12-23), qui remplace l'amendement de la carte 536 et modifie celui de la carte 523 : le rail d'une carte dit où elle en est, puis liste ses pièces par groupe ; `CardPiecesRegion` fait passer `CardDashboard` de 60 à 58 dans `WIDE` ; D1 et D6 amendés par l'ADR 0126 (2026-12-23) : une page dit ce qu'elle lit d'abord ; D1 et D3 amendés par l'ADR 0126 (2026-12-24), qui remplace ce qu'en disait la carte 596 : le serveur dessine la coque entière, et les régions annexes ; D3 amendé par la carte 669 (2026-12-25) : une région peut entourer un présentateur de sa page et ne lire que sur un geste ; `BoardEvolveRegion` fait passer `BoardSteward` de 31 à 24 dans `WIDE` ; D1 amendé par la carte 671 (2026-12-25) : la coque porte le mouvement. Amende l'ADR 0014 D6 et la règle *Orchestrators and presenters in the console* d'AGENTS.md ; ne touche ni au clavier
(ADR 0031), ni aux extensions (ADR 0057), ni à la langue (ADR 0082), ni aux relectures (ADR 0087).

## Le contexte

Mesuré sur `origin/next` (a33a957, 2026-11-29) : 30 200 lignes de source hors tests, la coque et huit couches, 366 composants, 31 pages.

**Ce qui est déjà profond, et qu'on garde.** La coque cache beaucoup derrière peu. `usePolledRead` ne demande qu'une clé et
une lecture, et prend en charge le rendu serveur et l'hydratation, le minuteur partagé par clé, le flux `/changes`, l'onglet caché,
`keepSame` et l'arrêt sur 404. `useAct` se résume à `busy`, `failure` et `run`. `AppPage` et `BaseFold` tiennent le cadre, le rail et ses
plis. S'y ajoutent `BaseComposer`, `useCommands`, `useLabel`/`tk` et `useFormat`. Le composant médian a 4 entrées d'interface. Entre
couches, peu de fuites : 17 utils seulement passent d'une couche à l'autre. La moitié sont des adresses (`cardPath`, `boardPath`,
`sessionPath`…), l'autre moitié la conversation de la couche session (défaut 2).

**Ce qui est mince.** Quatre défauts, du plus coûteux au moins coûteux.

1. **Des passe-plats.** L'ADR 0014 D6 réserve les effets aux pages, si bien qu'une page riche fait tout passer par elle. La page d'une
   carte déstructure 78 noms de `useCardPage` : ses 53 noms, plus les 34 de `useCard` qu'il étale. Elle en lie 95 à `<CardDashboard>`
   (51 props, 16 `v-model`, 27 événements) et 38 à `<CardRail>`. `CardArtifactPage` en a 46, `BoardStewardsPanel` 32. Ces composants ne
   présentent pas, ils aiguillent. Changer l'onglet Échange touche cinq fichiers : `useCardTalk`, `useCardPage`, la page, `Dashboard`, le
   présentateur. Aucune page n'a de test (0 sur 31), `useCardPage` non plus : seul l'e2e atteint l'orchestration.
2. **La même décision écrite six fois.** Lire une conversation, c'est relire son détail, suivre sa trace hors du ledger tant qu'un run
   va, la relire quand un run commence ou finit, puis passer par `buildChat`, la persona et `useChatWho`. Cette lecture se trouve dans
   `useSession`, `useSessionThread`, `useCardTalk` (avec `useCardJoin`), `useBoardSessionChat`, `useBoardSteward` et `useAgentConversation`. Quatre relais
   redéclarent les routes `/api/sessions/{id}` et `/trace`. La coupure est mal placée : la couche session partage son présentateur
   (`SessionTalkPane`, 19 props), pas sa lecture, et chaque couche qui le dessine reconstruit ce qu'il attend.
3. **Une frontière devinée.** `debussy/layer-calls` reconnaît le propriétaire d'un nom à son préfixe (`use<Brique>…`, `<Brique…>`).
   `useChatWho`, de la couche session, est appelé par card, board et agent sans que la règle le voie ; aucun util n'est vérifié. Comme
   Nuxt auto-importe partout tout ce qu'une couche écrit, l'interface d'une couche est en fait tout ce qu'elle contient.
4. **Des tiroirs au lieu d'un modèle.** `layers/card/app/utils/cards.ts` fait 1 297 lignes pour 229 exports : adresses, clés de
   stockage, commandes, frise, DAG, revue, captures. `boards.ts` fait 690 lignes pour 158 exports. C'est pur, mais c'est un espace de
   noms, pas un module.

## Les décisions

La cible a quatre niveaux. Chacun présente une petite interface sur beaucoup de comportement, et ne parle qu'au niveau d'en dessous.

```
pages             composent : la route en identifiants, AppPage, les régions, la meta
briques           layers/<brique>/ : une interface déclarée, le reste privé
  régions         <Nom>Region.vue + use<Brique><Nom> : des identifiants en entrée ; lit, relit, agit
  présentateurs   props en entrée, événements en sortie
  modèle pur      utils/<brique><Concept>.ts
coque             app/ : lire, agir, cadrer, écrire, clavier, langue, temps, apparence
```

**D1. La coque ne change pas, et son interface est épinglée.** Elle ne s'élargit que par décision. Ce qui suit s'appuie sur deux
propriétés qu'il a déjà : deux lecteurs d'une même clé partagent la donnée et le minuteur (`usePolledRead`), et plusieurs composants
donnent leurs actes au même clavier (`useCommands` les accumule).

*Amendement de la carte 304 (2026-12-02) : la coque lit le code en couleur.* Par cette décision, la coque s'élargit de trois noms :
`highlight(lignes, de)` (`app/utils/highlight.ts`, son seul export), `BaseCode`, qui dessine un bloc, et `BaseTokens`, qui dessine une
ligne. `de` est le langage d'une clôture Markdown ou le chemin d'un fichier ; les jetons d'une ligne, mis bout à bout, redonnent
exactement la ligne, et un langage inconnu la rend telle quelle, sans couleur. Le type d'un jeton n'est pas exporté : il reste dans
`highlight/lexer.ts`, et un appelant qui garde des jetons les décrit par leur forme, `{ text, kind? }` (`cardDiffTokens`). Ces noms vont
dans la coque pour la raison qui y a mis `BaseMarkdown` et `BaseDiff` : lire du code fait partie de la lecture de base de la console, et
deux couches en dessinent (la coque dans ses blocs Markdown, la carte dans son diff et ses artefacts). Les langages restent privés : un
fichier par langage sous `app/utils/highlight/`, avec leur boucle commune (`lexer.ts`), sans `index.ts` pour que Nuxt ne les importe pas.
Ajouter un langage ne change donc pas l'interface. Rien ne permet aujourd'hui à une instance d'apporter le sien ; si le besoin vient, une
piste serait un `provideLanguage` sur le modèle de `provideOverlay` (ADR 0057), et ce serait une autre décision. Quand l'interface de la
coque sera épinglée, ces trois noms y figureront.

*Amendement de la carte 317 (2026-12-03) : la coque porte l'écran d'attente de l'instance.* La coque s'élargit d'un composable et d'un
choix d'apparence.

- **`useCurtain(fresh?)`** (`app/composables/useCurtain.ts`) rend le **rideau gardé** : la scène de l'instance, son nom, la version de
  Debussy et la langue du lecteur. Le navigateur le garde (`localStorage`, `debussy-curtain-kept`) pour le dessiner quand le serveur ne
  répond pas. Le layout le nourrit à chaque chargement (`fresh`), à partir de la lecture de la couche instance et de `about`. La porte et
  l'invitation le lisent sans le nourrir. Rien n'est lu avant le montage : le serveur dessine le lac, et le navigateur dessine la scène
  gardée.
- **`utils/curtain.ts`** garde son rôle : il est pur et lu par `nuxt.config.ts`. Il gagne trois exports. `sceneOr(texte)` renvoie la
  scène revérifiée ligne à ligne contre la forme de l'ADR 0114, ou rien (alors le lac). `pixelWord(nom)` renvoie le nom en pixels, ou
  rien (alors le repli en texte). `coldCurtain(lac, mots)` renvoie le gabarit du démarrage à froid, avec le script qui y restaure le
  rideau gardé. Les motifs de tramage et le mot « debussy » passent du fichier de scène à `curtainHtml`.
- **L'apparence gagne un quatrième choix, `curtain`** : Animé, Fixe ou Sans décor. `useAppearance()` le rend, `CURTAINS`
  (`utils/appearance.ts`) le liste, le cookie `debussy-curtain` le garde, et `<html data-curtain>` le porte, comme la palette. Fixe et Sans
  décor sont du CSS seul. Sans décor garde l'encart, si bien que `useReachable` ne change pas.

Pourquoi ces noms vont dans la coque : le rideau y est déjà (ADR 0014, carte 132), il doit se dessiner sans serveur et avant toute couche,
et seule la coque est là au démarrage à froid. La lecture de la scène reste hors de la coque : c'est une route de l'instance, relayée par sa
couche (`useInstanceApi().curtain`, `useInstanceCurtain`), conformément à D2. Quand l'interface de la coque sera épinglée, `useCurtain`,
`sceneOr`, `pixelWord`, `coldCurtain` et `CURTAINS` y figureront.

*Amendement de la carte 446 : la part de la coque offerte aux extensions est épinglée.* Une couche du cœur emploie toujours toute la coque. Une couche d'extension (ADR 0057, D10 et D11), elle, n'en emploie que la part que liste `core/console/app/interface.json`. Ce fichier a la forme de l'interface d'une couche (D2), et cette part est épinglée, parce qu'une extension publiée la consomme d'une version de Debussy à l'autre.

- **Lire, agir, cadrer, écrire, temps, clavier** : `AppPage`, `BaseFold`, `usePolledRead`, `useGateway`, `useAct`, `BaseComposer`, `useFormat`, `useNow`, `useCommands`, `tk`.
- **Les accroches de l'ADR 0057 D11** : `provideExtensionActs`, `provideOverlay`, `useActiveField`, `writeField`, `onConsoleEvent`.
- **Les clés d'`app.config` qu'une couche remplit** : `extensionCommands`, `extensionNav`.

Épinglé veut dire : le nom et sa signature (paramètres et retour d'une fonction ; props, événements et slots d'un composant). Ajouter, retirer ou changer l'un d'eux est une décision : un amendement de cet ADR, et une note de version qui dit aux extensions publiées ce qui change, puisque leur borne `debussy>=X,<Y` en dépend. `lint/interface.test.mjs` tient la liste et son compte. `test/nuxt/shell-interface.contract.ts`, vérifié par `pnpm typecheck`, fige chaque signature.

`layer-calls` se reprend hors du cœur. La roue embarque `lint/debussy.mjs` et `lint/nuxt-maps.mjs`, mais pas parmi les sources du build. Un dépôt d'extension les charge depuis le Debussy qu'il déclare, en mode extension : un nom de la coque absent de `app/interface.json` y est refusé, comme tout nom d'une couche de brique. En v1, une couche d'extension n'emploie que la coque et Nuxt UI. Cela règle « l'accroche d'ESLint aux couches hors de `core/console/` » que l'ADR 0057 laissait ouverte.

Les noms que les amendements des cartes 304 et 317 promettaient « quand l'interface de la coque sera épinglée » n'entrent pas dans cette liste. Ils relèvent de l'interface de la coque envers les couches du cœur, qui reste à épingler, et aucune extension ne les emploie.

*Amendement de la carte 459 (2026-12-11) : `AppPage` gagne `focus`, le mode d'une page qui donne toute la largeur à son contenu.* La
part épinglée s'élargit d'une prop facultative d'`AppPage`, `focus?: boolean`. `test/nuxt/shell-interface.contract.ts` la fige ;
`app/interface.json` et son compte ne bougent pas, puisque aucun nom n'entre. Une extension publiée qui ne la passe pas ne voit rien
changer.

- **`focus` met la page en focus dès le premier rendu**, celui du serveur compris : son rail passe en gouttière pour elle seule, sans
  que la coque le retienne, et sa racine porte `data-focus`. La page tire de ce seul attribut, en CSS, ce que son contenu fait en focus
  (la carte y masquait son parcours, jusqu'à la carte 523). Faux, la page garde son rail. Sans rail, `focus` est ignoré : il n'y a rien à replier.
- **Le geste du Directeur l'emporte jusqu'à ce que le besoin change.** La gouttière déplie le rail ; `f`, là où une page le donne,
  bascule le focus. Ce dépliage tient tant que `focus` garde sa valeur, et tombe quand elle change ou que la page change (sauf pour une
  page qui arrive par `move`, depuis la carte 532). C'est la
  règle de `needs` : quand le besoin change, le pli suit la mesure ; pour `focus`, la mesure est sa valeur.
- **`focus` défini l'emporte sur `needs`.** `needs` reste la largeur qu'une page mesure (un board et ses colonnes) ; une page qui
  demande le focus ne mesure rien.
- **La coque ne connaît pas le parcours.** Elle sait le rail et l'attribut. Ce que le focus masque ou montre dans le contenu appartient
  à la page.
- **Réservé au cœur, sans garantie pour les extensions** :
  - `data-focus`, comme prise du CSS ;
  - `asideFocus(aside)`, qui bascule le pli du focus sans jamais écrire le pli que la coque retient ;
  - `asideShow(aside, nom)`, par lequel une page demande au rail de montrer une de ses sections au Directeur. Le rail reste seul à
    décider comment : en popover s'il est replié, dans le panneau sous 1100 px, ouverte s'il est déplié. `asideShow` arrive avec le
    second ticket de la carte.
- **Le mot.** *Focus* entre au glossaire : le mode d'une page, pas le focus du clavier. La docstring d'`AppPage` le dit aussi.

Trois voies sont écartées :
- un `needs` infini, qui ne se mesure qu'au montage et perd donc le rendu serveur ;
- une écriture de `squeezed` par la page, que la claim d'`AppPage`, montée après elle, efface aussitôt ;
- un état global en attente, qui serait un protocole caché entre deux modules.

« Réservée au cœur » ne vaut pas pour la prop : une prop d'un composant épinglé fait partie de sa signature, donc les extensions la
reçoivent.

*Amendement de la carte 522 (2026-12-14), remplacé par celui de la carte 523 : en focus, la carte garde son parcours en colonne quand la place le permet.* La coque et sa part épinglée ne changent pas ; `data-focus` reste la seule prise. La carte en tire deux états, en CSS et nulle part ailleurs : à côté d'une vue tenue à une mesure de lecture (Formaté, note, questionnaire), le parcours reste en colonne tant que la carte (le conteneur `card-dash`) a la place de sa colonne, de l'écart et de la plus large de ces mesures ; sinon il passe dans « Parcours ▾ ». Le popover ne survit pas à son bouton : il se ferme quand le bouton cesse d'être dessiné (le focus qui tombe ou la place qui revient), ce qui retire du script de la carte sa dernière lecture de `data-focus`.

*Amendement de la carte 523 (2026-12-14), modifié par celui de la carte 650 : en focus, la carte garde son parcours, le même qu'hors focus.* La coque et sa part épinglée ne changent pas ; `data-focus` reste la seule prise. Le parcours de la carte n'en dépend plus : c'est un rail de 220 px à gauche, qui ne porte que « À toi », les étapes et les décisions, dessiné de la même façon dans les deux modes. Les pièces et les outils passent dans la barre des artefacts, au-dessus du panneau dans les deux modes. Il n'y a donc plus ni « Parcours ▾ », ni popover, ni conteneur `card-dash` : l'amendement de la carte 522 tombe, et avec lui la parenthèse de 459. Ce que la carte tire encore de `data-focus` ne touche plus au parcours : le bout de la barre (« Revue », « Déplier ») et la mesure de lecture des vues tenues. Pourquoi : un seul dessin du parcours au lieu de deux, si bien que l'ouverture d'une pièce, qui met la carte en focus, ne change plus la page de modèle. Le prix, accepté par le Directeur (direction E), est de 220 px de contenu en moins en focus. Le test `523:C1 css: the rail's column is at most 240 px, and no rule in focus changes the split's columns` (`Dashboard.test.ts`) le tient.

*Amendement de la carte 539 (2026-12-14) : `AppPage` gagne `railWide`, un rail à la largeur de lecture.* La part épinglée s'élargit d'une prop facultative d'`AppPage`, `railWide?: boolean`. `test/nuxt/shell-interface.contract.ts` la fige. `app/interface.json` et son compte ne bougent pas, puisque aucun nom n'y entre. Une extension publiée qui ne passe pas cette prop ne voit rien changer.

- **Vrai, le rail prend la largeur de lecture dès le premier rendu, celui du serveur compris.** Sa racine porte `data-rail-wide`. La colonne, la bulle ouverte depuis la gouttière et le panneau sous 1100 px lisent une seule variable, `--sk-rail` : 320 px, ou 480 px avec l'attribut. La bulle et le panneau restent dans la fenêtre.
- **Le repli pour la place compte la colonne large.** `railSqueezed` reçoit `wide`, et un changement de `railWide` refait la mesure. Les largeurs restent privées à la coque : elles sont dans `page.css` et `rail.ts`, et un test tient les deux ensemble.
- **Tant que le rail est une colonne, la barre latérale se replie pour lui.** Le repli passe par la même prise que `wide`, `useSidebarClaim`, qui reçoit désormais une condition. Il n'est jamais mémorisé. Le geste du Directeur l'emporte tant que `railWide` garde sa valeur. La barre latérale est rendue quand `railWide` repasse à faux ou que la page part, sauf si la page suivante l'a reprise (jusqu'à la carte 561). Le repli se fait au montage, pas au rendu du serveur : la mise en page est déjà dessinée quand la page s'installe, et le payload ne doit pas la contredire.
- **La coque ne sait pas pourquoi.** Seule la page qui le demande le sait : le Plan, quand une recrue de son équipe est ouverte. Sans rail, `railWide` est ignoré.

Trois voies sont écartées :
- une poignée de redimensionnement, que personne n'a demandée ;
- un état global écrit par la page, le protocole caché que l'amendement de la carte 459 écartait déjà ;
- une transition des colonnes : pendant qu'elle joue, le repli pour la place mesurerait des largeurs intermédiaires et replierait le rail en chemin.

*Amendement de la carte 532 (2026-12-14) : le rail ne bouge plus sans un geste du Directeur.* La part épinglée ne change pas (`app/interface.json` et `test/nuxt/shell-interface.contract.ts` sont intacts) : une extension publiée ne voit rien changer. La coque, elle, change en dedans. `useAsideClaim` prend un paramètre, `needs` (`useAsideClaim(needs = 0)`, `useShell.ts`), qu'`AppPage` lui passe quand `focus` n'est pas défini ; deux noms naissent, `useWindowWidth` (`useShell.ts`, que le layout appelle) et `railSqueezedIn` (`rail.ts`). Aucun des trois n'est dans la part offerte aux extensions : comme ceux des cartes 304 et 317, ils relèvent de l'interface de la coque envers les couches du cœur, qui reste à épingler, et seule la coque les appelle. Deux règles du pli changent, toutes deux internes à la coque.

- **`needs` décide au premier rendu, à partir de la largeur que le navigateur a dite ; la mesure corrige.** Le layout écrit la largeur de
  la fenêtre dans le cookie `debussy-width`, au montage et à chaque redimensionnement (`useWindowWidth`). La claim d'`AppPage` le lit dès
  sa création, sur le serveur comme dans le navigateur, et en tire la place de la page avec le pli de la barre latérale (`railSqueezedIn`,
  `rail.ts`, dont les constantes viennent du CSS, comme `RAIL_WIDTH`). Au montage, `fit` reste l'arbitre et corrige une estimation
  fausse. Sans cookie, pas d'estimation : le rail reste déplié jusqu'à la mesure, comme avant. `focus` défini l'emporte toujours, sans
  estimation.
- **Le pli suit la page, sauf pour une page qui arrive par `move`.** Une page qui arrive par `move` (une carte depuis une carte, la marche
  ‹ ›) reprend le pli de celle qu'elle remplace, geste du Directeur compris, au lieu de le tirer de son propre `focus`. Ensuite, un
  changement de `focus` (un onglet), `f` ou la gouttière s'appliquent comme avant. Pourquoi : les flèches de la marche sont au bout de
  l'en-tête, dont le bord droit est celui du rail ; un rail qui passait de la gouttière à la colonne d'une carte à l'autre les déplaçait
  sous le pointeur. Le prix, retenu à la question 2 du plan de la carte : une carte qui s'ouvre sur l'Échange au milieu d'une marche en
  focus reste en focus jusqu'au geste suivant.

Les tests `532 …` de `Page.test.ts` et `rail.test.ts` tiennent ces deux règles.

*Amendement de la carte 536 (2026-12-14), remplacé par celui de la carte 650 : le rail porte aussi les pièces de chaque étape, là où le Directeur les demande.* La coque et sa part épinglée ne changent pas. L'amendement de la carte 523 tient pour le reste : un rail de 220 px, le même dans les deux modes, « À toi », les étapes et les décisions, les outils dans la barre des artefacts.

- **Sous chaque étape, ses pièces, une ligne chacune**, dans l'ordre que donne `cardCourseRail` (règle 2 de la carte 523) : déposée, attendue ou facultative, demandée ou exigée. Un clic sur la ligne ouvre la pièce.
- **Les gestes de la demande sont sur la ligne.** Sur une ligne sans dépôt, la main enregistre un souhait d'un clic (ADR 0044, D1 bis). Une ligne demandée et non exigée offre le cadenas : il l'exige pour la première étape à venir qui la rend demandable (`ask_steps`), et seulement s'il en existe une. Un refus s'écrit sous la ligne.
- **Après les lignes d'une étape, le plateau** offre les types qu'elle place et dont la carte n'a pas d'étagère, une icône par forme et son nom au survol et au focus. Une fois souhaité, le type quitte le plateau et prend sa ligne.
- **Carte archivée** : ni main, ni cadenas, ni plateau.
- **Une seule fonction pure, `cardRailPieces`**, dit pour une étape ses lignes, leurs gestes et son plateau. `Course.vue` la dessine et émet ; la page écrit.
- **La barre des artefacts garde les pièces déposées de l'étape choisie et les outils.** Elle perd « +N attendues » et ses onglets pointillés : le rail dit maintenant ce qui manque, à sa place. Ce qui manque ne se dit qu'à un seul endroit.
- **Le rail cesse d'être une `tablist`**, car une `tablist` ne porte pas les boutons des lignes, des gestes et du plateau. Une étape devient un bouton pressé (`aria-pressed`) qui choisit l'étape de la barre. ↑ et ↓ vont toujours d'étape en étape (carte 523). Les lignes et leurs gestes se prennent à Tab, et le plateau, une barre d'outils, se parcourt avec ← et →.

Pourquoi : on demande là où l'artefact prend place, et la barre ne disait pas ce qui manque. Au verdict de la carte 536, le Directeur a jugé le prototype meilleur. Le prix : une pièce déposée se lit deux fois, en ligne au rail et en onglet dans la barre, comme en focus avant la carte 523. Le test `536:T3 the rail draws under each stage its pieces, then its tray; the stages are pressed buttons, not tabs` (`Course.test.ts`) le tient.

*Amendement de la carte 561 (2026-12-17) : une prise de repli ne rend jamais la barre latérale.* La coque et sa part épinglée ne changent pas. `useSidebarClaim` replie la barre quand la page arrive (`wide`) ou quand sa condition devient vraie (`railWide`, le rail en colonne). Quand la page part ou que la condition retombe, la prise rend la main, jamais le pli : seul le geste du Directeur (le bouton ou son raccourci, `sidebarToggle`) rouvre la barre. Le repli n'est toujours pas mémorisé : un rechargement complet repart du choix du Directeur. Le propriétaire de la prise (`sidebar-owner`) reste : d'une page qui replie à la suivante, le dépliage du Directeur tient, et une page qui replie, venue d'une page qui ne replie pas, replie de nouveau. Le Plan suit la même règle : fermer sa conversation laisse la barre repliée. La phrase « est rendue » de l'amendement de la carte 539 tombe.

Pourquoi : c'est la règle de la carte 532, étendue à la barre latérale. Une barre qui se rouvrait seule reprenait la place que la page venait de quitter : au retour d'une carte, le board se décalait sous le pointeur, puis, à 1200 px, son rail se repliait. Le prix : après une carte, la barre reste repliée jusqu'au geste du Directeur. Les tests `561:C1` à `561:C6` (`layout-shift.e2e.test.mjs`, `useShell.test.ts`, `Page.test.ts`) tiennent cette règle. Il reste une dette, hors de cette carte : `useBoardDockedTalk` écrit encore `sidebar-squeezed` directement, et rouvre la barre en partant. C'est la voie que l'amendement de la carte 459 écartait.

*Amendement du 2026-12-15 : `usePolledRead` gagne `fresh`, pour un lecteur que sa page fige sur sa première réponse.* La part épinglée
s'élargit d'une option facultative de `usePolledRead`, `fresh?: boolean`. `test/nuxt/shell-interface.contract.ts` la fige ;
`app/interface.json` et son compte ne bougent pas, puisque aucun nom n'entre. Une page revue se dessine désormais d'emblée des
dernières réponses que l'onglet a gardées de ses clés, relues aussitôt derrière (`useRead`). Une page qui fige quelque chose sur la
première réponse d'une clé le figerait alors sur le passé : ce que le Directeur a lu (ADR 0102), l'onglet ou la version sur lesquels
une carte s'ouvre, la page d'une liste que son total ramène dans l'adresse. Un tel lecteur passe `fresh` : il ne se dessine que de ce
qu'il a lu, comme avant, et tous les lecteurs d'une même clé le disent. Une extension publiée qui ne le passe pas voit sa page revue
dessinée plus tôt et relue aussitôt ; si elle fige une première réponse, elle passe `fresh`. Après un acte de l'onglet (une écriture
par `useGateway` qui a réussi), une réponse gardée d'avant lui dit l'état que l'acte a changé : la clé laissée avant le dernier acte est
relue avant d'être dessinée, si bien qu'une carte qu'on vient d'archiver ne reparaît pas un instant sur son board.

*Amendement de la carte 596 (2026-12-21) : au serveur, la coque ne lit que son cadre.* La part épinglée ne change pas. `usePolledRead` garde son nom, sa signature et son sens, et `app/interface.json` comme `test/nuxt/shell-interface.contract.ts` restent intacts. La coque change en dedans, et avec elle le rendu du serveur de toutes les pages.

- **Le cadre.** Au serveur, la coque ne lit que ce qu'elle dessine au serveur : le Directeur et sa persona, l'instance (`about`), l'apparence (une palette ou un style tirés d'une bibliothèque, quand ils sont choisis) et les entrées de la barre latérale, c'est-à-dire la liste des boards. `settledReads` n'attend que cela. Le reste est lu dans le navigateur, une fois la page dessinée : les pastilles de l'en-tête, les compteurs de la barre latérale, la mise à jour de Debussy et les raccourcis de l'instance. Les lectures qu'une seule page dessine (l'Accueil, les onglets d'Observabilité) sont faites au serveur pour cette page seulement.
- **`browserReads(make, server = false)`** (`app/composables/useRead.ts`). Une lecture que `make` commence ne se fait pas au rendu du serveur (`server: false` de Nuxt), sauf quand `server` est vrai, c'est-à-dire quand la page montrée la dessine. Le mot va là où se prend la décision : dans le layout, pour ce qui sert une seule page ; dans la couche, pour une lecture qui n'est jamais du cadre (le compte des boards, le plan de la barre, la mise à jour). Seule une lecture commencée pendant l'appel de `make` est concernée. Comme les noms de la carte 532, `browserReads` relève de l'interface de la coque envers les couches du cœur, et non de la part offerte aux extensions.
- **Ce que le serveur ne lit pas, la coque ne le dessine pas au serveur.** Elle dessine une lecture du navigateur sous `<ClientOnly>` : les outils de l'en-tête sont sous un seul `<ClientOnly>` du layout, alignés à droite pour naître sans rien pousser, et ce que `AppRailLink` tire des compteurs l'est aussi (le badge, qui n'agrandit pas son entrée, puis le nombre de cartes d'un board et la barre de ses états, dont la place est réservée : `room`). Sans cela, une clé que la page lit au serveur (`instance-upkeep` sur `/instance`, `boards-counts` sur un board) arriverait dans le payload, et le navigateur hydraterait la coque sur d'autres données que celles du serveur. Un indice que le cadre suffit à écrire est, lui, dessiné par le serveur (`framed`) : la définition illisible d'un board, le nombre de boards masqués, et la version sous le nom de l'instance. Le retard de mise à jour remplace cette version une fois lu dans le navigateur, sans risque pour l'hydratation tant qu'aucune page ne lit `instance-update` au serveur.
- **Une clé, une lecture par requête.** Au serveur, deux lecteurs d'une même clé partagent la lecture en cours (`dedupe: "defer"` de Nuxt), et le second ne la recommence plus. Avant, Nuxt annulait la première et refaisait l'appel : une carte était lue quatre fois par chargement. Dans le navigateur, depuis #1593 (amendement de la carte 656, 2026-12-23), la première demande d'un lecteur rejoint elle aussi la lecture en cours, sauf si celle-ci est partie avant le dernier acte de l'onglet : ouvrir une carte depuis son board la lit une fois, et non quatre. `useRead` retient pour cela, pour chaque lecture en cours, combien d'actes l'onglet avait faits à son départ ; le partage reste celui de Nuxt (`defer`). Ensuite, une relecture après un acte ou un changement de clé garde la règle de Nuxt (`cancel`), si bien qu'elle ne reprend jamais une lecture partie avant l'acte. Le test « a reader's first ask joins the read under way… » (`useRead.test.ts`) le tient.

Pourquoi : la page d'une carte attendait environ 45 lectures (31 distinctes, ~6,9 s de travail serveur cumulé, carte 576) avant d'envoyer son premier octet, alors que le serveur Python sert aussi la passe du moteur et le rafraîchissement de la console. Il lui en reste 8. Le prix : les compteurs de la coque arrivent un instant après la page, et sur `/instance` la mise à jour aussi.

Quatre voies sont écartées :
- une option `server` sur `usePolledRead` : elle élargit la part épinglée sans désamorcer le piège du payload ;
- un sens nouveau donné à `during` au serveur : un nom épinglé qui changerait de sens pour les extensions ;
- les pastilles de l'en-tête en régions de leur couche : sept fichiers, alors que le layout garde les lectures que l'Accueil lui demande ;
- une mémoire par clé dans `useRead` : cinq lignes pour ce que Nuxt fait en une.

Les tests `596:R1`, `596:R2` (`useRead.test.ts`) et `596:T*`, `596:H1`, `596:D1` (`e2e/ssr-reads.e2e.test.mjs`) tiennent ces règles.

*Amendement de la carte 650 (2026-12-23), qui remplace celui de la carte 536 et modifie celui de la carte 523 : le rail d'une carte dit où elle en est, puis liste ses pièces par groupe.* La coque et sa part épinglée ne changent pas. De la carte 523 restent le rail de 220 px, le même dans les deux modes, et `data-focus` pour seule prise. De la carte 536 restent les gestes sur la ligne (la main demande, le cadenas exige), le refus écrit dessous, et la carte archivée qui n'offre rien.

- **Deux questions, deux dessins.** *Où en est la carte ?* L'avancement le dit en une ligne : un trait par état, un losange avant l'état que sa décision ouvre, et le nom de l'état où la carte se trouve, jamais celui de son étape. Un clic déplie les durées et les passages. *Où est la pièce ?* L'index le dit, dessous. Une étape n'est plus dessinée ni choisie.
- **Une pièce se range par le groupe que déclare le type de carte**, dans l'ordre du type, `[artifacts] first` en tête de chaque groupe. Un type qui ne déclare aucun groupe (`grouped` faux) donne une seule liste, sans titre. Sur un type qui en déclare, une pièce sans groupe se range sous l'état où on la dépose, comme le domaine la range ; une pièce libre, ou qu'aucune entrée ne demande, va dans le groupe sans nom, le dernier, sous le titre « Autres », ou sans titre s'il est seul. Le parcours décide toujours quelles pièces la carte doit ou peut demander, plus où elles se rangent (ADR 0025, D4 quinquies).
- **Une seule fonction pure, `cardPieces`, dit où est une pièce.** Une pièce déposée, ou que le parcours place, y figure une fois et une seule, en ligne ou en proposition ; une pièce dont la carte est dispensée n'y figure pas. Le rail, les barres, `[` `]` et l'onglet d'ouverture la lisent : aucun ne range de son côté. Le Diff est un outil, et sort du compte.
- **Au pied de chaque groupe, une petite ligne** offre les seules pièces facultatives de ce groupe dont la carte n'a pas d'étagère. Une fois demandée, la pièce prend sa ligne dans le même groupe.
- **« À vous N » ne compte que l'attendu** : une réponse, une décision, une question. C'est un bouton qui mène à l'attente suivante, comme la touche `n`, et chaque ligne attendue porte son repère. Une pièce nouvelle ou un message non lu porte une pastille et ne compte pas.
- **Le rail est une région, `CardPiecesRegion`** (D3). Elle reçoit la carte, l'onglet ouvert et ce que seule la page sait (`news`) ; elle n'émet que l'onglet. Elle lit la carte sous la clé de la page et fait elle-même les gestes de demande. `CardDashboard` lui laisse un slot, `rail`, et perd `asking` et l'événement `rail`.
- **La barre de la carte ne répète pas l'index.** Elle (`CardBar`) garde « Échange », les outils, et le nom de la pièce ouverte, avec sa place parmi les pièces déposées et ses deux flèches. La page plein écran, qui n'a pas de rail, garde les pièces en onglets, par ces mêmes groupes (`CardArtifactBar`).
- **À 900 px et moins, l'index se replie sous « Pièces N »**, et « Échange » ne se lit plus que dans la barre, avec son repère. Sur l'Échange, tout le rail se replie derrière un bouton, « Parcours », pour laisser l'écran au fil : un pli en place, pas le popover que la carte 523 a retiré. Le seuil est en CSS, sans mesure en script.

Pourquoi : le rail mêlait l'avancement et le rangement. Une PR se lisait sous « Plan », parce que le parcours la plaçait dans cette étape ; une pièce déposée hors du parcours n'avait pas de ligne ; une pièce attendue se lisait à trois endroits. Le prix : le rangement vaut ce que vaut le fichier du board, et un type de carte sans groupe n'a qu'une liste ; `[` et `]` ne passent plus par le Diff.

Deux voies sont écartées :
- garder les pièces sous les étapes et ne vider que la barre : la PR resterait sous « Plan » ;
- nommer les étapes d'après les colonnes du board : les deux coupes ne coïncident pas (sur le board Debussy, `validation` est dans la colonne Livraison et dans l'étape Plan).

Les tests `650:C1` à `650:C11` tiennent ces règles : `cardPieces.test.ts` et `Pieces.test.ts` (le rangement et les lignes), `cardCourse.test.ts` et `Progress.test.ts` (l'avancement), `cardForYou.test.ts` et `PiecesRegion.test.ts` (« À vous »), `Bar.test.ts` (la barre de la carte), `ArtifactBar.test.ts` (celle de la page plein écran, dans l'ordre du rail). Les replis sont tenus par l'e2e `650:C10` (`sessions.e2e.test.mjs`, l'index à 390 px) et par les cas `UX 32` de `card-page.e2e.test.mjs` (« Parcours »).

*Amendement de la carte 671 (2026-12-25) : la coque porte le mouvement.* La part offerte aux extensions ne change pas : `app/interface.json` et `test/nuxt/shell-interface.contract.ts` sont intacts. Les relations d'une carte glissent et envoient des billes ; le réseau d'une journée, que la couche board dessinera (tickets T3 et T4 de la carte), fera de même. La boucle d'images et ses courbes passent donc de la couche card à la coque. Rien ne change à l'écran.

- **`useFrames(step, { reduced? })`** (`app/composables/useFrames.ts`) rend `kick` et `calm`. La vue donne `step(now, dt)`, qui dessine une image et dit si quelque chose bouge encore ; elle appelle `kick` quand il y a de quoi bouger. Le reste est caché : une seule boucle par appel de `useFrames`, même après deux `kick` ; aucune image demandée au repos ; un `dt` de 16 ms à la première image et de 50 ms au plus, pour qu'un onglet qui revient ne fasse pas de saut ; l'annulation au démontage.
- **`calm` dit le mouvement réduit** : la valeur de `reduced` quand la vue en donne une, sinon le réglage du système. Sous `calm`, `kick` ne démarre rien, et la vue lit `calm` pour dessiner sa version immobile.
- **`utils/motion.ts`**, pur, porte les courbes et les durées de ce mouvement : `easeOut`, `glideStep` (l'ancien `cardGlideStep`), `SPARK_MS` (la durée d'une bille) et `WAVE_DELAYS` (le départ des deux ondes à l'arrivée).
- **Un présentateur peut appeler `useFrames`**, comme `useWidth` : il ne lit ni n'écrit rien hors de ce que la vue dessine. Il entre dans `PURE_COMPOSABLES` (`test/vue-hooks.mjs`).
- **La coque ne sait pas ce qui bouge.** Les places, ce qui vole et les durées propres à une vue restent dans cette vue. Une boucle qui ne dessine pas un mouvement vers le repos garde la sienne : le curseur du rejeu (`RelationsReplay.vue`), l'attente de la fin d'un défilement (`CardTile.vue`).

Pourquoi : sans cela, la couche board recopierait la boucle, ou emploierait un nom privé de la couche card. Le prix : la coque porte ces noms avant leur second usage ; si le réseau ne se construit pas, ils retournent dans la couche card.

Ces règles sont tenues par `useFrames.test.ts` (l'arrêt au repos, une seule boucle, l'annulation, le mouvement réduit), `motion.test.ts` (les courbes) et `Relations.test.ts`, dont le ticket ne change aucune ligne.

**D2. Une brique déclare une interface ; le reste lui est privé, même quand Nuxt l'auto-importe.** `layers/<brique>/interface.json` liste
les noms qu'une autre couche a le droit d'employer : les adresses de la brique (`cardPath`…), les régions qu'elle offre
(`SessionConversationRegion`) et les présentateurs qu'elle offre (`SessionLink`, `SessionStatus`…). Les types n'y figurent pas : ils
viennent de `gateway.gen.ts`, commun à tous.

`layer-calls` ne devine plus. Il lit le propriétaire de chaque nom dans les cartes que Nuxt écrit (`.nuxt/imports.d.ts`,
`.nuxt/components.d.ts`), celles que `test/vue-hooks.mjs` lit déjà, et refuse le nom d'une autre couche absent de son interface.
`SHARED_COMPONENTS` disparaît : l'interface de session le remplace. Une route de la passerelle n'est relayée que par la couche
de sa brique.

L'interface de départ est celle qu'on mesure aujourd'hui :
- session : `sessionPath`, `isOngoing`, `buildChat`, `buildPairs`, `pairIndex`, `SIZES`, `sessionTalkHead`, `useChatWho`, ses composants ;
- card : `cardPath`, `cardTabPath`, `cardArtifactUrl`, `cardFileUrl` ;
- board : `boardPath`, `boardIcon`, `boardFilterQuery`, `toPull` ;
- agent : `agentPath`, `askLabel`.

Ensuite, une interface ne fait que rétrécir, ou grandit par décision : c'est la règle d'`INTERFACE` côté Python, et c'est son mot
(« surface » est déjà pris : la surface d'écriture, ADR 0081).

*Amendement de la carte 476 (2026-12-12) : une couche peut offrir une lecture.* L'interface d'une couche peut lister un composable à
effets quand ce qu'il lit se dessine hors de la zone de ses régions, dans la page d'une autre couche. Il prend des identifiants et rend
une valeur prête à dessiner. La route, la clé, la période et le moment de la lecture restent cachés, et la route n'est relayée que par la
couche de sa brique. Une région n'y suffirait pas, faute de zone à occuper ; relayer la route dans la couche qui dessine ferait fuir la
brique hors de sa couche.

- **Premier cas : `useCardCloneAlert(board)`**, le point de l'onglet Clone que dessine l'en-tête de la page d'un board. Il rend la phrase
  que dit le point, ou rien. Il lit dans le navigateur, jamais sur le serveur : git peut prendre des secondes, et le serveur ne dessine
  pas de point. L'interface de la couche card passe ainsi de 7 à 8 noms.
- **Il lit après la page, et au plus une fois par minute et par board** (amendement de la carte 656, 2026-12-23). La page lui passe
  `after`, la promesse des lectures dont elle se dessine : c'est la seule part du moment qu'elle est seule à connaître, le reste demeure
  caché. Une page quittée avant que ces lectures aient répondu ne demande rien. Il ne se relit pas de lui-même : revenir sur le board
  dans la minute garde le point sans rien lire, y revenir après relit. Les lectures que la région du clone fait du dépôt par défaut
  tiennent le point à jour et comptent dans cette minute. Pourquoi : la lecture demande git, et partait avant que celles de la page
  aient répondu, à chaque visite. Le prix : au retour sur un board, le point peut avoir une minute de retard. Les tests `656:C4`
  (`useCardClone.test.ts`, `pageSetup.test.ts`) le tiennent.
- **Ce qui le tient** : `lint/interface.test.mjs` pour le compte ; la revue pour la condition, une lecture qui se dessine dans la page
  d'une autre couche.
- **Une dette, hors de cette carte** : `useBoardsApi` (couche board) relaie la route `quality` de la carte
  (`/api/cards/board/{id}/quality`).

**D3. La région est le module profond d'une zone de page.** Elle se compose d'un composant `components/<brique>/<Nom>Region.vue` et de
son composable `use<Brique><Nom>`. L'ADR 0014 D6 devient : *seules une page et une région appellent un composable à
effets ; une région n'appelle que ceux de sa couche et de la coque*.
- *En entrée* : des identifiants (un numéro de carte, l'id d'une session) et ce que seule la page sait, jamais une donnée que la région
  pourrait lire. Ce qui est dans l'URL (`?vue=`, `?lecture=`, `?decide=`), la région le lit elle-même, par un composable de sa couche.
- *En sortie* : presque rien, seulement ce qu'elle ne peut pas faire seule. Elle lit, relit, agit, et navigue par les adresses de sa
  brique ou de l'interface d'une autre couche.
- *Caché* : les clés et les périodes de lecture, `when`, `during` et `outside`, les brouillons et le `sessionStorage`, `busy` et
  `failure`, les relectures après un acte, les actes de ses commandes.
- *Partagé entre les régions d'une page* : la clé de lecture, l'URL, et la clé d'un état que garde le navigateur (`useState`, déclaré dans
  le composable de la couche qui l'écrit, rempli au montage et jamais au rendu serveur). Ni magasin, ni `provide`/`inject`.
- *Rendu serveur* : la région attend son `ready` dans son `<script setup>`, sous le `Suspense` de `NuxtPage`. Le serveur attend comme
  aujourd'hui.
- *Test* : on la monte avec la fausse passerelle (`test/nuxt.ts`) et on la teste par son interface. On lui donne des identifiants ; on
  observe ce qu'elle dessine et ce qu'elle demande à la passerelle. Le chargeur lui fournit les composables à effets qu'il refuse à un
  présentateur.

*Premier exemple, la conversation* : `<SessionConversationRegion :session :send />`. Les six copies s'appuient sur elle. `useCardTalk`,
`useCardJoin`, `useBoardSessionChat` et `useSessionThread` deviennent ses usagers ; `useBoardSteward` et `useAgentConversation` ne gardent que le choix du
fil (le prendre, en commencer un, le renommer, le clore) : le board et l'agent dessinent la tête du fil et placent la région. `send(text,
files)` est la route du propriétaire : celle du responsable de la carte, du steward du board, de l'agent, ou les messages d'une session.
Cette couture a quatre adaptateurs, ce qui la justifie (*Frugal*).

*Second exemple, la carte.* Ses onglets et ses bandeaux deviennent des régions :
- `CardTalkRegion`, posée sur la conversation ;
- `CardDiffRegion`, et `CardDiffTallyRegion`, son décompte dans l'onglet Diff de la barre des artefacts (carte 523). Toutes deux lisent
  `card-diff-<n>` et le vu `card-diff-seen` (carte 332) ;
- `CardVerdictRegion` ;
- `CardFeedbackRegion`, que dessinent la page de la carte et celles des artefacts (deux usagers) ;
- `CardTimelineRegion`, la chronologie et le coût ;
- `CardRelationsRegion`.

`useCardPage` disparaît ; la page ne garde que l'onglet (`?vue=`), les miettes et la liste de ses commandes.

**Amendement (carte 346, T0) : le choix du fil entre dans la couche session.** Prendre un fil, en commencer un, viser le bon et
montrer celui qu'un premier message fait naître quittent `useAgentConversation` et `useBoardRecruits` pour `useSessionChoice`, un
composable sans effet que la couche session liste dans son `interface.json`. Il vit chez le propriétaire, pas dans `SessionTalkPane` :
le tiroir démonte son contenu à la fermeture, et le panneau d'une recrue à chaque onglet. Le fil choisi doit leur survivre, comme le
brouillon de `useSessionTalk`. `useBoardSteward` garde le sien : son fil par défaut est la session du steward, et il se parcourt au
clavier (le mode évolution, troisième raison, a disparu avec la carte 669). Usagers : l'agent (conversation et discussion), la recrue d'un board, la recrue du plan.

*Amendement de la carte 596 (2026-12-21) : une région annexe lit dans le navigateur et n'est pas attendue.* Une région annexe est une région sans laquelle sa page se lit : la place d'une carte dans sa colonne, ou ce qui attend sur son board. Elle lit dans le navigateur (`browserReads`, amendement de D1 de la carte 596) et n'attend pas son `ready`. Elle dessine une place réservée de sa taille jusqu'à la réponse, si bien que ni le rendu du serveur ni une navigation ne l'attendent. Une région qui porte le contenu de la page, comme le bandeau de verdict et ses décisions, attend toujours la lecture de sa page, et celle-là seulement. `CardVerdictRegion` n'attend donc plus ni la colonne ni ce qui attend sur le board, qu'elle ne consulte qu'au moment de décider ; un verdict rendu alors que l'une de ces deux réponses manque encore mène à la première carte du board qui attend, comme le prévoit la carte 497. Une région annexe dont la clé peut être lue au serveur par sa page se dessine sous `<ClientOnly>`, pour la raison que donne D1. Premiers cas : `CardColumnRegion`, et ce qui attend sur le board, que lit la page d'une carte. Précédent : `useCardCloneAlert` (D2, carte 476), qui ne lit jamais au serveur. La ligne *Rendu serveur* de D3 se lit désormais : « la région attend son `ready` dans son `<script setup>`, sous le `Suspense` de `NuxtPage`, sauf une région annexe (carte 596) ». Les tests `596:C1` (`ColumnRegion.test.ts`), `596:V1` (`VerdictRegion.test.ts`) et `596:B1` (`e2e/ssr-reads.e2e.test.mjs`) tiennent cette règle.

*Amendement de la carte 669 (2026-12-25) : une région peut entourer un présentateur de sa page, et ne lire que sur un geste.* `BoardEvolveRegion` porte la demande d'évolution d'un board (ADR 0101), libre ou d'après ses dernières cartes terminées. Elle remplace le mode évolution du panneau du steward.

- **Son interface** : `id`, `name`, `post`, et un slot de trois noms autour de `BoardMore`, le menu « ⋯ » : `evolution` (ce que le menu dessine), `opened` et `begin` (ce qu'il annonce). Elle cache, avec `useBoardEvolve`, la lecture, les deux dialogues, leurs brouillons, les refus et la navigation vers la carte créée. Les deux pages d'un board l'emploient.
- **Pourquoi un slot** : le menu porte aussi des actes de la page (configurer, copier l'id, supprimer), et la liste des boards le dessine sans demande d'évolution. Il reste donc un présentateur, que la page place ; sans la prop `evolution`, il ne change pas. Précédents : `BoardRoutineCardsRegion`, `SessionNowRegion`.
- **Elle ne lit que sur un geste** : `during` vaut « le menu ou un dialogue est ouvert ». Rien n'est lu au serveur ni à l'arrivée sur la page. Elle n'a donc ni `ready` à attendre ni place à réserver, ce qui la distingue d'une région annexe (carte 596).
- **Ce qui disparaît** : `useBoardEvolution`, `BoardStewardEvolutions` et `useEvolution().tell`. `useBoardSteward` ne choisit plus que le fil du steward, comme D3 le voulait. On parle au handler d'une demande sur sa carte, où mène chaque demande ouverte du menu.
- **D4** : `BoardSteward` passe de 31 à 24 dans `WIDE`. Il reste une dette, 4 entrées au-dessus de la borne.
- **Ce qui le tient** : `EvolveRegion.test.ts` (`669:C2`, `669:C3`, `669:C6`, et aucune lecture avant l'ouverture), `More.test.ts` (`669:C1`), `Steward.test.ts` (`669:C7`), `debussy/narrow-interface` pour le compte.

**D4. Un présentateur reste un présentateur, et son interface est bornée.** Il reçoit des props, émet des événements, n'a aucun effet.
S'y ajoute une borne : 20 entrées au plus, props, `v-model` et événements compris (`debussy/narrow-interface`). La médiane est à 4 ; la
borne ne laisse que huit dettes : Dashboard 94, ArtifactPage 46, Rail 39, StewardsPanel 32, Steward 27, Talk 25, TalkPane 25, le Rail
de l'agent 24. Elles
entrent dans `WIDE` avec leur compte, une liste qui ne peut que rétrécir. Un présentateur qui dépasse 20 est une région pas encore
coupée, ou deux présentateurs en un.

**D5. Le modèle pur se range par concept, pas par brique.** Un util est le modèle d'une région ou d'un concept et porte son nom
(`cardDiff.ts`, comme le font déjà `cardRelations.ts` et `cardRings.ts`) ; ce n'est jamais le tiroir d'une brique. `cards.ts` et
`boards.ts` se vident à mesure que leurs régions partent, dans les tickets de ces régions et pas dans un ticket à part. Aucune garde :
un compte d'exports serait arbitraire, c'est la revue qui tient la règle. Ce rangement n'apporte aucune règle métier à la console
(AGENTS.md, *A domain rule is computed once, in its brick*). Une région chargée de calculs signale qu'il manque une vue à la brique.

**D6. Une page compose.** Elle traduit la route en identifiants, déclare sa meta (miettes, commandes, `wide`), dessine `<AppPage>` et y
place régions et présentateurs. Elle ne coordonne que par l'URL. Pas de garde à elle : une page qui lie 70 noms à un composant bute
déjà sur la borne de D4.

**D7. Les mots.** Ceux de la console entrent au glossaire avec cette décision (`docs/GLOSSARY.md`, section *Console*) : coque,
couche, interface, page, région, présentateur, relais, lecture, acte, commande, adresse, cadre, modèle pur, module profond.
« Orchestrateur » quitte la console : c'est l'ancien mot du handler (ADR 0073), et « une page ou une région » le dit sans lui. La
garde `test_the_core_says_handler` perd du même coup l'exception qu'elle fait à la console (`PAGE_SENSE`).

*Amendement du 2026-12-23 : un clic répond tout de suite.* La part épinglée ne change pas. Nuxt garde la page quittée, et sa route, jusqu'à ce que la suivante ait lu de quoi se dessiner. Ce choix tient, puisque rien n'arrive après la page ; mais sous charge, un clic ne donnait rien pendant des secondes. Trois règles le complètent, toutes dans la coque.

1. Dès le clic, la barre latérale et le fil d'Ariane vont à la page demandée (`useArrival`, que le layout lit au lieu de `useRoute`).
2. Passé 120 ms, le cadre de la page à venir (`AppArrival` : son nom, des lignes immobiles) couvre la page quittée. Une page qui vient plus tôt se dessine sans cadre, pour ne pas changer l'écran deux fois.
3. Dans le navigateur, la porte (ADR 0027) n'est plus demandée avant chaque page : une réponse « oui » vaut jusqu'au premier 401, qui mène déjà à la porte (`useGateway`). La passerelle reste seule à garder les données.

*Amendement du 2026-12-23 : une longue liste ne dessine que ce qui est près de l'écran.* Une tuile de board (`BaseNearTile`) est entière quand elle est parmi les premières de sa colonne ou près de l'écran (800 px). Un clic sur « Suit » les dessine toutes, pour que la page ne bouge pas pendant qu'elle défile vers la carte. Les autres ne montrent que leur titre, un lien : la recherche du navigateur et le clavier trouvent toujours chaque carte. Une tuile dessinée le reste. Le rail d'un board montre les huit premières cartes d'un groupe qui attend, et les autres à la demande ; le compte du groupe les dit toutes. Écarté : la liste virtuelle, qui retire de la page ce qu'elle ne montre pas, donc de la recherche du navigateur et du parcours au clavier. Tests : `NearTile.test.ts`, `Columns.test.ts`, `Line.test.ts`, `useArrival.test.ts`.

*Amendement du 2026-12-23 (ADR 0126) : une page dit ce qu'elle lit d'abord, et n'est construit que ce qui se voit.* La part épinglée ne change pas. D6 : la méta d'une page gagne `reads`, les lectures dont se dessine son premier écran, que le serveur demande dès qu'il sait quelle page il dessine, et le navigateur dès que le lecteur s'arrête sur un lien. D1 : `<NuxtLink>`, `<UButton>` et les cinq composants de Nuxt UI qui ouvrent quelque chose sont désormais ceux de la coque, sous les mêmes noms. Une longue liste reste entière dans la page, mais se dessine depuis son début puis par tranches (`fromTop`). Les tuiles entières d'une colonne se comptent sur la hauteur d'un écran, tous ses états ensemble (`wholeAtOnce`), et non plus état par état. L'Accueil se dessine au serveur. Le serveur dessine aussi ce que montre la vue demandée d'une page, que l'amendement de la carte 596 laissait au navigateur : le document, le diff et les chiffres d'une carte, l'onglet d'un agent, les listes d'une vue de la Bibliothèque, qui parle dans une session, le clone d'un board. Il n'attend que 80 ms (`soon`) celles de ces lectures qui touchent des fichiers, git ou le réseau, et le navigateur lit alors comme avant.

*Amendement du 2026-12-24 (ADR 0126), qui remplace, de l'amendement de la carte 596, le cadre (D1) et la région annexe (D3) : le serveur dessine la coque entière.* La part épinglée ne change pas. Le serveur lit et dessine aussi les outils de l'en-tête, les comptes de la barre latérale, la version et la mise à jour de Debussy, les icônes du rail replié et le fil d'Ariane avec ses noms. Il demande tout cela une fois chacun, derrière les lectures de la page (`plugins/first.server.ts`), et ne l'attend que 80 ms (`soon`) : ce qui a tardé est lu par le navigateur, dans la place qui lui est gardée. Une région annexe se lit de même au serveur (la place d'une carte dans sa colonne, ce qui attend à côté d'elle) ; dans le navigateur, une navigation ne l'attend toujours pas. Dans la coque, `<ClientOnly>` n'entoure plus que les panneaux qu'un geste ouvre, et `browserReads` ne sert plus qu'à ce que la vue demandée ne montre pas. La carte 596 avait écarté ces lectures parce qu'une page en attendait 45, pour 6,9 s de travail ; les réponses gardées (ADR 0126, D4) les donnent en quelques millisecondes. `596:T1a`, `596:T1b`, `596:T3` et `596:N2` tiennent la nouvelle règle.

## Le chemin

Des tickets verticaux, chacun livrable seul (800 lignes au plus, suite rapide verte) :

| # | Ticket | Ce qui change |
|---|---|---|
| T1 | L'interface déclarée | Les 8 `interface.json` (l'état mesuré) ; `layer-calls` lit les cartes de Nuxt ; `lint/interface.test.mjs` épingle les comptes. Le comportement ne change pas |
| T2 | La région admise | AGENTS.md et l'amendement de 0014 D6 ; `components-present` exempte `*Region.vue`, et une région n'appelle que sa couche ; le chargeur de test monte une région ; `narrow-interface` et `WIDE` |
| T3 | La conversation, une seule fois | `SessionConversationRegion` et son composable, dans la couche session. Premier usager : le panneau des recrues (`useBoardSessionChat` disparaît) |
| T4 | L'Échange de la carte | `CardTalkRegion` et la conversation rejointe depuis l'étoile, sur T3 ; `useCardTalk` et `useCardJoin` disparaissent |
| T5 | Les fils du board et de l'agent | `useBoardSteward` et `useAgentConversation` ne gardent que le choix du fil ; les routes de session quittent leurs relais |
| T6–T10 | La page d'une carte | Une région par ticket : diff, verdict, revue en attente, chronologie et coût, étoile. Chacune fait baisser le compte de `Dashboard` dans `WIDE` |
| ensuite | Board, agent, le reste | Au fil de l'eau : une carte qui touche une zone commence par la couper en région |

**Le coût.** Une dizaine de tickets. La couche card, la plus grosse, va bouger pendant que des cartes y travaillent : il faut s'attendre
à des conflits avec les piles en cours. Le Directeur ne verra rien changer. Le principal risque technique est l'hydratation : c'est quand
des régions attendent leurs lectures dans un `Suspense` imbriqué que le rendu du serveur et celui du navigateur peuvent diverger.
`usePolledRead` le gère déjà (`getCachedData`, `settledReads`), et l'e2e de chaque page migrée le vérifie.

**Le gain.** Changer un onglet ne touche plus que sa région, un ou deux fichiers au lieu de cinq. La conversation n'est écrite qu'une
fois. L'orchestration se teste en unitaire et plus seulement par l'e2e. L'interface d'une couche devient une liste épinglée, comme côté
Python.

## Ce qui reste ouvert : à trancher par le Directeur

1. **Admettre la région, et amender l'ADR 0014 D6 en ce sens.** Recommandation : oui. C'est la seule façon de supprimer les passe-plats
   sans casser la règle des présentateurs.
2. **Un suffixe `Region` plutôt qu'un dossier.** Recommandation : le suffixe, parce qu'en lisant le gabarit d'une page on voit tout de
   suite quelle pièce lit.
3. **Une interface épinglée par couche** (`interface.json`) plutôt qu'une simple règle de lint appuyée sur les cartes de Nuxt.
   Recommandation : l'interface, qui transpose la règle `INTERFACE` du Python.
4. **L'ordre.** Recommandation : T1 à T5 dans une carte dédiée (la conversation est le plus gros gain), T6 à T10 dans une seconde, le
   reste au fil de l'eau.
5. **La borne de D4.** Recommandation : 20.

Hors décision, un point à surveiller : `usePolledRead` offre déjà deux façons de lire sous condition (`when` et `during`). Si une
troisième apparaît, ce sera l'option de trop.

## Options écartées

- **Un magasin (Pinia).** Ce serait une seconde source de vérité. Le cache de `useAsyncData` par clé et l'URL jouent déjà ce rôle ; un
  magasin recopierait la passerelle en accesseurs, ce qui en ferait un module mince.
- **`provide`/`inject` de la page vers ses régions.** On ne verrait plus d'où vient une donnée. On le réserve à la coque (`REWORD`, le
  rail).
- **Renoncer à l'auto-import** (imports explicites, dossiers par fonctionnalité). Cela cacherait autant que l'interface déclarée, mais il faudrait
  toucher chaque fichier, et on perdrait le confort de Nuxt. À reconsidérer si l'interface ne tient pas.
- **Une couche Nuxt par fonctionnalité.** Une couche est une brique, le miroir du domaine (ADR 0014). Des sous-couches multiplieraient
  les configurations, les catalogues et les préfixes.
- **Garder la règle et tester les pages.** Le passe-plat resterait, et les tests figeraient l'aiguillage au lieu du comportement.
- **Des composants serveur (îlots).** Un îlot n'est pas réactif, et la console relit sans cesse.

## Les gardes

| Règle | Ce qui la tient |
|---|---|
| Une couche n'emploie d'une autre que son interface | `debussy/layer-calls`, sur les cartes de Nuxt |
| Une interface ne grandit que par décision | `lint/interface.test.mjs` (comptes épinglés) |
| Une couche n'offre une lecture que pour la page d'une autre couche | la revue |
| Une couche d'extension n'emploie de la coque que sa part offerte | `debussy/layer-calls` (mode extension) |
| La part offerte ne change que par décision | `lint/interface.test.mjs`, `test/nuxt/shell-interface.contract.ts` |
| Seules les pages et les régions ont des effets ; une région ne sort pas de sa couche | `debussy/components-present`, `debussy/region-layer` |
| Un présentateur a 20 entrées au plus | `debussy/narrow-interface`, avec `WIDE` qui ne fait que rétrécir |
| Un util par concept | la revue |
| Une région se teste par son interface | le chargeur de test (`test/vue-hooks.mjs`), la revue |
| Au serveur, la coque ne lit que son cadre ; une clé une fois par requête | e2e/ssr-reads.e2e.test.mjs (lectures comptées, hydratation) |
