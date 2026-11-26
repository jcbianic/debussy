import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import CaptureZones from "./CaptureZones.vue";

const zone = (x: number, y: number, w = 0.2, h = 0.1) => ({ x, y, w, h });
const entry = (n: number, state: "sent" | "pending", z = zone(0.1, 0.1), more = {}) => ({ artifact: 22, n, side: "after" as const, state, zone: z, text: `note ${n}`, ...more });
const props = { side: "after", active: true, zones: [], draft: null, hot: null, empty: false };
/** A pointer event at a place, the layer's box standing at (100, 50), 400 × 200. */
const press = (el: Element, type: string, x: number, y: number, pointerId = 1) => {
  const e = new MouseEvent(type, { bubbles: true, cancelable: true, clientX: x, clientY: y });
  Object.defineProperties(e, { pointerId: { value: pointerId }, pointerType: { value: "mouse" } });
  el.dispatchEvent(e);
};
const layerOf = async (more = {}) => {
  const m = await mount(CaptureZones, { ...props, ...more });
  const layer = m.find("[data-test=zone-layer]") as HTMLElement;
  layer.getBoundingClientRect = () => ({ left: 100, top: 50, width: 400, height: 200, right: 500, bottom: 250, x: 100, y: 50, toJSON: () => ({}) }) as DOMRect;
  layer.setPointerCapture = () => {};
  return { ...m, layer };
};

test("a drag on the layer in zone mode traces a zone in proportions of the image, and shows it dashed while it is traced", async () => {
  const { layer, find, emitted } = await layerOf();
  press(layer, "pointerdown", 140, 70);
  press(layer, "pointermove", 300, 150);
  await Promise.resolve();
  assert.equal(find("[data-test=zone-tracing]")!.getAttribute("data-state"), "tracing");
  assert.equal(find("[data-test=zone-tracing] .zone__n"), null, "no number while it is traced");
  press(layer, "pointerup", 300, 150);
  await Promise.resolve();
  assert.deepEqual(emitted.trace, [[{ x: 0.1, y: 0.1, w: 0.4, h: 0.4 }]]);
  assert.equal(find("[data-test=zone-tracing]"), null);
});

test("a click, or a move under 6 px, lays a point", async () => {
  const { layer, emitted } = await layerOf();
  press(layer, "pointerdown", 300, 150);
  press(layer, "pointerup", 300, 150);
  press(layer, "pointerdown", 300, 150, 2);
  press(layer, "pointermove", 302, 152, 2);
  press(layer, "pointerup", 302, 152, 2);
  assert.deepEqual(emitted.trace, [[{ x: 0.5, y: 0.5, w: 0, h: 0 }], [{ x: 0.5, y: 0.5, w: 0, h: 0 }]]);
});

test("a second pointer cancels the trace (a pinch)", async () => {
  const { layer, find, emitted } = await layerOf();
  press(layer, "pointerdown", 140, 70, 1);
  press(layer, "pointerdown", 400, 200, 2);
  press(layer, "pointermove", 300, 150, 1);
  press(layer, "pointerup", 300, 150, 1);
  await Promise.resolve();
  assert.equal(emitted.trace, undefined);
  assert.equal(find("[data-test=zone-tracing]"), null);
});

test("out of zone mode the layer lets everything through and traces nothing", async () => {
  const { layer, emitted } = await layerOf({ active: false });
  assert.equal(layer.getAttribute("data-active"), null);
  press(layer, "pointerdown", 140, 70);
  press(layer, "pointerup", 300, 150);
  assert.equal(emitted.trace, undefined);
});

test("each zone is drawn with its number and its state: pending dashed with a dot, sent neutral, a point as a point", async () => {
  const zones = [entry(1, "sent"), entry(2, "pending", zone(0.5, 0.5, 0, 0), { index: 4 })];
  const { find, findAll } = await mount(CaptureZones, { ...props, zones, active: false });
  const [sent, pending] = findAll("[data-test=zone]");
  assert.deepEqual([sent!.getAttribute("data-state"), pending!.getAttribute("data-state")], ["sent", "pending"]);
  assert.equal(sent!.querySelector(".zone__n")!.textContent, "1");
  assert.equal((sent as HTMLElement).style.left, "10%");
  assert.equal((sent as HTMLElement).style.width, "20%");
  assert.equal(pending!.hasAttribute("data-point"), true);
  assert.equal(sent!.hasAttribute("data-point"), false);
  assert.match(sent!.getAttribute("aria-label")!, /Zone 1, après : note 1/);
  assert.equal(find("[data-test=zone-layer]")!.getAttribute("data-active"), null);
});

