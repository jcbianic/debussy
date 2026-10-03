# Calibration du juge de grill

Lu par le juge (`operating/prompts/grill-judge.md`) avant chaque série. Deux
parties : les écarts du Directeur à la recommandation de la Guildery, relevés à
la main (amorce, 2026-10-03), puis ce que `bin/grill calib [x.y.z]` ajoute à
chaque passage : le taux d'accord juge/Directeur hors escalades, le taux
d'escalade, les nouveaux désaccords et escalades. Ombre : le juge contre ses
réponses ; auto : une réponse du Directeur sur une réponse du juge, différente
d'elle, est un désaccord, et une réponse du juge qu'il laisse en place un
accord tacite.

Cible pour étendre l'auto : accord ≥ 95 % hors escalades, escalade ≤ 35 %.

## Amorce 2026-10-03 : ses 17 écarts sur 70 réponses (1.3.11, 1.3.12)

53/70 (76 %) de ses dernières réponses suivent la recommandation. Les 17 autres,
par nature. La leçon de chaque groupe vaut règle pour le juge.

### Jalon et périmètre : il les tranche lui-même → escalader
Leçon : une issue qui entre, sort ou change de release, ou un report à un
autre grill, c'est lui ; ses faits sur le jalon (ce qui est déjà sorti, où va
une issue) priment sur ceux du dossier.
- écart `1.3.11 q9` (produit, high) : recommandation A (toute scène voulue protégée) → **autrement** : « reporté au grill de 1.4.0 ».
- écart `1.3.11 q13` (ordre, medium) : recommandation B (#1069 glisse si elle n'est pas prête) → **autrement** : « 1069 est déjà sortie. »
- écart `1.3.11 q20` (apres, medium) : recommandation B (une mineure dédiée après 1.4.0) → **A** (dans 1.4.0).
- écart `1.3.11 q21` (portee, high) : recommandation A (reporter q9 au grill de 1.3.14) → **autrement** : « c'est reporter à 1.4.0 et oui les issues sont grillées dans leur release. »
- écart `1.3.11 q35` (apres, medium) : recommandation A (#1069 en 1.3.14 sous condition) → **B** (1.4.0, cadrage) : une refonte n'est pas un patch.

### Production, mesures, accès, essais sur appareil : les siens → escalader
Leçon : ce qui se passe en production ou sur ses comptes et appareils (GA4,
Reddit, notes de version publiques, accès à un outil, visites de test, essai
sur téléphone), il le décide, souvent plus prudemment que la recommandation.
- écart `1.3.11 q41` (produit, medium) : recommandation A (ligne publique, date dans GA4) → **B** (interne seulement).
- écart `1.3.11 q45` (risques, medium) : recommandation B (il fait q29, accès Lecteur GA4 ensuite) → **C** (pas d'accès).
- écart `1.3.11 q50` (revue, medium) : recommandation B (Data, visite scriptée) → **A** (lui, 3 visites).
- écart `1.3.12 q17` (revue, medium) : recommandation A (garder les blocs de /pricing après son coup d'œil) → **B** (les retirer pour 1.3.12).
- écart `1.3.12 q18` (revue, medium) : recommandation A (4 créneaux, essai de 5 min sur téléphone) → **C** (pas d'essai sur téléphone pour #1954).

### Plus exigeant que la recommandation : prendre l'option la plus stricte
Leçon : sur la qualité, la revue et les risques, il prend l'option stricte
quand elle ne coûte que du temps de la Guildery.
- écart `1.3.11 q32` (qualite, medium) : recommandation B (flake nommé accepté) → **A** (vert obligatoire).
- écart `1.3.12 q2` (portee, high) : recommandation A (le grill vaut GRID) → **B** (passage du shaper sur les 9 issues avant les reprises).
- écart `1.3.12 q10` (risques, medium) : recommandation A (issue de suivi + audit) → **B** (corriger les 8 pages semblables dans #1957).

### Décisions produit : les siennes → escalader
Leçon : comportement, notifications, ce que voit l'auteur : il tranche, parfois
contre la recommandation la mieux argumentée.
- écart `1.3.11 q23` (produit, high) : recommandation C (nouvelle sonnerie après 30 min) → **A** (silence).
- écart `1.3.12 q6` (produit, medium) : recommandation A (carte : en cours seulement, héros inchangé) → **C** (les deux ignorent les pièces terminées).

### Questions qu'il n'a pas comprises → escalader
Leçon : une question dont le contexte ne suffit pas, ou qui repose sur une
distinction du produit qu'il ne fait pas, revient à lui.
- écart `1.3.11 q6` (portee, low, sans option) : recommandation « la clore » → **à creuser** : « je ne comprends pas de quoi il s'agit. »
- écart `1.3.12 q19` (apres, medium) : recommandation A (#1984 au backlog sans jalon) → **autrement** : « je ne suis pas sûr de comprendre, story et chapter sont strictement la même chose. »

## Passages de bin/grill calib
