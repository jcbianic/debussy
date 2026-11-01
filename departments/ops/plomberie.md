# La plomberie de la Guildery : ticks, files, qui écrit, qui lit

Proposition 2026-11-01-d2 (série Observabilité). Un prototype jetable, en
lecture seule, avant de construire l'écran : rien du tick ni des consoles ne
change.

- **L'instantané** : `python3 bin/lib/plumbing.py [--home DIR]` écrit le JSON
  du circuit sur stdout ; `--html FICHIER` écrit en plus la page, avec
  l'instantané embarqué. `--no-dry-run` saute `bin/tick --dry-run` (3 à 4 s sur
  l'état réel), `--no-systemd` saute la lecture des unités.
- **La page** : [prototypes/plomberie.html](prototypes/plomberie.html), produite
  sur l'état réel le 2026-11-01 à 00:58 (Paris). Elle est aussi son propre
  gabarit : relancer `plumbing.py --html` sur elle la remet à jour.
- **Ce qui est gardé d'un message** : son nom de fichier, sa date, `from`,
  `to`, `thread` ; jamais son corps.

## La carte du circuit

### Qui émet le tick

| Émetteur | Comment | Où |
|---|---|---|
| Minuteur | `guildery-tick.timer` (`OnCalendar=minutely`) démarre `guildery-tick.service`, qui lance `bin/tick` | `~/.config/systemd/user/guildery-tick.{timer,service}` |
| Répondeur Discord | `bin/lib/svc start guildery-tick.service` quand le Director écrit sur Discord | `bin/responder` (sa liste d'outils permis) |
| Console | `wake()` : `bin/lib/svc start guildery-tick.service` à chaque écriture du Director | `bin/console` (`def wake`) |
| Fin de session | à la fin d'un gouverneur, d'un `dept-*` ou d'un `committee` : `bin/tick --followup` | `bin/guildery` (`_finish`) |

La console est un quatrième émetteur, absent de la carte de la proposition :
elle passe par le même service que le minuteur et le répondeur.

Un seul passage à la fois : `runtime/tick.lock` (`flock`). Un tick régulier
qui le trouve tenu saute (« skip: previous tick still running », mais il fait
quand même avancer la file de démarrage, `bin/spawn-drain`) ; un followup
attend jusqu'à 5 min. Une étape de plus de 30 s laisse une ligne
`step <id> <nom> <s> s` dans `runtime/logs/tick.log`.

### Les files, qui y écrit, quelle étape les lit

| File | Qui y écrit | Lue par | Ce qui la vide |
|---|---|---|---|
| `bridge/inbox/*.md` | la console et le répondeur (le Director), `bin/guildery send --thread` (un agent) | étape **2** route | déplacé dans `bridge/inbox/to-<agent>/` (`to:` du roster ou `committee`, sinon le gouverneur) |
| `bridge/outbox/*.md` | les sessions (leurs réponses), l'étape 2 (`/new`) | étape **2b** | posté sur Discord ou rangé dans `sent/` |
| `runtime/land/<slug>` | l'étape 2c, quand `bin/land` refuse | étape **2c** land | pas une file : le dernier refus d'une branche (« code tête »). La branche repasse quand sa tête bouge (code 1 : au passage suivant). Branche disparue : résidu, que plus rien ne lit |
| `runtime/improve-queue/<id>` | `bin/guildery spawn` (pool plein) | étape **2c** improve-queue | une place libre : un courrier « relance » au gouverneur, le fichier part |
| `runtime/spawn-queue/*.json` | `bin/guildery spawn` (écart `SPAWN_GAP_S`, machine saturée) | étape **4** (`bin/spawn-drain`, aussi à un tick sauté) | le plus ancien démarre, un par passage |
| `bridge/inbox/to-<agent>/*.md` | l'étape 2 | étape **4b** dispatch, reprise à l'étape 6 | un tour de `bin/converse <agent>` (`bin/committee`) ; les messages du fil passent dans `runtime/to-<agent>.spawned` |
| `runtime/mailboxes/governor/*.md` | `bin/tick` (land, drive, digest, relance, disque, publication), `bin/sweep`, `bin/guildery` (fin de session, `send governor`) | étape **6** gate | le run ops du gouverneur (`bin/guildery spawn governor`) |
| `runtime/mailboxes/<autre>/*.md` | d'anciens `bin/guildery send` (refusés depuis le 2026-10-07) | personne | rien |

Hors du tick, non cartographiées par le prototype : `runtime/tell/` (les
messages du Director à une session en cours, livrés par `bin/guildery`) et
`runtime/verify/queue/` (la file de vérification, son propre ouvrier).

### Ce qui reste coincé

- **L'orphelin d'une boîte d'agent.** L'étape 4b ne relance jamais un message
  déjà listé dans `runtime/to-<agent>.spawned` (« no hot loop »). Si le tour
  lancé dessus finit sans le ranger dans `processed/`, il reste dans la boîte,
  et plus rien ne le reprend ni ne le montre. Le prototype le compte orphelin,
  en rouge.
- **Le courrier d'un autre agent que le gouverneur.** Personne ne lit
  `runtime/mailboxes/<agent>/` sauf `governor` : tout fichier là est orphelin.
- **Un refus d'atterrissage dont la branche a disparu.** L'étape 2c ne lit
  `runtime/land/<slug>` que pour une branche `improve-*` qui existe : le reste
  est un résidu, compté mais pas « en attente ».

### Arrêts et verrous

| Fichier | Effet |
|---|---|
| `operating/PAUSE` | le tick s'arrête à l'étape 3 : aucun tour, aucun chantier |
| `runtime/quota.hardstop` | arrêt dur du quota hebdo, étape 3 |
| `operating/NO_BUILD` | chantiers à l'arrêt : pas d'étape 5a', pas de drive (5c) |
| `operating/NO_IMPROVE` | 2c sautée : rien n'atterrit, la file d'amélioration attend |
| `runtime/tick.lock` | tenu pendant un passage (lu dans `/proc/locks`, sans le prendre) |

## Ce que le prototype a montré (2026-11-01, 00:58 Paris)

Captures, servies au Director avec la preuve (non versionnées) :
`bridge/review/improve-2026-11-01-d2-*-390.png` et la page elle-même,
`bridge/review/improve-2026-11-01-d2-plomberie.html`.

- **2 orphelins, en rouge** : `bridge/inbox/to-security/20261019T162437-product-to-security-3659621.md`
  (de product, fil grill-1.4.6, 12 j 7 h) et
  `bridge/inbox/to-data/20261022T124107-product-to-data-573343.md`
  (de product, fil scope-1.4.5, 9 j 11 h), chacun dans le `.spawned` de sa
  boîte. Le dry run du tick le confirme : à l'étape 4b il ne ferait que
  `touch runtime/to-data.spawned` et `touch runtime/to-security.spawned`,
  aucun tour.
- **12 en attente** hors résidus : 5 courriers du gouverneur (le plus vieux
  48 min, un run du gouverneur venait d'être réveillé, « mail=5 »),
  4 améliorations en attente du pool, 1 refus d'atterrissage en vigueur
  (improve-2026-10-31-d8, code 3), les 2 orphelins.
- **9 résidus** sur les 10 fichiers de `runtime/land/` : leurs branches
  n'existent plus.
- **Le tick** : un passage tenait le verrou, à l'étape « 2c land ». La veille
  (2026-10-31) : 416 étapes de plus de 30 s, dont 332 à « 1 reconcile » et 80 à
  « 5 sweep », et 454 ticks sautés parce qu'un passage tenait le verrou.
- **Les comptes** de chaque file (26 répertoires) égalent ceux d'un `find` sur
  le même état, et aucune ligne du corps d'un message n'apparaît dans
  l'instantané (voir la preuve, `bridge/review/improve-2026-11-01-d2.md`).

## Questions au Director pour la vraie construction

1. **Quelle console ?** Une page de la v2 (`console2/app/pages`, l'instantané
   servi par la passerelle) ou un onglet de la v1 (`bin/console`, qui surveille
   déjà les boîtes `to-*` et les mailboxes pour se rafraîchir) ?
2. **Vivant ou à la demande ?** L'instantané sans le dry run coûte une demi-
   seconde ; avec, 3 à 4 s, et il lance un `bin/tick --dry-run` par lecture.
   Rafraîchi en continu (sans le dry run, lui à la demande), ou tout à la
   demande ?
3. **Alerter sur un orphelin ?** Un orphelin aujourd'hui ne réveille personne.
   Le tick devrait-il prévenir (une notification, un courrier au gouverneur),
   au-delà de quel âge, et que faire de l'orphelin : le relancer, le ranger
   dans `processed/`, ou te le laisser trancher ?

Reste après ce lot : l'écran réel dans la console, cadré sur ces réponses.
