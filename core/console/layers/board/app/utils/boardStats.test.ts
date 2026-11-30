import { test } from "node:test";
import assert from "node:assert/strict";
import type { BoardStats } from "./boardStats.ts";
import { boardTargetRows } from "./boardStats.ts";
import { tongueOf } from "../../../../test/i18n.ts";
const FR_TONGUE = tongueOf("fr");

test("a board's types with a target are worded one row each: the median beside its target, over it marked", () => {
  const type = (t: Partial<BoardStats["by_type"][number]>): BoardStats["by_type"][number] => ({ type: "m", label: "Moyenne", cards: 3, cost_median_usd: 1.8, cost_target_usd: 2, lead_median_s: 7200, lead_target_s: 3600, ...t });
  assert.deepEqual(boardTargetRows([], FR_TONGUE), []);
  const rows = boardTargetRows([type({}), type({ type: "s", label: "Petite", cost_median_usd: 2.5, lead_median_s: null }), type({ type: "l", label: "Grande", cost_target_usd: null, lead_target_s: null, cards: 0, cost_median_usd: null, lead_median_s: null })], FR_TONGUE);
  assert.deepEqual(rows.map((r) => [r.label, r.cost.text, r.cost.miss, r.lead.text, r.lead.miss]), [
    ["Moyenne", "$1.80 / $2.00", false, "2 h 00 / 1 h 00", true],
    ["Petite", "$2.50 / $2.00", true, "—", false],
    ["Grande", "—", false, "—", false],
  ]);
});

test("a type with no target for a measure shows its median alone, its target « — » titled « sans cible »", () => {
  const [row] = boardTargetRows([{ type: "m", label: "Moyenne", cards: 2, cost_median_usd: 1.8, cost_target_usd: null, lead_median_s: 600, lead_target_s: 900 }], FR_TONGUE);
  assert.deepEqual([row!.cost.text, row!.cost.title, row!.cost.miss], ["$1.80 / —", "sans cible", false]);
  assert.deepEqual([row!.lead.text, row!.lead.title], ["10 min / 15 min", ""]);
});
