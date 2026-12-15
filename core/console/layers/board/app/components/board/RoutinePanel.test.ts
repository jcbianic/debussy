import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import { gateway, settle, startEach } from "../../../../../test/composable.ts";
import RoutinePanel from "./RoutinePanel.vue";

startEach(import.meta.url);

const routine = (more = {}) => ({
  routine: { id: "hygiene", label: "Hygiène d'architecture", every: 360, title: "T", type: "", brief: "Relis l'architecture.", quota: "", places: 0, empty: false },
  on: true, card: 51, last_at: "2026-11-19T04:12:00Z", next_at: "2026-11-19T10:12:00Z", held: "waiting", why: "", ...more,
});
const states = [{ id: "todo", label: "À faire", end: "" }];
const base = { open: true, board: { id: "flux", name: "Flux" }, routine: routine(), clock: () => Date.parse("2026-11-19T10:00:00Z"), busy: false, failure: "", states };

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

test("470:C4 the brief is folded by default and unfolds; « Ses cartes » follows it", async () => {
  gateway.on("GET /api/cards", { cards: [{ id: 51, title: "T", state: "todo", archived_at: null, created_at: "2026-11-19T04:12:00Z" }], total: 1, activity: {} });
  const { find, findAll } = await mount(RoutinePanel, base);
  await settle();
  const brief = find("[data-test=stewards-brief]")!;
  assert.ok(brief.closest(".clamp"));   // BaseClamp: two lines, a button when the text is longer
  const cards = find("[data-test=routine-cards]")!;
  assert.ok(brief.compareDocumentPosition(cards) & 4);   // the cards come after the brief
  assert.equal(findAll("[data-test=routine-card]").length, 1);
  assert.deepEqual(gateway.to("GET /api/cards").map((c) => c.query), [{ board: "flux", routine: "hygiene", all: true, limit: 10 }]);
});
