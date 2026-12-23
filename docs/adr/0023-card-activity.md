# ADR 0023 — L'activité d'une carte : calculée par la brique, pesée par son board ; l'avancement au journal

**Statut** : accepté (2026-11-09, le Directeur : « ok tu me découpe, rebase et squash merge tout ça »). D2 à D6 sont ses réponses
aux questions de l'étude (`docs/research/tuile-de-carte-du-board.md`, § 8). Vient de sa demande : « Le composant de carte tel que
dans le board fonctionnait plutôt bien en v4. Il faudrait en reprendre les principes tout en l'adaptant à notre nouveau module de
carte. » Amende l'ADR 0017 (deux clés de plus dans la grammaire du board) et l'ADR 0022 (D4 : un genre de plus parmi ceux du core,
`progress`).

## Le contexte

La tuile du board de la v4 (`core/console2/app/components/CardTile.vue` sur `main`) disait d'un coup d'œil ce que faisait une carte :
un bandeau d'état (à toi, en cours, arrêtée, à l'arrêt…) avec sa durée, un message, un squelette fixe, le geste utile. Mais ses règles
vivaient dans la console (`activityOf`, `tileMessage`, `tileActions`), sur des étapes écrites en dur (`awaiting-verdict`, `landing`,
`delivered`…) : exactement ce que la v5 interdit (ADR 0016 ; une règle du domaine est calculée une fois, dans sa brique).

En `v5`, la vue d'une carte sur son board (`PlacedCard`) ne porte que la carte, ses moves et les décisions qu'elle attend : rien ne dit
si elle avance. Pourtant la brique sait ce qu'il faut : l'état de la carte, ce qu'elle attend (ADR 0021, D6), et les sessions qu'elle
possède, à commencer par son orchestrateur (ADR 0021, D2), dont le statut est exact.

## Les décisions

**D1. L'activité d'une carte est un mot que la brique Card calcule ; elle n'est jamais gardée.** Elle est rendue dans la vue d'une
carte sur son board et dans son détail ; la console la dessine, la CLI l'écrit, le master du board la lit. Neuf mots (D1 amendée, carte 21 : `asks` s'ajoute, et `awaits` ne dit plus que le verdict) :

| Activité | Quand |
|---|---|
| `done` | la carte est à un état de fin de son board (D2) |
| `asks` | une ligne de son journal attend une réponse que le Directeur peut écrire |
| `awaits` | elle attend une décision que le Directeur seul prend (`by = "director"`) : son verdict |
| `failed` | son orchestrateur est en échec ou perdu (`failed`, `lost`) |
| `running` | une de ses sessions, ou une session de leurs arbres, démarre ou tourne |
| `queued` | son orchestrateur est retenu par une gate souple (`held`), ou le board est plein et elle attend son tour (ADR 0034) |
| `unstarted` | son type lui donne un orchestrateur, elle n'en a pas, et il y a de la place (la pause l'a refusé à sa création) |
| `idle` | son orchestrateur se repose, rien n'est attendu, elle n'est pas à un état de fin |
| `manual` | son type ne lui donne pas d'orchestrateur, et rien n'est attendu : elle avance à la main |

Le premier qui tient l'emporte : `done`, puis `asks`, `awaits` et `failed` dans l'ordre que dit son board (D3), puis `running`, `queued`,
`unstarted`, `idle`, `manual`. Une décision attendue qu'une session peut prendre ne fait pas `awaits` : l'orchestrateur peut la
prendre. Une carte n'attend jamais les deux : `asks` passe toujours avant `awaits`, la réponse d'abord, le verdict ensuite. Aucun nom d'état n'entre dans le calcul, ni rien de ce qu'un board fait faire à ses orchestrateurs : la v5 ne connaît pas
les états, elle connaît les sessions de la carte et ce qu'on attend d'elle.

