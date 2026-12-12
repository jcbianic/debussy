import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import RoutineMark from "./RoutineMark.vue";

test("470:C5 the mark says the routine's label and leads to the routines of its board", async () => {
  const { find } = await mount(RoutineMark, { label: "Hygiène d'architecture", to: "/boards/flux?rail=routines&routine=hygiene" });
  const mark = find("[data-test=card-routine-mark]")!;
  assert.equal(mark.tagName, "A");
  assert.equal(mark.getAttribute("href"), "/boards/flux?rail=routines&routine=hygiene");
  assert.equal(mark.getAttribute("title"), "Née de la routine « Hygiène d'architecture »");
  assert.equal(mark.getAttribute("aria-label"), "Née de la routine « Hygiène d'architecture »");
});
