# Audit de largeur de la console sur ordinateur, écran par écran (proposition 2026-10-06-d31)

Mesuré le 2026-10-06 (17:22–17:35 Paris) par
`node bin/lib/mobile-audit.mjs --widths 1440x900,1920x1080 --engines chromium`, depuis le worktree
de la carte, sur un **instantané** de l'état réel servi par une console jetable (même méthode que
`instance/guildery/departments/ops/mobile-audit.md`). Chromium (Playwright 1.62.1), ordinateur : ni `isMobile` ni
tactile, échelle 1. Release auditée : `auto-2026-10-05`, archive : 1.3.12 ; pas de grill thématique
dans l'état (écran sauté). Rien n'est parti qui écrive : les requêtes non-GET de la page sont bloquées.

Captures et `audit.json` (git-ignorés, sur FastData), sous
`/media/jcbianic/FastData/jcbianic/guildery-cache/mobile-audit-d31/home/runtime/mobile-audit/` :

- **avant** (code de `main`, `max-width:760px` en ligne) : `2026-10-06T15-22-56/` ;
- **après** (`.setpane`) : `2026-10-06T15-27-14/` ;
- releases et archives : `2026-10-06T15-32-28/` (`--rerecord`) : au premier passage, l'enregistrement
  `gh` recopié ne couvrait pas les appels du jour, *En cours* n'affichait que « GitHub : fake gh: not
  in the fixture » et les écrans *Release N* retombaient sur cette vue (aucune release lue). Leur code
  n'est pas touché par la carte : cette mesure vaut avant et après ;
- **après, rebasé** sur `main` (d33, d36, p1-1 arrivés) : `2026-10-06T15-47-50/`, tous les écrans aux deux
  largeurs : les mêmes valeurs que la colonne « après » ci-dessous, 0 erreur de page, trace 0 accès au
  home vivant.

Une capture par écran et largeur : `<id>-chromium-<largeur>.png` (ex. `settings-install-chromium-1440.png`).

## Ce qui est mesuré

- **main** : la largeur de contenu de `main` (sa boîte moins ses marges intérieures). `main` est
  borné à 1400 px (`console.css`) : **1368 px à 1440 comme à 1920**. Les deux largeurs donnent donc
  les mêmes chiffres ; à 1920 px, les ~520 px de part et d'autre de `main` sont le plafond voulu,
  aller bord à bord serait une autre carte.
- **bord** : le bord droit le plus à droite de ce que `main` peint (texte, images, contrôles, boîtes
  à fond, bordure ou ombre), sa bande de navigation (`nav.steps`) et ses bandeaux (`.banner`) à part.
- **vide %** : la part de `main` à droite de ce bord ; un écran est signalé au-delà de **15 %**.
- **mécanisme** : les éléments les plus extérieurs dont la `max-width` calculée les borne sous la
  largeur de `main` (sélecteur + valeur), le plus large d'abord.
- **n/m** (non mesurable) : l'écran ne montre que son état vide (`.empty`) ; pas compté.
- Les surcouches (tiroir du Tableau, panneau État, menu de la marque) et la page de connexion n'ont
  pas de `main` à remplir : non mesurées.
- Limite : un panneau qui peint toute la largeur la compte comme prise, même si ce qu'il contient
  est plus étroit (Interactions) : la colonne mécanisme le montre.

## Tableau, écran par écran

Mêmes valeurs à 1440 et 1920 px (main 1368 px aux deux). Les noms d'écran suivent le vocabulaire de
d33 (`docs/operating/lexicon.md`), arrivé après la mesure : seuls les libellés ont changé, pas la mise en
page ; les captures « avant » et la première passe « après » portent encore les anciens.