**D2. Le board déclare ses états de fin** (le Directeur, 2026-11-09 : « l'état de fin est également défini dans le board »). Un état
porte `end = true` : une carte qui y entre a fini (`done`), quoi que fassent ses sessions. Zéro, un ou plusieurs par board. On ne le
déduit pas des `from` : un état sans `from` s'entre de partout, y compris d'un état de fin (`framing` dans l'exemple du dépôt,
`docs/examples/self.toml`).

**D3. Le board déclare le seuil d'attente et l'ordre entre « à toi » et « en échec »** (« à toi » : `asks` ou `awaits`) (le Directeur, 2026-11-09 : « le seuil
d'attente doit être défini dans le board. L'ordre de priorité entre à toi et en échec aussi »). Une section facultative :

    [activity]
    first = "failed"    # quand une carte attend le Directeur (`asks` ou `awaits`) et que son orchestrateur a échoué : "awaits" (défaut) ou "failed"
    late = 60           # minutes : une carte qui attend le Directeur depuis plus longtemps est en retard (défaut : jamais)

Une carte **en retard** est une carte `asks` ou `awaits` depuis plus de `late` minutes (un seul seuil pour les deux : il pèse le mot courant) ; la brique le dit dans sa vue (`late`), avec son
horloge. Sans `late`, une carte n'est jamais en retard : le core ne fixe aucun seuil.

**D4. On compte toutes les sessions de la carte, et leurs arbres** (le Directeur, 2026-11-09 : « On compte toutes les sessions »).
Ce qu'un orchestrateur délègue lui appartient, pas à la carte ; et depuis que la fin d'un run d'une sous-session réveille son owner
(ADR 0015, la sous-session), une session qui délègue se repose pendant que ses sous-sessions travaillent : sans leurs arbres, une
carte au travail paraîtrait à l'arrêt et son coût ne compterait que l'orchestrateur. La brique Session lit, pour plusieurs owners en une fois
(`owners`), les sessions de chacun et, pour chaque session, ce que fait et coûte son arbre (ses sessions dans un run, son coût, elle
comprise). Elle ne nomme toujours aucune brique au-dessus : un owner reste une clé opaque (ADR 0016). C'est une lecture du registre
seul : le board la relit à chaque tour.
Une sous-session qui attend sa place (un message en attente, sous l'orchestrateur ou plus bas, archivée ou non) est du travail à
venir comme l'est celui de l'orchestrateur : la carte est alors `queued` et non `idle`, et tient sa place de capacité, mais un run
en cours (`running`) reste prioritaire ; un orchestrateur `failed` ou `lost` garde l'ordre de D3, que ce cas ne change pas.

**D5. Relancer, c'est demander à l'orchestrateur où en est la carte** (le Directeur, 2026-11-09 : « Relancer contacte
l'orchestrateur pour voir où ça en est »). La console l'offre sur une carte `failed` ou `idle` (« Démarrer », sur une carte
`unstarted`). C'est un verbe de la carte, `relaunch` (`debussy card relaunch --id 12`, `POST /cards/{id}/relaunch`) : un tell à
l'orchestrateur dont la brique dit les mots, comme son premier message (`briefed`) : relire la carte, dire où elle en est (D6),
reprendre où il en était. Sur une carte qui n'a pas d'orchestrateur, il le démarre, avec son premier message seul. Un verbe plutôt
qu'un tell sans texte : une session qui oublie son texte ne relance rien par mégarde.

**D6. L'avancement, maintenant** (le Directeur, 2026-11-09 : « l'avancement maintenant »). Une ligne du journal, `progress`, où qui
travaille sur la carte, son orchestrateur d'abord, dit en quelques mots où elle en est : `debussy card progress --id 12 "Plan validé,
deux sous-sessions construisent"`. Une ligne, 120 caractères au plus (les règles d'un titre, `kernel.text`), signée, refusée sur une
carte archivée. La dernière est dans la vue de la carte, avec son heure : c'est le message d'une carte au travail. Le premier message
de l'orchestrateur lui donne la commande, et la relance (D5) lui en demande une. C'est un genre du core, comme `state` ou
`decision`, écrit par son verbe (`Cards.progress`) : l'activité le lit, aucun type ne le déclare. Les genres du core sont donc
`created`, `state`, `archived`, `unarchived`, `artifact`, `decision` et `progress` (amende l'ADR 0022, D4).

**D7. La carte garde l'heure de son entrée dans son état** (`state_at`, une migration qui la remplit depuis le journal). « Depuis
quand » est la durée la plus utile d'une carte, et `updated_at` bouge aussi à l'archivage.

**D15 (amendement, carte 10 ; l'ordre, le retard et la file de `asks` sont remplacés par D16). Un questionnaire ouvert fait `asks`, non `awaits`.** Le Directeur (2026-11-11) : quand des questions sont
en attente sur la carte, elle attend une séance interactive, et elle doit le dire ainsi ; trancher est réservé au verdict. Et une fois
les questions déposées, « à l'arrêt » n'est pas tout à fait vrai : au pire, les réponses vont à la file de l'orchestrateur. Un neuvième
mot, `asks` (la console : « Questions »), ne s'applique qu'aux questions ouvertes de la version courante d'un questionnaire (ADR 0025,
D3 bis) ; les décisions que le Directeur seul prend et les lignes du journal qui attendent restent `awaits`. `asks` ne masque pas le
travail : l'ordre devient `done`, puis `awaits` et `failed` (D3), puis `queued` pour son tour (sa place dans la file du board ou de
son état), `running`, **`asks`**, puis `queued` pour une gate souple ou un message de sous-session en attente, `unstarted`, `idle`,
`manual`. Tant que l'orchestrateur travaille (ou attend son tour), la carte dit ce travail : les réponses iront à sa file. Une carte qui
`asks` n'est jamais `late` (le retard est celui d'un verdict attendu), ne figure pas dans la file du Directeur
(`Cards.awaiting`) ; `since` est la plus ancienne question ouverte. L'attention de l'instance (`instance/attention.py`) est celle de
l'instance, pas des cartes : elle n'en dit rien. Le mot « verdict » pour ce que `awaits` désigne reste à trancher (la console dit
encore « Trancher » à la tuile d'un `awaits`).

**D16 (amendement, carte 21). Deux attentes : `asks` passe avant `awaits`, et prime sur D15.** Le Directeur (2026-11-11) : « la
carte 21 supersede la carte 10 : tu gardes de 10 ce qui ne contredit pas 21, mais 21 est le comportement cible ». `asks` est ce que le
Directeur doit répondre : les questions ouvertes d'un questionnaire (D15) et les lignes du journal qui attendent une réponse. C'est une attente, non une courtoisie : elle passe avant `awaits` (le verdict n'est attendu qu'une fois la dernière réponse
donnée : une carte n'attend jamais les deux), avant `running` et `queued` ; `[activity] first` ordonne « à toi » (`asks` ou `awaits`)
et `failed`. Elle compte pour `late` (un seul seuil), figure dans la file du Directeur (`Cards.awaiting`, les `asks` d'abord, chacun
par ancienneté : c'est l'ordre de la navigation automatique) ; `since` est la plus ancienne réponse attendue. Ce que D15 garde : le
mot, les questions de la version courante d'un questionnaire, et la console qui les pose. Ce que D16 remplace : la place de `asks` dans
l'ordre (D15 la met après `running`), son retard, sa file, et la tuile (« Réponse attendue » / « Verdict attendu », le pied
« Répondre » / « Trancher »). Le mot « verdict » est donc tranché : c'est `awaits`.

**D17 (amendement, carte 50). Une attente légitime fait `running` ou `queued`, jamais `idle`.** Une carte dit à son cycle ce qui avance pour elle
hors du run de son orchestrateur (`cycle.Wait`) : une délégation au travail (`running`, « rapport de reviewer (session relecture) »), un
message qui attend une place pour l'une de ses sessions (`queued`, « message à card-7, attend une place »), un job de la file qu'une de ses
sessions a demandé (`queued`, « 415 « debussy test », en file n° 2 », ou `running`, « …, en cours » ; `build.py` passe à Card les jobs vivants, qui les
rattache à la carte de leur session, la file lue verrou relâché). Le « depuis » est celui de
l'attente (le départ de la délégation, l'arrivée du message), non celui du repos de l'orchestrateur. `failed` reste premier (le Directeur,
carte 50, Q2) : une délégation au travail ne l'efface pas. Un `idle` qui doit un dépôt reste `idle` (Q3). La veille (ADR 0046) n'est pas
touchée : elle lit le mot, et ne signale donc plus ces cartes.

