# Le module de session de la Guildery (conception, 2026-11-06)

Lecteur : le Directeur, puis l'agent qui implémentera la première tranche (test d'abord) et les suivantes. Statut : **conception**,
aucune ligne de code de production n'est écrite. Base lue : la branche `claude/cool-cori-3z5z0z` à `2c0cb52` (le checkout vivant ;
`service/sessions.py` y fait 941 lignes), avec `operating/architecture.md` (§ 2 à 3.3, § 7), `operating/runtime.md` et `AGENTS.md`.
Vocabulaire de conception : celui du skill `codebase-design` (module, interface, profondeur, seam, adaptateur, levier, localité).

Le document tranche tout ce qui est à la portée d'un agent ; les décisions qui reviennent au Directeur sont à la fin (§ 18),
avec une recommandation. L'agent qui implémente la tranche 1 suit le § 15 sans rien demander.

**Addendum du 2026-11-06 : le processus résident (§ 17).** Le Directeur préfère un processus `claude` qui reste ouvert pour une
identité active, à qui les messages arrivent pendant qu'il travaille, plutôt qu'« un processus `claude -p` par run, le message en
file jusqu'à la fin du run ». La règle « un processus par tour » qui l'écartait (§ 13, alt. 3) venait d'un brief, pas du Directeur ;
le § 17 la reprend sur ses mérites, avec des sondes réelles (sans outils) et la liste de ce qui reste à vérifier. Les §§ 0, 1, 3, 5,
6, 13, 14 et 16 sont mis à jour là où ça change ; ce qui y est marqué **(§ 17)** vient de l'addendum. La tranche 1 (PR #64) reste
valable telle quelle : ses appelants ne changent pas (§ 17.9).

## 0. En bref

- **Une identité durable par rôle ; un tour est un run.** Le module public `service/identities.py` (classe `Identities`)
  parle d'*identités* (`card-2026-11-04-d18`, `tm-self-3`, `boardmaster`, `governor@proposal-2026-11-04-d18`) ; chaque tour d'une
  identité est un run (un enregistrement `runtime/sessions/<run>.json`), neuf ou en reprise, décidé dedans. Les appelants ne
  connaissent plus ni `--resume`, ni `--session-id`, ni `runtime/tell/`, ni les verrous, ni le runner, ni le processus.
- **(§ 17) Un processus résident par identité ouverte et active**, pour les rôles que la table marque `resident` : un `claude -p`
  en flux d'entrée (`--input-format stream-json`), tenu par un **hôte** détaché (`repository/agent_host.py`, un par identité, comme
  le superviseur de run d'aujourd'hui), qui reçoit les messages par une socket Unix et les écrit dans le tour en cours ; il s'arrête
  seul après `idle_minutes` d'inactivité et repart par `--resume` au message suivant. Le processus est un **cache chaud**, jamais la
  source de vérité : l'identité (fichier), la transcription (session Claude) et la file (`runtime/tell/`) le sont. Un tour reste un
  enregistrement de run : les lecteurs (console, passerelle, `Ledger`) ne changent pas. Les autres rôles gardent un processus par
  tour ; les deux modes partagent la même session Claude (vérifié, § 17.1), le retour arrière est donc une ligne de la table.
