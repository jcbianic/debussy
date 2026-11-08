# Lexique : le vocabulaire musical de la Guildery

La source unique des mots que la Guildery affiche et dit (série « Vocabulaire
musical », propositions 2026-10-06-d33 et suivantes ; avant elles, d4 : Usine →
Orchestre, gouverneur → maestro ; d5 : le moteur s'appelle Debussy). Un mot
change ici d'abord, puis partout où il s'affiche. Changer un mot : une note de
recadrage sur la carte de la série suffit.

**Seuls les libellés changent.** Les identifiants restent : ancres de la console
(`#factory`, `#lab`, `#departments`, `#settings/factory`), clés d'état
(`max_workers`, `workers_cfg`, `build_off`), sessions `build-*` / `improve-*`,
`bin/build`, `operating/NO_BUILD`, chemins de `runtime/`, événements
(`build.off`, `build.on`…), rôles (`builder`, `reviewer` dans le code). Ainsi
l'historique, les anciens liens, le journal UX et les tests restent valides.

## Renommés

| Ancien mot | Nouveau mot | Où il s'affiche |
|---|---|---|
| chantier | concert | l'anneau et le compteur « 3/7 concerts » (en-tête, État), Réglages › Concerts (« Réglages des concerts », « Concerts en parallèle »), l'interrupteur « Concerts » (en-tête, État, Réglages › Marche), « concert libre », « concerts auto », Orchestre (« Concerts (n/m) », « Liste d'attente des concerts ») |
| builder | musicien | la puce de qui attend (`WHO.builder`), « musicien au travail depuis… », « Modèle des musiciens », « Précision pour le musicien » |
| relecteur | critique | la puce de qui attend (`WHO.reviewer`) |
| Labo | Répétitions | le sous-onglet de Releases (`#lab`, la file de vérification : on répète avant le concert) et ses liens (« détail dans les Répétitions ») |
| File de construction | En coulisses | étape d'une issue : grill passé, attend un concert libre (puce repliée « en coulisses ») |
| En construction | Sur scène | étape d'une issue ou d'une PR : un musicien au travail, brouillon, revue, corrections (puce repliée « sur scène » ; « sur scène par défaut » pour la release de `RELEASE_BRANCH`) |
| Départements (l'onglet) | Pupitres | l'onglet `#departments` et ses renvois (« Pupitres › Travaux », « ← Pupitres ») ; les noms des départements ne changent pas, ni le mot « département » ailleurs |

## Gardés

| Mot | Pourquoi |
|---|---|
| Release, Cadrage, Grill, Revue, Mise au carré, Livraison | partagés avec GitHub et le produit |
| lot | les branches `auto/<date>` |
| battement | déjà musical |
| Directeur | le Directeur |
| Orchestre | déjà musical (d4) |
| Maestro | déjà musical (d4) |

Pas encore tranché : l'étape et la colonne « Construction », « À construire ».

## Tranches

1. **Console** (d33) : les libellés que voit le Directeur dans
   `bridge/console/app.js`, `factory.js`, `lab.js`, `selfimprove.js`,
   `index.html`, les textes de `bin/console` affichés par la console et les
   écrans de `bin/lib/mobile-audit.mjs`.
2. **Ce que disent les agents** (carte suivante de la série) :
   `core/prompts/*.md`, la Voix des départements, chartes, `instance/guildery/norms/`,
   README. D'ici là, les agents disent encore « chantier », « builder »,
   « Labo » là où la console dit « concert », « musicien », « Répétitions » :
   cette table fait la correspondance.
