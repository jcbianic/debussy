import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import VerdictLink from "./VerdictLink.vue";

test("560:C2 the link says how many comments wait and leads to the band", async () => {
  const { find, emitted } = await mount(VerdictLink, { count: 2 });
  assert.equal(find("[data-test=verdict-link]")!.textContent!.trim(), "Conclure au verdict (2)");
  (find("[data-test=verdict-link]") as HTMLElement).click();
  assert.deepEqual(emitted.go, [[]]);
});

test("`block` stretches it to its column", async () => {
  const { find } = await mount(VerdictLink, { count: 1, block: true });
  assert.ok(find("[data-test=verdict-link]")!.className.includes("w-full") || find("[data-test=verdict-link]")!.className.includes("block"));
});
