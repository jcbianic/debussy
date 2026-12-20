// The region of a board's lots (ADR 0104 D3) on the fake gateway: it reads the board by the key its page reads (one read), then acts and reads again.
import { test } from "node:test";
import assert from "node:assert/strict";
import { nextTick } from "vue";
import { mount } from "../../../../../test/mount.ts";
import { gateway, settle, startEach } from "../../../../../test/composable.ts";
import LotsRegion from "./LotsRegion.vue";

startEach(import.meta.url);

const lot = (name: string, state = "open", goal = "", cards = 0) => ({ name, goal, state, cards });
const detail = (lots: ReturnType<typeof lot>[]) => ({ board: { id: "flux", name: "Flux", lots }, clones: [] });
const type = async (find: (s: string) => Element | null, test: string, text: string) => {
  const input = find(`[data-test=${test}]`) as HTMLInputElement;
  input.value = text;
  input.dispatchEvent(new Event("input"));
  await nextTick();
};

test("568:C5 the region lists the board's lots from its one read, and declares a lot with its goal, then reads again", async () => {
  let lots = [lot("1.8.0", "landed", "Livré")];
  gateway.on("GET /api/boards/flux", () => detail(lots));
  gateway.on("PUT /api/boards/flux/lots", () => { lots = [...lots, lot("1.9.0", "open", "Les lots")]; return { board: "flux", lots }; });
  const { find, findAll } = await mount(LotsRegion, { id: "flux" });
  await settle();
  assert.deepEqual(findAll("tbody tr").map((r) => r.getAttribute("data-test")), ["board-lot-1.8.0"]);
  await type(find, "board-lot-name", "1.9.0");
  await type(find, "board-lot-goal-text", "Les lots");
  (find("[data-test=board-lot-set]") as HTMLButtonElement).click();
  await settle();
  assert.deepEqual(gateway.to("PUT /api/boards/flux/lots").map((c) => c.body), [{ name: "1.9.0", goal: "Les lots" }]);
  assert.deepEqual(findAll("tbody tr").map((r) => r.getAttribute("data-test")), ["board-lot-1.8.0", "board-lot-1.9.0"]);
  assert.equal((find("[data-test=board-lot-name]") as HTMLInputElement).value, "");   // the form is emptied once it is set
});

test("568:C5 « Atterrir » sends the name with landed, then reads again", async () => {
  let lots = [lot("1.9.0", "open", "Les lots")];
  gateway.on("GET /api/boards/flux", () => detail(lots));
  gateway.on("PUT /api/boards/flux/lots", () => { lots = [lot("1.9.0", "landed", "Les lots")]; return { board: "flux", lots }; });
  const { find } = await mount(LotsRegion, { id: "flux" });
  await settle();
  (find("[data-test=board-lot-land]") as HTMLButtonElement).click();
  await settle();
  assert.deepEqual(gateway.to("PUT /api/boards/flux/lots").map((c) => c.body), [{ name: "1.9.0", landed: true }]);
  assert.equal(find("[data-test=board-lot-land]"), null);   // a landed lot offers no act
});

test("568:C5 « Retirer » deletes the lot and reads again", async () => {
  let lots = [lot("1.9.0")];
  gateway.on("GET /api/boards/flux", () => detail(lots));
  gateway.on("DELETE /api/boards/flux/lots/1.9.0", () => { lots = []; return { board: "flux", lots }; });
  const { find, findAll } = await mount(LotsRegion, { id: "flux" });
  await settle();
  (find("[data-test=board-lot-remove]") as HTMLButtonElement).click();
  await settle();
  assert.equal(gateway.to("DELETE /api/boards/flux/lots/1.9.0").length, 1);
  assert.equal(findAll("tbody tr").length, 0);
  assert.ok(find("[data-test=board-lots-none]"));
});

test("568:C5 the domain's refusal is shown, and the lot stays as it was", async () => {
  gateway.on("GET /api/boards/flux", () => detail([lot("1.9.0")]));
  gateway.on("DELETE /api/boards/flux/lots/1.9.0", () => { throw gateway.failure(409, "ce lot porte une carte", "CARRIED"); });
  const { find, findAll } = await mount(LotsRegion, { id: "flux" });
  await settle();
  (find("[data-test=board-lot-remove]") as HTMLButtonElement).click();
  await settle();
  assert.match(find("[data-test=board-lot-error]")!.textContent!, /ce lot porte une carte/);
  assert.equal(findAll("tbody tr").length, 1);
});
