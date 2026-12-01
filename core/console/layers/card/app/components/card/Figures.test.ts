import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import type { CardCost, CardDetail } from "../../utils/cards.ts";
import type { CardMeasure } from "../../utils/cardMeasure.ts";
import Figures from "./Figures.vue";

const METRICS = ["lines", "concentration", "hotspots", "coverage", "tests", "complexity", "debts", "structure"] as const;
const measure = (over: Record<string, object> = {}): CardMeasure => ({
  at: "2026-11-30T13:06:12Z", commit: "3f2a1c4", dirty: false, suite: "fast", reference: 238, based: true, report: "none",
  rows: METRICS.map((metric) => ({ metric, card: null, repo: null, files: [], head: null, reads: "absent", why: "", usual: null, out: false, delta: 0, side: null, source: "", ...over[metric] })),
} as CardMeasure);
const cost = { card: 1, total_usd: 10, parts: [{ part: "handler", agent: "o", count: 1, cost_usd: 10 }], models: [], families: [], phases: [] } as unknown as CardCost;
const lead = { work_s: 3600, job_run_s: 0, job_queued_s: 0, wait_s: 0, system_s: 0, total_s: 3600 };
const timeline = { lead, runs: 2, sessions: 1, interventions: 0 } as never;
const gap = (g: object) => ({ measure: "cost", state: "", state_label: "", value: 1, target: 2, over: false, delta: -1, ...g });
const detail = (d: Partial<CardDetail> = {}) => ({ measure: measure(), targets: [], signal: { out: 0, of: 0, unranged: 0, n: 0, need: 8 }, ...d }) as unknown as CardDetail;

test("three sections in their order, Coût, Temps and Mesure, each under its title", async () => {
  const { findAll } = await mount(Figures, { detail: detail(), cost, timeline });
  const sections = findAll("[data-test=figures-section]");
  assert.deepEqual(sections.map((s) => s.getAttribute("data-section")), ["cost", "time", "measure"]);
  assert.deepEqual(sections.map((s) => s.querySelector("h3")!.textContent), ["Coût", "Temps", "Mesure"]);
});

test("the cost has its bar, the time its stacked bar, the measure its eight readings", async () => {
  const { find, findAll } = await mount(Figures, { detail: detail(), cost, timeline });
  assert.ok(find("[data-section=cost] [data-test=rail-cost-part]"));
  assert.equal(find("[data-section=time] [data-test=time-total]")!.textContent, "1 h 00");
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
  const { find, set } = await mount(Figures, { detail: detail({ signal: { out: 5, of: 11, unranged: 2, n: 5, need: 8 } } as never), cost, timeline });
  const head = find("[data-test=figures-signal]")!;
  assert.match(head.textContent!, /^\s*5 hors plage, sur 11 chiffres de la carte/);
  assert.match(head.textContent!, /2 sans plage, histoire insuffisante \(5\/8\)/);
  assert.equal(head.getAttribute("data-attention"), "");
  assert.equal(head.querySelector("[data-icon]")!.getAttribute("data-icon"), "i-lucide-triangle-alert");
  assert.equal(find("[data-test=card-figures]")!.firstElementChild, head, "it comes before the first section");
  await set({ detail: detail({ signal: { out: 0, of: 11, unranged: 0, n: 0, need: 8 } } as never) });
  assert.equal(find("[data-test=figures-signal]")!.hasAttribute("data-attention"), false);
  await set({ detail: detail() });
  assert.equal(find("[data-test=figures-signal]"), null);
});
