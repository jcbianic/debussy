import { test } from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { pmDetail, pmQuery, pmRead, pmReportLine, pmRollups, pmStatusBadge, pmWord, postmortemTab, type PmList } from "./postmortems.ts";
import type { PostmortemDetailView, PostmortemsView } from "../../contract-guildery/postmortems.ts";
import type { TmPostmortemReport } from "../../contract-guildery/postmortem-view.ts";

// Ce que la passerelle a vraiment servi (SUP-17), des rapports écrits par ses vrais rédacteurs : capturé par
// console2/gateway/tests/test_postmortems_wiring.py, qui échoue si la passerelle ne sert plus exactement ceci.
type Sample = { list: PostmortemsView; byInstance: PostmortemsView; rollups: PostmortemsView; detail: Record<string, PostmortemDetailView>;
                notFound: { status: number; body: { error: { message: string } } } };
const SAMPLE = JSON.parse(readFileSync(new URL("./postmortems.sample.json", import.meta.url), "utf8")) as Sample;

type Get = Parameters<typeof pmRead>[0];
const answers = (body: unknown) => (async () => body) as unknown as Get;
const fails = (e: unknown) => (async () => { throw e; }) as unknown as Get;
const httpError = (statusCode: number, message: string) => Object.assign(new Error(message), { statusCode, data: { message } });
const RETIRED = { retiredAt: "2026-11-02T17:00:00Z" };

test("pmQuery : les filtres de la liste en chaîne de requête, les vides omis", () => {
  assert.equal(pmQuery({}), "");
  assert.equal(pmQuery({ instance: "tm-self-3" }), "?instance=tm-self-3");
  assert.equal(pmQuery({ kind: "bm", cause: "", since: "2026-11-01" }), "?kind=bm&since=2026-11-01");
});

test("pmRead : la liste servie (n, truncated, list) ; une erreur garde le message du relais (démo ou cœur d'avant SUP-17, filtre refusé, cœur muet)", async () => {
  const read = await pmRead(answers(SAMPLE.list), {});
  assert.equal(read.available, true);
  const ok = read as Extract<PmList, { available: true }>;
  assert.deepEqual([ok.n, ok.truncated, ok.list.map((p) => p.id)], [7, false, ["bm-1", "tm-self-9", "tm-self-8", "tm-self-7", "tm-self-6", "tm-self-5", "tm-self-4"]]);
  const off = await pmRead(fails(httpError(404, "Ce cœur ne sert pas les post-mortems (avant SUP-17)")), {});
  assert.deepEqual(off, { available: false, reason: "Ce cœur ne sert pas les post-mortems (avant SUP-17)" });
  assert.deepEqual(await pmRead(fails(httpError(400, "cause : run-silent, …")), { cause: "x" }), { available: false, reason: "cause : run-silent, …" });
  assert.deepEqual(await pmRead(fails(httpError(502, "Le cœur ne répond pas")), {}), { available: false, reason: "Le cœur ne répond pas" });
});

test("pmRead demande au cœur les filtres donnés, rien d'autre", async () => {
  const calls: unknown[][] = [];
  const get = (async (...a: unknown[]) => { calls.push(a); return SAMPLE.byInstance; }) as unknown as Get;
  await pmRead(get, { instance: "tm-self-4" });
  assert.deepEqual(calls, [["/api/postmortems", { instance: "tm-self-4" }]]);
});

