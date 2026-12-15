import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import PrototypeStage from "./PrototypeStage.vue";

const ZONE = { x: 0.1, y: 0.1, w: 0.4, h: 0.4 };
const sent = (id: number, text: string) => ({ id, text, zone: ZONE, mark: null, at: "", actor: "d", actor_name: "d", line: 0, end_line: 0, anchor: "" });
const deposit = (id: number, comments: unknown[] = []) => ({ id, name: "maquette.html", comments, side: "" });
const props = { card: 1, type: "prototype", version: 1, deposit: deposit(7), pending: [], zoning: false };
const click = (el: Element | null) => (el as HTMLButtonElement).click();
const press = (el: Element, type: string, x: number, y: number) => {
  const e = new MouseEvent(type, { bubbles: true, cancelable: true, clientX: x, clientY: y });
  Object.defineProperties(e, { pointerId: { value: 1 }, pointerType: { value: "mouse" } });
  el.dispatchEvent(e);
};
const box = (width: number, height: number) => ({ left: 100, top: 50, width, height, right: 100 + width, bottom: 50 + height, x: 100, y: 50, toJSON: () => ({}) }) as DOMRect;
/** The stage in Zone mode, its scene measuring 960.4 × 479.6 px (the layer, 400 × 200 at (100, 50), as the captures' tests have it). */
async function zoning(more: Record<string, unknown> = {}) {
  const m = await mount(PrototypeStage, { ...props, zoning: true, ...more });
  m.find("[data-test=prototype-scene]")!.getBoundingClientRect = () => box(960.4, 479.6);
  const layer = m.find("[data-test=zone-layer]") as HTMLElement;
  layer.getBoundingClientRect = () => box(400, 200);
  layer.setPointerCapture = () => {};
  return { ...m, layer };
}
const drag = (layer: Element, from: [number, number], to: [number, number]) => { press(layer, "pointerdown", ...from); press(layer, "pointermove", ...to); press(layer, "pointerup", ...to); };
const write = async (el: Element | null, value: string) => { (el as HTMLTextAreaElement).value = value; el!.dispatchEvent(new Event("input")); await Promise.resolve(); };
const enter = (el: Element | null) => el!.dispatchEvent(new KeyboardEvent("keydown", { key: "Enter", bubbles: true, cancelable: true }));

test("460:C1 out of Zone mode there is no layer and the frame answers; in Zone mode the layer is there and the frame is inert, the same frame throughout", async () => {
  const { find, set, emitted } = await mount(PrototypeStage, props);
  const frame = find("iframe")!;
  assert.equal(find("[data-test=zone-layer]"), null);
  assert.equal(frame.hasAttribute("inert"), false);
  await set({ zoning: true });
  assert.notEqual(find("[data-test=zone-layer]"), null);
  assert.equal(find("iframe"), frame, "the frame is never taken out of the page: it would be loaded again, and what the Director set up lost");
  assert.equal(frame.hasAttribute("inert"), true);
  await set({ zoning: false });
  assert.equal(find("iframe"), frame);
  assert.equal(frame.hasAttribute("inert"), false);
  assert.equal(emitted.frame!.length, 1, "the page heard the frame come once");
});

test("the Zone button says the mode and asks the page to turn it on or off", async () => {
  const { find, emitted, set } = await mount(PrototypeStage, props);
  const button = find("[data-test=card-zone]") as HTMLButtonElement;
  assert.equal(button.getAttribute("aria-pressed"), "false");
  assert.match(button.textContent!, /Zone/);
  click(button);
  assert.deepEqual(emitted["update:zoning"], [[true]]);
  await set({ zoning: true });
  assert.equal(button.getAttribute("aria-pressed"), "true");
  assert.match(find("[data-test=card-zone-hint]")!.textContent!, /le prototype est figé/);
});

