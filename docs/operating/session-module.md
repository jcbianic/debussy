> **Remplacé par l'[ADR 0013](../adr/0013-session-module.md) (2026-11-08).** Ce document décrit une conception **abandonnée** : identités, relève, hôte résident, urgences `next/now/later`, six verbes `session`, files `runtime/tell/` et `runtime/spawn-queue/`. Ce qui s'applique : l'ADR 0013 (`tell`, `get`, `list`, `stop`, un nom par session, un registre SQLite). Le texte ci-dessous est gardé comme trace de la conception ; ses commandes (`guildery …`) n'existent plus : voir `bin/debussy session tell|show|list|stop`.

# Le module de session de la Guildery (conception finale, 2026-11-06)

Lecteurs : le Directeur, qui valide en lisant ; l'agent qui implémente R0, R1 puis R2, test d'abord, sans rien demander ; les
suivants. Statut : **conception close**. La tranche 1 est écrite et revue (PR #64, fusionnée dans la branche de conception, pas
encore dans `main`) ; R0, R1 et R2 sont spécifiées ici jusqu'au commit ; aucune ligne de production n'est écrite par ce document.
Base lue : `main` à `e3af8f0` et la branche `claude/session-resident-design` à `83c989e` ; `docs/operating/architecture.md` (§ 2, § 3),
`docs/operating/runtime.md`, `AGENTS.md`. Vocabulaire de conception : celui du skill `codebase-design` (module, interface, profondeur,
seam, adaptateur, levier, localité). `docs/operating/architecture.md` décrit le code existant et n'est pas modifiée par ce document :
**à mettre à jour à la livraison de R1** (§ 3.1 `resident.py`, `session_gc.py` ; § 3.2 `agent_host.py`, `Launch` ; § 3.3
`identities.py` à six verbes, `_tick_sessions.py`).

## Sommaire

