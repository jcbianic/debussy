# ADR 0094 — Le quota fermé retient : une coupure par le quota est une attente, pas un échec

**Statut** : proposé (2026-11-23), carte 129 de l'instance medicis, « quand le quota est atteint, les cartes attendent au lieu
d'échouer ». Amende l'ADR 0085 (D4 : une lecture `rejected` dont la réinitialisation est à venir n'est pas un quota inconnu). La
tranche T1 livre D1 à D3 ; D4 à D6 sont décidées ici et livrées par T2 et T3.

## Les décisions

**D1. Un quota fermé retient, quel que soit le mode.** Dès qu'une fenêtre est `rejected` et n'est pas repartie, le `Quota` porte
`closed` (la fenêtre qui rouvre en dernier, et `until`, l'heure de sa réinitialisation). La porte `PACE` retient alors, en `burn`
comme en `target` et même sur une lecture périmée : une fenêtre refusée le reste jusqu'à sa réinitialisation, l'âge de la lecture n'y
change rien. La raison du quota (« quota atteint (7 j) : repart à HH:MM UTC ») passe avant celle du rythme. Il n'y a ni second
rappel ni nouveau code de porte : le canal reste le rappel `pace` (0085 D2), `Accounts.holds()` rend la raison du quota, sinon celle
du rythme.

**D2. Il rouvre seul à `resetsAt`, avec une garde contre la boucle.** Une fenêtre ne repasse à `reset` que si
`seen_at < resets_at <= now` : sa réinitialisation est postérieure à la lecture. Une lecture `rejected` dont `resets_at <= seen_at`
(un reste périmé, que rien n'a relu) ne se réinitialise jamais d'elle-même : sans la garde, elle rouvrirait la porte, un run
repartirait, échouerait aussitôt sur le même refus, et recommencerait à chaque passe. Elle ne rend pas de `until`, et la porte reste
fermée.

**D3. Sans fin connue, la sonde est la seule sortie, une fois par `STALE_S`.** Quand le quota est fermé sans `until` et que la lecture
est périmée, la passe d'Account lance la sonde (un petit run haiku, jamais un run complet), au plus une fois toutes les 30 minutes
(`probe_due`). C'est le seul cas où la passe sonde hors du mode `target`. Une lecture `allowed` rouvre ; une lecture `rejected` à
reprise future referme avec son heure.

**D4 (T2). Un run coupé par le quota est retenu, pas échoué.** Le fait est déjà sur le run : un `failed` dont une fenêtre de
`Run.rate_limits` est `rejected`. Il n'y a ni nouveau statut de run ni migration : `rollup` donne `held` à la session, le propriétaire
n'est pas prévenu d'un échec, et la passe, porte ouverte, réarme la session avec une note de reprise, dans la limite de `CAPACITY` et du
budget. Les coupures enregistrées avant la livraison sont reconnues de la même façon. Un échec sans fenêtre `rejected` reste `failed`.

**D5 (T2). La pause d'une carte est respectée.** `LaunchTerms.paused`, champ à part : `hold` veut déjà dire « attendre la relève au seuil
de contexte » (ADR 0059), on ne mélange pas les deux sens. Une carte mise de côté n'est ni réarmée ni relancée à la reprise, qu'elle
vienne de l'heure ou d'une sonde forcée.

*Amendé le 2026-11-24 (carte 161)* : `paused` retient tout lancement, plus seulement le réarmement après le quota ; porte `ASIDE`, après `PAUSE`.

**D6 (T3). Une ligne `quota`, distincte de `pace`.** Le quota fermé et le rythme dépassé sont deux faits. Ligne d'attention `quota`
(ton `bad`, avec `window` et `until`) ; quand elle est là, la ligne `pace` ne s'affiche pas. La console dit l'heure en heure locale ; le
texte de la raison, écrit par le domaine, est en UTC. Le bouton « Relancer maintenant » est la sonde forcée qui existe.

## Hors de la tranche

- Une porte par harnais (Mistral Vibe) : Vibe n'a pas de quota lu.
- Le lissage de la rafale à la reprise : `CAPACITY` (4) suffit.
- Les délégations et les stewards en attente ne sont pas comptés avec les cartes.

## Écarté

- Un état de carte « en attente de quota » : Card ne protégerait que le handler ; le fait est au run, la porte à Session.
- Un statut de run `held` : le fait est déjà gardé, une migration n'apporterait rien.
- Réutiliser `hold` pour la pause : deux sens dans un mot.