## Ce que la vue d'une carte porte de plus

La vue d'une carte sur son board (`PlacedCard`) et son détail (`CardDetail`) portent la même `activity`, un `CardActivity` : `word`
(le mot de D1), `since` (depuis quand dure cette activité : l'entrée dans l'état pour `done`, `running` et `manual` ; la plus ancienne ligne qui attend pour `asks` ; le dernier dépôt
des artefacts de la décision attendue pour `awaits`, jamais avant la dernière réponse reçue ; la fin du dernier run de l'orchestrateur pour `failed` et `idle` ; sa création
pour `queued`), `late`, `orchestrator` (son nom), `active` (ses sessions et celles de leurs arbres dans un run), `cost_usd` (ce
qu'elles ont coûté), `deposited` (les types d'artefact déposés, et combien), `progress` et `progress_at` ; `state_at` sur la carte.
Une heure, jamais une durée : la console calcule « 12 min » à l'affichage.

## Options écartées

- **Les règles dans la console**, comme en v4 : c'est le domaine qui décide si une carte attend le Directeur ou est à l'arrêt, et la
  CLI et le master doivent pouvoir le lire.
- **Une activité gardée** (une colonne de `cards`) : elle change avec les sessions, que la carte ne garde pas ; la garder ferait deux
  vérités.
