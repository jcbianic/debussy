import { test } from "node:test";
import assert from "node:assert/strict";
import { inLanguage } from "../../../../../test/i18n.ts";
import { mount } from "../../../../../test/mount.ts";
import type { CardCost, CardDetail } from "../../utils/cards.ts";
import type { CardMeasure } from "../../utils/cardMeasure.ts";
import Figures from "./Figures.vue";

const METRICS = ["lines", "concentration", "hotspots", "coverage", "tests", "complexity", "debts", "structure"] as const;
const measure = (over: Record<string, object> = {}): CardMeasure => ({
  at: "2026-11-30T13:06:12Z", commit: "3f2a1c4", dirty: false, suite: "fast", reference: 238, based: true, report: "none",
  rows: METRICS.map((metric) => ({ metric, card: null, repo: null, files: [], head: null, reads: "absent", why: "", usual: null, out: false, delta: 0, side: null, source: "", state: "plain", ...over[metric] })),
} as CardMeasure);
const cost = { card: 1, total_usd: 10, parts: [{ part: "handler", agent: "o", count: 1, cost_usd: 10 }], models: [], families: [], phases: [] } as unknown as CardCost;
const lead = { work_s: 3600, job_run_s: 0, job_queued_s: 0, jobs_s: 0, wait_s: 0, system_s: 0, total_s: 3600 };
const timeline = { lead, runs: 2, sessions: 1, interventions: 0 } as never;
const gap = (g: object) => ({ measure: "cost", state: "", state_label: "", value: 1, target: 2, over: false, delta: -1, kind: "target", status: "within", low: null, high: 2, n: 0, side: "high", out: false, source: "target", ...g });
const detail = (d: Partial<CardDetail> = {}) => ({ measure: measure(), targets: [], signal: { out: 0, of: 0, others: 0, outside: false, within: false, unranged: 0, n: 0, need: 8 }, ...d }) as unknown as CardDetail;

test("three sections in their order, Coût, Temps and Mesure, each under its title", async () => {
  const { findAll } = await mount(Figures, { detail: detail(), cost, timeline });
  const sections = findAll("[data-test=figures-section]");
  assert.deepEqual(sections.map((s) => s.getAttribute("data-section")), ["cost", "time", "measure"]);
  assert.deepEqual(sections.map((s) => s.querySelector("h3")!.textContent), ["Coût", "Temps", "Mesure"]);
});

test("the cost has its bar, the time its stacked bar, the measure its eight readings", async () => {
  const { find, findAll } = await mount(Figures, { detail: detail(), cost, timeline });
  assert.ok(find("[data-section=cost] [data-test=rail-cost-part]"));
  assert.equal(find("[data-section=time] [data-test=time-total]")!.textContent, "1 h");
  assert.equal(findAll("[data-section=measure] [data-test=measure-module]").length, 8);
});

test("a target is a reading in the section of its figure: the cost's in Coût, the lead's and the stay's in Temps", async () => {
  const targets = [gap({}), gap({ measure: "lead", value: 7200, target: 3600, over: true, delta: 3600 }), gap({ measure: "stay", state: "doing", state_label: "En cours", value: 60, target: 120 })];
  const { findAll } = await mount(Figures, { detail: detail({ targets } as never), cost, timeline });
  const readings = (s: string) => findAll(`[data-section=${s}] [data-test=measure-module]`).filter((m) => /cible/.test(m.textContent!));
  assert.equal(readings("cost").length, 1);
  assert.deepEqual(readings("time").map((r) => r.getAttribute("data-state")), ["out", "in"]);
});

test("a card never measured keeps its message, and a timeline not yet read says it is being read; neither draws an empty chart", async () => {
  const { find, set } = await mount(Figures, { detail: detail({ measure: null } as never), cost, timeline: null });
  assert.equal(find("[data-section=measure] [data-test=measure-none]")!.textContent, "pas encore mesurée");
  assert.equal(find("[data-section=time] [data-test=time-bar]"), null);
  assert.match(find("[data-section=time]")!.textContent!, /Lecture de la chronologie/);
  await set({ cost: null });
  assert.ok(find("[data-section=cost] [data-test=rail-no-cost]"));
});