- **Six verbes** : `send`, `read`, `list`, `interrupt`, `close`, `tend` (le plafond est 7 ; une place reste libre et doit le rester).
  **(§ 17)** `send` gagne un mot-clé `urgency` (`"next"` par défaut, `"now"`, `"later"`) : *quand* le message est lu par un tour qui
  travaille ; `awaited` reste (*qui* attend : l'allure et la file levées). Aucun verbe de plus, ni ici ni sur le port.
  Ce qui varie d'un rôle à l'autre est une **donnée** (la `Charter` d'une identité, la table `operating/session-life.json`), jamais
  un verbe de plus.
- **Fermer** est un état durable (`memory/log/identities/closed/<nom>.json`, raison, auteur) : plus aucune reprise ni réveil,
  le run en cours arrêté et ce qu'il a laissé tourner ramassé, les messages non remis **rendus à l'appelant** (et archivés), jamais
  perdus ni livrés en douce. Variante `drain=True` : l'identité refuse tout nouveau message, finit ce qu'elle a accepté, puis se ferme.
- **Relève** : quand une génération (une session Claude) dépasse sa règle (contexte, âge, inactivité, tours, coût), le tour suivant
  ouvre une session Claude neuve qui hérite d'une continuité propre (mémo, dernier résultat, messages en attente), éventuellement
  après un tour de « débrief ». Paresseuse : elle n'arrive qu'au tour suivant, jamais pendant qu'une identité dort.
- **Étrangleur** : dans les premières tranches, `Identities` est une façade au-dessus de `Sessions`, qui reste le moteur des runs ;
  `Sessions` gagne seulement une **garde** (une identité fermée n'est ni reprise ni réveillée, même par les anciens chemins). À la
  dernière tranche, `Sessions` devient le privé `_runs.py` et sort de `VERB_EXCEPTIONS`.
- **Première tranche** : les cartes orchestrées (`card-<id>`) : démarrage, relais des réponses, relance et livraison par le
  module, **fermeture** à l'atterrissage (`delivered`) et à la fermeture de la carte (`abandoned`).

## 1. Vocabulaire

| Terme (français) | Identifiant | Définition |
|---|---|---|
| **identité** (la « session » au sens du Directeur) | `Identity`, son **nom** | ce que la Guildery appelle par son nom et qui a une continuité : un rôle, et pour un tour de conversation son fil. Nom = `<rôle>` ou `<rôle>@<fil>`. Elle naît au premier `send` avec une charte, vit (`open`), peut se fermer (`closing` puis `closed`), jamais ne renaît. |
| **rôle** | `role` | la partie du nom avant `@` : ce que lisent la politique de modèle (`model-policy.json`), les gardes (`limits`), le pool, `is_worker`. Inchangé. |
| **fil** | `thread` | la conversation du Directeur à laquelle un tour répond (`proposal-<id>`, `gov-<dept>`, `scope-<v>`…). Seuls les tours de conversation en ont un. |
| **charte** | `Charter` | ce qu'une identité est, déclaré par l'appelant au premier `send` : dossier, portée, département, contexte, où elle tourne, qui peut lui écrire (champs **figés**), modèle, effort, outils, plafonds (champs **évolutifs**). |
| **run** | l'enregistrement `runtime/sessions/<run>.json` (`sessions.Session` aujourd'hui) | un tour : une invite (un ou plusieurs messages), un résultat, un coût, une fin (`done`, `failed`, `stopped`, `lost`). Hors résidence, un run est aussi un processus `claude -p` ; **(§ 17)** chez un rôle résident, plusieurs runs se suivent dans un même processus. |
| **tour** | n/a | ce qu'un run est vu depuis l'identité : un ou plusieurs messages livrés, une réponse (un `result` du flux). Un tour = un run, dans les deux modes. |
| **processus** (résident) | `process`, l'id de l'hôte | **(§ 17)** un `claude -p --input-format stream-json` qui reste ouvert entre les tours d'une identité, tenu par son hôte ; **chaud** tant qu'il vit, **froid** sinon (l'identité n'a que sa transcription). Il n'est jamais la vérité : sa perte coûte au plus le tour en cours. |
| **hôte** | `agent_host`, `runtime/hosts/<h>.json` | **(§ 17)** le petit processus détaché (`setsid`) qui possède les tuyaux d'un processus résident : il écrit les messages reçus par sa socket, découpe le flux en tours, appelle `_finish` à chaque fin de tour et à la fin du processus, s'arrête après `idle_minutes`. |
| **urgence** | `urgency` | **(§ 17)** quand un tour qui travaille lit le message : `next` (après les appels d'outils en cours, sans rien perdre), `now` (le tour est coupé, le message ouvre le suivant), `later` (à la fin du tour). Sans tour en cours, les trois démarrent un tour. |
| **accusé** | `receipt` | **(§ 17)** ce que le processus dit d'un message écrit dans son entrée (`command_lifecycle` : `queued`, `started`, `completed`, par l'uuid du message) ; « » : le message attend dans la file de la Guildery. |
| **tour porté** | `carried` | **(§ 17)** un tour que le processus ouvre de lui-même pour un message `next` arrivé trop tard pour le tour en cours (aucun appel d'outil restant) : enregistré comme un run, sans repasser les gardes de démarrage (§ 17.4). |
| **génération** | `generation` (n), `session` (uuid Claude) | la durée de vie d'une identité sur une même session Claude (une transcription). Une reprise reste dans la génération ; une relève en ouvre une nouvelle. |
| **continuité** | `continuity` | comment une identité enchaîne ses tours : `resume` (même session Claude tant que la règle le permet), `fresh` (chaque tour est une génération neuve ; la continuité vit hors de la transcription : mémo, journal, boîte), `ephemeral` (un tour sans persistance Claude, `--no-session-persistence`). |
| **relève** | `relieve` | ouvrir la génération suivante d'une identité `resume` dont la génération courante dépasse sa règle ; la nouvelle reçoit une **note de relève** (mémo déclaré, dernier résultat, messages en attente). |
| **débrief** | `handoff: "debrief"` | un dernier tour sur l'ancienne génération, avant la relève : « écris ta note de relève dans <mémo> ». |
| **message** | `Message` | un texte adressé à une identité par un **expéditeur** (`director`, `engine`, `taskmaster`, `boardmaster` : les `TELL_SENDERS` actuels), qui sera livré dans un tour ; « attendu » (`awaited`) quand quelqu'un attend la réponse : son tour passe l'allure et la file des chantiers (jamais PAUSE, l'arrêt dur, un quota inconnu, NO_BUILD/NO_IMPROVE). |
| **livrer** | `deliver` | faire le tour qui porte les messages accumulés (tous à la fois, en un run, comme `_deliver_locked` aujourd'hui). |
| **retenu** | `held` | un message accepté dont le tour ne peut pas partir maintenant (une garde refuse) : il reste en file, `tend` réessaie. |
| **interrompre** | `interrupt` | arrêter le run en cours sans fermer l'identité ; elle attend un nouveau message (`tend` ne la réveille pas). |
| **fermer** | `close` | déclarer l'identité finie, avec une **raison** (`delivered`, `abandoned`, `retired`, `lifetime`, `director`, `subject-gone`, `superseded`) : état terminal. |
| **ramasser** | `reap` | tuer ce qu'un run a laissé tourner (processus portant `GUILDERY_SESSION_ID=<run>` dans le cgroup de son superviseur), comme `Control.reap` aujourd'hui. |
| **entretenir** | `tend` | la passe idempotente : finir les fermetures en `closing`, livrer ce qui attend, fermer ce que la règle dit fini, arrêter un run égaré d'une identité fermée. |
| **adoption** | `adopted` | une identité dont le fichier n'existe pas encore mais dont des runs existent (les enregistrements d'avant le module) : lue comme ouverte depuis ses runs, écrite à la première écriture. |

À éviter : « session » seule dans le code nouveau (elle désigne tantôt un run, tantôt une session Claude) ; « spawn », « resume »,
« tell » dans l'interface (ce sont des mécanismes cachés).

## 2. Ce qui existe et ce qui manque

Constats vérifiés dans le code (seuls ceux dont la conception dépend) :

- **Un enregistrement = un run.** `Sessions.open` écrit `runtime/sessions/<run>.json` ; une reprise est un nouvel enregistrement
  (`resumed_from`) sur la même session Claude (`session`). Rien ne nomme durablement « l'orchestrateur de la carte X » : chaque
  appelant le retrouve à sa façon (`_tick_cards._runs` par `role`, `_tick_land._orchestrated`, `supervision.scan`, `supervise_verbs._stop`).
- **Reprendre ou repartir est décidé par chaque appelant** : `converse._previous` + `_converse.why_not_resumed` (150 k tokens,
  600 kB, 5 h), `_tick_cards` (`open(resume=last.id)` pour une relance), `bin/release-watch` (`--resume prev`), `supervision.wake`
  (« never a resume »), le governor via `spawn build-<pr> --resume`.
- **Les messages sont rangés par session Claude** (`runtime/tell/<session>/`) ; livrés à la fin d'un run (`Followups.ended` →
  `_deliver`) ou par `Control.deliver` (le tick). Une relève (nouvelle session Claude) les laisserait derrière elle.
- **Rien ne ferme.** Une carte livrée garde son orchestrateur réveillable : une réponse tardive du Directeur, une note d'un
  superviseur ou un `bin/guildery tell` relancent un run payant ; `_tick_cards` continue de la parcourir à chaque passe. Un maître
  de tâches retiré n'a pas d'état « fermé », seulement un registre de garde (`custody`) qui ne le réveille plus.
- **Les gardes** (`limits.allow`, `ROLE_OFF` du template et du board, `RELEASE_OFF`, pool `improve-*`/`card-*`, écart et file des
  chantiers, `supervisor_caller`) sont déjà au même endroit, dans `Sessions.open` et `Sessions.tell` : c'est la partie saine, gardée.
- `Sessions` a 9 verbes publics (au-dessus du plafond, inscrit dans `VERB_EXCEPTIONS`) plus `control` (13 verbes) ; `AgentRunner` et
  `ClaudeCli` sont à 8 (cliquet) : **aucun verbe de port nouveau** n'est permis, seulement des champs de `Launch`.

Test de suppression appliqué au futur module : si on supprimait `Identities`, la décision « reprendre ou neuf », la relève, la
fermeture, la file des messages et l'adoption des anciens runs réapparaîtraient dans les 20 familles d'appelants (§ 12) : il gagne sa
place. Un `Identities` qui ne ferait que relayer `Sessions.open` échouerait ce test ; c'est pourquoi la tranche 1 lui donne déjà la
fermeture et la file d'avant le premier run.

## 3. Modèle d'états

L'état **durable** d'une identité est l'un de trois : `open`, `closing`, `closed` (fichier d'identité). Son **activité** est
dérivée, jamais stockée : on la lit des runs et des files (pas deux vérités).

```
                          send(charte)                       fin du run, rien en attente
   (absente) ─────────────────────────────▶ OPEN ◀────────────────────────────────────────┐
       │                                     │                                             │
       │ runs anciens, pas de fichier         │ activité dérivée :                          │
       └──── adoption (lecture) ─────────────▶│   none ──send──▶ running ──fin──▶ idle ─────┤
                                              │   idle ──send──▶ running (reprise, même     │
                                              │                  génération, ou relève :    │
                                              │                  génération n+1)            │
                                              │   running ──send──▶ (message en file) ──────┘
                                              │   held : messages en file, une garde refuse ; tend réessaie
                                              │   interrupted : dernier run arrêté par geste ; seul un send le réveille
                                              │
                    close(drain=True) avec    │  close(drain=False)          close(drain=True), inactive et rien en file
                    run en cours ou file      │  (arrête le run, rend les    │
                    ┌─────────────────────────┤   messages)                  │
                    ▼                         ▼                              ▼
                 CLOSING ── tend : livre ce qui était accepté, puis ──▶ CLOSED (terminal : jamais repris ni réveillé)
                    │       quand plus de run ni de file                    ▲
                    └── close(drain=False) ─────────────────────────────────┘
```

| De \ à | `open` | `closing` | `closed` |
|---|---|---|---|
| (absente) | `send` avec charte ; adoption | n/a | n/a |
| `open` | `send`, `interrupt`, `tend` | `close(drain=True)` avec run ou file | `close(drain=False)` ; `close(drain=True)` si inactive ; `tend` quand la règle dit fini (`lifetime`) |
| `closing` | jamais | `tend` tant qu'un run ou un message accepté reste | `tend` (plus rien) ; `close(drain=False)` |
| `closed` | **jamais** | jamais | `close` (idempotent, rien ne change) |

Activité (dans `View.activity`) : `none` (aucun run), `running`, `idle`, `held` (messages en file, aucun run), `interrupted`
(dernier run `stopped`, tranche 2 ; en tranche 1 un run `stopped` compte comme `idle`, parité avec `Control.deliver`).

**(§ 17) La chaleur, un axe à part.** Chez un rôle résident, `View.warm` dit si un processus vit (lu dans `runtime/hosts/<h>.json`
et la vie de son pid, jamais stocké dans le fichier d'identité). Elle ne change ni l'état durable ni l'activité : `idle` chaud et
`idle` froid se traitent pareil par l'appelant, seul le chemin de livraison diffère (écrire dans le processus, ou en lancer un par
`--resume`). Transitions de la chaleur : froid → chaud au premier tour qui part ; chaud → froid par l'inactivité (`idle_minutes`,
l'hôte s'arrête seul, `tend` le rattrape), la fermeture, la relève, le plafond de processus, une panne. Pendant `running`, un
`send` n'attend plus la fin du run : il est écrit dans le tour (`next`, `now`) ; seul `later` attend la fin, dans la file.

## 4. L'interface publique

Module `src/guildery/service/identities.py`. Types d'interface (gelés, `@dataclass(frozen=True)`) ; `Charter` et les règles pures
vivent dans `domain/session_life.py` et sont ré-exportés.

```python
# domain/session_life.py (pur), ré-exporté par service/identities.py
SENDERS = ("director", "engine", "taskmaster", "boardmaster")          # = sessions.TELL_SENDERS (qui l'importera d'ici)
REASONS = ("delivered", "abandoned", "retired", "lifetime", "director", "subject-gone", "superseded")

@dataclass(frozen=True)
class Charter:
    # figés : fixés au premier send ; une valeur différente plus tard est une erreur 2
    cwd: str = ""                           # "" : le home
    items: tuple[str, ...] = ()             # portée : pr-<n>, issue-<n>, proposal-<id>, ask-<key>, release-<v>
    release: str = ""
    dept: str = ""
    context: str = ""                       # le board ($INSTANCE_DIR/contexts/<id>.json)
    where: str = "local"                    # "local" | "cloud"
    senders: tuple[str, ...] = SENDERS      # qui peut lui écrire ; un tour de conversation : ("engine",)
    memo: str = ""                          # le fichier de continuité qu'une relève transmet ("" : celui de la règle)
    # évolutifs : la dernière valeur donnée vaut pour les runs suivants
    model: str = ""                         # scout | default | slow ; "" : la politique
    effort: str = ""
    tools: str | None = None
    run_budget_usd: float | None = None     # le plafond d'un run (--max-budget-usd)
    alert_usd: float | None = None
    total_usd: float | None = None          # le plafond de l'identité, tous runs (tranche 2 : remplace CARD_BUDGET_USD + grants)

# service/identities.py
@dataclass(frozen=True)
class Message:
    sender: str
    at: str                                 # ISO Paris
    text: str
    awaited: bool

@dataclass(frozen=True)
class Sent:
    outcome: str        # started | resumed | relieved | queued | held
    name: str
    run: str = ""       # le run démarré ou repris, quand il y en a un
    generation: int = 0
    duplicate: bool = False   # la clé était déjà connue : aucun message ajouté (la livraison a quand même été tentée)
    cause: str = ""     # held : la cause de la garde (PAUSE, POOL, NO_IMPROVE, five-hour, SPENT, QUEUED…)
    reason: str = ""    # held : la phrase de la garde

@dataclass(frozen=True)
class Closure:
    at: str
    by: str             # tick | director | <nom d'identité> | governor…
    reason: str         # un de REASONS
    note: str = ""

@dataclass(frozen=True)
class Closed:
    name: str
    state: str          # closing | closed
    closure: Closure
    unsent: tuple[Message, ...] = ()   # rendus à l'appelant (et archivés) ; vide pour un drain
    stopped: str = ""   # le run arrêté par cette fermeture
    already: bool = False              # l'identité était déjà fermée : rien n'a changé

@dataclass(frozen=True)
class View:
    name: str
    role: str
    thread: str
    state: str          # open | closing | closed
    activity: str       # none | running | idle | held | interrupted
    charter: Charter
    closure: Closure | None
    generation: int     # nombre de sessions Claude distinctes de ses runs
    session: str        # la session Claude courante ("" : aucune)
    last: "Session | None"   # le dernier run (sessions.Session, le type actuel)
    runs: int
    cost_usd: float     # somme des cost_usd des runs finis
    pending: int        # messages acceptés, pas encore livrés
    result: str         # le résultat du dernier run fini
    adopted: bool = False
    steps: tuple = ()   # read(steps=n) : les n derniers pas du dernier run

@dataclass(frozen=True)
class Change:
    name: str
    what: str           # started | delivered | relieved | held | closed | stopped
    run: str = ""
    cause: str = ""
    reason: str = ""    # held : la phrase de la garde (ajout de la tranche 1 : le tick la dit dans le journal de la carte)

class Identities:
    def __init__(self, sessions: Sessions, store: StateStore, settings: Settings, *, home: Path | str,
                 clock: Callable[[], datetime], rules: session_life.Rules | None = None,
                 environ: Mapping[str, str] | None = None) -> None: ...
    # environ (ajout de la tranche 1) : l'environnement de l'appelant, que 4.1 (un superviseur qui parle comme le Directeur) et
    # 4.5.3 (fermé depuis un de ses runs) lisent ; Sessions le reçoit déjà de la même façon
    @classmethod
    def for_tree(cls, code_root: Path | str, environ: Mapping[str, str] | None = None,
                 warn: Callable[[str], None] = lambda text: None, *, supervised: bool = True) -> "Identities": ...

    def send(self, name: str, text: str, *, sender: str = "engine", charter: Charter | None = None,
             awaited: bool = False, fresh: bool = False, key: str = "") -> Sent: ...
    def read(self, name: str, *, steps: int = 0, wait_s: float | None = None) -> View: ...
    def list(self, *, role: str = "", state: str = "", limit: int = 0) -> list[View]: ...
    def interrupt(self, name: str, *, by: str, reason: str = "") -> View: ...
    def close(self, name: str, reason: str, *, by: str, note: str = "", drain: bool = False) -> Closed: ...
    def tend(self, name: str = "") -> list[Change]: ...
```

Erreurs : `sessions.SessionError` (déjà attrapée partout), codes inchangés dans leur sens : **1** inconnue (aucun fichier, aucun run,
pas de charte), état illisible ; **2** invalide (nom, expéditeur, texte vide, raison inconnue, charte qui contredit un champ figé,
expéditeur absent de `charter.senders`) ; **3** refusée : cause `CLOSED` (identité `closing` ou `closed` : **rien n'est écrit**),
cause `supervisor` (un superviseur qui parle comme le Directeur). Plus de code 4 : un run en cours n'est plus une erreur, le message
attend. Les refus des gardes après acceptation ne lèvent pas : `Sent(outcome="held", cause=…)`.

### 4.1 `send(name, text, *, sender, charter, awaited, fresh, key) -> Sent`

Le seul geste qui fait travailler une identité : démarrer, reprendre, écrire à une session vivante ou non, relever, envoyer au cloud.

1. Valide `name` (`session_life.parse`), `sender` (dans `SENDERS` et dans `charter.senders`), `text` non vide. Un `sender="director"`
   venant d'une session de superviseur (`switches.supervisor_caller`) : 3 `supervisor`, comme `Sessions.tell` aujourd'hui.
2. Prend le verrou de l'identité (`runtime/identities/<nom>.lock`).
3. Lit l'identité : fichier, sinon adoption (runs de même rôle et même fil), sinon création depuis `charter` ; ni fichier, ni run, ni
   charte : 1. `closing`/`closed` : 3 `CLOSED` (la raison et la date dans le texte) ; le message n'est pas écrit : l'appelant le garde.
4. Une `charter` donnée à une identité existante : un champ figé différent → 2 (`charte de <nom> : cwd diffère (…)`) ; les champs
   évolutifs sont enregistrés et valent pour les runs suivants.
5. `key` : déjà vue (les 64 dernières, dans le fichier) → aucun message ajouté, `duplicate=True`, on passe à la livraison (6).
   Sinon le message est **accepté** : écrit dans la file (avant tout run : `runtime/identities/<nom>.inbox/` ; ensuite celle de sa
   session Claude, `runtime/tell/<session>/`, par `Sessions.tell(..., hold=True, awaited=…)`), `awaited` dans son en-tête.
6. Tente la livraison (`session_life.next_move`) : aucun run → **started** ; un run en cours → **queued** (livré à sa fin, par le
   superviseur du run, comme aujourd'hui) ; inactive → **resumed** (même génération), ou **relieved** (la règle dit relève, ou
   `fresh=True`, ou continuité `fresh`) ; une garde refuse → **held** (le message reste, `tend` réessaie). Le tour passe l'allure et
   la file si un message du lot est `awaited`.
7. Cloud (`charter.where == "cloud"`) : la première fois un builder dans le cloud, ensuite `cloud_send` direct (pas de file).

Idempotence : `send` ajoute un message par appel ; `key` le rend idempotent (le tick l'utilise pour qu'un plantage entre `send` et son
curseur ne double pas un relais). Concurrence : sérialisé par identité ; deux identités ne se bloquent pas.

`fresh=True` : ce tour ouvre une génération neuve quelle que soit la règle (une conversation supprimée et reprise, un `spawn` du CLI
sans `--resume` pendant la coexistence).

### 4.2 `read(name, *, steps, wait_s) -> View`

Lecture pure : rien n'est écrit (une identité adoptée n'est pas écrite ; un run fini non réglé est lu tel qu'il est, `settle=False`).
`name` peut être l'id (ou un préfixe unique) d'un de ses runs : la console a des ids de run. `steps > 0` : les derniers pas du dernier
run (`Sessions.output`). `wait_s` : attend que l'activité ne soit plus `running` (au plus `wait_s` secondes, par `Sessions.wait`, qui
règle le run attendu : seule exception à « rien n'est écrit », comme aujourd'hui). 1 si inconnue.

### 4.3 `list(*, role, state, limit) -> list[View]`

Les identités (fichiers ouverts et fermés, plus les adoptées), les plus récemment actives d'abord ; `role` : préfixe de rôle
(`card-`, `tm-`) ; `state` : `open`, `closing`, `closed`. Lecture pure. `state="open"` ne lit pas `closed/` (coût borné).

### 4.4 `interrupt(name, *, by, reason) -> View` (tranche 2)

Arrête le run en cours (`Sessions.stop` : SIGTERM au groupe, le superviseur ramasse) ; l'identité reste `open`, activité
`interrupted` : `tend` ne la réveille pas, ses messages en file restent ; le prochain `send` la reprend avec eux. Sans run en cours :
rien, la vue. Remplace `Sessions.stop` pour la console, `supervise stop` et `_tick_supervise.hung`.

### 4.5 `close(name, reason, *, by, note, drain) -> Closed`

1. Verrou de l'identité. Déjà `closed` → `Closed(already=True)` avec la fermeture d'origine (la raison n'est pas réécrite).
   Inconnue (ni fichier ni run) → 1. `reason` hors `REASONS` → 2.
2. `drain=True` et (un run en cours ou des messages en file) → état `closing` : tout nouveau `send` est refusé (3 `CLOSED`), ce qui
   était accepté est livré, puis `tend` ferme. Sinon (`drain=False`, ou rien à finir) → `closed` tout de suite :
   - le run en cours est arrêté (`Sessions.stop`) ; son superviseur ramasse ce qu'il a laissé tourner (`Control.finish` →
     `Control.reap`) et libère sa place de pool ;
   - les messages en file (la boîte d'avant le premier run et `runtime/tell/<s>/*.md` de chacune de ses sessions Claude, hors `sent/`)
     sont déplacés vers `memory/log/identities/closed/<nom>.unsent/` et **rendus** dans `Closed.unsent` ;
   - les départs en attente de `runtime/spawn-queue/` qui la nomment sont retirés (tranche 6) ;
   - le fichier passe dans `closed/` ; un événement `session.closed` `{name, reason, by, note, runs, cost_usd, unsent, stopped}`.
3. Fermé depuis un run de cette identité même (le `GUILDERY_SESSION_ID` de l'appelant est un de ses runs) : toujours `drain` (une
   identité qui se ferme ne se tue pas en plein tour).

Pourquoi **rendre** les messages non remis plutôt que les jeter ou les livrer : les jeter perd la parole du Directeur ; les livrer
dans un dernier tour rouvre ce que la fermeture devait clore (et paie un run) ; seul l'appelant sait où ils doivent aller (le tick
les escalade au governor ou au Board Master, la console les montre au Directeur, un superviseur les note). L'archive sur disque et
l'événement font qu'aucun ne disparaît si l'appelant les ignore.

### 4.6 `tend(name="") -> list[Change]`

La passe idempotente, appelée par le tick (toutes les identités ouvertes ou `closing`) et, à partir de la tranche 3, à la fin de
chaque run (le superviseur, pour l'identité du run). Pour chaque identité, une décision de `session_life.next_move` :

- `closed` avec un run en cours (une course avec un ancien chemin) → arrêté (`stopped`) ;
- `closing` sans run : messages acceptés → livrés (`delivered`) ; plus rien → `closed` ;
- `open`, inactive, non interrompue, messages en file → livrés (`delivered` ou `held`) ;
- `open` et la règle de durée de vie dit « fini » (inactivité, âge, nombre de tours) → `close(…, "lifetime")` (tranche 3).

Rien de nouveau ne se passe quand rien n'est dû : relancer `tend` est sans effet.

## 5. Ce qui est caché dedans

Chaque ligne est une décision qu'aucun appelant ne prend plus :

| Décision | Où elle vit | Avant (dispersé dans) |
|---|---|---|
| neuf ou reprise, et sur quelle session Claude | `session_life.next_move` + règle de rôle | `converse._previous`, `_tick_cards`, `bin/release-watch`, `supervision.wake`, le governor |
| relève (contexte, âge, inactivité, tours, coût) et sa note | `session_life.relieve_due`, `handoff` | `_converse.why_not_resumed` (conversations seulement) |
| file des messages, en-tête par expéditeur, livraison groupée | `Sessions.tell` / `_deliver_locked` (tranches 1-9), puis le module | `Sessions` |
| messages d'avant le premier run (un démarrage retenu) | la boîte `runtime/identities/<nom>.inbox/` | personne : un démarrage refusé était perdu, l'appelant recommençait |
| idempotence d'un relais | `key` | curseurs de chaque appelant (`told` de `_tick_cards`) |
| gardes (drapeaux, quota, ROLE_OFF, RELEASE_OFF, pool, écart, file) | inchangées, dans `Sessions.open` | idem |
| « quelqu'un attend » (allure et file levées) | `awaited`, par message | `--force` passé au hasard des appelants |
| arrêt, ramassage, place de pool | `close`, `interrupt` → `Sessions.stop` → superviseur | `Sessions.stop` appelé directement |
| messages non remis à la fermeture | `close` : rendus + archivés | n/a |
| plafond cumulé d'une identité | `charter.total_usd` (tranche 2) | `_tick_cards` (CARD_BUDGET_USD + grants) |
| cloud ou local | `charter.where` | `Sessions.open(cloud=…)`, `_cloud` |
| éphémère sans persistance, fourche d'une autre session | continuité `ephemeral`, `charter`… (tranche 9) | `repository/side_ask.py` |
| les anciens runs (avant le module) | adoption | n/a |
| fermeture respectée par les anciens chemins | garde de `Sessions` (§ 10) | n/a |
| **(§ 17)** un processus par tour ou un processus résident, et combien de temps il reste chaud | la règle de rôle (`resident.idle_minutes`), `RESIDENT` et `RESIDENT_MAX` de `guildery.conf` | n/a (tout est un processus par run) |
| **(§ 17)** écrire dans un tour qui travaille, ou attendre sa fin | `urgency` du `send` → `Launch.urgency` → l'hôte | `Followups.ended` → `_deliver` (toujours à la fin) |
| **(§ 17)** accusé, ordre, rien de perdu dans une panne | l'hôte (uuid par message, `inflight/`), `domain/resident.py` | n/a |
| **(§ 17)** le coût d'un tour quand le flux le donne cumulé | l'hôte écrit la base cumulée au début du tour ; `run_reading` soustrait | n/a |
| **(§ 17)** le plafond d'un tour dans un processus qui en fait plusieurs | l'hôte (interruption à `run_budget_usd`) ; `--max-budget-usd` du processus = le reste de `total_usd` | `--max-budget-usd` par run |
| **(§ 17)** ramasser ce qu'un processus a laissé tourner | l'hôte, à la fin du processus (pas du tour) | le superviseur, à la fin du run |

## 6. Ports, adaptateurs, disposition

Catégories de dépendances (skill `codebase-design`, DEEPENING) :

| Dépendance | Catégorie | Comment le module la reçoit | Adaptateurs |
|---|---|---|---|
| le lancement d'un agent (`claude -p`, cloud) | externe, déjà un port | `AgentRunner` via `Sessions` | `ClaudeCli` (réel), `agent_fake.FakeAgent` (faux) : un seam réel, deux adaptateurs |
| les runs (enregistrements, gardes, file, livraison) | en processus | `Sessions` passé au constructeur (l'étrangleur) | un seul, le vrai, sur `FakeAgent` en test |
| les fichiers d'état | local-substituable | `StateStore` sur un dossier temporaire en test | un seul (réel) |
| l'horloge | en processus | `clock` injectée ; le domaine reçoit le temps en paramètre | n/a |
| la table de durée de vie | en processus | `rules` (lue par `for_tree` dans `operating/session-life.json`, passée en test) | n/a |

**Aucun port nouveau.** Un `IdentityStore` avec un faux n'aurait qu'un adaptateur réel : un seam hypothétique (« one adapter means a
hypothetical seam ») ; `StateStore` sur un dossier temporaire suffit et teste le vrai format. Le port `AgentRunner` ne gagne **aucun
verbe** (cliquet à 8) : seulement deux champs de `Launch` à la tranche 9 (`persist: bool = True`, `fork: str = ""`) que `ClaudeCli`
traduit en `--no-session-persistence` et `--resume <fork> --fork-session`, et que `FakeAgent` enregistre.

**(§ 17) Le processus résident ne crée toujours aucun verbe de port.** `Launch` gagne `resident: bool = False`, `urgency: str =
"next"`, `idle_s: int = 0` ; `Ref` gagne `host: str = ""` (la socket de l'hôte, vide hors résidence). `start(launch)` avec
`resident` lance l'hôte (au lieu du superviseur `_supervise`) et son premier tour ; `send(session, launch)` écrit le message dans le
processus chaud de `session` s'il vit, sinon lance un hôte par `--resume` : c'est déjà ce que dit sa docstring (« a message to an
existing session ») ; `stop(ref)` d'un tour résident est une **interruption douce** (message de contrôle, § 17.1 S3 et § 17.4) qui passe au
SIGTERM du groupe de l'hôte après `INTERRUPT_GRACE_S` ; `events(ref)` lit le flux du tour (l'hôte découpe un fichier par tour) ;
`reap` est inchangé. Le seam a deux adaptateurs réels pour le même port (`ClaudeCli` par run, `ClaudeCli` résident) et un faux :
`FakeAgent` gagne un mode résident (§ 17.8). La logique de l'hôte (découper les tours, accusés, base de coût, plafond de tour,
inactivité) est une fonction pure de `domain/resident.py` (un état et un événement du flux → un état et des actions) ; l'hôte n'est
que la boucle d'E/S autour.

Disposition finale (tranche 10) :

```
api/cli/guildery.py ─▶ service/identities.py (Identities : 6 verbes)
                          ├─▶ service/_runs.py      (l'actuel Sessions, privé : lancer, régler, lister les runs, gardes)
                          ├─▶ service/_followups.py, _spawn_queue.py, _cloud.py   (inchangés, propriétaire : _runs)
                          ├─▶ domain/session_life.py (règles pures) ─ domain/limits.py, domain/role_settings.py
                          ├─▶ domain/resident.py     (§ 17 : la machine pure de l'hôte)
                          └─▶ repository/agent_runner.py (port) ─ ClaudeCli (par run | résident ─▶ agent_host.py) | FakeAgent
```

Pendant les tranches 1 à 9, `service/sessions.py` reste public (ses appelants actuels n'ont pas tous migré) ; `Identities` l'utilise
par ses seuls verbes publics (`open`, `tell`, `stop`, `output`, `list`, `wait`, `control.deliver`) : le test
`test_no_module_reads_a_private_attribute_of_another` l'impose.

## 7. Règles de domaine pures : `domain/session_life.py`

Ni E/S ni horloge : le temps (`now`, des instants ISO) et les documents sont des paramètres.

```python
IDENTITIES = "memory/log/identities"          # fichiers d'identité (relatif au home)
CLOSED = IDENTITIES + "/closed"
LOCKS = "runtime/identities"                  # verrous et boîtes d'avant le premier run
STATES = ("open", "closing", "closed")
CONTINUITIES = ("resume", "fresh", "ephemeral")
FROZEN = ("cwd", "items", "release", "dept", "context", "where", "senders", "memo")
EVOLVING = ("model", "effort", "tools", "run_budget_usd", "alert_usd", "total_usd")

def name_of(role: str, thread: str = "") -> str            # "card-x", "governor@gov-ops" ; "" si invalide
def parse(name: str) -> Name                               # Name(role, thread) ; ValueError
#   grammaire : rôle  [a-z][a-z0-9._-]{0,79}   fil  [A-Za-z0-9._-]{1,80}   nom  rôle ["@" fil]

@dataclass(frozen=True)
class Identity:                                            # le fichier lu
    name: str; role: str; thread: str; state: str; created_at: str; created_by: str
    charter: Charter; keys: tuple[str, ...]; closing: Closure | None; closed: Closure | None
    lineage: tuple[Generation, ...]; adopted: bool
def identity_of(doc: object) -> Identity | None            # None : illisible (traité comme fermé : on échoue fermé)
def doc_of(identity: Identity) -> dict

def wake_refusal(identity: Identity | None, path: str, *, unreadable: bool = False) -> str | None
#   path : "tell" (écrire un message), "open" (un run neuf ou une reprise), "deliver" (la livraison de fin de run)
#   open : tout passe ; closing : tell refusé, open et deliver passent (le drain) ; closed et illisible : tout refusé
#   relieving (tranche 3) : deliver ne passe pas (les messages attendent la nouvelle génération)

def charter_faults(stored: Charter, given: Charter) -> list[str]          # les champs figés qui diffèrent
def merged(stored: Charter, given: Charter) -> Charter                    # les évolutifs de `given` appliqués

@dataclass(frozen=True)
class RunFacts:                                            # ce qu'un run dit, lu par le service dans l'enregistrement
    id: str; status: str; session: str; started_at: str; ended_at: str | None
    cost_usd: float; context_tokens: int; transcript_bytes: int

def next_move(identity: Identity | None, runs: Sequence[RunFacts], pending: int, rule: Rule, now: str, *,
              fresh: bool = False, unreadable: bool = False) -> Move
#   unreadable (tranche 1) : un fichier présent mais illisible, que `None` (pas de fichier) ne dit pas ; traité comme closed
#   Move(kind, session="", why="") ; kind :
#   "start"      aucun run, ou la continuité dit neuf (fresh/ephemeral), ou fresh=True
#   "resume"     inactive, continuité resume, règle respectée : session = la session Claude du dernier run
#   "relieve"    inactive, continuité resume, une limite de génération dépassée : why = la limite (« context 162k >= 150k »)
#   "wait"       un run en cours (le message attendra sa fin)
#   "nothing"    rien en file, ou interrompue (tranche 2)
#   "finalize"   closing, aucun run, rien en file
#   "stop-stray" closed (ou illisible) avec un run en cours

def relieve_due(rule: Rule, gen: Sequence[RunFacts], now: str) -> str    # tranche 3 ; "" : non
def close_due(rule: Rule, identity: Identity, runs: Sequence[RunFacts], now: str) -> str   # tranche 3 ; "" : non
def handoff(name: str, n: int, why: str, memo: str, last_result: str, messages: Sequence[tuple[str, str, str]]) -> str
#   la première invite de la génération n : qui elle relève et pourquoi, « lis d'abord <memo> », le dernier résultat (2 000 car.),
#   puis les messages en attente (sections ## <date> · <expéditeur>, citées en `>` pour un superviseur, comme _deliver_locked)
def debrief(name: str, memo: str, why: str) -> str        # tranche 3 : l'invite du tour de débrief

@dataclass(frozen=True)
class Rule:                                                # une entrée de la table (§ 8)
    key: str; continuity: str = "fresh"; handoff: str = "none"; memo: str = ""
    relieve: Limits = Limits(); close: Closing = Closing(); senders: tuple[str, ...] | None = None
def rules(doc: object) -> tuple[Rules, list[str]]          # le document entier validé : une faute et rien ne s'applique
def rule_for(rules: Rules, name: str) -> Rule              # la clé la plus spécifique (§ 8.1) ; sinon la règle par défaut
```

`next_move` est la machine d'états entière ; elle se teste par table (§ 11.1) sans fichier.

## 8. Durée de vie par rôle : `operating/session-life.json`

**Un fichier à part**, pas un champ de `model-policy.json` : `Policy.from_docs` valide strictement ce fichier (une faute le refuse en
entier) et la page Rôles et modèles l'expose champ par champ ; la durée de vie est une autre question (la continuité, pas le
modèle), changée pour d'autres raisons. Même règle d'appariement que `role_settings.Template.for_role` (clé égale ou préfixe
suivi de `-`, la plus longue gagne), étendue aux fils. Créé à la tranche 3 ; avant, la règle par défaut s'applique à tous
(continuité `fresh`, parité exacte : aujourd'hui tout démarrage sans `--resume` est neuf) sauf `card` (`resume`, codé dans
`session_life.DEFAULTS` jusqu'à la tranche 3, puis dans le fichier).

### 8.1 Format

```json
{
  "_doc": "…",
  "version": 1,
  "default": {"continuity": "fresh"},
  "roles": {
    "<clé>": {
      "continuity": "resume | fresh | ephemeral",
      "handoff":    "none | memo | debrief",
      "memo":       "memory/log/supervision/{name}.md",
      "relieve":    {"context_tokens": 150000, "transcript_bytes": 600000, "age_hours": 24, "idle_hours": 5, "turns": 40, "usd": 15},
      "close":      {"idle_days": 30, "age_days": 90, "turns": 1},
      "senders":    ["engine"]
    }
  }
}
```

Clés : `R` (identités sans fil dont le rôle est apparié par `R`), `R@T` (rôle apparié par `R` et fil par `T`), `@T` (tout rôle, fil
apparié par `T`), `@` (tout tour de conversation). Précédence : la clé appariée de plus grand `(len(R), len(T))`. Toutes les limites
sont facultatives ; `relieve` ne vaut que pour `resume` (la première limite atteinte) ; `close` ferme par `tend` avec la raison
`lifetime` (« inactive depuis 31 j ») ; `memo` accepte `{name}` et `{role}`. Fautes (refus du fichier entier, comme `rules`
de `role_settings`) : version autre que 1, clé invalide, champ inconnu, continuité ou handoff inconnu, nombre non positif,
`debrief` sans `memo`, `relieve` sur une continuité qui n'est pas `resume`. Un fichier refusé : la règle par défaut pour tous, et
une ligne `session-life: <faute>` dans `tick.log` à chaque passe (comme un bloc `roles` invalide).

### 8.2 La table proposée (tranchée)

| Clé | Continuité | Relève (première atteinte) | Fermeture automatique | Handoff | Pourquoi |
|---|---|---|---|---|---|
| (défaut) | `fresh` | n/a | aucune | none | parité : un démarrage sans `--resume` est neuf aujourd'hui |
| `card` | `resume` | 600 k tokens de contexte | inactive 30 j (la carte est normalement fermée bien avant par le tick) | none : le journal (`card <id> thread`) est la continuité | la relance et les réponses reprennent la même session (aujourd'hui) |
| `improve` | `resume` | 600 k tokens | inactive 30 j | none | idem (cartes classiques) |
| `tm` | `fresh` | n/a | aucune (fermée par le tick : retraite + post-mortem) | memo `memory/log/supervision/{name}.md` | parité SUP-7 « never a resume » ; voir Question 1 |
| `boardmaster` | `resume` | 150 k tokens, 24 h d'âge, 15 $ de génération | jamais | **debrief**, memo `memory/log/supervision/boardmaster.md` | durée de vie limitée demandée par le Directeur ; un réveil par heure environ : une génération ≈ une journée |
| `@` (conversations) | `resume` | 150 k tokens, 600 kB de transcription (sans contexte relevé), 5 h d'inactivité | aucune | none : l'invite du tour porte déjà l'historique du fil | les nombres de `CONVERSE_RESUME_MAX_TOKENS`, `_BYTES`, `_AGE_H` (repris à l'identique) ; `senders: ["engine"]` |
| `@gov` | `fresh` | n/a | aucune | none | « A permanent thread (gov-*) never resumes » (`converse._previous`) |
| `release-manager` | `resume` | 300 k tokens, 48 h d'âge | inactive 14 j | none | `bin/release-watch` reprend son run précédent aujourd'hui |
| `build`, `deps` | `resume` | 400 k tokens | inactive 30 j | none | les suites d'un builder (`spawn build-<pr> --resume`) |
| `review`, `grill`, `grill-judge`, `release-review`, `straighten`, `sync`, `postmortem`, `shaper`, `demo`, `qa-e2e` | `fresh` | n/a | inactive 30 j | none | un tour par demande, la demande porte son contexte |
| `summary`, `compact`, `brief`, `committee`, `governor` | `fresh` | n/a | aucune (`governor`, `compact`, `committee` : une identité permanente) ; `summary`, `brief` : inactive 60 j | none | un tour par occasion |
| `aside` | `ephemeral` | n/a | `turns: 1` | none | la question de côté ne laisse rien (`--no-session-persistence`) |

Les fermetures par le sujet (carte livrée, release archivée, PR fusionnée, maître de tâches retiré, ask tranché) ne sont pas dans la
table : c'est l'appelant qui sait que le sujet est fini et qui appelle `close` avec la bonne raison (§ 12). La table ne porte que le
temps et l'usure.

## 9. Stockage et migration sans casser les lecteurs

| Chemin | Contenu | Durabilité | Lecteurs |
|---|---|---|---|
| `runtime/sessions/<run>.json` | **inchangé** : un run ; gagne `identity` (le nom, écrit quand `Sessions.open(identity=…)` le reçoit) et, tranche 3, `generation` | runtime (comme aujourd'hui) | `Sessions`, `Ledger` (coûts), la passerelle, `bin/lib/factory.py`, `bin/console` (v1, sur glace : jamais modifiée), `supervision`, `card_dag`… : clés ajoutées seulement, aucun lecteur ne casse |
| `runtime/tell/<session>/` (+ `sent/`) | **inchangé** : la file des messages d'une session Claude | runtime | la puce « N message(s) en attente » de la console, `_tick_cards` (jusqu'à la tranche 1), `Sessions` |
| `memory/log/identities/<nom>.json` | **nouveau** : l'identité ouverte ou `closing` (schéma ci-dessous) | durable (gitignoré, sur l'hôte, comme `memory/log/cards/`) | `Identities`, la garde de `Sessions` |
| `memory/log/identities/closed/<nom>.json` | l'identité fermée (déplacée par `rename` : le dossier du haut ne garde que les vivantes, `list(state="open")` reste bornée) | durable | idem |
| `memory/log/identities/closed/<nom>.unsent/*.md` | les messages rendus à la fermeture (même format que `runtime/tell`) | durable | le Directeur, la console (tranche 2) |
| `runtime/identities/<nom>.lock`, `<nom>.inbox/*.md` | le verrou ; la boîte d'avant le premier run (même format que `runtime/tell`) | runtime | `Identities` |
| `memory/log/events/*.jsonl` | `session.closed`, `session.closing`, `session.relieved` (tranche 3), `session.adopted` | durable | `Ledger.events`, la console |

Pourquoi l'état d'identité dans `memory/log/` et pas `runtime/` : `runtime/` est dit éphémère (`runtime.md`, première ligne) ;
une fermeture qui disparaîtrait avec lui rouvrirait des sessions payantes. La perte de `runtime/` ne coûte que la file des messages
(comme aujourd'hui) et la continuité (une identité ouverte sans run repart d'une génération neuve).

Schéma du fichier d'identité (v1) :

```json
{"v": 1, "name": "card-2026-11-04-d18", "role": "card-2026-11-04-d18", "thread": "",
 "state": "open", "created_at": "2026-11-06T10:02:11+01:00", "created_by": "tick", "adopted": false,
 "charter": {"cwd": "/home/g", "items": ["proposal-2026-11-04-d18"], "dept": "ops", "run_budget_usd": 20},
 "keys": ["start", "answers-3"],
 "closing": {"at": "…", "by": "tick", "reason": "delivered", "note": "bin/land improve-2026-11-04-d18 ok"},
 "closed": null,
 "lineage": [{"n": 1, "session": "<uuid>", "from_run": "<run>", "at": "…", "why": "start"}]}
```

**Migration : aucune passe de conversion.** Une identité sans fichier est **adoptée** à la lecture depuis ses runs (même rôle, même
fil, ou le champ `identity`) et écrite à sa première écriture (`adopted: true`, un événement `session.adopted`). Les cartes déjà
livrées avant la tranche 1 sont fermées par le rattrapage de la tranche 1 (§ 15.3). Retour arrière d'une tranche : revenir au code
précédent ; les fichiers d'identité restent, ignorés, et les champs `identity` des runs sont ignorés par l'ancien code.

## 10. La garde de `Sessions` pendant la coexistence

Les anciens chemins (`bin/guildery tell|spawn --resume`, la console, `supervise tell`, la livraison de fin de run) passent par
`Sessions` sans passer par `Identities`. Pour qu'une fermeture ne soit pas cosmétique, `Sessions` lit l'état de l'identité du run
(`rec["identity"]`, sinon `session_life.name_of(role, thread)`) et applique `session_life.wake_refusal` :

| Chemin dans `Sessions` | `open` | `closing` | `closed` / illisible |
|---|---|---|---|
| `tell()` (écrire un message) — avant toute écriture | passe | 3 `CLOSED` | 3 `CLOSED` |
| `open()` neuf ou `resume=` — avant `limits.allow` (la cause `CLOSED` prime sur PAUSE) | passe | passe (le drain) | 3 `CLOSED` |
| livraison de fin de run (`_deliver`, `Control.deliver`) | passe | passe | refusée par `open` : les messages restent (puis `close`/`tend` les rendent) |

Lecture : un fichier, sans verrou (les écritures sont atomiques). Une course reste possible (un `tell` lit `open` juste avant la
fermeture et lance une reprise) : `tend` arrête au plus tard à sa passe suivante tout run d'une identité fermée (`stop-stray`), et
la fenêtre est de l'ordre de la milliseconde. Le texte du refus : `refusing to wake <nom>: session fermée (<raison>, <date> par <qui>)`.

## 11. Surface de test

Le test traverse l'interface publique : `Identities` sur un vrai `Sessions`, un vrai `StateStore` dans un dossier temporaire, le
`FakeAgent` comme seul double (il joue l'agent : `say`, `finish`, `vanish`, `progress`), l'horloge injectée. Aucun mock interne,
aucun appel à un privé. Le fixture est celui de `tests/guildery/test_sessions.py` (`Case.build`), réutilisé tel quel, plus
`self.ids = Identities(self.svc, self.store, settings, home=self.home, clock=lambda: self.now)`.

Ce qui devient trivial à tester : la machine d'états entière en une table pure (`next_move`) ; la relève sans transcription réelle
(un `context_tokens` dans un enregistrement suffit) ; la fermeture sans processus (le `FakeAgent` enregistre `stopped` et `reaped`) ;
un appelant (le tick) sans savoir comment une reprise se fait : il vérifie un `Sent` et une `View`.

### 11.1 Domaine (`tests/guildery/test_session_life.py`, sans fichier)

| # | Cas | Attendu |
|---|---|---|
| D1 | noms : `card-x`, `governor@gov-ops`, `release-review-1.3.10` ; `Card`, `-x`, `a@`, `a@b@c`, 81 caractères | les trois premiers valides (`parse` → rôle, fil) ; les autres `ValueError`, `name_of` → `""` |
| D2 | `wake_refusal` sur les 4 états (`None`, open, closing, closed, illisible) × 3 chemins | exactement la table du § 10 |
| D3 | `charter_faults` : cwd différent ; items dans un autre ordre ; modèle différent | `["cwd"]` ; `[]` (items comparés en ensemble trié) ; `[]` (évolutif) ; `merged` prend le modèle donné |
| D4 | `next_move` : aucun run, rien en file | `nothing` |
| D5 | aucun run, une boîte non vide | `start` |
| D6 | dernier run `running` | `wait` |
| D7 | dernier run `done`, file non vide, continuité resume | `resume`, session = celle du run |
| D8 | idem, continuité fresh, ou `fresh=True` | `start` |
| D9 | idem, resume, contexte 160 k pour une limite de 150 k | `relieve`, why « context 160k >= 150k » |
| D10 | `closing`, aucun run, file non vide / vide | `resume` (le drain) / `finalize` |
| D11 | `closed` et un run `running` ; illisible et un run `running` | `stop-stray` |
| D12 | dernier run `stopped`, file non vide (tranche 1) | `resume` (parité `Control.deliver`) ; tranche 2 : `nothing` |
| D13 | `rules` : fichier valide ; champ inconnu ; `debrief` sans `memo` ; `relieve` sur `fresh` ; version 2 | règles ; 4 fautes, rien ne s'applique |
| D14 | `rule_for` : `card-x` ; `governor@gov-ops` (clés `@`, `@gov`, `governor`) ; `dept-tech@scope-1` ; `inconnu` | `card` ; `@gov` ; `@` ; défaut |
| D15 | `relieve_due` : chaque limite seule, juste au-dessous et juste au-dessus ; sans contexte relevé, la taille de transcription | la limite atteinte ou `""` |
| D16 | `close_due` : inactive 29 j / 31 j ; `turns: 1` après un run fini | `""` / « inactive depuis 31 j » ; « 1 tour » |
| D17 | `handoff` : mémo, dernier résultat de 5 000 caractères, un message d'un superviseur contenant `## … · the Director` | le mémo nommé, le résultat coupé à 2 000, le message cité en `>` (aucune section forgée) |

### 11.2 Service (`tests/guildery/test_identities.py`)

| # | Scénario | Attendu |
|---|---|---|
| I1 | `send("card-d1", P, charter=Charter(items=("proposal-d1",), dept="ops", run_budget_usd=20))` | `started` ; un run de rôle `card-d1`, `identity: card-d1`, portée et budget dans l'enregistrement ; `memory/log/identities/card-d1.json` `open` ; le `FakeAgent` a un lancement neuf |
| I2 | `send("card-d2", "x")` sans charte, sans run | `SessionError` 1, rien d'écrit |
| I3 | un run `card-d3` d'avant le module (enregistrement écrit à la main), `read("card-d3")` puis `send("card-d3", "x")` | `read` : `adopted=True`, aucun fichier écrit ; `send` : `resumed` sur la session Claude du run ancien, le fichier écrit `adopted: true` |
| I4 | `send` pendant un run en cours, puis `FakeAgent.finish` et `svc.wait` | `queued` ; à la fin, un run de reprise portant le message (la livraison existante) |
| I5 | `send` à une identité inactive | `resumed`, même `session`, lancement `send` du `FakeAgent` sur cette session |
| I6 | `operating/PAUSE` présent, `send` à une identité inactive (`awaited=False`) | `held`, `cause="PAUSE"`, `pending == 1` ; PAUSE retiré, `tend()` → `delivered` |
| I7 | premier `send` sous NO_IMPROVE (`card-*` en est tenu) avec `key="start"`, puis le même `send` | `held` puis `held` avec `duplicate=True`, **une seule** invite dans la boîte ; NO_IMPROVE retiré, `tend()` → `started` avec cette invite |
| I8 | deux `send` de même `key` à une identité inactive | le second `duplicate=True`, un seul message livré |
| I9 | `awaited=True` alors que l'allure est dépassée (quota en avance) | `resumed` (l'allure est levée) ; `awaited=False` : `held` |
| I10 | `close("card-d4", "delivered", by="tick")`, inactive, rien en file | `Closed(state="closed")`, fichier dans `closed/`, un événement `session.closed` ; puis `send` → 3 `CLOSED`, rien d'écrit |
| I11 | après I10 : `svc.tell(<dernier run>, "x")`, `svc.open("card-d4", "x", resume=<run>)`, `svc.open("card-d4", "x")` | les trois : 3 `CLOSED` ; aucun lancement ; `runtime/tell/<s>/` vide |
| I12 | `close(drain=False)` pendant un run, deux messages en file | le run `stopped` (`FakeAgent.stopped`), `Closed.unsent` = les 2 messages (expéditeur, date, texte), fichiers dans `closed/card-d5.unsent/` ; `svc.control.finish(run, 143, runner_pid=…)` → `FakeAgent.reaped` contient le run |
| I13 | `close(drain=True)` pendant un run, un message en file, puis un `send` | `closing` ; le `send` → 3 `CLOSED` ; fin du run → reprise avec le message ; fin de cette reprise ; `tend()` → `closed`, `unsent` vide |
| I14 | `close` deux fois | la seconde `already=True`, la raison d'origine |
| I15 | `close` d'un nom sans fichier ni run ; raison `fini` | 1 ; 2 |
| I16 | une identité `closed` avec un run `running` (écrit à la main : la course) ; `tend()` | `Change(what="stopped")`, le run arrêté |
| I17 | `read(steps=3)` après `FakeAgent.say` ×5 ; `read(<préfixe d'un run>)` ; `read(wait_s=60)` puis `finish` | 3 pas ; la même vue ; la vue `idle` |
| I18 | charte redonnée : cwd différent ; puis `run_budget_usd` différent | 2 ; accepté, le run neuf suivant a le nouveau plafond |
| I19 | `sender="director"` avec `GUILDERY_SESSION_ID` d'un enregistrement `tm-self-1` | 3 `supervisor`, rien d'écrit |
| I20 | `charter.senders=("engine",)` et `sender="director"` | 2 |
| I21 | identité cloud (`where="cloud"`) : premier `send`, second `send`, `close` | builder lancé dans le cloud ; `FakeAgent.cloud_sent` contient le second ; `close` : veilleur arrêté, le governor prévenu de l'archiver (`Cloud.notice`) (tranche 8) |
| I22 | relève : dernier run `context_tokens` 160 000 (règle 150 k), un message en file, `send` | `relieved`, lancement **neuf** (pas de reprise), invite = `handoff` (mémo, résultat, le message en file puis le nouveau), file d'origine vidée vers `sent/`, `lineage` à 2, événement `session.relieved` (tranche 3) |
| I23 | débrief : règle `debrief`, relève due, `send` | un tour de débrief sur l'ancienne session (état `relieving`) ; à sa fin, `tend()` → génération neuve avec le mémo ; un `send` pendant le débrief attend la nouvelle génération (pas livré à l'ancienne) (tranche 3) |
| I24 | `fresh` (tm) : deux `send` successifs | deux lancements neufs, `generation` 2 (tranche 3) |
| I25 | `interrupt` pendant un run, un message en file, `tend()`, puis `send` | `stopped` ; `tend` ne livre rien (`interrupted`) ; le `send` reprend avec les deux messages (tranche 2) |
| I26 | `close_due` : inactive 31 j pour `idle_days: 30`, `tend()` | `closed`, raison `lifetime` (tranche 3) |

### 11.3 Appelants (tranche 1 ; les tests existants de `test_tick_cards.py` et `test_tick_land_orchestrated.py` restent verts)

| # | Scénario | Attendu |
|---|---|---|
| C1 | carte armée, Go, aucun run : un pas `cards` | un run `card-d1` démarré **par `Identities.send`** (identité `open`, `key` « start »), ligne `run start` du journal comme avant |
| C2 | réponse du Directeur après le curseur, dernier run fini | `send(awaited=True, key="answers-<n>")` → `resumed` ; curseur avancé ; ligne `told` puis `resume` |
| C3 | réponse rejouée après un plantage (curseur non écrit) | `duplicate=True`, aucun second relais |
| C4 | dernier run `failed` sous PAUSE | relance acceptée (`held`), une seule en file (clé `nudge-<run>`), `respawns` inchangé ; PAUSE levée, pas suivant : livrée par `tend`, `respawns` +1 **une** fois, ligne `resume` (§ 15.1.5) |
| C5 | `bin/land` code 0 d'une carte orchestrée (`_tick_land`) | message « landed » envoyé (`awaited=True`), puis `close("card-d1", "delivered", drain=True)` → `closing` ; fin du run qui le porte, pas `cards` suivant → `closed` |
| C6 | événement `land.ok` d'une carte déjà livrée avant la tranche (rattrapage), identité inactive | `closed` (`delivered`) au pas `cards`, une ligne de `tick.log` |
| C7 | verdict `close` du Directeur pendant un run | `close(drain=False)` : run arrêté, raison `abandoned` |
| C8 | après C6, une réponse du Directeur écrite dans le journal | aucun relais, aucune reprise ; **une** escalade `card-closed-<id>` (« carte fermée, réponse non remise ») ; le curseur avance |
| C9 | après C6, `supervise tell` d'un maître de tâches | refus du verbe (« session fermée »), pas « queued » |
| C10 | après C6, `bin/guildery tell <run>` (la console) | code 3, « session fermée (delivered, … par tick) » |
| C11 | carte mère dont les sous-cartes sont validées | `closed` (`delivered`) |
| C12 | une fermeture qui rend des messages (un `close` sans drain avec file) | une escalade `card-unsent-<id>` qui les cite ; rien ne se perd |

## 12. Les 20 familles d'appelants sur l'interface (preuve de couverture)

| # | Famille (aujourd'hui) | Identité | Continuité | Gestes | Fermée par | Tranche |
|---|---|---|---|---|---|---|
| 1 | run d'ops du governor (`_tick_gate`, `spawn governor --force`, neuf par courrier) | `governor` | fresh | `send(brief, awaited=True)` | jamais | 7 |
| 2 | tours de conversation governor/`dept-*` (`converse.turn`, reprise si léger) | `governor@<fil>`, `dept-<id>@<fil>` | resume, relève 150 k / 600 kB / 5 h ; `@gov` fresh | `send(invite du tour, charter(senders=("engine",), model, effort, run_budget), fresh=<fil supprimé depuis>)` | jamais | 4 |
| 3 | comité (`converse.committee`) | `committee` | fresh | `send(convocation, awaited=True)` | jamais | 7 |
| 4 | `brief-<key>` (lecteur du Directeur) | `brief-<key>` | fresh | `send(invite)` ; une relecture demandée : `send` de nouveau | ask tranché (`subject-gone`), inactive 60 j | 7 |
| 5 | `card-<id>` (orchestrateur ; neuf puis reprises : réponses, refus de land, relance) | `card-<id>` | resume | `send(… , key=…)`, `tend` | livrée (`delivered`), carte fermée (`abandoned`) | **1** |
| 6 | `tm-<board>-<n>` (réveil neuf, continuité par mémo et boîte) | `tm-<board>-<n>` | fresh (Q1) | `send(brief, charter(tools="Read,Bash", run_budget=SUP_WAKE_USD))` ; `interrupt` (pendu) | retraite + post-mortem scellé (`retired`) | 3 |
| 7 | `boardmaster` (~1/h) | `boardmaster` | resume, relève 150 k / 24 h / 15 $, débrief | `send(brief)` ; `interrupt` (pendu) | jamais (relevé) | 3 |
| 8 | `aside` (`--no-session-persistence`, fourche) | `aside-<superviseur>` | ephemeral | `send(question, charter(tools="", fork=<identité de la carte>))` puis `read(wait_s=180)` | `turns: 1` | 9 |
| 9 | `compact-<mode>` | `compact-<mode>` | fresh | `send(invite)` | jamais | 7 |
| 10 | `build-<issue>`, `deps-<mois>` (+ suites `--resume`) | `build-<n>`, `deps-<mois>` | resume | `send` (premier : charte, cwd du worktree) ; suites : `send` | PR fusionnée ou fermée (`bin/sweep`), inactive 30 j | 6 |
| 11 | `review-<pr>` | `review-<pr>` | fresh | `send(invite, charter(cwd=worktree))` | PR fusionnée ou fermée, inactive 30 j | 6 |
| 12 | `grill-`, `grill-judge-`, `release-review-`, `straighten-`, `sync-`, `postmortem-<v>` (`bin/lib/release_steps.spawn`, `bin/grill`, `bin/postmortem`) | `<étape>-<v>` | fresh | `bin/guildery spawn` → `send` (CLI, tranche 2), puis appel direct | release archivée (`subject-gone`), inactive 30 j | 5 |
| 13 | `release-manager-<v>` (reprise ≤ 1/h, `bin/release-watch`) | `release-manager-<v>` | resume, relève 300 k / 48 h | `send(réveil)` : plus de `--resume prev` | release archivée, inactive 14 j | 5 |
| 14 | `improve-<id>` (cartes classiques) | `improve-<id>` | resume | `send` ; le refus de land : `send(awaited=True)` | `land.ok` (`delivered`), carte fermée | 2 |
| 15 | `shaper-*`, `demo-*`, `qa-e2e` | idem | fresh | `send` | inactive 30 j | 5 (shaper), 7 |
| 16 | `summary-<v>` (`Summaries.generate` : `open` puis `wait`) | `summary-<v>` | fresh | `send` puis `read(wait_s=TIMEOUT_S)` | release archivée, inactive 60 j | 7 |
| 17 | sessions cloud (builders, `improve_where: cloud`) | le nom du rôle | `charter.where="cloud"` | `send` (cloud_send direct), `close` (veilleur arrêté, archive signalée) | comme leur famille | 8 |
| 18 | la console v2 : « Écrire à une session », « Arrêter » ; **nouveau** « Fermer » | l'identité du run affiché | n/a | `send(sender="director", awaited=True)`, `interrupt(by="director")`, `close(by="director", reason="director")` ; le refus `CLOSED` affiché avec la raison | le Directeur | 2 |
| 19 | verbes des superviseurs (`supervise tell|rebase|stop|retry`) | `card-<id>` | n/a | `send(sender="taskmaster")`, `interrupt(by=<tm>)` | n/a | 1 (garde), 3 |
| 20 | `bin/guildery spawn|tell|stop|ps` et `bin/spawn-drain` (le rejeu de la file) | `role[@fil]` du run | n/a | `spawn` → `send(charte des options, fresh=True sans --resume)` ; `tell` → `send` ; `stop` → `interrupt` ; **`close <nom|run> --reason R`** ; le rejeu d'une entrée de `runtime/spawn-queue/` → `tend(<nom>)` | n/a | 2, 6 |

Aucune famille n'a besoin d'un verbe de plus : ce qui les distingue est une charte, une règle de table, ou le moment où l'appelant
ferme.

## 13. Alternatives écartées

1. **Ajouter `close` et la relève à `Sessions`.** Elle a déjà 9 verbes (au-dessus du plafond) et 13 dans `control` ; son modèle est
   le run, pas l'identité : la fermeture et la relève y seraient des drapeaux sur des enregistrements par run, cherchés en
   parcourant `runtime/sessions/`. Écarté : la profondeur baisse, la décision « neuf ou reprise » reste aux appelants.
2. **L'identité = la session Claude (`session`).** Une relève change la session Claude : ce ne peut pas être l'identité durable, et
   un uuid ne dit rien à l'appelant (« l'orchestrateur de la carte X »).
