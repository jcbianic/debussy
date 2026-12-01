# ADR 0078 — Les cibles d'un board : des chiffres indicatifs dans son fichier, jugés par Cycle

**Statut** : proposé (2026-11-20), carte 83 « Objectif » ; D11 ajoutée par la carte 111 (les séjours d'un board, état par état), cadrage validé (Go) par le Directeur. Les décisions D1 à D7 sont celles du
cadrage ; D8 à D10 viennent de la lecture de `next` par l'architecte. Cet ADR arrive avec la première tranche (T1) : la forme de
`[targets]`, son contrôle et la règle de l'écart. Les tranches suivantes (le coût unique, les vues de Card, le message au Board
Steward, la console) le réalisent sans le changer.

## Le contexte

Le Directeur n'a aucun moyen de dire ce qu'il attend d'un board : combien une carte doit coûter selon sa taille, en combien de temps
elle doit être livrée, combien de temps elle peut rester dans une étape. Personne ne voit qu'une carte dérape tant que le Directeur ne
l'a pas remarqué, et le Board Steward n'a aucune référence pour agir. Debussy calcule déjà ces chiffres ; il manque le seuil.

## Les décisions

**D1. On juge carte par carte.** La médiane par type, face à sa cible, est montrée ; elle ne déclenche aucun signalement.

**D2. Le séjour se compte depuis l'entrée dans l'état**, une fois la carte prise en charge. L'attente du Directeur et la pause de la
carte en sont retirées ; l'attente d'une place compte : c'est le levier du steward.

**D3. Le délai de livraison compte tout**, de la naissance de la carte à un état de fin en succès, attente du Directeur comprise.

**D4. Le coût d'une carte mère compte ses sous-cartes** (ADR 0069) : sans cela, une cible de taille L ne voudrait rien dire.

**D5. Le signalement part pendant que la carte vit**, dès qu'elle franchit la cible, une seule fois par mesure et par carte : pas de
relance, pas de question au Directeur. Un nouveau type réarme le coût et le délai, une nouvelle entrée dans un état réarme le séjour.

**D6. Les cibles coexistent avec `steward_after` et `[watch] stalled`.** Le premier prévient le poste de l'état, le second l'inactivité ;
la cible rapporte un écart au Board Steward. Aucun des deux ne change.

**D7. Le Board Steward ne change pas une cible de lui-même.** Il agit sur le board (capacité, preset, relance du handler) et propose
au Directeur de revoir une cible qu'il juge mal réglée : sinon l'objectif glisse vers ce qui est atteint.

**D8. Les cibles vivent dans le fichier du board, pas au ledger.** Une cible est un seuil du board, versionné avec l'instance, comme
`[activity] late` et `[watch] stalled`. Le fichier est celui que tient le Board Steward (ADR 0065, D9) ; la console ne l'édite pas.
Aucune table, aucune migration.

**D9. La règle de l'écart est une valeur pure du module Cycle.** `Targets.gaps` met trois chiffres, que Card calcule déjà, en face des
cibles qui s'appliquent et rend un `Gap` par chiffre lu (la mesure, l'état pour `stay`, la valeur, la cible, `over`, `delta`) : même
forme que `Watch.stalls`. Cycle ne lit ni carte ni ledger et ne nomme aucune brique. Board construit la valeur depuis son fichier et la
donne à `Cycles.of`, qui la porte jusqu'aux cartes (`CycleRules.targets`).

**D10. Une cible est indicative : rien n'est refusé, retenu ni déplacé.** Elle n'ouvre aucune condition et ne ferme aucune transition.

**D11. Les séjours d'un board, état par état** (carte 111). Une page dit où les cartes passent leur temps et si cela baisse, avant
qu'une cible existe. Huit règles disent comment compter :

1. *Une entrée* est une phase de la timeline (`card/timeline.py`) sur un état non final, **close par un déplacement**. La dernière
   phase d'une carte ne compte pas, en cours ou fermée par un archivage : ce n'est pas un séjour achevé, et l'inclure tirerait les
   médianes vers le bas. Les cartes en cours au-dessus de leur cible sont déjà signalées par le pass (D5).
