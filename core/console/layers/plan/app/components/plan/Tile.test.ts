import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import Tile from "./Tile.vue";

const intake = (more: Record<string, unknown> = {}) =>
  ({ key: "intake:1", source: "idea", title: "Un tri", brief: "", board: "fnmcdm", board_name: "Boutique", group: "", type: "idea", triage: "ready", reason: "", done_by: null, merged_into: "", card: null, horizon: "now", feature: "", created_at: "2026-12-01T10:00:00Z", created_by: "director", created_by_name: "director", blockers: [], blocked: false, frontier: true, ...more });
const blocker = { key: "intake:2", title: "Le cadre", phase: "working", holds: true };

test("a ready intake nothing blocks offers « Armer »", async () => {
  const { find } = await mount(Tile, { intake: intake(), horizons: [], horizon: "now" });
  assert.ok(find("[data-test=plan-tile-arm]"));
  assert.equal(find("[data-test=plan-blocker]"), null);
});

test("a blocked intake offers no « Armer », says « bloquée » and what it waits for", async () => {
  const { find } = await mount(Tile, { intake: intake({ blocked: true, frontier: false, blockers: [blocker] }), horizons: [], horizon: "now" });
  assert.equal(find("[data-test=plan-tile-arm]"), null);
  assert.match(find("[data-test=plan-tile]")!.textContent ?? "", /bloquée/);
  assert.match(find("[data-test=plan-blocker]")!.textContent ?? "", /bloquée par Le cadre/);
});

test("an intake whose blockers are all finished is no longer blocked: « Armer » is back", async () => {
  const done = { ...blocker, phase: "finished", holds: false };
  const { find } = await mount(Tile, { intake: intake({ blockers: [done] }), horizons: [], horizon: "now" });
  assert.ok(find("[data-test=plan-tile-arm]"));
});

test("an intake addressed to a Director is said by their display name, never their login; one addressed to nobody says nothing", async () => {
  const to = await mount(Tile, { intake: intake({ addressee: "boris", addressee_name: "Boris Vian" }), horizons: [], horizon: "now" });
  assert.equal(to.find("[data-test=plan-tile-addressee]")!.textContent?.trim(), "→ Boris Vian");
  const nobody = await mount(Tile, { intake: intake(), horizons: [], horizon: "now" });
  assert.equal(nobody.find("[data-test=plan-tile-addressee]"), null);
});

test("a tile says its board by its name, with the board's mark, and never by its id, which it gives to copy", async () => {
  const { find, emitted } = await mount(Tile, { intake: intake(), horizons: [], horizon: "now", looks: { fnmcdm: { icon: "i-lucide-store", color: "teal" } } });
  const board = find("[data-test=plan-tile-board]")!;
  assert.equal(board.textContent?.trim(), "Boutique");
  assert.equal(board.querySelector(".mark")!.getAttribute("data-tint"), "teal");
  assert.doesNotMatch(find("[data-test=plan-tile]")!.textContent ?? "", /fnmcdm/);
  (find("[data-test=copy-id]") as HTMLElement).click();
  assert.deepEqual(emitted.copy, [["fnmcdm"]]);
});

test("a tile on no board says none and offers no id to copy", async () => {
  const { find } = await mount(Tile, { intake: intake({ board: "", board_name: "" }), horizons: [], horizon: "now" });
  assert.equal(find("[data-test=plan-tile-board]"), null);
  assert.equal(find("[data-test=copy-id]"), null);
});
