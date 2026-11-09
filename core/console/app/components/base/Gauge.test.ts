import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../test/mount.ts";
import Gauge from "./Gauge.vue";

test("a tick marks where the value should be on the ring, none without a mark", async () => {
  const { find, set } = await mount(Gauge, { value: 0.3, label: "30 %", mark: 0.25 });
  assert.equal(find(".gauge__mark")!.getAttribute("transform"), "rotate(0 50 50)");  // a quarter round: at 3 o'clock
  await set({ mark: null });
  assert.equal(find(".gauge__mark"), null);
});
