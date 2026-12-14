# Le design system de la console : complet, cohérent, respecté ? Audit du 2026-12-14

Une note de recherche, pas une décision. La base lue est `6ab0d49` de `next`, plus le premier lot de corrections (§2), livré avec cette
note. Les `fichier:ligne` se relisent sous `core/console/` ; les comptes viennent de scripts passés sur les 37 fichiers de
`app/assets/css` (7 158 lignes) et sur les 540 `.vue` de `app/` et `layers/`. Méthode : huit lectures indépendantes, une par dimension
(jetons et gardes, typographie, espace et forme, couleur, états et mouvement, composants, puis les écrans en trois groupes de couches).
47 des 140 constats ont été contre-vérifiés par un relecteur chargé de les réfuter (43 confirmés, 4 corrigés), et les graves restants
l'ont été à la main. Rien n'a été rendu dans un navigateur : un effet visuel se déduit ici de la cascade.

**Réponse courte : la couleur est un design system, le reste non.** Les couleurs sont des jetons (`--sk-*`), chaque palette les déclare
toutes dans les deux modes, leur contraste est testé et stylelint refuse une couleur écrite en dur : cette part est complète, cohérente
et gardée. Tout le reste (taille de texte, graisse, espacement, rayon, trait, ombre, durée, `z-index`, point de rupture, teinte d'un
état) s'écrit en littéral, sans échelle ni garde, et a dérivé. La bibliothèque `Base*` existe, mais les couches la contournent pour la
moitié de ce qu'elle couvre et redessinent ce qu'elle ne couvre pas. Rien n'écrit le design system : il est éparpillé entre deux règles
d'`AGENTS.md`, l'ADR 0093 et les en-têtes des fichiers du thème.

## 1. Ce qui tient

| Quoi | Où | Garde |
|---|---|---|
| Toute la CSS dans `app/assets/css`, ni `<style>` ni classe utilitaire dans un `.vue` | `main.css` | ESLint `vue/no-restricted-block`, `vue/no-restricted-class` |
| Aucune couleur écrite hors de `theme/palettes/` | `stylelint.config.mjs:47-55` | stylelint |
| Palette = couleurs (65 jetons), style = forme (18 jetons), deux ensembles disjoints | `theme/palettes/`, `theme/styles/` | `appearance.test.ts` |
| Parité : orbite, contraste et library déclarent les 65 jetons, en clair et en sombre | idem | `appearance.test.ts` |
| Contraste : AA pour toute palette, AAA pour Contraste, rôles distinguables | idem | `appearance.test.ts:255, 272, 324` |
| Le pont vers Nuxt UI : 21 `--ui-*` et les six échelles `--color-skin-*` câblées dans `app.config.ts` | `theme/bridge.css`, `theme/scales.css` | aucune, mais juste |
| Pas d'animation infinie, pas de flou derrière un panneau, pas de `:has(…) > *` | `stylelint.config.mjs:33-44` | stylelint |
| L'anatomie d'une page : `<AppPage>`, son en-tête collant et compact, son rail de `BaseFold` | `app/components/app/Page.vue`, `page.css` | ESLint, la revue |

## 2. Ce qui était cassé, et que ce lot ferme

**Neuf noms de jeton lus et déclarés nulle part, 52 fois** (un dixième, `--sk-violet`, est parti avec la carte 517). Une `var()` d'un nom inconnu sans repli rend la déclaration invalide : la
propriété hérite ou prend sa valeur initiale. Avec un repli, le repli gagne toujours, et le défaut ne se voit pas.

| Lu | Effet | Devient |
|---|---|---|
| `--sk-mono` (34 fois, avec repli) | l'onglet Clone, le DAG et deux règles de relecture en monospace du système au lieu de JetBrains Mono | `--sk-font-mono` |
| `--sk-ink-soft` (6) | la tuile d'une compétence d'agent sans hiérarchie : tout en encre pleine | `--sk-ink2` |
| `--sk-bg` (5) | le compteur d'une source et d'une note sans couleur propre sur un fond d'état ; avatar et champ d'invitation sans fond | `--sk-tint-on` (texte sur une teinte pleine), `--sk-sunk`, `--sk-raised` |
| `--sk-font` (1) | tout le raccourci `font` des options de cadence du quota tombe | `--sk-font-ui` |
| `--sk-ink1` (2), `--sk-muted` (1), `--sk-sunken` (1), `--sk-font-sans` (1), `--sk-surface2` (1) | encre, fond ou face par défaut | `--sk-ink`, `--sk-ink3`, `--sk-sunk`, `--sk-font-ui`, `--sk-line` (le repli qui s'affichait) |
| `--sk-gap`, `--sk-source-old` | jamais posés : leur repli était la valeur | `16px`, `44px` |

S'y ajoutent `box-shadow: var(--sk-shadow)` (une couleur en guise d'ombre, donc pas d'ombre) sur la note de relecture, qui prend
`--sk-elevation`, et `.page__tally`, le compteur du rail replié, à l'encre sur l'ambre (1,37:1 en orbite sombre), qui prend
`--sk-tint-on`. 38 replis sur des jetons du thème, toujours déclarés, sont retirés : ils n'ont jamais servi qu'à cacher un nom faux.

**La garde** (`app/utils/appearance.test.ts`) : toute `var(--sk-…)` lue par une feuille est déclarée par une feuille, écrite telle quelle
par le code qui la pose (`"--sk-fill": …`), ou d'une famille dont le code compose le nom (`SET_BY_CODE`, qui dit qui la pose et ne fait
que rétrécir) ; dans `components/`, un jeton du thème se lit sans repli. Les quatre couples « compteur sur un état plein » entrent dans
le test de contraste de chaque palette. La carte 517 a fermé entre-temps le cinquième défaut de cette classe : les sélecteurs nus
`[data-state="open|closed"]` qui coloraient les déclencheurs de Reka.

