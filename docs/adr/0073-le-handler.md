# ADR 0073 — Le handler : le nom du poste de la carte, et la politique de renommage d'un type de poste

**Statut** : proposé (2026-11-19), carte 43 de l'instance medicis, tranche T1.1. Les mots du Directeur : « Orchestrateur => Handler »
(Q7 : le libellé de la console reste « Handler » tel quel). Amende l'ADR 0021 (la clé `orchestrator` d'un type de carte), l'ADR 0042
(le type de poste) et l'ADR 0067 (D2 : un type de poste se lit à la clé qui le déclare). Les ADR passés restent tels quels : ils
disent « orchestrateur », et c'était le mot de leur temps.

## Le contexte

Le poste que porte chaque carte (l'agent qui la mène de l'idée à la livraison) s'appelait « orchestrateur ». Le mot dit mal ce qu'il
fait : il ne dirige personne, il tient la carte, répond de ses suites et la fait avancer. Et « orchestrer » a un autre sens, courant,
que le code et la console emploient (« ses pages orchestrent »). La carte 2 renommera de même les quatre postes « Master ». Il faut donc
un mot, et une politique de renommage qui serve les deux cartes.

## Les décisions

**D1. Le mot est « handler ».** Le type de poste d'une carte s'appelle `handler` (le mot, `board.ORCHESTRATOR = "handler"` dans le code
de cette tranche, le libellé « Handler »), la clé d'un type de carte est `handler = …`, le template sera `card-handler`. En français dans
les textes : « le handler de la carte ». Il garde la carte entre ses mains, de sa naissance à sa fin.

**D2. La politique de renommage d'un type de poste** (la carte 2 la réutilise pour les stewards) :

- l'ancienne clé est lue pendant une version, comme la nouvelle, et signalée ; puis elle est refusée ;
- les deux clés à la fois sont refusées (`invalid`), avec un `why` qui dit de garder la nouvelle ;
- pas d'alias d'API : les routes et les champs se renomment d'un coup, avec leur seul client, la console ;
- seules les valeurs stockées que le core compose, ou dont il donne le défaut, sont migrées, par un `UPDATE` ; les lignes du journal ne
  se réécrivent jamais, l'histoire garde l'ancien mot ;
- une proposition d'agent en attente n'est pas migrée : elle vise le fichier que l'instance a encore.

**D3. Un seul mécanisme pour dire les formes anciennes : `Former(place, now)`.** Il est dans le kernel, à côté de `View`. Une définition
de board et celle de l'instance portent chacune une liste `former` : où le fichier dit encore une forme ancienne (`types[0].orchestrator`),
et ce qu'il dit maintenant (`handler`, vide : seulement à retirer). On ne crée pas un champ par renommage. `decided_by` (la clé `by` d'une
décision, ADR 0065) s'y fond : `now` est vide. `debussy board check` (texte et `--json`), `board show`, `debussy instance show`, le prompt du
Board Master (qui réécrit chaque place) la disent, sans jamais refuser : exit 0.

**D4. `Posting`.** Ce qu'un poste donne à l'agent qu'il tire (son rôle, le brief du poste, le seuil, `after`, `archiving`, `pruning`,
`pool`) s'appelle `Posting` pour les quatre postes, au lieu de `Orchestration` ; les méthodes de règles `CardRules.orchestration(type)`
deviennent `handler(type)`. Cette tranche ne renomme que le mot et la clé ; le moteur suit à la tranche suivante.

**D5. La règle `handler`.** Pas d'identifiant `handler` seul hors du contexte de la carte. En Python, dans la brique Card : `Pass.handler(card)`,
`tell_handler` ; ailleurs `card_handler`. Dans la console : `cardHandler`, `tellCardHandler`, jamais `handler` ni `onHandler` (collision
avec les gestionnaires d'événements Vue). Les `exception_handler`, SIGTERM et `defineShortcuts` ne bougent pas.

**D6. `[priority] functions`.** Le mot `orchestrator` est lu comme `handler` et ajoute un `Former` (`priority.functions`) à la définition
de l'instance.

## Les conséquences

- Un board qui écrit encore `orchestrator = …` (un type de carte, ou, au niveau racine, la clé de l'ADR 0021, qui dit maintenant `handler`)
  se lit pendant une version, et la liste `former` le dit.
- Le rôle `card-orchestrator` des affectations et des sessions devient `card-handler` par la migration de l'agent (`UPDATE`, pas de réécriture du journal) ; les routes, les champs des vues et la console gardent l'ancien mot jusqu'aux tranches suivantes.
