import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import Grid from "./Grid.vue";

const intake = (n: number, title: string, more: Record<string, unknown> = {}) =>
  ({ key: `intake:${n}`, source: "idea", title, brief: "", board: "", group: "", type: "", triage: "ready", reason: "", done_by: null, merged_into: "", card: null, horizon: "", created_at: "2026-11-28T10:00:00Z", created_by: "director", created_by_name: "director", ...more });
const tile = (n: number, title: string, more: Record<string, unknown> = {}) => ({ kind: "intake", intake: intake(n, title, more) });
const columns = [
  { key: "now", tiles: [tile(1, "Premier"), tile(2, "Second")] },
  { key: "next", tiles: [] },
  { key: "later", tiles: [] },
  { key: "", tiles: [tile(3, "Libre")] },
];

test("the columns come in the order the plan gives, the empty ones in place, and the one for what has no horizon last", async () => {
  const { findAll } = await mount(Grid, { columns });
  const heads = findAll("[data-test=plan-column-head]").map((h) => `${h.firstChild?.textContent} ${h.querySelector("span")?.textContent}`);
  assert.deepEqual(heads, ["Maintenant 2", "Ensuite 0", "Plus tard 0", "Sans horizon 1"]);
  assert.deepEqual(findAll("[data-test=plan-column]").map((c) => c.querySelectorAll("[data-test=plan-tile]").length), [2, 0, 0, 1]);
});

test("a tile says its title and, for an issue, its number; it shows no emitted id", async () => {
  const { find } = await mount(Grid, { columns: [{ key: "now", tiles: [tile(1, "Le tableau", { source: "issue:acme/produit#12" })] }] });
  const text = find("[data-test=plan-tile]")!.textContent ?? "";
  assert.match(text, /Le tableau/);
  assert.match(text, /#12/);
  assert.doesNotMatch(text, /intake:1/);
});

test("choosing an horizon on a tile asks to place it there, after the last one of that column", async () => {
  const { findAll, emitted } = await mount(Grid, { columns });
  const select = findAll("[data-test=plan-tile-horizon]")[2] as HTMLSelectElement;   // « Libre », in none
  select.value = "now";
  select.dispatchEvent(new Event("change"));
  assert.deepEqual(emitted.place, [["intake:3", "now", "intake:2"]]);
});

test("a tile dropped on a column asks to place it there", async () => {
  const { findAll, emitted } = await mount(Grid, { columns });
  const dropped = new Event("drop", { bubbles: true, cancelable: true });
  Object.assign(dropped, { dataTransfer: { getData: () => "intake:3" } });
  findAll("[data-test=plan-column]")[1]!.dispatchEvent(dropped);
  assert.deepEqual(emitted.place, [["intake:3", "next", ""]]);
});