**Restent cassés, à fermer dans les lots suivants** (ils demandent un choix de design) :

- `BaseNotice tone="info"` (18 appels) et `.pill[data-tone="info"]` n'ont aucune règle : un avis d'information se dessine comme un avis
  sans ton (`base.css:9-11`, `app/components/base/Notice.vue:3`).
- 51 classes écrites dans les gabarits de Board et Card n'ont aucune règle, dont 8 porteuses d'un aspect que le lecteur n'a jamais eu ;
  dans la File, le bouton de copie et le lien du résultat d'une tâche sont nus (`layers/queue/app/components/queue/Result.vue:61-62`).
- La ligne choisie de la File se peint de la couleur qu'a déjà le tableau (`queue.css:11`, `tr[data-chosen]`), quand `BaseTable` a son
  aspect de sélection (`data-selected`, `base.css:118`), que Sessions utilise.
- Pas de page d'erreur : un 404 ou une erreur levée tombent sur l'écran de Nuxt, hors du shell, du thème et de la langue du lecteur.
- `--sk-density` est déclaré par le style, validé par la grammaire (`instance/style.py`), proposé aux styles tirés, et lu par aucune
  règle : un style tiré qui le règle ne change rien. Idem `--sk-rail-ok|bad|info`, jamais lus par une feuille.
- Le panneau de liens et l'inspecteur de l'arbre d'une session se collent à 64 px, sous l'en-tête collant de la page.

## 3. Ce qui n'a pas d'échelle

| Dimension | Mesuré dans `components/` | Jetons qui existent | Cible proposée par l'audit |
|---|---|---|---|
| Taille de texte | 34 valeurs, de 8 à 36 px ; 81 % des règles sur cinq pas espacés d'un demi-pixel (11, 11,5, 12, 12,5, 13) | `--sk-title-size` (le titre de page seul) | 8 pas (`--sk-text-*` : 10, 11, 12, 13, 14, 16, 18, 22), le corps à 13 px par défaut |
| Graisse | 400, 500, 550, 600, 650, 700 ; 700 sur des faces chargées jusqu'à 600 | `--sk-title-weight` | 400, 500, 600 (700 pour la face UI seule) |
| Interligne | 26 valeurs | aucun | 5 (`flat` 1, `tight` 1,2, `snug` 1,4, `body` 1,55, `read` 1,68) |
| Étiquette en capitales | 70 règles, 40 combinaisons taille × graisse × face × chasse ; 17 lisent les jetons d'étiquette | `--sk-font-label`, `--sk-label-tracking` | deux classes de rôle (`.label`, la micro-étiquette ; une tête de section) |
| Espacement | `gap`, `padding`, `margin` : 87,5 % sur 2-4-6-8-10-12-14-16-20-24-28 ; 309 valeurs hors pas ; 228 raccourcis de `padding` distincts | aucun | 11 pas `--sk-sp-*`, deux paddings de panneau |
| Rayon | 125 littéraux de 5 px et plus, 45 pastilles à `99px`/`999px` à côté de `var(--sk-round)` | `--sk-radius`, `--sk-panel-radius`, `--sk-round` | ces trois, plus un petit rayon dérivé (`--sk-radius-s`) ; aucun littéral hors `0` et `50%` |
| Trait | 377 `border: 1px` contre 95 `var(--sk-stroke)` | `--sk-stroke` | le jeton partout, plus un trait fort et la barre d'accent (3 px) |
| Hauteur de contrôle | 15 hauteurs de 20 à 48 px | aucun | 4 (24, 28, 32, 40, alignées sur `UButton` xs/sm/md/lg) et 44 au toucher |
| Icône | 92 `UIcon` sans classe de taille ; la CSS en dessine d'autres à 11, 12, 13, 19, 22 px | `.icon-s|m|l|xl` | ces quatre plus `.icon-xs`, et une classe sur chaque icône |
| Teinte d'un état | 255 `color-mix()` dans `components/`, 34 dosages, trois espaces de couleur ; 128 règles réécrivent le passage ton → couleur sous 6 noms d'attribut | `--sk-human-bg`, `--sk-band` | une indirection `data-tone` → `--sk-tone`, quatre dosages (lavis, fond, plein, bord) en oklab |
| Texte sur un état plein | 9 remplaçants (`--sk-float`, `--sk-ink`, `--sk-ground`…) | `--sk-on-accent`, `--sk-bad-on`, `--sk-human-on`, `--sk-tint-on` | une encre « sur plein » par ton, testée en contraste |
| États d'interaction | le focus a 41 dessins en 79 règles et 5 couleurs d'anneau ; survol, choisi, courant et désactivé se dessinent fichier par fichier ; « choisi » s'écrit de 8 façons (`data-selected`, `-chosen`, `-current`, `-on`, `-active`…) | l'anneau global de `theme/base.css` | une recette par état, écrite une fois ; un attribut ARIA par sens |
| Ombre | 18 géométries écrites, trois couleurs interchangeables (`--sk-shadow`, `--sk-cast`, `--sk-drawer-shadow`) | `--sk-elevation`, `--sk-glow` | trois élévations (panneau, flottant, tiroir) |
| Mouvement | 12 durées, 33 transitions distinctes sur 47 | `--sk-move*` (le changement de carte) | trois durées (rapide, déplacement, lent), deux courbes |
| `z-index` | 22 valeurs ; le bouton « nouvelle carte » (40) passe au-dessus de tout menu local (30) | aucun | 7 couches nommées (collant, barre, flottant, voile, tiroir, plein écran, rideau) |
| Point de rupture | 11 largeurs, deux notations, des paires décalées d'un pixel (1099/1100, 900/901) | aucun (une variable ne va pas dans une `@media`) | 5 largeurs (480, 640, 760, 900, 1100), la notation d'intervalle, une liste permise dans stylelint |