3. **Un processus vivant par identité** (`--input-format stream-json`, messages écrits dans un `claude` qui reste ouvert).
   *Version d'origine* : écarté parce que « un processus par tour est la règle demandée », et pour la survie aux redémarrages, le
   plafond par run, le ramassage et le pool. **Révisé par l'addendum (§ 17) : retenu, par rôle.** La « règle demandée » venait d'un
   brief, pas du Directeur, qui préfère le contraire. Les quatre objections tiennent sur le fond mais ont chacune une parade : un
   hôte détaché par identité survit au tick, aux unités et à `bin/land` exactement comme le superviseur de run d'aujourd'hui, et le
   processus n'est qu'un cache (sa perte coûte au plus le tour en cours, § 17.6) ; le plafond par tour passe à l'hôte, le flux donnant
   un coût cumulé (vérifié, § 17.1) ; le ramassage a lieu à la fin du processus, borné par `idle_minutes` ; le pool compte les tours
   actifs, et un plafond `RESIDENT_MAX` compte les processus chauds. L'argument « la reprise est peu coûteuse » reste vrai et il est
   mesuré (≈ 1 s de démarrage, § 17.1) : c'est pourquoi la valeur du résident est **l'écriture dans un tour qui travaille**, pas le
   processus chaud entre deux tours, et pourquoi `idle_minutes` est court par défaut. Comme prévu, c'est un adaptateur derrière
   `send` : aucun appelant de la tranche 1 ne change.
