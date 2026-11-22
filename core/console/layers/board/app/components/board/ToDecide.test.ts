import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import ToDecide from "./ToDecide.vue";

const first = { id: 8, board: "flux", title: "Carte 8" };
const tally = (awaits: number, asks: number, failed = 0) => ({ board: "flux", total: awaits + asks + failed, asks, awaits, failed, verdict: awaits ? 8 : 0 });

test("the header says how many cards wait for the Director, of which how many for a verdict and how many for an answer, and opens the panel on the one that has waited longest", async () => {
  const { find, emitted } = await mount(ToDecide, { tally: tally(2, 1), first });
  const pill = find("[data-test=board-to-decide]")!;
  assert.equal(pill.getAttribute("href"), null);
  (pill as HTMLButtonElement).click();
  assert.deepEqual(emitted.open, [[8]]);
  assert.equal(pill.textContent?.trim(), "À vous : 3 · 2 à trancher · 1 réponse");
  assert.equal(pill.getAttribute("title"), "Carte 8");
});

test("a part at zero is left out, the plural is told, a missing tool is counted, and nothing shows when nothing waits", async () => {
  assert.equal((await mount(ToDecide, { tally: tally(1, 0), first })).find("[data-test=board-to-decide]")!.textContent?.trim(), "À vous : 1 · 1 à trancher");
  assert.equal((await mount(ToDecide, { tally: tally(0, 3), first })).find("[data-test=board-to-decide]")!.textContent?.trim(), "À vous : 3 · 3 réponses");
  assert.equal((await mount(ToDecide, { tally: tally(0, 0, 2) })).find("[data-test=board-to-decide]")!.textContent?.trim(), "À vous : 2 · 2 outils manquants");
  assert.equal((await mount(ToDecide, { tally: tally(0, 0), first: undefined })).find("[data-test=board-to-decide]"), null);
  assert.equal((await mount(ToDecide, { tally: null })).find("[data-test=board-to-decide]"), null);
});

test("without a card to lead to, the pill still counts but does not open anything", async () => {
  const { find } = await mount(ToDecide, { tally: tally(0, 2), first: undefined });
  const pill = find("[data-test=board-to-decide]")!;
  assert.equal(pill.tagName === "BUTTON", false);
});
