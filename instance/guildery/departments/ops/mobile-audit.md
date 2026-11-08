# Audit mobile de la console, écran par écran (proposition 2026-10-04-d2)

Mesuré le 2026-10-04 (passage 11:19–11:27 Paris) par `node bin/lib/mobile-audit.mjs`, sur un
**instantané** de l'état réel servi par une console jetable (jamais le home vivant : voir
*Méthode*). Chromium (headless shell 1234) **et WebKit 26.5** (Playwright 1.62.1), à 390×844 et
360×780, `isMobile`, échelle 2. Release auditée : 1.3.11 (la plus fournie en issues et PRs),
archive : 1.3.10. Rien n'a été cliqué qui écrive : 0 requête non-GET partie, journal UX coupé.

Captures et `audit.json` (git-ignorés, sur FastData) :
`/media/jcbianic/FastData/jcbianic/guildery-cache/mobile-audit-home/home/runtime/mobile-audit/2026-10-04T09-19-43/`,
une par écran, moteur et largeur : `<id>-<moteur>-<largeur>.png` (ex. `release-grill-chromium-390.png`).
Les pages de plus de 8000 px sont capturées sur leurs 8000 premiers px (13 écrans sur 26).

## Ce qui est compté

- **Débordements** : `html,body{overflow-x:hidden}` neutralisé, les éléments les plus extérieurs qui
  dépassent le bord de l'écran sans être dans un conteneur qui défile. Aujourd'hui, au téléphone,
  ils sont **coupés** (illisibles), pas défilables.
- **Cibles < 44 px** (côté le plus court, Apple HIG) hors liens dans une phrase (exception WCAG),
  dont **< 24 px** (WCAG 2.5.8 AA).
- **Texte < 12 px** (éléments).
- **Défilements imbriqués** : un défilement vertical dans une page qui défile déjà.
- **Premier contenu utile** : où commence le contenu de l'écran sur le premier écran, une fois la
  page arrivée (elle se positionne seule sur une release). Pas compté dans le total.
- **Total** = débordements + cibles < 44 + textes < 12 + défilements imbriqués (ce qu'une correction
  doit ramener à 0). **Gravité** = par *mécanisme* (une même règle CSS répétée compte une fois) :
  5 × débordement + 3 × défilement imbriqué + 2 × cible < 24 + 1 × cible 24–43 + 1 × texte < 12.
- **Usage** : journal UX de l'instantané (`memory/log/ux`), fenêtre de 7 jours, qui ne couvre en fait
  que du 2026-10-02 23:34 au 2026-10-04 10:40 (2041 événements). Minutes vues sur mobile ; pour le
  tiroir, les ouvertures ; pour l'État et le menu, les clics sur leur bouton d'en-tête.
  Poids = min mobile + 0,1 × min desktop (+ 0,5 par ouverture, 0,25 par clic), plancher 0,1.

Totaux, 26 écrans mesurés :

| moteur, largeur | total | débordements | cibles < 44 | dont < 24 | texte < 12 | défilements imbriqués |
|---|---|---|---|---|---|---|
| chromium 390 | 4752 | 16 | 2565 | 1410 | 2166 | 5 |
| chromium 360 | 4757 | 25 | 2560 | 1409 | 2166 | 6 |
| webkit 390 | 4708 | 18 | 2519 | 1410 | 2166 | 5 |
| webkit 360 | 4710 | 24 | 2514 | 1409 | 2166 | 6 |

WebKit et Chromium concordent à quelques unités près (WebKit : ~45 cibles < 44 en moins, 18
débordements contre 16 à 390). Le passage de 390 à 360 px ajoute surtout des débordements (Grill
7 → 13, Usine 1 → 3).

## Classement : usage mobile × gravité

Sortie du script (pire moteur/largeur de chaque écran) :