0. Statut et décisions · 1. En bref · 2. Ce qui existe, ce qui manque · 3. Le modèle (identité, génération, run, processus ;
deux machines d'états et leur croisement) · 4. L'interface (six verbes, `View`, erreurs, le CLI `session`, l'auto-fermeture) ·
5. Ce qui est caché dedans · 6. Ports, adaptateurs, l'hôte, disposition · 7. Règles pures · 8. Livraison, accusés, ordre,
pannes · 9. Coût, budget, contexte, mémoire, pool · 10. Ramassage (garbage collection) et supervision · 11. Console v2 ·
12. Configuration et journal · 13. Stockage, migration, garde de coexistence · 14. Surface de test · 15. Sondes · 16. La
tranche 1 · 17. R0 · 18. R1 · 19. R2 · 20. Les tranches suivantes · 21. Alternatives écartées · 22. Risques résiduels ·
23. Ce qui reste au Directeur · 24. Glossaire

## 0. Statut et décisions

**Ferme** : décidé par le Directeur, ou conséquence directe d'une sonde. **Défaut modifiable** : retenu par défaut, une ligne de
configuration le change sans code. **À mesurer** : une valeur provisoire qu'une mesure nommée confirme ou corrige.

| # | Décision | Valeur | Statut |
|---|---|---|---|
| 1 | Ce qu'appelle la Guildery | une **session** (l'identité, durable, par son nom `<rôle>[@<fil>]`) ; chaque exécution est un **run** ; ce qu'on lui adresse est un **message** | ferme |
| 2 | Le processus | **résident** par session active, pour les rôles que la table marque `resident` : un `claude -p` en flux d'entrée tenu par un hôte détaché ; les messages arrivent pendant qu'il travaille | ferme |
| 3 | Lecture d'un message pendant un run (`next`) | lu entre deux appels d'outils du même run (V1) ; un outil lent retarde la lecture jusqu'à sa fin (seul `now` coupe) | ferme (V1) ; durée d'un outil lent : à mesurer (V1b) |
| 4 | Urgence par défaut | `next` ; `later` attend la fin du run ; `now` coupe le run | ferme |
| 5 | Qui peut couper (`now`) | le Directeur seul (bouton console « Arrêter et dire ») ; jamais un superviseur ni le moteur | défaut modifiable |
| 6 | Le processus est un cache | la vérité est le fichier de session, la transcription Claude et la file de la Guildery ; perdre le processus coûte au plus le run en cours | ferme |
| 7 | Fin d'un processus (hors fermeture) | arrêt seul après inactivité : **10 min** (cartes), **15 min** (conversations) ; aussi `max_hours`, `RESIDENT_MAX`, budget, panne | défaut modifiable |
| 8 | Fin d'une session | par **jugement** : l'agent lui-même (`l'ancien `guildery` (supprimé, ADR 0013) session close`, toujours en vidange), l'appelant qui sait le sujet fini, un superviseur, le Directeur ; ou par la règle de durée de vie (`lifetime`) | ferme |
| 9 | Une session fermée | n'est **jamais rouverte** ; un message reçoit le refus 3 `CLOSED` et l'appelant le garde | ferme |
| 10 | Ramassage | un **plancher mécanique** (l'hôte, `tend` à chaque passe du tick, le ramassage à la mort) qui tourne sous PAUSE, NO_IMPROVE et budget épuisé ; au-dessus, le **jugement** des superviseurs (maîtres de tâches, Board Master) | ferme |
| 11 | Maîtres de tâches `tm-*` | en **parité** à leur tranche (aucune reprise `--resume` d'une session finie ; la résidence en service sur `main` depuis le 2026-11-06 reste telle quelle), puis reprise avec relève après une semaine de mesure | défaut modifiable (voir § 23, point 1) |
| 12 | Plafond de processus chauds | `RESIDENT_MAX=4` (≈ 210 Mo chacun mesurés sans outils) | à mesurer (V11) |
| 13 | Transport vers le processus | le **FIFO** déjà en service sur `main` (`Launch.resident`), accusés lus dans le flux ; pas de socket | ferme (§ 6.3) |
| 14 | Un processus par session Claude | au plus un `claude` vivant par session Claude ; une reprise pendant qu'un hôte vit passe par cet hôte | ferme (V10) |
| 15 | Accusé d'un message | `command_lifecycle` de son uuid ; le message n'est « remis » qu'au `result` de son run, pas à son départ | ferme (V5, V6) |
| 16 | Vocabulaire de l'interface et de la console | « session », « run », « message » ; plus de « tour » (gardé seulement où le code existant l'impose, § 24) | ferme |
| 17 | Le release train | hors périmètre (traité à part) | ferme |
| 18 | Coût d'un run coupé en pleine génération | non rapporté par `claude` (V8) : enregistré `cost_unreported`, borné par la rareté des coupures | à mesurer (quota) |

## 1. En bref

- **Une session par sujet, nommée, durable.** `service/identities.py` (classe `Identities`, nom de code de la session) connaît
  `card-2026-11-04-d18`, `tm-self-3`, `boardmaster`, `governor@proposal-2026-11-04-d18`. Les appelants ne connaissent ni
  `--resume`, ni `--session-id`, ni `runtime/tell/`, ni le FIFO, ni l'hôte, ni le verrou.
- **Six verbes** : `send`, `read`, `list`, `interrupt`, `close`, `tend` (plafond 7 ; la septième place reste libre). Ce qui varie
  d'un rôle à l'autre est une **donnée** : la charte d'une session, la table `operating/session-life.json`.
- **Un run = une exécution = un résultat** (`runtime/sessions/<run>.json`). Un processus résident en enchaîne plusieurs ; un
  processus par run reste le mode des rôles non résidents. Les lecteurs de runs (console, passerelle, `Ledger`, supervision) ne
  changent pas.
- **Le processus est un cache chaud.** Il naît au premier run d'une session froide, vit tant que des messages arrivent, s'arrête
  seul après `idle_minutes`, repart par `--resume`. Arrêter le processus (le **refroidir**) ne ferme pas la session.
- **Fermer** est durable et terminal (`memory/log/identities/closed/<nom>.json`, raison, auteur). L'agent ferme sa propre session
  quand il a fini (`l'ancien `guildery` (supprimé, ADR 0013) session close --reason finished`, toujours en vidange) ; s'il l'oublie, son processus s'arrête à
  l'inactivité, et sa session est fermée par la règle (`lifetime`) ou par un superviseur.
- **Ramassage à deux étages** : le plancher mécanique garantit qu'aucun processus ne survit à sa session ni à son inactivité, sous
  tous les drapeaux ; les superviseurs jugent ce qu'une règle ne sait pas (un sujet fini non déclaré).
- **Livraison** : R0 mesure le délai d'aujourd'hui ; R1 écrit le mécanisme, éteint (`RESIDENT=off`) ; R2 l'allume pour les cartes
  orchestrées et donne aux superviseurs leurs verbes de ramassage ; ensuite une tranche par famille d'appelants.

## 2. Ce qui existe, ce qui manque

Constats vérifiés dans le code (seuls ceux dont la conception dépend) :

- **Un enregistrement = un run** (`Sessions.open` écrit `runtime/sessions/<run>.json`) ; une reprise est un nouvel enregistrement
  (`resumed_from`) sur la même session Claude. Avant la tranche 1, rien ne nommait durablement « l'orchestrateur de la carte X ».
- **Reprendre ou repartir était décidé par chaque appelant** (`converse._previous` + `_converse.why_not_resumed`, `_tick_cards`,
  `bin/release-watch --resume prev`, `supervision.wake`, le governor par `spawn build-<pr> --resume`).
- **Les messages sont rangés par session Claude** (`runtime/tell/<session>/`), livrés à la fin d'un run (`Followups.ended` →
  `_deliver`) ou par `Control.deliver` (le tick).
- **Rien ne fermait** : une carte livrée gardait un orchestrateur réveillable. **La tranche 1 l'a corrigé pour `card-<id>`** (§ 16) :
  `Identities` (`send`, `read`, `close`, `tend`), `domain/session_life.py`, la garde de `Sessions` (une session fermée n'est ni
  écrite, ni démarrée, ni reprise). Elle est sur la branche de conception, **pas dans `main`**.
- **`main` a avancé de 53 commits** depuis la base de la tranche 1, dans les fichiers qu'elle touche (`_tick_cards.py` +101,
  `_tick_land.py` +54, `sessions.py` +17, `agent_runner.py` +60, `supervision.py` +159) : la session courte `card-rebase-<id>` (un
  conflit d'atterrissage), `supervise reland`, les listes `deny` et `--add-dir` d'une session produit, et surtout **un maître de
  tâches résident** (`b97cf50`, `SUP_RESIDENT=on`, `SUP_RESIDENT_MAX=1`, `SUP_RESIDENT_MAX_H=8`) : `Launch.resident` (le chemin
  d'un FIFO que le superviseur de run `_supervise` tient ouvert dans les deux sens), `agent_runner.feed(fifo, texte)` (hors port :
  le message suivant), un seul enregistrement de run pour toute la vie du processus, les plafonds « par réveil » comptés par
  `session#turn`. C'est un **premier adaptateur résident**, en service : la conception le reprend (§ 6.3) au lieu d'en écrire un
  second.
- **Les gardes** (`limits.allow`, `ROLE_OFF`, `RELEASE_OFF`, pool, écart et file des chantiers, `supervisor_caller`) sont au même
  endroit, dans `Sessions.open` et `Sessions.tell` : gardées telles quelles.
- `Sessions` a 9 verbes publics (inscrit dans `VERB_EXCEPTIONS`), `control` 13 ; `AgentRunner` et `ClaudeCli` sont à 8 (cliquet) :
  **aucun verbe de port nouveau**, seulement des champs de `Launch` et des fonctions du module adaptateur.

Ce qui manque, et que ce document ferme : un processus résident général (messages lus pendant un run, pour toutes les familles
qui le veulent), la distinction session / processus dans l'interface, l'auto-fermeture par l'agent, le ramassage des processus et
des sessions (plancher et superviseurs), la console, la configuration finale.

Test de suppression : supprimer `Identities` ferait réapparaître dans les 20 familles d'appelants (§ 20.2) la décision « reprendre
ou neuf », la relève, la fermeture, la file, l'adoption des anciens runs, et maintenant le choix « écrire dans le processus ou en
lancer un » et le ramassage : il gagne sa place.

## 3. Le modèle

### 3.1 Les objets

| Objet | Ce que c'est | Où il vit | Durée | Qui le fait naître et mourir |
|---|---|---|---|---|
| **session** (code : *identity*, `Identity`) | ce que la Guildery appelle par son nom ; un rôle et, pour une conversation, un fil | `memory/log/identities/<nom>.json`, puis `closed/<nom>.json` | de son premier `send` à sa fermeture ; jamais rouverte | naît au premier `send` avec une charte (ou adoptée depuis d'anciens runs) ; fermée par jugement (§ 4.6) ou par la règle |
| **génération** | une session Claude (une transcription, un uuid) au service de la session | la transcription de Claude Code ; `lineage` du fichier de session | jusqu'à la relève (`resume`) ou jusqu'à la fin de son processus (`fresh` résident) ou un seul run (`fresh` non résident) | ouverte par le premier run, par une relève, par un démarrage à froid d'une session `fresh` |
| **run** | une exécution : un ou plusieurs messages lus, un résultat, un coût, une fin (`done`, `failed`, `stopped`, `lost`) | `runtime/sessions/<run>.json`, son flux `runtime/logs/<run>.jsonl` | de son départ à son `result` | ouvert par `Sessions.open` (un run admis) ou par l'hôte (un **run porté**) ; réglé au `result` |
| **processus** | un `claude -p --input-format stream-json` qui reste ouvert entre les runs d'une génération | `runtime/hosts/<h>.json` (son hôte), `runtime/hosts/<h>.fifo`, `runtime/hosts/<h>.jsonl` | du premier run d'une session froide à son arrêt | lancé par la livraison d'un message à une session froide ; arrêté par l'hôte, `tend`, une fermeture, un refroidissement, une panne |
| **hôte** | le petit processus détaché (`setsid`) qui possède le processus : FIFO d'entrée, flux de sortie dans un fichier, découpe en runs, minuteries | `repository/agent_host.py` (le superviseur de run de `main`, étendu) | celle du processus | `ClaudeCli.start` d'un `Launch.resident` |
| **message** | un texte adressé à une session par un expéditeur (`director`, `engine`, `taskmaster`, `boardmaster`) | la file `runtime/identities/<nom>.inbox/` (avant le premier run) puis `runtime/tell/<session>/` ; `inflight/` (dans le processus), `sent/` (lu) | de son acceptation au `result` du run qui l'a lu | `send` ; rendu à l'appelant par une fermeture immédiate |

Le **rôle** (avant `@`) est ce que lisent la politique de modèle, les gardes, le pool. Le **fil** (après `@`) est la conversation
du Directeur à laquelle une session répond. La **charte** est ce que la session est (dossier, portée, département, contexte, cloud
ou local, expéditeurs permis : figés ; modèle, effort, outils, plafonds : évolutifs). La **continuité** dit ce que devient la
génération quand le processus est froid : `resume` (reprendre la même session Claude tant que la règle de relève le permet),
`fresh` (une génération neuve à chaque démarrage à froid), `ephemeral` (un run sans persistance Claude).

**Continuité × résidence.** Les deux axes sont indépendants : la continuité gouverne le démarrage **à froid** ; la résidence, le
temps où le processus reste **chaud**. `fresh` + résident = « une génération dure tant que le processus vit » : c'est exactement le
maître de tâches résident de `main` (une session ouverte jusqu'à `SUP_RESIDENT_MAX_H` ou la fin du jour, puis une neuve, le mémo
pour mémoire). `resume` + résident = le processus repart par `--resume` sur la même génération. `ephemeral` + résident : interdit
(une faute de la table).

### 3.2 La machine d'états de la session (durable)

L'état **stocké** est l'un de `open`, `closing`, `closed`. L'**activité** est dérivée des runs et des files, jamais stockée :
`none` (aucun run), `running`, `idle`, `held` (des messages attendent, une garde refuse), `interrupted` (le dernier run a été
arrêté par `interrupt` : `tend` ne la réveille pas ; seul un `send` la réveille).

```
                 send(charte) / adoption                       close(drain=False) ; close(drain=True) sans run ni file ;
   (absente) ───────────────────────────▶ OPEN ──────────────────────────────────────────────────────────▶ CLOSED
                                           │  ▲                    tend : règle de durée de vie (lifetime)        ▲
                     close(drain=True)     │  │ jamais                                                           │
                     avec run ou file,     ▼  │                                                                  │
                     auto-fermeture ──▶ CLOSING ── tend : plus de run, plus de file, processus froid ───────────┤
                                           │                                                                     │
                                           └── close(drain=False) ; tend : en vidange depuis SESSION_CLOSING_MAX_MIN ┘
```

| De \ à | `open` | `closing` | `closed` | Déclenché par |
|---|---|---|---|---|
| (absente) | `send` avec charte ; adoption à la première écriture | n/a | n/a | un appelant |
| `open` | `send`, `interrupt`, `tend` | `close(drain=True)` avec un run ou une file ; toute auto-fermeture | `close(drain=False)` ; `close(drain=True)` inactive et file vide ; `tend` (`lifetime`) | appelant, agent, superviseur, Directeur, `tend` |
| `closing` | **jamais** | `tend` tant qu'un run, une file ou un processus vit | `tend` (plus rien) ; `close(drain=False)` ; `tend` après `SESSION_CLOSING_MAX_MIN` (vidange bloquée : arrêt, messages rendus, incident) | `tend`, appelant |
| `closed` | **jamais** | jamais | `close` (idempotent : `already=True`) | n/a |

### 3.3 La machine d'états du processus (cache)

L'état du processus est lu dans `runtime/hosts/<h>.json` et la vie de ses pids, jamais dans le fichier de session.

```
 cold ──livraison admise──▶ starting ──system/init──▶ working ⇄ idle
   ▲                                                    │  ▲    │
   │                                       run porté,   │  │    │ inactivité, max_hours, refroidir, éviction,
   │                                       now ─────────┘  │    │ session closing/closed, relève, RESIDENT=off
   │                                                       │    ▼
   │◀── sortie 0 ────────────────────────────────────── draining (entrée fermée : le run en cours et ce qui est
   │                                                       │      en main dans le processus finissent, V13)
   │◀── sortie ─────────── stopping (SIGTERM au groupe) ◀──┘ grâce INTERRUPT_GRACE_S dépassée
   │                         ▲
   └──── panne, reboot ──────┴── close(drain=False), interrupt avec messages en main, orphelin
```

| État | Sens | Sortie vers | Déclenché par |
|---|---|---|---|
| `cold` | aucun processus ; la session n'a que sa transcription | `starting` | une livraison admise (`send`, `tend`) d'une session dont la règle dit `resident`, sous `RESIDENT=on`, sous `admit.lock` |
| `starting` | l'hôte a lancé `claude`, aucun `system/init` | `working` ; `cold` (échec de lancement) | l'hôte |
| `working` | un run travaille | `idle` (son `result`, rien en main) ; `working` (run porté, `now`) ; `draining` ; `stopping` | l'hôte ; `send` ; `close` ; `interrupt` |
| `idle` | chaud, aucun run | `working` (un message écrit) ; `draining` | `send`, `tend` ; l'hôte (`idle_minutes`, `max_hours`) ; `interrupt(cool=True)` ; éviction |
| `draining` | entrée fermée (EOF) ; `claude` finit le run en cours **et** les messages qu'il a déjà en main (V13), puis sort | `cold` | l'hôte |
| `stopping` | SIGTERM envoyé au groupe de l'hôte | `cold` | l'hôte, `tend` |

Le **repli** (`fallback`) n'est pas un état du processus : après trois morts de processus en dix minutes, la session est servie
par un processus par run jusqu'à sa génération suivante (§ 8.4).

### 3.4 Le croisement

| Session \ processus | `cold` | `starting`, `working` | `idle` | `draining` | `stopping` |
|---|---|---|---|---|---|
| `open` | normal | normal | normal | normal (inactivité, refroidissement) | normal (interruption dure) |
| `closing` | normal (`tend` finit la fermeture) | normal : la vidange | transitoire : l'hôte ferme l'entrée à la fin de chaque run quand la session est `closing` et que sa file est vide ; `tend` le fait sinon | normal | normal |
| `closed` | **seul état permis** | classe `closed-alive` : `tend` l'arrête (§ 10) | `closed-alive` | `closed-alive` (déjà en arrêt : `tend` vérifie la sortie) | `closed-alive` |
| absente ou illisible | n/a | classe `host-unowned` | `host-unowned` | `host-unowned` | `host-unowned` |

### 3.5 Qui déclenche quoi

| Acteur | Sur la session | Sur le processus |
|---|---|---|
| un appelant (le tick, la passerelle, le CLI) | `send` (la crée, la réveille), `close` quand il sait le sujet fini | indirectement : `send` le démarre ou écrit dedans |
| l'agent dans la session | `l'ancien `guildery` (supprimé, ADR 0013) session close` : sa propre session, toujours en vidange | aucun geste direct ; sa fermeture fait fermer l'entrée à la fin du run |
| le Directeur (console) | `send` (Écrire), `send(urgency="now")` (Arrêter et dire), `interrupt`, `close` | `interrupt(cool=True)` (Refroidir) |
| un superviseur (`supervise`) | `close` des sessions qu'il a en garde (§ 10.5) | `cool` (refroidir) |
| l'hôte | jamais (il ne lit que l'état) | tout son cycle : runs, accusés, inactivité, `max_hours`, budget, sortie |
| `tend` (le tick, chaque passe ; la fin de chaque run) | finit les vidanges, livre les files, ferme par la règle | le plancher mécanique : arrête ce qui survit à sa session, à son inactivité, au plafond, à son hôte |

## 4. L'interface

Module `core/src/guildery/service/identities.py`. Les types d'interface sont gelés (`@dataclass(frozen=True)`) ; `Charter`, `Closure`
et les règles pures vivent dans `domain/session_life.py` et sont ré-exportés. Les champs marqués **R1** s'ajoutent à la fin, avec
un défaut : un appelant de la tranche 1 ne change pas.

### 4.1 Signatures et types

```python
# domain/session_life.py (pur), ré-exporté
SENDERS = ("director", "engine", "taskmaster", "boardmaster")
REASONS = ("delivered", "abandoned", "retired", "lifetime", "director", "subject-gone", "superseded",
           "finished")                                   # R1 : « l'agent dit avoir fini » (auto-fermeture)
URGENCIES = ("next", "now", "later")                     # R1

@dataclass(frozen=True)
class Charter:
    # figés au premier send ; une valeur différente plus tard est une erreur 2
    cwd: str = ""; items: tuple[str, ...] = (); release: str = ""; dept: str = ""; context: str = ""
    where: str = "local"; senders: tuple[str, ...] = SENDERS; memo: str = ""
    # évolutifs : la dernière valeur donnée vaut pour les runs suivants
    model: str = ""; effort: str = ""; tools: str | None = None
    run_budget_usd: float | None = None; alert_usd: float | None = None; total_usd: float | None = None

# service/identities.py
@dataclass(frozen=True)
class Sent:
    outcome: str            # started | resumed | relieved | queued | held
    name: str
    run: str = ""           # le run démarré, repris ou porté
    generation: int = 0
    duplicate: bool = False # la clé était connue : rien d'ajouté (la livraison a été tentée)
    cause: str = ""         # held : PAUSE, POOL, NO_IMPROVE, five-hour, SPENT, QUEUED, CLOSED…
    reason: str = ""        # held : la phrase de la garde
    receipt: str = ""       # R1 : "" (dans la file de la Guildery) | queued | started (accusé par le processus chaud)
    cut: str = ""           # R1 : urgency="now" : le run coupé

@dataclass(frozen=True)
class Process:              # R1 : la vue du processus, None quand la session n'est pas résidente ou froide sans trace
    state: str              # cold | starting | working | idle | draining | stopping
    host: str               # l'id de l'hôte (= l'id du run d'ouverture)
    pid: int; claude_pid: int
    since: str              # ISO : lancement
    last_run_at: str        # ISO : fin du dernier run (l'inactivité se compte d'ici)
    runs: int; cost_usd: float
    idle_until: str         # ISO : l'arrêt seul prévu (inactivité ou max_hours, le plus tôt)
    fallback: bool = False  # la session est en repli (un processus par run)

@dataclass(frozen=True)
class View:
    name: str; role: str; thread: str
    state: str              # open | closing | closed
    activity: str           # none | running | idle | held | interrupted
    charter: Charter; closure: Closure | None
    generation: int; session: str           # la session Claude courante
    last: "Session | None"                   # le dernier run
    runs: int; cost_usd: float
    pending: int            # messages dans la file de la Guildery
    result: str             # le résultat du dernier run fini
    adopted: bool = False
    steps: tuple = ()
    inflight: int = 0       # R1 : messages écrits dans le processus, pas encore lus jusqu'au result
    process: Process | None = None          # R1
    klass: str = ""         # R1 : la classe de ramassage (§ 10.3) ; "" : rien à signaler

@dataclass(frozen=True)
class Closed:
    name: str; state: str   # closing | closed
    closure: Closure        # at, by, reason, note
    unsent: tuple[Message, ...] = ()        # rendus à l'appelant (et archivés) ; vide pour une vidange
    stopped: str = ""; already: bool = False

@dataclass(frozen=True)
class Change:
    name: str
    what: str               # started | delivered | relieved | held | closed | stopped
                            # R1 : cooled | evicted | reclaimed (messages rendus à la file) | collected (orphelin tué)
    run: str = ""; cause: str = ""; reason: str = ""

class Identities:
    def send(self, name, text, *, sender="engine", charter=None, awaited=False, urgency="next", fresh=False, key="") -> Sent
    def read(self, name, *, steps=0, wait_s=None) -> View
    def list(self, *, role="", state="", warm=None, limit=0) -> list[View]
    def interrupt(self, name, *, by, reason="", cool=False) -> View
    def close(self, name, reason, *, by, note="", drain=False) -> Closed
    def tend(self, name="") -> list[Change]
```

**Le plafond de 7 verbes.** Six verbes publics (`for_tree`, constructeur de classe, n'est pas compté, comme pour les autres
modules) ; aucun n'est ajouté par la résidence ni par le ramassage : `urgency` est un mot-clé de `send`, `cool` un mot-clé
d'`interrupt`, le ramassage une décision de `tend`. La septième place reste libre. Le port `AgentRunner` reste à 8 verbes.

### 4.2 Erreurs et codes

`sessions.SessionError(message, code, cause)`, déjà attrapée partout.

| Code | Cause | Quand |
|---|---|---|
| 1 | n/a | session inconnue (ni fichier, ni run, ni charte) ; fichier illisible (on échoue fermé) |
| 2 | n/a | nom, expéditeur, texte vide, raison inconnue, urgence inconnue ; une charte qui contredit un champ figé ; expéditeur hors `charter.senders` ; `urgency="now"` d'un autre expéditeur que `director` |
| 3 | `CLOSED` | la session est `closing` (un `send`) ou `closed` : **rien n'est écrit** ; le texte dit la raison, la date et l'auteur |
| 3 | `supervisor` | une session de superviseur qui parle comme le Directeur (`switches.supervisor_caller`) |
| 3 | `SELF` | auto-fermeture refusée : la règle du rôle dit `self_close: false`, ou un agent qui ferme une autre session que la sienne, ou `--now` depuis une session |

Les refus des gardes **après** acceptation ne lèvent pas : `Sent(outcome="held", cause=…)`. Il n'y a plus de code 4 : un run en
cours n'est pas une erreur, le message attend ou est lu pendant le run.

### 4.3 `send` : le seul geste qui fait travailler une session

1. Valide `name` (`session_life.parse`), `sender` (dans `SENDERS` et `charter.senders`), `text` non vide, `urgency` dans
   `URGENCIES` (`now` : `sender == "director"`, sinon 2). Un `director` venant d'une session de superviseur : 3 `supervisor`.
2. Prend le verrou de la session (`runtime/identities/<nom>.lock`).
3. Lit la session : fichier, sinon adoption (runs de même rôle et fil), sinon création depuis `charter` ; rien de tout cela : 1.
   `closing` ou `closed` : 3 `CLOSED`, rien d'écrit.
4. Une `charter` donnée à une session existante : un champ figé différent → 2 ; les évolutifs sont enregistrés.
5. `key` déjà vue (les 64 dernières, avec une trace : un run ou un message) → `duplicate=True`, on passe à la livraison. Sinon le
   message est **accepté** : un fichier dans la file (en-tête : `sender`, `at`, `awaited`, R1 : `uuid`, `urgency`).
6. Livraison (`session_life.next_move`, puis le chemin) :

| Situation | Un processus par run | Résident chaud | Résident froid |
|---|---|---|---|
| aucun run | `started` | n/a | `started` (hôte neuf) |
| inactive | `resumed` (`--resume`) | `resumed`, `receipt="started"` : écrit dans le processus, **aucun lancement** | `resumed` : hôte neuf par `--resume` (ou génération neuve si `fresh`) |
| relève due | `relieved` | `relieved` : l'ancien processus en vidange, un neuf sur une nouvelle session Claude avec la note de relève | `relieved` |
| un run travaille, `next` | `queued` (lu à la fin du run) | `queued`, `receipt="queued"` : écrit dans le processus, lu après les appels d'outils en cours (V1), ou par un run porté (V3) | n/a |
| un run travaille, `later` | `queued` | `queued`, `receipt=""` : dans la file, livré à la fin du run | n/a |
| un run travaille, `now` | le run arrêté puis repris avec le message : `resumed`, `cut=<run>` | `resumed`, `cut=<run>`, `receipt="started"` : le run coupé à la frontière d'outil, le suivant lit le message et continue le travail (V2) | n/a |
| une garde refuse | `held` | `held` (le message reste dans la file) | `held` |

`queued` veut dire « aucun run neuf n'est parti pour ce message ; un run en cours ou le suivant le lira » ; `held` « accepté, mais
aucun run ne le lira tant que la garde refuse ». `awaited` dit **qui attend** (un run qui part pour ce message lève l'allure et la
file des chantiers, jamais PAUSE, l'arrêt dur, un quota inconnu, NO_BUILD/NO_IMPROVE) ; `urgency` dit **quand un run qui travaille
le lit** : deux axes, deux mots-clés.

**Gardes de l'écriture dans un run qui travaille** : celles d'une reprise, **sauf** celles qui comptent les départs (pool, file des
chantiers, allure : le run est déjà admis). La garde de fermeture, PAUSE, l'arrêt dur, un quota inconnu et les drapeaux qui
tiennent le rôle (NO_IMPROVE pour `card-*`) retiennent l'écriture : `held`. **Arrêter est toujours permis, parler non** : un `now`
sous PAUSE coupe le run et le message reste `held`.

Idempotence : `key` (le tick l'utilise pour qu'un plantage entre `send` et son curseur ne double pas un relais) ; l'uuid du message
est déterministe quand une `key` est donnée (`uuid5(<espace Guildery>, "<nom>/<key>")`). Concurrence : sérialisé par session ;
deux sessions ne se bloquent pas. `fresh=True` : ce run ouvre une génération neuve quelle que soit la règle. Cloud
(`charter.where == "cloud"`) : un builder la première fois, ensuite `cloud_send` direct ; jamais résident.

### 4.4 `read` et `list` : lire l'état

`read(name, *, steps=0, wait_s=None) -> View` : lecture pure (une session adoptée n'est pas écrite) ; `name` peut être l'id ou un
préfixe unique d'un de ses runs (la console a des ids de run) ; `steps` : les derniers pas du dernier run ; `wait_s` : attend que
l'activité ne soit plus `running` (au plus `wait_s` s, par `Sessions.wait`, qui règle le run attendu). `View.process` lit
`runtime/hosts/<h>.json` et la vie des pids ; `View.klass` applique `session_gc.classify` (§ 10.3) : la console et les
superviseurs lisent la même classe que `tend`. 1 si inconnue.

`list(*, role="", state="", warm=None, limit=0) -> list[View]` : les sessions (ouvertes, en fermeture, fermées si `state="closed"`,
adoptées), les plus récemment actives d'abord ; `role` est un préfixe (`card-`, `tm-`) ; `warm=True` : celles dont le processus
vit ; `state="open"` ne lit pas `closed/` (coût borné). Elle ajoute les hôtes **sans session** (`runtime/hosts/*.json` dont la
session est absente) comme des vues `state=""`, `klass="host-unowned"` : le balayage global du Board Master et la console les voient.

### 4.5 `interrupt(name, *, by, reason="", cool=False) -> View`

- Un run travaille : il est arrêté. Un processus par run : `Sessions.stop` (SIGTERM au groupe, le superviseur ramasse). Résident :
  **si aucun message n'est en main dans le processus** (`inflight/` vide), l'interruption douce (message de contrôle `interrupt`
  écrit dans le FIFO, S3) : le run finit `stopped`, le processus reste chaud ; **sinon** SIGTERM au groupe de l'hôte (le processus
  refroidit, les messages en main reviennent à la file) : `claude` ne sait pas annuler ce qu'il a en main (`cancel_queued`
  n'existe pas en 2.1.318) et lirait ces messages aussitôt après l'interruption (V4). Pas de réponse de contrôle dans
  `INTERRUPT_GRACE_S` : SIGTERM. **Jamais SIGINT** (il arrête tout le processus, S8).
- L'activité devient `interrupted` (si un run a été arrêté) : `tend` ne la réveille pas ; ses messages restent dans la file ; le
  prochain `send` la reprend avec eux.
- `cool=True` (**refroidir**) : en plus, le processus s'arrête (EOF s'il est inactif ; sinon interruption puis EOF ; SIGTERM après
  la grâce). La session reste `open` ; aucun run arrêté → l'activité ne change pas.
- Sans run ni processus : rien, la vue. `by` est écrit dans l'événement (`session.interrupted`, `host.ended {reason: "cooled"}`).

### 4.6 `close(name, reason, *, by, note="", drain=False) -> Closed`

1. Verrou. Déjà `closed` → `Closed(already=True)`, la fermeture d'origine. Inconnue → 1. `reason` hors `REASONS` → 2.
2. `drain=True` et (un run, une file, ou un processus qui a des messages en main) → `closing` : tout `send` est refusé (3 `CLOSED`),
   ce qui était accepté est lu ; résident : l'hôte ferme l'entrée dès que la file de la Guildery est vide et qu'aucun message n'est
   en attente d'écriture (`claude` finit alors le run en cours et ce qu'il a en main, V13) ; `tend` ferme quand plus rien ne vit.
3. Sinon → `closed` tout de suite : le run en cours arrêté (résident : interruption, puis SIGTERM après la grâce ; **jamais EOF**,
   qui ferait lire ce qui est en main, V13) ; les messages de la file **et** ceux en main sont déplacés vers
   `memory/log/identities/closed/<nom>.unsent/` et rendus dans `Closed.unsent` ; les départs de `runtime/spawn-queue/` qui la
   nomment retirés (tranche 6) ; le fichier passe dans `closed/` ; événement `session.closed {name, reason, by, note, runs,
   cost_usd, unsent, stopped}`.
4. Fermée **depuis un run de cette session** (`GUILDERY_SESSION_ID` est l'un de ses runs) : toujours `drain` (une session qui se
   ferme ne se tue pas en plein run).

Pourquoi **rendre** les messages non lus plutôt que les jeter ou les livrer : les jeter perd la parole du Directeur ; les livrer
dans un dernier run rouvre ce que la fermeture devait clore ; seul l'appelant sait où ils vont (le tick les escalade, la console
les montre). L'archive et l'événement font qu'aucun ne disparaît si l'appelant les ignore.

#### 4.6.1 L'auto-fermeture par l'agent

C'est l'agent qui sait qu'il a fini. Le geste, depuis la session, par l'outil Bash qu'ont les rôles qui travaillent :

```
l'ancien `guildery` (supprimé, ADR 0013) session close --reason finished [--note "<une ligne : ce qui est fait, où>"]
```

- Le CLI lit `GUILDERY_SESSION_ID`, trouve le run et sa session (`rec["identity"]`, sinon `name_of(role, thread)`) et appelle
  `Identities.close(<sa session>, reason, by=<sa session>, note=…, drain=True)`. `by` est le nom de la session elle-même : le
  journal et la console disent « fermée par elle-même ».
- **Toujours en vidange** : le run qui appelle finit normalement (il peut encore écrire sa dernière mise à jour), ce qui était déjà
  accepté est lu, puis le processus s'arrête et `tend` passe la session en `closed`. Un message arrivé après reçoit 3 `CLOSED`.
- Raisons permises depuis une session : `finished`, `delivered`, `abandoned`, `superseded` (`director`, `retired`, `lifetime`,
  `subject-gone` sont à d'autres). Un nom de session donné en argument et différent du sien : 3 `SELF`. `--now` : 3 `SELF`.
- La règle du rôle peut l'interdire (`self_close: false`, § 12.2 : les sessions permanentes, les conversations du Directeur, les
  maîtres de tâches dont la garde décide la retraite) : 3 `SELF`, le texte dit qui ferme ce rôle.
- Hors d'une session (le terminal du Directeur) : `l'ancien `guildery` (supprimé, ADR 0013) session close <nom> --reason director [--now]`, `by="director"`.

**S'il oublie** : rien ne fuit. (1) Son processus s'arrête seul après `idle_minutes` (le plancher, § 10.2) : seule la mémoire
était en jeu. (2) Sa session reste `open`, ce qui ne coûte qu'un fichier : un message tardif la réveillera (c'est voulu tant que le
sujet vit). (3) Si le sujet est fini, l'appelant qui le sait la ferme (le tick à l'atterrissage d'une carte, `bin/sweep` à la
fusion d'une PR, la release archivée). (4) Sinon un superviseur la voit `idle-open` (§ 10.3) et la ferme ; (5) en dernier lieu la
règle `close.idle_days` la ferme (`lifetime`). L'oubli se compte : `session.closed` de raison `lifetime` ou fermé par un
superviseur alors que `self_close` était permis.

### 4.7 `tend(name="") -> list[Change]`

La passe idempotente. Appelée par le pas `sessions` du tick (toutes les sessions ouvertes ou `closing` et tous les hôtes, à
chaque passe, **sous tous les drapeaux**, § 10.2), par l'hôte à la fin de chaque run et de chaque processus (pour sa session), et
par les appelants qui veulent servir une file (`_tick_cards`). Pour chaque session, une décision de `session_life.next_move` ;
pour chaque hôte, une décision de `session_gc.collect` :

- `closed` avec un run ou un processus vivant → arrêté (`stopped`, `collected`) ;
- `closing` sans run ni processus : messages acceptés → livrés (`delivered`) ; plus rien → `closed` ; vidange plus longue que
  `SESSION_CLOSING_MAX_MIN` → fermeture immédiate (messages rendus, incident `closing-stuck`) ;
- `open`, inactive, non interrompue, messages en file → livrés (`delivered` ou `held`) ;
- `open` et la règle de durée de vie dit fini → `close(…, "lifetime", by="tend")` ;
- processus : inactif au-delà de `RESIDENT_OVERDUE × idle_minutes` → EOF (`cooled`) ; plus de processus que `RESIDENT_MAX` → le
  plus anciennement actif des inactifs en EOF (`evicted`) ; hôte mort → flux redécoupé, runs réglés, messages en main rendus à la
  file (`reclaimed`) ; `claude` vivant sans hôte, ou hôte sans session → SIGTERM puis SIGKILL (`collected`).

Rien ne se passe quand rien n'est dû : relancer `tend` est sans effet. Sous PAUSE et NO_IMPROVE, `tend` arrête et ferme, mais ne
démarre rien (les livraisons passent par les gardes, qui retiennent : `held`).

### 4.8 Le CLI : `l'ancien `guildery` (supprimé, ADR 0013) session`

| Commande | Effet | Codes |
|---|---|---|
| `session list [--role R] [--state S] [--warm] [--json]` | `Identities.list` : nom, état, activité, processus (état, depuis, inactif jusqu'à), file, en main, coût, classe | 0 |
| `session show <nom ou run> [--steps N] [--json]` | `Identities.read` | 0 ; 1 inconnue |
| `session close [<nom>] --reason R [--note N] [--now]` | § 4.6.1 (depuis une session : la sienne, en vidange) ; hors session : `by=director`, `--now` = `drain=False` | 0 (aussi quand elle est déjà en fermeture ou fermée : rien ne change) ; 1 ; 2 ; 3 `SELF` |
| `session latency [--days N] [--save]` | R0 : délai entre l'acceptation d'un message et sa lecture, par famille (médiane, p90) | 0 |
| `session _carried <run-ouvrant> <uuid>…` | interne (hôte seulement, comme `_finish`) : ouvre l'enregistrement d'un run porté | 0 ; 2 |

`session close` et `session list` sont permis à un superviseur (lecture ; sa propre session si sa règle le permet) ; les autres
gestes d'un superviseur passent par `supervise` (§ 10.5). Les anciennes commandes (`spawn`, `tell`, `stop`, `ps`) restent jusqu'à la
tranche 2, qui les fait passer par `Identities` (§ 20).

## 5. Ce qui est caché dedans

Chaque ligne est une décision qu'aucun appelant ne prend plus :

| Décision | Où elle vit | Avant (dispersé dans) |
|---|---|---|
| neuf ou reprise, sur quelle session Claude | `session_life.next_move` + la règle du rôle | `converse._previous`, `_tick_cards`, `bin/release-watch`, `supervision.wake`, le governor |
| relève et sa note | `session_life.relieve_due`, `handoff` | `_converse.why_not_resumed` |
| file, en-tête par expéditeur, livraison groupée | `Sessions.tell` / `_deliver_locked` (tranches 1-9), puis le module | `Sessions` |
| messages d'avant le premier run | `runtime/identities/<nom>.inbox/` | personne |
| idempotence d'un relais | `key` (et l'uuid qui en dérive) | les curseurs de chaque appelant |
| gardes | inchangées, dans `Sessions.open` (et l'écriture dans un run, § 4.3) | idem |
| « quelqu'un attend » | `awaited` | `--force` au hasard des appelants |
| écrire dans un run qui travaille, ou attendre sa fin, ou couper | `urgency` → `Launch.urgency` → l'hôte | `Followups.ended` → `_deliver` (toujours à la fin) |
| un processus par run ou résident, combien de temps chaud | la règle du rôle (`resident`), `RESIDENT`, `RESIDENT_MAX` | n/a ; `SUP_RESIDENT` pour les seuls maîtres de tâches |
| accusé, ordre, rien de perdu dans une panne | l'hôte (uuid, `inflight/`), `domain/resident.py` | n/a |
| le coût d'un run quand le flux le donne cumulé | l'hôte écrit la base ; `run_reading` soustrait | n/a (un seul enregistrement par processus pour le maître de tâches résident) |
| le plafond d'un run dans un processus qui en fait plusieurs | l'hôte (interruption à `run_budget_usd`) | `--max-budget-usd` par run |
| arrêt, ramassage, place de pool | `close`, `interrupt` → `Sessions.stop` / l'hôte | `Sessions.stop` direct |
| un seul processus par session Claude | `ClaudeCli.send` (un hôte vivant pour la session : on y écrit) | n/a (V10 : deux processus perdent un run en silence) |
| ramasser ce qui survit | `tend` + `session_gc.collect` (le plancher), puis les superviseurs | `stop-stray` de la tranche 1 ; le tick pour le maître de tâches résident |
| messages non lus à la fermeture | `close` : rendus + archivés | n/a |
| plafond cumulé d'une session | `charter.total_usd` (tranche 2) | `_tick_cards` (CARD_BUDGET_USD + grants) |
| cloud ou local ; éphémère | `charter.where` ; continuité `ephemeral` | `Sessions.open(cloud=…)`, `repository/side_ask.py` |
| les anciens runs ; la fermeture respectée par les anciens chemins | adoption ; la garde de `Sessions` (§ 13.3) | n/a |

## 6. Ports, adaptateurs, l'hôte, disposition

### 6.1 Dépendances

| Dépendance | Catégorie | Comment le module la reçoit | Adaptateurs |
|---|---|---|---|
| lancer un agent, lui écrire, l'arrêter | externe, un port | `AgentRunner` via `Sessions` | `ClaudeCli` par run, `ClaudeCli` résident (l'hôte), `FakeAgent` (deux modes) : un seam réel |
| les runs (enregistrements, gardes, file, livraison) | en processus | `Sessions` (l'étrangleur) | un, le vrai, sur `FakeAgent` en test |
| les fichiers d'état | local-substituable | `StateStore` sur un dossier temporaire en test | un (réel) |
| l'horloge | en processus | `clock` injectée ; le domaine reçoit le temps | n/a |
| la table de durée de vie | en processus | `rules` (lue par `for_tree`, passée en test) | n/a |
| la vie des pids | locale | `agent_runner._alive` (déjà), passée à `session_gc` comme des faits | n/a |

**Aucun port nouveau, aucun verbe de port.** Un `IdentityStore` à faux n'aurait qu'un adaptateur réel (seam hypothétique) ; un
port d'hôte aussi : l'hôte est un **détail de l'adaptateur résident** de `AgentRunner`.

### 6.2 Ce que le port gagne (des champs, pas des verbes)

`Launch` (`repository/agent_runner.py`) garde `resident: Optional[str]` (le chemin du FIFO, déjà sur `main`) et gagne en R1 :
`urgency: str = "next"`, `idle_s: int = 0` (0 : pas d'arrêt à l'inactivité, le comportement de `main`), `max_s: int = 0`,
`split: bool = False` (un enregistrement par run, § 6.3), `message_id: str = ""` (l'uuid du message). `Ref` gagne
`host: str = ""`. Le sens des verbes :

| Verbe du port | Par run (inchangé) | Résident |
|---|---|---|
| `start(launch)` | `_supervise` lance `claude -p` | lance l'hôte (FIFO, flux dans un fichier), qui écrit la première ligne |
| `send(session, launch)` | `--resume <session>` dans un nouveau processus | un hôte vivant tient `session` : la ligne est écrite dans son FIFO et l'accusé attendu (`RESIDENT_ACK_S`) ; aucun hôte vivant : un hôte neuf par `--resume` (« a message to an existing session », sa docstring) |
| `stop(ref)` | SIGTERM au groupe | interruption douce ou SIGTERM selon ce qui est en main (§ 4.5) |
| `events(ref)` | le flux du run | le flux du run, découpé par l'hôte (`runtime/logs/<run>.jsonl`) |
| `reap` | inchangé | inchangé (appelé à la fin du **processus**) |

`feed(fifo, texte)` (fonction du module, `main`) reste pour le maître de tâches résident jusqu'à la tranche 3, qui le fait passer
par `send` ; elle est alors supprimée.

### 6.3 L'hôte : le superviseur de run étendu, sur FIFO

`main` a déjà l'essentiel : `_supervise` détaché (`setsid`), qui tient le FIFO ouvert dans les deux sens (jamais de fin d'entrée
involontaire), écrit le flux de `claude` dans un **fichier** (sa mort ne tue pas `claude` par SIGPIPE), écrit `.rc`, appelle
`_finish` (réglage, ramassage, place de pool) et survit au tick, aux unités et à `bin/land` (il garde le code de son lancement).
**Tranché : l'hôte est ce superviseur**, extrait dans `repository/agent_host.py` et étendu ; pas de démon (un point unique de
panne, redémarré à chaque atterrissage), pas de tmux (pas de flux structuré), **pas de socket** (le FIFO suffit : l'écriture est
une ligne, l'accusé est lu dans le flux ; ni serveur ni limite de 108 octets).

Ce que l'hôte ajoute, en mode `split=True` (R1 ; `split=False` garde exactement le comportement de `main` pour le maître de
tâches jusqu'à la tranche 3) :

| Rôle | Comment |
|---|---|
| découper le flux en runs | chaque `system/init` ouvre un run, chaque `result` le règle ; le premier run est le run d'ouverture (`Sessions.open`), les suivants sont soit des runs admis (une livraison de `Sessions.open(resume=)` qui écrit dans le FIFO), soit des **runs portés** (des messages `next` arrivés trop tard pour le run en cours, V3) que l'hôte enregistre par `l'ancien `guildery` (supprimé, ADR 0013) session _carried` ; les lignes de chaque run sont copiées dans `runtime/logs/<run>.jsonl` (les lecteurs de runs ne changent pas) |
| accusés | il suit `command_lifecycle` : `queued` → le fichier du message passe dans `inflight/` ; `completed` du run → `sent/` |
| coût | il écrit `cost_base_usd` (le cumul du processus au départ du run) dans l'enregistrement ; `run_reading` soustrait (§ 9) |
| plafond d'un run | il estime le coût en cours (`run_reading._price` sur l'`usage` des messages `assistant`) et interrompt au plafond |
| fin d'un run | `_finish(<run>, rc, <pid>, keep_process=True)` : réglage et place de pool, pas de ramassage ; puis `tend(<nom>)` |
| fin du processus | EOF à `idle_s` sans run ni message en main, à `max_s` (au plus tôt la fin du run en cours), quand la session est `closing` sans file ou `closed`, à `error_max_budget_usd` ; `_finish(<run d'ouverture>, rc, <pid>)` : ramassage (`GUILDERY_SESSION_ID=<run d'ouverture>`), événement `host.ended` |
| état | `runtime/hosts/<h>.json` (`name`, `session`, `pid`, `claude_pid`, `opening_run`, `state`, `since`, `last_run_at`, `runs`, `cost_total_usd`, `fifo`, `idle_s`, `max_s`) écrit à chaque transition |

Exigences : le flux de `claude` va dans `runtime/hosts/<h>.jsonl` (un fichier, jamais un tuyau) ; un seul hôte par session Claude
(sous le verrou de la session et `runtime/hosts/admit.lock` : refus d'un second si un `runtime/hosts/*.json` de même `session` a
un pid vivant ; V10) ; le FIFO `0600` dans `runtime/hosts/` `0700` (même utilisateur unix : pas une frontière de sécurité, comme
`runtime/tell/`) ; avant l'EOF, l'hôte retire le FIFO du disque (un écrivain tardif échoue au lieu d'écrire dans le vide) ;
SIGTERM au groupe de l'hôte tue aussi `claude`. `<h>` = l'id du run d'ouverture. `GUILDERY_SESSION_ID` du processus = ce run,
pour toute sa vie : `supervisor_caller`, `supervise_verbs` et le ramassage le lisent. Arguments ajoutés au lancement résident :
`--input-format stream-json --replay-user-messages`.

### 6.4 Disposition finale (tranche 10)

```
api/cli/guildery.py, api/cli/_session.py ─▶ service/identities.py (Identities : 6 verbes)
                          ├─▶ service/_runs.py        (l'actuel Sessions, privé : lancer, régler, lister les runs, gardes)
                          ├─▶ service/_followups.py, _spawn_queue.py, _cloud.py, _tick_sessions.py
                          ├─▶ domain/session_life.py   (règles de la session) ─ domain/limits.py, domain/role_settings.py
                          ├─▶ domain/session_gc.py     (classes et décisions de ramassage)
                          ├─▶ domain/resident.py       (la machine pure de l'hôte)
                          └─▶ repository/agent_runner.py (port) ─ ClaudeCli (par run | résident ─▶ agent_host.py) | FakeAgent
```

Pendant les tranches 1 à 9, `service/sessions.py` reste public ; `Identities` n'en utilise que les verbes publics (`open`, `tell`,
`stop`, `output`, `list`, `wait`, `control.deliver`) : `test_no_module_reads_a_private_attribute_of_another` l'impose.

## 7. Règles pures

Ni E/S ni horloge : le temps (`now`, des instants ISO) et les documents sont des paramètres.

### 7.1 `domain/session_life.py` (tranche 1, étendu en R1 et tranche 3)

```python
IDENTITIES = "memory/log/identities"; CLOSED = IDENTITIES + "/closed"; LOCKS = "runtime/identities"
STATES = ("open", "closing", "closed"); CONTINUITIES = ("resume", "fresh", "ephemeral")
FROZEN = ("cwd", "items", "release", "dept", "context", "where", "senders", "memo")
EVOLVING = ("model", "effort", "tools", "run_budget_usd", "alert_usd", "total_usd")
SELF_REASONS = ("finished", "delivered", "abandoned", "superseded")        # R1

def parse(name) -> Name; def name_of(role, thread="") -> str      # rôle [a-z][a-z0-9._-]{0,79}, fil [A-Za-z0-9._-]{1,80}
def identity_of(doc) -> Identity | None; def doc_of(identity) -> dict     # None : illisible (traité comme fermé)
def wake_refusal(identity, path, *, unreadable=False) -> str | None       # path : tell | open | deliver (§ 13.3)
def charter_faults(stored, given) -> list[str]; def merged(stored, given) -> Charter
def last_run(runs) -> RunFacts | None
def next_move(identity, runs, pending, rule, now, *, fresh=False, unreadable=False) -> Move
#   start | resume | relieve | wait | nothing | finalize | stop-stray     (R1 : wait porte `write=True` quand le run en cours
#   est résident et chaud et l'urgence n'est pas later : écrire dans le processus au lieu d'attendre)
def urgency_fault(urgency, sender) -> str                                 # R1 : "" ou la phrase de l'erreur 2
def self_close_refusal(rule, reason, caller, name, now_flag) -> str       # R1 : "" ou la phrase du refus 3 SELF
def relieve_due(rule, gen, now) -> str; def close_due(rule, identity, runs, now) -> str          # tranche 3
def handoff(name, n, why, memo, last_result, messages) -> str; def debrief(name, memo, why) -> str  # tranche 3

@dataclass(frozen=True)
class Resident:                                                          # R1
    idle_minutes: int; max_hours: float = 0
@dataclass(frozen=True)
class Rule:
    key: str; continuity: str = "fresh"; handoff: str = "none"; memo: str = ""
    relieve: Limits = Limits(); close: Closing = Closing(); senders: tuple[str, ...] | None = None
    resident: Resident | None = None; self_close: bool = True; permanent: bool = False            # R1
def rules(doc) -> tuple[Rules, list[str]]; def rule_for(rules, name) -> Rule
DEFAULTS = {"card": Rule("card", continuity="resume")}    # R2 : + resident=Resident(10), tranche 3 : le fichier
```

`next_move` est la machine de la session entière ; elle se teste par table (§ 14.2).

### 7.2 `domain/resident.py` (R1) : la machine de l'hôte

```python
@dataclass(frozen=True)
class HostState:
    phase: str                    # starting | working | idle | draining | stopping
    run: str                      # le run en cours ("" : aucun)
    base_usd: float               # le cumul du processus au départ du run en cours
    total_usd: float              # le dernier cumul lu
    written: tuple[str, ...]      # uuids écrits par ce processus (jamais deux fois le même, V6)
    inflight: tuple[str, ...]     # uuids accusés queued, pas encore lus jusqu'au result
    run_msgs: tuple[str, ...]     # uuids lus par le run en cours (started)
    cut: str                      # uuid d'un `now` écrit pendant le run en cours
    interrupt_asked: bool; last_run_at: str; runs: int
def step(state, event, now, limits) -> tuple[HostState, tuple[Action, ...]]
#   event : une ligne du flux (dict) ou un événement de l'hôte : {"op": "wrote", uuid, urgency}, {"op": "tick"}, {"op": "eof"},
#   {"op": "exit", rc} ; limits : idle_s, max_s, run_budget_usd, prices
#   Action : open-run(uuids, carried) | settle-run(run, status, cost_usd, unreported) | inflight(uuid) | sent(uuid…) |
#            requeue(uuid…, redelivery) | interrupt | eof | sigterm | finish-run | finish-process(reason)
def split(lines) -> tuple[RunSlice, ...]       # un flux entier redécoupé (l'hôte mort) ; le dernier sans result : lost
def cost(result, base) -> float                # total_cost_usd - base (S5)
def message_id(name, key) -> str               # uuid5 déterministe ; uuid4 sans key (côté service)
```

Les règles que les sondes imposent à `step` (§ 15) : un run coupé par `now` se reconnaît au `command_lifecycle cancelled` du
message qui l'avait ouvert, **pas** au sous-type du `result` (`success` à vide quand la coupure tombe entre deux outils, V2 ;
`error_during_execution` en pleine génération, S4) → statut `stopped`, `cut_by` ; un run porté peut lire **plusieurs** messages
(V3 : trois `next` en un seul `result`) ; un `result` `error_during_execution` de coût 0 après une interruption → `stopped`,
`cost_unreported: true` (V8) ; un rejeu d'un uuid sans `command_lifecycle` est un doublon et n'ouvre rien (V6) ; à la mort du
processus, les messages lus par un run sans `result` reviennent à la file marqués `redelivery` (V5).

### 7.3 `domain/session_gc.py` (R1) : classes et décisions de ramassage

```python
@dataclass(frozen=True)
class HostFacts:   host: str; name: str; session: str; pid_alive: bool; claude_alive: bool; phase: str
                   since: str; last_run_at: str; idle_s: int; max_s: int; inflight: int
@dataclass(frozen=True)
class SessionFacts: name: str; state: str; unreadable: bool; activity: str; last_activity_at: str; closing_since: str
                    running: bool; resident_rule: bool; permanent: bool; subject: str   # subject : « card:live », « card:done »…
@dataclass(frozen=True)
class Thresholds:  overdue_factor: float = 2; closing_max_s: float = 3600; idle_open_s: float = 86400; grace_s: float = 10
CLASSES = ("closed-alive", "host-unowned", "process-orphan", "host-dead", "warm-overdue", "over-max",
           "closing-stuck", "idle-open")
MECHANICAL = CLASSES[:7]; JUDGMENT = ("idle-open",)
def classify(session, host, now, th) -> str                 # la première classe qui s'applique, dans l'ordre de CLASSES ; ""
def collect(sessions, hosts, now, th, resident_max) -> tuple[Act, ...]   # les actes du plancher (§ 10.2), triés, idempotents
def overdue(host, now, th) -> bool; def evictee(hosts, now) -> str        # le plus anciennement actif des inactifs
```

## 8. Livraison, accusés, ordre, pannes

### 8.1 Le chemin d'un message

1. `Identities.send` l'accepte (verrou, clé, fichier `runtime/tell/<session>/<stamp>.md`, en-tête `uuid`, `urgency`).
2. Un run travaille dans un processus chaud et l'urgence est `next` ou `now` : `Sessions.tell(..., urgency=)` →
   `runner.send(session, Launch(resident=<fifo>, urgency=…, message_id=U))` : la ligne `{"type":"user","message":…,"uuid":U,
   "priority":"next"|"now"}` est écrite dans le FIFO (écriture non bloquante, 5 s au plus, comme `feed`), puis l'écrivain lit le
   flux de l'hôte depuis sa position d'avant l'écriture jusqu'au `command_lifecycle` de U (`queued` ou `started`), au plus
   `RESIDENT_ACK_S`. Accusé : le fichier passe dans `inflight/`, `Sent.receipt` le dit. Pas d'accusé, FIFO absent, hôte mort : le
   fichier reste dans la file, `receipt=""`, `tend` réessaie.
3. `later`, ou aucun processus chaud : la file, livrée par le chemin d'aujourd'hui (`Followups.ended` → `_deliver` à la fin du run,
   ou `tend`), qui passe par `Sessions.open(resume=…)` → `runner.send` : dans le processus chaud s'il vit (une ligne sans priorité,
   en lot), sinon un hôte neuf par `--resume`.
4. Le `result` du run qui a lu U : U passe dans `sent/` (`completed`). **Un message n'est remis qu'à ce moment** : s'il a été lu
   (`started`) par un run qui meurt sans `result`, il revient à la file avec l'en-tête `redelivery: true` (V5 : il est bien dans la
   transcription, suivi d'une réponse synthétique « No response requested. », et le modèle repris le tient pour clos ; le relivrer
   avec la mention « reçu avant une panne, sans réponse » est le seul moyen qu'il soit traité).

### 8.2 Ordre et lots

- Sous le verrou de la session, les messages partent dans l'ordre d'acceptation ; l'hôte écrit en série.
- **La Guildery n'écrit jamais `later` dans le processus.** V3 : `claude` lit d'abord tous les `next` et les messages sans priorité
  (même traitement), puis seulement les `later`, même arrivés avant : écrire `later` ferait doubler un message par un plus récent.
  `later` reste dans la file de la Guildery et part en lot à la fin du run.
- **Un lot** : les messages en file au moment d'un départ partent en un seul message (sections `## <date> · <expéditeur>`, un
  superviseur cité en `>`), comme `_deliver_locked`. Un message écrit pendant un run part seul, avec le même en-tête.
- Plusieurs `next` arrivés pendant un run sans appel d'outil restant sont lus ensemble par **un** run porté (V3) : l'enregistrement
  du run porté liste `carries: [uuid…]`.

### 8.3 Idempotence

La clé reste la vérité (les 64 dernières du fichier de session). L'uuid déterministe la prolonge jusqu'au processus. `claude`
déduplique lui-même deux lignes de même uuid (V6 : la seconde ne lance aucun run) mais **rejoue** la ligne en double quand il est
inactif : l'accusé ne peut donc pas être le rejeu ; c'est `command_lifecycle`, qui n'est jamais émis pour un doublon. L'hôte ne
réécrit jamais un uuid de `written` ; un écrivain qui retrouve U dans `inflight/` ou `sent/` répond `duplicate`.

### 8.4 Pannes

| Panne | Détection | Run, messages, processus |
|---|---|---|
| `claude` sort en plein run (code ≠ 0) | l'hôte (`waitpid`) | run `failed` (`lost_cause: "process exited mid-run (rc N)"`) ; messages du run et en main rendus à la file (`redelivery`) ; `_finish(<run d'ouverture>)` (ramassage), `host.ended {reason: "crash"}` ; l'hôte sort |
| `result` `error_during_execution` sans interruption demandée | l'hôte | run `failed` ; le processus continue (S3) |
| `error_max_budget_usd` | l'hôte | run réglé `budget_exceeded` ; le processus ne fait plus rien (S7) : EOF, `reason: "budget"` ; plafond total de la session atteint → `held` `SPENT`, sinon le run suivant repart d'un hôte neuf |
| l'hôte meurt (SIGKILL, OOM) | `tend` (pid mort) | `claude` finit son run en cours et ce qu'il a en main puis sort (son entrée est fermée, V13 ; sa sortie est un fichier) ; `tend` redécoupe `runtime/hosts/<h>.jsonl` (`resident.split`), règle les runs qui ont un `result`, marque `lost` le dernier sinon, rend les messages en main ; s'il trouve `claude` encore vivant 2 passes plus tard : `process-orphan` (§ 10) |
| redémarrage de la machine, des unités, `bin/land` | (`bin/land` : aucune, les hôtes y survivent) ; au reboot, tout est mort | `reconcile` : runs `running` → `lost` (inchangé) ; `tend` nettoie les fichiers d'hôte (`reason: "lost"`) ; la session reste `open`, froide ; le message suivant repart par `--resume` |
| trois morts de processus en dix minutes | `tend` (événements `host.ended`) | **repli** : la session passe à un processus par run jusqu'à sa génération suivante (`host.fallback`, ligne de `tick.log`) |

Pas de relance sans message : un processus mort ne renaît qu'à la livraison suivante. **Ramassage** à la fin du **processus**
(inactivité, fermeture, relève, panne), par `GUILDERY_SESSION_ID=<run d'ouverture>`, dans le cgroup de l'hôte ; un run qui finit
ne ramasse rien (un serveur lancé par un run peut servir au suivant ; V12). La place de pool suit le run.

## 9. Coût, budget, contexte, mémoire, pool

- **Coût d'un run** : le flux donne `total_cost_usd` et `modelUsage` **cumulés sur le processus** et un `usage` **du run** (S5) ;
  l'hôte inscrit `cost_base_usd` au départ du run ; `run_reading.summarize(..., base=)` règle `cost = total − base`. Le `Ledger`
  additionne des runs : aucun double compte. Le maître de tâches résident de `main` compte aujourd'hui un seul enregistrement par
  processus ; il passe à un enregistrement par run à la tranche 3 (`split=True`), et ses plafonds « par réveil »
  (`session#turn`) deviennent « par run ».
- **Coût d'un run coupé** : coupé entre deux appels d'outils (`now`, V2), il est rapporté et cumulé normalement ; coupé en pleine
  génération (`interrupt`, S3, V8), il rapporte 0 **et le cumul ne l'inclut pas non plus** : invisible au client, qu'il soit facturé
  ou non. L'enregistrement porte `cost_unreported: true` ; la console l'affiche « coût non rapporté ». Borne : les coupures sont
  rares (le Directeur seul coupe ; `interrupt` est un geste) ; R2 compte leur nombre.
- **`run_budget_usd`** (le plafond d'un run) : `--max-budget-usd` ne peut plus le porter (il cumule et ne se vérifie qu'après le
  run, S7). L'hôte l'applique pendant le run (estimation de `_watch`) : au plafond, interruption douce, run `budget_exceeded`.
- **`--max-budget-usd` du processus** = ce qui reste de `charter.total_usd` au lancement, sinon `RESIDENT_PROCESS_USD`
  (`guildery.conf`, 5 × `run_budget_usd` par défaut) : un garde-fou de `claude` derrière celui de l'hôte. (Le maître de tâches
  résident de `main` prend le plafond du jour de sa famille : gardé à la tranche 3.)
- **Relève** : lue au `send` suivant, toujours paresseuse ; due → débrief éventuel dans le processus chaud, puis EOF ; le neuf naît
  sur une nouvelle session avec la note de relève. Jamais en plein run.
- **Compaction automatique** : acceptée, jamais comptée (S12 : seuil 901 600 jetons sur une fenêtre de 1 M ; les seuils de relève
  passent bien avant). Si elle arrive, l'hôte lit `compact_boundary` (V9), marque le run `compacted`, émet `session.compacted`, et
  la relève devient due (`why: "compacted"`).
- **Mémoire** : ≈ 210 Mo par processus inactif sans outils (S10 ; V11 avec les vrais réglages). `RESIDENT_MAX=4` compte les
  hôtes de `runtime/hosts/` à pid vivant ; le maître de tâches résident de `main` compte à part (`SUP_RESIDENT_MAX=1`) jusqu'à la
  tranche 3, qui le fait entrer dans `RESIDENT_MAX` (le total reste ≤ 5 × 210 Mo ≈ 1 Go). Au plafond : le plus anciennement actif
  des inactifs est mis en vidange (`evicted`) ; si tous travaillent, le run part **par run** : le plafond ne refuse jamais un run.
- **Pool** (`POOL_MAX`, `IMPROVE_MAX`) : compte les **runs actifs**, pas les processus. La marque est prise au départ d'un run admis
  (`Sessions.open`), rendue à son `result` (`Control.finish(..., keep_process=True)`) ; un run porté reprend la marque du run qui le
  précède, sans refus. Un processus inactif n'occupe aucune place.

## 10. Ramassage (garbage collection) et supervision

### 10.1 La hiérarchie des garanties

| Étage | Qui | Garantit | Tourne sous PAUSE, NO_IMPROVE, budget épuisé ? |
|---|---|---|---|
| 1. l'hôte | le processus détaché de chaque session | son propre processus s'arrête à `idle_s`, à `max_s`, au budget, à la fermeture de sa session, à la mort de `claude` | **oui** (aucune session LLM, aucune garde) |
| 2. `tend` | le pas `sessions` du tick, à chaque passe, placé juste après `reconcile` (avant tout pas qui peut finir la passe) | aucun processus ne survit à sa session, à son hôte, à deux fois son inactivité, au plafond `RESIDENT_MAX` ; aucune vidange ne dure ; les hôtes morts sont nettoyés et leurs messages rendus | **oui** : il arrête et ferme ; il ne démarre rien sous un drapeau qui l'interdit |
| 3. le ramassage à la mort | l'hôte à sa sortie (`_finish` → `reap`), `Sessions.reconcile` | ce qu'un processus a lancé meurt avec lui ; un run sans porteur est `lost` | **oui** |
| 4. les superviseurs | maîtres de tâches (`tm-*`), Board Master | le **jugement** : une session dont le sujet est fini sans que personne ne l'ait dit ; un motif d'anomalies qui revient ; l'escalade | **non** : ils sont suspendus sous PAUSE et NO_IMPROVE et plafonnés par leur budget du jour |

Les étages 1 à 3 sont la **garantie dure** : aucune sécurité ne dépend d'un superviseur. Bornes qu'ils tiennent : un processus
inactif vit au plus `idle_minutes` (l'hôte) et au pire `RESIDENT_OVERDUE × idle_minutes` + une passe (`tend`) ; le processus d'une
session fermée vit au plus une passe + `INTERRUPT_GRACE_S` après la fermeture (la fermeture l'arrête elle-même ; `tend` rattrape une
course) ; au plus `RESIDENT_MAX` hôtes à l'admission (sous `admit.lock`), `tend` rattrape un dépassement ; une vidange dure au
plus `SESSION_CLOSING_MAX_MIN`. Le 4e étage n'arrête rien que le plancher n'arrêterait ; il **ferme** ce qu'aucune règle ne sait
fermer et il **voit** les fuites du plancher (une classe mécanique qui dure deux passes est un incident, § 10.7).

Si le tick lui-même ne tourne plus, l'étage 1 reste : chaque hôte s'arrête seul à son inactivité.

### 10.2 Le plancher mécanique : les actes de `tend`

`session_gc.collect` décide, `Identities.tend` exécute, dans cet ordre, à chaque passe :

| Classe (§ 10.3) | Acte | Change | Second passage sans effet |
|---|---|---|---|
| `closed-alive` | SIGTERM au groupe de l'hôte (jamais EOF : `claude` lirait ce qu'il a en main, V13) ; un run vivant d'un ancien chemin : `Sessions.stop` | `stopped` / `collected` | SIGKILL, incident |
| `host-unowned` | EOF ; SIGTERM après la grâce | `collected` | SIGKILL, incident |
| `process-orphan` | SIGTERM au groupe de `claude`, puis SIGKILL ; ramassage par `GUILDERY_SESSION_ID` | `collected` | incident |
| `host-dead` | redécoupe du flux, runs réglés, messages en main rendus (`redelivery`), fichier d'hôte retiré | `reclaimed` | n/a (idempotent) |
| `warm-overdue` | EOF | `cooled` | SIGTERM, incident |
| `over-max` | EOF du plus anciennement actif des inactifs, jusqu'à revenir à `RESIDENT_MAX` | `evicted` | incident |
| `closing-stuck` | fermeture immédiate (`drain=False`, `by="tend"`) : run arrêté, messages rendus et archivés | `closed` | n/a |
| `idle-open` | **aucun** (jugement) ; `close_due` de la règle reste appliqué (`lifetime`) | n/a | n/a |

Plus, hors classes : la livraison des files (`next_move`), la finalisation des vidanges, le repli après trois morts.

### 10.3 Les classes de session

Calculées par `session_gc.classify` sur des faits (fichier de session, fichier d'hôte, vie des pids, instants), la première qui
s'applique dans cet ordre :

| Classe | Définition | Signal |
|---|---|---|
| `closed-alive` | session `closed` (ou illisible), et un run `running` ou un hôte vivant | le processus d'une session fermée |
| `host-unowned` | un hôte vivant dont la session n'existe pas (ni fichier, ni run) ou dont le nom ne se lit pas | **hôte sans session** |
| `process-orphan` | un `claude` vivant (le `claude_pid` d'un fichier d'hôte, ou un processus portant `GUILDERY_SESSION_ID` d'un run d'ouverture) dont l'hôte est mort | **processus orphelin** |
| `host-dead` | un fichier d'hôte dont ni l'hôte ni `claude` ne vit | un reste à nettoyer |
| `warm-overdue` | un hôte `idle` depuis plus de `RESIDENT_OVERDUE × idle_s` (il aurait dû s'arrêter seul) | l'étage 1 a failli |
| `over-max` | plus d'hôtes vivants que `RESIDENT_MAX` (compté globalement ; la classe va au plus anciennement actif des inactifs) | **dépassement de RESIDENT_MAX** |
| `closing-stuck` | session `closing` depuis plus de `SESSION_CLOSING_MAX_MIN` | une vidange qui ne finit pas |
| `idle-open` | session `open`, aucun run en cours, aucun message en file ni en main, dernière activité plus vieille que `SESSION_IDLE_OPEN_H`, rôle non permanent, et le sujet ne l'explique pas (une carte qui attend le Directeur, une carte `held` ou `later` n'est pas `idle-open`) | **session ouverte sans activité depuis X** : à juger |

Les classes de **carte** (`domain/supervision.py`, SUP-1) ne changent pas ; une carte vivante reçoit en plus, dans les faits que
`Supervision.scan` rassemble, la classe de sa session `card-<id>` (et de `card-rebase-<id>` si elle existe).

### 10.4 Qui balaie quoi

| Superviseur | Périmètre | Ce qu'il voit (dans son brief) | Ce qu'il fait |
|---|---|---|---|
| **maître de tâches** `tm-<board>-<n>` | les sessions des cartes qu'il a en garde (`Custody.holder`) : `card-<id>`, `card-rebase-<id>` | la classe de chaque session, son processus (chaud, froid, depuis), sa file, son dernier run ; les incidents `incident.session` de ses cartes | `idle-open` d'une carte dont le journal est fini (livrée, fermée) mais la session ouverte (le plancher ou le tick a manqué la fin) → `supervise close` ; `idle-open` d'une carte vivante → son jugement d'aujourd'hui (`nudge`, `escalate`), **pas** de fermeture ; une classe mécanique qui dure (incident) → `escalate` |
| **Board Master** | les maîtres de tâches (`tm-*`), le Board Master lui-même, et le **balayage global** des hôtes (`Identities.list(warm=True)` + les hôtes sans session) | un tableau des hôtes vivants (nom, état, depuis, inactif jusqu'à, RSS de `/proc`), les compteurs (`n/RESIDENT_MAX`), les sessions `idle-open` hors cartes, les incidents `incident.session` des 7 derniers jours | une session `tm-*` d'une instance retirée encore ouverte → `supervise close --reason retired` ; un hôte qu'il juge inutile (mémoire, aucun message attendu) → `supervise cool` ; une session `idle-open` hors cartes dont le sujet est fini → `supervise close --reason subject-gone` ; un motif d'incidents (≥ `EVIDENCE_MIN` épisodes en 7 jours) → `propose` ; `report` |

Le Board Master ne se ferme pas lui-même (permanent) et ne se refroidit que par la règle (`max_hours`). Un maître de tâches ne
ferme pas sa propre session (la garde décide sa retraite : `self_close: false`). Aucun superviseur ne coupe un run (`now`) ; pour
un run pendu, le verbe existant `supervise stop` (classe `run-silent`) devient `interrupt(by=<tm>)`.

### 10.5 Les verbes de `supervise`

Deux verbes nouveaux dans `domain/supervise_caps.RULES` (des données de la table, pas des méthodes : `SupervisorVerbs` garde un
seul verbe public, `call`). Leurs arguments gagnent `session` (un nom de session) à côté de `card`, `text`, `topic`, `run`, `to`.

| Verbe | Qui | Sur quoi | Effet | Plafonds |
|---|---|---|---|---|
| `close <session> --reason R [--note N]` | tm, bm | tm : une session d'une carte en garde, classe `idle-open` ou `closing-stuck`, journal fini ; bm : une session `tm-*` d'instance retirée, ou toute session non permanente hors cartes, classe `idle-open` | `Identities.close(…, by=<superviseur>, drain=True)` ; R ∈ `delivered`, `abandoned`, `superseded`, `subject-gone` (tm), plus `retired` (bm) ; jamais `director`, `lifetime`, `finished` | tm : 3 par jour, 1 par session ; bm : 6 par jour |
| `cool <session>` | tm, bm | tm : une session d'une carte en garde dont le processus est chaud ; bm : tout hôte vivant | `Identities.interrupt(…, by=<superviseur>, cool=True)` **sans** run en cours ; un run qui travaille : refus (« un superviseur n'arrête pas un run par cool : `supervise stop` ») | tm : 4 par jour ; bm : 8 par jour |

Gardes, en plus de celles de `supervise_verbs` (appelant par `GUILDERY_SESSION_ID` et ancêtres, NO_IMPROVE, plafonds lus et ligne
écrite sous `verbs.lock`) : `SUP_BM_ACTS` (`cool` demande `talk` : réversible, le processus revient au message suivant ; `close`
demande `on` : irréversible) ; une session **permanente** (`governor`, `committee`, `compact-*`, `boardmaster`) ou une
**conversation du Directeur** (`<rôle>@<fil>`) n'est jamais fermée par un superviseur (refus 3) ; la classe est relue au moment de
l'appel (`Identities.read(...).klass`), pas celle du brief.

### 10.6 Plafonds et drapeaux

| Drapeau ou plafond | Étages 1-3 (mécanique) | Superviseurs |
|---|---|---|
| PAUSE | tournent ; n'arrêtent et ne ferment que ; les livraisons sont `held` | non réveillés (pas `supervise` sauté) ; le maître de tâches résident est arrêté par le tick (`main`, inchangé) |
| NO_IMPROVE | tournent (même règle) | non réveillés ; tout verbe refusé |
| quota.hardstop | tournent | non réveillés |
| budget du jour d'une famille atteint (`SUP_TM_DAY_USD`, `SUP_BM_DAY_USD`) | sans effet | plus de réveil ; le plancher suffit |
| `SUP_WAKE` à `off` ou `dry`, `SUP_BM=off` | sans effet | pas de jugement ; `dry` écrit le brief (les sessions y figurent) |
| `RESIDENT=off` | aucun hôte neuf ; les vivants s'arrêtent à leur inactivité ou par l'EOF de `tend` (retour arrière) | n/a |

### 10.7 Incidents et épisodes

Une classe **mécanique** qui survit à l'acte du plancher (deux passes de suite) ouvre un épisode ; il se ferme quand la classe
disparaît, et laisse **un** incident v2 dans `memory/log/events/` :

```json
{"event": "incident.session", "v": 2, "episode": "<nom>:<cause>:<depuis>", "session": "card-2026-11-04-d18",
 "cause": "closed-alive", "since": "…", "until": "…", "duration_s": 61, "detected_by": "tend",
 "remedies": [{"act": "sigterm", "at": "…"}, {"act": "sigkill", "at": "…"}], "outcome": "cleared", "detail": "pid 4123"}
```

`domain/incidents.py` gagne le genre `incident.session` et `SESSION_CAUSES = ("closed-alive", "host-unowned", "process-orphan",
"warm-overdue", "over-max", "closing-stuck", "host-fallback")` ; `Incident` gagne `session: str = ""`. Les épisodes vivent dans
`runtime/supervision/sessions/<h ou nom>.json` (même machine pure `domain/episodes.py`, id `<nom>:<cause>:<depuis>`). `idle-open`
n'est pas une cause d'incident : c'est un jugement ; l'oubli se compte par les événements `session.closed` (raison `lifetime`, ou
`by` un superviseur). Un acte réussi du plancher au premier passage est un événement (`host.ended`, `session.closed`), pas un
incident : seul le résidu remonte.

### 10.8 Scénarios (ils sont les tests G1-G16, § 14.7)

| # | Situation | Étage qui agit | Attendu |
|---|---|---|---|
| G1 | l'agent appelle `session close --reason finished` pendant son run | service | `closing` ; le run finit ; EOF ; `claude` sort 0 ; `tend` → `closed` ; `session.closed {by: <nom>, reason: finished}` |
| G2 | l'agent oublie ; aucun message pendant 10 min | hôte | EOF à 10 min, `host.ended {reason: idle}` ; session `open`, froide |
| G3 | G2 et l'hôte est gelé (SIGSTOP) | `tend` | à 20 min (`warm-overdue`) EOF ; l'hôte gelé ne lit pas : passe suivante SIGTERM ; incident `warm-overdue` (`outcome: cleared`) |
| G4 | la session est fermée par le tick pendant que l'hôte est inactif | service, puis hôte | `close` met l'hôte en vidange ; sortie ; aucune classe |
| G5 | une course : un ancien chemin a lancé un run d'une session fermée | `tend` | `closed-alive` → arrêté à la passe suivante (`stopped`) |
| G6 | l'hôte tué par SIGKILL pendant un run, un message en main | `tend` | `host-dead` : run réglé depuis le flux ou `lost`, message rendu (`redelivery`) ; le `send` suivant relance par `--resume` |
| G7 | G6 mais `claude` encore vivant 2 passes après | `tend` | `process-orphan` : SIGTERM, SIGKILL, ramassage ; incident |
| G8 | un fichier d'hôte vivant dont la session a été supprimée à la main | `tend` | `host-unowned` : EOF, SIGTERM ; incident au second passage |
| G9 | `RESIDENT_MAX=2`, trois sessions résidentes à servir | admission, puis `tend` | la troisième évince le plus anciennement actif des inactifs ; si les deux travaillent, elle part par run ; un dépassement trouvé (course) : `over-max` → EOF |
| G10 | une vidange bloquée (un run qui ne finit pas) | `tend` | après `SESSION_CLOSING_MAX_MIN` : `closed` immédiat, messages rendus, incident `closing-stuck` |
| G11 | PAUSE posé, une session fermée avec un processus vivant | `tend` | arrêté quand même ; aucun superviseur réveillé |
| G12 | NO_IMPROVE posé, une carte livrée dont la session est restée ouverte (`land.ok` manqué) | tick (`_close_finished`), sinon maître de tâches à la levée | la tranche 1 la ferme (`delivered`) ; si elle a échappé : classe `idle-open`, le maître de tâches la ferme après la levée (`supervise close --reason delivered`) |
| G13 | une carte vivante dont la session dort 30 h (aucun message) | maître de tâches | `idle-open` dans le brief ; il relance ou escalade ; `supervise close` refusé (journal non fini) |
| G14 | un `tm-self-3` retiré dont la session est encore ouverte | Board Master | `supervise close tm-self-3 --reason retired` (`SUP_BM_ACTS=on`) ; sous `talk` : refusé, dit dans son `report` |
| G15 | le Board Master veut fermer `governor` ou `governor@gov-ops` | n/a | refus 3 (permanente ; conversation du Directeur) |
| G16 | trois morts du processus d'une session en dix minutes | `tend` | repli (un processus par run), `host.fallback`, incident `host-fallback` ; à la génération suivante, résident de nouveau |

## 11. Console v2

La console v2 (`core/console2/`, sa passerelle `core/console2/gateway/`) montre et agit par `Identities` (tranche 2 pour les gestes ; R2 n'y
change rien : `l'ancien `guildery` (supprimé, ADR 0013) session list` suffit au pilote). Vocabulaire affiché : **session**, **run**, **message** ; jamais
« tour », « identité », « hôte » (on dit « processus »).

**Ce qu'elle montre**, dans la fiche d'une session (et en résumé dans la fiche d'une carte, d'une conversation) :

| Élément | Contenu |
|---|---|
| état | « ouverte », « en fermeture (raison) », « fermée (raison, date, par qui) » ; « fermée par elle-même » quand `by` est son nom |
| activité | « travaille » (le run en cours, depuis), « au repos », « messages retenus (cause) », « arrêtée » (`interrupted`) |
| processus | « chaud » (depuis, s'arrête seul vers `idle_until`), « froid », « en arrêt », « un processus par run (repli) » ; rien pour un rôle non résident |
| messages | en file (la Guildery les garde), **en main** (le processus les a, il les lira) ; les messages rendus par une fermeture, avec leur expéditeur |
| runs | la liste des runs (coût, statut, « porté », « coupé », « coût non rapporté ») ; le coût cumulé de la session |
| signaux | la classe de ramassage (`idle-open`, `closed-alive`…) avec sa phrase ; les incidents `incident.session` ouverts |

Un panneau **Processus** (dans l'État) : `n / RESIDENT_MAX` processus chauds, la mémoire lue, la liste des hôtes (dont ceux sans
session), les zombies détectés et ce que le plancher en a fait.

**Ce qu'elle permet** (le Directeur seul) :

| Bouton | Appel | Confirmation |
|---|---|---|
| **Écrire** | `send(sender="director", awaited=True, urgency="next")` | aucune ; le reçu dit « lu pendant le run » (`receipt=queued`) ou « en file » |
| **Arrêter et dire** | `send(..., urgency="now")` | une : « le run en cours sera coupé ; son travail reprend avec votre message » |
| **Arrêter** | `interrupt(by="director")` | aucune |
| **Refroidir** | `interrupt(by="director", cool=True)` (seulement si chaud et au repos) | aucune |
| **Fermer** | `close(by="director", reason="director", drain=True)` ; option « tout de suite » : `drain=False`, la liste des messages qui seront rendus montrée avant | une |

Un refus `CLOSED` s'affiche avec sa raison et son auteur, à la place du champ de saisie : « Session fermée le … par … (raison).
Écrire dans le fil de la carte à la place ? » ; jamais de bouton « Rouvrir » (décision 9). Passerelle : `GET /api/sessions`,
`GET /api/session/<nom>`, `POST /api/session/<nom>/send {text, urgency}`, `/interrupt {cool}`, `/close {reason, drain}` ; le
contrat local de la passerelle et ses tests (pytest de `core/console2/gateway/tests/`, `node --test` du front) à la tranche 2.

## 12. Configuration et journal

### 12.1 `operating/session-life.json` (schéma final)

Un fichier à part, pas un champ de `model-policy.json` (que `Policy.from_docs` valide strictement et que la page Rôles et modèles
expose : la durée de vie est une autre question). Créé à la tranche 3 ; avant, `session_life.DEFAULTS` tient les deux règles
utiles (`card` en R2 : `resume` + `resident`, le reste `fresh`). Une faute refuse le fichier entier : la règle par défaut pour
tous et une ligne `session-life: <faute>` dans `tick.log` à chaque passe.

```json
{
  "_doc": "…",
  "version": 1,
  "default": {"continuity": "fresh"},
  "roles": {
    "<clé>": {
      "continuity": "resume | fresh | ephemeral",
      "resident":   {"idle_minutes": 10, "max_hours": 8},
      "handoff":    "none | memo | debrief",
      "memo":       "memory/log/supervision/{name}.md",
      "relieve":    {"context_tokens": 150000, "transcript_bytes": 600000, "age_hours": 24, "idle_hours": 5, "runs": 40, "usd": 15},
      "close":      {"idle_days": 30, "age_days": 90, "runs": 1},
      "senders":    ["engine"],
      "self_close": true,
      "permanent":  false
    }
  }
}
```

Clés : `R` (sessions sans fil dont le rôle est apparié par `R` : égal, ou préfixe suivi de `-`), `R@T`, `@T` (tout rôle, fil
apparié par `T`), `@` (toute conversation) ; la clé appariée de plus grand `(len(R), len(T))` gagne. Toutes les limites sont
facultatives. Fautes : version ≠ 1, clé invalide, champ inconnu, continuité ou handoff inconnu, nombre non positif, `debrief` sans
`memo`, `relieve` hors `resume`, `resident` sur `ephemeral`, `permanent: true` avec un `close`, `self_close: true` avec
`permanent: true`. (`runs` remplace le `turns` des versions de travail : le fichier n'existe pas encore, aucun lecteur ne casse.)

### 12.2 La table par rôle (finale)

| Clé | Continuité | Résident (`idle_minutes`, `max_hours`) | Relève (première atteinte) | Fermeture auto | `self_close` | Permanent | Tranche |
|---|---|---|---|---|---|---|---|
| (défaut) | `fresh` | non | n/a | aucune | oui | non | 1 |
| `card` | `resume` | **10**, 0 | 600 k jetons | inactive 30 j | oui | non | 1 (continuité), **R2** (résident) |
| `card-rebase` | `fresh` | non | n/a | `runs: 2` (ses deux essais) | oui | non | 2 |
| `improve` | `resume` | 10, 0 (après R2) | 600 k | inactive 30 j | oui | non | 2 |
| `tm` | `fresh` | 15, 8 (= `SUP_RESIDENT_MAX_H` ; le changement de jour de Paris et le plafond du jour restent des arrêts du tick) | n/a | aucune (retraite par la garde, `retired`) | **non** | non | 3 (parité) ; `resume` + relève après une semaine (décision 11) |
| `boardmaster` | `resume` | non (un réveil court par heure : 210 Mo une heure pour gagner ≈ 1 s ne paie pas) | 150 k, 24 h, 15 $ ; **debrief** | jamais | non | **oui** | 3 |
| `@` (conversations) | `resume` | **15**, 0 | 150 k, 600 kB, 5 h d'inactivité | aucune | **non** (le fil est au Directeur) | non | 4 |
| `@gov` | `fresh` | non | n/a | aucune | non | **oui** | 4 |
| `release-manager` | `resume` | décidé à sa tranche | 300 k, 48 h | inactive 14 j | oui | non | 5 |
| `build`, `deps` | `resume` | décidé à leur tranche | 400 k | inactive 30 j | oui | non | 6 |
| `review`, `grill`, `grill-judge`, `release-review`, `straighten`, `sync`, `postmortem`, `shaper`, `demo`, `qa-e2e` | `fresh` | non | n/a | inactive 30 j | oui | non | 5-7 |
| `summary`, `brief` | `fresh` | non | n/a | inactive 60 j | oui | non | 7 |
| `governor`, `committee`, `compact` | `fresh` | non | n/a | jamais | non | **oui** | 7 |
| `aside` | `ephemeral` | interdit | n/a | `runs: 1` | n/a | non | 9 |

Les fermetures par le sujet (carte livrée, PR fusionnée, release archivée, maître de tâches retiré, demande tranchée) ne sont pas
dans la table : l'appelant qui sait le sujet fini appelle `close` (§ 20.2). La table ne porte que le temps, l'usure et ce qui est
permis. Les durées marquées en gras sont les **défauts retenus, modifiables** de la décision 7.

### 12.3 `guildery.conf`

| Clé | Défaut | Sens | Tranche |
|---|---|---|---|
| `RESIDENT` | `off` (R1), `on` (R2) | l'interrupteur général ; `off` : aucun hôte neuf, les vivants s'éteignent | R1 |
| `RESIDENT_MAX` | `4` | hôtes vivants en même temps (hors maître de tâches résident jusqu'à la tranche 3) | R1 |
| `RESIDENT_ACK_S` | `5` | attente de l'accusé d'une écriture | R1 |
| `INTERRUPT_GRACE_S` | `10` | réponse à l'interruption, puis SIGTERM ; SIGTERM, puis SIGKILL | R1 |
| `RESIDENT_PROCESS_USD` | `5 × run_budget_usd` | `--max-budget-usd` d'un processus sans `total_usd` | R1 |
| `RESIDENT_OVERDUE` | `2` | facteur de `idle_minutes` au-delà duquel `tend` ferme un hôte inactif | R1 |
| `SESSION_CLOSING_MAX_MIN` | `60` | durée maximale d'une vidange | R1 |
| `SESSION_IDLE_OPEN_H` | `24` | au-delà, une session ouverte sans activité est `idle-open` (à juger) | R1 |
| `SUP_RESIDENT`, `SUP_RESIDENT_MAX`, `SUP_RESIDENT_MAX_H` | `on`, `1`, `8` (`main`) | le maître de tâches résident ; lus comme défauts de la règle `tm` à la tranche 3, puis retirés | 3 |
| `CONVERSE_RESUME_MAX_TOKENS`, `_BYTES`, `_AGE_H` | inchangés | lus comme défauts de la règle `@` à la tranche 4, puis retirés | 4 |

### 12.4 Événements du journal (`memory/log/events/*.jsonl`)

| Événement | Champs | Émis par | Tranche |
|---|---|---|---|
| `session.adopted` | `name, runs` | `Identities` (première écriture d'une session sans fichier) | 1 |
| `session.closing` | `name, reason, by, note` | `close(drain=True)` | 1 |
| `session.closed` | `name, reason, by, note, runs, cost_usd, unsent, stopped` | `close`, `tend` | 1 |
| `session.told` | `name, run, session, sender, awaited, urgency, uuid, key` | `Sessions.tell` (l'acceptation) | **R0** |
| `session.delivered` | `name, run, uuids, waited_s` (le plus long), `path` (`end`, `inject` ou `start`) | la livraison (`_deliver_locked`, `open` avec boîte ; R1 : l'accusé `started`) | **R0** |
| `session.interrupted` | `name, run, by, reason, cool` | `interrupt` | R1 |
| `session.cut` | `name, run, by, uuid` | `send(urgency="now")` | R1 |
| `session.relieved` | `name, from_session, to_session, why, generation` | la relève | 3 |
| `session.compacted` | `name, run` | l'hôte | R1 |
| `host.started` | `name, host, session, resumed, idle_s, max_s` | l'hôte | R1 |
| `host.ended` | `name, host, reason, runs, cost_usd` ; `reason` : `idle`, `max-hours`, `closed`, `relieved`, `evicted`, `cooled`, `budget`, `crash`, `lost`, `orphan` | l'hôte, `tend` | R1 |
| `host.fallback` | `name, deaths, until_generation` | `tend` | R1 |
| `incident.session` | § 10.7 | `tend` | R1 |
| `supervise.*` (le ledger `runtime/supervision/actions.jsonl`) | lignes `close`, `cool` | `supervise_verbs` | R2 |

## 13. Stockage, migration, garde de coexistence

### 13.1 Les chemins

| Chemin | Contenu | Durabilité | Lecteurs |
|---|---|---|---|
| `runtime/sessions/<run>.json` | un run ; clés ajoutées : `identity` (T1), `generation` (T3), R1 : `process`, `cost_base_usd`, `carried`, `carries`, `cut_by`, `cost_unreported` | runtime | `Sessions`, `Ledger`, la passerelle, `bin/lib/factory.py`, `supervision`, `card_dag`, `bin/console` (v1, sur glace, jamais modifiée) : clés ajoutées seulement |
| `runtime/tell/<session>/` (+ `inflight/` R1, `sent/`) | la file d'une session Claude | runtime | la puce « N message(s) en attente » (la file, pas `inflight/`), `Sessions` |
| `memory/log/identities/<nom>.json`, `closed/<nom>.json`, `closed/<nom>.unsent/*.md` | la session ; fermée ; les messages rendus | durable (gitignoré, comme `memory/log/cards/`) | `Identities`, la garde de `Sessions` |
| `runtime/identities/<nom>.lock`, `<nom>.inbox/` | le verrou ; la boîte d'avant le premier run | runtime | `Identities` |
| `runtime/hosts/<h>.json`, `.fifo`, `.jsonl`, `admit.lock` (R1) | l'hôte, son entrée, son flux entier, le verrou d'admission | runtime | l'hôte, `Identities`, `tend` |
| `runtime/supervision/sessions/<…>.json` (R1) | les épisodes de ramassage | runtime | `tend` |

L'état de session vit dans `memory/log/` : `runtime/` est dit éphémère (`runtime.md`) et une fermeture perdue rouvrirait des
sessions payantes. La perte de `runtime/` coûte la file, les processus (ils meurent avec la machine, de toute façon) et la
continuité (une session ouverte sans run repart d'une génération neuve).

Schéma du fichier de session (v1, inchangé depuis la tranche 1) : `{"v": 1, "name", "role", "thread", "state", "created_at",
"created_by", "adopted", "charter": {…}, "keys": […], "closing": {at, by, reason, note} | null, "closed": … | null,
"lineage": [{"n", "session", "from_run", "at", "why"}]}`. R1 n'y ajoute rien : le processus n'est jamais dans ce fichier.

### 13.2 Migration

Aucune passe de conversion. Une session sans fichier est **adoptée** à la lecture depuis ses runs et écrite à sa première écriture.
Les cartes déjà livrées sont fermées par le rattrapage de la tranche 1. R1 n'a rien à migrer (`RESIDENT=off`) ; R2 non plus (une
session `card-<id>` froide passe à un hôte au message suivant, sur la même session Claude, S9). Retour arrière d'une tranche :
revenir au code précédent ; les fichiers ajoutés sont ignorés par l'ancien code.

### 13.3 La garde de `Sessions` pendant la coexistence

Les anciens chemins (`bin/debussy session tell|spawn --resume`, la console, `supervise tell`, la livraison de fin de run) passent par
`Sessions` sans `Identities`. `Sessions` lit l'état de la session du run (`rec["identity"]`, sinon `name_of(role, thread)`) et
applique `session_life.wake_refusal` :

| Chemin dans `Sessions` | `open` | `closing` | `closed` / illisible |
|---|---|---|---|
| `tell()` — avant toute écriture | passe | 3 `CLOSED` | 3 `CLOSED` |
| `open()` neuf ou `resume=` — avant `limits.allow` (`CLOSED` prime sur PAUSE) | passe | passe (la vidange) | 3 `CLOSED` |
| livraison de fin de run | passe | passe | refusée par `open` : les messages restent (`close`/`tend` les rendent) |

**R1 ajoute la garde de V10** : `open(resume=S)` (et `ClaudeCli.send`) alors qu'un hôte vivant tient la session Claude `S` ne lance
jamais un second processus : la livraison est écrite dans le FIFO de cet hôte. Deux processus sur une même session écrivent dans la
même transcription, le chaud ne voit pas le run de l'autre, et une reprise ultérieure suit la branche du chaud : **le run de l'autre
est perdu en silence** (V10). Une course reste possible (une lecture `open` juste avant la fermeture) : `tend` arrête au plus tard à
sa passe suivante tout run ou processus d'une session fermée. Le texte du refus : `refusing to wake <nom>: session fermée
(<raison>, <date> par <qui>)`.

## 14. Surface de test

### 14.1 Principes et doubles

Le test traverse l'interface publique : `Identities` sur un vrai `Sessions`, un vrai `StateStore` dans un dossier temporaire,
l'horloge injectée, **un seul double par seam** : `FakeAgent` pour le port `AgentRunner` (service), un **faux `claude`** scripté pour
l'hôte (adaptateur). Aucun mock interne, aucun appel à un privé, **aucun vrai `claude` dans `bin/test`** (hermétique). Le fixture
est celui de `core/tests/guildery/test_sessions.py` (`Case.build`) plus `self.ids = Identities(self.svc, self.store, settings,
home=self.home, clock=lambda: self.now)` ; un paramètre de fixture choisit le mode (`resident` ou `per-run`) pour que les tests de
la tranche 1 tournent dans les deux.

**`FakeAgent` résident** (R1, même API que l'existante) : un `Launch(resident=…)` ouvre un « processus » de faux par session ;
`send` à une session chaude enregistre `(session, uuid, urgency, texte)` dans `injected` au lieu d'un lancement ; `finish(run)`
finit le **run** et laisse le processus chaud ; `vanish(run)` tue le processus en plein run. Gestes nouveaux : `absorb(uuid)` (le
run en cours lit le message), `carry(*uuids)` (les messages ouvrent **un** run porté, V3), `cut(uuid)` (un `now` : le run coupé
`cancelled`, le suivant ouvert, V2), `idle_exit(session)`, `refuse_ack(session)`, `cumulative(session, usd)`,
`interrupted(run, unreported=True)` (V8), `orphan(session)` (l'hôte meurt, `claude` vit), `kill_host(session)`.

**Le faux `claude`** (`core/tests/repository/fake_claude.py`, un script Python lancé par l'hôte à la place du binaire, `ClaudeCli(claude=…)`
existe déjà) : il lit le stream-json de son entrée et joue, d'après un fichier de scénario, ce que les sondes ont mesuré : `system/init`
par run, `command_lifecycle` (`queued`, `started`, `completed`, `cancelled`), rejeu, `result` avec `total_cost_usd` cumulé et `usage`
du run ; `next` lu à la prochaine frontière d'outil simulée, sinon lots en un run porté ; `later` après tous les `next` ; `now` :
`cancelled` + `result success` vide + run suivant ; `interrupt` : `control_response` avec `still_queued`, `result
error_during_execution` de coût 0, puis les messages en main lus aussitôt ; `cancel_queued` : `error: Unsupported` ; un uuid en
double : rejeu sans lifecycle ; EOF : finit le run et ce qui est en main, sort 0 ; `--max-budget-usd` vérifié après le run. Pas de
réseau, pas d'agent : un processus hermétique.

### 14.2 Domaine : `core/tests/guildery/test_session_life.py` (D)

D1-D17 : ceux de la tranche 1 (D1-D12 écrits et verts ; D13-D17 à la tranche 3) : noms ; `wake_refusal` (4 états × 3 chemins, la
table du § 13.3) ; `charter_faults` et `merged` ; `next_move` (aucun run, boîte, run en cours, reprise, `fresh`, relève, `closing`,
`closed` + run, `stopped`) ; `rules` ; `rule_for` ; `relieve_due` ; `close_due` ; `handoff`. Nouveaux, R1 :

| # | Cas | Attendu |
|---|---|---|
| D18 | `rules` : `resident` sur `ephemeral` ; `idle_minutes` 0 ; `permanent` + `close` ; `permanent` + `self_close` | quatre fautes, rien ne s'applique |
| D19 | `rules` : `resident` sur `fresh` (le maître de tâches) et sur `resume` | valides |
| D20 | `urgency_fault` : `now` de `director`, d'`engine`, de `taskmaster` ; `soon` | `""` ; deux fautes 2 ; urgence inconnue |
| D21 | `self_close_refusal` : règle `self_close: false` ; raison `director` ; autre nom ; `now_flag` ; cas permis | les quatre refus SELF avec leur phrase ; `""` |
| D22 | `next_move` résident : run en cours chaud et `next` / `later` | `wait(write=True)` / `wait(write=False)` |
| D23 | `REASONS` contient `finished` ; `SELF_REASONS` ⊂ `REASONS` | vrai |

### 14.3 Domaine : `core/tests/guildery/test_resident.py` (RD)

| # | Cas (un flux rejoué en lignes, tirées des journaux de sondes) | Attendu |
|---|---|---|
| RD1 | `split` de trois runs (S5) | trois runs, coûts `total − base` (0,000826, 0,000085, 0,000080), `usage` de chacun |
| RD2 | `command_lifecycle queued/started/completed` de U | actions `inflight U`, (rien), `sent U` |
| RD3 | rejeu de U **sans** lifecycle (doublon, V6) | aucune action, aucun run |
| RD4 | `result error_during_execution` coût 0 après `interrupt` demandé / sans demande | `stopped`, `unreported` / `failed` |
| RD5 | `now` écrit, puis `lifecycle cancelled` du message ouvrant, `result success` vide, `system/init` (V2) | run 1 `stopped`, `cut_by=U`, coût rapporté ; run 2 ouvert avec U |
| RD6 | `now` en pleine génération (S4) : `error_during_execution` | même classement que RD5 (le `cancelled` décide, pas le sous-type) |
| RD7 | trois `next` arrivés pendant un run sans outil, un seul `result` suivant (V3) | un run porté, `carries` = les trois uuids |
| RD8 | `later` écrit par erreur avant deux `next` | l'hôte ne l'écrit pas : action `requeue` (la Guildery le garde) |
| RD9 | `error_max_budget_usd` | run `budget_exceeded`, action `eof` |
| RD10 | coût estimé au plafond `run_budget_usd` | action `interrupt` une seule fois |
| RD11 | `tick` après `idle_s`, rien en main / un message en main | `eof` / rien |
| RD12 | `tick` après `max_s` pendant un run | `eof` (le run finit, V13) |
| RD13 | `interrupt` demandé avec `inflight` non vide | `sigterm` (pas d'interruption douce, V4), `requeue` des messages en main |
| RD14 | `exit` en plein run, U lu (`started`) | run `failed`, `requeue(U, redelivery=True)` (V5) |
| RD15 | flux tronqué (l'hôte mort) : dernier run sans `result` | ce run `lost`, les précédents réglés |
| RD16 | `compact_boundary` | run `compacted` |
| RD17 | `message_id(nom, key)` deux fois ; sans key | même uuid ; n/a (côté service) |
| RD18 | EOF demandé, puis deux `result` (run en cours et message en main), puis `exit 0` (V13) | deux runs réglés, `finish-process(reason)` |

### 14.4 Domaine : `core/tests/guildery/test_session_gc.py` (GD)

| # | Faits | Attendu |
|---|---|---|
| GD1 | session `closed`, hôte vivant | `closed-alive` ; acte `sigterm`, puis `sigkill` au second passage |
| GD2 | hôte vivant, session absente ; nom illisible | `host-unowned` |
| GD3 | hôte mort, `claude` vivant | `process-orphan` ; `sigterm` puis `sigkill` |
| GD4 | hôte et `claude` morts | `host-dead` ; `reclaim` |
| GD5 | hôte `idle` depuis 19 min / 21 min (`idle_s` 600, facteur 2) | `""` / `warm-overdue` |
| GD6 | cinq hôtes vivants, `RESIDENT_MAX=4`, deux inactifs | `over-max` sur le plus anciennement actif des inactifs, un seul acte |
| GD7 | `closing` depuis 59 / 61 min | `""` / `closing-stuck` |
| GD8 | `open`, inactive 25 h, carte `card:live` en attente du Directeur | `""` (le sujet l'explique) |
| GD9 | idem, carte `card:done` ; rôle hors carte | `idle-open` ; `idle-open` |
| GD10 | rôle permanent inactif 40 j | `""` |
| GD11 | l'ordre : une session `closed` dont l'hôte est aussi `warm-overdue` | `closed-alive` (la première) |
| GD12 | `collect` deux fois sur les mêmes faits après acte | le second ne répète pas l'acte du premier (idempotent par épisode) |
| GD13 | `evictee` : trois inactifs, `last_run_at` différents | le plus ancien |
| GD14 | aucune anomalie | aucun acte |

### 14.5 Service : `core/tests/guildery/test_identities.py` et `test_identities_resident.py` (I, RI)

I1-I26 (tranche 1 : I1-I20 écrits et verts ; I25, `interrupt`, en R1 ; I21-I24, I26 à leurs tranches) : démarrage avec charte, inconnue sans charte, adoption,
`queued`, `resumed`, `held` sous PAUSE puis `tend`, clé « start » sous NO_IMPROVE, doublons, `awaited` et l'allure, `close` et
les trois anciens chemins refusés, `close(drain=False)` qui rend les messages, `close(drain=True)`, `close` deux fois, inconnue,
`stop-stray`, `read(steps, préfixe, wait_s)`, charte figée et évolutive, superviseur qui parle comme le Directeur, `senders`,
cloud, relève, débrief, `fresh`, `interrupt`, `close_due`. Nouveaux, R1 (`RESIDENT=on` sauf mention) :

| # | Scénario | Attendu |
|---|---|---|
| RI1 | premier `send` d'une carte résidente | `started` ; un lancement `resident`, `View.process.state == "working"` |
| RI2 | `send` pendant un run (`next`) | `queued`, `receipt="queued"`, `injected` contient U ; aucun lancement ; fichier dans `inflight/` |
| RI3 | puis `absorb(U)`, `finish` | un seul run ; fichier dans `sent/` ; processus `idle` |
| RI4 | deux `send` pendant un run, puis `carry(U1, U2)` | un run porté, `carries=[U1, U2]`, coût = cumul − base |
| RI5 | `send(urgency="later")` pendant un run, puis `finish` | `queued`, `receipt=""` ; à la fin, un run dans le processus chaud porte le message |
| RI6 | `send(urgency="now", sender="director")` pendant un run | `resumed`, `cut` = le run, run `stopped`, `session.cut` ; `taskmaster` + `now` → 2 ; `engine` + `now` → 2 |
| RI7 | `send` à une session chaude inactive | `resumed`, `receipt="started"`, **aucun lancement** |
| RI8 | `refuse_ack` | `queued`, `receipt=""`, message dans la file ; `tend` réessaie |
| RI9 | PAUSE pendant un run : `send next` ; `now` du Directeur | `held` ; le `now` coupe le run et reste `held` |
| RI10 | `vanish` en plein run, U lu ; `tend` | run `failed`, U rendu `redelivery`, puis livré par un hôte neuf `--resume` avec la mention de panne |
| RI11 | `idle_exit` puis `send` | `resumed` par un lancement `send` (`--resume` de la même session) |
| RI12 | `close(drain=False)` chaud avec un message en main | `Closed.unsent` le contient ; processus arrêté par SIGTERM (jamais EOF) ; `reap` par le run d'ouverture |
| RI13 | `close(drain=True)` chaud, un message en file | `closing` ; le message écrit ; à son `result`, EOF ; `tend` → `closed` |
| RI14 | `RESIDENT_MAX=1`, deux sessions | la seconde évince la première inactive ; si la première travaille, la seconde part par run |
| RI15 | `interrupt` chaud sans message en main | run `stopped`, processus chaud, `tend` ne livre rien ; le `send` suivant repart avec la file |
| RI16 | `interrupt` chaud avec un message en main (V4) | SIGTERM, processus froid, le message revient à la file |
| RI17 | `interrupt(cool=True)` chaud inactif | processus en vidange puis froid, `host.ended {reason: cooled}`, session `open`, activité inchangée |
| RI18 | auto-fermeture : `close` appelé avec `environ` dont `GUILDERY_SESSION_ID` est le run en cours | `closing` (drain imposé), `by` = le nom ; à la fin du run, EOF ; `tend` → `closed` |
| RI19 | auto-fermeture d'une règle `self_close: false` ; d'une autre session ; raison `director` | 3 `SELF` ×3, rien d'écrit |
| RI20 | `Sessions.open(resume=S)` (ancien chemin) pendant qu'un hôte chaud tient S (V10) | aucun lancement ; la livraison écrite dans le FIFO de l'hôte |
| RI21 | `interrupted(run, unreported=True)` | l'enregistrement porte `cost_unreported`, coût 0 ; `View.cost_usd` inchangé |
| RI22 | `RESIDENT=off`, règle résidente | tout part par run (parité) ; un hôte vivant d'avant reçoit EOF de `tend` |
| RI23 | trois `vanish` en dix minutes | repli : le run suivant part par run, `host.fallback` ; nouvelle génération : résident |
| RI24 | `list(warm=True)` avec un hôte sans session | la vue `host-unowned` incluse |
| RI25 | `read` d'une session chaude | `View.process` (état, `idle_until`), `inflight`, `klass` |
| RI26 | les tests I1-I20 de la tranche 1 en mode résident | verts sans retouche |

### 14.6 Hôte : `core/tests/repository/test_agent_host.py` (H, un vrai FIFO, un faux `claude`, aucun vrai `claude`)

| # | Scénario | Attendu |
|---|---|---|
| H1 | `start` résident : FIFO créé `0600` dans `runtime/hosts/` `0700`, première ligne écrite, `runtime/hosts/<h>.json` écrit | `state: working`, puis `idle` au `result` |
| H2 | `send` dans le FIFO, accusé `queued` lu dans le flux en moins de `RESIDENT_ACK_S` | vrai ; le fichier dans `inflight/` |
| H3 | le faux `claude` n'accuse pas | `send` rend faux après `RESIDENT_ACK_S`, le fichier reste dans la file |
| H4 | découpe : trois runs, un porté ; `runtime/logs/<run>.jsonl` par run ; `_finish` appelé par run avec `keep_process` | trois enregistrements, les lecteurs de runs (`Sessions.list`) les voient |
| H5 | inactivité `idle_s=2` | EOF, sortie 0, FIFO retiré, `_finish(<run d'ouverture>)`, `host.ended {idle}` |
| H6 | `max_s` atteint pendant un run | le run finit, puis EOF |
| H7 | session passée `closing` pendant un run | à la fin du run, file vide : EOF |
| H8 | SIGKILL de l'hôte pendant un run | le faux `claude` finit et sort (entrée fermée) ; `tend` redécoupe le flux |
| H9 | interruption douce (rien en main) ; avec un message en main | `control_request` écrit, run `stopped`, processus vivant ; SIGTERM du groupe |
| H10 | `cancel_queued` n'est jamais envoyé | aucune ligne de ce type dans l'entrée (le faux le refuserait) |
| H11 | deux écrivains concurrents (deux threads sous le verrou de session) | les lignes ne s'entrelacent pas ; deux accusés |
| H12 | un second hôte pour la même session Claude | refusé sous `admit.lock` |
| H13 | un écrivain tardif après l'EOF | FIFO absent : faux, rien d'écrit |
| H14 | mode `split=False` (le maître de tâches de `main`) | comportement de `main` inchangé : un enregistrement pour le processus ; les tests de `feed` existants verts |

### 14.7 Supervision et ramassage : `core/tests/guildery/test_tick_sessions.py`, `test_supervise_verbs.py`, `test_supervision_sessions.py` (G, SV)

G1-G16 : les scénarios du § 10.8, joués sur `Heartbeat` (le pas `sessions`) avec `FakeAgent` résident et `FakeHost` pour les pids.
Plus :

| # | Scénario | Attendu |
|---|---|---|
| SV1 | `supervise close card-d1 --reason delivered` par le maître de tâches qui a la carte en garde, journal fini, classe `idle-open` | ok ; `closing` puis `closed`, `by=tm-self-1` ; une ligne du ledger |
| SV2 | même appel, journal non fini | refus 3 (« la carte vit : supervise nudge ou escalate ») |
| SV3 | même appel par un maître de tâches qui n'a pas la carte | refus 3 (garde) |
| SV4 | `supervise close governor` / `governor@gov-ops` par le Board Master | refus 3 (permanente ; conversation du Directeur) |
| SV5 | `supervise close tm-self-3 --reason retired` par le Board Master, `SUP_BM_ACTS=talk` / `on` | refus (`needs on`) / ok |
| SV6 | `supervise cool card-d1` pendant un run | refus (« supervise stop ») ; inactif : ok, processus froid |
| SV7 | quatrième `cool` du jour par un maître de tâches (plafond 4) ; septième `close` du Board Master | refus de plafond |
| SV8 | NO_IMPROVE : tout verbe | refusé (comme aujourd'hui) ; le pas `sessions` a tourné quand même |
| SV9 | le brief d'un maître de tâches contient la classe de session de chaque carte en garde ; celui du Board Master le tableau des hôtes | les lignes présentes (`taskmaster_wake.brief`, `boardmaster_wake.brief`) |

### 14.8 Appelants : `core/tests/guildery/test_tick_cards.py`, `test_tick_land_orchestrated.py` (C, RC)

C1-C12 (tranche 1, écrits et verts) : démarrage par `Identities.send` (clé `start`), relais des réponses (`answers-<n>`), rejeu
après plantage, relance retenue puis livrée (compte à la livraison), « landed » puis `close(drain=True)`, rattrapage `land.ok`,
verdict `close`, réponse après fermeture escaladée (`card-closed-<id>`), `supervise tell` refusé, `bin/debussy session tell` refusé (3),
mère validée fermée, messages rendus escaladés (`card-unsent-<id>`). En R2, **les mêmes, inchangés, dans les deux modes**. Plus :

| # | Scénario | Attendu |
|---|---|---|
| RC1 | une réponse du Directeur pendant un run de carte | écrite dans le processus (`receipt=queued`), pas mise en attente de fin |
| RC2 | « landed » puis `close(drain=True)` sur un processus chaud | le run finit, EOF, `tend` ferme |
| RC3 | une carte fermée : son hôte | arrêté par la fermeture ; sinon par `tend` |
| RC4 | `supervise tell` d'un maître de tâches pendant un run | `next`, jamais `now` |
| RC5 | `card-rebase-<id>` en cours pendant que `card-<id>` est chaude | `card-<id>` reste à l'écart (règle de `main`) ; son processus s'arrête à l'inactivité |
| RC6 | l'orchestrateur appelle `session close --reason delivered` après « landed » | `closing` déjà posé par le tick : rien de plus (code 0, « déjà en fermeture ») |

### 14.9 Ce qui est vérifié par un vrai `claude` (P)

Jamais dans `bin/test`. Des sondes bornées (§ 15.1), rejouées à la main avant R1 et avant R2 ; leurs journaux alimentent les
scénarios du faux `claude` :

| Vrai `claude` (sondes faites) | Par le faux (`bin/test`) |
|---|---|
| S0-S12, V1, V2, V3, V4, V5, V6, V8, V10, V13 : le format des lignes, les accusés, l'ordre, la coupure, l'interruption, les doublons, la reprise après panne, deux processus, l'EOF | tout le comportement de l'hôte et du service qui en découle (RD, GD, RI, H, G, RC) |
| **P1** (avant R2) : le contrat de l'hôte rejoué contre le vrai `claude` (`--tools ""`, haiku, 0,30 $) : H1, H2, H4, H5, H9 | n/a |
| restent non vérifiés : V1b, V7, V9, V11, V12 (§ 15.4) | leurs hypothèses sont jouées par le faux et marquées dans le scénario |

## 15. Sondes

### 15.1 Conditions

Claude Code 2.1.318. `claude -p --input-format stream-json --output-format stream-json --verbose --replay-user-messages --model
haiku --max-budget-usd 0.30`, et soit `--tools ""`, soit `--tools Read --allowedTools Read` sur un dossier jetable de six petits
fichiers ; `--no-session-persistence` sauf quand la sonde porte sur la transcription. **Jamais** `bypassPermissions`, jamais Bash
pour l'agent sondé, jamais d'agent non surveillé. Ligne d'entrée : `{"type":"user","message":{"role":"user","content":[{"type":
"text","text":"…"}]},"uuid":…}` (+ `priority`, `origin` quand indiqué) ; contrôle : `{"type":"control_request","request_id":…,
"request":{"subtype":"interrupt"}}`. Scripts : un harnais (`harness.py`) et un script par sonde, dans le scratchpad de la session
de conception (non versionnés ; les protocoles ci-dessous suffisent à les refaire ; R1 en reprend les journaux comme scénarios du
faux `claude`). Coût total des sondes : moins de 0,04 $ (S0-S12 et V1 : < 0,03 $ ; celles du 2026-11-06 après-midi : ≈ 0,015 $).

### 15.2 Vérifié par essai

| # | Protocole | Résultat réel | Ce qu'il décide |
|---|---|---|---|
| S0 | message long à t=0, un second à t=4 s sans priorité | le run 1 finit (13,6 s) ; le second est lu **après**, comme un second run du même processus, resté vivant | un processus enchaîne des runs |
| S1 | A `--session-id S` « retiens GIRAFE-42 », entrée fermée ; B `--resume S` en flux d'entrée | B répond `GIRAFE-42` puis traite un second message ; même `session_id` | `--resume` + stream-json marche |
| S2 | message long, à t=3 s un `next` d'uuid U | `command_lifecycle {U, queued}` aussitôt ; sans outil, le message attend la fin du run, puis `started`, rejoué avec **notre** uuid, `completed` | l'accusé est `command_lifecycle` |
| S3 | message long, à t=3 s le contrôle `interrupt` | `control_response success {still_queued: []}`, une ligne « [Request interrupted by user] », `result error_during_execution` coût 0 ; **le processus reste vivant** | l'interruption douce existe |
| S4 | message long, à t=3 s un `now` sans `origin`, sans outils | `queued`, le run 1 finit en `error_during_execution`, le message est lu aussitôt | `now` = couper + ouvrir le suivant |
| S5 | trois runs courts, `--session-id` imposé | `total_cost_usd` et `modelUsage` **cumulés** sur le processus ; `usage` **du run** | coût = cumul − base |
| S6 | message long, entrée fermée à t=3 s | le run **finit**, puis sortie 0 | l'EOF est l'arrêt propre |
| S7 | `--max-budget-usd 0.0004`, quatre runs | le run 2 va au bout et **dépasse**, puis `error_max_budget_usd` ; les suivants refusés à coût nul ; processus vivant | le plafond d'un run passe à l'hôte |
| S8 | SIGINT à t=4 s | le processus **sort** | jamais SIGINT |
| S9 | même session : stream-json → `claude -p --resume` classique → stream-json `--resume` | les trois se souviennent | les deux modes partagent la session : le retour arrière ne perd rien |
| S10 | RSS d'un processus inactif | **214 616 kB** sans outils ni MCP | `RESIDENT_MAX` (V11 pour les vrais réglages) |
| S11 | horodatages de S1, S9 | `system/init` ≈ 0,6 s, première réponse ≈ 1,3 s | un démarrage par `--resume` coûte ≈ 1 s : la valeur du résident est **pendant** le run |
| S12 | événements de tête | `autocompact_state {threshold: 901600, effective_window: 980000}` ; un `system/init` par run ; `post_turn_summary`, `rate_limit_event` | la compaction est loin des seuils de relève |
| **V1** | `--tools Read`, six lectures une par une, un second message à 3,5 s ; `next` (×2) et `later` | `next` : rejoué entre deux lectures (0,1 à 0,8 s après l'envoi), **un seul** `result`, le mot demandé dans la réponse ; `later` : lu dans un second run | **la porte de la résidence est franchie** |
| **V2** | comme V1, un `now` à 3,5 s, avec `origin:{kind:"human"}` puis sans | les deux : le run 1 finit **`success` avec un résultat vide et un coût rapporté**, le message ouvrant reçoit `command_lifecycle cancelled` ; un run 2 lit le `now` **et reprend le travail** (les lectures f3 à f6), le mot demandé dedans. `origin` humain : **aucune différence observée** | `now` coupe à la frontière d'outil et le travail continue dans le run suivant ; l'hôte reconnaît la coupure au `cancelled`, pas au sous-type ; on n'envoie pas `origin` |
| **V3** | sans outils, un run long ; à 2,0 / 2,7 / 3,4 / 4,1 s : `later`, `next`, sans priorité, `next` | à la fin du run 1, **un seul run** lit `next`, sans priorité et `next` ensemble (une réponse, trois `completed`) ; le `later`, arrivé le premier, n'est lu qu'**après**, dans un run à lui | `next` = sans priorité ; un run porté lit un lot ; `later` est doublé : la Guildery ne l'écrit jamais dans le processus |
| **V4** | sans outils, un run long, deux `next`, puis `interrupt` ; puis `cancel_queued` (sans et avec `uuids`) | `still_queued` = nos deux uuids ; **ils ne sont pas annulés** : lus aussitôt dans un run neuf. `cancel_queued` : `error: "Unsupported control request subtype: cancel_queued"` | `interrupt` avec des messages en main = SIGTERM (§ 4.5) ; aucune annulation côté `claude` |
| **V5** | session persistée ; un message lu (`started`), SIGKILL de `claude` à 3 s ; `claude -p --resume` : « quelle était ma dernière demande ? » | le message est dans la transcription, suivi d'une réponse synthétique « No response requested. » ; le modèle repris cite la demande **précédente** | un message n'est remis qu'au `result` ; après une panne il est relivré avec la mention (§ 8.1) |
| **V6** | le même uuid deux fois : processus inactif, puis pendant un run | inactif : la copie est **rejouée** mais aucun run ne part ; pendant un run : la copie n'a ni lifecycle ni run | `claude` déduplique ; l'accusé est le lifecycle, jamais le rejeu |
| **V8** | sans outils, `interrupt` à 5 s d'un long texte, puis un run court | le run interrompu : coût 0, `modelUsage` vide ; le run suivant : coût cumulé = **son seul coût** (aucun jeton du run interrompu dans le cumul) | le coût d'un run coupé en pleine génération est invisible : `cost_unreported` (§ 9) |
| **V10** | A chaud (`--session-id S`, persisté) retient GIRAFE ; B `claude -p --resume S` à côté retient ZEBRE ; A interrogé ; puis C `--resume S` | B réussit (même `session_id`) ; A ne connaît que GIRAFE ; **C ne connaît que GIRAFE** ; la transcription contient les deux | deux processus sur une session = un run perdu en silence : garde « un seul processus par session Claude » (§ 13.3) |
| **V13** | sans outils, un run long, un `next` en main, puis EOF | le run finit, **puis le message en main est lu** dans un run à lui, puis sortie 0 | l'EOF vide ce que `claude` a en main : bon pour la vidange, interdit pour une fermeture immédiate |

**Corrigé par ces sondes** (ce que la conception précédente supposait) : « un message à un processus inactif n'a pas de
`command_lifecycle` » est faux en 2.1.318 (V6, V2 : il en a toujours) ; « `now` + `origin` humain lit le message dans le même run »
n'est pas observé (V2) ; « `cancel_queued` (≥ 2.1.219) » n'existe pas (V4) ; « un message `started` est remis » est faux (V5) ;
« l'hôte ne passe le fichier dans `sent/` qu'à `started` » devient « au `result` ».

### 15.3 Auto-fermeture : sans objet en sonde

Le geste (`l'ancien `guildery` (supprimé, ADR 0013) session close`) est une commande que l'agent lance par Bash : le sonder demande Bash pour l'agent sondé,
exclu ici. Ce qui en dépend de `claude` est déjà vérifié : la fin du run en cours après l'EOF (S6, V13). Le reste est hermétique et
couvert par RI18, RI19, G1, RC6 et `core/tests/bin/test_guildery_session.py`. Protocole prêt, **seulement avec l'accord du Directeur**,
en session surveillée, sur un home de worktree (aucun effet sur le vivant) : `--allowedTools "Bash(l'ancien `guildery` (supprimé, ADR 0013) session close:*)"`,
`--permission-mode default`, l'invite « quand tu as écrit OK, ferme ta session » ; attendu : un `result`, `session.closed {by:
<nom>}`, l'hôte sorti 0. Il ne décide rien de la conception ; il vérifie l'invite des rôles (R2).

### 15.4 Non vérifié (protocole prêt)

| # | Question | Protocole | Ce qu'il décide | Quand |
|---|---|---|---|---|
| V1b | un outil lent retarde-t-il la lecture d'un `next` jusqu'à sa fin ? | surveillé, avec l'accord du Directeur (il faut un outil lent : `Bash` `sleep 120` dans un dossier jetable, `--allowedTools "Bash(sleep:*)"`, `--permission-mode default`) ; un `next` à 10 s ; mesurer le rejeu | si oui (attendu par la doc) : la console dit « lu à la fin de l'outil en cours » et propose « Arrêter et dire » ; si non : rien à changer | avant la tranche 2 (le texte de la console) |
| V7 | un processus inactif pendant des heures : mémoire, connexion, jeton OAuth ? | sans outils : un run, 6 h d'attente, un run ; RSS toutes les 10 min | une `idle_minutes` longue (une session « toujours chaude ») ; sans lui, les durées restent courtes | avant tout `idle_minutes` > 60 |
| V9 | forme de `compact_boundary` ; un réglage pour couper l'auto-compaction | sans outils, haiku, fenêtre réduite si un réglage le permet ; sinon la doc des réglages | le marquage `compacted` (RD16 joue la forme supposée) | avant R2 si possible ; sinon à la première occurrence (le run est marqué « compaction inconnue ») |
| V11 | RSS avec les vrais réglages (outils, `bypassPermissions`, MCP éteint) | **passif** : `ps -o rss` du maître de tâches résident de `main` (déjà en service) et d'un run de carte en cours ; aucune session lancée | `RESIDENT_MAX` | pendant R0 (la semaine de mesure) |
| V12 | une tâche Bash d'arrière-plan survit-elle d'un run à l'autre, et son `GUILDERY_SESSION_ID` est-il celui du lancement ? | surveillé, avec V1b | le ramassage à la fin du processus (et non du run) ; sinon un ramassage par run | avant R2 |

## 16. La tranche 1 : les cartes orchestrées (implémentée)

**Où elle en est.** Écrite test d'abord et revue (PR #64, `1ff2020` à `06baa67`), fusionnée dans la branche de conception
`claude/session-module-design`, **pas dans `main`**. `main` a avancé dans les mêmes fichiers (§ 2) : son atterrissage est le premier
pas de R0 (§ 17.1).

**Ce qu'elle fait.** `domain/session_life.py` (306 lignes) : noms, fichier, `wake_refusal`, charte, `next_move`, `DEFAULTS`
(`card` reprend). `service/identities.py` (505 lignes) : `for_tree`, `send`, `read`, `close`, `tend` ; types `Message`, `Sent`,
`Closed`, `View`, `Change`. `service/sessions.py` : `TELL_SENDERS = session_life.SENDERS`, `open(identity=)` et la garde,
`tell(awaited=, hold=)`, `Told.cause/reason`, `_deliver_locked` ne force l'allure que pour un message attendu. `_tick_cards.py` :
`_close_finished` (verdict `close` → `abandoned` ; mère validée ou `land.ok` → `delivered`, rattrapage compris), démarrage clé
`start`, relais `answers-<n>` (`awaited=True`), file servie par `tend`, relance `nudge-<run>` comptée **à sa livraison**, réponse à
une carte fermée → escalade `card-closed-<id>`, messages rendus → `card-unsent-<id>`. `_tick_land.py` : refus et « landed » par
`Identities.send`, puis `close(…, "delivered", drain=True)`. `supervise_verbs._nudge` : `CLOSED` → refus. Tests D1-D12, I1-I20,
C1-C12, `core/tests/impact.json`, `architecture.md` § 3.1/3.3, `runtime.md`.

**Précisions telles qu'implémentées** (elles font partie de l'interface) : une `key` n'est un doublon que si la session en garde
une trace (un run ou un message en boîte) ; une session `fresh` qui a des runs écrit le message dans sa boîte et démarre un run neuf
qui la porte ; le dernier run, à la seconde près, est celui qui tourne (`last_run`) ; un premier run porte la boîte entière (la
première invite telle quelle, puis chaque message en section) ; une `SessionError` de `Sessions.open` ou de `control.deliver` à
cause non vide est un `held`, sans cause (1, 2) elle remonte. `View` n'a ni `inflight`, ni `process`, ni `klass` (R1).

## 17. R0 : atterrir la tranche 1, mesurer (aucun changement de comportement)

**But.** La tranche 1 dans `main`, et sept jours de référence du délai entre l'acceptation d'un message et sa lecture, par famille,
contre lesquels R2 sera jugée.

### 17.1 Pas 0 : la tranche 1 sur `main`

1. Worktree `.worktrees/session-r0` depuis `main` ; `git merge --no-ff origin/claude/session-slice-1-cards` (ou rebase des huit
   commits de `1ff2020` à `06baa67`, au choix de l'exécutant ; l'historique de la branche de conception reste).
2. Conflits attendus : `_tick_cards.py` (`main` y a mis `card-rebase-<id>` : « `card-<id>` laissé à l'écart pendant qu'un
   `card-rebase-<id>` tourne »), `_tick_land.py` (la session courte de rebase, `supervise reland`), `sessions.py` (`permissions`
   `deny`/`additionalDirectories` gardés pour la reprise ; `open(resident=<fifo>)` refusé avec `resume`), `agent_runner.py`
   (`Launch.resident`, `feed`). Règle : **les deux comportements restent** ; la garde de la tranche 1 s'applique aussi à
   `open(resident=)` (une session fermée n'est pas ouverte en résident).
3. Tests ajoutés pour la jonction, rouges d'abord : **C13** une carte dont `card-rebase-<id>` tourne n'est ni démarrée ni relancée
   par `Identities` (la règle de `main`, par la vue de la session) ; **C14** l'atterrissage d'une carte rebasée ferme `card-<id>`
   en vidange et ne touche pas `card-rebase-<id>` ; **I27** `Sessions.open(resident=<fifo>)` d'un rôle dont la session est fermée
   → 3 `CLOSED`.
4. `bin/test` complet ; `bin/land session-r0`. Smoke test depuis le worktree (son `GUILDERY_HOME` est vide) : armer une carte à la main, `land.ok`, `bin/tick
   --dry-run` puis un vrai pas, le fichier dans `closed/`, `bin/debussy session tell` refusé.

### 17.2 Ce qui est écrit

| Fichier | Changement |
|---|---|
| `core/src/guildery/service/sessions.py` | `tell` écrit l'événement `session.told {name, run, session, sender, awaited, urgency: "later", uuid, key}` après l'écriture du fichier ; `_deliver_locked` et la boîte d'un premier run (par `Identities`) écrivent `session.delivered {name, run, uuids, waited_s, path}` ; `waited_s` = maintenant − l'instant du nom du fichier le plus ancien du lot ; l'en-tête du fichier gagne `uuid:` (uuid4 ; uuid5 de la clé quand `Identities` en a une) |
| `core/src/guildery/service/identities.py` | la boîte livrée à un premier run émet `session.delivered {path: "start"}` ; passe la `key` à `Sessions.tell` pour l'uuid |
| `core/src/guildery/domain/session_latency.py` (nouveau, pur) | `pairs(told, delivered)` : chaque `session.told` et son `session.delivered` (par uuid), ou « non livré » ; `history(sent_files, runs)` : pour les fichiers de `runtime/tell/<s>/sent/` d'avant R0 (le nom est l'instant d'acceptation), le délai jusqu'au `started_at` du premier run de `s` lancé après ; `family(name)` (`card`, `@`, `tm`, `boardmaster`, `release-manager`, `build`, autre) ; `stats(delays)` → n, médiane, p90, max |
| `core/src/guildery/api/cli/_session.py` (nouveau) | `session latency [--days N] [--since ISO] [--save] [--json]` : lit `Ledger.events` et, pour l'historique, `runtime/tell/*/sent/` et `runtime/sessions/` ; `--save` écrit `memory/log/measures/session-latency-<date>.json` |
| `core/src/guildery/api/cli/guildery.py` | le verbe `session` délègue à `_session.main` (lecture : permis à un superviseur) |
| `core/tests/impact.json` | les nouveaux fichiers et leurs tests |

### 17.3 Tests d'abord (dans cet ordre, un commit par pas)

1. `core/tests/guildery/test_session_latency.py` : **L1** une paire told/delivered → délai ; **L2** un told sans delivered → « non
   livré » ; **L3** un lot de trois uuids livrés ensemble → trois délais ; **L4** l'historique : trois fichiers `sent/` et deux runs
   → les délais au run suivant ; **L5** `family` des 8 formes de noms ; **L6** `stats` (n pair et impair, vide).
2. `core/tests/guildery/test_sessions.py` : **E1** `tell` écrit `session.told` (champs) ; **E2** la livraison de fin de run écrit
   `session.delivered` avec `waited_s` ; **E3** la suite `test_sessions*` verte sans retouche.
3. `core/tests/guildery/test_identities.py` : **E4** le premier run d'une boîte écrit `session.delivered {path: "start"}`.
4. `core/tests/bin/test_guildery_session.py` : **CL1** `session latency --json` sur un home de test.

### 17.4 Critère de fin, retour arrière, risques

- Fin : la suite verte ; sur le home vivant, chaque message accepté a son `session.told` (contrôle : `session latency` ne trouve
  aucun told sans delivered de plus de 24 h qui ne soit ni `held` ni `unsent`) ; **sept jours** plus tard,
  `memory/log/measures/session-latency-<date>.json` existe avec médiane et p90 par famille ; V11 relevé (passif).
- Retour arrière : revenir au commit précédent (des événements ajoutés seulement ; aucun lecteur ne casse).
- Risques : la jonction avec `main` (le plus gros risque de R0 : deux règles sur `card-rebase` et la session de carte) — parade :
  C13/C14 et la règle « les deux comportements restent » ; le volume du journal (un événement par message : quelques centaines par
  jour) — négligeable.

## 18. R1 : le mécanisme résident, éteint

**But.** Tout le mécanisme et son plancher écrits et testés, `RESIDENT=off` : aucun comportement du vivant ne change ; le maître de
tâches résident de `main` continue sur son chemin (`split=False`).

### 18.1 Ce qui est écrit

| Fichier | Changement |
|---|---|
| `core/src/guildery/domain/resident.py` (nouveau, ~300 lignes) | § 7.2 : `HostState`, `step`, `split`, `cost`, `message_id` |
| `core/src/guildery/domain/session_gc.py` (nouveau, ~200 lignes) | § 7.3 : `HostFacts`, `SessionFacts`, `Thresholds`, `CLASSES`, `classify`, `collect`, `evictee` |
| `core/src/guildery/domain/session_life.py` | `URGENCIES`, `finished` dans `REASONS`, `SELF_REASONS`, `Resident`, `Rule.resident/self_close/permanent`, `urgency_fault`, `self_close_refusal`, `next_move` (`wait(write=)`) ; `rules` valide les nouvelles clés (sans fichier encore) |
| `core/src/guildery/domain/incidents.py` | genre `incident.session`, `SESSION_CAUSES`, `Incident.session` |
| `core/src/guildery/domain/run_reading.py` | `summarize(..., base=0.0)` : coût = cumul − base |
| `core/src/guildery/repository/agent_host.py` (nouveau, ~250 lignes) | la boucle de l'hôte : la branche FIFO de `_supervise` déplacée ici (`split=False` : identique) et le mode `split=True` (§ 6.3) autour de `resident.step` ; il appelle ``session_runs.ended`` et `l'ancien `guildery` (supprimé, ADR 0013) session _carried` comme le superviseur appelle `_finish` |
| `core/src/guildery/repository/agent_runner.py` | `Launch.urgency/idle_s/max_s/split/message_id`, `Ref.host` ; `ClaudeCli.start` d'un `resident` lance `agent_host` ; `send` écrit dans le FIFO d'un hôte vivant de la session (et attend l'accusé) ou lance un hôte par `--resume` ; `stop` résident : interruption ou SIGTERM ; `--replay-user-messages` au lancement résident ; `feed` inchangé |
| `core/src/guildery/repository/agent_fake.py` | le mode résident (§ 14.1) |
| `core/src/guildery/service/sessions.py` | `tell(urgency=)` ; les champs `process`, `cost_base_usd`, `carried`, `carries`, `cut_by`, `cost_unreported` ; `Control.finish(..., keep_process=False)` ; la garde V10 dans `open(resume=)` ; un `open` résident sous `admit.lock` (`RESIDENT_MAX`, éviction) ; `RESIDENT=off` : `Launch.resident` jamais posé par ce chemin (celui du maître de tâches, `open(resident=<fifo>)`, inchangé) |
| `core/src/guildery/service/_followups.py` | `ended` par run (`keep_process`) : livre la file (`later`) dans le processus chaud |
| `core/src/guildery/service/identities.py` | `send(urgency=)` ; `Sent.receipt/cut` ; `View.inflight/process/klass` ; **`list`** et **`interrupt(cool=)`** (de la tranche 2, avancés : le pas `sessions` et l'hôte en ont besoin) ; `close` résident (§ 4.6) et l'auto-fermeture (`environ`) ; `tend` : `session_gc.collect` et ses actes, épisodes et incidents |
| `core/src/guildery/service/_tick_sessions.py` (nouveau) | le pas `sessions` : `identities.tend()` ; jamais sauté (ni PAUSE, ni NO_IMPROVE, ni `--followup`) ; une ligne de `tick.log` (`sessions: n chauds, actes …`) |
| `core/src/guildery/service/heartbeat.py` | `"sessions"` dans `_STEPS` et dans `PASS` juste après `"reconcile"` |
| `core/src/guildery/api/cli/_session.py` | `session list`, `session show`, `session close` (§ 4.6.1), `session _carried` (interne, `_OWN_RUN_ONLY`) |
| `guildery.conf` | `RESIDENT="off"`, `RESIDENT_MAX="4"`, `RESIDENT_ACK_S="5"`, `INTERRUPT_GRACE_S="10"`, `RESIDENT_OVERDUE="2"`, `SESSION_CLOSING_MAX_MIN="60"`, `SESSION_IDLE_OPEN_H="24"`, `RESIDENT_PROCESS_USD` (vide : la règle des 5 ×), avec leur commentaire |
| `core/tests/impact.json`, `docs/operating/architecture.md` (§ 3.1, 3.2, 3.3, 3.5 : le pas `sessions`) | à jour |

### 18.2 Ordre des commits (test d'abord, `bin/test --fast <fichiers>` à chaque pas)

1. `test_session_life.py` D18-D23 rouges → `session_life.py` → verts.
2. `test_resident.py` RD1-RD18 rouges → `resident.py` → verts.
3. `test_session_gc.py` GD1-GD14 rouges → `session_gc.py`, `incidents.py` → verts.
4. `core/tests/repository/fake_claude.py` (le faux, d'après les journaux des sondes) ; `test_agent_host.py` H14 d'abord (**parité** du
   maître de tâches : déplacer la branche FIFO sans rien changer, les tests de `feed` verts), puis H1-H13 rouges →
   `agent_host.py`, `agent_runner.py` → verts.
5. `agent_fake.py` (mode résident) et `run_reading` (`base`) ; `test_identities_resident.py` RI1-RI26 rouges → `sessions.py`,
   `_followups.py`, `identities.py` → verts ; **les suites `test_sessions*`, `test_identities.py`, `test_tick_cards.py`,
   `test_tick_land_orchestrated.py` vertes sans retouche** (si un test existant échoue, c'est une régression : corriger le code).
6. `test_tick_sessions.py` G1-G11, G16 rouges → `_tick_sessions.py`, `heartbeat.py` → verts (G12-G15 demandent les verbes : R2).
7. `core/tests/bin/test_guildery_session.py` CL2-CL6 rouges (CL2 `list --json` ; CL3 `close` hors session ; CL4 `close` depuis une
   session : sa propre session, drain ; CL5 refus `SELF` ; CL6 `_carried` refusé hors de l'hôte) → `_session.py` → verts.
8. `guildery.conf`, `core/tests/impact.json`, `architecture.md` ; `bin/test` complet **deux fois** (`RESIDENT=off` puis `on` dans
   l'environnement du test) ; la sonde P1 (§ 14.9) à la main ; `bin/land`.

### 18.3 Critère de fin, retour arrière, risques

- Fin : la suite verte dans les deux modes ; `core/tests/test_architecture.py` vert sans toucher `VERB_EXCEPTIONS` (`Identities` : 6
  verbes ; `AgentRunner` : 8) ; P1 conforme au faux (sinon le faux est corrigé et la différence notée au § 15) ; sur le vivant,
  24 h après : **aucun** fichier dans `runtime/hosts/` (`RESIDENT=off`), le maître de tâches résident inchangé (ses réveils et son
  coût dans les bornes des sept jours de R0), le pas `sessions` dans `tick.log` à chaque passe, aucun incident `incident.session`.
- Retour arrière : revenir au commit précédent ; `RESIDENT=off` rend le mécanisme inerte de toute façon ; le pas `sessions` sans
  hôte ne fait que la livraison des files de la tranche 1.
- Risques : **la régression du maître de tâches résident** en déplaçant la branche FIFO (parade : H14 d'abord, `split=False`
  identique) ; **le pas `sessions` sous PAUSE** livre-t-il quelque chose ? (parade : il passe par les gardes, G11 et RI9) ; un
  faux `claude` qui diverge du vrai (parade : P1, et les scénarios tirés des journaux réels) ; la taille de R1 (12 fichiers) :
  chaque pas du § 18.2 est un commit vert, l'atterrissage peut se faire en deux fois (pas 1-4, puis 5-8) sans rien allumer.

## 19. R2 : le pilote `card-<id>` résident, et le ramassage par les superviseurs

**Pourquoi les cartes.** La tranche 1 en a fait des sessions (le chemin `send` est testé par C1-C14) ; c'est la famille où le
message attend le plus longtemps la fin d'un run (un run de carte travaille des dizaines de minutes) ; elle est tenue par
NO_IMPROVE et ne touche ni le produit ni les chantiers ; une panne y coûte une relance que `_tick_cards` sait faire. Les autres
candidats « moins critiques » sont `fresh` ou `ephemeral` (`summary`, `aside`, `review`) ou touchent le produit
(`release-manager`).

### 19.1 Ce qui est écrit

| Fichier | Changement |
|---|---|
| `core/src/guildery/domain/session_life.py` | `DEFAULTS["card"] = Rule("card", continuity="resume", resident=Resident(10))` |
| `guildery.conf` | `RESIDENT="on"` (commit à part, le dernier : c'est l'interrupteur) |
| `core/src/guildery/domain/supervise_caps.py` | `RULES["close"]`, `RULES["cool"]` (§ 10.5) ; `session` dans les arguments ; `ACTS` : `cool` dans `talk`, `close` dans `on` |
| `core/src/guildery/service/supervise_verbs.py` | les effets `close` et `cool` par `Identities` ; les gardes (permanente, conversation, garde de la carte, journal fini, classe relue) ; `stop` → `interrupt(by=<tm>)` |
| `core/src/guildery/service/supervision.py`, `domain/supervision.py` | `Signals` gagne la classe de la session de la carte (et de `card-rebase-<id>`) ; aucune classe de carte nouvelle |
| `core/src/guildery/domain/taskmaster_wake.py`, `domain/boardmaster_wake.py` | le brief : la classe de session de chaque carte en garde ; le tableau des hôtes (balayage global) |
| `core/src/guildery/api/cli/_supervise.py` | `supervise close`, `supervise cool` (usage, arguments) |
| `core/prompts/orchestrator.md` | « Quand la carte est livrée (« landed ») et ta dernière mise à jour écrite, ferme ta session : `l'ancien `guildery` (supprimé, ADR 0013) session close --reason delivered`. Une carte abandonnée : `--reason abandoned`. » |
| `core/prompts/taskmaster.md`, `boardmaster.md` | les deux verbes, quand les appeler, ce qu'ils ne font pas (aucun `now`, aucune fermeture d'une carte vivante, d'une session permanente ou d'une conversation) |
| `core/tests/impact.json`, `docs/operating/architecture.md`, `docs/operating/runtime.md` (§ cartes : « la session d'une carte reste chaude 10 min entre deux messages ») | à jour |

### 19.2 Ordre des commits (test d'abord)

1. Le fixture de `test_tick_cards.py` et `test_tick_land_orchestrated.py` paramétré par mode ; **C1-C14 verts dans les deux modes**
   sans retouche des attentes ; RC1-RC6 rouges → la règle `card` résidente (dans le test : `rules=` injecté) → verts.
2. `test_supervise_verbs.py` SV1-SV8 rouges → `supervise_caps.py`, `supervise_verbs.py`, `_supervise.py` → verts.
3. `test_supervision_sessions.py` SV9 et `test_tick_sessions.py` G12-G15 rouges → `supervision.py`, briefs → verts.
4. Les invites ; la sonde P1 rejouée ; V9 et V12 faits si le Directeur autorise V12 (§ 15.4) ; `bin/test` complet ; `bin/land`.
5. Dernier commit, seul : `RESIDENT="on"` ; `bin/land`. Le pilote commence à cet atterrissage.

### 19.3 Le pilote : mesure, critère de fin, retour arrière

Sept jours avec `RESIDENT=on`, comparés aux sept jours de R0 (`l'ancien `guildery` (supprimé, ADR 0013) session latency --days 7 --save`) :

- **Fin** (tout à la fois) : aucun message perdu (chaque `session.told` a son `session.delivered` ou son `unsent`) ; délai p90 des
  messages arrivés pendant un run de carte **sous la minute** (la période du tick reste pour ce qui attend en file) ; coût médian
  par carte livrée à ± 15 % de R0 ; aucun incident `incident.session` non expliqué ; mémoire des hôtes sous 1,5 Go ; le nombre de
  runs à `cost_unreported` compté et dit.
- **Retour arrière** (n'importe quel critère suffit) : un message accepté ni lu ni rendu ; des runs `lost` de cartes plus de deux
  fois plus fréquents qu'en R0 ; le coût médian d'une carte livrée en hausse de plus de 15 % ; un hôte orphelin vu deux passes de
  suite ; la mémoire au-delà de 1,5 Go ou un repli sans cause comprise. Le geste : `RESIDENT="off"` (un commit, `bin/land`) ; les
  hôtes vivants finissent leur run et reçoivent l'EOF de `tend` ; le run suivant part par run sur la même session (S9). Aucune
  donnée à migrer.
- Risques : une carte vivante coupée par une panne de l'hôte (parade : la relance `nudge-<run>` existante, la relivraison V5) ;
  un message du Directeur lu « trop tôt » au milieu d'une étape (voulu : c'est la décision 2 ; l'orchestrateur garde son journal) ;
  un superviseur qui ferme à tort (parade : les gardes du § 10.5, `close` en `on` seulement, la classe relue à l'appel).

## 20. Les tranches suivantes

### 20.1 Le plan (une par famille d'appelants, test d'abord, `bin/land`, critère vérifié avant la suivante)

```
T1 ─▶ R0 ─▶ R1 ─▶ R2 ─┬─▶ T2 (improve, console, CLI) ─▶ T4 (conversations résidentes)
                      ├─▶ T3 (superviseurs, la table) ─▶ T4
                      │                 └─▶ T5 (release) ─▶ T6 (chantiers) ─▶ T7 (entretien ponctuel) ─▶ T10
                      └─▶ T8 (cloud), T9 (éphémère) : indépendantes, après T2           (T10 : démotion de Sessions)
```

| # | Famille | Fichiers touchés (principaux) | Résident | Tests | Critère de fin | Supprimé | Dépend de |
|---|---|---|---|---|---|---|---|
| 2 | `improve-<id>`, `card-rebase-<id>` ; la console v2 et le CLI | `_tick_land.py` (`improve-*` : `send`, `close` à `land.ok`), `_tick_cards.py` (plafond cumulé par `charter.total_usd` + grants ; `card-rebase-<id>` par `Identities`, `close` après ses deux essais), `api/cli/guildery.py` (`tell` → `send`, `stop` → `interrupt`, `spawn` → `send` avec `fresh=True` sans `--resume`, `ps --sessions`), passerelle (`guildery_gateway/sessions.py`, `commands.py` : § 11), `core/console2/` (§ 11) | `improve` : oui (10 min), après la mesure de R2 | CLI (`core/tests/bin/`) ; passerelle (pytest) ; front (`node --test`) ; V1b fait | un `improve-*` livré est fermé ; la console écrit, coupe, arrête, refroidit et ferme par le module ; `_tick_cards` ne lit plus `CARD_BUDGET_USD` | `Sessions.tell`/`stop` par la passerelle et le CLI | R2 |
| 3 | superviseurs : `tm-*`, `boardmaster` ; la table et la relève | `operating/session-life.json` (§ 12.2), `session_life.py` (`rules` lu du fichier, `relieve_due`, `close_due`, `handoff`, `debrief`, état `relieving`), `identities.py` (relève, débrief, `close` par `tend`), `sessions.py` (garde `relieving`), `supervision.py` (`wake` → `send` ; la résidence de `main` passe par `Launch.split=True` et `RESIDENT_MAX`), `_tick_supervise.py` (`hung` → `interrupt` ; les arrêts du maître de tâches résident — jour de Paris, plafond du jour, retraite — deviennent `interrupt(cool=True)` ou `close(retired)`), `_tick_postmortem.py` (`retired` au scellé), `supervise_verbs.py` (`tell` → `send`, plafonds « par réveil » → « par run ») ; `agent_runner.feed` supprimé | `tm` : oui (parité avec `main`), `boardmaster` : non | D13-D17, I22-I24, I26 ; `test_supervisor_runtime.py`, `test_tick_supervise.py` verts | un `tm-*` retiré est fermé ; le Board Master : une génération par jour au plus, relève par débrief ; une semaine de mesure du coût par réveil (comparée à la semaine d'avant), puis la décision 11 (reprise) | « never a resume » codé dans `wake` ; `SUP_RESIDENT*` ; `feed` | R2 |
| 4 | conversations (`governor@<fil>`, `dept-<id>@<fil>`) | `converse.py` (`turn` → `send(invite, charter(senders=("engine",), model, effort, run_budget), fresh=…)` ; le nom du code `Converse.turn` reste, § 24), `_converse.py` (`why_not_resumed` supprimé : la règle `@`), `guildery.conf` (`CONVERSE_RESUME_*` lus comme défauts, puis retirés) | `@` : oui (15 min) ; `@gov` : non | les tests de `converse` verts ; un fil lourd → `relieved` avec la raison dite | `Converse._previous` et `bin/lib/converse-resume.sh` sans appelant | `_previous`, `why_not_resumed` | T2 (le bouton « Arrêter et dire »), T3 (la table) |
| 5 | release : `release-manager-<v>`, `grill-`, `grill-judge-`, `release-review-`, `straighten-`, `sync-`, `postmortem-<v>`, `shaper-*` | `bin/release-watch` (`bin/debussy mail send` au lieu de `--resume prev`), `bin/lib/release_steps.py`, `bin/grill`, `bin/postmortem` ; `publication.py` (release archivée → `close(…, "subject-gone")`) | `release-manager` : décidé ici, d'après R2 | `core/tests/test_release_*` verts | aucun `--resume` dans `bin/` | `prev`/`--resume` de `bin/release-watch` | T3 |
| 6 | chantiers : `build-`, `deps-`, `review-`, la file de démarrage | `_build.py`, `_work.py` (`send` avec charte), `_spawn_queue.py` (une entrée nomme la session ; `Control.drain` → `tend(<nom>)`), `sessions.py` (`open(hold_only=True)`), `bin/sweep` (PR fusionnée ou fermée → `close`) | `build`, `deps` : décidé ici | `test_sessions_queue.py`, `test_spawn_drain.py`, `core/tests/test_auto_lots.py` verts ; FIFO de la file préservé | aucun démarrage de chantier hors `Identities` | le rejeu par `bin/debussy session tell <argv>` | T5 |
| 7 | entretien ponctuel : `governor` (ops), `committee`, `brief-*`, `compact-*`, `summary-<v>`, `demo-*`, `qa-e2e` | `_tick_gate.py`, `converse.py` (`committee`, `brief`), `_compact.py`, `release_summaries.py` (`read(wait_s=…)`), l'invite du governor | non | tests existants verts | aucun `Sessions.open` dans `service/` hors `identities.py` | les `["spawn", …]` de ces modules | T6 |
| 8 | cloud | `identities.py` (`where="cloud"`), `_cloud.py` | jamais | I21 ; `test_sessions_cloud.py`, `test_sessions_improve_cloud.py` verts | un builder cloud se ferme | `Sessions.open(cloud=…)` hors module | T2 |
| 9 | éphémère : `aside` | `agent_runner.py` (`Launch.persist`, `Launch.fork` : des champs), `supervise_verbs.py` (`aside` → `send` + `read(wait_s=180)`), `side_ask.py` supprimé | interdit | `test_supervise_verbs.py` (aside) vert | les questions de côté sont des runs comptés | `side_ask.py`, `side_ask_fake.py` | T2 ; à ne faire que si leur coût doit entrer dans le ledger |
| 10 | démotion de `Sessions` | `sessions.py` → `_runs.py`, sa garde et ses mots-clés temporaires retirés, `api/cli/guildery.py`, la passerelle (`Identities.for_tree`), `core/tests/test_architecture.py` (l'exception retirée), `architecture.md` § 3.3, § 7 | n/a | toute la suite | `Identities` seul module public de session | `Sessions` public, la garde de coexistence | T2-T9 |

Les lecteurs de runs (`Ledger`, `supervision.scan`, `card_dag`, `Talk`) lisent des **runs** : à la tranche 10 ils passent par
`Identities.read(name).last`, ou gardent `Ledger` sur `runtime/sessions/` (inchangé).

### 20.2 Les familles d'appelants sur l'interface (preuve de couverture)

| # | Famille | Session | Continuité, résidence | Gestes | Fermée par | Tranche |
|---|---|---|---|---|---|---|
| 1 | run d'ops du governor | `governor` | fresh, permanente | `send(brief, awaited=True)` | jamais | 7 |
| 2 | conversations | `governor@<fil>`, `dept-<id>@<fil>` | resume + résident ; `@gov` fresh | `send(invite, charter(senders=("engine",)), fresh=…)` | jamais (le fil est au Directeur) | 4 |
| 3 | comité | `committee` | fresh, permanente | `send(convocation, awaited=True)` | jamais | 7 |
| 4 | lecteur du Directeur | `brief-<key>` | fresh | `send` | demande tranchée (`subject-gone`), inactive 60 j | 7 |
| 5 | orchestrateur de carte | `card-<id>` | resume + **résident (R2)** | `send(…, key=…)`, `tend`, `close` | livrée (`delivered`), fermée (`abandoned`), **elle-même** (`finished`/`delivered`) | 1, R2 |
| 6 | rebase de carte | `card-rebase-<id>` | fresh | `send` | ses deux essais (`runs: 2`), la carte livrée | 2 |
| 7 | maîtres de tâches | `tm-<board>-<n>` | fresh + résident (parité `main`) | `send(brief)`, `interrupt` (pendu), `interrupt(cool=True)` (fin du jour) | retraite (`retired`), Board Master | 3 |
| 8 | Board Master | `boardmaster` | resume, relève, débrief ; permanent | `send(brief)`, `interrupt` | jamais (relevé) | 3 |
| 9 | question de côté | `aside-<superviseur>` | ephemeral | `send` + `read(wait_s=180)` | `runs: 1` | 9 |
| 10 | compaction | `compact-<mode>` | fresh, permanente | `send` | jamais | 7 |
| 11 | builders, dépendances | `build-<n>`, `deps-<mois>` | resume (+ résident : T6) | `send` (charte, cwd du worktree) | PR fusionnée ou fermée (`bin/sweep`), elle-même, inactive 30 j | 6 |
| 12 | revues | `review-<pr>` | fresh | `send(invite, charter(cwd=worktree))` | PR fusionnée, inactive 30 j | 6 |
| 13 | étapes de release | `<étape>-<v>` | fresh | `send` (CLI) | release archivée (`subject-gone`) | 5 |
| 14 | release manager | `release-manager-<v>` | resume (+ résident : T5) | `send(réveil)` | release archivée, elle-même, inactive 14 j | 5 |
| 15 | cartes classiques | `improve-<id>` | resume + résident (T2) | `send` ; refus de land : `send(awaited=True)` | `land.ok`, carte fermée, elle-même | 2 |
| 16 | `shaper-*`, `demo-*`, `qa-e2e` | idem | fresh | `send` | inactive 30 j | 5, 7 |
| 17 | résumés | `summary-<v>` | fresh | `send` + `read(wait_s=…)` | release archivée, inactive 60 j | 7 |
| 18 | cloud | le nom de sa famille | `where="cloud"`, jamais résident | `send` (`cloud_send`), `close` | comme sa famille | 8 |
| 19 | la console v2 | la session affichée | n/a | `send(director, awaited, urgency)`, `interrupt(cool=)`, `close(director)` | le Directeur | 2 |
| 20 | verbes des superviseurs | les sessions en garde | n/a | `send(taskmaster)`, `interrupt(by=<tm>)`, `close`, `interrupt(cool=True)` | n/a | R2, 3 |
| 21 | le CLI | `role[@fil]` | n/a | `spawn` → `send(fresh=True)`, `tell` → `send`, `stop` → `interrupt`, `session close`, `list`, `show` | n/a | R1, 2 |

Aucune famille n'a besoin d'un verbe de plus : ce qui les distingue est une charte, une règle de la table, ou le moment où quelqu'un
ferme.

## 21. Alternatives écartées

1. **Ajouter `close` et la relève à `Sessions`** (9 verbes, modèle du run) : la décision « neuf ou reprise » resterait aux appelants.
2. **La session = la session Claude** : une relève change la session Claude ; un uuid ne dit rien à l'appelant.
3. **Un processus par run partout** (la conception d'origine) : écarté à la demande du Directeur, qui veut les messages lus pendant
   le run ; V1 l'a rendu possible. La valeur du résident est **l'écriture dans un run qui travaille**, pas le processus chaud entre
   deux runs (≈ 1 s, S11) : d'où des `idle_minutes` courtes.
4. **Un démon `guildery-sessiond`** : un point unique de panne, redémarré à chaque atterrissage de `core/src/guildery/` (il ferme tous
   les processus) ou faisant tourner du vieux code ; écarté pour l'hôte détaché par session.
5. **Une socket Unix par hôte** (la version précédente de ce document) : un serveur par hôte, une limite de 108 octets, une réponse
   synchrone qu'on obtient aussi en lisant le flux ; `main` a déjà un FIFO en service : écarté pour le FIFO.
6. **tmux** (comme `guildery-responder`) : pas de flux structuré, pas d'accusés.
7. **Un verbe par cas** (`start`, `resume`, `tell`, `relieve`, `cool`) : les appelants choisiraient la mécanique ; `cool` est un
   mot-clé d'`interrupt`, l'urgence un mot-clé de `send`.
8. **Fusionner `urgency` et `awaited`** : un relais de réponses (attendu, qui ne doit rien couper) devrait mentir sur l'un des deux.
9. **L'état de session dans le dernier enregistrement de run** ; **un état rejoué depuis le journal** : plusieurs écrivains, lent
   à chaque garde ; le fichier est la vérité, l'événement la trace.
10. **Un port `IdentityStore`, un port d'hôte** : un seul adaptateur réel chacun (seams hypothétiques).
11. **La durée de vie dans `model-policy.json`** : validation stricte, page Rôles et modèles, autre question.
12. **À la fermeture, jeter ou livrer les messages** : § 4.6.
13. **Une relève proactive** : elle paierait un débrief pour une session qui ne servira peut-être plus.
14. **Rouvrir une session fermée** : la fermeture deviendrait contournable (décision 9).
15. **Le ramassage confié aux superviseurs seuls** : ils sont suspendus sous PAUSE et NO_IMPROVE et plafonnés en budget ; le
    plancher mécanique est la garantie, eux le jugement (§ 10.1).
16. **Écrire `later` dans le processus** (V3 : doublé par les `next`) ; **`cancel_queued`** (V4 : n'existe pas) ; **compter sur
    `origin:{kind:"human"}`** (V2 : sans effet observé).
17. **L'auto-fermeture par un marqueur dans le résultat** (« CLOSE: … » lu par l'hôte) : un texte du modèle deviendrait un geste,
    sans raison validée ni refus possible ; une commande a des codes de sortie et passe par les mêmes gardes.

## 22. Risques résiduels

| Risque | Parade |
|---|---|
| La jonction de la tranche 1 avec `main` (`card-rebase`, résident de `main`, permissions) | R0 pas 0 : C13, C14, I27 ; « les deux comportements restent » |
| Deux mécanismes résidents pendant R1-T3 (`feed` du maître de tâches, l'hôte `split`) | un seul code d'hôte, deux modes ; H14 ; T3 supprime `feed` |
| Un message lu « trop tôt » au milieu d'une étape d'un agent | voulu (décision 2) ; `later` existe pour qui veut attendre ; R2 mesure |
| Un outil lent retarde un `next` (V1b non mesuré) | seul `now` coupe ; la console le dit (T2, après V1b) |
| Le coût des runs coupés en pleine génération est invisible (V8) | `cost_unreported`, compté ; coupures rares (le Directeur seul) |
| La mémoire réelle d'un processus avec outils (V11) | `RESIDENT_MAX=4`, éviction, `idle_minutes` courtes ; V11 mesuré pendant R0 |
| Un processus inactif des heures (V7 non fait) | aucune `idle_minutes` au-delà de 60 sans V7 ; `max_hours` borne le maître de tâches (8 h, en service sur `main`) |
| La compaction automatique (V9 non fait) | les seuils de relève passent avant ; un run compacté est marqué et la relève devient due |
| Une tâche d'arrière-plan qui vit d'un run à l'autre (V12 non fait) | voulu ; ramassée à la fin du processus, donc au plus `idle_minutes` après le dernier run |
| Un message relivré après une panne traité deux fois (V5) | la mention « reçu avant une panne, sans réponse » ; l'agent relit son journal |
| Deux processus sur une session (V10) | la garde de R1 (RI20, H12) ; `tend` |
| Un superviseur qui ferme à tort | les gardes du § 10.5 ; `close` en `SUP_BM_ACTS=on` seulement ; jamais une carte vivante, une permanente, une conversation |
| Une session `idle-open` jamais fermée (l'agent oublie, personne ne juge) | un fichier, aucun coût ; `close.idle_days` (`lifetime`) |
| Une faute dans `operating/session-life.json` | le fichier refusé en entier, la règle par défaut (fresh, non résident : la parité), une ligne de `tick.log` |
| Un fichier de session illisible | on échoue fermé (refus 3) et une ligne de `tick.log` |
| `memory/log/identities/closed/` qui grossit | les vivantes à part ; à 5 000 fichiers, un rangement par mois (tranche ultérieure) |
| Le format non documenté du contrôle `interrupt` et de `command_lifecycle` change avec une version de Claude Code | P1 rejoué à chaque montée de version de `claude` ; l'hôte retombe sur SIGTERM s'il ne reçoit pas la réponse de contrôle |
| Le maître de tâches résident de `main` et la décision 11 | § 23, point 1 |

## 23. Ce qui reste au Directeur

1. **La décision 11 et le résident de `main`.** Le 2026-11-06, `main` a mis en service un maître de tâches résident (`SUP_RESIDENT=on`,
   une session gardée jusqu'à 8 h ou la fin du jour, puis une neuve avec le mémo). Ce document lit votre « `tm-*` en parité (session
   neuve) » comme : **la tranche 3 garde exactement ce comportement** (aucune reprise `--resume` d'une session finie ; une
   génération dure tant que le processus vit), puis, après une semaine de mesure, la reprise avec relève (120 k jetons, 12 h,
   20 runs, le mémo comme note). Si « parité » voulait dire « une session neuve à chaque réveil, sans résidence », c'est
   `SUP_RESIDENT=off` : une ligne, votre choix. Recommandation : garder la lecture de ce document.
2. **Les sondes avec un outil réel**, que seul votre accord permet (Bash pour l'agent sondé, en session surveillée, sur un dossier
   jetable, jamais `bypassPermissions`) : V1b (un outil lent) avant la tranche 2, V12 (tâche d'arrière-plan) avant R2, et, si vous
   le souhaitez, l'auto-fermeture réelle (§ 15.3). Sans elles, la conception tient : leurs hypothèses sont marquées et prudentes.

Rien d'autre n'attend une décision : les valeurs marquées « défaut modifiable » (§ 0) sont des lignes de configuration que vous
pouvez changer à tout moment.

## 24. Glossaire

Le vocabulaire retenu. Dans l'interface et la console : **session**, **run**, **message** ; « tour » n'y apparaît plus. Le code
garde ses noms là où ils existent déjà : `Identity`/`Identities` (la session), `Converse.turn` (le run d'une conversation),
`num_turns` (un champ de `claude`), `session#turn` (le compteur du maître de tâches de `main`, remplacé par l'id du run à la
tranche 3).

| Terme | Code | Définition |
|---|---|---|
| **session** | `Identity`, son nom | ce que la Guildery appelle par son nom (`<rôle>[@<fil>]`) et qui a une continuité ; `open`, `closing`, `closed` ; jamais rouverte |
| **rôle** | `role` | la partie du nom avant `@` : ce que lisent la politique de modèle, les gardes, le pool |
| **fil** | `thread` | la conversation du Directeur à laquelle une session répond |
| **charte** | `Charter` | ce qu'une session est : champs figés au premier message, champs évolutifs |
| **génération** | `generation`, `session` (uuid Claude) | une session Claude (une transcription) au service d'une session ; une relève en ouvre une nouvelle |
| **run** | `runtime/sessions/<run>.json` | une exécution : des messages lus, un résultat, un coût, une fin |
| **run porté** | `carried` | un run que le processus ouvre de lui-même pour des messages `next` arrivés trop tard pour le run en cours |
| **run coupé** | `cut_by` | un run arrêté par un message `now` ; son travail continue dans le run suivant |
| **message** | `Message` | un texte adressé à une session par un expéditeur (`director`, `engine`, `taskmaster`, `boardmaster`) |
| **en file**, **en main**, **lu** | `runtime/tell/<s>/`, `inflight/`, `sent/` | gardé par la Guildery ; écrit dans le processus et accusé ; lu par un run arrivé à son résultat |
| **attendu** | `awaited` | quelqu'un attend la réponse : le run qui part pour ce message lève l'allure et la file des chantiers |
| **urgence** | `urgency` | quand un run qui travaille lit le message : `next` (après ses appels d'outils en cours), `now` (le run est coupé), `later` (à sa fin) |
| **accusé** | `receipt` | ce que le processus a dit d'un message (`queued`, `started`) ; « » : en file |
| **retenu** | `held` | accepté, mais aucun run ne le lira tant qu'une garde refuse |
| **continuité** | `continuity` | ce que devient la génération au démarrage à froid : `resume`, `fresh`, `ephemeral` |
| **résidence** | `resident` | le processus reste ouvert entre les runs d'une génération (`idle_minutes`, `max_hours`) |
| **processus** | `Process` | le `claude` résident d'une session ; **chaud** tant qu'il vit, **froid** sinon ; un cache, jamais la vérité |
| **hôte** | `agent_host`, `runtime/hosts/<h>.json` | le processus détaché qui tient le processus `claude` : FIFO, flux, découpe en runs, minuteries |
| **refroidir** | `interrupt(cool=True)`, `supervise cool` | arrêter le processus ; la session reste ouverte |
| **interrompre** | `interrupt` | arrêter le run en cours sans fermer la session ; elle attend un nouveau message |
| **fermer** | `close` | déclarer la session finie, avec une raison (`delivered`, `abandoned`, `retired`, `lifetime`, `director`, `subject-gone`, `superseded`, `finished`) ; terminal |
| **vidange** | `drain`, `closing` | une fermeture qui laisse lire ce qui était accepté avant de clore |
| **auto-fermeture** | `session close` depuis la session | l'agent ferme sa propre session, toujours en vidange |
| **relève**, **débrief** | `relieve`, `handoff: "debrief"` | ouvrir la génération suivante d'une session `resume` qui dépasse sa règle ; le dernier run de l'ancienne qui écrit la note |
| **entretenir** | `tend` | la passe idempotente : finir les vidanges, livrer les files, fermer par la règle, le plancher de ramassage |
| **ramasser** | `reap` | tuer ce qu'un processus a laissé tourner, à sa fin |
| **plancher** | les étages 1-3 du § 10.1 | le ramassage mécanique, sans session LLM, sous tous les drapeaux |
| **classe de session** | `session_gc.CLASSES` | ce qui ne va pas dans une session ou un hôte (`closed-alive`, `host-unowned`, `process-orphan`, `host-dead`, `warm-overdue`, `over-max`, `closing-stuck`, `idle-open`) |
| **repli** | `fallback` | une session servie par un processus par run après trois morts de son processus en dix minutes |
| **adoption** | `adopted` | une session sans fichier mais avec des runs, lue comme ouverte, écrite à la première écriture |
| **permanente** | `permanent` | une session qu'aucune règle ni aucun superviseur ne ferme (`governor`, `committee`, `compact-*`, `boardmaster`) |
