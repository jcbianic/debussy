import { test } from "node:test";
import assert from "node:assert/strict";
import { tongueOf } from "../../../../test/i18n.ts";
import { agentCostChart, agentCostFigures } from "./agentCosts.ts";
import type { AgentCosts } from "./assignments.ts";

const fr = tongueOf("fr");
const en = tongueOf("en");

const NOW = Date.parse("2026-11-12T18:30:00Z");
const point = (session: string, at: string, cost_usd: number) => ({ session, at, cost_usd });
const costs = (over: Partial<Record<string, unknown>> = {}) => ({
  agent: "lead", version: null, since: "2026-11-06", until: "2026-11-12",
  sessions: { count: 3, mean_usd: 2, median_usd: 1.5, p90_usd: 3, histogram: [], usual: { low: null, high: null, n: 3, need: 8 } },
  points: [point("s-1", "2026-11-08T10:02:00Z", 0.5), point("s-2", "2026-11-09T14:02:00Z", 1.5), point("s-3", "2026-11-11T09:30:00Z", 4)],
  own_usd: 6, delegated_usd: 4, delegations: [], series: [],
  ...over,
}) as unknown as AgentCosts;

test("the three figures are the total with its delegated part and its window, the median with its sessions and the share of the delegations", () => {
  const [total, median, share] = agentCostFigures(costs(), fr);
  assert.deepEqual([total!.value, total!.label], ["10,00\u00a0$US", "dont 4,00\u00a0$US délégués · 7 j"]);
  assert.deepEqual([median!.value, median!.label], ["1,50\u00a0$US", "médiane par session · 3 sessions"]);
  assert.deepEqual([share!.value, share!.label], ["40 %", "confié à d'autres agents"]);
  assert.deepEqual(agentCostFigures(costs(), en).map((f) => f.label), ["of which $4.00 delegated · 7 d", "median per session · 3 sessions", "handed to other agents"]);
  assert.equal(agentCostFigures(costs({ since: "" }), fr)[0]!.label, "dont 4,00\u00a0$US délégués · tout l'historique");
});

test("a cost that is all delegated reads 100 %, and none at all reads 0 %, never NaN", () => {
  assert.equal(agentCostFigures(costs({ own_usd: 0, delegated_usd: 5 }), fr)[2]!.value, "100 %");
  assert.equal(agentCostFigures(costs({ own_usd: 0, delegated_usd: 0 }), fr)[2]!.value, "0 %");
});

test("the chart has a point per session, oldest first, each with its session as id and its date and exact cost as label, in both languages", () => {
  const c = agentCostChart(costs(), fr, "UTC", NOW)!;
  const { pieces } = c.series[0]!;
  assert.deepEqual(pieces.map((p) => p.length), [1, 1, 1], "a piece per session: no line between two");
  const piece = pieces.flat();
  assert.deepEqual(piece!.map((p) => [p.id, p.v]), [["s-1", 0.5], ["s-2", 1.5], ["s-3", 4]]);
  assert.deepEqual(piece!.map((p) => p.label), ["8 nov., 10:02 · 0,50\u00a0$US", "9 nov., 14:02 · 1,50\u00a0$US", "11 nov., 09:30 · 4,00\u00a0$US"]);
  assert.equal(piece![0]!.t, Date.parse("2026-11-08T10:02:00Z"));
  assert.equal(agentCostChart(costs(), en, "UTC", NOW)!.series[0]!.pieces[0]![0]!.label, "Nov 8, 10:02 · $0.50");
  assert.equal(c.band, undefined);
});

test("a session that runs is hollow and says its cost is not whole; the others are full", () => {
  const live = { ...point("s-2", "2026-11-12T18:00:00Z", 1.5), live: true };
  const [done, running] = agentCostChart(costs({ points: [point("s-1", "2026-11-08T10:02:00Z", 0.5), live] }), fr, "UTC", NOW)!.series[0]!.pieces.flat();
  assert.deepEqual([!!done!.hollow, running!.hollow], [false, true]);
  assert.match(running!.label, /1,50\u00a0\$US · en cours, coût provisoire$/);
});

test("the chart spans the window up to now, not to the end of the day, whole when the window is past; an open window starts at the first session", () => {
  const c = agentCostChart(costs(), fr, "UTC", NOW)!;
  assert.deepEqual([c.start, c.end], ["2026-11-06T00:00:00Z", "2026-11-12T18:30:00.000Z"]);
  assert.equal(agentCostChart(costs(), fr, "UTC", Date.parse("2026-12-01T00:00:00Z"))!.end, "2026-11-12T23:59:59.000Z");
  assert.equal(agentCostChart(costs({ since: "" }), fr, "UTC", NOW)!.start, "2026-11-08T10:02:00Z");
});

test("the scale never goes under 0, a cost never being negative, and every point lies inside it", () => {
  const c = agentCostChart(costs({ points: [point("a", "2026-11-08T10:00:00Z", 0), point("b", "2026-11-09T10:00:00Z", 2)] }), fr, "UTC", NOW)!;
  assert.equal(c.min, 0);
  assert.ok(c.max >= 2);
  assert.ok(c.grid[0] === 0 && c.grid.every((g) => g >= 0));
});

