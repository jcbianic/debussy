import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import CaptureSeen from "./CaptureSeen.vue";

const click = (el: Element | null) => (el as HTMLButtonElement).click();
const rows = [
  { pos: 0, key: "board", keyLabel: "Le board", where: "mobile · dark", state: { mark: "conform", pending: true, note: false } },
  { pos: 1, key: "card", keyLabel: "La carte", where: "sans axe", state: { pending: false, note: false } },
];
const tally = { conform: 1, adjust: 0, none: 1, pending: 1 };
const props = { rows, tally, count: 1, to: "Vivaldi", busy: false, failure: "" };

test("« Tout vu » lists each config with its state, « En attente » when it waits, and a « Revoir » that goes back to it", async () => {
  const { find, emitted } = await mount(CaptureSeen, props);
  assert.match(find("[data-test=card-seen]")!.textContent!, /Tout vu · 2 configs/);
  assert.match(find("[data-test=card-seen-row-0]")!.textContent!, /Le board · mobile · dark\s*conforme\s*En attente/);
  assert.match(find("[data-test=card-seen-row-1]")!.textContent!, /La carte · sans axe\s*sans avis/);
  assert.equal(find("[data-test=card-seen-row-0]")!.getAttribute("data-open"), null);
  assert.equal(find("[data-test=card-seen-row-1]")!.getAttribute("data-open"), "true");
  click(find("[data-test=card-seen-review-1]"));
  assert.deepEqual(emitted.go, [[1]]);
});

test("it sums up, and warns of the configs that leave with no mark", async () => {
  const { find } = await mount(CaptureSeen, props);
  assert.match(find("[data-test=card-seen-lead]")!.textContent!, /1 conforme · 0 à ajuster · 1 sans avis/);
  assert.match(find("[data-test=card-seen-lead]")!.textContent!, /sans appréciation/);
});

test("the summary field and « Envoyer la revue » send through the same `send(summary)`; nothing waiting, nothing to send", async () => {
  const { find, emitted, set } = await mount(CaptureSeen, props);
  const field = find("[data-test=card-seen-summary]") as HTMLTextAreaElement;
  field.value = " Un mot ";
  field.dispatchEvent(new Event("input"));
  await Promise.resolve();
  assert.match(find("[data-test=card-seen-send]")!.textContent!, /Envoyer la revue\s*1/);
  find("[data-test=card-seen-form]")!.dispatchEvent(new Event("submit", { cancelable: true }));
  assert.deepEqual(emitted.send, [["Un mot"]]);
  await set({ count: 0 });
  assert.equal(find("[data-test=card-seen-form]"), null);
  assert.match(find("[data-test=card-seen]")!.textContent!, /Rien en attente/);
});

test("it counts the zones that wait in its lead, beside the marks", async () => {
  const { find, set } = await mount(CaptureSeen, props);
  assert.doesNotMatch(find("[data-test=card-seen-lead]")!.textContent!, /zone/);
  await set({ zones: 2 });
  assert.match(find("[data-test=card-seen-lead]")!.textContent!, /1 conforme · 0 à ajuster · 1 sans avis · 2 zones en attente/);
});

test("Tout vu lists the pending zones, each with its thumbnail, its place and its note", async () => {
  const items = [
    { index: 0, pos: 1, src: "/api/cards/16/artifacts/23", zone: { x: 0.1, y: 0.1, w: 0.2, h: 0.2 }, where: "La carte · sans axe", place: "après, zone 10–30 % × 10–30 %", text: "Le bouton déborde." },
    { index: 2, pos: 0, src: "/api/cards/16/artifacts/21", zone: { x: 0.5, y: 0.5, w: 0, h: 0 }, where: "Le board · mobile · dark", place: "avant, point 50 % × 50 %", text: "Ici." },
  ];
  const { find, findAll, emitted } = await mount(CaptureSeen, { ...props, zones: 2, items });
  const rows = findAll("[data-test=card-seen-zone]");
  assert.equal(rows.length, 2);
  assert.match(rows[0]!.textContent!, /La carte · sans axe\s*après, zone 10–30 % × 10–30 %\s*Le bouton déborde\./);
  assert.equal(rows[0]!.querySelector("[data-test=zone-thumb] img")!.getAttribute("src"), "/api/cards/16/artifacts/23");
  assert.match(find("[data-test=card-seen-zones-title]")!.textContent!, /Zones en attente · 2/);
  click(rows[1]!.querySelector("[data-test=zone-thumb]"));
  assert.deepEqual(emitted.zone, [[2]], "by its place in the buffer");
  const none = await mount(CaptureSeen, props);
  assert.equal(none.find("[data-test=card-seen-zones-title]"), null);
});
