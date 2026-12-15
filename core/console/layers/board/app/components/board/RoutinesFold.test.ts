import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import RoutinesFold from "./RoutinesFold.vue";

const NOW = Date.parse("2026-11-10T10:18:00Z");
const routine = (id: string, held: string, more = {}) => ({
  routine: { id, label: `Routine ${id}`, every: 30, title: "T", type: "", brief: "", quota: "", places: 0, empty: false },
  on: held !== "off", card: 12, last_at: "2026-11-10T10:00:00Z", next_at: "2026-11-10T10:30:00Z", held, why: `why ${held}`, ...more,
});
const props = (more = {}) => ({ board: "flux", routines: [routine("a", "waiting"), routine("b", "running")], clock: () => NOW, busy: false, failure: "", ...more });
const fold = "[data-test=board-page-routines]";
const count = (find: (s: string) => Element | null) => find(`${fold} .fold__head b.num`);

test("470:C2 the section carries the count of blocked routines in the alert tone, none when 0", async () => {
  const { find, set } = await mount(RoutinesFold, props());
  assert.equal(find(`${fold} .fold__title`)!.textContent, "Routines");
  assert.equal(count(find), null);   // what waits or works is the normal state: no alert
  await set({ routines: [routine("a", "off"), routine("b", "quota"), routine("c", "paused"), routine("d", "waiting")] });
  assert.equal(count(find)!.textContent, "2");
  assert.equal(count(find)!.getAttribute("data-tone"), "warn");
  assert.equal(count(find)!.getAttribute("aria-label"), "2 routines retenues");
  await set({ routines: [routine("a", "places")] });
  assert.equal(count(find)!.getAttribute("aria-label"), "1 routine retenue");
});

test("470:C3 Lancer, Couper and the head are asked through it, busy and failure reaching them", async () => {
  const { find, set, emitted } = await mount(RoutinesFold, props());
  (find("[data-test=board-routine-a] [data-test=board-routine-run]") as HTMLElement).click();
  (find("[data-test=board-routine-a] [data-test=board-routine-switch]") as HTMLElement).click();
  (find("[data-test=board-routine-b] [data-test=board-routine-open]") as HTMLElement).click();
  assert.deepEqual(emitted.run, [["a"]]);
  assert.deepEqual(emitted.switch, [["a", false]]);
  assert.deepEqual(emitted.open, [["b"]]);
  await set({ busy: true, failure: "Déjà une carte" });
  assert.ok((find("[data-test=board-routine-run]") as HTMLButtonElement).disabled);
  assert.equal(find("[data-test=board-routine-error]")!.textContent!.trim(), "Déjà une carte");
});

test("470:C6 the fold hands the routine asked to its list, which rings it", async () => {
  const { find } = await mount(RoutinesFold, props({ chosen: "b" }));
  assert.equal(find(`${fold} [data-test=board-routine-b]`)!.hasAttribute("data-chosen"), true);
  assert.equal(find(`${fold} [data-test=board-routine-a]`)!.hasAttribute("data-chosen"), false);
});