test("each session is also a row of the table for a screen reader, with its date and its cost", () => {
  const c = agentCostChart(costs(), fr, "UTC", NOW)!;
  assert.deepEqual(c.rows[1], { key: "s-2", when: "9 nov., 14:02", cost: "1,50\u00a0$US" });
  assert.equal(c.rows.length, 3);
});

test("with no session there is no chart", () => {
  assert.equal(agentCostChart(costs({ points: [] }), fr, "UTC", NOW), null);
});

const usual = (low: number | null, high: number | null, n: number) => ({ sessions: { count: n, mean_usd: 2, median_usd: 1.05, p90_usd: 3, histogram: [], usual: { low, high, n, need: 8 } } });

test("with a usual range the band is drawn between its bounds, and the note gives the bounds, the sessions and the window, in both languages", () => {
  const c = agentCostChart(costs(usual(0.2, 2.6, 40)), fr, "UTC", NOW)!;
  assert.deepEqual(c.band, { low: 0.2, high: 2.6 });
  assert.equal(c.note, "plage habituelle 0,20\u00a0$US – 2,60\u00a0$US · 40 sessions, 7 derniers jours");
  assert.equal(agentCostChart(costs(usual(0.2, 2.6, 40)), en, "UTC", NOW)!.note, "usual range $0.20 – $2.60 · 40 sessions, last 7 days");
});

test("a negative low bound starts the band at 0 and the note says « ≤ high », with no minus and no « 0 – »", () => {
  const c = agentCostChart(costs(usual(-0.4, 2.6, 40)), fr, "UTC", NOW)!;
  assert.deepEqual(c.band, { low: 0, high: 2.6 });
  assert.equal(c.note, "plage habituelle ≤ 2,60\u00a0$US · 40 sessions, 7 derniers jours");
  assert.ok(!/−|-\d|0 –/.test(c.note));
});

test("under the needed sessions the points stay, there is no band, and the note reads the need from the range, over the window", () => {
  const c = agentCostChart(costs(usual(null, null, 5)), fr, "UTC", NOW)!;
  assert.equal(c.band, undefined);
  assert.equal(c.series[0]!.pieces.length, 3);
  assert.equal(c.note, "histoire insuffisante (5/8) sur 7 jours");
  const other = costs({ sessions: { ...usual(null, null, 5).sessions, usual: { low: null, high: null, n: 5, need: 12 } } });
  assert.equal(agentCostChart(other, en, "UTC", NOW)!.note, "insufficient history (5/12) over 7 days");
});

test("an open window says « all time » instead of a number of days", () => {
  assert.equal(agentCostChart(costs({ ...usual(0.2, 2.6, 40), since: "" }), en, "UTC", NOW)!.note, "usual range $0.20 – $2.60 · 40 sessions, all time");
  assert.equal(agentCostChart(costs({ ...usual(null, null, 5), since: "" }), en, "UTC", NOW)!.note, "insufficient history (5/8) over all time");
});

test("the scale holds the band, and a session far above it is the same point as one inside, put at the edge by the chart with its exact cost in its label", () => {
  const pts = [point("in", "2026-11-08T10:00:00Z", 1), point("out", "2026-11-09T10:00:00Z", 4.8)];
  const c = agentCostChart(costs({ ...usual(0.2, 2.6, 40), points: pts }), fr, "UTC", NOW)!;
  assert.ok(c.min <= 0.2 && c.max >= 2.6);
  const [a, b] = c.series[0]!.pieces.flat();
  const bare = ({ v: _v, label: _l, t: _t, id: _i, ...rest }: Record<string, unknown>) => rest;
  assert.deepEqual(bare(a!), bare(b!));
  assert.match(b!.label!, /4,80\u00a0\$US/);
  assert.ok(c.grid[0] === 0 || c.grid[0]! >= 0);
});

test("a screen reader hears the usual range up to its high bound and the median, with no count", () => {
  assert.equal(agentCostChart(costs(usual(0.2, 2.6, 40)), fr, "UTC", NOW)!.label, "Coût de chaque session, la plus ancienne à gauche. plage habituelle jusqu'à 2,60\u00a0$US, médiane 1,05\u00a0$US");
  assert.equal(agentCostChart(costs(usual(-0.4, 2.6, 40)), en, "UTC", NOW)!.label, "Cost of each session, the oldest on the left. usual range up to $2.60, median $1.05");
  assert.equal(agentCostChart(costs(usual(null, null, 5)), en, "UTC", NOW)!.label, "Cost of each session, the oldest on the left");
});

test("the hue of the points comes from a theme token: the series' key has a `--sk-series` rule in the agent's CSS, set to an `--sk-*` token, never left to the default", async () => {
  const { readFileSync } = await import("node:fs");
  const css = readFileSync(new URL("../../../../app/assets/css/components/agent.css", import.meta.url), "utf8");
  const key = agentCostChart(costs(), fr, "UTC", NOW)!.series[0]!.key;
  assert.match(css, new RegExp(`\\[data-series="${key}"\\]\\s*\\{\\s*--sk-series:\\s*var\\(--sk-[a-z0-9-]+\\)`));
});

test("the series' legend names what is drawn (a session per point), not the median, which no line draws", () => {
  assert.equal(agentCostChart(costs(), fr, "UTC", NOW)!.series[0]!.label, "coût d'une session");
  assert.equal(agentCostChart(costs(), en, "UTC", NOW)!.series[0]!.label, "cost of a session");
});
