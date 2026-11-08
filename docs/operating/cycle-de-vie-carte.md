# Le cycle de vie d'une carte : qui lance quelle session, où elle cale

Proposition 2026-11-04-d2 (série Observabilité), mise à jour le 2026-11-06 : **un seul chemin, orchestré ; contextes
de production refusés ; archives en lecture seule** (Director, 2026-11-06 : « on retire aussi tout le code des cartes
classiques »). Elle complète [plomberie.md](plomberie.md) (les files et les étapes du tick) par le parcours d'**une carte**
d'Auto-amélioration, de « déposée » à « livrée ».

## Un seul chemin

- **Toute nouvelle idée arme une carte orchestrée** : une ligne `armed` dans le journal de la carte
  (`memory/log/cards/<id>.jsonl`), et **une seule session**, `card-<id>`, la mène de bout en bout. Il n'y a plus de mode
  à choisir : ni `bin/guildery` ni `operating/workers.json` ni l'en-tête du board n'en portent un, et l'idée n'écrit plus
  à AIOps, qui ne cadre plus rien.
- **Un contexte de production (Tempo, Data) est refusé** : une idée y répond 409 « ce board n'a pas encore de chemin
  orchestré » et n'écrit rien. Le board de production n'est pas encore câblé sur ce chemin.
- **Les anciennes cartes (sans journal, 11-02 à 11-04) sont des archives en lecture seule** : *livrée* si `card.delivered` (ou l'ancien `land.ok`) (ou,
  en production, sa PR fusionnée), sinon *fermée* ; une rétro expirée sans Go est « expirée sans Go ». Une archive n'est
  jamais construite, validée ni atterrie. Seule une proposition de rétro, de production ou ux cadrée, dans son délai de
  7 jours, prend encore un **Go** (il arme un journal sous l'id de la proposition) ou un **Fermer** (il l'arme puis la
  ferme).
- Plus rien du chemin d'avant : ni session `improve-<id>` lancée par le gouverneur sur un Go, ni verdict de périmètre,
  ni file d'attente de Go (un pool plein refuse un `improve-*`, code 3, sans rien mettre en file ; une carte
  `card-<id>` est reprise par la corvée du tick), ni étape de cadrage du tick.

Les étapes du board sont celles de `guildery.domain.stage` : déposée, cadrée, en cours (`go-sent`, `building`), à valider,
en livraison, livrée, fermée.

## Le chemin orchestré

`armed` → `card-<id>` (tick, étape **3'' cards**, `_tick_cards.py`) → `frame` / `ask`
→ `answer` du Directeur → `tell` → `build` → `ready` → **livraison par l'agent de la carte** (2026-11-08 : `bin/land` n'existe plus ; dans le même run, `card-<id>` rebase `improve-<id>` sur `main`, lance `bin/test`, fusionne en fast-forward dans `main` du home, pousse, reconstruit/redémarre ce qui a changé, retire worktree et branche, puis `card <id> delivered <réf>`, qui écrit la ligne `delivered` et l'événement `card.delivered`, l'ancien `land.ok` restant lu). Dès le `validate` du Directeur, le board range la carte
en « En livraison » (classe `delivering` : prête, pas encore livrée) ; si son agent termine après `ready` sans `delivered`, le tick le relance (« Ta carte est prête : fusionne sa branche … »). Un conflit de rebase qu'il ne règle pas : `blocked`, et `supervise rebase <carte>` (session courte `card-rebase-<id>`) si la carte n'a plus de run.
Une carte Tempo est orchestrée comme une carte Self : même chemin, même journal, même session `card-<id>`. Seul son prompt change : `_tick_cards._prompt` y pose `core/prompts/orchestrator-context.md` (le dépôt Tempo, la base staging, les tests du produit) à la place des consignes propres à Self. Si le contexte n'est pas utilisable, la carte n'est pas démarrée (une ligne de log).

