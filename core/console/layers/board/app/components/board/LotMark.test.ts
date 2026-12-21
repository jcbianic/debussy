import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import LotMark from "./LotMark.vue";

test("568:C11 the pip carries the lot's name, and says in its tooltip whose lot it is", async () => {
  const { find } = await mount(LotMark, { lot: "1.9.0", landed: false });
  const pip = find("[data-test=card-lot-mark]")!;
  assert.equal(pip.textContent!.trim(), "1.9.0");
  assert.equal(pip.getAttribute("title"), "Lot 1.9.0");
  assert.equal(pip.getAttribute("data-landed"), null);
});

test("568:C11 the pip of a landed lot says so, and is drawn apart", async () => {
  const { find } = await mount(LotMark, { lot: "1.8.0", landed: true });
  const pip = find("[data-test=card-lot-mark]")!;
  assert.equal(pip.getAttribute("title"), "Lot 1.8.0 · atterri");
  assert.notEqual(pip.getAttribute("data-landed"), null);
});

test("584:C4 a click on the pip asks to filter the board to its lot", async () => {
  const { find, emitted } = await mount(LotMark, { lot: "1.9.0", landed: false });
  (find("[data-test=card-lot-mark]") as HTMLButtonElement).click();
  assert.deepEqual(emitted.filter, [["1.9.0"]]);
});