4. **Un verbe par cas** (`start`, `resume`, `tell`, `relieve`). Les appelants choisiraient encore la mécanique : c'est la situation
   actuelle. Écarté.
5. **L'état d'identité dans le dernier enregistrement de run** (`closed: true` sur le dernier run). Plusieurs écrivains, un état qu'on
   retrouve en parcourant tout, et `runtime/` éphémère. Écarté.
6. **Un port `IdentityStore` avec un faux.** Un seul adaptateur réel : seam hypothétique, indirection sans profondeur. Écarté.
7. **La durée de vie dans `model-policy.json`.** Voir § 8 (validation stricte, page Rôles et modèles, autre question). La page pourra
   montrer la règle en lecture seule, plus tard.
8. **À la fermeture, jeter les messages, ou les livrer dans un dernier tour.** Voir § 4.5.
9. **Une relève proactive** (le tick relève une identité qui dort dès qu'une limite est passée). Elle paierait un débrief pour une
   identité qui ne servira peut-être plus. Écarté : la relève est paresseuse, au tour suivant.
10. **Rouvrir une identité fermée.** La fermeture deviendrait réversible et donc contournable par n'importe quel chemin. Écarté (voir
    Question 2).
11. **Un état d'identité rejoué depuis le journal d'événements.** Lourd à lire à chaque `send` et à chaque garde. Écarté : le fichier
    est la vérité, l'événement la trace.

## 14. Risques