test("the signal heads the figures with the brick's count, and the attention tone only when one is out", async () => {
  const { find, set } = await mount(Figures, { detail: detail({ signal: { out: 5, of: 11, others: 6, outside: true, unranged: 2, n: 5, need: 8 } } as never), cost, timeline });
  const head = find("[data-test=figures-signal]")!;
  assert.match(head.textContent!, /^\s*5 hors plage, sur 11 chiffres de la carte/);
  assert.match(head.textContent!, /2 sans plage, histoire insuffisante \(5\/8\)/);
  assert.equal(head.getAttribute("data-attention"), "");
  assert.equal(head.querySelector("[data-icon]")!.getAttribute("data-icon"), "i-lucide-triangle-alert");
  assert.equal(find("[data-test=card-figures]")!.firstElementChild, head, "it comes before the first section");
  await set({ detail: detail({ signal: { out: 0, of: 11, others: 11, outside: false, unranged: 0, n: 0, need: 8 } } as never) });
  assert.equal(find("[data-test=figures-signal]")!.hasAttribute("data-attention"), false);
  await set({ detail: detail() });
  assert.equal(find("[data-test=figures-signal]"), null);
});

const out = (metric: string) => ({ [metric]: { state: "out", reads: "value", head: 40, out: true, delta: 12, side: "high", source: "usual", usual: { low: 1, high: 28, n: 9 } } });
const inRange = { state: "in", reads: "value", head: 3, out: false, delta: 0, side: "high", source: "usual", usual: { low: 1, high: 28, n: 9 } };
const ranged = Object.fromEntries(METRICS.map((m) => [m, inRange]));
const calm = () => detail({ measure: measure(ranged), signal: { out: 0, of: 8, others: 8, outside: false, within: true, unranged: 0, n: 0, need: 8 }, targets: [gap({}), gap({ measure: "lead", value: 600, target: 900, delta: -300 })] } as never);
const angry = () => detail({
  measure: measure({ ...ranged, ...out("lines"), ...out("debts") }), signal: { out: 3, of: 10, others: 7, outside: true, unranged: 0, n: 0, need: 8 },
  targets: [gap({}), gap({ measure: "lead", value: 7200, target: 3600, over: true, delta: 3600 })],
} as never);

test("rail: a card in its range shows the cost and the delay that sum it up and « Toutes dans la plage », with nothing out", async () => {
  const { find, findAll } = await mount(Figures, { detail: calm(), cost, timeline, rail: true });
  assert.equal(find("[data-section=cost] [data-test=rail-cost-total]")!.textContent, "10,00\u00a0$US");
  assert.equal(find("[data-section=time] [data-test=time-total]")!.textContent, "1 h");
  assert.match(find("[data-section=measure]")!.textContent!, /Toutes dans la plage/);
  assert.equal(findAll("[data-state=out]").length, 0);
  assert.equal(find("[data-attention]"), null);
  assert.equal(findAll("[data-test=measure-module]").length, 0, "no reading is drawn when none is out");
});

test("rail: three figures out of range show those three, each in its own section, and no summary in their place", async () => {
  const { find, findAll } = await mount(Figures, { detail: angry(), cost, timeline, rail: true });
  const shown = findAll("[data-test=measure-module]");
  assert.equal(shown.length, 3);
  assert.ok(shown.every((m) => m.getAttribute("data-state") === "out"));
  assert.deepEqual(findAll("[data-section=measure] [data-test=measure-module]").map((m) => m.getAttribute("data-metric")), ["lines", "debts"]);
  assert.equal(findAll("[data-section=time] [data-test=measure-module]").length, 1);
  assert.equal(find("[data-section=time] [data-test=time-total]"), null);
  assert.equal(find("[data-section=measure]")!.textContent!.includes("Toutes dans la plage"), false);
  assert.match(find("[data-test=figures-others]")!.textContent!, /^\s*7 autres dans la plage ou sans plage/);
});

test("rail: « N autres » is the number of readings not drawn, and the link opens the Metrics tab", async () => {
  const { find, emitted } = await mount(Figures, { detail: angry(), cost, timeline, rail: true });
  (find("[data-test=figures-open]") as HTMLButtonElement).click();
  assert.deepEqual(emitted.open, [[]]);
});

test("the rail and the tab read a figure the same way: same words, same state", async () => {
  const d = angry();
  const tab = await mount(Figures, { detail: d, cost, timeline });
  const rail = await mount(Figures, { detail: d, cost, timeline, rail: true });
  const read = (m: Element) => [m.getAttribute("aria-label"), m.getAttribute("data-state"), m.getAttribute("data-metric"), m.querySelector("[data-test=measure-figure]")!.textContent, m.querySelector("[data-test=measure-out]")?.textContent];
  const railed = rail.findAll("[data-test=measure-module]").map(read);
  const tabbed = tab.findAll("[data-test=measure-module]").filter((m) => m.getAttribute("data-state") === "out").map(read);
  assert.equal(railed.length, 3);
  assert.deepEqual(railed, tabbed);
});

