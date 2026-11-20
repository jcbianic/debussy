import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import ToDecide from "./ToDecide.vue";

const first = { id: 8, board: "flux", title: "Carte 8" };

test("the header says how many cards wait for a verdict and how many for an answer, and opens the panel on the one that has waited longest", async () => {
  const { find, emitted } = await mount(ToDecide, { verdicts: 2, answers: 1, first });
  const pill = find("[data-test=board-to-decide]")!;
  assert.equal(pill.getAttribute("href"), null);
  (pill as HTMLButtonElement).click();
  assert.deepEqual(emitted.open, [[8]]);
  assert.equal(pill.textContent?.trim(), "2 à trancher · 1 réponse");
  assert.equal(pill.getAttribute("title"), "Carte 8");
});

test("a part at zero is left out, the plural is told, and nothing shows when both are zero", async () => {
  assert.equal((await mount(ToDecide, { verdicts: 1, answers: 0, first })).find("[data-test=board-to-decide]")!.textContent?.trim(), "1 à trancher");
  assert.equal((await mount(ToDecide, { verdicts: 0, answers: 3, first })).find("[data-test=board-to-decide]")!.textContent?.trim(), "3 réponses");
  assert.equal((await mount(ToDecide, { verdicts: 0, answers: 0, first: undefined })).find("[data-test=board-to-decide]"), null);
});

test("without a card to lead to, the pill still counts but does not open anything", async () => {
  const { find } = await mount(ToDecide, { verdicts: 0, answers: 2, first: undefined });
  const pill = find("[data-test=board-to-decide]")!;
  assert.equal(pill.tagName === "BUTTON", false);
});
