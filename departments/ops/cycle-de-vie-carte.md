# Le cycle de vie d'une carte : qui lance quelle session, où elle cale

Proposition 2026-11-04-d2 (série Observabilité). Un diagramme et sa légende, en
lecture seule : rien du moteur ne change. Il complète
[plomberie.md](plomberie.md) (les files et les étapes du tick) par le parcours
d'**une carte** d'Auto-amélioration, de « déposée » à « livrée ».

![Cycle de vie d'une carte](cycle-de-vie-carte.png)

Le diagramme : [cycle-de-vie-carte.png](cycle-de-vie-carte.png), 390 px de
large (rendu ×3), à lire sur téléphone. État du code au 2026-11-04 (`34f18b0`).

## Légende

Aucune session ne suit une carte de bout en bout : chaque étape a la sienne et
meurt à sa fin. Les étapes sont celles du tableau self
(`guildery.domain.stage.SELF_WORKFLOW`, plus `landing` côté passerelle).

| Étape | Qui lance | Ce qui la déclenche | Sa relance | Où c'est écrit |
|---|---|---|---|---|
| 1. Cadrage `framing` | le **tick**, étape 2 (route vers `to-ops`) puis 4b (un tour `bin/converse ops`, la session `dept-ops` d'AIOps ; le gouverneur cadrait avant le 2026-11-04) | l'idée du Directeur : un message `bridge/inbox`, `to: ops`, fil `proposal-<id>` (`ProposalFlow.idea`) | tick, étape **3'' framing** : une idée sans réponse d'AIOps depuis 10 min (`FRAMING_GRACE_S`) et sans session de cadrage est renvoyée, 3 fois au plus (`FRAMING_AUTO_TRIES`) ; « Relancer » du Directeur (`ProposalFlow.advance`) | `src/guildery/service/proposal_flow.py`, `_tick_chores.py` |
| 2. Attente du verdict | personne : le **Directeur** répond (Go, Plus tard, Ajuster, Rejeter) | `memory/log/proposals/<id>.json` écrit | aucune ; une carte retro ou production sans Go expire à 7 j. Ajuster renvoie au cadrage (`to: ops`), Rejeter ferme | `guildery.domain.stage` |
| 3. Go transmis `go-sent` | le **tick**, 4b : un tour du gouverneur sur le Go ; le **gouverneur** lance `bin/guildery spawn improve-<id>` | le Go : `bridge/inbox`, `to: governor` | pool plein : `runtime/improve-queue/<id>`, et le tick (2c improve-queue) écrit « relance » au gouverneur dès qu'une place se libère ; « Faire avancer » du Directeur (fil `unblock-card-proposal-<id>`) | `operating/prompts/governor.md` § Improvements, `_tick_land.py` |
| 4. Construction `building` | le **gouverneur** (la session `improve-<id>`, son worktree) | la session démarrée | à sa fin, `bin/guildery` lance `tick --followup` et écrit au gouverneur ; échouée, le gouverneur la relance ; « Faire avancer » | `bin/guildery` |
| 5. À valider `validation` | personne : le **Directeur** regarde l'avant/après (carte ux, ou qui demande une preuve à l'écran) | la session finie, sa preuve déposée | aucune : le tableau la montre. Valider écrit `runtime/land.valid/improve-<id>` ; Refuser renvoie la session au travail (4) | `ProposalFlow.decide` |
| 6. En atterrissage `landing` | le **tick**, 2c land (ticks réguliers seulement) : `bin/land`, un script, pas une session | branche finie, en avance sur `main`, portes passées (preuve `bridge/review/improve-<id>.md`, validation) | code 1 au passage suivant ; code 3 retenté 2 fois (`LAND_RETRIES`) ; 2, 5 ou 3 épuisé : un courrier `from: land` au gouverneur, qui rebase ou corrige (`bin/land --restamp`) ; 4 : le Directeur. Carte orchestrée, code 2 : d'abord une courte session `card-rebase-<id>` (3 $, 2 essais), puis seulement la carte | `_tick_land.py`, `AGENTS.md` § Procedure |
| 7. Livrée `delivered` | — | `land.ok` | — | `bin/land` |

Couleurs du diagramme : bleu le tick, violet le gouverneur, orange le
Directeur, vert `bin/land`. Le chiffre rouge d'une étape : ses cartes calées.

## Le chemin orchestré (`card_mode: orchestrated`)

C'est le mode par défaut : `card_mode` absent de `operating/workers.json` vaut `orchestrated` dès que `operating/prompts/orchestrator.md`
est installé (sinon `classic`), et seul un `classic` explicite garde l'ancien chemin (`bin/guildery card-mode` dit le mode en vigueur ;
une carte déjà armée suit le mode de son journal). Une idée du board self en mode orchestré n'écrit pas à
AIOps : elle écrit une ligne `armed` dans le journal de la carte (`memory/log/cards/<id>.jsonl`), et **une seule session**,
`card-<id>`, la mène de bout en bout : `armed` → `card-<id>` (tick, étape **3'' cards**, `_tick_cards.py`) → `frame` / `ask`
→ `answer` du Directeur → `tell` → `build` → `ready` → `land` (2c, mêmes portes). Dès le `validate` du Directeur, le board range la carte
en « En atterrissage », « à venir » tant qu'aucun marqueur `bin/land` ni session ne la tient ; la porte 2c, elle, attend toujours `ready`.
Une carte Tempo est orchestrée comme une carte Self : même chemin, même journal, même session `card-<id>`. Seul son prompt change : `_tick_cards._prompt` y pose `operating/prompts/orchestrator-context.md` (le dépôt Tempo, la base staging, les tests du produit) à la place des consignes propres à Self. Si le contexte n'est pas utilisable, la carte n'est pas démarrée (une ligne de log).

