import { test } from "node:test";
import assert from "node:assert/strict";
import { pmQuery, pmRead, pmReportLine, pmStatusBadge, postmortemTab } from "./postmortems.ts";
import type { PostmortemSummaryView, TmPostmortemReport } from "../../contract-guildery/postmortem-view.ts";

const summary = (o: Partial<PostmortemSummaryView> = {}): PostmortemSummaryView => ({ id: "tm-self-3", kind: "tm", instance: "tm-self-3", status: "judged", ...o });
type Get = Parameters<typeof pmRead>[0];
const answers = (body: unknown) => (async () => body) as unknown as Get;
const fails = (e: unknown) => (async () => { throw e; }) as unknown as Get;
const notFound = Object.assign(new Error("Not Found"), { statusCode: 404 });

test("pmQuery : les filtres de la liste en chaîne de requête, les vides omis", () => {
  assert.equal(pmQuery({}), "");
  assert.equal(pmQuery({ kind: "tm", instance: "tm-self-3" }), "?kind=tm&instance=tm-self-3");
  assert.equal(pmQuery({ kind: "bm", cause: "", since: "2026-11-01" }), "?kind=bm&since=2026-11-01");
});

test("pmRead : la liste du cœur ; un 404 (le cœur ne sert pas encore les post-mortems) se dit « indisponible », une autre erreur aussi avec son message", async () => {
  assert.deepEqual(await pmRead(answers({ list: [summary()] }), {}), { available: true, list: [summary()] });
  const off = await pmRead(fails(notFound), {});
  assert.equal(off.available, false);
  assert.match((off as { reason: string }).reason, /pas encore/);
  const down = await pmRead(fails(Object.assign(new Error("Le cœur ne répond pas"), { statusCode: 502 })), {});
  assert.deepEqual(down, { available: false, reason: "Le cœur ne répond pas" });
});

test("postmortemTab : vivant (rien encore), retiré en attente, prêt ; un cœur sans post-mortems le dit", () => {
  assert.deepEqual(postmortemTab({ retiredAt: undefined }, { available: true, list: [] }, "tm-self-1").state, "live");
  assert.match(postmortemTab({}, { available: true, list: [] }, "tm-self-1").text, /pas encore retiré/);
  const pending = postmortemTab({ retiredAt: "2026-11-04T17:02:00Z" }, { available: true, list: [] }, "tm-self-3");
  assert.deepEqual([pending.state, pending.text], ["pending", "retiré : post-mortem en attente"]);
  const off = postmortemTab({ retiredAt: "2026-11-04T17:02:00Z" }, { available: false, reason: "x" }, "tm-self-3");
  assert.equal(off.state, "pending");
  assert.match(off.text, /^retiré : post-mortem en attente/);
  const ready = postmortemTab({ retiredAt: "2026-11-04T17:02:00Z" }, { available: true, list: [summary({ status: "facts-only" })] }, "tm-self-3");
  assert.deepEqual([ready.state, ready.id], ["ready", "tm-self-3"]);
});

test("pmStatusBadge : facts-only a son badge, les faits seuls attendent un jugement, jugé", () => {
  assert.deepEqual(pmStatusBadge("facts-only"), { text: "facts-only", tone: "warn", title: "Scellé sans jugement : les faits seuls (aucun réveil, ou ses essais épuisés)" });
  assert.equal(pmStatusBadge("facts").text, "faits · jugement en attente");
  assert.equal(pmStatusBadge("judged").text, "jugé");
});

test("pmReportLine : la ligne déduite du rapport (issues, incidents, gestes, réveils, coût)", () => {
  const r = { metrics: { landed: 3, closed: 2, reassigned: 0, episodes: 5, remedied_pct: 80, acts: { look: 6, note: 4, aside: 3 }, refused: { n: 2 },
                         wakes: { n: 7, failed: 1, usd: 1.38 } } } as unknown as TmPostmortemReport;
  assert.equal(pmReportLine(r), "3 livrées · 2 fermées · 5 incidents (remédiés 80 %) · 13 gestes dont 2 refusés · 7 réveils dont 1 raté · 1,38 $");
  assert.equal(pmReportLine({ metrics: {} } as unknown as TmPostmortemReport), "aucune carte");
});