| Écran | vide % avant 1440 / 1920 | vide % après 1440 / 1920 | Mécanisme | Verdict |
|---|---|---|---|---|
| Boîte | 0 / 0 | 0 / 0 | aucun | carte d28 (`.inbox` sans `max-width:960px`, déjà dans `main`) |
| Releases › En cours | 0 / 0 | 0 / 0 | aucun | rien à faire |
| Release N (sa carte) | 0 / 0 | 0 / 0 | aucun | rien à faire |
| Release N › Cadrage, Grill, Construction, Revue, Mise au carré, Livraison | 0 / 0 | 0 / 0 | aucun | rien à faire |
| Releases › Archives | 0 / 0 | 0 / 0 | aucun | rien à faire |
| Une archive | 0 / 0 | 0 / 0 | aucun | rien à faire |
| Décisions | 0 / 0 | 0 / 0 | aucun | rien à faire |
| Démos | 0 / 0 | 0 / 0 | `input` 320 px | borne voulue : le champ de recherche de `.dbar` garde sa largeur de champ |
| Releases › Orchestre (`factory`) | 0 / 0 | 0 / 0 | aucun | rien à faire |
| Releases › Répétitions (`lab`) | 0 / 0 | 0 / 0 | aucun | rien à faire |
| Auto-amélioration › Tableau | 0 / 0 | 0 / 0 | `input` 320 px | borne voulue (même champ). Au premier passage, bord à 1490 px : les colonnes du kanban dépassaient `main` dans leur défilement, pas un vide (1368 après le rebase) |
| Auto-amélioration › Activité | 0 / 0 | 0 / 0 | aucun | rien à faire |
| Auto-amélioration › Journal | 0 / 0 | 0 / 0 | `h2` 984 px ×4, `ul` 738 px ×4 | borne voulue : `article.md>*{max-width:82ch}`, la mesure de lecture du texte, dans un panneau pleine largeur |
| Auto-amélioration › Analytics | 0 / 0 | 0 / 0 | aucun | rien à faire |
| Pupitres (`departments`) | 0 / 0 | 0 / 0 | aucun | rien à faire |
| Pupitres › Travaux | 0 / 0 | 0 / 0 | aucun | rien à faire |
| Pupitres › Interactions | 0 / 0 | 0 / 0 | `svg.dg` 620 px | borne voulue : le panneau prend toute la largeur, le graphe y est centré à 620 px. Sa hauteur suit sa largeur (`height:auto`, ~460 px à 620) : à 1336 px, il ferait ~990 px de haut, plus qu'un écran de 900, et la légende des isolés passerait sous la ligne de flottaison |
| Une page département (tech) | 0 / 0 | 0 / 0 | aucun | rien à faire |
| Comités | 0 / 0 | 0 / 0 | aucun | rien à faire |
| Conversation | 0 / 0 | 0 / 0 | aucun | rien à faire |
| Réglages › Marche | **44 / 44** | 0 / 0 | avant : `section.panel` 760 px ; après : `div.sp-note` 656 px ×2 | **corrigé ici** |
| Réglages › Budget | 0 / 0 | 0 / 0 | aucun (son panneau `.budget`) | rien à faire |
| Réglages › Concerts (`settings/factory`) | 0 / 0 | 0 / 0 | aucun (`workersPanel`) | rien à faire |
| Réglages › Routines | 0 / 0 | 0 / 0 | aucun (pleine largeur depuis d11) | rien à faire |
| Réglages › Modèles | **44 / 44** | 0 / 0 | avant : `section.panel` 760 px ; après : `div.small.muted` 656 px | **corrigé ici** |
| Réglages › Accès distant | **44 / 44** | 0 / 0 | avant : `section.panel` 760 px ; après : `div.sp-note` 656 px ×3 | **corrigé ici** |
| Réglages › Usage | **44 / 44** | 0 / 0 | avant : `section.panel` 760 px ×2 ; après : `div.sp-note` 656 px | **corrigé ici** |
| Réglages › Machine | **44 / 44** | 0 / 0 | avant : `section.panel` 760 px ×2 ; après : `div.sp-note` 656 px ×2 | **corrigé ici** |
| Réglages › Apparence | **44 / 44** | 0 / 0 | avant : `section.panel` 760 px ; après : `p.small.muted` 656 px ×2 | **corrigé ici** |
| Réglages › Ce navigateur | **44 / 44** | 0 / 0 | avant : `section.panel` 760 px ; après : `p.small.muted` 656 px | **corrigé ici** |
| Réglages › Installation | **43 / 43** | 0 / 0 | avant : `section.panel` 760 px ×3 (bord à 778 : la liste des départements déborde son panneau) ; après : `p.small.muted` 656 px ×4 | **corrigé ici** |
| Grill thématique | — | — | — | non mesuré : aucun grill thématique dans l'état |
| Tiroir du Tableau, Panneau État, Menu de la marque | — | — | — | surcouches, non mesurées |
| Page de connexion | — | — | — | pas de `main`, non mesurée |

## La correction (Réglages)

Un seul mécanisme : `pane()` de `renderSettings` et `installStep()` posaient
`style="padding:1rem;margin-bottom:16px;max-width:760px"` sur leur `section.panel`. Ils prennent la
classe `.setpane` (`console.css`) : même marge intérieure et même espacement, sans `max-width`,
donc toute la largeur de `main` ; leur texte courant (`p`, `.sp-note`, la note de Modèles) garde la
mesure de lecture de 82ch (656 px pour ces notes), comme `article.md`. Les champs gardent leur
largeur propre : les `select` de Modèles restent à droite de leur ligne (capture
`settings-models-chromium-1440.png`, avant et après) ; les champs du formulaire d'Installation sont
dans des `label` d'une rangée qui passe à la ligne, à la taille de leur contenu (il n'apparaît pas
ici : l'instance est installée, `settings-install-chromium-1440.png` montre les trois étapes en lecture,
avant et après). Sous 760 px, rien ne change : la borne n'agissait pas, donc rien au téléphone.

8 sous-onglets de Réglages sur 11 passent de 43–44 % de vide à 0 ; Budget, Chantiers et Routines
avaient déjà leurs propres panneaux pleine largeur (0 % avant).

## À corriger

Aucun : en dehors de Réglages, aucun écran ne dépasse 15 % de vide, et chaque `max-width` qui borne
un contenu est soit la carte d28 (la Boîte, déjà pleine largeur), soit une borne voulue (champ de
recherche, mesure de lecture, graphe des interactions). Pas de carte de suivi à déposer.

## Rejouer

`node bin/lib/mobile-audit.mjs --widths 1440x900,1920x1080 --engines chromium` (tout) ou
`--screens settings,settings-install` après une carte, depuis la maison ou un worktree. La colonne
« vide % » de `summary.txt` et la section « largeur » donnent le vide et le mécanisme par écran ;
aux largeurs de téléphone, la colonne reste à `-`.
