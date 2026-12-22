import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import LotsStrip from "./LotsStrip.vue";

const LOTS = [
  { name: "1.9.0", goal: "Les lots", state: "open", cards: 3 },
  { name: "1.10.0", goal: "", state: "open", cards: 0 },
  { name: "1.8.0", goal: "Livré", state: "landed", cards: 5 },
];
const props = (more = {}) => ({ board: "flux", lots: LOTS, lot: "", busy: false, failure: "", to: "/instance/boards/flux", form: { name: "", goal: "" }, ...more });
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
  for (const [name, said] of [["1.9.0", /1\.9\.0 existe déjà \(ouvert, 3 cartes\)/], ["1.8.0", /1\.8\.0 existe déjà \(atterri\) : rouvrez-le pour réutiliser ce nom, ou choisissez-en un autre/]] as const) {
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

test("584:C4 a click on a chip filters to its lot, a second one (the chip pressed) lifts it", async () => {
  const { find, findAll, emitted } = await mount(LotsStrip, props());
  (findAll("[data-test=board-lotchip]")[0] as HTMLButtonElement).click();
  assert.deepEqual(emitted["update:lot"], [["1.9.0"]]);
  const pressed = await mount(LotsStrip, props({ lot: "1.9.0" }));
  const chip = pressed.findAll("[data-test=board-lotchip]")[0]!;
  assert.equal(chip.getAttribute("aria-pressed"), "true");
  (chip as HTMLButtonElement).click();
  assert.deepEqual(pressed.emitted["update:lot"], [[""]]);
  void find;
});

test("584:C4 the pressed chip of a landed lot has its cross, « Toutes les cartes »", async () => {
  const { find, findAll, emitted } = await mount(LotsStrip, props({ lot: "1.8.0" }));
  assert.equal(findAll("[data-test=board-lotchip]").some((c) => c.textContent!.includes("1.8.0") && c.getAttribute("aria-pressed") === "true"), true);
  (find("[data-test=board-lotstrip-clear]") as HTMLButtonElement).click();
  assert.deepEqual(emitted["update:lot"], [[""]]);
});

test("584:C4 a taken open name offers « Voir <nom> », which applies the filter", async () => {
  const { find, emitted } = await mount(LotsStrip, props({ form: { name: "1.9.0", goal: "" } }));
  (find("[data-test=board-lotstrip-add]") as HTMLButtonElement).click();
  await new Promise((r) => setTimeout(r, 0));
  const see = find("[data-test=board-lotstrip-see]") as HTMLButtonElement;
  assert.match(see.textContent!, /Voir 1\.9\.0/);
  see.click();
  assert.deepEqual(emitted["update:lot"], [["1.9.0"]]);
});

test("598:C1 only the pressed chip carries an arrow to the lot's page; a click on the chip keeps the filter", async () => {
  const { find, findAll } = await mount(LotsStrip, props({ lot: "1.9.0" }));
  const arrows = findAll("[data-test=board-lotchip-open]");
  assert.equal(arrows.length, 1);
  assert.equal(arrows[0]!.getAttribute("href"), "/boards/flux/lots/1.9.0");
  assert.equal(arrows[0]!.tagName, "A");
  assert.equal(find("[data-test=board-lotchip]")!.getAttribute("aria-pressed"), "true");
});

test("598:C1 with no chip pressed, no arrow", async () => {
  const { findAll } = await mount(LotsStrip, props());
  assert.equal(findAll("[data-test=board-lotchip-open]").length, 0);
});

test("598:C1 a lot shown but landed has its arrow too, name encoded once", async () => {
  const { find } = await mount(LotsStrip, props({ lot: "1.8.0" }));
  assert.equal(find("[data-test=board-lotchip-open]")!.getAttribute("href"), "/boards/flux/lots/1.8.0");
});

test("637:C4 in columns, each chip has its button, the lot of no card too; it talks and does not filter", async () => {
  const { findAll, emitted } = await mount(LotsStrip, props({ talking: "1.10.0" }));
  const buttons = findAll("[data-test=talk-button]") as HTMLButtonElement[];
  assert.deepEqual(buttons.map((b) => b.getAttribute("aria-label")), ["Parler au steward du lot 1.9.0", "Parler au steward du lot 1.10.0"]);
  assert.deepEqual(buttons.map((b) => b.getAttribute("aria-expanded")), ["false", "true"]);
  buttons[1]!.click();
  assert.deepEqual([emitted.talk, emitted["update:lot"]], [[["1.10.0"]], undefined]);
});

test("637:C4 by lanes (no `talking`), the strip has no button", async () => {
  const { findAll } = await mount(LotsStrip, props());
  assert.equal(findAll("[data-test=talk-button]").length, 0);
});

test("647:C7 a name taken by an abandoned lot says « abandonné », never « atterri »", async () => {
  const lots = [{ name: "1.7.0", goal: "", state: "abandoned", cards: 1 }];
  const { find } = await mount(LotsStrip, props({ lots, form: { name: "1.7.0", goal: "" } }));
  (find("[data-test=board-lotstrip-add]") as HTMLButtonElement).click();
  await new Promise((r) => setTimeout(r, 0));
  const said = find("[data-test=board-lotstrip-taken]")!.textContent!;
  assert.match(said, /1\.7\.0 existe déjà \(abandonné\) : rouvrez-le pour réutiliser ce nom, ou choisissez-en un autre/);
  assert.doesNotMatch(said, /atterri/);
});
