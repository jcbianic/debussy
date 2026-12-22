import { test } from "node:test";
import assert from "node:assert/strict";
import { nextTick } from "vue";
import { mount as mountIt } from "../../../../../test/mount.ts";
import LotPick from "./LotPick.vue";

const LOTS = [
  { name: "1.9.0", goal: "", state: "open", cards: 3 },
  { name: "1.10.0", goal: "", state: "open", cards: 0 },
  { name: "1.8.0", goal: "", state: "landed", cards: 5 },
];
const props = (more = {}) => ({ card: 12, title: "Le tri", lot: "", lots: LOTS, busy: false, ...more });
/* The menu is made by the first click on its trigger. */
const mount = async (component: typeof LotPick, p: Record<string, unknown>) => {
  const drawn = await mountIt(component, p);
  drawn.find("[data-test=board-lotpick]")?.dispatchEvent(new Event("click"));
  await nextTick();
  return drawn;
};
const items = (findAll: (s: string) => Element[]) => findAll("[data-menu-item]").map((i) => i.getAttribute("data-menu-item"));

test("584:C6 the menu offers the open lots and never a landed one the card does not carry; « Sans lot » only when it carries one", async () => {
  const { findAll } = await mount(LotPick, props());
  assert.deepEqual(items(findAll), ["1.9.0", "1.10.0"]);
  const held = await mount(LotPick, props({ lot: "1.9.0" }));
  assert.ok(items(held.findAll).includes("Sans lot"));
});

test("584:C6 a landed lot the card carries is shown disabled, and the card may leave it", async () => {
  const { findAll } = await mount(LotPick, props({ lot: "1.8.0" }));
  const landed = findAll("[data-menu-item]").find((i) => i.getAttribute("data-menu-item")!.includes("1.8.0"))!;
  assert.notEqual(landed.getAttribute("data-disabled"), null);
  assert.ok(items(findAll).includes("Sans lot"));
});

test("584:C5 choosing a lot emits pick with its name, « Sans lot » with none, and the lot already carried nothing; a carried lot warns its agent will retarget", async () => {
  const { findAll, emitted } = await mount(LotPick, props({ lot: "1.9.0" }));
  const click = (label: string) => (findAll("[data-menu-item]").find((i) => i.getAttribute("data-menu-item") === label) as HTMLElement).click();
  click("1.9.0");
  assert.equal(emitted.pick, undefined);
  click("1.10.0");
  click("Sans lot");
  assert.deepEqual(emitted.pick, [["1.10.0"], [""]]);
  assert.ok(items(findAll).includes("Son agent reciblera"));
});

test("584:C7 with no open lot and no lot carried, the trigger is not drawn", async () => {
  const { find } = await mount(LotPick, props({ lots: [LOTS[2]] }));
  assert.equal(find("[data-test=board-lotpick]"), null);
  const open = await mount(LotPick, props());
  assert.match(open.find("[data-test=board-lotpick]")!.getAttribute("aria-label")!, /12/);
});

test("647:C7 an abandoned lot the card carries is said « abandonné », never « atterri », and is not offered", async () => {
  const lots = [...LOTS, { name: "1.7.0", goal: "", state: "abandoned", cards: 1 }];
  const { findAll } = await mount(LotPick, props({ lot: "1.7.0", lots }));
  assert.ok(items(findAll).includes("1.7.0 · abandonné"));
  assert.ok(!items(findAll).join().includes("atterri"));
});

test("the menu is made at the first click, open: at rest, the trigger alone says it has one", async () => {
  const { find, findAll } = await mountIt(LotPick, props());
  const trigger = find("[data-test=board-lotpick]")!;
  assert.deepEqual([trigger.getAttribute("aria-haspopup"), trigger.getAttribute("aria-expanded"), findAll("[data-menu]").length], ["menu", "false", 0]);
  trigger.dispatchEvent(new Event("click"));
  await nextTick();
  assert.equal(findAll("[data-menu]").length, 1);
  assert.ok(find("[data-test=board-lotpick]"), "the trigger stays");
});