## 4. La bibliothèque de composants

- **Une soixantaine de `Base*`, dont une douzaine parlent d'une brique** : CardTile, Columns, Split* (le seul board), Ask, Archive,
  Viewer, les sept Journal*, Library*… `base/` dit « ce que deux briques dessineraient » ; ceux qui n'ont qu'une couche iraient dans elle.
  `BaseShortId` n'a aucun appel (et l'ADR 0076 interdit d'afficher un id), `BaseTags` un seul. 18 n'ont pas de fichier de test.
- **Les manques, redessinés par les couches** : un panneau (le même encadré, réécrit sous environ 25 noms, 98 boîtes maison), une tête de
  section (125 `h2-h4` nus, 59 règles d'étiquette), un champ de formulaire (quatre façons de faire ; 10 `<select>` natifs en quatre
  aspects, dont un sans aucun style dans `PersonaForm.vue:25`), un menu (11 menus flottants faits main), une confirmation sur place (8
  copies), un pas-à-pas (− valeur +, trois copies), un panneau latéral qui devient feuille du bas (trois copies), la pastille de
  l'en-tête et son popover (cinq copies identiques, une par brique), un chargement (la page du board seule en dessine un).
- **Les doublons** : `BaseNotice` et `UAlert` pour la même erreur ; `BaseEmpty`, `BaseLibraryEmpty` et `.rail-note` pour le même vide ;
  `BasePill` contourné par 26 `class="pill"` écrits à la main et 91 règles en forme de pastille dans les couches (49 pour Board et Card
  seuls) ; le vocabulaire de ton diverge d'un composant à l'autre (`tone`, `kind`, `level`, `status`, `outcome`).
- **Nuxt UI sans convention** : `app.config.ts` règle les couleurs, aucune `defaultVariants`. 366 `UButton` en 38 combinaisons de
  `size`/`variant`/`color` ; « annuler » en a 9, une action destructrice 17, dont 6 en rouge. 276 `<button>` natifs sous 164 classes.
- **Pas de galerie** : aucune page ne montre les composants, leurs variantes ni l'échelle. La page Habillages (`library/skins`) montre
  cinq pastilles par palette et un échantillon par style.

## 5. Les écrans

