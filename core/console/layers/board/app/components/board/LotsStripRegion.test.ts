import { test } from "node:test";
import assert from "node:assert/strict";
import { nextTick } from "vue";
import { mount } from "../../../../../test/mount.ts";
import { gateway, settle, startEach } from "../../../../../test/composable.ts";
import LotsStripRegion from "./LotsStripRegion.vue";

startEach(import.meta.url);

const lot = (name: string, state = "open", goal = "", cards = 0) => ({ name, goal, state, cards });
const detail = (lots: ReturnType<typeof lot>[]) => ({ board: { id: "flux", name: "Flux", lots }, clones: [] });
const type = async (find: (s: string) => Element | null, test: string, text: string) => {
  const input = find(`[data-test=${test}]`) as HTMLInputElement;
  input.value = text;
  input.dispatchEvent(new Event("input"));
  await nextTick();
};
const open = async (find: (s: string) => Element | null) => { (find("[data-test=board-lotstrip-add]") as HTMLButtonElement).click(); await nextTick(); };

test("584:C2 declaring sends PUT {name, goal}; the new chip appears after the read and the form closes", async () => {
  let lots = [lot("1.8.0", "landed")];
  gateway.on("GET /api/boards/flux", () => detail(lots));
  gateway.on("PUT /api/boards/flux/lots", () => { lots = [...lots, lot("1.9.0", "open", "Les lots")]; return { board: "flux", lots }; });
  const { find, findAll } = await mount(LotsStripRegion, { board: "flux" });
  await settle();
  assert.equal(findAll("[data-test=board-lotchip]").length, 0);
  await open(find);
  await type(find, "board-lot-name", "1.9.0");
  await type(find, "board-lot-goal-text", "Les lots");
  (find("[data-test=board-lot-set]") as HTMLButtonElement).click();
  await settle();
  assert.deepEqual(gateway.to("PUT /api/boards/flux/lots").map((c) => c.body), [{ name: "1.9.0", goal: "Les lots" }]);
  assert.deepEqual(findAll("[data-test=board-lotchip]").map((c) => c.textContent!.replace(/\s+/g, " ").trim()), ["1.9.0 0"]);
  assert.equal(find("[data-test=board-lotstrip-form]"), null);
});

test("584:C2 a refusal (422) shows its why under the form, and the form stays", async () => {
  gateway.on("GET /api/boards/flux", () => detail([]));
  gateway.on("PUT /api/boards/flux/lots", () => { throw gateway.failure(422, "le nom d'un lot ne peut pas contenir /", "LOT"); });
  const { find } = await mount(LotsStripRegion, { board: "flux" });
  await settle();
  await open(find);
  await type(find, "board-lot-name", "a/b");
  (find("[data-test=board-lot-set]") as HTMLButtonElement).click();
  await settle();
  assert.match(find("[data-test=board-lotstrip-error]")!.textContent!, /ne peut pas contenir/);
  assert.ok(find("[data-test=board-lotstrip-form]"));
});

test("636:C3 a lot added takes its place after the read, the landed lot filtered on staying last", async () => {
  // the lots as the gateway orders them
  const landed = lot("1.8.1", "landed");
  let lots = [lot("1.8.2"), lot("1.8.123"), lot("1.9.0"), landed];
  gateway.on("GET /api/boards/flux", () => detail(lots));
  gateway.on("PUT /api/boards/flux/lots", () => { lots = [lot("1.8.2"), lot("1.8.3"), lot("1.8.123"), lot("1.9.0"), landed]; return { board: "flux", lots }; });
  const { find, findAll } = await mount(LotsStripRegion, { board: "flux", lot: "1.8.1" });
  await settle();
  const chips = () => findAll("[data-test=board-lotchip]").map((c) => c.textContent!.replace(/\s+/g, " ").trim().split(" ")[0]);
  assert.deepEqual(chips(), ["1.8.2", "1.8.123", "1.9.0", "1.8.1"]);
  await open(find);
  await type(find, "board-lot-name", "1.8.3");
  (find("[data-test=board-lot-set]") as HTMLButtonElement).click();
  await settle();
  assert.deepEqual(chips(), ["1.8.2", "1.8.3", "1.8.123", "1.9.0", "1.8.1"]);
});
