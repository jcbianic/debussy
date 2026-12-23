import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import type { Capacity, Summary } from "../../utils/sessions.ts";
import State from "./State.vue";

const CAPACITY: Capacity = { running: 1, cap: 4, waiting: 0, paused: false, budget_usd: null, period: "day", spent: 0, budget_held: false, budget_recomputed: false, pace_held: "", runner: "" };
const summary = (statuses: Record<string, number>): Summary => ({ statuses, spent_day: 1.5, spent_week: 12 });
const props = (statuses: Record<string, number>, status = "all") => ({ summary: summary(statuses), capacity: CAPACITY, status });

test("the statuses present are counted, the most pressing first, and their sum heads the fold", async () => {
  const { find, findAll } = await mount(State, props({ done: 3, running: 2, failed: 1, held: 0 }));
  const rows = findAll("[data-test=state] button").map((b) => [b.querySelector("[data-test=status]")!.textContent, b.querySelector("b")!.textContent]);
  assert.deepEqual(rows, [["en cours", "2"], ["en échec", "1"], ["terminée", "3"]]);
  assert.equal(find(".fold__head .num")!.textContent, "6");
});

test("clicking a status filters the table by it; clicking the chosen one again shows them all", async () => {
  const { findAll, emitted, set } = await mount(State, props({ running: 2, done: 3 }));
  const running = () => findAll("[data-test=state] button")[0]!;
  assert.equal(running().getAttribute("aria-pressed"), "false");
  (running() as HTMLButtonElement).click();
  assert.deepEqual(emitted.filter, [["running"]]);
  await set({ status: "running" });
  assert.equal(running().getAttribute("aria-pressed"), "true");
  (running() as HTMLButtonElement).click();
  assert.deepEqual(emitted.filter, [["running"], ["all"]]);
});

test("with nothing to count it says so", async () => {
  const { find } = await mount(State, props({}));
  assert.equal(find("[data-test=state]"), null);
  assert.equal(find(".sess-state__none")!.textContent, "Rien à compter pour l'instant.");
});