| # | écran | score | poids d'usage | gravité | total |
|---|---|---|---|---|---|
| 1 | Usine › Chantiers | 659,9 | 38,82 | 17 | 30 |
| 2 | Auto-amélioration › Tableau | 639,2 | 53,27 | 12 | 22 |
| 3 | Release N › Grill | 500,4 | 8,34 | 60 | 636 (chromium 360) |
| 4 | Tableau › tiroir d'une carte | 303,8 | 20,25 | 15 | 42 |
| 5 | Releases › En cours | 290,1 | 9,67 | 30 | 185 |
| 6 | Release N › Construction | 205,5 | 6,85 | 30 | 185 |
| 7 | Release N › Cadrage | 112,7 | 2,21 | 51 | 245 |
| 8 | Release N › Revue | 53,6 | 1,14 | 47 | 371 |
| 9 | Menu de la marque | 28,8 | 3,6 | 8 | 33 |
| 10 | Conversation | 25,9 | 1,62 | 16 | 1660 |
| 11–26 | Labo 25,4 · État 22,1 · Mise au carré 17,5 · Décisions 13,3 · Départements 11,2 · Démos 10 · Analytics 8 · carte d'une release 6,6 · Livraison 3 · Archives 2,1 · une archive 2,1 · Activité 1,9 · page département 1,7 · Journal 1,3 · Comités 1,2 · connexion 0 | | | | |

À lire avec deux réserves : l'Usine est 1re surtout par ses 366,2 min **desktop** (32 vues, médiane
6,2 s : un onglet laissé ouvert) ; sur mobile, 7 vues, 2,2 min. Et la gravité ne compte pas le
premier contenu : la Conversation, 10e, ouvre son dernier message à 156 333 px du haut.
Cartes proposées à AIOps, une par mécanisme, dans cet ordre :

1. **Cibles des listes de release** (M1) : liens `#issue` 34–54 × 15–20 px et « Discussion privée »
   24 × 18 px, ×29 chacun, sur Releases et ses six étapes, Démos, Départements (110 des 181 cibles
   < 44 de Releases sont sous 24 px).
2. **Grill sur mobile** (M2 + M3 + M4) : débordement « intégrée », fil de 50 854 px dans une boîte de
   539 px, étape sous la ligne de flottaison.
3. **Tableau : les cartes d'abord** (M8) et cibles du tiroir (M11).
4. **Débordements de code et de tableaux** (M5, M6) : Usine, Labo, Analytics, Cadrage, Activité,
   Archives : les 16 débordements à 390 px.
5. **Conversation ouvre en bas** (M7), hors classement par le score mais le pire premier contenu
   mesuré.

## Les écrans

Valeurs chromium 390 sauf mention ; « usage » = mobile (desktop) sur la fenêtre UX.

### Releases › En cours
Usage : 15 vues, 5,2 min, médiane 12,7 s (desktop 44,7 min). Total 185 (360 : 185 ; webkit 181) :
0 débordement, 181 cibles < 44 dont 110 < 24 (`a` « #2077 » 54 × 20 ×29, `button.talk`
« Discussion privée » 24 × 18 ×29, `a` « #1955 » 34 × 15 ×11, « Bon pour la release » 284 × 40 ×8),
4 textes < 12 (`span.n` 10–11 px, badges), 43 liens en ligne à part. Première release à 234 px
(en-tête 45 px + sous-onglets 107 px + barre GitHub). Page de 10 565 px.
Capture `releases-chromium-390.png`.
- M1 : zone tactile ≥ 44 px pour `.talk` et les liens `#n` des listes (padding + marge négative ≤ 600 px). S.
- M9 : badges `span.n` à 12 px. S.

### Release N (sa carte)
Usage : 0 (desktop 2,2 min). Mêmes défauts que la liste (total 185) ; la page se positionne sur la
carte, son en-tête à 57 px. Capture `release-chromium-390.png`. Corrections : M1, M9.

### Release N › Cadrage
Usage : 0 (desktop 22,1 min). Total 245 (webkit 240) : 1 débordement (`table.list` des issues,
jusqu'à 619 px de large), 204 cibles < 44 dont 125 < 24, 34 textes < 12 (en-têtes de messages
`div.h` 11,5 px, chips « 🔊 écouter » 11 px), 1 défilement imbriqué (`#chat-scope-1.3.11`, 5 350 px
dans 539 px), 2 troncatures. **Contenu de l'étape à 808 px** (360 : 850 px, sous l'écran de 780).
Capture `release-scope-chromium-390.png`.
- M5 : `table.list` dans un conteneur `overflow-x:auto` ≤ 600 px. S.
- M2 : sur mobile, se positionner sur `.steppanel` (pas sur `#rel-<v>`) ou replier l'en-tête de la release. S.
- M3 : fil de l'étape sans hauteur max sur mobile (une seule barre de défilement), ouvert en bas. S.