2. *Une entrée compte dans la fenêtre où elle se termine*, comme la livraison médiane de `tally`. Fenêtre courante : [now − 30 j, now) ;
   précédente : [now − 60 j, now − 30 j). L'horloge est lue une fois par lecture.
3. *Un retour* est une entrée dans un état où la carte a déjà eu une phase, même antérieure à la fenêtre.
4. *Le séjour net* est `Split.net` (travail + système, soit le brut moins l'attente Directeur et les pauses), défini une seule fois sur
   `timeline.Split`. Les runs ne font que répartir le temps entre travail et système : la somme n'en dépend pas. Les séjours se
   calculent donc sur le journal seul, sans lire de session ; `_figures` (D2) lit la même propriété, de sorte que l'écart d'une carte et
   son séjour dans cette page sont la même valeur.
5. *Médiane* : celle du pli « Stats » (`stats._median`). *p90* : rang le plus proche, l'élément d'indice `ceil(0,9 × n) − 1` du net trié.
6. *Part d'attente Directeur* : somme des attentes sur somme des séjours bruts des entrées de la fenêtre (pas un rapport de médianes,
   qui peut sortir de [0, 1]) ; la pause compte dans l'attente, comme dans le net.
7. *Lignes* : les états non finals du board, dans son ordre. Une phase dont l'état n'est plus déclaré, ou sans état, est ignorée.
8. *Rien à compter vaut `None`*, jamais 0. `over` vaut `None` sans cible ou sans entrée.

La lecture est à la demande : `Cards.stays(board)`, route `GET /cards/board/{board}/stays`, jamais interrogée en boucle ni portée par
`stats` (elle rejoue le journal de chaque carte qui a bougé depuis 60 jours, archivées comprises, sous un seul verrou ; le calcul se
fait verrou relâché). La colonne « médiane nette des 30 jours précédents » lit les mêmes journaux. Les cibles restent dans le fichier
du board (D8) : la page les lit, ne les modifie pas.

*Mesure* (carte 111, critère 7) : `GET .../stays` sur un ledger synthétique de 1 200 cartes de 31 lignes de journal (30 déplacements
chacune, 36 000 entrées lues, deux fenêtres), en mémoire : 0,65 s par lecture (0,64 à 0,68 s sur trois). Sous les 2 s visées, donc
`_awaits`, quadratique, reste tel quel ; il serait rendu linéaire si le volume réel le faisait dépasser. Sur le board Debussy réel
(106 cartes, 92 lignes au plus par journal), le coût est négligeable.

**D12. Une cible peut être apprise** (carte 261). Un chiffre suivi (`usual`, amendement de la carte 260) sans cible fixée à la main a une
**plage habituelle** : la médiane de ses 30 dernières valeurs, à plus ou moins 3 × 1,4826 × la MAD (Hampel), si l'histoire en compte au
moins 8 ; sous 8, il n'y a pas de plage, seulement « histoire insuffisante (n/8) ». Le calcul est pur et vit dans le kernel
(`kernel/usual.py`, `usual_range`), parce qu'Agent le lit aussi (carte 264) ; Cycle en garde la politique (`Targets.learn` : les chiffres
suivis, la cible fixe d'abord, les 30 dernières valeurs) ; Card choisit l'histoire (ADR 0072, amendement de la carte 261) et
fige la plage dans la mesure. **Une cible fixe l'emporte** : un chiffre qui en a une n'est pas appris ; sa bande est sa cible. **D5 ne vaut
que pour une cible fixe** : une plage ne déclenche aucun signalement pendant que la carte vit. **D10 ne change pas** : rien n'est refusé, retenu ni déplacé.
La forme de `Gap` qui lira un jour une plage (chiffre, état, valeur, bas, haut, n, côté) est fixée ici et son code vient avec la carte 4 de
la carte 256 ; `gaps` ne reçoit aucune plage, ce qui garde le pass muet.

