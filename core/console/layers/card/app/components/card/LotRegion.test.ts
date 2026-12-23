import { test } from "node:test";
import assert from "node:assert/strict";
import { nextTick } from "vue";
import { mount } from "../../../../../test/mount.ts";
import { gateway, settle, startEach } from "../../../../../test/composable.ts";
import { detail } from "../../../test/fixtures.ts";
import LotRegion from "./LotRegion.vue";

startEach(import.meta.url);

const held = (name: string, state = "open", goal = "Les lots") => ({ name, goal, state });
const card = (lot: ReturnType<typeof held> | null, lots: string[]) => detail({ lot, lots, card: { ...detail().card, lot: lot?.name ?? "" } });
const choose = async (find: (s: string) => Element | null, value: string) => {
  const field = find("[data-test=card-lot-field]") as HTMLSelectElement;
  field.value = value;
  field.dispatchEvent(new Event("change"));
  await nextTick();
};

test("568:C11 only the open lots of the board are offered, with « Sans lot », and the lot it holds is chosen", async () => {
  gateway.on("GET /api/cards/1", () => card(held("1.9.0"), ["1.8.0", "1.9.0"]));
  const { find } = await mount(LotRegion, { id: "1" });
  await settle();
  const field = find("[data-test=card-lot-field]") as HTMLSelectElement;
  assert.deepEqual([...field.options].map((o) => o.value), ["", "1.8.0", "1.9.0"]);
  assert.equal([...field.options][0]!.textContent!.trim(), "Sans lot");
  assert.equal(field.value, "1.9.0");
  assert.match(find("[data-test=card-lot-goal]")!.textContent!, /Les lots/);
});

test("568:C11 a landed lot it holds is read, not offered: it stays shown, disabled, and the open ones can replace it", async () => {
  gateway.on("GET /api/cards/1", () => card(held("1.7.1", "landed"), ["1.9.0"]));
  const { find } = await mount(LotRegion, { id: "1" });
  await settle();
  const field = find("[data-test=card-lot-field]") as HTMLSelectElement;
  const options = [...field.options];
  assert.deepEqual(options.map((o) => [o.value, o.disabled]), [["", false], ["1.9.0", false], ["1.7.1", true]]);
  assert.equal(field.value, "1.7.1");
});

test("568:C11 choosing a lot sends it and reads the card again; « Sans lot » sends the empty name", async () => {
  let now = card(null, ["1.9.0"]);
  gateway.on("GET /api/cards/1", () => now);
  gateway.on("POST /api/cards/1/lot", () => { now = card(held("1.9.0"), ["1.9.0"]); return {}; });
  const { find } = await mount(LotRegion, { id: "1" });
  await settle();
  await choose(find, "1.9.0");
  await settle();
  assert.deepEqual(gateway.to("POST /api/cards/1/lot").map((c) => c.body), [{ to: "1.9.0" }]);
  assert.equal((find("[data-test=card-lot-field]") as HTMLSelectElement).value, "1.9.0");
  await choose(find, "");
  await settle();
  assert.deepEqual(gateway.to("POST /api/cards/1/lot").at(-1)!.body, { to: "" });
});

test("568:C11 a refusal is said, and the field keeps the lot the card holds", async () => {
  gateway.on("GET /api/cards/1", () => card(held("1.9.0"), ["1.8.0", "1.9.0"]));
  gateway.on("POST /api/cards/1/lot", () => { throw gateway.failure(409, "le Directeur a donné ce lot : lui seul le change"); });
  const { find } = await mount(LotRegion, { id: "1" });
  await settle();
  await choose(find, "1.8.0");
  await settle();
  assert.match(find("[data-test=card-lot-failure]")!.textContent!, /lui seul/);
  assert.equal((find("[data-test=card-lot-field]") as HTMLSelectElement).value, "1.9.0");
});

test("598:C1 the lot a card holds links to the lot's page of the card's board; no lot, no link", async () => {
  gateway.on("GET /api/cards/1", () => card(held("Lot été 2"), ["Lot été 2"]));
  const { find } = await mount(LotRegion, { id: "1" });
  await settle();
  assert.equal(find("[data-test=card-lot-page]")!.getAttribute("href"), "/boards/self/lots/Lot%20%C3%A9t%C3%A9%202");
});

test("598:C1 a card with no lot has no link to a page", async () => {
  gateway.on("GET /api/cards/1", () => card(null, ["1.9.0"]));
  const { find } = await mount(LotRegion, { id: "1" });
  await settle();
  assert.equal(find("[data-test=card-lot-page]"), null);
});

test("647:C7 an abandoned lot the card holds says « abandonné », never « atterri »", async () => {
  gateway.on("GET /api/cards/1", () => card(held("1.7.1", "abandoned"), ["1.9.0"]));
  const { find } = await mount(LotRegion, { id: "1" });
  await settle();
  const field = find("[data-test=card-lot-field]") as HTMLSelectElement;
  assert.equal(field.options[2]!.textContent, "1.7.1 · abandonné");
  assert.equal(field.options[2]!.disabled, true);
});