test("pmDetail : le résumé, le document tel qu'écrit (doc, schéma v1) et le markdown ; un 404 dit qu'il n'existe pas, un schéma inconnu est refusé", async () => {
  const d = await pmDetail(answers(SAMPLE.detail["tm-self-4"]), "tm-self-4");
  assert.ok(!("error" in d));
  assert.equal(d.summary.status, "judged");
  assert.equal(d.doc.kind, "tm");
  assert.equal((d.doc as TmPostmortemReport).retired_at, "2026-11-02T18:00:00+01:00");
  assert.match(d.md, /^# Post-mortem tm-self-4 · 2026-11-02 → 2026-11-02 · judged/);
  const bm = await pmDetail(answers(SAMPLE.detail["bm-1"]), "bm-1");
  assert.ok(!("error" in bm) && bm.doc.kind === "bm");
  assert.deepEqual(await pmDetail(fails(httpError(404, SAMPLE.notFound.body.error.message)), "tm-self-1"), { error: "aucun post-mortem tm-self-1" });
  const v2 = { ...SAMPLE.detail["tm-self-4"], doc: { ...SAMPLE.detail["tm-self-4"]!.doc, v: 2 } };
  assert.deepEqual(await pmDetail(answers(v2), "tm-self-4"), { error: "tm-self-4 : un rapport que cette console ne sait pas lire (schéma v2)" });
});

test("postmortemTab : vivant, rien encore ; retiré sans rapport, en attente ; prêt, son rapport et les synthèses qui le couvrent", () => {
  const inst: PmList = { available: true, n: 2, truncated: false, list: SAMPLE.byInstance.list };
  const live = postmortemTab({}, inst, "tm-self-4");
  assert.equal(live.state, "live");
  assert.match(live.text, /pas encore retiré/);
  const ready = postmortemTab(RETIRED, inst, "tm-self-4");
  assert.deepEqual(ready, { state: "ready", text: "prêt", id: "tm-self-4", coveredBy: ["bm-1"] });
  const none: PmList = { available: true, n: 0, truncated: false, list: [] };
  assert.deepEqual(postmortemTab(RETIRED, none, "tm-self-3"),
                   { state: "pending", text: "retiré : post-mortem en attente — le tick écrit ses faits à son prochain passage", coveredBy: [] });
  const off = postmortemTab(RETIRED, { available: false, reason: "Le cœur ne répond pas" }, "tm-self-3");
  assert.deepEqual([off.state, off.text], ["pending", "retiré : post-mortem illisible (Le cœur ne répond pas)"]);
});

test("pmStatusBadge : facts-only a son badge, les faits seuls attendent un jugement, jugé", () => {
  assert.deepEqual(pmStatusBadge("facts-only"), { text: "facts-only", tone: "warn", title: "Scellé sans jugement : les faits seuls (aucun réveil, ou ses essais épuisés)" });
  assert.equal(pmStatusBadge("facts").text, "faits · jugement en attente");
  assert.equal(pmStatusBadge("judged").text, "jugé");
});

test("pmWord : le mot du superviseur, chaque ligne avec ses preuves ; facts-only dit pourquoi ; facts l'attend", () => {
  const tm4 = SAMPLE.detail["tm-self-4"]!.doc as unknown as TmPostmortemReport;
  assert.deepEqual(pmWord(tm4), { note: "", lines: [
    { sign: "+", text: "The nudge moved the silent run on 2026-11-02-pm-a within the hour", evidence: ["f1"] },
    { sign: "−", text: "2026-11-02-pm-c stayed blocked twice and was closed without landing", evidence: ["f2", "f3"] },
    { sign: "→", text: "A second block on one card calls for the Director, not a third wait", evidence: ["2026-11-02-pm-c"] },
    { sign: "⇢", text: "Escalate a card at its second blocked episode (blocked) — one closed card fewer a week", evidence: ["f2"] },
  ] });
  assert.deepEqual(pmWord(SAMPLE.detail["tm-self-5"]!.doc as unknown as TmPostmortemReport),
                   { note: "Aucun : scellé sur les faits seuls (no judgment in time).", lines: [] });
  assert.deepEqual(pmWord(SAMPLE.detail["tm-self-9"]!.doc as unknown as TmPostmortemReport),
                   { note: "Pas encore : il le donnera à son prochain réveil.", lines: [] });
});

test("pmReportLine : la ligne déduite des métriques écrites (issues, incidents, gestes, réveils, coût)", () => {
  assert.equal(pmReportLine(SAMPLE.detail["tm-self-4"]!.doc as unknown as TmPostmortemReport),
               "2 livrées · 1 fermée · 3 incidents (remédiés 33 %) · 3 gestes · 2 réveils dont 1 raté · 0,38\u00a0$");
  assert.equal(pmReportLine({ metrics: {} } as unknown as TmPostmortemReport), "aucune carte");
});

test("pmRollups : les synthèses du Board Master, leurs chiffres et un lien vers chaque rapport couvert", () => {
  assert.deepEqual(pmRollups(SAMPLE.rollups.list), [{
    id: "bm-1", status: "judged", from: "2026-11-02T08:00:00Z", to: "2026-11-02T21:00:00Z",
    line: "5 rapports · 7 cartes · 5 livrées · 3 incidents",
    covers: ["tm-self-4", "tm-self-5", "tm-self-6", "tm-self-7", "tm-self-8"].map((id) => ({ id, to: `/board/self?sup=${id}&tab=postmortem` })),
  }]);
});
