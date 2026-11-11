import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import Pieces from "./Pieces.vue";

const pieces = [{ type: "framing", label: "Le cadrage", count: 2 }, { type: "prototype", label: "Le prototype", count: 1 }];

test("each piece of the verdict is a chip, the open one is marked, and a click asks for its tab", async () => {
  const m = await mount(Pieces, { pieces, active: "prototype" });
  assert.equal(m.findAll(".card-piece").length, 2);
  assert.equal(m.find('[data-test="card-piece-prototype"]')?.getAttribute("aria-current"), "true");
  assert.equal(m.find('[data-test="card-piece-framing"]')?.getAttribute("aria-current"), null);
  (m.find('[data-test="card-piece-framing"]') as HTMLElement).click();
  assert.deepEqual(m.emitted.select, [["framing"]]);
  m.unmount();
});
