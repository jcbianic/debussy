import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import LotsStrip from "./LotsStrip.vue";

const LOTS = [
  { name: "1.9.0", goal: "Les lots", state: "open", cards: 3 },
  { name: "1.10.0", goal: "", state: "open", cards: 0 },
  { name: "1.8.0", goal: "Livré", state: "landed", cards: 5 },
];
const props = (more = {}) => ({ lots: LOTS, busy: false, failure: "", to: "/instance/boards/flux", form: { name: "", goal: "" }, ...more });
const chips = (findAll: (s: string) => Element[]) => findAll("[data-test=board-lotchip]").map((c) => c.textContent!.replace(/\s+/g, " ").trim());

test("584:C1 one chip per open lot, with its name and its cards, its goal on hover", async () => {
  const { findAll } = await mount(LotsStrip, props());
  assert.deepEqual(chips(findAll), ["1.9.0 3", "1.10.0 0"]);
  assert.equal(findAll("[data-test=board-lotchip]")[0]!.getAttribute("title"), "Les lots");
});

test("584:C6 a landed lot has no chip", async () => {
  const { find } = await mount(LotsStrip, props());
  assert.ok(!find("[data-test=board-lotstrip]")!.textContent!.includes("1.8.0"));
});

test("584:C7 with no open lot, the invitation stands in place of the chips", async () => {
  const { find, findAll } = await mount(LotsStrip, props({ lots: [LOTS[2]] }));
  assert.equal(findAll("[data-test=board-lotchip]").length, 0);
  assert.ok(find("[data-test=board-lotstrip-none]"));
  assert.ok(find("[data-test=board-lotstrip-add]"));
});

test("584:C3 a taken name (folded) sends nothing and says so; a landed one asks for another name", async () => {
  for (const [name, said] of [["1.9.0", /1\.9\.0 existe déjà \(ouvert, 3 cartes\)/], ["1.8.0", /1\.8\.0 a atterri, choisissez un autre nom/]] as const) {
    const { find, emitted } = await mount(LotsStrip, props({ form: { name, goal: "" } }));
    (find("[data-test=board-lotstrip-add]") as HTMLButtonElement).click();
    await new Promise((r) => setTimeout(r, 0));
    (find("[data-test=board-lotstrip-form]") as HTMLFormElement).dispatchEvent(new Event("submit", { cancelable: true }));
    assert.equal(emitted.set, undefined);
    assert.match(find("[data-test=board-lotstrip-taken]")!.textContent!, said);
  }
});

test("a free name is declared: the form asks the page", async () => {
  const { find, emitted } = await mount(LotsStrip, props({ form: { name: "2.0.0", goal: "" } }));
  (find("[data-test=board-lotstrip-add]") as HTMLButtonElement).click();
  await new Promise((r) => setTimeout(r, 0));
  (find("[data-test=board-lotstrip-form]") as HTMLFormElement).dispatchEvent(new Event("submit", { cancelable: true }));
  assert.equal(emitted.set?.length, 1);
});

test("584:C3 the domain's refusal is shown", async () => {
  const { find } = await mount(LotsStrip, props({ failure: "le nom ne peut pas contenir /" }));
  assert.match(find("[data-test=board-lotstrip-error]")!.textContent!, /ne peut pas contenir/);
});