| Couches | Respect du système | Les écarts qui se voient |
|---|---|---|
| Shell, Session, Host, Queue | bon : `<AppPage>` partout, `BaseNotice`/`BaseEmpty` pour l'erreur et le vide | les six onglets d'Observabilité refont chacun leur cadre et ont dérivé (méta absente sur Sessions, en-tête 8 px plus haut avec un rail, deux paires d'onglets de même `order`) ; trois boutons « fermer » en glyphes (×, ◀, ▶) ; la pastille d'en-tête copiée cinq fois |
| Agent, Instance | moyen : `BaseEmpty` dans Agent ; ailleurs onze autres formes de vide | `.agent-title` (58 emplois, 4 couches) tient lieu de texte d'aide partagé ; trois tableaux, trois aspects d'en-tête ; huit dessins pour un titre de section de même niveau |
| Board, Card | moyen : la page du board est la plus soignée | 182 `<button>` natifs sous 109 classes ; 25 classes de vide ; sept dessins d'un échec à côté d'un contrôle ; 8 tableaux bruts en 3 aspects, 18 `<dl>` en 7 ; la page Stats dessine son échec et son vide à la main ; 73 groupes de règles identiques entre `base.css` et les feuilles de Board et Card |
| Plan, Account | faible : n'utilisent ni `BaseEmpty`, ni `BasePill`, ni `BaseTable`, ni `BaseFacts` | rayons, traits et étiquettes en littéraux (le style n'y a pas prise) ; aucun état de chargement ; `.plan-select`, `.plan-badge`, trois vides maison |
| Erreur, 404 | absent | l'écran de Nuxt |
| Porte et rideau | un second système, assumé mais non écrit | ses jetons `--sk-curtain-*`, son champ natif, son bouton restylé |

## 6. Les décisions à prendre

1. **L'échelle de texte.** Arrondir 12,5 → 13 et 11,5 → 12 (185 et 143 règles bougent d'un demi-pixel ; la seule différence visible est
   la ligne dense de Board, Card et Agent) ou garder un pas « dense » à 12,5 px. Une des deux, pas les deux demi-pas.
2. **`--sk-density`** : la câbler (chaque pas d'espace et de texte multiplié par elle, Orbite remise à 1 pour que rien ne bouge le
   jour où elle est câblée) ou la retirer du style, de la grammaire et de l'ADR 0093, avec sa note de mise à jour.
3. **La grammaire des boutons** : quatre intentions (par défaut, discret, primaire, destructeur) et une taille par lieu (en-tête `sm`,
   dialogue `md`, rail, ligne et popover `xs`), posées en `defaultVariants` dans `app.config.ts` et tenues par une règle ESLint.
4. **Le ton `info`** : un aspect bleu, ou l'aspect neutre assumé (et `info` retiré du type).
5. **L'infobulle** : `title=` natif partout (500 emplois) ou `UTooltip` partout (6) ; le choix s'écrit.
6. **Où vit l'écriture du système** : un ADR qui fixe les tiers de jetons, les échelles, la liste des composants de base et leurs
   gardes ; et une page de la console qui les montre (une galerie sous la page Habillages, ou le calque de sonde de l'e2e).

## 7. La suite, lot par lot

Chaque lot fait une pull request de moins de 800 lignes et arrive avec sa garde (AGENTS.md : une règle vient avec ce qui la tient).
Une garde nouvelle entre avec une liste d'exceptions par fichier qui ne fait que rétrécir, comme `EDGE_TESTS`.

1. **Les jetons lus sans être déclarés** : ce lot.
2. **Ce qui reste cassé** (§2) : le ton `info`, les classes sans règle (et la garde « toute classe écrite a une règle, toute règle est
   écrite »), la ligne choisie de la File, `error.vue`, le collage du panneau de liens.
3. **L'ADR du design system** (§6 tranché) et la galerie.
4. **Typographie** : les jetons `--sk-text-*`, les interlignes, les deux classes d'étiquette ; stylelint refuse une taille, une graisse,
   un interligne ou une chasse écrits ; migration fichier par fichier, `base.css` et `board.css` d'abord (384 des 1 247 règles).
5. **Forme** : rayons et traits sur les jetons du style (pour qu'un style tiré ait enfin prise), `--sk-radius-s`, `.icon-xs`.
6. **Espacement et hauteurs** : `--sk-sp-*`, `--sk-ctl-*`, et `--sk-density` selon la décision 2.
7. **Couleur des états** : l'indirection `data-tone`, les quatre dosages, les encres sur plein, une recette par état d'interaction.
8. **Profondeur, mouvement, couches, points de rupture** : élévations, durées, `--sk-z-*`, cinq largeurs.
9. **Composants** : `BasePanel`, `BaseSection`, `BaseField`, `BaseMenu`, `BaseConfirm` ; fusions (`BasePill` absorbe les pastilles,
   `BaseNotice` remplace `UAlert`, `BaseEmpty` gagne `dense`) ; les `Base*` d'une seule couche y retournent.
10. **Les écrans** : un cadre d'Observabilité dans le shell ; Plan et Account sur les composants de base ; les boutons natifs sur la
    grammaire du lot 3. C'est là que la feuille de chaque brique fond (Board et Card passeraient de 3 465 à moins de 2 400 lignes).