test("460:C2 a drag then Enter buffers the zone with the frame's size as measured, and neither a side nor a mark", async () => {
  const { find, layer, emitted } = await zoning();
  drag(layer, [140, 70], [300, 150]);
  await Promise.resolve();
  assert.match(find("[data-test=zone-chip]")!.textContent!, /^Zone 1\b(?! ·)/, "no side to say");
  assert.match(find("[data-test=zone-compose]")!.textContent!, /Zone du cadre tel qu'affiché : dites ce qui est ouvert ou défilé\./);
  const note = find("[data-test=zone-note]");
  await write(note, " Ce bouton. ");
  enter(note);
  await Promise.resolve();
  assert.deepEqual(emitted.buffer, [[{ artifact: 7, type: "prototype", version: 1, quote: "maquette.html", frame: { w: 960, h: 480 }, text: "Ce bouton.", zone: ZONE }]]);
});

test("a click lays a point, and an empty note is not added", async () => {
  const { find, layer, emitted } = await zoning();
  press(layer, "pointerdown", 300, 150);
  press(layer, "pointerup", 300, 150);
  await Promise.resolve();
  enter(find("[data-test=zone-note]"));
  await Promise.resolve();
  assert.equal(emitted.buffer, undefined);
  assert.notEqual(find("[data-test=zone-empty]"), null);
});

test("460:C3 out of Zone mode no zone is drawn on the frame, and the list stays", async () => {
  const item = { artifact: 7, type: "prototype", version: 1, text: "au tampon", zone: ZONE, frame: { w: 960, h: 480 } };
  const m = await mount(PrototypeStage, { ...props, deposit: deposit(7, [sent(1, "déjà envoyée")]), pending: [item] });
  assert.equal(m.findAll("[data-test=zone]").length, 0);
  assert.equal(m.findAll("[data-test=zone-row]").length, 2);
  await m.set({ zoning: true });
  assert.equal(m.findAll("[data-test=zone]").length, 2);
  assert.equal(m.findAll("[data-test=zone-row]").length, 2);
});

test("the list says the zones of this prototype, the one in the buffer with a pencil and a bin, a sent one read only, none opening an image", async () => {
  const item = { artifact: 7, type: "prototype", version: 1, text: "au tampon", zone: ZONE };
  const { find, findAll, emitted } = await mount(PrototypeStage, { ...props, deposit: deposit(7, [sent(1, "déjà envoyée")]), pending: [item] });
  assert.match(find("[data-test=zone-list-title]")!.textContent!, /Zones de ce prototype · 2/);
  const [first, second] = findAll("[data-test=zone-row]");
  assert.match(first!.textContent!, /envoyée/);
  assert.equal(first!.querySelector("[data-test=zone-edit], [data-test=zone-discard]"), null);
  assert.match(second!.textContent!, /dans le tampon/);
  assert.doesNotMatch(second!.textContent!, /avant|après/, "a frame has no side");
  assert.equal(find("[role=button]"), null, "no « open on the zone »: there is no image to scroll to");
  click(second!.querySelector("[data-test=zone-discard]"));
  assert.deepEqual(emitted.discard, [[0]]);
});

test("460:C6 only the zones of this artifact are listed: those sent on it and those of the buffer on it", async () => {
  const mine = { artifact: 7, type: "prototype", version: 1, text: "ici", zone: ZONE };
  const other = { artifact: 8, type: "prototype", version: 2, text: "sur la v2", zone: ZONE };
  const v1 = await mount(PrototypeStage, { ...props, deposit: deposit(7, [sent(1, "envoyée v1")]), pending: [mine, other] });
  assert.deepEqual(v1.findAll("[data-test=zone-row] .note__text").map((e) => e.textContent), ["envoyée v1", "ici"]);
  const v2 = await mount(PrototypeStage, { ...props, version: 2, deposit: deposit(8), pending: [mine] });
  assert.equal(v2.findAll("[data-test=zone-row]").length, 0);
  assert.match(v2.find("[data-test=zone-list-none]")!.textContent!, /Aucune zone/);
});

test("a note written goes to the buffer when the Director leaves the mode, when the deposit changes and when the page goes", async () => {
  const written = async (more?: Record<string, unknown>) => {
    const m = await zoning(more);
    drag(m.layer, [140, 70], [300, 150]);
    await Promise.resolve();
    await write(m.find("[data-test=zone-note]"), "À garder");
    return m;
  };
  const left = await written();
  await left.set({ zoning: false });
  assert.deepEqual(left.emitted.buffer!.map(([i]) => (i as { text: string }).text), ["À garder"]);
  const moved = await written();
  await moved.set({ deposit: deposit(8) });
  assert.deepEqual(moved.emitted.buffer!.map(([i]) => (i as { artifact: number }).artifact), [7], "on the deposit it was traced on");
  const gone = await written();
  gone.unmount();
  assert.equal(gone.emitted.buffer!.length, 1);
  const empty = await zoning();
  drag(empty.layer, [140, 70], [300, 150]);
  await Promise.resolve();
  empty.unmount();
  assert.equal(empty.emitted.buffer, undefined, "an empty draft is dropped");
});

test("542:C2 the Zone button draws no key unless the page gives one, and then the one it gives", async () => {
  const bare = await mount(PrototypeStage, props);
  assert.equal(bare.find("[data-test=card-zone] kbd"), null);
  assert.doesNotMatch(bare.find("[data-test=zone-list-none]")!.textContent!, /\(/);
  const keyed = await mount(PrototypeStage, { ...props, zoneKbds: ["X"] });
  assert.equal(keyed.find("[data-test=card-zone] kbd")!.textContent, "X");
  assert.match(keyed.find("[data-test=zone-list-none]")!.textContent!, /Zone \(X\)/);
});