- **L'état de fin déduit des `from`** : faux dès qu'un état s'entre de partout.
- **Un seuil ou un ordre fixés par le core** : le Directeur les veut au board ; le core n'en fixe aucun.
- **Un ordre complet des activités déclaré par le board** : seul le choix entre `awaits` et `failed` en est un ; `done` d'abord et
  `running` avant `idle` ne se discutent pas.
- **Ne compter que l'orchestrateur** : ses sous-sessions travaillent et coûtent pour la carte.
- **L'avancement comme un genre que le type déclare** (ADR 0022) : le core ne saurait pas quelle ligne lire pour l'activité.
- **L'avancement dans le titre de l'orchestrateur** (`annotate`) : un titre dit à quoi sert une session, et il s'écrase ; le journal
  garde l'histoire.

## Ce qui suit

Une question de l'orchestrateur au Directeur, genre qu'un type peut déclarer (ADR 0022), ne rend pas encore la carte `awaits` : à
son premier besoin, le type dira quels genres attendent une réponse (livré : `answers`). Puis l'artefact-lien
(la PR), un retard pour d'autres activités ou par décision, à leur premier besoin ; dans la console, la tuile `BoardCard` qui dessine
tout cela, et les états de fin repliés aux plus récentes.

## Amendement (carte 641) : « en attente » n'est pas « à l'arrêt »

Un mot de plus, `blocked` : la carte serait `idle`, et la gate de l'état suivant de son parcours n'est tenue que par les cartes qui la
bloquent. Elle attend, personne n'a rien à faire. Un amont fermé ou archivé avant l'état nommé n'est plus attendu : la carte reste
`idle`. `failed` et `unstarted` l'emportent. La console ne propose pas « Relancer ».

## Amendement (audit UX, point 20) : un retard a un degré

Une heure et quatre jours d'attente se disaient du même « en retard ». `Doing` porte `late_by`, le nombre entier de fois que l'attente a
couvert le seuil du board (0 : dans les temps) ; None quand le board n'a pas de seuil ou que la carte n'attend pas le Directeur. `late`
s'en déduit (`late_by` ≥ 1). Entier, il ne change qu'à chaque seuil franchi : une vue relue ne bouge pas à la minute. La console en fait
trois tons : neutre sous le seuil, ambre jusqu'à quatre fois, rouge à partir de quatre. Le core ne fixe toujours aucun seuil ; les
exemples de boards (`docs/examples/`) passent d'une heure à une demi-journée.
