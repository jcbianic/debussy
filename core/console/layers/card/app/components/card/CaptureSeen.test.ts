import { test } from "node:test";
import assert from "node:assert/strict";
import { h } from "vue";
import { mount as mountWith } from "../../../../../test/mount.ts";
import CaptureSeen from "./CaptureSeen.vue";

const mount = (component: Parameters<typeof mountWith>[0], p: Record<string, unknown>) => mountWith(component, p);
const click = (el: Element | null) => (el as HTMLButtonElement).click();
const rows = [
  { pos: 0, n: 1, key: "board", keyLabel: "Le board", where: "mobile · dark", config: "", aside: false, state: { mark: "conform", pending: true, note: false } },
  { pos: 1, n: 2, key: "card", keyLabel: "La carte", where: "sans axe", config: "", aside: false, state: { pending: false, note: false } },
];
const tally = { conform: 1, adjust: 0, none: 1, pending: 1 };
const props = { rows, tally };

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

test("the send is whatever fills the `send` slot, under the list", async () => {
  const { find } = await mountWith(CaptureSeen, props, { send: () => h("form", { "data-test": "card-seen-form" }) });
  assert.ok(find("[data-test=card-seen] [data-test=card-seen-form]"));
});

test("it counts the zones that wait in its lead, beside the marks", async () => {
  const { find, set } = await mount(CaptureSeen, props);
  assert.doesNotMatch(find("[data-test=card-seen-lead]")!.textContent!, /zone/);
  await set({ zones: 2 });
  assert.match(find("[data-test=card-seen-lead]")!.textContent!, /1 conforme · 0 à ajuster · 1 sans avis · 2 zones en attente/);
});

test("Tout vu lists the pending zones, each with its thumbnail, its place and its note", async () => {
  const items = [
    { index: 0, key: "card", config: "", src: "/api/cards/16/artifacts/23", zone: { x: 0.1, y: 0.1, w: 0.2, h: 0.2 }, where: "La carte · sans axe", place: "après, zone 10–30 % × 10–30 %", text: "Le bouton déborde." },
    { index: 2, key: "board", config: "device=mobile,theme=dark", src: "/api/cards/16/artifacts/21", zone: { x: 0.5, y: 0.5, w: 0, h: 0 }, where: "Le board · mobile · dark", place: "avant, point 50 % × 50 %", text: "Ici." },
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

test("649:C5 with configs set aside it says « Choix vu », offers them all, and names each with a feedback waiting, with its « Revoir »", async () => {
  const noted = [{ key: "board", config: "device=desktop", where: "Le board · desktop" }];
  const { find, emitted, set } = await mount(CaptureSeen, { ...props, aside: 43, noted });
  const text = () => find("[data-test=card-seen]")!.textContent!.replace(/\s+/g, " ");
  assert.match(text(), /Choix vu · 2 configs/);
  assert.match(text(), /43 écartées, sans être regardées\./);
  assert.match(text(), /Le board · desktop, écartée : partira avec la revue\./);
  click(find("[data-test=card-seen-all]"));
  click(find("[data-test=card-seen-noted-review]"));
  assert.equal(emitted.all!.length, 1);
  assert.deepEqual(emitted.open, [[{ key: "board", config: "device=desktop" }]]);
  await set({ aside: 0, noted: [] });
  assert.match(text(), /Tout vu · 2 configs/);
});
