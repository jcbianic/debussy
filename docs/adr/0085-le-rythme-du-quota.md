# ADR 0085 — Le rythme du quota : Debussy retient ce qui démarre quand la fenêtre suivie dépasse sa cible

**Statut** : proposé (2026-11-22), amendée par l'ADR 0094 (D4 : une lecture `rejected` dont la réinitialisation est à venir n'est pas
un quota inconnu), carte 109 de l'instance medicis. La demande du Directeur : « il n'y a rien qui retienne la
consommation du quota ; la V4 laissait régler le rythme (suivre la cible ou tout brûler), sur la fenêtre de 5 h ou de 7 j ». Amende
l'ADR 0049 (la porte `PACE` vient après `BUDGET`) et lève les deux points que l'ADR 0020 laissait hors de son champ : le rythme, et agir
sur le quota. (Le numéro 0083 est pris par « Le chantier », le 0084 par « La saisine ».)

## Les décisions

**D1. Règle et réglage sont à Account.** Le mode de consommation (`burn`, « Tout brûler », ou `target`, « Suivre la cible ») et la
fenêtre suivie (`five_hour`, `seven_day`) sont une ligne du grand livre, la table `quota_pace` (une ligne, `CHECK` sur les deux valeurs),
que le store d'Account seul écrit ; la règle (`pacing_holds`, pure) est dans Account, qui juge le rythme d'une fenêtre (`window_pace`).
Sans ligne : `burn` sur `seven_day`, rien ne change à la mise à jour. Le réglage est celui du Directeur seul (`DIRECTOR_ONLY`) ; il passe
par `Accounts.set_pace`, `PUT /account/pace {mode, kind}` (422 pour une valeur hors liste) et `debussy account pace`, et se lit dans la vue
`Quota` (`pacing`), sans nouveau verbe de lecture.

**D2. Un seul rappel `pace` vers Session.** Session ne nomme pas Account (ADR 0016) : la composition (`build.py`) lui donne `pace=`, un
rappel qui rend `""` (rien à dire) ou la raison de retenir, comme le budget. La porte douce `PACE` vient après `PAUSE`, `CAPACITY` et
`BUDGET` (amende l'ADR 0049, D5) ; le rappel est demandé une fois, verrou levé. `Capacity.pace_held` porte la raison à Agent (la
reformulation) et à Instance (la ligne d'avertissement).

**D3. La passe d'Account passe avant celle de Session.** La porte s'ouvre quand la lecture vieillit : si Session passait la première, les
runs partiraient dans la passe où la lecture devient périmée, avant que la sonde ne la relise. Account passe donc en premier (`build.py`,
`sweep`) et la porte juge une lecture fraîche ; la sonde ne part qu'en mode `target`, lecture périmée, message en attente.

**D4. Un quota inconnu ou périmé laisse passer.** Sans lecture, avec une lecture périmée, sans la fenêtre exacte suivie (une lecture
qui n'a que `seven_day_opus` ne compte pas) ou une fenêtre réinitialisée, la porte ne retient rien : ne pas savoir n'est pas un motif
de retenir.

**D5. La porte retient aussi les messages du Directeur.** Comme `BUDGET` et `CAPACITY`, elle retient ce qui démarrerait, quel que soit
l'auteur ; rien de ce qui tourne n'est coupé, et la passe livre quand le rythme repasse sous la cible, ou que le Directeur revient à
« Tout brûler ».

**D6. Le réglage se fait dans le popover du quota.** Le choix du mode et de la fenêtre est dans le popover de la carte du quota, dans
l'en-tête (`QuotaCard`, qui émet `pace` ; la mise en page agit). L'onglet Quota de l'Observabilité n'affiche que le mode, la fenêtre suivie,
sa cible et l'état, sans commande. Le popover reste ouvrable en mode cible même sans lecture. Il dit que l'usage hors Debussy
(terminal, claude.ai) compte dans la même fenêtre. L'instance ajoute à ce qui attend le Directeur, juste après le budget, la ligne
`pace` (`warn`, sans acte, la raison en détail) : « Rythme dépassé : rien de nouveau ne démarre ».

**D7. Les mots.** « Rythme » (`pace`) est l'état d'une fenêtre contre sa cible (`below`, `on`, `above`) ; « mode de consommation »
(`pacing`) est le réglage du Directeur. Ni l'un ni l'autre n'est le niveau du quota (`within`, que les routines lisent : ADR 0041), ni la
cible d'un board (ADR 0078).

## Hors de la tranche

- Le battement autour de la cible + 5 % : la porte s'ouvre et se ferme au ras de la cible, sans hystérésis.
- Le lissage de la rafale : une fois sous la cible, tout ce qui attend part d'un coup.

## Écarté

- Un verbe `pace()` de lecture : le réglage passe dans la vue `Quota`, que le popover lit déjà chaque minute.
- Que Session lise Account : un rappel, comme le budget.
- Le réglage dans l'onglet Quota : décision du Directeur, il est dans le popover.
