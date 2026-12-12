import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import RoutinePanel from "./RoutinePanel.vue";

const routine = (more = {}) => ({
  routine: { id: "hygiene", label: "Hygiène d'architecture", every: 360, title: "T", type: "", brief: "Relis l'architecture.", quota: "", places: 0, empty: false },
  on: true, card: 51, last_at: "2026-11-19T04:12:00Z", next_at: "2026-11-19T10:12:00Z", held: "waiting", why: "", ...more,
});
const base = { open: true, board: { id: "flux", name: "Flux" }, routine: routine(), now: Date.parse("2026-11-19T10:00:00Z"), busy: false, failure: "" };

test("its title is the routine's label, its context the board's; no head, its acts are emitted", async () => {
  const { find, emitted } = await mount(RoutinePanel, base);
  assert.equal(find("[data-slideover]")!.getAttribute("data-slideover"), "Hygiène d'architecture");
  assert.match(find("[data-slideover]")!.textContent!, /Flux/);
  assert.ok(find("[data-test=board-routine-hygiene]"));
  assert.equal(find("[data-test=board-routine-open]"), null);
  assert.equal(find("[data-test=board-routine-last]"), null);
  assert.equal(find("[data-test=stewards-brief]")!.textContent!.trim(), "Relis l'architecture.");
  (find("[data-test=board-routine-run]") as HTMLElement).click();
  (find("[data-test=board-routine-switch]") as HTMLElement).click();
  assert.deepEqual(emitted.run, [["hygiene"]]);
  assert.deepEqual(emitted.switch, [["hygiene", false]]);
});

test("a routine the file no longer declares draws nothing", async () => {
  const { find } = await mount(RoutinePanel, { ...base, routine: undefined });
  assert.equal(find("[data-test=board-routine-hygiene]"), null);
});