| Risque | Parade |
|---|---|
| Deux chemins pendant la coexistence (`Sessions` direct et `Identities`) | la garde du § 10 dans `Sessions` ; chaque tranche supprime des appels directs ; tranche 10 : `Sessions` privé |
| Course fermeture / reprise par un ancien chemin | garde à `open` juste avant le lancement ; `tend` arrête les runs égarés (`stop-stray`) |
| Une carte fermée trop tôt (le run qui doit poster sa dernière mise à jour tué) | l'atterrissage ferme en `drain` : le message « landed » est livré, puis seulement la fermeture |
| Un message du Directeur après fermeture | refus 3 `CLOSED` explicite ; le tick l'escalade, la console l'affiche (tranche 2), rien n'est perdu |
| `memory/log/identities/` qui grossit (une identité par PR, par issue) | les fermées dans `closed/`, la liste des vivantes reste petite ; à 5 000 fichiers dans `closed/`, un rangement par mois (une tranche ultérieure, pas avant) |
| Parité de comportement du tick | tranche 1 : `next_move` traite un run `stopped` comme inactif (comme `Control.deliver`), les tests existants restent verts tels quels |
| `Sessions` gagne des mots-clés temporaires (`identity`, `tell(awaited=, hold=)`) | des mots-clés, pas des verbes ; retirés à la tranche 10 |
| `next_move` mal réglé pour un rôle (une reprise de trop gros contexte) | la table est une donnée : on corrige `operating/session-life.json`, le tour suivant l'applique ; un fichier invalide retombe sur la règle par défaut (fresh, la parité) |
| La garde lit un fichier par `open` et `tell` | un petit JSON ; les lectures de runs restent celles d'aujourd'hui |
| Un fichier d'identité illisible | on échoue fermé (refus 3, « état illisible ») et une ligne de `tick.log` : mieux qu'une reprise non voulue ; le Directeur le corrige à la main |
| **(§ 17)** `next` n'injecte pas entre deux appels d'outils (non vérifié : sondes sans outils seulement) | V1 est une porte : sans elle, la tranche R1 ne part pas (le résident n'apporterait que ≈ 1 s par tour) |
| **(§ 17)** un message accusé puis perdu dans une panne du processus | l'hôte ne passe le fichier dans `sent/` qu'à l'accusé `started` ; `queued` le garde dans `inflight/`, rendu à la file à la mort du processus (§ 17.6) ; critère de retour arrière n° 1 |
| **(§ 17)** un hôte orphelin (identité fermée, processus vivant) | `tend` : `stop-stray` étendu aux hôtes (`runtime/hosts/`), ligne de `tick.log` ; la fermeture termine le processus elle-même |
| **(§ 17)** la mémoire (≈ 210 Mo par processus inactif mesurés sans outils ni MCP) | `RESIDENT_MAX` (4 par défaut), éviction du plus anciennement actif des inactifs ; `idle_minutes` court |
| **(§ 17)** un tour porté (`carried`) qui contourne l'allure | il ne naît que d'un tour admis, qui travaillait ; PAUSE, l'arrêt dur et les drapeaux qui tiennent le rôle retiennent aussi l'injection (§ 17.4) ; compté dans le ledger comme un run |
| **(§ 17)** un processus qui boucle sur des pannes | trois morts en dix minutes : l'identité repasse en un processus par tour (`fallback`) jusqu'à sa prochaine génération, ligne de `tick.log`, événement `session.process.fallback` |
| **(§ 17)** un outil d'arrière-plan qui vit d'un tour à l'autre | voulu (un serveur lancé au tour 1 sert au tour 2) ; ramassé à la fin du processus, donc au plus `idle_minutes` après le dernier tour |
| **(§ 17)** la socket Unix et sa longueur (108 octets au plus pour `AF_UNIX`) | chemin court `runtime/hosts/<h>.sock`, `<h>` = 12 hex du hachage du nom ; dossier `0700`, socket `0600` (même utilisateur unix : pas une frontière de sécurité, comme `runtime/tell/` aujourd'hui) |

## 15. Première tranche : les cartes orchestrées (`card-<id>`)

**Pourquoi celle-là.** Elle exerce les capacités nouvelles sur un vrai besoin, avec un rayon d'action petit : démarrer, écrire à une
session qui tourne ou non, reprendre, file d'avant le premier run, idempotence, **fermer** (immédiat et en drain), messages rendus,
garde des anciens chemins. Les cartes orchestrées sont tenues par NO_IMPROVE et ne touchent ni le produit ni les chantiers (pas de
file d'attente, pas d'écart : `card-*` est de l'entretien) ; le comportement ne change qu'**après** la livraison ou la fermeture
d'une carte, là où aujourd'hui rien n'est fait (une réponse tardive relance un run payant). La reprise des `tm-*` est écartée comme
première tranche : elle change le coût et la qualité des réveils (une décision de conception SUP-7, Question 1) et demande la
relève, la table et le débrief d'un coup ; la fermeture d'un maître de tâches retiré n'apporte presque rien aujourd'hui (le registre
de garde ne le réveille déjà plus).

### 15.1 Ce qui est écrit (fichiers)

1. **`src/guildery/domain/session_life.py`** (nouveau, ~250 lignes) : `SENDERS`, `REASONS`, `STATES`, `IDENTITIES`, `CLOSED`, `LOCKS`,
   `FROZEN`, `EVOLVING`, `Charter`, `Closure`, `Name`, `name_of`, `parse`, `Identity`, `identity_of`, `doc_of`, `wake_refusal`,
   `charter_faults`, `merged`, `RunFacts`, `Move`, `next_move`, et une règle `Rule` minimale (`continuity` seule) avec
   `DEFAULTS = {"card": Rule("card", continuity="resume")}` et `rule_for` (sans fichier : la table vient à la tranche 3).
2. **`src/guildery/service/identities.py`** (nouveau, ~350 lignes) : `Identities` avec `for_tree`, `send`, `read`, `close`, `tend`
   (`list` et `interrupt` à la tranche 2) ; types `Message`, `Sent`, `Closed`, `View`, `Change` ; ré-export de `Charter`, `Closure`.
   Interne : `_load(name)` (fichier, `closed/`, adoption), `_runs(name)` (`Sessions.list(settle=False)` filtré par `identity`, ou rôle
   et fil égaux), `_pending(view)` (boîte + `runtime/tell/<s>/*.md` hors `sent/`), `_deliver(identity, …)` (selon `next_move` :
   `Sessions.open` pour un premier run avec la boîte, `Sessions.control.deliver(last.id)` pour une file), `_unsent(identity)`.
   Précisions (tranche 1, telles qu'implémentées) : une `key` n'est un doublon que si l'identité en garde une trace (un run ou un
   message en boîte) : après la perte de `runtime/`, la clé « start » d'un fichier d'identité ne bloque pas un nouveau départ ;
   une identité `fresh` qui a des runs écrit le message dans sa boîte et démarre un run neuf qui la porte (sans note de relève :
   tranche 3) ; le dernier run, à la seconde près, est celui qui tourne (`session_life.last_run`). Un premier run porte la boîte entière, la première invite telle quelle puis chaque message suivant en section
   `## <at> · <expéditeur>` (en pratique une seule, la clé « start ») ; la boîte livrée est vidée vers `<nom>.inbox/sent/`. Un
   `send` à une identité qui a un run passe toujours par `Sessions.tell(last.id, text, sender, awaited=…, hold=True)` (file, puis
   reprise si aucun run ne tourne). Une `SessionError` de `Sessions.open` ou de `control.deliver` dont la `cause` est non vide est un
   `held` (le message reste en file) ; sans cause (1, 2), elle remonte à l'appelant.
3. **`src/guildery/service/sessions.py`** (modifié, ~40 lignes) :
   - `TELL_SENDERS = session_life.SENDERS` (une seule copie) ;
   - `open(..., identity: str = "")` : écrit `record["identity"]` quand il est donné ; la garde `wake_refusal(…, "open")` (nom =
     `identity`, sinon `prev["identity"]`, sinon `name_of(role, thread)`) avant `limits.allow` → `SessionError(…, 3, "CLOSED")` ;
   - `tell(id, message, sender="director", *, awaited: bool = True, hold: bool = False)` : la garde `"tell"` avant toute écriture ;
     `awaited: false` écrit dans l'en-tête quand faux ; `hold=True` : un refus de la reprise **après** l'écriture rend
     `Told("held", key, cause=e.cause, reason=e.reason)` au lieu de lever ; `Told` gagne `cause: str = ""`, `reason: str = ""` ;
   - `_deliver_locked` : `force=True` seulement si un message du lot est attendu (en-tête absent = attendu : parité).
4. **`src/guildery/service/_tick_pass.py`** : `Ports.identities: Any = None`. **`service/heartbeat.py`** :
   `ports.identities = Identities(sessions, store, settings, home=home, clock=p.clock)`. **`tests/guildery/test_heartbeat.py`**
   (`Beat.beat`) : la même ligne sur `self.svc`.
5. **`src/guildery/service/_tick_cards.py`** (modifié) :
   - nouveau `_close_finished(p, x, journals)` appelé dans `cards()` avant la boucle, sur **toutes** les cartes orchestrées (pas
     seulement `live`) : raison `abandoned` si `j.verdict == "close"`, `delivered` si `j.children and j.validated` ou si la carte
     est dans `supervision.landed_cards(p.home, candidats, since=<jour Paris du plus ancien built_at>)` ; candidats = celles dont
     l'identité `card-<id>` est `open` (`x.identities.read`, `SessionError` 1 → aucune session : rien à fermer) ; `close(name,
     reason, by="tick", note=…, drain=(reason == "delivered"))` ; une identité `closing` : `x.identities.tend(name)` ; un
     `Closed.unsent` non vide : `_mail(p, x, cid, "card-unsent", …)` qui cite chaque message ; une ligne `cards: <id> closed
     (<raison>)` dans `tick.log` ;
   - `_drive` : en tête, `view = x.identities.read(role)` (`SessionError` 1, ni fichier ni run : `view = None`) ; `view.state != "open"` → plus rien n'est relayé
     ni relancé ; des réponses du Directeur après le curseur → **une** escalade `card-closed-<id>` (« carte fermée (<raison>) :
     réponse non remise : <gist> ») et le curseur avance ;
   - `_spawn` → `x.identities.send(role, _prompt(…), sender="engine", charter=Charter(cwd=str(p.home),
     items=(f"proposal-{cid}",), dept="ops", run_budget_usd=CARD_RUN_BUDGET_USD), key="start")` ; `started` comme avant ;
     `held` → `_held(p, x, cid, st, cause, reason)` (la signature de `_held` prend désormais la cause et la phrase) ;
   - relais : `x.identities.send(role, _relay(…), sender="engine", awaited=True, key=f"answers-{upto}")` ; `queued`/`resumed`
     comme les `Told` d'avant ; `held` : la ligne `told`, le curseur avance, `_held` ; `SessionError` 2 : comme avant ;
   - la file servie : `if not last.running and view.pending: x.identities.tend(role)` (au lieu de `control.deliver`) ;
   - relance : `x.identities.send(role, _nudge(cid, last), sender="engine", awaited=False, key=f"nudge-{last.id}")` ;
     `resumed` : `respawns += 1`, la ligne `resume` et la ligne du ledger d'actions comme avant ; `held` : le run relancé est noté
     (`nudged` dans `runtime/cards/<id>.engine.json`) et rien ne compte encore : la branche « file servie » d'un pas suivant livre
     la relance et c'est **cette livraison** qui compte l'essai (`respawns += 1`, `resume`, ledger). Corrigé à l'implémentation :
     compter à l'acceptation changeait l'attente de trois tests existants (une relance retenue n'est pas un essai,
     `test_a_held_resume_*`, `test_a_refused_resume_*`) ; compter à la livraison garde la parité et ne compte qu'une fois ;
   - l'état du curseur gagne `closed` (la raison) : une carte dont la session est fermée n'est plus relue ; une identité `closing`
     rencontrée par `_drive` (la vidange d'un atterrissage) est finie par `x.identities.tend(role)`.
6. **`src/guildery/service/_tick_land.py`** : `_say` avec un `owner` → `x.identities.send(f"card-{cid}", …, sender="engine",
   awaited=True)` pour une carte orchestrée (vérifié à l'implémentation : `_say` n'avait d'`owner` que pour une carte orchestrée,
   aucun `tell` d'un `improve-*` classique n'existe ; le `tell` de `_tick_land` disparaît donc entièrement) ; `SessionError` 3
   `CLOSED` → l'escalade comme sans owner ; après le code 0 d'une carte orchestrée, le message « landed » puis
   `x.identities.close(f"card-{cid}", "delivered", by="tick", note=f"bin/land {slug} ok", drain=True)`.
7. **`src/guildery/service/supervise_verbs.py`** `_nudge` : `SessionError` de cause `CLOSED` → `_Refused(f"{c.verb}: {e.reason}")`
   (aujourd'hui tout code ≠ 2 est « queued »).
8. **`tests/impact.json`** : `src/guildery/domain/session_life.py` → `test_session_life.py`, `test_identities.py`,
   `test_sessions.py`, `test_tick_cards.py` ; `src/guildery/service/identities.py` → `test_identities.py`, `test_tick_cards.py`,
   `test_tick_land_orchestrated.py`, `tests/test_architecture.py`.
9. **Docs** : `operating/architecture.md` § 3.1 (une ligne `session_life.py`), § 3.3 (une ligne `identities.py`, et dans la ligne
   `sessions.py` : la garde) ; `operating/runtime.md` § Conversations/cartes : « une carte livrée ou fermée ferme sa session
   `card-<id>` (`memory/log/identities/closed/`) ; un message après fermeture est refusé (code 3) et escaladé ».

Rien d'autre ne change : ni la console, ni la passerelle, ni `bin/console` (sur glace), ni les autres familles.

### 15.2 Ordre de travail (test d'abord, un commit par pas, `bin/test --fast <fichiers>` à chaque pas)

1. `test_session_life.py` D1-D4, D10-D12 rouges → `session_life.py` (noms, `Identity`, `wake_refusal`, `next_move`) → verts.
2. `test_sessions.py` : trois tests rouges (I11 sur un fichier `closed` écrit à la main ; `tell(hold=True)` rend `held` sous PAUSE ;
   `awaited=False` ne force pas l'allure) → garde et mots-clés dans `sessions.py` → verts, **et toute la suite `test_sessions*` verte
   sans retouche** (parité).
3. `test_identities.py` I1-I8, I10-I20 rouges → `identities.py` → verts.
4. `test_tick_cards.py` C1-C4, C6-C8, C11-C12 rouges → `_tick_cards.py` → verts, les 70 tests existants verts sans retouche (si un
   test existant échoue, c'est une régression de parité : corriger le code, pas le test ; tranche 1 : aucun test existant retouché,
   C4 compte l'essai à la livraison, § 15.1.5).
5. `test_tick_land_orchestrated.py` C5 rouge → `_tick_land.py` → vert. `test_supervise_verbs.py` C9, `tests/bin/` C10 → verts.
6. `tests/impact.json`, docs ; `bin/test` complet une fois ; puis `bin/land`.

### 15.3 Rattrapage et mise en service

Au premier pas `cards` après l'atterrissage, `_close_finished` ferme les sessions des cartes déjà livrées (`land.ok`) ou fermées
(verdict `close`) : une ligne de `tick.log` par carte, un événement `session.closed` chacune. Smoke test à faire depuis le worktree
(son `GUILDERY_HOME` est vide, AGENTS.md) : armer une carte à la main dans `memory/log/cards/`, écrire un `land.ok`,
`bin/tick --dry-run` puis un vrai pas, vérifier le fichier dans `memory/log/identities/closed/` et le refus de `bin/guildery tell`.

### 15.4 Critère de fin

- Les tests D, I et C de la tranche verts ; la suite complète verte ; `tests/test_architecture.py` vert sans toucher
  `VERB_EXCEPTIONS` (`Identities` : 4 verbes publics).
- Plus aucun appel à `sessions.open`, `sessions.tell` ni `sessions.control.deliver` dans `_tick_cards.py` (grep).
- Sur le home vivant, une semaine après : aucune reprise d'un `card-<id>` livré (`runtime/sessions/` : aucun run `card-<id>` démarré
  après le `session.closed` de son identité).

**Supprimé** : dans `_tick_cards`, les trois chemins mécaniques (démarrage, `tell`, `control.deliver`, reprise directe) et la lecture
de `runtime/tell/<session>/*.md` ; le `tell` d'orchestrateur de `_tick_land`.

## 16. Les tranches suivantes (une par famille, dans cet ordre)

Chaque tranche : test d'abord, `bin/land`, et son critère de fin vérifié avant la suivante.

**(§ 17) Plan révisé.** Trois tranches s'insèrent après la tranche 1 et avant la 2 (R0, R1, R2, détaillées au § 17.10) ; les
tranches 2 à 10 gardent leur contenu, et chacune décide pour sa famille la clé `resident` de la table (colonne « résident » du
§ 17.3) : la console (2) gagne « Écrire » en `next` et « Arrêter et dire » en `now` ; les superviseurs (3) gardent `tm` par tour
(continuité `fresh`) et le Board Master devient candidat ; les conversations (4) deviennent le second cas résident, celui où le
Directeur attend le plus. Rien n'oblige une famille à devenir résidente : `resident` absent = un processus par tour, la parité.

| # | Famille | Fichiers touchés | Risque | Tests | Critère de fin | Supprimé |
|---|---|---|---|---|---|---|
| R0 | mesure (aucun changement de comportement) | `sessions.py` (événements `session.told` à l'écriture d'un message, `session.delivered` à son tour, `waited_s`), `bin/lib/` un script de mesure qui lit `runtime/tell/*/sent/`, `runtime/sessions/` et `memory/log/cards/` | faible | `test_sessions.py` (deux événements) | sept jours de référence : le délai médian et p90 entre l'acceptation d'un message et son tour, par famille | n/a |
| R1 | le mécanisme, éteint | `domain/resident.py` (nouveau), `repository/agent_host.py` (nouveau), `agent_runner.py` (champs de `Launch`, `Ref.host`, `ClaudeCli` résident), `agent_fake.py` (mode résident), `domain/run_reading.py` (le coût d'un tour = cumul − base, `usage` du tour), `sessions.py` (`tell(urgency=)`, les champs `process`, `cost_base_usd`, `carried` des runs, `Control.finish(turn=True)`), `identities.py` (`send(urgency=)`, `Sent.receipt`, `View.warm`), `session_life.py` (`Rule.resident`), `guildery.conf` (`RESIDENT=off`, `RESIDENT_MAX=4`, `INTERRUPT_GRACE_S=10`) | moyen (nouveau code de processus), nul en service (`RESIDENT=off`) | § 17.8 : R-D1 à R-D12 (domaine), R-I1 à R-I14 (service, `FakeAgent`) ; contrat de l'adaptateur sur un faux `claude` scripté (§ 17.8) ; les suites existantes vertes sans retouche | V1 vérifié avant d'écrire la tranche ; la suite verte avec `RESIDENT=off` et `on` | n/a |
| R2 | pilote : `card-<id>` résident | `session_life.DEFAULTS["card"]` (`resident.idle_minutes`), `guildery.conf` `RESIDENT=on` | moyen (une carte vivante) | C1-C12 de la tranche 1 verts tels quels avec `RESIDENT=on` ; R-C1 à R-C4 (§ 17.8) | sept jours : aucun message perdu, délai p90 sous la référence de R0, coût médian par carte livrée à ± 15 %, aucun hôte orphelin, aucun repli `fallback` non expliqué (§ 17.10) | n/a |
| 2 | `improve-<id>` (cartes classiques), la console v2 et le CLI | `identities.py` (+ `list`, `interrupt` ; `total_usd`), `_tick_land.py` (`improve-*` : `send`, `close` à `land.ok`), `_tick_cards.py` (plafond cumulé par `charter.total_usd` + grants : la charte redonnée avec le nouveau total), `api/cli/guildery.py` (`close <nom|run> --reason R [--drain]`, `ps --identities` ; `tell` → `send`, `stop` → `interrupt`, `spawn` → `send` avec `fresh=True` sans `--resume`), passerelle `guildery_gateway/sessions.py` et `commands.py` (l'état d'identité dans la fiche de session et de carte, `POST /api/session/close`, le refus `CLOSED` montré), `console2/` (bouton « Fermer », badge « fermée (raison) »), patch local du contrat | moyen (passerelle et console) | I25, `interrupt` ; CLI dans `tests/bin/` ; passerelle (pytest de `console2/gateway/tests/`) ; front (`node --test`) | un `improve-*` livré est fermé ; la console écrit, arrête et ferme par le module ; `_tick_cards` ne lit plus `CARD_BUDGET_USD` lui-même | `Sessions.tell`/`stop` appelés par la passerelle et le CLI ; le calcul de plafond cumulé de `_tick_cards` |
| 3 | superviseurs : `tm-*`, `boardmaster` ; la table et la relève | `operating/session-life.json` (nouveau, la table du § 8.2), `session_life.py` (`rules`, `rule_for`, `relieve_due`, `close_due`, `handoff`, `debrief`, état `relieving`), `identities.py` (relève, débrief, `close` par `tend`), `sessions.py` (garde `relieving` à la livraison de fin de run ; `Followups.ended` appelle un rappel `on_ended(name)` injecté par `Identities.for_tree` → `tend(name)`), `supervision.py` (`wake` → `send`), `_tick_supervise.py` (`hung` → `interrupt`), `_tick_postmortem.py` (fermeture `retired` au scellé, ou à la retraite si `SUP_PM_TM=off`), `supervise_verbs.py` (`tell` → `send(sender="taskmaster")`, `stop` → `interrupt`) | moyen (le Board Master change de continuité) | D13-D17, I22-I24, I26 ; `test_supervisor_runtime.py`, `test_tick_supervise.py` verts | un `tm-*` retiré est fermé ; le Board Master a une génération par jour au plus, sa relève passe par un débrief, son coût par réveil est mesuré une semaine (comparé aux sept jours d'avant) | « never a resume » codé dans `wake` (devient la règle `tm` de la table) |
| 4 | tours de conversation | `converse.py` (`turn` → `send(invite, charter(senders=("engine",), model, effort, run_budget), fresh=…)`), `_converse.py` (`why_not_resumed` supprimé : la règle `@`), `guildery.conf` (`CONVERSE_RESUME_*` lus comme défaut de la table, puis retirés), `_followups.py` (avertissement de contexte inchangé) | moyen (le Directeur attend ces réponses) | les tests de `converse` existants verts ; un tour lourd → `relieved` avec la raison dite (la ligne `fresh session (…)`) | `Converse._previous` et `bin/lib/converse-resume.sh` sans appelant | `_previous`, `why_not_resumed` |
| 5 | release : `release-manager-<v>`, `grill-`, `grill-judge-`, `release-review-`, `straighten-`, `sync-`, `postmortem-<v>`, `shaper-*` | `bin/release-watch` (plus de `--resume prev` : `bin/guildery send release-manager-<v> …`), `bin/lib/release_steps.py` (`spawn` → `bin/guildery send <étape>-<v>`), `bin/grill`, `bin/postmortem` ; `publication.py` (release « en ligne » ou archivée → `close(…, "subject-gone")` de ses identités) | moyen (scripts legacy non portés) | `tests/test_release_*` verts ; une release archivée ferme ses identités | aucun `--resume` dans `bin/` | `prev`/`--resume` de `bin/release-watch` |
| 6 | chantiers : `build-`, `deps-`, `review-` et la file de démarrage | `_build.py`, `_work.py` (`send` avec charte), `_spawn_queue.py` (une entrée nomme l'identité ; `Control.drain` → `tend(<nom>)`), `sessions.py` (`open(hold_only=True)` : la file de l'identité garde le message au lieu de créer une entrée), `bin/sweep` (PR fusionnée ou fermée → `close`) | élevé (le pipeline produit) | `test_sessions_queue.py`, `test_spawn_drain.py`, `tests/test_auto_lots.py` verts ; ordre FIFO préservé | aucun démarrage de chantier hors `Identities` | le rejeu par `bin/guildery spawn <argv>` des entrées de la file |
| 7 | entretien ponctuel : `governor` (ops), `committee`, `brief-*`, `compact-*`, `summary-<v>`, `demo-*`, `qa-e2e` | `_tick_gate.py`, `converse.py` (`committee`, `brief`), `_compact.py`, `release_summaries.py` (`read(wait_s=…)`), le prompt du governor (« `bin/guildery send` » au lieu de « spawn … --resume ») | faible | tests existants verts | aucun appel à `Sessions.open` dans `service/` hors `identities.py` | les `["spawn", …]` de ces modules |
| 8 | cloud | `identities.py` (`where="cloud"`), `_cloud.py` (appelé par le module) | faible | I21 ; `test_sessions_cloud.py`, `test_sessions_improve_cloud.py` verts | un builder cloud se ferme | `Sessions.open(cloud=…)` hors module |
| 9 | éphémère : `aside` | `repository/agent_runner.py` (`Launch.persist`, `Launch.fork`, champs seulement ; `FakeAgent` les garde), `supervise_verbs.py` (`aside` → `send` + `read(wait_s=180)`), `repository/side_ask.py` supprimé si plus d'appelant | faible ; à ne faire que si le coût des questions de côté doit entrer dans le ledger des runs | `test_supervise_verbs.py` (aside) vert | les questions de côté sont des runs comptés | `side_ask.py`, `side_ask_fake.py` |
| 10 | démotion de `Sessions` | `service/sessions.py` → `service/_runs.py` (`Runs`), sa garde et ses mots-clés temporaires retirés (l'identité est toujours connue), `api/cli/guildery.py`, la passerelle (`Identities.for_tree` à la place de `Sessions.for_tree`), `tests/test_architecture.py` (`VERB_EXCEPTIONS` : l'entrée `service/sessions.py:Sessions` retirée), `operating/architecture.md` § 3.3 et § 7 | moyen (beaucoup de lecteurs de `list(settle=False)`) | toute la suite | `Identities` seul module public de session ; `test_architecture` vert sans l'exception | `Sessions` public, `TELL_SENDERS` dupliqué, la garde de coexistence |

Lecteurs de runs (`Ledger`, `supervision.scan`, `card_dag`, `Talk`) : ils lisent des **runs**, pas des identités ; à la tranche 10 ils
passent par `Identities.read(name).last` ou, pour les coûts, gardent `Ledger` qui lit `runtime/sessions/` directement (inchangé).

## 17. Processus résident (addendum, 2026-11-06)

**Ce que l'addendum tranche.** Un processus `claude` résident par identité ouverte et active, pour les rôles que la table marque
`resident` ; tenu par un **hôte détaché par identité** (pas un démon) ; `send(urgency="next")` par défaut, `"now"` pour couper,
`"later"` pour attendre la fin du tour ; un tour reste un run (`runtime/sessions/<run>.json`) ; le processus est un cache, sa perte
ne coûte au plus que le tour en cours ; pilote : les cartes `card-<id>`, après une tranche de mesure et une tranche « mécanisme
éteint ». **La porte V1 est franchie** (essai du 2026-11-06, voir « Résultat de V1 » ci-dessous) : `next` est lu entre deux appels
d'outils, dans le même tour.

### Résultat de V1 (2026-11-06, autorisé par le Directeur, session surveillée)

Protocole : `claude -p --input-format stream-json --output-format stream-json --verbose --replay-user-messages --model haiku
--tools Read --allowedTools Read --max-budget-usd 0.30 --no-session-persistence`, un seul processus, six petits fichiers à lire
un par un (« un appel Read par fichier »). Un second message est envoyé 3,5 s après le début, pendant la lecture. Script :
`scratchpad/v1/run.py` (argument `next` ou `later`). Le coût total des trois essais est de l'ordre du centime.

| Priorité | Ce qui s'est passé | Un seul tour ? | « ANANAS » dans la réponse finale ? |
|---|---|---|---|
| `next` (essai 1) | message envoyé à 3,5 s, rejoué à 4,3 s, juste après le résultat de `f3` et avant l'appel de `f4` | oui, un seul `result`, `num_turns` = 7 | lu pendant le tour (le texte final est tronqué dans ce relevé) |
| `next` (essai 2) | envoyé à 3,5 s, rejoué à 3,6 s, entre `f2` et `f3` | oui, `num_turns` = 7 | **oui** |
| `later` (témoin) | envoyé à 3,5 s ; les six lectures finissent, `result` à 11,2 s ; le message n'est rejoué qu'à 12,1 s | non : un second tour (`num_turns` = 1) | non dans le premier, **oui** dans le second |

Conclusions : (1) `next` injecte le message à la frontière entre deux appels d'outils, dans le même tour, et le modèle en tient
compte dans sa réponse ; (2) `later` se comporte comme l'ancien modèle (attendre la fin du tour) ; (3) le délai observé entre
l'envoi et la lecture est de 0,1 à 0,8 s, le temps que l'appel en cours se termine. **Limite non mesurée** : si l'outil en cours
dure longtemps (une commande de plusieurs minutes), la documentation dit que le message est lu « dès que ces appels d'outils
sont terminés » ; il attend donc la fin de cet appel. Seul `now` coupe. À mesurer avec un outil lent (V1b, `Bash` interdit
ici sans l'accord du Directeur ; un `Read` sur un très gros fichier ne suffit pas).

### 17.1 Vérifié, déduit, à vérifier

Toutes les sondes : Claude Code 2.1.318, `claude -p --input-format stream-json --output-format stream-json --verbose
--replay-user-messages --model haiku --tools ""`, `--max-budget-usd 0.30` sauf mention, une ou deux phrases courtes ; aucune n'a
d'outil. Ligne d'entrée : `{"type":"user","message":{"role":"user","content":[{"type":"text","text":"…"}]}}` (+ `uuid`,
`priority` quand indiqué). Scripts : `probe.py`, `probe2.py`, `probe3.py`, `probe4.py` et `midrun.py` dans le scratchpad de la
session de conception (non versionnés ; le protocole ci-dessous suffit à les refaire). Coût total des sondes : moins de 0,02 $.

**Vérifié par essai**

| # | Protocole | Résultat réel |
|---|---|---|
| S0 | (essai du brief) message 1 long à t=0, message 2 à t=4 s sans `priority` | le tour 1 finit normalement (13,6 s, un `result`) ; le message 2 est traité **après**, comme un second tour du même processus, resté vivant (nouveau `system/init`) |
| S1 | processus A `--session-id S` : « retiens GIRAFE-42 » ; stdin fermé ; processus B `--resume S` **en flux d'entrée** : « quel mot ? », puis un second message dans B | A sort en 0 ; B répond `GIRAFE-42`, puis le second tour aussi ; `session_id` identique partout. **`--resume` + stream-json marche** |
| S2 | message long, puis à t=3 s un message `priority:"next"` avec `uuid` U | à t=3,0 s un événement `command_lifecycle {command_uuid: U, state: "queued"}` (**accusé immédiat**) ; sans appel d'outil, le message attend la fin du tour (13,7 s), puis `started`, rejoué avec **notre uuid U** (`--replay-user-messages`), répondu, `completed` (16,7 s) |
| S3 | message long, puis à t=3 s la ligne brute `{"type":"control_request","request_id":"req-int-1","request":{"subtype":"interrupt"}}` | aussitôt `{"type":"control_response","response":{"subtype":"success","request_id":"req-int-1","response":{"still_queued":[]}}}`, une ligne `user` « [Request interrupted by user] », un `result` `error_during_execution` (`is_error` vrai, `total_cost_usd` 0) ; **le processus reste vivant** et traite normalement le message suivant. C'est le format du message de contrôle d'interruption, non documenté |
| S4 | message long, puis à t=3 s un message `priority:"now"` sans `origin` | à t=3,0 s `queued`, le tour 1 finit en `error_during_execution`, `started` ; le message est répondu à 4,2 s : **`now` = interrompre + ouvrir le tour suivant** |
| S5 | trois tours identiques courts dans un processus (`--session-id` imposé) | `--session-id` respecté ; `total_cost_usd` 0,000826 → 0,000911 → 0,000991 et `modelUsage` (inputTokens 2 → 4 → 6) sont **cumulés sur le processus** ; `usage` est **celui du tour** (out 38, 4, 4) |
| S6 | message long, stdin fermé à t=3 s | le tour **finit** (résultat complet à 9,1 s), puis le processus sort en 0 : fermer l'entrée est l'arrêt propre |
| S7 | `--max-budget-usd 0.0004`, quatre tours courts | tour 1 `success` (0,00028) ; tour 2 **va au bout et dépasse** (0,00057) puis `error_max_budget_usd` (« Reached maximum budget ($0.0004) », `result` nul) ; tours 3 et 4 refusés à coût nul ; processus vivant ; sortie 1 à la fermeture. Le plafond est vérifié **après** le tour |
| S8 | message long, SIGINT à t=4 s, puis un message | `result` `error_during_execution`, puis le processus **sort** (0) sans lire le message : SIGINT arrête le processus, pas seulement le tour |
| S9 | même session : stream-json (`--session-id S`) → `claude -p --resume S "…"` classique → stream-json `--resume S` | les trois se souviennent du mot ; même `session_id` : **les deux modes partagent une session**, le retour arrière ne perd pas la continuité |
| S10 | RSS du processus inactif 5 s après son tour (S9, A) | **214 616 kB** (≈ 210 Mo), sans enfant (sans outils ni MCP : avec, plus) |
| S11 | horodatages de S1 et S9 | `system/init` ≈ 0,6 s après le lancement, première réponse ≈ 1,3 s : **un démarrage par `--resume` coûte ≈ 1 s** |
| S12 | événements vus en tête de processus | `autocompact_state {enabled: true, effective_window: 980000, threshold: 901600, enforced: true, source: "model-default"}` (haiku, fenêtre 1 M) ; un `system/init` **par tour** ; `post_turn_summary`, `active_goal`, `rate_limit_event` |

**Vérifié par la documentation** (lue par un agent, non rejouée ici) : `priority` `"next"`/absent = lu dans le même tour dès que
les appels d'outils en cours sont finis, sinon tour suivant ; `"later"` = retenu jusqu'à la fin du tour ; `"now"` +
`origin:{kind:"human"}` (≥ 2.1.286) = le travail d'arrière-plan passe en fond et le message est lu dans le même tour ; `shouldQuery:
false` = retenu et fusionné au prochain ; `interrupt()` et ses reçus `still_queued`/`cancelled` (≥ 2.1.205), `cancel_queued`
(≥ 2.1.219) ; `--max-turns` par tour ; auto-compaction et `compact_boundary` ; SIGTERM sort en 143 sans résultat ; aucune limite de
durée documentée pour une session en flux.

**Déduit** (cohérent avec les essais, pas démontré) :
- un processus inactif ne fait aucun appel modèle (aucun événement pendant l'attente de S10 ; pas d'observation sur des heures) ;
- l'hôte mort, `claude` voit la fin de son entrée et finit son tour puis sort (S6), **à condition** que sa sortie soit un fichier, pas
  un tuyau (sinon il meurt de SIGPIPE) : c'est une exigence de conception (§ 17.2.1) ;
- un `system/init` marque le début d'un tour ; un tour se rattache à son message par l'uuid du rejeu ou du `command_lifecycle` ;
- un message écrit dans un processus **inactif** n'a pas d'événement `command_lifecycle` dans nos sondes (seuls les messages arrivés
  pendant un tour en ont) : son accusé est son rejeu (`user`, `isReplay`, notre uuid) ;
- un tour interrompu rapporte un coût nul : ses jetons sont peut-être facturés sans être rapportés (V8).

**À vérifier** (essais à faire ; ceux qui demandent un outil, en environnement sûr et **avec l'accord du Directeur** : un essai avec
outils a été refusé par le classifieur de sécurité ; jamais `--permission-mode bypassPermissions`, jamais un agent non surveillé) :

| # | Question | Protocole proposé | Bloque |
|---|---|---|---|
| **V1 (fait, voir ci-dessus)** | `next` est-il lu **entre deux appels d'outils** du même tour ? | surveillé, `--tools Read --allowedTools Read --permission-mode default`, dossier jetable de trois fichiers : « lis a.txt, puis b.txt, puis c.txt, résume » ; à la première lecture, un `next` « ajoute le mot ANANAS au résumé » ; attendu : un seul `result`, ANANAS dedans, `command_lifecycle started` avant le `result` | **R1 (porte)** |
| V2 | `now` + `origin:{kind:"human"}` : le tour continue-t-il en lisant le message ? | comme V1, `priority:"now"`, `origin` humain ; attendu : pas d'`error_during_execution` | le choix de `now` pour la console (§ 17.4) |
| V3 | ordre de la file interne quand `next`, `later` et sans priorité se mélangent | sans outils : un tour long, puis trois messages de priorités différentes à 1 s d'écart ; ordre des `started` | R1 (l'hôte n'envoie jamais `later`, § 17.5 ; à confirmer quand même) |
| V4 | `still_queued` non vide et le format de `cancel_queued` | sans outils : tour long, deux `next`, puis l'interruption S3 ; lire `still_queued` ; essayer `{"type":"control_request","request_id":…,"request":{"subtype":"cancel_queued"}}` (nom supposé) | `interrupt` doux (§ 17.5) ; repli connu : SIGTERM |
| V5 | un message `started` dont le tour meurt (SIGKILL de `claude`) : est-il dans la transcription après `--resume` ? | sans outils : tour long, SIGKILL à t=3 s, `--resume` en flux : « quel était mon dernier message ? » ; lire aussi la transcription (uuid) | la remise après panne (§ 17.6) |
| V6 | `claude` déduplique-t-il deux lignes de même `uuid` ? | sans outils : le même message deux fois, même uuid | l'idempotence (l'hôte la fait de toute façon) |
| V7 | un processus inactif pendant des heures : mémoire, connexion, jeton OAuth rafraîchi ? | sans outils : un tour, 6 h d'attente, un tour ; RSS toutes les 10 min | `idle_minutes` long (Question 3) |
| V8 | un tour interrompu est-il facturé ? | sans outils : interruption à t=5 s d'un long texte ; comparer `rate_limit_event`/quota avant et après, ou le coût d'un second tour identique | le ledger des tours interrompus |
| V9 | `compact_boundary` : forme, et un réglage pour désactiver l'auto-compaction (`autocompact_state.source` suggère qu'il existe) | sans outils, `haiku`, fenêtre réduite si un réglage le permet ; sinon lire la doc des réglages | § 17.7 (on l'accepte de toute façon) |
| V10 | deux processus sur la même session (un chaud, un `--resume` lancé à côté) | sans outils : A chaud, B `--resume S` ; qui écrit où | la garde « un seul hôte par identité » (§ 17.2.1) : on l'impose de toute façon |
| V11 | RSS avec les vrais réglages (outils, `bypassPermissions` des runs actuels, MCP éteint) | mesure passive sur l'hôte vivant, un run réel en cours (`ps -o rss`) : aucune session lancée pour l'essai | `RESIDENT_MAX` |
| V12 | une tâche Bash d'arrière-plan survit-elle d'un tour à l'autre, et `GUILDERY_SESSION_ID` y est-il celui du lancement ? | surveillé, avec V1 | le ramassage (§ 17.6) |

### 17.2 Le modèle

Un **processus résident** par identité **ouverte et active** dont la règle dit `resident`. Il naît au premier tour qui part (un
`send` à une identité froide), vit tant que des tours arrivent, et meurt :
- seul, après `idle_minutes` sans tour ni message en vol (l'hôte ferme l'entrée : S6, arrêt propre) ;
- à la fermeture (`close`), à la relève (`relieve` : l'ancien processus est fermé, un neuf naît sur une nouvelle session Claude), à
  l'éviction (`RESIDENT_MAX` atteint : le plus anciennement actif des inactifs), au plafond (`error_max_budget_usd`), en panne.

L'identité ne change pas de nature : elle reste durable, son fichier reste la vérité, sa continuité vit dans la transcription (la
session Claude), sa file dans `runtime/tell/<session>/`. Le processus est un **cache chaud** : le perdre, c'est revenir à la
situation d'aujourd'hui (le tour suivant part par `--resume`, ≈ 1 s, S11). C'est ce qui rend la résidence sûre : tout ce qui
survit à un redémarrage survit déjà.

**Qu'est-ce qu'un run maintenant ?** Toujours un **tour** : un enregistrement `runtime/sessions/<run>.json` par `result` du flux,
créé quand le tour part (par `Sessions.open` pour un tour admis, par l'hôte pour un tour porté), réglé à son `result`. Le schéma
gagne trois clés seulement : `process` (l'id de l'hôte ; absente hors résidence), `cost_base_usd` (le coût cumulé du processus au
début du tour : le coût du tour est `total_cost_usd − cost_base_usd`, S5), `carried: true` (un tour porté). Les lecteurs actuels
(console, passerelle, `Ledger`, `supervision.scan`, `card_dag`, `bin/lib/factory.py`) lisent des runs comme avant : un tour a son
`status`, son coût (le sien, jamais le cumul), son résultat, son flux (`runtime/logs/<run>.jsonl`, que l'hôte découpe tour par
tour). Le processus a son propre fichier, **hors** de `runtime/sessions/` pour que personne ne le compte : `runtime/hosts/<h>.json`
(`name`, `session`, `pid` de l'hôte, `claude_pid`, `opening_run`, `started_at`, `last_turn_at`, `turns`, `cost_total_usd`, `socket`,
`idle_s`), et son flux entier `runtime/logs/host-<h>.jsonl` (la source d'où l'on redécoupe les tours si l'hôte meurt).

`GUILDERY_SESSION_ID` d'un processus résident = l'id de son **premier** run (`opening_run`), fixé au lancement pour toute la vie du
processus (un environnement ne change pas en cours de route) : `switches.supervisor_caller` et `supervise_verbs` lisent cet
enregistrement et y trouvent le bon rôle ; le ramassage cherche cet id (§ 17.6).

#### 17.2.1 Qui possède le processus

| Critère | A. Démon `guildery-sessiond` (unité systemd, socket unique) | **B. Hôte détaché par identité** (`python -m guildery.repository.agent_host`, `setsid`, socket `runtime/hosts/<h>.sock`) | C. tmux (comme `guildery-responder`) |
|---|---|---|---|
| Survie au tick (oneshot, `KillMode=process`) | oui | oui (comme le superviseur de run d'aujourd'hui) | oui |
| Survie à `bin/land` et aux redémarrages d'unités | **non** : son code change à presque chaque atterrissage de `src/guildery/` ; le redémarrer ferme tous les processus (ils finissent leur tour, S6), ne pas le redémarrer fait tourner du vieux code | oui : un hôte garde le code de son lancement, le suivant prend le nouveau (comme un run aujourd'hui) | oui |
| Survie à un redémarrage de la machine | non (aucune) ; reprise par `--resume` | non ; idem | non ; idem |
| Complexité | un serveur concurrent (sélecteur, N tuyaux, N découpages), un point unique de panne, une unité de plus à juger dans `bin/land` | une boucle d'E/S par hôte (≈ 200 lignes : une socket, un fichier, un tuyau), la logique pure dans `domain/resident.py` ; les pannes restent locales à une identité | un terminal interactif à piloter par `send-keys` : pas de flux structuré, pas d'accusés |
| Testabilité | le service par `FakeAgent` ; le démon, un serveur à tester en bloc | le service par `FakeAgent` ; `domain/resident.py` par table ; l'hôte par un contrat sur un faux `claude` scripté (§ 17.8) | mauvaise |
| Ramassage (`reap` par `GUILDERY_SESSION_ID` dans le cgroup du superviseur) | un cgroup unique et propre (`systemctl --user stop` nettoie tout) | inchangé : l'hôte est dans le cgroup de qui l'a lancé (le tick, la passerelle, le CLI), exactement comme aujourd'hui ; `_reap_candidates` marche tel quel | inchangé |
| Observabilité | un journal unique | `runtime/hosts/<h>.json` + `host-<h>.jsonl` + un journal `runtime/logs/host-<h>.log` ; `View.warm`, `bin/guildery ps --identities` | `tmux attach` |
| Plafond `RESIDENT_MAX` | naturel (un compteur en mémoire) | compté sur `runtime/hosts/*.json` dont le pid vit, sous le verrou `runtime/hosts/admit.lock` | idem B |

**Tranché : B.** Elle prolonge un mécanisme qui marche déjà (le superviseur détaché de `agent_runner._supervise`, ses rappels
`_finish` et `_watch`, son `.rc`) au lieu d'en créer un ; elle survit à `bin/land`, ce que A ne peut pas faire sans faire tourner du
vieux code ; une panne ne touche qu'une identité. Le coût de B (pas de vue centrale) se paie par des fichiers d'état lisibles, que
`tend` parcourt chaque minute.

Exigences de l'hôte : la sortie de `claude` va dans un **fichier** (`host-<h>.jsonl`), que l'hôte lit en le suivant (jamais un tuyau
de sortie : la mort de l'hôte ne doit pas tuer `claude`) ; l'entrée est un tuyau que seul l'hôte tient ; **un hôte par identité**
(verrou `runtime/identities/<nom>.lock` tenu pendant le lancement, refus d'un second si `runtime/hosts/<h>.json` a un pid vivant) ;
la socket est créée `0600` dans un dossier `0700` ; son chemin est court (`AF_UNIX` : 108 octets) ; SIGTERM au groupe de l'hôte tue
aussi `claude` (même groupe, comme aujourd'hui).

### 17.3 La règle par rôle

`operating/session-life.json` (§ 8) gagne une clé facultative par rôle, valide seulement avec la continuité `resume` (sur `fresh`
ou `ephemeral` : une faute, le fichier refusé en entier, comme `relieve`) :

```json
"card": {"continuity": "resume", "resident": {"idle_minutes": 10}, "relieve": {"context_tokens": 600000}, "close": {"idle_days": 30}}
```

Absente : un processus par tour (la parité). Avant la tranche 3 (le fichier), la valeur vit dans `session_life.DEFAULTS`, comme
`continuity` en tranche 1. `guildery.conf` : `RESIDENT=off|on` (l'interrupteur général, `off` jusqu'au pilote), `RESIDENT_MAX=4`
(processus chauds en même temps, ≈ 1 Go à 210 Mo chacun), `INTERRUPT_GRACE_S=10`, `RESIDENT_ACK_S=5`.

| Clé | Résident | `idle_minutes` | Pourquoi |
|---|---|---|---|
| `card` | **oui (pilote, R2)** | 10 | un tour de carte dure longtemps et reçoit des réponses du Directeur et des refus de `bin/land` pendant qu'il travaille : c'est là que « le message attend la fin du run » coûte le plus |
| `@` (conversations) | oui, tranche 4 | 15 | le Directeur attend ces réponses ; il écrit par rafales |
| `@gov`, `tm`, rôles `fresh` / `ephemeral` | impossible | n/a | une génération neuve par tour : rien à garder chaud |
| `boardmaster` | non pour l'instant | n/a | un réveil court par heure : garder 210 Mo une heure pour gagner ≈ 1 s ne paie pas ; à revoir avec la tranche 3 si ses réveils s'allongent |
| `improve`, `build`, `deps`, `release-manager` | décidé par leur tranche | n/a | même raisonnement que `card` ; après le pilote |

Pourquoi des durées courtes : un processus chaud entre deux tours ne fait gagner que le démarrage (≈ 1 s, S11) ; le cache de prompt
est du côté du serveur et vaut aussi pour un `--resume`. La valeur de la résidence est **pendant** le tour (l'injection) ; hors tour,
le processus est presque un coût (mémoire). Une durée longue est une question au Directeur (Question 3).

### 17.4 L'interface : six verbes, `send(urgency=…)`

```python
URGENCIES = ("next", "now", "later")                       # domain/session_life.py

def send(self, name: str, text: str, *, sender: str = "engine", charter: Charter | None = None, awaited: bool = False,
         fresh: bool = False, key: str = "", urgency: str = "next") -> Sent: ...

@dataclass(frozen=True)
class Sent:                         # champs ajoutés à la fin, avec défaut : les appelants de la tranche 1 ne changent pas
    outcome: str                    # started | resumed | relieved | queued | held   (inchangé)
    name: str
    run: str = ""
    generation: int = 0
    duplicate: bool = False
    cause: str = ""
    reason: str = ""
    receipt: str = ""               # (§ 17) queued | started : ce que le processus chaud a accusé ; "" : dans la file de la Guildery
    cut: str = ""                   # (§ 17) urgency="now" : le run (le tour) coupé

@dataclass(frozen=True)
class View:                         # ajoutés : warm: bool = False, process: str = "" (l'id de l'hôte)
```

**`urgency` remplace-t-il `awaited` ? Non.** Ce sont deux axes : `awaited` dit **qui attend** (un tour qui part pour ce message lève
l'allure et la file, jamais PAUSE ni l'arrêt dur) ; `urgency` dit **quand un tour qui travaille le lit**. Les fusionner obligerait
un relais de réponses (attendu, mais qui ne doit rien couper) à choisir entre deux mensonges. Les deux restent, et `awaited=False`
garde son défaut.

Les **issues** ne changent pas de nom ni de sens pour l'appelant ; seul le chemin diffère :

| Situation | Un processus par tour (aujourd'hui) | Résident |
|---|---|---|
| aucun run | `started` | `started` (hôte et processus neufs) |
| inactive | `resumed` | `resumed` : un tour dans le processus chaud (`receipt="started"`), ou un hôte neuf par `--resume` |
| relève due | `relieved` | `relieved` : l'ancien processus fermé (EOF), un neuf sur une nouvelle session |
| un tour travaille, `next` | `queued` (lu à la fin du run) | `queued`, `receipt="queued"` : écrit dans le tour, lu après ses appels d'outils en cours (V1) |
| un tour travaille, `later` | `queued` | `queued`, `receipt=""` : dans la file de la Guildery, livré par `tend` à la fin du tour |
| un tour travaille, `now` | le run arrêté (`Sessions.stop`) puis repris avec le message : `resumed`, `cut=<run>` | `resumed`, `cut=<tour>`, `receipt="started"` (S4) |
| une garde refuse | `held` | `held` |

`queued` veut donc toujours dire « aucun tour neuf n'est parti pour ce message ; le tour en cours le lira », et `held` « accepté,
mais aucun tour ne le lira tant que la garde refuse ». Un appelant qui veut savoir si le processus l'a déjà en main lit `receipt`.

**Gardes de l'injection.** Écrire dans un tour qui travaille revient à la reprise de fin de run d'aujourd'hui, sans le processus
neuf : mêmes gardes **sauf** celles qui comptent les départs (pool, file des chantiers, allure : le tour est déjà admis). La garde
de fermeture (§ 10), PAUSE, l'arrêt dur, un quota inconnu et les drapeaux qui tiennent le rôle (NO_IMPROVE pour `card-*`) retiennent
aussi l'injection : le message reste en file (`held`), le tour en cours finit sans lui. **Arrêter est toujours permis, parler non** :
un `now` sous PAUSE coupe le tour et le message reste `held`.

**Qui peut couper.** `urgency="now"` : `sender` `director` (la console) ou `engine` quand l'appelant l'a décidé (aucun appelant
actuel) ; un superviseur (`taskmaster`, `boardmaster`) → 2 « un superviseur ne coupe pas un tour : `supervise stop` », qui reste
gardé par ses propres règles (`supervise_verbs`). Défaut partout : `next`.

**Tour porté.** Un `next` arrivé quand le tour n'a plus d'appel d'outil ouvre de lui-même un tour (S0, S2). L'hôte l'enregistre
(`carried: true`, rattaché par l'uuid) ; il ne repasse pas les gardes de départ (il continue un tour admis ; il est payé et compté
dans le ledger comme un run). Ce n'est pas une porte dérobée : il ne naît que d'un message qui a passé les gardes de l'injection.

**`interrupt(name, by, reason)`** : chez un résident, l'interruption douce (S3) : le tour finit en `stopped`, le processus reste
chaud, l'activité devient `interrupted` (`tend` ne la réveille pas, comme au § 4.4). Les messages que le processus avait accusés
mais pas commencés (`still_queued`) sont annulés (`cancel_queued`, V4) et rendus à la file de la Guildery ; tant que V4 n'est pas
vérifié, ou si le processus ne répond pas dans `INTERRUPT_GRACE_S`, l'interruption passe au SIGTERM du groupe de l'hôte (le
processus refroidit, les messages `inflight/` reviennent à la file : le comportement d'aujourd'hui). **Jamais SIGINT** : il arrête
le processus entier (S8).

**`close`** : `drain=False` : interruption douce puis fin du processus (EOF, puis SIGTERM après la grâce), messages en vol rendus
dans `Closed.unsent` avec ceux de la file ; `drain=True` : plus rien n'est accepté, le processus finit le tour et ce qu'il a accusé,
puis l'hôte ferme l'entrée ; `tend` finit la fermeture. **`tend`** gagne trois décisions : un hôte inactif au-delà de deux fois
`idle_s` (il aurait dû s'arrêter seul) → EOF ; un hôte d'une identité `closed` → arrêté (`stop-stray` étendu) ; un hôte mort avec
des messages `inflight/` → rendus à la file, puis livrés comme toute file (un hôte neuf par `--resume`). **`read`**, **`list`** :
`View.warm`, `View.process` en plus.

Toujours six verbes ; `send` gagne un mot-clé. Le port gagne trois champs de `Launch` et un de `Ref` (§ 6) ; `Sessions.tell` gagne
`urgency=` ; `Control.finish` gagne `turn=True` (un tour fini sans fin de processus : pas de ramassage, la marque de pool du tour
rendue) : des mots-clés, aucun verbe, `VERB_EXCEPTIONS` intact.

### 17.5 Livraison, accusés, ordre

1. `Identities.send` accepte le message comme aujourd'hui (verrou d'identité, clé, file `runtime/tell/<session>/<stamp>.md`) ; son
   en-tête gagne `uuid:` (`uuid5(<espace Guildery>, "<nom>/<key>")` quand une `key` est donnée, sinon un uuid4) et `urgency:`.
2. Un tour travaille dans un processus chaud et l'urgence est `next` ou `now` : `Sessions.tell(..., urgency=)` → `runner.send(session,
   Launch(resident=True, urgency=…, id=<uuid>))` → la socket de l'hôte : `{"op":"send","uuid":U,"urgency":"next","file":"…"}`.
   L'hôte écrit la ligne `{"type":"user","message":…,"uuid":U,"priority":"next"}` et attend l'accusé au plus `RESIDENT_ACK_S` :
   `command_lifecycle` de `U` (`queued` ou `started`), ou le rejeu de `U` (processus inactif). Il répond
   `{"ok":true,"state":"queued"|"started"}` ; le fichier passe de la file à `inflight/` (`queued`) ou à `sent/` (`started`). Pas
   d'accusé, socket absente, hôte mort : le fichier reste dans la file, `Sent(outcome="queued", receipt="")`, `tend` réessaie.
3. `later`, ou aucun processus chaud : la file, livrée par le chemin d'aujourd'hui (`Followups.ended` → `_deliver`, qui passe par
   `Sessions.open(resume=…)` → `runner.send` : dans le processus chaud s'il vit, sinon un hôte par `--resume`).
4. L'hôte suit `command_lifecycle` : `started` d'un `inflight/` → `sent/` ; `completed` → rien (le `result` règle le tour).

**Idempotence.** La clé reste la vérité (§ 4.1, les 64 dernières) ; l'uuid déterministe la prolonge jusqu'au processus : l'hôte garde
les uuids écrits par le processus en cours et répond `duplicate` à une seconde écriture du même (V6 dira si `claude` le fait aussi).
**Ordre.** Sous le verrou de l'identité, les messages partent dans l'ordre d'acceptation ; l'hôte écrit en série ; il n'écrit
jamais de `later` (la Guildery le garde), ce qui évite la question de l'ordre entre priorités (V3). **Un lot**, comme
`_deliver_locked` : les messages en file au moment d'un départ partent en un seul message (sections `## <date> · <expéditeur>`,
superviseurs cités en `>`), inchangé. Un message injecté est un message seul, avec le même en-tête par expéditeur.
**Messages arrivés pendant une panne** : la socket ne répond pas, ils restent dans la file ; `tend` relance un hôte par `--resume` et
les livre en lot (§ 17.6).

### 17.6 Pannes et reprise

| Panne | Détection | Ce que deviennent le tour, les messages, le processus |
|---|---|---|
| `claude` sort en plein tour (code ≠ 0, plantage) | l'hôte (`waitpid`) | tour réglé `failed` (`lost_cause: "process exited mid-turn (rc N)"`) ; `inflight/` rendus à la file ; l'hôte appelle `_finish(<opening_run>, rc, <son pid>)` (ramassage, événement `session.process.ended {reason: "crash"}`) puis sort |
| `result` `error_during_execution` sans interruption demandée | l'hôte (le flux) | tour `failed` ; le processus continue (S3 : il survit) |
| `error_max_budget_usd` | l'hôte | tour réglé (`budget_exceeded`) ; le processus ne peut plus rien faire (S7) : EOF, `reason: "budget"` ; l'identité : plafond total atteint → `held` `SPENT`, sinon le tour suivant repart d'un hôte neuf |
| l'hôte meurt (SIGKILL, OOM) | `tend` / `Sessions.reconcile` : pid de l'hôte mort | `claude` finit son tour et sort (S6, sortie dans un fichier) ; `tend` redécoupe `host-<h>.jsonl` (`domain/resident.split`) : un tour qui a son `result` est réglé depuis le flux même sans `.rc` (règle nouvelle de `_refresh` pour un run qui a `process`), sinon `lost` comme aujourd'hui ; `inflight/` rendus à la file |
| redémarrage de la machine, des unités, `bin/land` | (aucune pour `bin/land` : les hôtes y survivent) ; au reboot, tout est mort | runs `running` → `lost` par `reconcile` (inchangé) ; les fichiers d'hôte morts nettoyés par `tend` (`reason: "lost"`) ; l'identité reste `open`, froide ; le message suivant repart par `--resume` |
| un tour coupé par la panne alors que son message était `started` | — | il est dans la transcription (V5) : il n'est pas renvoyé ; le run `failed` suit la politique de l'appelant d'aujourd'hui (les cartes : la relance `nudge-<run>`, deux au plus) |
| trois morts de processus en dix minutes | `tend` (les événements `session.process.ended`) | **repli** : l'identité repasse en un processus par tour jusqu'à sa génération suivante (`session.process.fallback`, ligne de `tick.log`) |

Pas de relance automatique sans message : un processus mort ne renaît qu'au tour suivant (un `send`, ou une file que `tend` livre),
comme une reprise aujourd'hui. **`reap`** : à la fin du **processus** (inactivité, fermeture, relève, panne), par
`GUILDERY_SESSION_ID=<opening_run>`, dans le cgroup de l'hôte ; un tour qui finit ne ramasse rien (un serveur lancé au tour 1 peut
servir au tour 2 ; V12). La marque de pool, elle, suit le tour. **`Sessions.reconcile`** : `lost` garde son sens (un run `running`
dont le processus porteur a disparu sans laisser de résultat). **Événements** : `session.process.started {name, process, session,
resumed}`, `session.process.ended {name, process, reason: idle|closed|relieved|evicted|budget|crash|lost, turns, cost_usd}`,
`session.process.fallback`, `session.compacted`, et ceux de R0 (`session.told`, `session.delivered {waited_s}`).

### 17.7 Budget, contexte, mémoire, pool

- **Coût d'un tour** : le flux donne un `total_cost_usd` et un `modelUsage` **cumulés sur le processus**, et un `usage` **du tour**
  (S5). L'hôte inscrit `cost_base_usd` au départ du tour ; `run_reading` règle le tour avec `cost = total − base` et l'`usage` du
  `result` (un paramètre `base` de `summarize`, pur). Le `Ledger` additionne des runs : aucun double compte.
- **`run_budget_usd`** (le plafond d'un tour) : `--max-budget-usd` ne peut plus le porter (il cumule, et ne se vérifie qu'après le
  tour, S7). L'hôte l'applique en cours de tour, avec l'estimation que `_watch` calcule déjà (`run_reading._price` sur l'`usage` des
  messages `assistant`) : au plafond, interruption douce, tour `budget_exceeded`. Dépassement au plus d'un appel modèle, mieux que
  `claude` lui-même (un tour entier, S7).
- **`--max-budget-usd` du processus** = ce qui reste de `charter.total_usd` (le plafond cumulé de l'identité) au lancement, sinon
  `RESIDENT_PROCESS_USD` (`guildery.conf`, 5 × `run_budget_usd` par défaut) : un garde-fou de `claude` derrière celui de l'hôte.
- **La relève devient « fermer le processus, en ouvrir un neuf »** : la règle (`relieve_due`) est lue au `send` suivant, toujours
  paresseuse ; relève due → l'ancien processus reçoit le débrief s'il y en a un (un dernier tour, chaud), puis EOF ; le neuf naît
  sur une nouvelle session avec la note de relève (§ 4.1, `handoff`). Une relève n'est jamais faite en plein tour.
- **Compaction automatique : acceptée, lue, jamais compté sur elle.** Elle est active par défaut (S12 : seuil 901 600 jetons sur
  une fenêtre de 1 M) ; les seuils de relève (150 k à 600 k) passent bien avant. Si elle arrive (un tour démesuré), l'hôte lit
  `compact_boundary` (V9), marque le tour `compacted`, émet `session.compacted`, et la relève devient due au `send` suivant
  (`why: "compacted"`) : une transcription compactée a perdu ce qu'une note de relève dit explicitement. La désactiver ôterait le
  filet de sécurité d'un tour unique trop gros : non.
- **Mémoire** : ≈ 210 Mo par processus inactif (S10, sans outils ; V11 avec les vrais réglages). `RESIDENT_MAX=4`. Au plafond, le
  plus anciennement actif des inactifs est fermé (`evicted`) ; si tous travaillent, le tour part **par run** (non résident) : le
  plafond ne refuse jamais un tour. **Coût en modèle d'un inactif** : nul (déduit).
- **Pool** (`POOL_MAX`, `IMPROVE_MAX`) : compte les **tours actifs**, pas les processus. La marque (`runtime/pool/improve/…`) est
  prise au départ d'un tour admis (comme aujourd'hui, par `Sessions.open`), au nom du tour, et rendue à sa fin par
  `Control.finish(turn=True)` ; un tour porté reprend la marque du tour qui l'a précédé, sans la refuser. Un processus inactif
  n'occupe aucune place.

### 17.8 Surface de test

Le principe du § 11 tient : `Identities` sur un vrai `Sessions`, un vrai `StateStore` temporaire, le seul double `FakeAgent`,
l'horloge injectée ; **aucun vrai processus** dans les tests du service. `FakeAgent` gagne un mode résident, même API que
l'existante pour que les tests de la tranche 1 tournent dans les deux modes : un `Launch(resident=True)` ouvre un « processus » de
faux par session ; `send` à une session chaude enregistre le message dans `injected` (`(session, uuid, urgency, texte)`) au lieu d'un
lancement ; `finish(run)` finit le **tour** et laisse le processus chaud ; `vanish(run)` tue le processus en plein tour ; nouveaux
gestes du script : `absorb(uuid)` (le tour en cours lit le message injecté), `carry(uuid)` (le message ouvre un tour porté),
`idle_exit(session)`, `refuse_ack(session)` (l'hôte ne répond pas), `cumulative(session, usd)` (le coût cumulé du flux).

| # | Domaine (`test_resident.py`, sans fichier) | Attendu |
|---|---|---|
| R-D1 | `split` d'un flux de trois tours (S5 rejoué en lignes) | trois tours, chacun avec son `result`, ses coûts `total − base` (0,000826, 0,000085, 0,000080) et son `usage` |
| R-D2 | `on_event` : `command_lifecycle queued/started/completed` de U | les actions « inflight U », « sent U », rien |
| R-D3 | rejeu `user` de U sans lifecycle (processus inactif) | « sent U » |
| R-D4 | `result error_during_execution` après une interruption demandée / sans | tour `stopped` / `failed` |
| R-D5 | `error_max_budget_usd` | tour réglé `budget_exceeded`, action « EOF » |
| R-D6 | coût estimé d'un tour au plafond `run_budget_usd` | action « interrompre » une fois |
| R-D7 | inactivité `idle_s` atteinte, rien en vol / un message en vol | « EOF » / rien |
| R-D8 | flux tronqué (l'hôte mort) : dernier tour sans `result` | ce tour `lost`, les précédents réglés |
| R-D9 | `compact_boundary` | tour `compacted` |
| R-D10 | `rules` : `resident` sur `fresh` ; `idle_minutes` 0 ou négatif | fautes |
| R-D11 | uuid déterministe : même `(nom, key)` | même uuid |
| R-D12 | trois morts en dix minutes | repli |

| # | Service (`test_identities_resident.py`, `RESIDENT=on`) | Attendu |
|---|---|---|
| R-I1 | premier `send` d'une carte | `started` ; un lancement `resident`, un fichier d'hôte, `View.warm` |
| R-I2 | `send` pendant un tour (`next`) | `queued`, `receipt="queued"`, `injected` contient U ; aucun lancement ; fichier dans `inflight/` |
| R-I3 | puis `absorb(U)`, `finish` | un seul run ; fichier dans `sent/` ; processus chaud |
| R-I4 | `send` pendant un tour, puis `carry(U)` | un second run `carried: true`, coût = cumul − base |
| R-I5 | `send(urgency="later")` pendant un tour, puis `finish` | `queued`, `receipt=""` ; à la fin, un tour dans le processus chaud porte le message |
| R-I6 | `send(urgency="now", sender="director")` pendant un tour | `resumed`, `cut` = le tour, tour `stopped` ; `taskmaster` + `now` → 2 |
| R-I7 | `send` à une identité chaude inactive | `resumed`, `receipt="started"`, **aucun lancement** |
| R-I8 | `refuse_ack` | `queued`, `receipt=""`, message dans la file ; `tend` réessaie |
| R-I9 | PAUSE pendant un tour, `send` `next` ; `now` du Directeur | `held` ; le `now` coupe le tour et reste `held` |
| R-I10 | `vanish` en plein tour avec un message `inflight/` ; `tend` | tour `failed`, message rendu à la file, puis livré par un hôte neuf `--resume` |
| R-I11 | `idle_exit` puis `send` | `resumed` par un lancement `send` (`--resume` de la même session) |
| R-I12 | `close(drain=False)` chaud avec un message en vol | `Closed.unsent` le contient ; processus fermé ; `reap` par `opening_run` |
| R-I13 | `RESIDENT_MAX=1`, deux identités | la seconde évince la première inactive ; si la première travaille, la seconde part par run |
| R-I14 | `interrupt` chaud | tour `stopped`, processus chaud, `tend` ne livre rien ; le `send` suivant repart avec la file |

Appelants (R2) : les tests C1-C12 de la tranche 1, **inchangés**, passent avec `RESIDENT=on` (le fixture choisit le mode) ; plus R-C1
(une réponse du Directeur pendant un tour de carte est injectée, pas mise en attente de fin), R-C2 (« landed » puis `close(drain=True)`
sur un processus chaud : le tour finit, EOF, `tend` ferme), R-C3 (une carte fermée : son hôte arrêté par `tend`), R-C4 (`supervise
tell` d'un maître de tâches pendant un tour : `next`, jamais `now`).

L'**adaptateur** (`agent_host.py`, `ClaudeCli` résident) a son test de contrat à part, dans `tests/repository/` : un faux `claude`
scripté (un script Python qui parle stream-json comme S0-S8 : `system/init`, rejeu, `command_lifecycle`, `result`, `control_response`)
lancé par l'hôte ; c'est un processus, mais pas un agent, sans réseau, hermétique. Le même contrat se rejoue à la main contre le
vrai `claude` (`--tools ""`, haiku) avant R2.

### 17.9 Compatibilité : ce que devient le code actuel

| Aujourd'hui | Devient |
|---|---|
| `ClaudeCli.start/send` → `_supervise` (un processus par run) | inchangé hors résidence ; `Launch.resident` → `agent_host` (un hôte qui lance `claude` en flux d'entrée et sert ses tours) |
| `agent_runner._supervise`, `.rc`, `_watch`, `_finish` | inchangés pour les runs ; l'hôte écrit un `.rc` par tour et appelle `_finish(<tour>, rc, turn=True)` à chaque `result`, `_finish(<opening_run>, rc, <pid de l'hôte>)` à sa propre fin ; `_watch` n'est plus lancé à côté (l'hôte surveille lui-même) |
| `Followups.ended` (à la fin d'un run) | appelé à la fin de chaque **tour** ; son `_deliver` livre la file (`later`, ce qui n'a pas pu être injecté) dans le processus chaud par `Sessions.open(resume=…)` → `runner.send` |
| `runtime/tell/<session>/` | toujours la file de la Guildery ; gagne `inflight/` (accusé `queued` par le processus, pas commencé) ; en-tête `uuid:`, `urgency:` ; la puce de la console compte la file (pas `inflight/`, que le processus a en main) |
| `Sessions.tell` | `urgency=` (mot-clé) ; écrit dans le processus chaud quand un tour travaille |
| `Sessions.stop` | sur un tour résident : l'interruption douce, puis SIGTERM |
| tranche 1 : `Identities.send/read/close/tend`, `_tick_cards`, `_tick_land`, `supervise_verbs` | **aucun changement d'appel** : issues identiques, champs ajoutés avec défaut ; le relais des réponses (`answers-<n>`, `awaited=True`) part en `next` par défaut : lu pendant le tour au lieu d'après, c'est l'effet voulu ; la relance (`nudge-<run>`) ne vise qu'un tour fini : inchangée |

### 17.10 Migration, pilote, mesure, retour arrière

**Étrangleur par famille**, comme le module : l'interrupteur `RESIDENT` et la clé `resident` d'une règle ; un rôle sans la clé ne
voit aucune différence. Les deux modes partagent la session Claude (S9) : une identité passe de l'un à l'autre à n'importe quel
tour.

**Pilote : `card-<id>`.** Pourquoi : la tranche 1 en a fait des identités (le chemin `send` existe, testé par C1-C12) ; c'est la
famille où le message attend le plus longtemps la fin d'un run (un tour de carte travaille des dizaines de minutes) ; elle est
tenue par NO_IMPROVE et ne touche ni le produit ni les chantiers ; une panne y coûte une relance que `_tick_cards` sait déjà faire.
Un rôle « moins critique » aurait été préférable s'il en existait un qui reprend sa session : les candidats (`summary`, `aside`,
`review`, `compact`) sont `fresh` ou `ephemeral`, où la résidence n'a pas de sens ; `release-manager` touche les releases du
produit, plus critique que les cartes.

**Mesure avant de basculer (R0).** `memory/log/events/` n'enregistre aujourd'hui ni l'acceptation ni la livraison d'un message :
seuls les fichiers le disent. La référence se calcule donc sur l'hôte vivant (la machine de conception n'a ni `runtime/` ni
`memory/log/` : rien n'a pu être mesuré ici) : pour chaque fichier de `runtime/tell/<s>/sent/` (son nom est l'instant d'acceptation,
à la nanoseconde), le délai jusqu'au `started_at` du premier run de la session `s` lancé après ; pour les cartes, en plus, le délai
entre une ligne `answer` du journal (`memory/log/cards/<id>`) et ce run (il compte la période du tick). R0 ajoute `session.told` et
`session.delivered {waited_s}` pour que la mesure d'après soit un simple `Ledger.events`. Sept jours de référence, médiane et p90 par
famille ; la cible du pilote : p90 des messages arrivés pendant un tour de carte sous la minute (la période du tick reste).

**Tranches** (§ 16) : **R0** mesure ; **R1** le mécanisme, éteint (`RESIDENT=off`), toute la surface de test, la porte V1 franchie
avant d'écrire ; **R2** `card` résident, sept jours ; puis la tranche 2 d'origine (la console : « Écrire » en `next`, « Arrêter et
dire » en `now`, après V2), la 3 (`boardmaster` à revoir), la 4 (conversations résidentes), etc.

**Retour arrière** : `RESIDENT=off` (tous) ou la clé `resident` retirée (un rôle) ; les hôtes vivants finissent leur tour et
s'arrêtent à l'inactivité (ou `tend` les ferme par EOF) ; le tour suivant part par run sur la même session. Aucune donnée à migrer.
Critères (n'importe lequel suffit pendant le pilote) :
1. **un** message accepté qui n'a été ni lu par un tour ni rendu par une fermeture (le contrôle : chaque `session.told` a son
   `session.delivered` ou son `unsent`) ;
2. des runs `lost` de cartes plus fréquents que deux fois la référence de R0 ;
3. le coût médian d'une carte livrée en hausse de plus de 15 % ;
4. un hôte orphelin (identité fermée ou absente) vu par deux passes de `tend` de suite ;
5. la mémoire des hôtes au-delà de 1,5 Go, ou un repli `fallback` sans cause comprise.

## 18. Questions pour le Directeur

1. **Les maîtres de tâches (`tm-*`) : garder « une session neuve à chaque réveil » (SUP-7) ou passer à la reprise avec relève ?**
   Le module sait faire les deux (une ligne de `operating/session-life.json`). Recommandation : livrer la tranche 3 en parité
   (`fresh`), mesurer une semaine le coût et la durée des réveils, puis passer `tm` en `resume` avec relève à 120 k tokens, 12 h ou
   20 tours et le mémo comme note de relève, si le coût par réveil baisse (le cache de prompt) sans que les réveils se dégradent.
2. **Une session fermée peut-elle être rouverte depuis la console ?** Recommandation : **non**. La fermeture reste terminale ; pour
   reprendre un travail fini, on ouvre une nouvelle carte (ou, pour une identité permanente, on ne la ferme pas). La console montre la
   raison de la fermeture et les messages rendus, et propose d'écrire dans le fil de la carte à la place.
3. **(§ 17) Combien de temps un processus reste-t-il chaud sans travailler ?** Les mesures disent qu'un processus chaud ne fait
   gagner qu'environ une seconde par tour hors tour (S11), pour environ 210 Mo de mémoire (S10) ; la vraie valeur est pendant le
   tour. Recommandation : **courte** : 10 min pour les cartes, 15 min pour les conversations, `RESIDENT_MAX=4` ; une identité
   « toujours chaude » seulement si vous en nommez une (le Board Master serait la seule candidate) et après V7 (un processus
   inactif pendant des heures).
4. **(§ 17) Qui peut couper un tour ?** Recommandation : par défaut tout message est `next` (lu dès que le tour le peut, sans rien
   perdre) ; seul vous, depuis la console, coupez (`now`, un bouton « Arrêter et dire » distinct de « Écrire ») ; les superviseurs
   jamais (ils gardent `supervise stop`, gardé par leurs règles) ; arrêter reste permis sous PAUSE, parler non.
5. **(§ 17) L'essai V1 avec un outil. FAIT et concluant** (voir « Résultat de V1 ») ; reste V1b (outil lent). Question d'origine : Il décide si la résidence vaut sa complexité (sans lui, elle n'apporte qu'environ une
   seconde par tour) ; il demande un outil, que le classifieur de sécurité a refusé à un agent seul. Recommandation : que vous le
   lanciez vous-même, ou l'autorisiez explicitement, en session surveillée, avec le seul outil `Read` sur un dossier jetable
   (`--permission-mode default --allowedTools Read`, jamais `bypassPermissions`), protocole du § 17.1 ; R1 ne commence qu'après.