*Amendement du 2026-11-25* (carte 175, le vidage d'une colonne). La règle « sans lire de session » (4) tient pour les séjours, mais plus pour le
vidage d'une colonne qui déclare `drain` : son temps est le travail des sessions (`Split.active` = travail + jobs, sans le temps système),
qui ne se lit que dans les runs. Sur un board qui a une telle colonne, `stays` lit donc, verrou relâché (`_work` : les arbres de sessions et
l'historique de la file), les runs et les jobs des seules cartes qui ont eu un passage clos dans cette colonne entre `now − 30 j` et `now`,
et reconstruit leur timeline ; les autres cartes, et tout board sans colonne `drain`, restent lus sur le journal seul. Le budget de 2 s tient :
0,29 s sur un ledger synthétique de 100 cartes sorties, 10 sessions et 20 runs chacune. Repli, si un board réel le dépasse : ne lire que les
30 passages clos les plus récents de la fenêtre.

*Amendement du 2026-11-30* (carte 260, les métriques suivies). `[targets]` gagne une quatrième clé, `usual` : une table par métrique que le
board suit. Son nom est pris dans un vocabulaire fermé que Card donne (`TRACKABLE` : `cost`, `lead`, `stay` et les huit métriques de la
mesure, ADR 0072). Chaque entrée déclare son côté, requis (`side` = `high`, `low` ou `both`), et au plus deux cibles fixées à la main
(`low`, `high`), dans l'unité du chiffre, du seul côté surveillé, avec `low` < `high`. Le coût, le délai et le séjour s'y suivent mais n'y
prennent pas de cible : la leur reste par type ou par état, pour qu'une borne ne se fixe que d'une façon. Cycle range la déclaration
(`Targets.usual`, `Usual`) sans connaître le vocabulaire ; la grammaire du board la valide. D5 et D10 ne changent pas : `usual` seul ne rend
pas `Targets` vrai, le pass n'en lit rien et le Board Steward n'en reçoit aucun message. La plage habituelle et la règle qui y lit un écart
viennent avec la carte 261 (D12 ci-dessus ; amendement de l'ADR 0072, D9).

## La forme

```toml
[targets]
cost = { s = 2, m = 8, l = 20 }   # dollars, au-dessus de 0, par id de type
lead = { m = "2d" }               # de 1m à 90d, par id de type
stay = { landing = "15m" }        # de 1m à 7d, par id d'état qui n'est pas un état de fin

[targets.usual]                   # amendement de la carte 260 : les métriques suivies, une table par nom de `TRACKABLE`
coverage = { side = "low", low = 80 }   # côté requis (high, low, both) ; cibles facultatives, en % ici : 80, pas 0.8
debts = { side = "high" }
```

Les quatre clés sont facultatives, la table aussi : un board sans `[targets]` se comporte exactement comme avant. La taille d'une carte
est son type (carte 81) ; le core n'a pas besoin d'un mot de plus, et les cibles marchent avec n'importe quel id de type.

`debussy board check` refuse, avec un `why` en français qui nomme l'endroit (`targets.stay.landing : …`) : une clé inconnue, un type ou
un état que le board ne déclare pas, un `stay` sur un état de fin (une carte qui y est est finie, elle n'y séjourne plus), un coût
nul, négatif, infini, booléen ou en texte, une durée hors bornes ou qui n'est pas écrite `30m`, `2h`, `1d`. Pour `usual` : un nom hors du vocabulaire (le message le liste),
une entrée qui n'est pas une table, une clé inconnue, un côté absent ou hors des trois, une cible sur `cost`, `lead` ou `stay` (le message
renvoie vers `targets.<nom>`), une cible qui n'est pas un nombre fini, une cible du côté non surveillé, `low` ≥ `high`. Le délai de livraison
monte à 90 jours : il court sur toute la vie d'une carte, là où un séjour ne dépasse pas une semaine, comme `steward_after`.

## Ce qui n'est pas décidé ici

Le coût unique d'une carte (T0), le calcul des trois chiffres et les vues de Card (T2), le message au Board Steward et la section
« Cibles » de son template (T3, T4), la console (T5). `Gap` n'est exporté par le module qu'à T2, quand un usager de production en a
besoin (`INTERFACE` de Cycle : 45 avec `Targets`, 46 avec `Gap`).
