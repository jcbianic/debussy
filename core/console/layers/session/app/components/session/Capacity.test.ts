import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import type { Capacity as CapacityView } from "../../utils/sessions.ts";
import Capacity from "./Capacity.vue";

const CAPACITY: CapacityView = { running: 1, cap: 4, waiting: 2, paused: false, budget_usd: null, period: "day", spent: 0, budget_held: false, budget_recomputed: false, pace_held: "", runner: "" };
const draw = (more: Partial<CapacityView> = {}) => mount(Capacity, { capacity: { ...CAPACITY, ...more } });

test("the runs, the messages waiting and the pause are drawn", async () => {
  const { find } = await draw({ paused: true });
  assert.match(find("[data-test=capacity]")!.textContent ?? "", /1\/4 en cours.*2 message\(s\) en attente.*PAUSE/s);
});

test("with no budget the line is not there", async () => {
  const { find } = await draw();
  assert.equal(find("[data-test=capacity-budget]"), null);
});

test("under the budget it says spent over the ceiling and the period, neutral, with what spent counts", async () => {
  const { find } = await draw({ budget_usd: 10, period: "week", spent: 3.5 });
  const line = find("[data-test=capacity-budget]")!;
  assert.match(line.textContent ?? "", /budget \$3\.50 \/ \$10\.00 \(7 j\)/);
  assert.match(find("[data-test=capacity-budget-note]")!.textContent ?? "", /dépensé = runs terminés/);   // said on screen, not in a tooltip
  assert.equal(find("[data-test=capacity-budget-held]"), null);
});

test("a reached budget is a warning", async () => {
  const { find } = await draw({ budget_usd: 10, spent: 10, budget_held: true });
  assert.match(find("[data-test=capacity-budget]")!.textContent ?? "", /\$10\.00 \/ \$10\.00 \(24 h\)/);
  assert.ok(find("[data-test=capacity-budget-held]"));
});

test("a period the console does not know is shown as the domain named it", async () => {
  const { find } = await draw({ budget_usd: 10, period: "year" as never });
  assert.match(find("[data-test=capacity-budget]")!.textContent ?? "", /\(year\)/);
});