| Qui | Quoi | Où ça cale, qui relance |
|---|---|---|
| le **tick**, 3'' cards | lance `card-<id>` dans le home (`Sessions.open`, budget `CARD_RUN_BUDGET_USD` par run, `CARD_BUDGET_USD` par carte) pour toute carte armée sans run | refus des limites (quota, pause, pool) : « held », la passe suivante réessaie ; `NO_IMPROVE` : rien ne part |
| le **tick**, 3'' cards | livre à la session les `answer` du Directeur écrits dans le journal, par `Sessions.tell`, avec un curseur (`runtime/cards/<id>.engine.json`, `told`) ; une file de `tell` coincée est servie par `Control.deliver` | latence d'une passe de tick au plus |
| le **tick**, 3'' cards | reprend un run `failed`, `lost`, ou `done` alors que le journal n'attend rien (ni verdict, ni `ready`, ni `blocked`, ni « plus tard »), 2 fois au plus (`CARD_AUTO_TRIES`) | puis un courrier `from: cards` au governor (`tell card-<id>` pour la reprendre) ; un run `stopped` n'est jamais repris tout seul : il l'est une fois par un `.retry` qui le nomme (« Relancer », le `retry` ou le `stop` d'un superviseur) ; « Relancer » pose `runtime/cards/<id>.retry` et remet les essais à zéro |
| le **tick**, 3'' cards | un courrier `from: cards` au governor, une fois chacun : une entrée `blocked`, un run au-delà de son plafond, un cumul au-delà de `CARD_BUDGET_USD` | le governor peut `tell card-<id>` : l'id du run est dans le courrier |
| le **Directeur**, console | Go, « Plus tard », Ajuster, Fermer, Valider/Refuser et la réponse à une question du cadrage s'écrivent dans le journal (`answer`, `from: director` ; un texte seul est un message libre à l'orchestrateur), puis réveillent le tick : **aucun message** dans `bridge/inbox`. `where: cloud` est refusé (V1 : local) ; Valider d'une carte `ux` écrit aussi `runtime/land.valid` | le `tell` passe à l'étape 3'' cards au plus une passe après |
| le **tick**, 3''' supervise | classe chaque carte orchestrée vivante (`Supervision.scan`), ouvre un épisode quand sa classe entre dans une cause d'incident et écrit **un** `incident.card` v2 à sa clôture (`runtime/supervision/cards/<id>.json`, remèdes tirés de `runtime/supervision/actions.jsonl`) ; aucun superviseur réveillé encore | une entrée par épisode, jamais une par passe ; `bin/guildery incidents` les agrège |
| le **tick**, 2c land | lande `improve-<id>` dès que le journal dit `ready` et qu'aucun run `card-<id>` ne tourne (plus besoin d'une session `improve-<id>` finie), mêmes portes : `land.hold`, preuve, `land.valid` pour `ux` | les refus (preuve manquante, codes 2, 3 épuisé, 5) et l'atterrissage (code 0) sont dits à la session par `Sessions.tell`, au governor seulement s'il n'y a aucun run `card-<id>` ; le hold et le code 4 gardent leur chemin |

« Relancer » (`advance`) sur une carte orchestrée ne parle ni au governor ni à AIOps : il pose `runtime/cards/<id>.retry` (la corvée remet les essais à zéro et reprend la session), écrit une ligne `{by: director, verb: retry, card, run}` dans `runtime/supervision/actions.jsonl` et réveille le tick ; plus d'`incident.card` v1 pour une carte orchestrée (SUP-2) : ce geste est le remède de l'épisode en cours, dont le tick écrit l'incident v2 à sa clôture (issue `director-acted`) ; refusé tant que la session tourne, que la carte attend le Directeur, qu'elle est `ready`, mise de côté ou finie.

## Les cartes calées, par étape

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
pour décider d'une session qui suivrait chaque carte.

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

`python3 -I compte.py "$GUILDERY_HOME"` écrit le JSON (le nombre par étape et
le détail) ; le diagramme reprend ses chiffres à la main.

## La source du diagramme

Une page HTML autonome, rendue par Chromium (le `playwright-core` que trouve
`bin/lib/console2-shots.mjs`, voir son en-tête) à 390 px de large, facteur 3, page entière :

```js
// rendu.mjs : node rendu.mjs <playwright-core> <page.html> <sortie.png>
import { createRequire } from "module";
const [, , pw, html, out] = process.argv;
const { chromium } = createRequire(import.meta.url)(pw);
const b = await chromium.launch();
const p = await b.newPage({ viewport: { width: 390, height: 800 }, deviceScaleFactor: 3 });
await p.setContent((await import("fs")).readFileSync(html, "utf8"));
await p.screenshot({ path: out, fullPage: true });
await b.close();
```

Pour la mettre à jour : copier le bloc ci-dessous dans `page.html`, changer les
chiffres ou les étapes, relancer le rendu vers `cycle-de-vie-carte.png`. Le
diagramme est faux dès que le tick bouge : le comparer à `bin/tick --dry-run`
(les étapes 2, 2c, 3'', 4b) avant de s'y fier.

```html
<!doctype html>
<html lang="fr"><head><meta charset="utf-8"><meta name="viewport" content="width=390">
<style>
:root{--tick:#1f6feb;--gov:#8250df;--dir:#bc4c00;--land:#1a7f37;--ink:#1f2328;--mute:#59636e;--line:#d1d9e0;--bad:#cf222e}
*{box-sizing:border-box}
body{margin:0;width:390px;font:14px/1.35 -apple-system,"Helvetica Neue",Arial,sans-serif;color:var(--ink);background:#fff;padding:14px 12px 18px}
h1{font-size:19px;margin:0 0 2px}
.sub{color:var(--mute);font-size:12.5px;margin:0 0 10px}
.keys{display:flex;flex-wrap:wrap;gap:6px;margin:0 0 12px}
.k{font-size:12px;font-weight:600;color:#fff;border-radius:10px;padding:2px 8px}
.t{background:var(--tick)}.g{background:var(--gov)}.d{background:var(--dir)}.l{background:var(--land)}
.step{border:1.5px solid var(--line);border-radius:10px;padding:8px 10px 8px 10px;position:relative}
.step h2{font-size:16px;margin:0 0 5px;display:flex;align-items:baseline;gap:6px}
.step h2 code{font-size:11.5px;font-weight:400;color:var(--mute)}
.row{font-size:13px;margin:3px 0;display:grid;grid-template-columns:76px 1fr;column-gap:4px}
.row.full{display:block}
.row b{color:var(--mute);font-weight:600}
.n{margin-left:auto;white-space:nowrap;font-size:11.5px;color:var(--mute)}
.n strong{font-size:22px;line-height:1;color:var(--bad);margin-right:3px}
.n.zero strong,.n.na strong{color:var(--mute)}
.n span{font-size:10.5px;color:var(--mute)}
.who{font-size:11.5px;font-weight:600;color:#fff;border-radius:9px;padding:1px 7px;white-space:nowrap}
.arrow{text-align:center;color:var(--mute);font-size:12px;margin:2px 0;line-height:1.25}
.arrow i{font-style:normal;font-size:16px;display:block}
.done{border-color:var(--land);background:#dafbe1}
.note{font-size:12px;color:var(--mute);margin-top:12px;border-top:1px solid var(--line);padding-top:8px}
.loop{color:var(--dir)}
</style></head><body>
<h1>Cycle de vie d'une carte</h1>
<p class="sub">Auto-amélioration, de « déposée » à « livrée ». Qui lance la session à chaque étape, ce qui la déclenche, sa relance. <b>Calées</b> : cartes bloquées à l'étape, 14 j (événements depuis le 02/11 : 19 cartes).</p>
<div class="keys"><span class="k t">tick</span><span class="k g">gouverneur</span><span class="k d">Directeur</span><span class="k l">bin/land (script)</span></div>

<div class="step"><h2>1 · Cadrage <code>framing</code><span class="n"><strong>5</strong><span>calées</span></span></h2>
<div class="row"><b>Lance</b><span><span class="who t">tick</span> 4b dispatch : un tour <code>bin/converse ops</code> (AIOps)</span></div>
<div class="row"><b>Départ</b><span>l'idée du Directeur (console → inbox, <code>to: ops</code>)</span></div>
<div class="row"><b>Relance</b><span><span class="who t">tick</span> 3'' : idée sans réponse 10 min, renvoyée 3× au plus · <span class="who d">Directeur</span> « Relancer »</span></div>
<div class="row"><b>Calées</b><span>d11, d14, d15, 04-d1, 04-d2 : « unknown agent: ops »</span></div>
</div>
<div class="arrow"><i>↓</i>proposals/&lt;id&gt;.json écrit</div>

<div class="step"><h2>2 · Attente du verdict<span class="n na"><strong>–</strong><span>pas de session</span></span></h2>
<div class="row"><b>Qui</b><span><span class="who d">Directeur</span> Go · Plus tard · Ajuster · Rejeter</span></div>
<div class="row"><b>Relance</b><span>aucune ; retro/production expire à 7 j</span></div>
<div class="row full loop">Ajuster → retour au cadrage (AIOps) · Rejeter → Fermée</div>
</div>
<div class="arrow"><i>↓</i>Go : inbox, <code>to: governor</code></div>

<div class="step"><h2>3 · Go transmis <code>go-sent</code><span class="n"><strong>3</strong><span>calées</span></span></h2>
<div class="row"><b>Lance</b><span><span class="who t">tick</span> 4b : tour du gouverneur, qui lance <span class="who g">gouverneur</span> <code>spawn improve-&lt;id&gt;</code></span></div>
<div class="row"><b>Relance</b><span>pool plein → <code>improve-queue</code> ; <span class="who t">tick</span> 2c le renvoie au gouverneur à la place libre · <span class="who d">Directeur</span> « Faire avancer »</span></div>
<div class="row"><b>Calées</b><span>d6, d7, d8 : pool plein, 1 h à 1 h 20</span></div>
</div>
<div class="arrow"><i>↓</i>session lancée</div>

<div class="step"><h2>4 · Construction <code>building</code><span class="n"><strong>1</strong><span>calée</span></span></h2>
<div class="row"><b>Session</b><span><span class="who g">gouverneur</span> <code>improve-&lt;id&gt;</code>, son worktree</span></div>
<div class="row"><b>Fin</b><span><code>tick --followup</code> + courrier au gouverneur</span></div>
<div class="row"><b>Relance</b><span>échouée : le gouverneur · <span class="who d">Directeur</span> « Faire avancer »</span></div>
<div class="row"><b>Calée</b><span>d5 : failed, relancée 6 h après</span></div>
</div>
<div class="arrow"><i>↓</i>session finie, branche en avance sur main</div>

<div class="step"><h2>5 · À valider <code>validation</code><span class="n"><strong>5</strong><span>&gt; 1 h</span></span></h2>
<div class="row"><b>Qui</b><span><span class="who d">Directeur</span> regarde l'avant/après (kind ux, preuve à l'écran)</span></div>
<div class="row"><b>Valider</b><span><code>runtime/land.valid</code> · <span class="loop">Refuser → la session reprend (4)</span></span></div>
<div class="row"><b>Relance</b><span>aucune : le tableau la montre</span></div>
<div class="row"><b>Calées</b><span>d2, d3, d4, d7 : 3 h 30 à 5 h 30 · 02-d1 refusée 1×</span></div>
</div>
<div class="arrow"><i>↓</i>validée (ou carte sans validation)</div>

<div class="step"><h2>6 · En atterrissage <code>landing</code><span class="n"><strong>5</strong><span>calées</span></span></h2>
<div class="row"><b>Lance</b><span><span class="who t">tick</span> 2c (ticks réguliers) → <span class="who l">bin/land</span>, pas une session</span></div>
<div class="row"><b>Portes</b><span>preuve <code>bridge/review/improve-&lt;id&gt;.md</code> ; validation (5)</span></div>
<div class="row"><b>Relance</b><span>code 1 au passage suivant, code 3 : 2 essais · 2, 5, 3 épuisé → <span class="who g">gouverneur</span> (rebase ; carte orchestrée, code 2 : d'abord une courte session <code>card-rebase-&lt;id&gt;</code>, 3 $, 2 essais) · 4 → <span class="who d">Directeur</span></span></div>
<div class="row"><b>Calées</b><span>02-d1 et 03-d1 (7 refus), d2 (3), d13 (2), d7 (1)</span></div>
</div>
<div class="arrow"><i>↓</i>land.ok, main avance</div>

<div class="step done"><h2>7 · Livrée <code>delivered</code></h2>
<div class="row full">Le worktree et la branche sont supprimés ; le gouverneur le dit sur la carte.</div>
</div>

<p class="note">Aucune session ne suit une carte de bout en bout : chaque étape a la sienne, lancée par le tick (chaque minute) ou par le gouverneur. Source : <code>departments/ops/cycle-de-vie-carte.md</code>. État du code au 2026-11-04 (34f18b0).</p>
</body></html>
```
