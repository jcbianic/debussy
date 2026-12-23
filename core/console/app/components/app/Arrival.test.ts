import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../test/mount.ts";
import Arrival from "./Arrival.vue";

test("the frame of a page to come says which, to the eye and to a screen reader", async () => {
  const { find } = await mount(Arrival, { name: "Atelier" });
  assert.equal(find("[role=status]")!.textContent, "Ouverture : Atelier");
  assert.equal(find(".arrival__lines")!.getAttribute("aria-hidden"), "true");
});