test("a click on a pending zone opens its note; a sent one does nothing; hovering a zone tells which", async () => {
  const zones = [entry(1, "sent"), entry(2, "pending", zone(0.5, 0.5), { index: 4 })];
  const { findAll, emitted } = await mount(CaptureZones, { ...props, zones, active: false });
  const [sent, pending] = findAll("[data-test=zone]");
  (sent as HTMLElement).click();
  (pending as HTMLElement).click();
  assert.deepEqual(emitted.open, [[4]]);
  pending!.dispatchEvent(new MouseEvent("pointerenter"));
  pending!.dispatchEvent(new MouseEvent("pointerleave"));
  assert.deepEqual(emitted.hot, [[2], [null]]);
});

test("the zone that is hot is marked", async () => {
  const { findAll } = await mount(CaptureZones, { ...props, zones: [entry(1, "sent"), entry(2, "pending", zone(0.5, 0.5), { index: 0 })], hot: 2, active: false });
  assert.deepEqual(findAll("[data-test=zone]").map((z) => z.hasAttribute("data-hot")), [false, true]);
});

test("the draft is drawn solid with its number, and its note opens beside it: chip, field, Enter adds, Escape cancels, ✕ drops it", async () => {
  const draft = { n: 3, zone: zone(0.1, 0.1), text: "Le bouton" };
  const { find, emitted } = await mount(CaptureZones, { ...props, draft });
  assert.equal(find("[data-test=zone-draft]")!.getAttribute("data-state"), "draft");
  assert.equal(find("[data-test=zone-draft] .zone__n")!.textContent, "3");
  assert.match(find("[data-test=zone-chip]")!.textContent!, /Zone 3 · après/);
  const field = find("[data-test=zone-note]") as HTMLTextAreaElement;
  assert.equal(field.value, "Le bouton");
  field.value = "Le bouton déborde";
  field.dispatchEvent(new Event("input"));
  assert.deepEqual(emitted["update:text"], [["Le bouton déborde"]]);
  field.dispatchEvent(new KeyboardEvent("keydown", { key: "Enter", bubbles: true, cancelable: true }));
  await Promise.resolve();
  assert.equal(emitted.commit?.length, 1);
  find("[data-test=zone-compose]")!.dispatchEvent(new KeyboardEvent("keydown", { key: "Escape", bubbles: true }));
  assert.equal(emitted.cancel?.length, 1);
  (find("[data-test=zone-drop]") as HTMLButtonElement).click();
  assert.equal(emitted.drop?.length, 1);
});

test("the note stays inside the image: below the zone, above it when there is no room, on the right edge when the zone is at the right", async () => {
  const compose = async (z: ReturnType<typeof zone>) => {
    const { find } = await mount(CaptureZones, { ...props, draft: { n: 1, zone: z, text: "" } });
    return find("[data-test=zone-compose]") as HTMLElement;
  };
  assert.equal((await compose(zone(0.1, 0.1))).getAttribute("data-place"), "below left");
  assert.equal((await compose(zone(0.1, 0.8))).getAttribute("data-place"), "above left");
  assert.equal((await compose(zone(0.7, 0.1, 0.25))).getAttribute("data-place"), "below right");
});

test("an empty note is not added: the field says to write first", async () => {
  const { find, set } = await mount(CaptureZones, { ...props, draft: { n: 1, zone: zone(0.1, 0.1), text: "" } });
  assert.equal(find("[data-test=zone-empty]"), null);
  await set({ empty: true });
  assert.match(find("[data-test=zone-empty]")!.textContent!, /Écrivez d'abord ce qui cloche ici/);
});
