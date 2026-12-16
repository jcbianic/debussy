import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import CaptureZoneList from "./CaptureZoneList.vue";

const z = { x: 0.1, y: 0.1, w: 0.2, h: 0.1 };
const zones = [
  { artifact: 22, n: 1, side: "after" as const, state: "sent" as const, zone: z, text: "Envoyée" },
  { artifact: 21, n: 2, side: "before" as const, state: "pending" as const, zone: z, text: "Dans le tampon", index: 3 },
  { artifact: 22, n: 3, side: "after" as const, state: "draft" as const, zone: z, text: "" },
];
const props = { zones, hot: null };

test("each zone has its number, its side, its state and its note; the title counts them", async () => {
  const { find, findAll } = await mount(CaptureZoneList, props);
  assert.match(find("[data-test=zone-list-title]")!.textContent!, /Zones de cette capture · 3/);
  const rows = findAll("[data-test=zone-row]");
  assert.deepEqual(rows.map((r) => r.querySelector(".zn")!.textContent), ["1", "2", "3"]);
  assert.deepEqual(rows.map((r) => r.getAttribute("data-state")), ["sent", "pending", "draft"]);
  assert.match(rows[0]!.textContent!, /après\s*·\s*envoyée\s*Envoyée/);
  assert.match(rows[1]!.textContent!, /avant\s*·\s*dans le tampon\s*Dans le tampon/);
  assert.match(rows[2]!.textContent!, /brouillon/);
});

test("no zone says how to make one", async () => {
  const { find } = await mount(CaptureZoneList, { zones: [], hot: null });
  assert.match(find("[data-test=zone-list-none]")!.textContent!, /Aucune zone/);
  assert.equal(find("[data-test=zone-list-title]")!.textContent!.trim(), "Zones de cette capture");
});

test("a pencil and a bin only for a zone in the buffer; the bin discards it by its place in the buffer", async () => {
  const { findAll, emitted } = await mount(CaptureZoneList, props);
  const rows = findAll("[data-test=zone-row]");
  assert.deepEqual(rows.map((r) => !!r.querySelector("[data-test=zone-edit]")), [false, true, false]);
  assert.deepEqual(rows.map((r) => !!r.querySelector("[data-test=zone-discard]")), [false, true, false]);
  (rows[1]!.querySelector("[data-test=zone-discard]") as HTMLButtonElement).click();
  assert.deepEqual(emitted.discard, [[3]]);
});

test("the pencil edits the note in place: Enter amends it, Escape leaves it as it was", async () => {
  const { find, findAll, emitted } = await mount(CaptureZoneList, props);
  (findAll("[data-test=zone-edit]")[0] as HTMLButtonElement).click();
  await Promise.resolve();
  const field = find("[data-test=zone-row-note]") as HTMLTextAreaElement;
  assert.equal(field.value, "Dans le tampon");
  field.value = "Corrigée";
  field.dispatchEvent(new Event("input"));
  field.dispatchEvent(new KeyboardEvent("keydown", { key: "Enter", bubbles: true, cancelable: true }));
  await Promise.resolve();
  assert.deepEqual(emitted.amend, [[3, "Corrigée"]]);
  assert.equal(find("[data-test=zone-row-note]"), null, "back to reading");
  (findAll("[data-test=zone-edit]")[0] as HTMLButtonElement).click();
  await Promise.resolve();
  find("[data-test=zone-row-edit]")!.dispatchEvent(new KeyboardEvent("keydown", { key: "Escape", bubbles: true }));
  await Promise.resolve();
  assert.equal(find("[data-test=zone-row-note]"), null);
  assert.equal(emitted.amend!.length, 1);
});

test("hovering a row tells which zone is hot, and the hot one is marked", async () => {
  const { findAll, emitted, set } = await mount(CaptureZoneList, props);
  const row = findAll("[data-test=zone-row]")[1]!;
  row.dispatchEvent(new MouseEvent("pointerenter"));
  row.dispatchEvent(new MouseEvent("pointerleave"));
  assert.deepEqual(emitted.hot, [[2], [null]]);
  await set({ hot: 2 });
  assert.deepEqual(findAll("[data-test=zone-row]").map((r) => r.hasAttribute("data-hot")), [false, true, false]);
});

test("a thumbnail and the number open the capture on the zone", async () => {
  const { findAll, emitted } = await mount(CaptureZoneList, { ...props, src: (artifact: number) => `/api/cards/16/artifacts/${artifact}` });
  const rows = findAll("[data-test=zone-row]");
  assert.equal(rows[0]!.querySelector("[data-test=zone-thumb] img")!.getAttribute("src"), "/api/cards/16/artifacts/22");
  (rows[1]!.querySelector("[data-test=zone-thumb]") as HTMLElement).click();
  (rows[0]!.querySelector(".zn") as HTMLElement).click();
  assert.deepEqual(emitted.show, [[zones[1]], [zones[0]]]);
  assert.equal(rows[2]!.querySelector("[data-test=zone-thumb]"), null, "a draft has no thumbnail yet");
});

test("542:C6 the empty list names the key only when it is given one", async () => {
  const bare = await mount(CaptureZoneList, { zones: [], hot: null });
  assert.doesNotMatch(bare.find("[data-test=zone-list-none]")!.textContent!, /\(z\)|\(/);
  const keyed = await mount(CaptureZoneList, { zones: [], hot: null, zoneKey: "X" });
  assert.match(keyed.find("[data-test=zone-list-none]")!.textContent!, /Zone \(X\)/);
});

test("542:C6 a prototype's empty list names the key only when it is given one", async () => {
  const bare = await mount(CaptureZoneList, { zones: [], hot: null, of: "prototype" });
  assert.doesNotMatch(bare.find("[data-test=zone-list-none]")!.textContent!, /\(/);
  const keyed = await mount(CaptureZoneList, { zones: [], hot: null, of: "prototype", zoneKey: "X" });
  assert.match(keyed.find("[data-test=zone-list-none]")!.textContent!, /Zone \(X\)/);
});
