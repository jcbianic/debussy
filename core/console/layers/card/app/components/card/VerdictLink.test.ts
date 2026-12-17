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

test("the short form keeps the count and the full words for the reader of the screen", async () => {
  const { find } = await mount(VerdictLink, { count: 2, short: true });
  assert.equal(find("[data-test=verdict-link]")!.textContent!.trim(), "Verdict (2)");
  assert.equal(find("[data-test=verdict-link]")!.getAttribute("aria-label"), "Conclure au verdict (2)");
});
