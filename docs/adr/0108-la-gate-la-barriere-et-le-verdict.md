# ADR 0108 — La gate, la barrière et le verdict : un mot par chose

**Statut** : proposé (2026-11-29), carte 239 de l'instance medicis, « la notion de Gate ». Amende l'ADR 0025 (D4 bis) et l'ADR 0023
(D16). Ce lot (S0) ne change aucun comportement et n'ajoute aucune migration : il nomme les mots avant que T1 ne donne à « gate » son
sens de board.

## Le problème

Le core juge déjà l'entrée de chaque état, mais cette notion n'a pas de nom. « Verdict » sert partout sauf au glossaire, et « gate »
y désigne une barrière de session (`session/gates.py`, `CAPACITY`, `PAUSE`, `BUDGET`, `PACE`). Le handler devine donc ce qui tient sa
carte à partir de prose.

## Les décisions

**D1. Gate : l'entrée d'un état d'un board.** Ses conditions, lues sur les faits d'une carte. Elle est ouverte quand toutes tiennent,
sinon tenue par le handler (un artefact à déposer), les sous-cartes (encore au travail) ou le Directeur (un verdict, des réponses).
En français, *gate*, comme *handler*. Amende l'ADR 0025 D4 bis : les décisions se placent avant la gate de l'état qu'elles ouvrent.

**D2. Verdict : la décision qu'une gate attend du Directeur.** Une fois ses pièces déposées après la dernière réponse ; la carte est
alors `awaits`. Amende l'ADR 0023 D16 : `awaits` est l'activité d'une carte dont une gate attend un verdict. « Verdict » sort de la
liste _Avoid_ de Decision. Amendé par la carte 461 : un verdict pris non vert (« Corriger », « Réviser ») se redemande quand la carte
revient à sa gate, par une nouvelle ligne `state` après la décision ou par un redépôt de ses pièces ; une décision verte et fraîche
ne change pas.

**D3. Barrier : la barrière de session.** Ce que le glossaire appelait Gate devient Barrier (*hard* / *soft*, *barrière*). Le module
`session/gates.py` devient `barriers.py`, `Verdict` y devient `Admission` (le mot de l'ADR 0052, D4, pour la même fonction pure) et
`admit` garde son nom. Les codes `CAPACITY`, `PAUSE`, `BUDGET`, `PACE` et les colonnes `hold_*` ne changent pas ; la valeur de
`WaitReason` passe de `"gate"` à `"barrier"` (calculée, jamais stockée) et la clé `board.line.reasons.gate` à `…reasons.barrier`.
`test_the_barriers_speak_no_gate` empêche « gate » de revenir dans Session, Queue et le noyau.

**D4. Une seule lecture : `CycleRules.gates`** (T1), que `card show` affiche et que `owed` partage par une règle privée du juge.

**D5. Le message de décision nomme la gate ouverte** (T2), ou dit qu'aucune ne l'est : un fait, jamais un ordre (ADR 0017 A12).

**D6. Le board est la seule source des règles d'entrée.** Un brief ne paraphrase aucun `when` ; la revue le tient.

**D7. Ce qui ne change pas.** `journal.GATE`, `changes_gate`, `gate()` et `CardDetail.gate` gardent leur nom : au sens de l'ADR 0102,
ce sont les lignes qui changent une gate. `ServerSeen.verdict` reste : c'est le dernier état d'un serveur MCP, un mot technique hors
du domaine des cartes. Après un verdict non vert, la gate est tenue par le handler (règle de `judge.Cycle._hold`, carte 461 ; elle l'était par le
Directeur) : la carte nomme celui qui doit agir, et le verdict revient au Directeur au retour à la gate, sur les pièces déjà
déposées. Le « depuis » d'un verdict redemandé part au plus tôt de l'entrée dans l'état.

**D8. Une carte au repos qui doit une pièce le dit une fois à son handler** (carte 461, T2). Quand une carte `idle` doit une pièce
déjà déposée mais périmée (par une réponse, ou par un verdict non vert), la passe le dit à son handler : ce que la pièce attend et la
ligne après laquelle la redéposer, suivi de `debussy card show --id n` (un fait et un pointeur, ADR 0017 A12). La clé est l'entrée dans
l'état et chaque couple (ligne, pièce) : elle ne bouge que si le journal bouge, donc elle ne boucle pas. Une pièce jamais déposée ne
relance rien : rien du journal ne l'a périmée, et la carte serait réveillée au-delà de la capacité de son board.
