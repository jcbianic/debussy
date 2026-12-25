import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import type { AgentCosts } from "../../utils/assignments.ts";
import Costs from "./Costs.vue";

const usual = (n: number) => (n >= 8 ? { low: 0.2, high: 2.6, n, need: 8 } : { low: null, high: null, n, need: 8 });
const costs = (count: number) => ({
  agent: "lead", version: null, since: "2026-11-01", until: "2026-11-12",
  sessions: { count, mean_usd: 2.25, median_usd: 1.5, p90_usd: 4.1, usual: usual(count), histogram: count ? [{ low: 1, high: 5, count }] : [] },
  points: Array.from({ length: count }, (_, i) => ({ session: `s-${i + 1}`, at: `2026-11-0${i + 1}T10:00:00Z`, cost_usd: 1 + i })),
  own_usd: 6, delegated_usd: 4,
  delegations: [{ agent: "writer", agent_name: "Rédactrice", count: 1, cost_usd: 4, mean_usd: 4, share: 0.4 }],
  runs: { resolved: 0, mean: 0, median: 0, histogram: [], unresolved: 0, under_way: 0 },
  series: count ? [{ day: "2026-11-09", sessions: count, cost_usd: 9 }] : [],
}) as unknown as AgentCosts;

test("it shows three figures and one chart of the sessions, in place of the tiles, the histogram and the day bars", async () => {
  const { find, findAll } = await mount(Costs, { clock: () => Date.parse("2026-11-12T18:30:00Z"), costs: costs(4) });
  assert.deepEqual(findAll("[data-test=agent-cost-figures] > *").map((f) => [f.querySelector("b")!.textContent, f.querySelector("small")!.textContent]), [["10,00\u00a0$US", "dont 4,00\u00a0$US délégués · 12 j"], ["1,50\u00a0$US", "médiane par session · 4 sessions"], ["40 %", "confié à d'autres agents"]]);
  assert.ok(find("[data-test=agent-cost-chart] .line-chart"));
  assert.equal(findAll(".line-chart__point").length, 4);
  assert.ok(!find("[data-test=agent-cost-histogram]"));
  assert.ok(!find("[data-test=agent-cost-series]"));
  assert.ok(!find("[data-test=agent-costs] > .tiles"), "the four tiles are gone");
});

test("the chart is doubled by a table a screen reader reads, a row per session", async () => {
  const { find, findAll } = await mount(Costs, { clock: () => Date.parse("2026-11-12T18:30:00Z"), costs: costs(3) });
  assert.ok(find("[data-test=agent-cost-table].sr-only"));
  assert.equal(findAll("[data-test=agent-cost-table] tbody tr").length, 3);
  assert.match(find("[data-test=agent-cost-table] tbody tr:nth-child(2)")!.textContent!, /2 nov\., \d\d:\d\d\s*2,00\u00a0\$US/);
});

test("the delegations and the runs to solve are in a fold, closed", async () => {
  const { find, unfold } = await mount(Costs, { clock: () => Date.parse("2026-11-12T18:30:00Z"), costs: costs(4) });
  const fold = find("[data-test=agent-costs-detail]")!;
  assert.equal(fold.getAttribute("data-open"), null);
  await unfold();
  assert.ok(fold.querySelector("[data-test=agent-delegations]") && fold.querySelector("[data-test=agent-runs]"));
  assert.ok(!find("[data-test=agent-costs] > [data-test=agent-delegations]"));
});

test("a point asks for its session: the chart's pick is the presenter's", async () => {
  const { findAll, emitted } = await mount(Costs, { clock: () => Date.parse("2026-11-12T18:30:00Z"), costs: costs(3) });
  findAll(".line-chart__point")[1]!.dispatchEvent(new MouseEvent("click", { bubbles: true }));
  assert.deepEqual(emitted.pick, [["s-2"]]);
});

test("a window with no session says so and draws no chart", async () => {
  const { find } = await mount(Costs, { clock: () => Date.parse("2026-11-12T18:30:00Z"), costs: costs(0) });
  assert.match(find("[data-test=agent-costs]")!.textContent!, /Aucune session/);
  assert.ok(!find(".line-chart"));
  assert.ok(!find("[data-test=agent-cost-figures]"));
});

test("with enough sessions the band is drawn behind the points and the note gives the bounds under the figures", async () => {
  const { find, findAll } = await mount(Costs, { clock: () => Date.parse("2026-11-12T18:30:00Z"), costs: costs(9) });
  assert.ok(find(".line-chart__band"));
  assert.match(find("[data-test=agent-cost-usual]")!.textContent!, /plage habituelle 0,20\u00a0\$US – 2,60\u00a0\$US · 9 sessions, 12 derniers jours/);
  assert.equal(findAll(".line-chart__point").length, 9);
});

test("under 8 sessions the points stay with no band, and the note says the history is insufficient", async () => {
  const { find, findAll } = await mount(Costs, { clock: () => Date.parse("2026-11-12T18:30:00Z"), costs: costs(5) });
  assert.ok(!find(".line-chart__band"));
  assert.equal(findAll(".line-chart__point").length, 5);
  assert.equal(find("[data-test=agent-cost-usual]")!.textContent!.trim(), "histoire insuffisante (5/8) sur 12 jours");
});

test("no session is judged: no « hors plage », no tone, no count of the sessions outside", async () => {
  const { find, findAll } = await mount(Costs, { clock: () => Date.parse("2026-11-12T18:30:00Z"), costs: costs(9) });
  assert.doesNotMatch(find("[data-test=agent-costs]")!.outerHTML, /hors plage|out of range|data-tone/i);
  assert.equal(findAll(".line-chart__point").filter((p) => p.getAttribute("class") !== findAll(".line-chart__point")[0]!.getAttribute("class")).length, 0);
  assert.ok(find("[data-test=agent-cost-usual]"));
});