test("the cost is a bar as wide as each part's cost, the models in a line, and the legend names each part's amount", async () => {
  const split = { card: 1, total_usd: 10, parts: [{ part: "handler", agent: "o", count: 1, cost_usd: 6 }, { part: "delegation", agent: "a", count: 2, cost_usd: 4 }], models: [], families: [{ family: "sonnet", cost_usd: 8, estimated: false }, { family: "opus", cost_usd: 2, estimated: false }], phases: [] } as unknown as CardCost;
  const { find, findAll } = await mount(Figures, { detail: detail(), cost: split, timeline });
  assert.equal(find("[data-test=rail-cost-total]")!.textContent, "10,00\u00a0$US");
  assert.match(find("[data-section=cost]")!.textContent!, /Sonnet 80 % · Opus 20 %/);
  assert.deepEqual(findAll("[data-test=rail-cost-part]").map((p) => [p.getAttribute("data-part"), (p as HTMLElement).style.flexGrow]), [["handler", "60"], ["delegation", "40"]]);
  assert.match(find("[data-section=cost] .rail-legend")!.textContent!, /Handler\s*6,00\u00a0\$US/);
});


test("rail: « Toutes dans la plage » is the brick's word: not said for eight absent readings, nor for readings without a range, nor for no figure tracked", async () => {
  const absent = detail({ signal: { out: 0, of: 0, others: 0, outside: false, within: false, unranged: 0, n: 0, need: 8 } } as never);
  const a = await mount(Figures, { detail: absent, cost, timeline, rail: true });
  assert.equal(a.find("[data-test=figures-all-in]"), null);
  assert.ok(a.find("[data-test=figures-untracked]"), "the section says no figure is tracked");
  const short = detail({ measure: measure(Object.fromEntries(METRICS.map((m) => [m, { state: "short", reads: "value", head: 1, side: "high", source: "usual" }]))), signal: { out: 0, of: 8, others: 8, outside: false, within: false, unranged: 8, n: 3, need: 8 } } as never);
  const s = await mount(Figures, { detail: short, cost, timeline, rail: true });
  assert.equal(s.find("[data-test=figures-all-in]"), null);
  assert.match(s.find("[data-section=measure]")!.textContent!, /8 sans plage, histoire insuffisante \(3\/8\)/);
});

test("rail: the Runs, Sessions and Interventions counts are the tab's: the rail keeps what is out or the value that sums up", async () => {
  const rail = await mount(Figures, { detail: calm(), cost, timeline, rail: true });
  assert.equal(rail.find("[data-test=rail-metrics]"), null);
  const tab = await mount(Figures, { detail: calm(), cost, timeline });
  assert.ok(tab.find("[data-test=rail-metrics]"));
});

test("a card with no delay says its time is absent and why, in the tab and in the rail, never a hole", async () => {
  const failed = { lead: null, lead_why: "failed", runs: 2, sessions: 1, interventions: 0 } as never;
  for (const rail of [false, true]) {
    const { find } = await mount(Figures, { detail: calm(), cost, timeline: failed, rail });
    assert.equal(find("[data-section=time] [data-test=time-absent]")!.textContent, "absent · la carte a échoué");
  }
});

test("a reading in its range says so in words and draws its track with a band and a mark", async () => {
  const { find } = await mount(Figures, { detail: calm(), cost, timeline });
  const m = find("[data-section=measure] [data-test=measure-module]")!;
  assert.match(m.textContent!, /dans la plage/);
  assert.ok(m.querySelector("[data-test=reading-band]") && m.querySelector("[data-test=reading-mark]"));
});

test("rail: when the figures out of range are the cost's or the delay's, the measure section says nothing comes out of it, never only its title", async () => {
  const out = detail({ signal: { out: 2, of: 11, others: 9, outside: true, within: false, unranged: 0, n: 5, need: 8 } } as never);
  const { find } = await mount(Figures, { detail: out, cost, timeline, rail: true });
  assert.equal(find("[data-test=figures-all-in]"), null);
  assert.equal(find("[data-section=measure] [data-test=figures-nothing-here]")!.textContent!.trim(), "Rien ne sort ici");
});

test("a cost not read says it is being read; « no run has cost » is only said of a cost read at 0 (UX 51)", async () => {
  const said = async (c: unknown) => (await mount(Figures, { detail: detail(), cost: c, timeline: null } as never)).find("[data-section=cost] [data-test=rail-no-cost]")?.textContent;
  assert.match((await said(null))!, /^Lecture du coût…$/);
  assert.equal(await said({ ...cost, total_usd: 0 }), "Aucun run n'a encore coûté.");
  assert.equal(await said(cost), undefined);
  await inLanguage("en", async () => { assert.match((await said(null))!, /^Reading/); });
});