### Release N › Grill
Usage : 0 sur mobile (desktop 83,4 min, médiane 202 s : l'écran le plus long sur desktop).
Total 630 (360 : 636 ; webkit 625) : **7 débordements** (`b.muted` « intégrée » poussé jusqu'à
441 px ; 13 à 360 px, dont un titre d'issue `span` jusqu'à 368 px), 300 cibles < 44 dont 186 < 24
(« 🔊 écouter » 71 × 32 ×38), 322 textes < 12 (`b` « Toi » et `div.h` 11,5 px ×95, `span.chip.vio`
« grill · q1 » 11 px ×52), 1 défilement imbriqué (`#chat-grill-1.3.11` : 50 854 px dans 539 px).
Étape à 808 px (360 : 850). Page de 16 961 px. Capture `release-grill-chromium-390.png`.
- M4 : la ligne des questions passe à la ligne (`flex-wrap`, `min-width:0`) ≤ 600 px. S.
- M3 : comme Cadrage. S.
- M2 : comme Cadrage. S.

### Release N › Construction
Usage : 4 vues, 5,4 min, médiane 64,3 s (desktop 14,5 min). Total 185, mêmes cibles que la liste
(M1). Le sélecteur `.steppanel` n'existe pas sur cette étape (rendue en pipeline) : premier contenu
non mesuré pour elle. Capture `release-build-chromium-390.png`.

### Release N › Revue
Usage : 0 (desktop 11,4 min). Total 371 : 0 débordement, 256 cibles < 44 dont 163 < 24, 109 textes
< 12 (`code` 11,5 px ×26 : chemins de fichiers), 1 défilement imbriqué (`#chat-review-1.3.11` :
25 508 dans 539 px). Étape à 808 px. Capture `release-review-chromium-390.png`. Corrections : M1, M2, M3.

### Release N › Mise au carré
Usage : 1 vue, 0,5 min. Total 172 (cibles : M1). Étape à 808 px (M2). Capture `release-straight-chromium-390.png`.

### Release N › Livraison
Usage : 0 (desktop 0,8 min). Total 170 (M1). Étape à 808 px (M2). Capture `release-ship-chromium-390.png`.

### Releases › Archives et une archive
Usage : 0 (desktop 0,1 min). Total 78 chacun : 1 débordement (un `span` « notes in-app v1.3.9
/media/jcbianic/… » jusqu'à 560 px : un chemin absolu sans coupure), 73 cibles < 44 dont 69 < 24
(`summary` « Chronologie (15) » 332 × 18 ×10, liens `#n`), 212 liens en ligne. Archive ouverte :
son corps à 147 px. Captures `archives-chromium-390.png`, `archive-chromium-390.png`.
- M6 : `overflow-wrap:anywhere` sur les chemins et `code` ≤ 600 px. S.
- `summary` des archives à 44 px de haut. S.

### Décisions
Usage : 2 vues, 1,2 min, médiane 66,2 s. Total 18 : 10 cibles < 44 (`button.talk` 43 × 20 ×7, la
marque 36 × 44), 8 textes < 12 (`span.n`). Contenu à 184 px, tient dans un écran (844 px).
Capture `decisions-chromium-390.png`. Corrections : M1 (`.talk`), M9.

### Démos
Usage : 2 vues, 0,7 min. Total 100 : 94 cibles < 44 dont 57 < 24 (`.talk` 24 × 18 ×11, liens `#n`
×23), 6 textes < 12. Page de 21 492 px. Capture `demos-chromium-390.png`. Correction : M1.

### Usine › Chantiers
Usage : 7 vues, 2,2 min (desktop 366,2 min). Total 30 (360 et webkit : 29–30) : **1 débordement à
390, 3 à 360** (`code.small` « cd /media/jcbianic/FastData/… » jusqu'à 564 px), 26 cibles < 44
(liens `#2040` 40 × 16 ×12, « voir le fil » 69 × 40, champs 96 × 42). Contenu à 132 px.
Capture `factory-chromium-390.png`.
- M6 : commandes `code.small` coupées sur plusieurs lignes (`white-space:pre-wrap`, `overflow-wrap:anywhere`). S.

### Usine › Labo
Usage : 11 vues, 2,2 min. Total 69 : 1 débordement (`table.list` des runs, 846 px de large pour
390), 68 cibles < 44 dont 50 < 24 (liens `#2142` ×50, « erreur » 56 × 26 ×12). Capture `lab-chromium-390.png`.
- M5 : la table dans un conteneur qui défile, ou en cartes ≤ 600 px. S.

### Auto-amélioration › Tableau
Usage : **26 vues, 36,1 min, médiane 73,2 s** (l'écran le plus vu sur mobile). Total 22 : 13 cibles
< 44 (`.talk` 43 × 20 ×6, micro 25 × 30, marque 36 × 44, résumé d'en-tête 208 × 40), 8 textes < 12
(`span.n`). **Première carte à 525 px** (360 : 567 px) : le formulaire « Déposer une idée » (286 px)
passe avant les cartes. Capture `board-chromium-390.png`.
- M8 : formulaire replié derrière un bouton sur mobile, les cartes en tête. S.
- M1 / M9 comme ailleurs. S.

### Tableau › tiroir d'une carte
Usage : 24 ouvertures mobile (165 desktop). Mesuré seul (le tiroir couvre l'écran). Total 42 : 23
cibles < 44 dont 8 < 24 (« Carte précédente » 25 × 26, « fil » 31 × 26, « 🔊 écouter » 71 × 32,
chip « Déposées » 76 × 22), 18 textes < 12 (`div.h` 11,5, chip modèle 11 px), 3 troncatures
(titre et sous-titre en ellipse), la barre ‹ › défile de côté (383 px dans 366). Contenu à 84 px.
Capture `drawer-chromium-390.png`.
- M11 : ‹ › et « fil » à 44 × 44. S.
- M9 : en-têtes de message à 12 px. S.

### Auto-amélioration › Activité
Usage : 0 (desktop 0,3 min). Total 240 (360 : 242) : 1 débordement (2–3 à 360 : `code` de chemins
de tests jusqu'à 454 px, un lien markdown brut), 37 cibles < 44 (`summary` « résultat » 175 × 18
×30), **202 textes < 12** (`span.k` 11,5 px ×200, le type de chaque événement). Page de 21 186 px.
Capture `activity-chromium-390.png`. Corrections : M6, M9 (`.ev .k` à 12 px).

### Auto-amélioration › Journal
Usage : 1 vue, 0,2 min. Total 29 : 28 cibles < 44 (les dates de la liste, 100 × 28 ×14, 188 × 28
×10), 1 texte < 12 ; la liste des documents défile de côté (3 713 px dans 364). Capture `journal-chromium-390.png`.
- Boutons de la liste à 44 px de haut. S.

### Auto-amélioration › Analytics
Usage : 1 vue, 0,3 min. Total 48 (360 : 49) : 1 débordement (2 à 360 : `table.list` des erreurs,
543 px ; à 360 la table des onglets aussi, 391 px), 42 cibles < 44 (filtres d'onglet 82 × 18), 1
défilement imbriqué (un `div` de 1 028 px dans 480). Le sous-onglet affiche « suivi coupé ici »
(journal UX coupé pour l'audit). Capture `usage-chromium-390.png`. Corrections : M5.

### Départements
Usage : 1 vue, 1,2 min. Total 60 : 60 cibles < 44 (liens `#1958` 34 × 15, « Discuter » 85 × 26
×11) ; les sous-onglets défilent de côté (1 075 px dans 364). Capture `departments-chromium-390.png`. Correction : M1.

### Une page département (tech)
Usage : 0 (desktop < 0,1 min). Total 45 : 43 cibles < 44 (chips PR 120 × 22 ×9, sous-onglets
119 × 28), 1 texte < 12, 139 liens en ligne. Contenu à 145 px. Capture `dept-chromium-390.png`.
- Chips de PR et sous-onglets compacts à 44 px de haut. S.

### Grill thématique
**Non mesuré** : l'état ne contient aucun grill thématique (`topic_grills` vide). Le script le
mesure dès qu'il en existe un.

### Comités
Usage : 0. Total 31 : 30 cibles < 44 (cases à cocher 15 × 15 ×10, sous-onglets 119 × 28). Tient
dans un écran. Capture `committees-chromium-390.png`.
- Cases à cocher dans un `label` de 44 px. S.

### Conversation
Usage : 0 sur mobile (desktop 16,2 min). Total 1660 : 250 cibles < 44 (« 🔊 écouter » 71 × 32
×225), 1405 textes < 12 (`div.h`/`b` 11,5 px ×368, chip « discord » 11 px ×270). **Page de
157 046 px, dernier message à 156 333 px** (360 : 169 622) : le fil entier est rendu et l'écran
ouvre en haut. Sur desktop `.chat` défile et est placé en bas (`c.scrollTop = c.scrollHeight`) ;
sous 600 px `.chat{max-height:none}` en fait un bloc sans défilement propre, ce placement n'a plus
d'effet. Capture `chat-chromium-390.png` (8 000 premiers px).
- M7 : sur mobile, placer la fenêtre en bas du fil à l'ouverture (`scrollTo` du document). S.
- Ne rendre que les N derniers messages, « plus anciens » à la demande. S.
- M9 : en-têtes de message à 12 px. S.

### Panneau État
Usage : 7 clics mobile sur le résumé d'en-tête. Mesuré seul. Total 27 : 10 cibles < 44
(interrupteurs 46 × 40, « régler » 54 × 26, « Actualiser » 95 × 26), 16 textes < 12 (étiquettes du
graphe SVG 9 px), **1 défilement imbriqué** (le panneau : 1 618 px dans 773, au-dessus d'une page
qui défile). Capture `state-chromium-390.png`.
- M10 : panneau plein écran sous 600 px (comme le tiroir), page derrière verrouillée. S.

### Menu de la marque
Usage : 14 clics mobile. Mesuré seul. Total 32 : 28 cibles < 44 (liens 350 × 32 et 175 × 32 : 32 px
de haut), 4 textes < 12 (`span.n` 11 px). Capture `menu-chromium-390.png`.
- Entrées du menu à 44 px. S.

### Page de connexion
Usage : non mesurable (avant login). Total 0 ; formulaire à 252 px (360 : 220). Rendue avec un login
factice de l'instantané. Capture `login-chromium-390.png`.

## Mécanismes (une carte S chacun)

- **M1** liens `#n` et `button.talk` sous 24 px : Releases et étapes, Démos, Départements, Décisions.
- **M2** étapes de release : contenu à 808 px (390) / 850 px (360, sous l'écran).
- **M3** fils des étapes (Cadrage, Grill, Revue) : défilement imbriqué de 5 350 à 50 854 px dans 539 px.
- **M4** Grill : « intégrée » hors écran (7 à 390, 13 à 360).
- **M5** `table.list` plus large que l'écran : Cadrage, Labo, Analytics.
- **M6** chemins et commandes `code` sans coupure : Usine, Activité, Archives.
- **M7** Conversation ouverte en haut d'un fil de 157 046 px.
- **M8** Tableau : formulaire d'idée avant les cartes (1re carte à 525 px).
- **M9** texte < 12 px : `span.n` 10–11, `div.h` 11,5, chips 11, `.ev .k` 11,5, SVG 9.
- **M10** panneau État : défilement dans une page qui défile.
- **M11** tiroir : ‹ › et « fil » 25–31 × 26.

## Méthode et isolation

- Instantané : `<GUILDERY_CACHE>/mobile-audit-home/home`, clone du dépôt plus l'état copié du home
  vivant (bridge/ hors code de la console, operating/ **sans REMOTE_ON, PAUSE, NO_BUILD**, sautés par
  leur nom sans même un `stat`, instance/guildery/departments/, memory/, instance/guildery/norms/, cartes de runtime/sessions, mailboxes,
  petits fichiers d'état, 200 dernières lignes de tick.log ; ni transcripts, ni stacks, ni TLS, ni
  login ; aucun répertoire au-dessus de 200 Mo). Les chemins absolus du home vivant dans
  `runtime/verify/results` sont réécrits vers l'instantané (sinon la console lisait les logs de vérif
  vivants : vu dans une première trace, 8 lectures seules, corrigé).
- bin/observe, l'ancien `guildery` (supprimé, ADR 0013), bin/voice remplacés par des bouchons ; quota jamais relu (USAGE_TTL_S) ;
  `gh`, `omp`, `claude`, `systemctl`, `curl` factices en tête de PATH. `gh` rejoue un enregistrement
  fait une fois (14 appels réels, 10:45:16–10:45:42, avant tout audit) ; toute écriture refusée.
  Le dépôt produit est un clone partagé dont l'origin ne mène nulle part.
- Console liée à 127.0.0.1 sur un port libre, sous `strace` ; la page de connexion est demandée
  depuis 127.0.0.2.
- Preuve du passage (11:19–11:27) : `gh` 56 rejeux, 0 appel réel, 0 `systemctl`, 0 requête non-GET ;
  trace : **0 accès au home vivant** (ni lecture ni écriture). Côté home vivant : aucun nouvel
  événement ne mentionne l'audit ; aucun fichier d'operating/ créé ou modifié (32 comparés) ;
  REMOTE_ON a disparu à 11:10:51, fermé par la console vivante (`remote.close`, `by: idle`, ouvert
  par le Directeur sur Discord à 10:30:40), jamais touché par la console d'audit (0 accès dans les
  traces).

## Non mesuré

- Safari sur iPhone : WebKit de Playwright est un WebKit Linux (GTK/WPE) en viewport mobile, sans
  barres de Safari, clavier virtuel, zone sûre (`env(safe-area-inset-*)` vaut 0), ni audio (u1).
- Le paysage, les tablettes, le zoom système, le mode sombre (rendu clair par défaut).
- Un grill thématique (aucun dans l'état), la console en pause, l'usine à l'arrêt ou l'accès distant
  ouvert (ces trois fichiers ne sont pas copiés).
- L'usage : la fenêtre de 7 jours ne contient que 1,5 jour de journal UX ; la Conversation, le
  Grill, Archives, Activité n'ont aucune vue mobile dans cette fenêtre.

## Rejouer

`node bin/lib/mobile-audit.mjs` (tout) ou `--screens grill,chat` après une carte, depuis la maison ou
un worktree (son code, même non commité, est celui audité). L'état est recopié à chaque passage ;
`--rerecord` refait l'enregistrement `gh` (quelques points de quota).
