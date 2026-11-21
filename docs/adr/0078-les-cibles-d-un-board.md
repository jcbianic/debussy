# ADR 0078 — Les cibles d'un board : des chiffres indicatifs dans son fichier, jugés par Cycle

**Statut** : proposé (2026-11-20), carte 83 « Objectif », cadrage validé (Go) par le Directeur. Les décisions D1 à D7 sont celles du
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

## La forme

```toml
[targets]
cost = { s = 2, m = 8, l = 20 }   # dollars, au-dessus de 0, par id de type
lead = { m = "2d" }               # de 1m à 90d, par id de type
stay = { landing = "15m" }        # de 1m à 7d, par id d'état qui n'est pas un état de fin
```

Les trois clés sont facultatives, la table aussi : un board sans `[targets]` se comporte exactement comme avant. La taille d'une carte
est son type (carte 81) ; le core n'a pas besoin d'un mot de plus, et les cibles marchent avec n'importe quel id de type.

`debussy board check` refuse, avec un `why` en français qui nomme l'endroit (`targets.stay.landing : …`) : une clé inconnue, un type ou
un état que le board ne déclare pas, un `stay` sur un état de fin (une carte qui y est est finie, elle n'y séjourne plus), un coût
nul, négatif, infini, booléen ou en texte, une durée hors bornes ou qui n'est pas écrite `30m`, `2h`, `1d`. Le délai de livraison
monte à 90 jours : il court sur toute la vie d'une carte, là où un séjour ne dépasse pas une semaine, comme `steward_after`.

## Ce qui n'est pas décidé ici

Le coût unique d'une carte (T0), le calcul des trois chiffres et les vues de Card (T2), le message au Board Steward et la section
« Cibles » de son template (T3, T4), la console (T5). `Gap` n'est exporté par le module qu'à T2, quand un usager de production en a
besoin (`INTERFACE` de Cycle : 45 avec `Targets`, 46 avec `Gap`).