| Qui | Quoi | Où ça cale, qui relance |
|---|---|---|
| le **tick**, 3'' cards | lance `card-<id>` dans le home (`Sessions.open`, budget `CARD_RUN_BUDGET_USD` par run, `CARD_BUDGET_USD` par carte) pour toute carte armée sans run | refus des limites (quota, pause, pool) : « held », la passe suivante réessaie ; `NO_IMPROVE` : rien ne part |
| le **tick**, 3'' cards | livre à la session les `answer` du Directeur écrits dans le journal, par `Sessions.tell`, avec un curseur (`runtime/cards/<id>.engine.json`, `told`) ; une file de `tell` coincée est servie par `Control.deliver` | latence d'une passe de tick au plus |
| le **tick**, 3'' cards | reprend un run `failed`, `lost`, ou `done` alors que le journal n'attend rien (ni verdict, ni `ready`, ni `blocked`, ni « plus tard »), 2 fois au plus (`CARD_AUTO_TRIES`) | puis un courrier `from: cards` au governor (`tell card-<id>` pour la reprendre) ; un run `stopped` n'est jamais repris tout seul : il l'est une fois par un `.retry` qui le nomme (« Relancer », le `retry` ou le `stop` d'un superviseur) ; « Relancer » pose `runtime/cards/<id>.retry` et remet les essais à zéro |
| le **tick**, 3'' cards | un courrier `from: cards` au governor, une fois chacun : une entrée `blocked`, un run au-delà de son plafond, un cumul au-delà de `CARD_BUDGET_USD` | le governor peut `tell card-<id>` : l'id du run est dans le courrier |
| le **Directeur**, console | Go, « Plus tard », Ajuster, Fermer, Valider/Refuser et la réponse à une question du cadrage s'écrivent dans le journal (`answer`, `from: director` ; un texte seul est un message libre à l'orchestrateur), puis réveillent le tick : **aucun message** dans `bridge/inbox`. `where: cloud` est refusé (V1 : local) ; Valider d'une carte `ux` écrit aussi `runtime/land.valid` | le `tell` passe à l'étape 3'' cards au plus une passe après |
| le **tick**, 3''' supervise | classe chaque carte orchestrée vivante (`Supervision.scan`), ouvre un épisode quand sa classe entre dans une cause d'incident et écrit **un** `incident.card` v2 à sa clôture (`runtime/supervision/cards/<id>.json`, remèdes tirés de `runtime/supervision/actions.jsonl`) ; aucun superviseur réveillé encore | une entrée par épisode, jamais une par passe ; `bin/guildery incidents` les agrège |
| le **tick**, relance de livraison | ne lande plus rien (2026-11-08) : si le journal dit `ready` (carte Self) et que l'agent a fini son run sans `delivered`, il le relance avec « Ta carte est prête : fusionne sa branche … puis card <id> delivered <réf> ». Les cartes à contexte gardent le pas PR (poussée + PR brouillon) | la livraison est dite dans le journal (`delivered`) ; une livraison qui coince devient `blocked` |

« Relancer » (`advance`) sur une carte orchestrée ne parle ni au governor ni à AIOps : il pose `runtime/cards/<id>.retry` (la corvée remet les essais à zéro et reprend la session), écrit une ligne `{by: director, verb: retry, card, run}` dans `runtime/supervision/actions.jsonl` et réveille le tick ; plus d'`incident.card` v1 pour une carte orchestrée (SUP-2) : ce geste est le remède de l'épisode en cours, dont le tick écrit l'incident v2 à sa clôture (issue `director-acted`) ; refusé tant que la session tourne, que la carte attend le Directeur, qu'elle est `ready`, mise de côté ou finie.

## Archive : où les cartes calaient avant, au 2026-11-04

Cette partie date du chemin retiré le 2026-11-06 (une session par étape, lancée par le tick ou le gouverneur) ; elle
n'est plus à jour et reste comme mesure de départ. Le diagramme de l'époque,
[cycle-de-vie-carte.png](cycle-de-vie-carte.png) (390 px de large, rendu ×3, état du code au 2026-11-04, `34f18b0`),
n'est plus rendu : sa source HTML est retirée avec le chemin qu'il montrait.

![Cycle de vie d'une carte, au 2026-11-04](cycle-de-vie-carte.png)

Fenêtre de 14 j au 2026-11-04 14:30 (Paris) ; les événements de la home ne
commencent que le **2026-11-02 13:39**, donc 19 cartes sur 2,5 jours en fait.
Une carte compte à chaque étape où elle a calé.

| Étape | Calées | Règle | Cartes |
|---|---|---|---|
| Cadrage | **5** | idée envoyée plus d'une fois, ou une réponse « je n'ai pas pu passer le relais » sur son fil | 03-d11, 03-d14, 03-d15 (2 envois chacune), 04-d1 (3), 04-d2 (4) : « unknown agent: ops » jusqu'à `34f18b0` |
| Attente du verdict | — | pas une panne : l'attente du Directeur | — |
| Go transmis | **3** | plus de 30 min entre le Go et le `session.start` de `improve-<id>` | 03-d6, 03-d7, 03-d8 : pool plein, 1 h 05 à 1 h 20 |
| Construction | **1** | une session `improve-<id>` finie autrement que `done` | 03-d5 (`failed`, refaite 6 h plus tard) |
| À valider | **5** | plus d'1 h entre la fin de session et `improve.validated`, ou un refus | 03-d2 (5 h 30), 03-d3 (3 h 30), 03-d4 (3 h 45), 03-d7 (4 h 20) ; 02-d1 refusée une fois |
| En atterrissage | **5** | au moins un `land.refused`, ou plus d'1 h entre la fin (session ou validation) et `land.ok` | 02-d1 (7 refus), 03-d1 (7), 03-d2 (3), 03-d13 (2), 03-d7 (1) |

Lecture : le cadrage et l'atterrissage calent autant que l'attente du
Directeur ; le Go ne cale que sur le pool plein, qui a sa relance. C'est la base
qui a décidé d'une session qui suit chaque carte : `card-<id>`.

Sources : `bridge/inbox/processed/*.md` (les messages du Directeur : `idea`,
`answer`, `thread`), `bridge/outbox/sent/*proposal-*.md` (les réponses sur le
fil), `memory/log/events/*.jsonl` (`session.start`, `session.end`,
`improve.validated`, `land.ok`, `land.refused`). Le script qui compte :

```python
import json, re, sys, glob, os
from datetime import datetime, timedelta, timezone
home = sys.argv[1]
now = datetime.now(timezone.utc)
since = now - timedelta(days=14)
P = lambda s: datetime.fromisoformat(s.replace("Z", "+00:00"))
ev = []
for f in sorted(glob.glob(f"{home}/memory/log/events/*.jsonl")):
    for l in open(f):
        try: ev.append(json.loads(l))
        except Exception: pass
ev = [e for e in ev if P(e["ts"]) >= since]
print("events from", min(e["ts"] for e in ev), "to", max(e["ts"] for e in ev), file=sys.stderr)
def head(path):
    t = open(path).read().split("---")
    return dict(re.findall(r"^(\w+): (.*)$", t[1], re.M)) if len(t) > 2 else {}, (t[2] if len(t) > 2 else "")
cards = {}
for f in sorted(glob.glob(f"{home}/bridge/inbox/processed/*.md")):
    h, _ = head(f)
    th = h.get("thread", "")
    if not th.startswith("proposal-"): continue
    pid = th[len("proposal-"):]
    c = cards.setdefault(pid, {"ideas": [], "go": [], "refuse": [], "reframe": []})
    at = P(h["at"]) if "at" in h else None
    if h.get("idea"): c["ideas"].append(at)
    if h.get("answer") in ("go", "refuse", "reframe"): c[h["answer"]].append(at)
errs = {}
for f in sorted(glob.glob(f"{home}/bridge/outbox/sent/*proposal-*.md")):
    h, body = head(f)
    pid = h.get("thread", "")[len("proposal-"):]
    if pid in cards and re.search(r"unknown agent|pu (lui )?passer le relais|could not reach|n'ai pas pu joindre", body):
        errs[pid] = errs.get(pid, 0) + 1
starts, ends, lok, lref, val = {}, {}, {}, {}, {}
for e in ev:
    r = e.get("role") or e.get("slug") or ""
    pid = r[len("improve-"):] if r.startswith("improve-") else None
    if not pid: continue
    if e["kind"] == "session.start": starts.setdefault(pid, []).append(P(e["ts"]))
    if e["kind"] == "session.end": ends.setdefault(pid, []).append((P(e["ts"]), e["status"]))
    if e["kind"] == "land.ok": lok.setdefault(pid, P(e["ts"]))
    if e["kind"] == "land.refused": lref[pid] = lref.get(pid, 0) + 1
    if e["kind"] == "improve.validated": val.setdefault(pid, []).append(P(e["ts"]))
rows = []
stall = {"framing": [], "go-sent": [], "building": [], "validation": [], "landing": []}
for pid, c in sorted(cards.items()):
    kind = ""
    pf = f"{home}/memory/log/proposals/{pid}.json"
    if os.path.exists(pf):
        try: kind = json.load(open(pf)).get("kind", "")
        except Exception: pass
    n_ideas = len(c["ideas"])
    if n_ideas > 1 or errs.get(pid): stall["framing"].append(f"{pid} ({n_ideas} envois, {errs.get(pid,0)} échec(s) de relais)")
    if c["go"]:
        go = c["go"][0]
        st = [s for s in starts.get(pid, []) if s >= go]
        d = (st[0] - go) if st else None
        if (d is None and now - go > timedelta(minutes=30)) or (d is not None and d > timedelta(minutes=30)):
            stall["go-sent"].append(f"{pid} (Go → session : {'aucune' if d is None else str(d).split('.')[0]})")
    bad = [s for _, s in ends.get(pid, []) if s != "done"]
    if bad: stall["building"].append(f"{pid} ({', '.join(bad)})")
    done = [t for t, s in ends.get(pid, []) if s == "done"]
    v = [t for t in val.get(pid, []) if done and t >= min(done)]
    if c["refuse"] or (v and max(v) - max(t for t in done if t <= max(v)) > timedelta(hours=1)):
        stall["validation"].append(f"{pid} ({len(c['refuse'])} refus, validée {str(max(v) - max(t for t in done if t <= max(v))).split('.')[0] if v else '-'} après la fin de session)")
    if done:
        last = max(done + v); landed = lok.get(pid)
        if lref.get(pid) or (landed is None and now - last > timedelta(hours=1)) or (landed and landed - last > timedelta(hours=1)):
            stall["landing"].append(f"{pid} ({lref.get(pid,0)} land.refused, {'atterrie' if landed else 'pas atterrie'})")
    rows.append(pid)
print(json.dumps({"cards": len(rows), "window": [since.isoformat(), now.isoformat()],
                  "stalled": {k: len(v) for k, v in stall.items()}, "detail": stall}, ensure_ascii=False, indent=1))
```

`python3 -I compte.py "$GUILDERY_HOME"` écrit le JSON (le nombre par étape et le détail).
